"""Écoute du micro, découpage en phrases et transcription avec faster-whisper."""

import collections
import queue
import re
import threading
import time
import unicodedata
from collections.abc import Callable

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

TAUX = 16000  # Hz, ce qu'attend Whisper
DUREE_BLOC = 0.03  # secondes
TAILLE_BLOC = int(TAUX * DUREE_BLOC)
SILENCE_FIN = 0.8  # secondes de silence qui terminent une phrase
DUREE_MIN = 0.5  # en dessous, on considère que c'est un bruit
# Avec de la musique en fond, le son ne s'arrête jamais : on coupe alors des blocs
# de cette durée pour ne pas attendre trop longtemps avant de transcrire.
DUREE_MAX = 10.0
BLOCS_VERIFICATION = int(0.5 / DUREE_BLOC)  # demande d'arrêt vérifiée toutes les 0,5 s
TENTATIVES_MICRO = 6  # au démarrage de Windows, le micro peut mettre du temps à apparaître
DELAI_TENTATIVE = 5.0  # secondes entre deux tentatives

# Transcriptions approximatives du mot d'éveil par Whisper (sans accents ni
# ponctuation). La liste est volontairement fermée : « vision » est un mot courant,
# une comparaison floue réveillerait l'assistant sur « prévisions » ou « télévision ».
VARIANTES_MOT_EVEIL = {
    "vision": {"vision", "visions", "vizion", "vission", "visio", "vizio", "wision", "vison"},
}
# Le mot d'éveil doit ouvrir la phrase, éventuellement précédé de ces interjections
# (« Hé Vision, ... ») : ainsi « Ma vision est floue » ne réveille pas l'assistant.
INTERJECTIONS = {"he", "hey", "eh", "ok", "okay", "dis", "salut", "bonjour", "allo"}


class Oreille:
    def __init__(self, modele: str, device: str, compute_type: str):
        self.modele = WhisperModel(modele, device=device, compute_type=compute_type)
        self._file: queue.Queue[np.ndarray] = queue.Queue()
        self._en_pause = False
        self.seuil = 0.01
        self.niveau = 0.0  # volume du dernier bloc reçu
        self._flux = None

    def _recevoir(self, bloc, _frames, _temps, _statut):
        if not self._en_pause:
            son = bloc[:, 0].copy()
            self.niveau = _rms(son)
            self._file.put(son)

    def niveau_relatif(self) -> float:
        """Volume capté entre 0 (bruit de fond) et 1 (voix forte), pour l'orbe."""
        if self._en_pause or self._flux is None:
            return 0.0
        return min(1.0, max(0.0, (self.niveau - self.seuil * 0.6) / (self.seuil * 5)))

    def demarrer(self) -> None:
        # Un flux neuf à chaque démarrage : la fenêtre peut couper puis rouvrir le micro
        # (bascule texte / voix) sans recharger Whisper.
        self._vider()
        self._en_pause = False
        self._flux = sd.InputStream(
            samplerate=TAUX,
            channels=1,
            dtype="float32",
            blocksize=TAILLE_BLOC,
            callback=self._recevoir,
        )
        self._flux.start()
        self.seuil = self._calibrer()

    def arreter(self) -> None:
        if self._flux is not None:
            self._flux.stop()
            self._flux.close()
            self._flux = None

    def _calibrer(self, duree: float = 1.5) -> float:
        """Mesure le bruit ambiant pour fixer le seuil de détection de la voix."""
        try:
            # Avec un délai : au démarrage de Windows, un micro peut s'ouvrir sans
            # encore envoyer de son ; on ne doit pas l'attendre indéfiniment.
            niveaux = [_rms(self._file.get(timeout=2)) for _ in range(int(duree / DUREE_BLOC))]
        except queue.Empty:
            self.arreter()
            raise RuntimeError("le micro ne transmet aucun son") from None
        return max(float(np.percentile(niveaux, 90)) * 3, 0.008)

    def pause(self) -> None:
        """Coupe l'écoute, par exemple pendant que Vision parle."""
        self._en_pause = True

    def reprendre(self) -> None:
        self._vider()
        self._en_pause = False

    def _vider(self) -> None:
        while not self._file.empty():
            self._file.get_nowait()

    def attendre_phrase(self, interrompre: Callable[[], bool] | None = None,
                        au_debut: Callable[[], None] | None = None) -> np.ndarray | None:
        """Bloque jusqu'à ce qu'une phrase complète ait été prononcée.

        Tant que personne ne parle, `interrompre` est consultée toutes les demi-secondes :
        si elle renvoie True, on rend la main (None), par exemple pour couper le micro.
        `au_debut` est appelée quand une voix commence à être captée.
        """
        while True:
            # On garde 0,3 s avant le début détecté pour ne pas couper la première syllabe.
            avant = collections.deque(maxlen=10)
            blocs_attendus = 0
            while True:
                try:
                    # Avec un délai : micro en pause, il n'arrive plus rien.
                    bloc = self._file.get(timeout=0.5)
                except queue.Empty:
                    if interrompre and interrompre():
                        return None
                    continue
                if _rms(bloc) > self.seuil:
                    break
                avant.append(bloc)
                blocs_attendus += 1
                if interrompre and blocs_attendus % BLOCS_VERIFICATION == 0 and interrompre():
                    return None

            if au_debut:
                au_debut()
            phrase = [*avant, bloc]
            silence = 0.0
            while silence < SILENCE_FIN and len(phrase) * DUREE_BLOC < DUREE_MAX:
                bloc = self._file.get()
                phrase.append(bloc)
                silence = silence + DUREE_BLOC if _rms(bloc) < self.seuil else 0.0

            if len(phrase) * DUREE_BLOC >= DUREE_MIN + SILENCE_FIN:
                return np.concatenate(phrase)

    def transcrire(self, audio: np.ndarray) -> list[str]:
        """Renvoie la transcription découpée en segments (Whisper coupe aux pauses)."""
        segments, _ = self.modele.transcribe(audio, language="fr", vad_filter=True)
        return [s.text.strip() for s in segments if s.text.strip()]


def _rms(bloc: np.ndarray) -> float:
    return float(np.sqrt(np.mean(bloc**2)))


def _normaliser(mot: str) -> str:
    sans_accents = unicodedata.normalize("NFD", mot.lower())
    sans_accents = "".join(c for c in sans_accents if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", sans_accents)


def chercher_commande(segments: list[str], mot_eveil: str) -> str | None:
    """Cherche le mot d'éveil au début de chaque segment, pas seulement du premier :
    avec de la musique en fond, « Vision, pause » peut tomber au milieu du bloc."""
    for i in range(len(segments)):
        commande = extraire_commande(" ".join(segments[i:]), mot_eveil)
        if commande is not None:
            return commande
    return None


def extraire_commande(texte: str, mot_eveil: str) -> str | None:
    """Renvoie ce qui suit le mot d'éveil, ou None s'il n'a pas été prononcé.

    Les variantes connues sont acceptées, car Whisper écrit parfois « Vizion »,
    « Visio »...
    """
    mots = texte.split()
    cible = _normaliser(mot_eveil)
    variantes = VARIANTES_MOT_EVEIL.get(cible, set()) | {cible}
    for i, mot in enumerate(mots):
        mot = _normaliser(mot)
        if mot in variantes:
            return " ".join(mots[i + 1 :]).lstrip(" ,.!?;:-")
        if mot not in INTERJECTIONS:
            return None
    return None


class EcouteVocale:
    """Le micro, dans son propre fil : attend le mot d'éveil et dépose les phrases
    entendues dans le cœur (vision.moteur.Moteur), comme un message tapé au clavier.

    Utilisée telle quelle par le terminal vocal et par la fenêtre (bascule texte / voix).
    """

    def __init__(self, moteur, publier: Callable[[str, object], None], mot_eveil: str,
                 modele: str, device: str, compute_type: str):
        self.moteur = moteur
        self.publier = publier
        self.mot_eveil = mot_eveil
        self._parametres = (modele, device, compute_type)
        self.oreille: Oreille | None = None  # Whisper n'est chargé qu'une fois
        self.actif = False
        self._fil: threading.Thread | None = None

    def demarrer(self, saluer: bool = False, message_pret: str = "") -> None:
        if self.actif:
            return
        self.actif = True
        self._fil = threading.Thread(target=self._boucle, args=(saluer, message_pret),
                                     daemon=True, name="ecoute")
        self._fil.start()

    def arreter(self) -> None:
        """Coupe le micro (au plus une demi-seconde plus tard)."""
        self.actif = False

    def _continuer(self) -> bool:
        return self.actif and not self.moteur.termine.is_set()

    def _attendre(self, fait) -> None:
        while not fait.wait(0.2) and self._continuer():
            pass

    def _patienter(self, secondes: float) -> bool:
        """Attend, sauf si l'écoute est coupée entre-temps ; renvoie False dans ce cas."""
        fin = time.monotonic() + secondes
        while time.monotonic() < fin:
            if not self._continuer():
                return False
            time.sleep(0.2)
        return True

    def _preparer(self) -> bool:
        """Charge Whisper et ouvre le micro, en réessayant : au démarrage de Windows, le
        micro (ou le réseau, pour un premier téléchargement de Whisper) n'est pas toujours
        prêt. Ne lève jamais : renvoie False après la dernière tentative."""
        self.publier("ecoute", "chargement")
        for tentative in range(1, TENTATIVES_MICRO + 1):
            try:
                if self.oreille is None:
                    self.publier("info", f"Chargement de Whisper ({self._parametres[0]})...")
                    self.oreille = Oreille(*self._parametres)
                self.publier("info", "Calibrage du micro, restez silencieux une seconde...")
                self.oreille.demarrer()
                return True
            except Exception as erreur:
                self.publier("info", f"  [micro] tentative {tentative}/{TENTATIVES_MICRO} "
                                     f"échouée : {erreur}")
                if tentative < TENTATIVES_MICRO and not self._patienter(DELAI_TENTATIVE):
                    self.publier("ecoute", "ferme")  # coupé volontairement entre-temps
                    return False
        self.actif = False
        self.publier("info", "  [micro] impossible d'ouvrir le micro : vérifiez qu'il est "
                             "branché, puis repassez en mode Voix.")
        self.publier("ecoute", "erreur")
        return False

    def _boucle(self, saluer: bool, message_pret: str) -> None:
        if not self._preparer():
            return
        if not self._continuer():  # coupé pendant le chargement
            self.oreille.arreter()
            self.publier("ecoute", "ferme")
            return
        oreille = self.oreille
        self.moteur.avant_parole, self.moteur.apres_parole = oreille.pause, oreille.reprendre
        self.moteur.ecoute_active = True
        self.publier("ecoute", "ouvert")
        try:
            if message_pret:
                self.publier("info", message_pret)
            if saluer:
                self._attendre(self.moteur.dire("Bonjour, je suis prêt."))
                self._attendre(self.moteur.faire_bilan())
            self._ecouter(oreille)
        finally:
            self.moteur.ecoute_active = False
            self.moteur.avant_parole = self.moteur.apres_parole = lambda: None
            oreille.arreter()
            self.publier("ecoute", "ferme")

    def _ecouter(self, oreille: Oreille) -> None:
        while self._continuer():
            audio = oreille.attendre_phrase(
                interrompre=lambda: not self._continuer(),
                au_debut=lambda: self.publier("etat", "ecoute"),
            )
            if audio is None:
                return
            segments = oreille.transcrire(audio)
            texte = " ".join(segments)
            if not texte:
                self.publier("etat", "veille")
                continue
            if time.monotonic() < self.moteur.ecoute_libre_jusqua:
                commande = texte
            else:
                commande = chercher_commande(segments, self.mot_eveil)
                if commande is None:
                    self.publier("info", f"  (ignoré) {texte}")
                    self.publier("etat", "veille")
                    continue
            self.moteur.ecoute_libre_jusqua = 0.0
            # Pendant que Vision réfléchit et répond, ce qu'on dit n'est pas écouté.
            oreille.pause()
            self._attendre(self.moteur.demander(commande) if commande else self.moteur.reveiller())
            oreille.reprendre()
