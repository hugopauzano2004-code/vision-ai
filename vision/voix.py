"""Synthèse vocale : voix neuronale edge-tts, avec une voix Windows hors ligne en secours."""

import asyncio
import io
import time
import winsound

import comtypes.client
import edge_tts
import sounddevice as sd
import numpy as np
from faster_whisper.audio import decode_audio

TAUX_EDGE = 24000  # Hz, fréquence des MP3 renvoyés par edge-tts
DELAI_MAX_EDGE = 15  # secondes avant de basculer sur la voix de secours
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
    def __init__(self, voix_edge: str, debit: str = "+0%", hauteur: str = "+0Hz",
                 voix_secours: str = "Paul"):
        self.voix_edge = voix_edge
        self.debit = debit
        self.hauteur = hauteur
        self._enveloppe = None  # volume de la phrase en cours, IMAGES_ENVELOPPE valeurs/s
        self._debut_lecture = 0.0
        self._secours = self._creer_voix_secours(voix_secours)

    def dire(self, texte: str) -> None:
        try:
            audio = asyncio.run(asyncio.wait_for(self._synthetiser(texte), DELAI_MAX_EDGE))
        except Exception as erreur:
            # Pas d'internet, service edge-tts indisponible ou modifié...
            print(f"  [voix] edge-tts indisponible ({erreur!r}), voix de secours.")
            self._secours.Speak(texte)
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

    async def _synthetiser(self, texte: str):
        communication = edge_tts.Communicate(texte, self.voix_edge, rate=self.debit, pitch=self.hauteur)
        mp3 = io.BytesIO()
        async for morceau in communication.stream():
            if morceau["type"] == "audio":
                mp3.write(morceau["data"])
        if not mp3.tell():
            raise RuntimeError("aucun son reçu")
        mp3.seek(0)
        return decode_audio(mp3, sampling_rate=TAUX_EDGE)

    @staticmethod
    def _creer_voix_secours(nom: str):
        """Voix Windows « OneCore » (ex. Paul), invisible pour pyttsx3 : on passe par SAPI."""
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
