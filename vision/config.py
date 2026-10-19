"""Configuration lue depuis le fichier .env (voir .env.example)."""

import os

from dotenv import load_dotenv

load_dotenv()

# Windows sans mode développeur ne gère pas les liens symboliques du cache
# Hugging Face : ça marche quand même, on masque juste l'avertissement.
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

# Cerveau (Claude)
MODELE_CLAUDE = os.getenv("MODELE_CLAUDE", "claude-opus-5-5")
# low = réponses rapides, adapté à la conversation ; monter à "medium" ou "high"
# pour des questions plus difficiles.
EFFORT = os.getenv("EFFORT", "low")

# Reconnaissance vocale (faster-whisper)
WHISPER_MODELE = os.getenv("WHISPER_MODELE", "small")  # tiny, base, small, medium, large-v3
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")  # cpu ou cuda
WHISPER_COMPUTE = os.getenv("WHISPER_COMPUTE", "int8")  # int8 sur CPU, float16 sur GPU

# Voix (liste : `edge-tts --list-voices`, essai : `python tester_voix.py <voix>`)
VOIX = os.getenv("VOIX", "fr-FR-RemyMultilingualNeural")
VOIX_DEBIT = os.getenv("VOIX_DEBIT", "+0%")  # ex. -10% pour parler plus lentement
VOIX_HAUTEUR = os.getenv("VOIX_HAUTEUR", "+0Hz")  # ex. -8Hz pour une voix plus grave
VOIX_SECOURS = os.getenv("VOIX_SECOURS", "Paul")  # voix Windows utilisée sans internet

# Ville par défaut pour la météo et pour localiser les recherches web
VILLE = os.getenv("VILLE", "")

# Activation
MOT_EVEIL = os.getenv("MOT_EVEIL", "vision")
# Raccourci global qui ferme Vision, même sans fenêtre (ex. ctrl+alt+q, ctrl+shift+f12)
RACCOURCI_ARRET = os.getenv("RACCOURCI_ARRET", "ctrl+alt+q")

# Spotify (désactivé si l'identifiant est vide)
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "")
SPOTIFY_REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8888/callback")

# Caméra
CAMERA_INDEX = int(os.getenv("CAMERA_INDEX", "0"))
