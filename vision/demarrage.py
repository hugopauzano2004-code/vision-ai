"""Lancement de Vision avec Windows : un raccourci dans le dossier Démarrage de
l'utilisateur (shell:startup). Pas de droits administrateur, pas de tâche planifiée,
pas de service. Le raccourci n'est créé que sur demande explicite.

    python main.py --installer-demarrage
    python main.py --retirer-demarrage
"""

import ctypes
import sys
from pathlib import Path

import comtypes.client

from vision.systeme import initialiser_com, liberer_com

DOSSIER = Path(__file__).resolve().parent.parent
MAIN = DOSSIER / "main.py"
ICONE = DOSSIER / "vision.ico"
NOM_RACCOURCI = "Vision.lnk"
ARGUMENTS = "--gui --demarrage"
CSIDL_STARTUP = 0x7  # dossier Démarrage de l'utilisateur courant


def dossier_demarrage() -> Path:
    chemin = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, CSIDL_STARTUP, None, 0, chemin)
    return Path(chemin.value)


def interpreteur_sans_console() -> Path:
    """pythonw.exe de l'interpréteur qui exécute Vision (celui du .venv, en pratique)."""
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if pythonw.exists():
        return pythonw
    return DOSSIER / ".venv" / "Scripts" / "pythonw.exe"


def chemin_raccourci(dossier: Path | None = None) -> Path:
    return (dossier or dossier_demarrage()) / NOM_RACCOURCI


def est_installe(dossier: Path | None = None) -> bool:
    return chemin_raccourci(dossier).exists()


def installer(dossier: Path | None = None) -> Path:
    """Crée (ou met à jour) le raccourci : Vision démarre réduit dans la barre système."""
    raccourci = chemin_raccourci(dossier)
    com = initialiser_com()  # utilisable depuis n'importe quel fil
    try:
        # Objet COM de Windows : les chemins sont passés tels quels, sans passer par un
        # interpréteur de commandes qui pourrait mal comprendre une apostrophe.
        lien = comtypes.client.CreateObject("WScript.Shell", dynamic=True).CreateShortcut(str(raccourci))
        lien.TargetPath = str(interpreteur_sans_console())
        lien.Arguments = f'"{MAIN}" {ARGUMENTS}'
        lien.WorkingDirectory = str(DOSSIER)
        if ICONE.exists():
            lien.IconLocation = str(ICONE)
        lien.Description = "Vision, assistant vocal (démarrage réduit dans la barre système)"
        lien.Save()
        del lien  # relâché avant de libérer COM
    finally:
        if com:
            liberer_com()
    return raccourci


def retirer(dossier: Path | None = None) -> bool:
    """Supprime le raccourci ; renvoie False s'il n'existait pas."""
    raccourci = chemin_raccourci(dossier)
    if not raccourci.exists():
        return False
    raccourci.unlink()
    return True


def lire(raccourci: Path) -> dict:
    """Cible, arguments et dossier de travail d'un raccourci (pour vérifier)."""
    com = initialiser_com()
    try:
        lien = comtypes.client.CreateObject("WScript.Shell", dynamic=True).CreateShortcut(str(raccourci))
        infos = {"cible": lien.TargetPath, "arguments": lien.Arguments,
                 "dossier": lien.WorkingDirectory}
        del lien
    finally:
        if com:
            liberer_com()
    return infos
