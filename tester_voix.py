"""Écouter les voix candidates pour Vision.

    python tester_voix.py                        # les trois voix proposées, l'une après l'autre
    python tester_voix.py henri                  # une seule (noms courts : voir VOIX)
    python tester_voix.py gerard,fabrice         # plusieurs à la suite
    python tester_voix.py fr-BE-GerardNeural     # n'importe quelle voix edge-tts
    python tester_voix.py henri "Votre phrase"   # avec votre propre texte
"""

import asyncio
import sys
import tempfile
from pathlib import Path

import comtypes.client
import edge_tts
import sounddevice as sd
from faster_whisper.audio import decode_audio

PHRASE = (
    "Bonjour, je suis Vision. Il fait vingt-deux degrés à Lyon cet après-midi. "
    "Souhaitez-vous que je lance votre playlist ?"
)
# nom court -> (voix, débit, hauteur)
VOIX = {
    "henri": ("fr-FR-HenriNeural", "+0%", "+0Hz"),
    "remy": ("fr-FR-RemyMultilingualNeural", "+0%", "+0Hz"),
    "paul": ("paul", "", ""),  # voix Windows hors ligne
    "henri-grave": ("fr-FR-HenriNeural", "-8%", "-8Hz"),
    "gerard": ("fr-BE-GerardNeural", "+0%", "+0Hz"),
    "fabrice": ("fr-CH-FabriceNeural", "+0%", "+0Hz"),
    "andrew": ("en-US-AndrewMultilingualNeural", "+0%", "+0Hz"),
    "florian": ("de-DE-FlorianMultilingualNeural", "+0%", "+0Hz"),
}
PROPOSEES = ["henri", "remy", "paul"]


def jouer_edge(voix: str, texte: str, debit: str = "+0%", hauteur: str = "+0Hz") -> None:
    fichier = Path(tempfile.gettempdir()) / "vision_test_voix.mp3"
    asyncio.run(edge_tts.Communicate(texte, voix, rate=debit, pitch=hauteur).save(str(fichier)))
    audio = decode_audio(str(fichier), sampling_rate=24000)
    sd.play(audio, 24000)
    sd.wait()


def jouer_paul(texte: str) -> None:
    # Paul est une voix « OneCore », invisible pour pyttsx3 : on passe par SAPI.
    categorie = comtypes.client.CreateObject("SAPI.SpObjectTokenCategory")
    categorie.SetId(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", False)
    jetons = categorie.EnumerateTokens()
    voix = comtypes.client.CreateObject("SAPI.SpVoice")
    voix.Voice = next(
        jetons.Item(i) for i in range(jetons.Count) if "Paul" in jetons.Item(i).GetDescription()
    )
    voix.Speak(texte)


def main() -> None:
    # Plusieurs voix possibles, séparées par des virgules : « gerard,fabrice ».
    choix = sys.argv[1].split(",") if len(sys.argv) > 1 else PROPOSEES
    texte = sys.argv[2] if len(sys.argv) > 2 else PHRASE
    for nom in choix:
        voix, debit, hauteur = VOIX.get(nom.lower(), (nom, "+0%", "+0Hz"))
        print(f"▶ {nom} ({voix} {debit} {hauteur})".rstrip())
        if voix == "paul":
            jouer_paul(texte)
        else:
            jouer_edge(voix, texte, debit, hauteur)


if __name__ == "__main__":
    main()
