"""Synthèse vocale : voix neuronale edge-tts, avec une voix Windows hors ligne en secours."""

import asyncio
import io

import comtypes.client
import edge_tts
import sounddevice as sd
from faster_whisper.audio import decode_audio

TAUX_EDGE = 24000  # Hz, fréquence des MP3 renvoyés par edge-tts
DELAI_MAX_EDGE = 15  # secondes avant de basculer sur la voix de secours
CATEGORIE_ONECORE = r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices"


class Voix:
    def __init__(self, voix_edge: str, debit: str = "+0%", hauteur: str = "+0Hz",
                 voix_secours: str = "Paul"):
        self.voix_edge = voix_edge
        self.debit = debit
        self.hauteur = hauteur
        self._secours = self._creer_voix_secours(voix_secours)

    def dire(self, texte: str) -> None:
        try:
            audio = asyncio.run(asyncio.wait_for(self._synthetiser(texte), DELAI_MAX_EDGE))
        except Exception as erreur:
            # Pas d'internet, service edge-tts indisponible ou modifié...
            print(f"  [voix] edge-tts indisponible ({erreur!r}), voix de secours.")
            self._secours.Speak(texte)
            return
        sd.play(audio, TAUX_EDGE)
        sd.wait()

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
