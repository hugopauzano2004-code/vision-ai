"""Outils Windows pour le lancement sans console : instance unique, boîtes de message
et raccourci clavier global."""

import ctypes
import threading
from collections.abc import Callable
from ctypes import wintypes

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32")
ERREUR_DEJA_EXISTANT = 183
ICONE_ERREUR = 0x10
ICONE_INFO = 0x40

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
MODIFICATEURS = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "win": 0x8}
TOUCHES_FONCTION = {f"f{i}": 0x6F + i for i in range(1, 13)}  # F1 = 0x70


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


def afficher_message(texte: str, erreur: bool = False) -> None:
    _user32.MessageBoxW(None, texte, "Vision", ICONE_ERREUR if erreur else ICONE_INFO)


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
