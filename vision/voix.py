"""Synthèse vocale : voix neuronale edge-tts, avec une voix Windows hors ligne en secours."""

import asyncio
import io
import threading
import time
import winsound

import aiohttp
import comtypes.client
import edge_tts
import edge_tts.exceptions
import sounddevice as sd
import numpy as np
from faster_whisper.audio import decode_audio

from vision.journal import consigner
from vision.systeme import initialiser_com, liberer_com

TAUX_EDGE = 24000  # Hz, fréquence des MP3 renvoyés par edge-tts
DELAI_MAX_EDGE = 15  # secondes par tentative edge-tts
# Attentes entre deux tentatives edge-tts. Tant qu'il n'a jamais marché (démarrage de
# Windows, réseau pas encore prêt), on insiste davantage avant la voix de secours.
ATTENTES_EDGE_DEMARRAGE = (2, 4, 8)
ATTENTES_EDGE = (1,)
PAUSE_APRES_PANNE = 60  # secondes pendant lesquelles on parle directement en voix de secours
IMAGES_ENVELOPPE = 30  # mesures de volume par seconde (pour l'orbe)
CATEGORIE_ONECORE = r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices"


def _enveloppe(audio) -> np.ndarray:
    """Volume de `audio`, IMAGES_ENVELOPPE fois par seconde, ramené entre 0 et 1."""
    pas = TAUX_EDGE // IMAGES_ENVELOPPE
    n = len(audio) // pas
    if not n:
        return np.zeros(0)
    volumes = np.sqrt(np.mean(np.square(audio[:n * pas].reshape(n, pas)), axis=1))
    return np.clip(volumes / max(float(np.percentile(volumes, 95)), 1e-6), 0, 1)


def sonner(repetitions: int = 3) -> None:
    """Sonnerie des minuteurs, alarmes et rappels : des « bip-bip » d'environ 2 secondes."""
    t = np.arange(int(TAUX_EDGE * 0.12)) / TAUX_EDGE
    bip = 0.3 * np.sin(2 * np.pi * 880 * t) * np.hanning(t.size)  # sans clic au début et à la fin
    court, long = np.zeros(int(TAUX_EDGE * 0.08)), np.zeros(int(TAUX_EDGE * 0.4))
    try:
        sd.play(np.tile(np.concatenate([bip, court, bip, long]), repetitions).astype(np.float32),
                TAUX_EDGE)
        sd.wait()
    except Exception as erreur:
        # Pas de sortie audio utilisable (casque débranché pendant l'utilisation...) :
        # le son d'alerte de Windows passe par un autre chemin.
        print(f"  [sonnerie] lecture impossible ({erreur!r}), bip Windows.")
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)


class Voix:
    """La voix de Vision. Utilisable depuis n'importe quel fil : la voix de secours (SAPI,
    un objet COM) est créée dans le fil qui parle, au premier besoin, et chaque fil qui
    a parlé appelle liberer() avant de se terminer."""

    def __init__(self, voix_edge: str, debit: str = "+0%", hauteur: str = "+0Hz",
                 voix_secours: str = "Paul"):
        self.voix_edge = voix_edge
        self.debit = debit
        self.hauteur = hauteur
        self.nom_secours = voix_secours
        self._enveloppe = None  # volume de la phrase en cours, IMAGES_ENVELOPPE valeurs/s
        self._debut_lecture = 0.0
        self._par_fil = threading.local()  # voix de secours et état COM, propres à chaque fil
        self._edge_a_fonctionne = False
        self._edge_ecarte_jusqua = 0.0  # après une panne, on évite d'attendre à chaque phrase

    def dire(self, texte: str) -> None:
        """Lit `texte` ; lève une exception si aucune voix n'a pu le dire."""
        audio = self._synthetiser_avec_tentatives(texte)
        if audio is None:
            self._voix_secours().Speak(texte)
            return
        self._enveloppe = _enveloppe(audio)
        self._debut_lecture = time.monotonic()
        try:
            sd.play(audio, TAUX_EDGE)
            sd.wait()
        finally:
            self._enveloppe = None

    def niveau(self) -> float | None:
        """Volume de la phrase en cours de lecture (0 à 1), pour l'orbe ; None s'il est
        inconnu (synthèse en cours, voix de secours)."""
        enveloppe = self._enveloppe
        if enveloppe is None:
            return None
        i = int((time.monotonic() - self._debut_lecture) * IMAGES_ENVELOPPE)
        return float(enveloppe[i]) if 0 <= i < len(enveloppe) else 0.0

    @staticmethod
    def interrompre() -> None:
        """Coupe la phrase en cours de lecture (voix edge-tts)."""
        sd.stop()

    def liberer(self) -> None:
        """À appeler à la fin d'un fil qui a parlé : relâche sa voix de secours, puis COM."""
        fil = self._par_fil
        if getattr(fil, "voix", None) is not None:
            fil.voix = None  # l'objet COM est relâché ici, avant CoUninitialize
        if getattr(fil, "com", False):
            fil.com = False
            liberer_com()

    def _voix_secours(self):
        fil = self._par_fil
        if getattr(fil, "voix", None) is None:
            if not getattr(fil, "com", False):
                fil.com = initialiser_com()
            fil.voix = _creer_voix_secours(self.nom_secours)
        return fil.voix

    def _synthetiser_avec_tentatives(self, texte: str):
        """Audio edge-tts, ou None s'il faut passer à la voix de secours. Une coupure
        passagère (réseau pas encore prêt au démarrage de Windows...) est réessayée."""
        if time.monotonic() < self._edge_ecarte_jusqua:
            return None
        attentes = ATTENTES_EDGE if self._edge_a_fonctionne else ATTENTES_EDGE_DEMARRAGE
        for tentative in range(len(attentes) + 1):
            try:
                audio = asyncio.run(asyncio.wait_for(self._synthetiser(texte), DELAI_MAX_EDGE))
                self._edge_a_fonctionne = True
                return audio
            except Exception as erreur:
                passagere = _erreur_passagere(erreur)
                print(f"  [voix] edge-tts, tentative {tentative + 1}/{len(attentes) + 1} : {erreur!r}")
                if not passagere or tentative == len(attentes):
                    consigner(f"[voix] edge-tts indisponible ({erreur!r}) : voix de secours. "
                              + ("Coupure réseau ou service injoignable." if passagere else
                                 "Erreur durable : si elle persiste, mettez edge-tts à jour "
                                 "(pip install --upgrade edge-tts)."))
                    break
                time.sleep(attentes[tentative])
        self._edge_ecarte_jusqua = time.monotonic() + PAUSE_APRES_PANNE
        return None

    async def _synthetiser(self, texte: str):
        communication = edge_tts.Communicate(texte, self.voix_edge, rate=self.debit, pitch=self.hauteur)
        mp3 = io.BytesIO()
        async for morceau in communication.stream():
            if morceau["type"] == "audio":
                mp3.write(morceau["data"])
        if not mp3.tell():
            raise edge_tts.exceptions.NoAudioReceived("aucun son reçu")
        mp3.seek(0)
        return decode_audio(mp3, sampling_rate=TAUX_EDGE)


def _erreur_passagere(erreur: Exception) -> bool:
    """Coupure réseau, délai dépassé, service momentanément indisponible : vaut la peine
    de réessayer. Un refus (HTTP 403 : version d'edge-tts périmée) ne l'est pas."""
    if isinstance(erreur, aiohttp.ClientResponseError):
        return erreur.status >= 500 or erreur.status == 429
    return isinstance(erreur, (asyncio.TimeoutError, TimeoutError, ConnectionError,
                               aiohttp.ClientConnectionError, aiohttp.ClientPayloadError,
                               edge_tts.exceptions.NoAudioReceived,
                               edge_tts.exceptions.WebSocketError))


def _creer_voix_secours(nom: str):
    """Voix Windows « OneCore » (ex. Paul), invisible pour pyttsx3 : on passe par SAPI.
    À appeler dans le fil qui parlera, après initialiser_com()."""
    voix = comtypes.client.CreateObject("SAPI.SpVoice")
    categorie = comtypes.client.CreateObject("SAPI.SpObjectTokenCategory")
    categorie.SetId(CATEGORIE_ONECORE, False)
    jetons = categorie.EnumerateTokens()
    for i in range(jetons.Count):
        if nom.lower() in jetons.Item(i).GetDescription().lower():
            voix.Voice = jetons.Item(i)
            break
    else:
        print(f"  [voix] Voix de secours « {nom} » introuvable, voix Windows par défaut.")
    return voix
