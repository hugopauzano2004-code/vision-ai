"""Contrôle du PC : capture d'écran, sites web et recherches, volume, touches média,
verrouillage."""

import base64
import ctypes
import io
import json
import math
import webbrowser
from ctypes import wintypes
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus, urlparse

from PIL import Image, ImageGrab
from pycaw.pycaw import AudioUtilities

from vision.applications import normaliser

NOM_DOSSIER_CAPTURES = "Captures Vision"
CSIDL_BUREAU = 0x10
FICHIER_SITES = Path(__file__).resolve().parent.parent / "sites.json"
# Résolution maximale des images lues par Claude (grand côté, nombre de pixels).
COTE_MAX_ANALYSE = 2576
PIXELS_MAX_ANALYSE = 3_750_000
PAS_VOLUME = 10  # points de pourcentage pour « monte / baisse le volume »
# Touches média de Windows (codes de touches virtuelles) : la liste fermée des actions.
TOUCHES_MEDIA = {
    "lecture_pause": 0xB3,  # VK_MEDIA_PLAY_PAUSE : met en pause et reprend
    "suivant": 0xB0,        # VK_MEDIA_NEXT_TRACK
    "precedent": 0xB1,      # VK_MEDIA_PREV_TRACK
    "stop": 0xB2,           # VK_MEDIA_STOP
}
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x1
KEYEVENTF_KEYUP = 0x2
_user32 = ctypes.WinDLL("user32", use_last_error=True)
MOTEURS_RECHERCHE = {
    "google": ("Google", "https://www.google.com/search?q="),
    "youtube": ("YouTube", "https://www.youtube.com/results?search_query="),
    "wikipedia": ("Wikipédia", "https://fr.wikipedia.org/w/index.php?search="),
    "maps": ("Google Maps", "https://www.google.com/maps/search/"),
}


def _dossier_bureau() -> Path:
    # Suit le Bureau même s'il est déplacé dans OneDrive.
    chemin = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_BUREAU, None, 0, chemin)
    return Path(chemin.value)


def capture_ecran() -> Path:
    """Capture tous les écrans dans « Captures Vision » sur le Bureau."""
    dossier = _dossier_bureau() / NOM_DOSSIER_CAPTURES
    dossier.mkdir(exist_ok=True)
    fichier = dossier / f"Capture {datetime.now():%Y-%m-%d %Hh%M %S}s.png"
    ImageGrab.grab(all_screens=True).save(fichier)
    return fichier


def capture_pour_analyse() -> list[str]:
    """Capture tous les écrans et renvoie des JPEG en base64, sans rien écrire sur le disque.

    Un bureau très large (plusieurs écrans, écran ultra-large) est découpé en bandes
    verticales : réduit d'un bloc, son texte deviendrait illisible. Chaque bande est
    ramenée à la résolution maximale que Claude exploite ; au-delà, elle serait
    redimensionnée côté serveur et coûterait plus cher pour rien.
    """
    ecran = ImageGrab.grab(all_screens=True).convert("RGB")
    nb_bandes = math.ceil(ecran.width / COTE_MAX_ANALYSE)
    images = []
    for i in range(nb_bandes):
        bande = ecran.crop((ecran.width * i // nb_bandes, 0,
                            ecran.width * (i + 1) // nb_bandes, ecran.height))
        echelle = min(1.0, COTE_MAX_ANALYSE / max(bande.size),
                      (PIXELS_MAX_ANALYSE / (bande.width * bande.height)) ** 0.5)
        if echelle < 1:
            bande = bande.resize((int(bande.width * echelle), int(bande.height * echelle)),
                                 Image.Resampling.LANCZOS)
        tampon = io.BytesIO()
        bande.save(tampon, format="JPEG", quality=85)
        images.append(base64.standard_b64encode(tampon.getvalue()).decode("ascii"))
    return images


def ouvrir_site(nom: str, adresse: str | None = None) -> str:
    """Ouvre un site dans le navigateur par défaut et renvoie son nom.

    Cherche d'abord dans sites.json, puis utilise l'adresse proposée par Claude.
    """
    sites = json.loads(FICHIER_SITES.read_text(encoding="utf-8"))["sites"]
    demande = normaliser(nom)
    for nom_site, site in sites.items():
        if demande == normaliser(nom_site) or demande in (normaliser(n) for n in site["noms"]):
            webbrowser.open(site["adresse"])
            return nom_site

    if not adresse:
        raise LookupError(f"Site « {nom} » inconnu : précise son adresse web.")
    # Seulement des pages web : pas de fichier local ni de programme.
    if urlparse(adresse).scheme not in ("http", "https"):
        raise ValueError(f"Adresse refusée : « {adresse} » n'est pas une adresse web.")
    webbrowser.open(adresse)
    return nom


def rechercher_dans_navigateur(requete: str, moteur: str = "google") -> str:
    """Ouvre la page de résultats d'une recherche ; seuls les moteurs listés sont possibles."""
    if moteur not in MOTEURS_RECHERCHE:
        raise ValueError(f"Moteur inconnu : {moteur}. Possibles : {', '.join(MOTEURS_RECHERCHE)}.")
    if not requete.strip():
        raise ValueError("La recherche est vide.")
    nom, adresse = MOTEURS_RECHERCHE[moteur]
    webbrowser.open(adresse + quote_plus(requete.strip()))
    return f"Recherche « {requete.strip()} » ouverte sur {nom}."


def _volume_windows():
    # Relu à chaque fois : la sortie peut changer (casque branché, AirPods connectés...).
    return AudioUtilities.GetSpeakers().EndpointVolume


def etat_volume() -> str:
    volume = _volume_windows()
    niveau = round(volume.GetMasterVolumeLevelScalar() * 100)
    return f"Volume du PC à {niveau} %{', son coupé' if volume.GetMute() else ''}."


def regler_volume(action: str, niveau: int | None = None, pas: int | None = None) -> str:
    """Actions : plus, moins (de `pas` points, 10 par défaut), niveau (avec `niveau`
    de 0 à 100) ou son (rétablir)."""
    volume = _volume_windows()
    if action == "son":
        volume.SetMute(0, None)
        return etat_volume()
    actuel = round(volume.GetMasterVolumeLevelScalar() * 100)
    if action == "niveau":
        if niveau is None:
            raise ValueError("Précise le niveau de volume voulu (0 à 100).")
        cible = niveau
    elif action in ("plus", "moins"):
        ecart = abs(pas) if pas else PAS_VOLUME
        cible = actuel + (ecart if action == "plus" else -ecart)
    else:
        raise ValueError(f"Action de volume inconnue : {action}")
    cible = max(0, min(100, cible))
    volume.SetMasterVolumeLevelScalar(cible / 100, None)
    if cible > 0:
        volume.SetMute(0, None)  # monter le son d'un PC en muet doit s'entendre
    return f"Volume du PC passé de {actuel} à {cible} %."


class _ClavierInput(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _SourisInput(ctypes.Structure):
    # Présente seulement pour donner à l'union la taille attendue par Windows.
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t)]


class _Input(ctypes.Structure):
    class _Union(ctypes.Union):
        _fields_ = [("ki", _ClavierInput), ("mi", _SourisInput)]

    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _Union)]


def appuyer_touche(code: int) -> None:
    """Simule l'appui puis le relâchement d'une touche virtuelle, comme un vrai clavier."""
    entrees = (_Input * 2)()
    for entree, drapeaux in zip(entrees, (KEYEVENTF_EXTENDEDKEY,
                                          KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP)):
        entree.type = INPUT_KEYBOARD
        entree.ki.wVk = code
        entree.ki.dwFlags = drapeaux
    envoyees = _user32.SendInput(2, entrees, ctypes.sizeof(_Input))
    if envoyees != 2:
        raise OSError(f"Windows a refusé la touche ({ctypes.get_last_error()}).")


def controle_media(action: str) -> str:
    """Touches média de Windows, reçues par le lecteur actif (YouTube, Spotify, VLC...).

    Seules les actions de TOUCHES_MEDIA sont possibles. Windows ne dit pas si la
    musique joue : le message renvoyé ne prétend donc rien sur l'état de la lecture.
    """
    if action not in TOUCHES_MEDIA:
        raise ValueError(f"Action média inconnue : {action}. Possibles : {', '.join(TOUCHES_MEDIA)}.")
    appuyer_touche(TOUCHES_MEDIA[action])
    return (f"Touche média « {action} » envoyée au lecteur actif. Windows ne confirme ni "
            "l'effet ni l'état de la lecture.")


def couper_son() -> None:
    _volume_windows().SetMute(1, None)


def verrouiller() -> None:
    """Verrouille la session Windows, comme Windows+L."""
    if not ctypes.windll.user32.LockWorkStation():
        raise OSError("Windows a refusé le verrouillage.")
