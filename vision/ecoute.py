"""Écoute du micro, découpage en phrases et transcription avec faster-whisper."""

import collections
import queue
import re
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
BLOCS_VERIFICATION = int(0.5 / DUREE_BLOC)  # échéances (minuteurs...) vérifiées toutes les 0,5 s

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
        self._flux = sd.InputStream(
            samplerate=TAUX,
            channels=1,
            dtype="float32",
            blocksize=TAILLE_BLOC,
            callback=self._recevoir,
        )

    def _recevoir(self, bloc, _frames, _temps, _statut):
        if not self._en_pause:
            self._file.put(bloc[:, 0].copy())

    def demarrer(self) -> None:
        self._flux.start()
        self.seuil = self._calibrer()

    def arreter(self) -> None:
        self._flux.stop()
        self._flux.close()

    def _calibrer(self, duree: float = 1.5) -> float:
        """Mesure le bruit ambiant pour fixer le seuil de détection de la voix."""
        niveaux = [_rms(self._file.get()) for _ in range(int(duree / DUREE_BLOC))]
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

    def attendre_phrase(self, interrompre: Callable[[], bool] | None = None) -> np.ndarray | None:
        """Bloque jusqu'à ce qu'une phrase complète ait été prononcée.

        Tant que personne ne parle, `interrompre` est consultée toutes les demi-secondes :
        si elle renvoie True, on rend la main (None), par exemple pour faire sonner un minuteur.
        """
        while True:
            # On garde 0,3 s avant le début détecté pour ne pas couper la première syllabe.
            avant = collections.deque(maxlen=10)
            blocs_attendus = 0
            while True:
                bloc = self._file.get()
                if _rms(bloc) > self.seuil:
                    break
                avant.append(bloc)
                blocs_attendus += 1
                if interrompre and blocs_attendus % BLOCS_VERIFICATION == 0 and interrompre():
                    return None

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
