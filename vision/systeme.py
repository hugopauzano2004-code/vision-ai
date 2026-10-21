"""Outils Windows pour le lancement sans console : instance unique (et rappel de la
fenêtre existante), boîtes de message, notifications et raccourci clavier global."""

import ctypes
import os
import subprocess
import threading
from collections.abc import Callable
from ctypes import wintypes

import comtypes

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32")
ERREUR_DEJA_EXISTANT = 183
ICONE_ERREUR = 0x10
ICONE_INFO = 0x40

# Deuxième instance → première : « montre ta fenêtre », puis l'accusé de réception.
EVENEMENT_AFFICHER = "VisionAssistant.Afficher"
EVENEMENT_AFFICHE = "VisionAssistant.Affiche"
EVENT_MODIFY_STATE = 0x0002
SYNCHRONIZE = 0x00100000
INFINI = 0xFFFFFFFF
ATTENTE_OK = 0
ASFW_TOUS = -1

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
MODIFICATEURS = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "win": 0x8}
TOUCHES_FONCTION = {f"f{i}": 0x6F + i for i in range(1, 13)}  # F1 = 0x70

# Notification « toast » affichée au nom de Windows PowerShell (application déjà
# enregistrée auprès de Windows : rien à installer).
SCRIPT_NOTIFICATION = r"""
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$textes = $xml.GetElementsByTagName('text')
$null = $textes.Item(0).AppendChild($xml.CreateTextNode($env:VISION_TITRE))
$null = $textes.Item(1).AppendChild($xml.CreateTextNode($env:VISION_TEXTE))
$id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show([Windows.UI.Notifications.ToastNotification]::new($xml))
"""


def initialiser_com() -> bool:
    """Initialise COM dans le fil courant (voix SAPI, volume du PC, raccourcis...).

    COM s'initialise fil par fil : un objet COM utilisé dans un fil où COM n'est pas
    initialisé échoue (« CoInitialize n'a pas été appelé »). Renvoie True s'il faudra
    appeler liberer_com() à la fin du fil, False si ce fil avait déjà COM dans un autre
    mode (on ne touche alors à rien).
    """
    try:
        comtypes.CoInitializeEx(comtypes.COINIT_APARTMENTTHREADED)
    except OSError:  # RPC_E_CHANGED_MODE : déjà initialisé autrement par ce fil
        return False
    return True  # S_OK, ou S_FALSE (déjà initialisé) : dans les deux cas, à équilibrer


def liberer_com() -> None:
    """À appeler une fois par initialiser_com() réussi, dans le même fil, après avoir
    relâché les objets COM de ce fil."""
    comtypes.CoUninitialize()


def verrouiller_instance_unique(nom: str = "VisionAssistant") -> int | None:
    """Renvoie un verrou si aucun autre Vision ne tourne, None sinon.

    Deux Vision sur le même micro se répondraient l'un à l'autre. Le verrou (un
    « mutex » Windows) est libéré automatiquement quand le programme se termine :
    il suffit de garder la valeur renvoyée.
    """
    _kernel32.CreateMutexW.restype = ctypes.c_void_p
    verrou = _kernel32.CreateMutexW(None, False, nom)
    if ctypes.get_last_error() == ERREUR_DEJA_EXISTANT:
        return None
    return verrou


def ecouter_demandes_affichage(action: Callable[[], None]) -> bool:
    """Instance déjà lancée : appelle `action` (depuis un autre fil) chaque fois qu'une
    deuxième instance demande à voir la fenêtre. Deux événements Windows nommés, locaux
    à la session : aucun port réseau. Renvoie False si les événements n'ont pu être créés."""
    _kernel32.CreateEventW.restype = ctypes.c_void_p
    demande = _kernel32.CreateEventW(None, False, False, EVENEMENT_AFFICHER)
    accuse = _kernel32.CreateEventW(None, False, False, EVENEMENT_AFFICHE)
    if not demande or not accuse:
        return False

    def boucle() -> None:
        while _kernel32.WaitForSingleObject(ctypes.c_void_p(demande), INFINI) == ATTENTE_OK:
            action()
            _kernel32.SetEvent(ctypes.c_void_p(accuse))

    threading.Thread(target=boucle, daemon=True, name="demandes-affichage").start()
    return True


def demander_affichage(delai: float = 3.0) -> bool:
    """Deuxième instance : demande à la première de montrer sa fenêtre. Renvoie True si
    elle a répondu (une fenêtre Vision existe), False sinon (Vision lancé sans fenêtre)."""
    _kernel32.OpenEventW.restype = ctypes.c_void_p
    demande = _kernel32.OpenEventW(EVENT_MODIFY_STATE, False, EVENEMENT_AFFICHER)
    accuse = _kernel32.OpenEventW(SYNCHRONIZE, False, EVENEMENT_AFFICHE)
    if not demande or not accuse:
        return False
    # Windows ne laisse passer une fenêtre au premier plan que si le processus actif
    # l'y autorise : c'est nous, qui venons d'être lancés par l'utilisateur.
    _user32.AllowSetForegroundWindow(ASFW_TOUS)
    _kernel32.SetEvent(ctypes.c_void_p(demande))
    reponse = _kernel32.WaitForSingleObject(ctypes.c_void_p(accuse), int(delai * 1000))
    for poignee in (demande, accuse):
        _kernel32.CloseHandle(ctypes.c_void_p(poignee))
    return reponse == ATTENTE_OK


def afficher_message(texte: str, erreur: bool = False) -> None:
    _user32.MessageBoxW(None, texte, "Vision", ICONE_ERREUR if erreur else ICONE_INFO)


def notifier(titre: str, texte: str) -> None:
    """Notification Windows (en bas à droite et dans le centre de notifications), sans
    attendre qu'elle s'affiche. Le script est fixe : le texte passe par l'environnement
    et n'est jamais interprété comme du code."""
    environnement = dict(os.environ, VISION_TITRE=titre, VISION_TEXTE=texte)
    subprocess.Popen(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT_NOTIFICATION],
        env=environnement, creationflags=subprocess.CREATE_NO_WINDOW,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _analyser_raccourci(raccourci: str) -> tuple[int, int]:
    """« ctrl+alt+q » -> (modificateurs, code de touche virtuelle)."""
    *mods, touche = [p.strip().lower() for p in raccourci.split("+")]
    inconnus = [m for m in mods if m not in MODIFICATEURS]
    if inconnus or not mods:
        raise ValueError(f"Raccourci invalide : « {raccourci} » (ex. ctrl+alt+q).")
    if touche in TOUCHES_FONCTION:
        code = TOUCHES_FONCTION[touche]
    elif len(touche) == 1 and touche.isalnum():
        code = ord(touche.upper())
    else:
        raise ValueError(f"Touche invalide dans « {raccourci} » : lettre, chiffre ou F1 à F12.")
    combinaison = 0
    for m in mods:
        combinaison |= MODIFICATEURS[m]
    return combinaison | MOD_NOREPEAT, code


def surveiller_raccourci(raccourci: str, action: Callable[[], None]) -> bool:
    """Appelle `action` quand le raccourci est pressé, quelle que soit la fenêtre active.

    Renvoie False si le raccourci est déjà pris par une autre application.
    """
    modificateurs, code = _analyser_raccourci(raccourci)
    enregistre = threading.Event()
    reussi = [False]

    def boucle() -> None:
        # RegisterHotKey et la lecture des messages doivent se faire dans le même thread.
        reussi[0] = bool(_user32.RegisterHotKey(None, 1, modificateurs, code))
        enregistre.set()
        if not reussi[0]:
            return
        message = wintypes.MSG()
        while _user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == WM_HOTKEY:
                action()

    threading.Thread(target=boucle, daemon=True, name="raccourci-arret").start()
    enregistre.wait()
    return reussi[0]
