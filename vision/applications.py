"""Ouverture d'applications Windows par leur nom.

La correspondance « nom prononcé → application » est dans applications.json. Un nom
absent de ce fichier est cherché parmi les applications du menu Démarrer.
"""

import difflib
import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path

FICHIER_APPLICATIONS = Path(__file__).resolve().parent.parent / "applications.json"
# Get-StartApps liste tout le menu Démarrer : programmes classiques, applis du
# Store et applis web installées depuis Chrome ou Edge.
COMMANDE_MENU_DEMARRER = (
    "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
    "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"
)
# Tolère une petite erreur de transcription (« Discorde » → Discord) sans ouvrir une
# autre application au nom voisin (à 0,8, « Photoshop » ouvrait « Photos »).
SEUIL_RESSEMBLANCE = 0.85


def normaliser(texte: str) -> str:
    texte = unicodedata.normalize("NFD", texte.lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", texte).strip()


class Applications:
    def __init__(self, fichier: Path = FICHIER_APPLICATIONS):
        self.fichier = fichier
        self._menu_demarrer: dict[str, tuple[str, str]] | None = None

    def ouvrir(self, nom: str) -> str:
        """Ouvre l'application et renvoie son nom, ou lève une erreur explicite."""
        cible = self._depuis_liste(nom)
        if cible is None:
            trouve = self._depuis_menu_demarrer(nom)
            if trouve is None:
                raise LookupError(self._message_introuvable(nom))
            nom_affiche, app_id = trouve
            self._lancer_depuis_menu(app_id)
            return nom_affiche

        # La clé du fichier est d'abord cherchée dans le menu Démarrer...
        trouve = self._menu().get(normaliser(cible))
        if trouve:
            self._lancer_depuis_menu(trouve[1])
            return trouve[0]
        # ... sinon c'est une commande, un chemin ou une adresse web.
        try:
            os.startfile(cible)
        except OSError:
            raise LookupError(
                f"L'application « {cible} » de applications.json est introuvable sur ce PC."
            ) from None
        return cible

    def _depuis_liste(self, nom: str) -> str | None:
        applications = json.loads(self.fichier.read_text(encoding="utf-8"))["applications"]
        demande = normaliser(nom)
        for cible, alias in applications.items():
            if demande == normaliser(cible) or demande in (normaliser(a) for a in alias):
                return cible
        return None

    def _depuis_menu_demarrer(self, nom: str) -> tuple[str, str] | None:
        demande = normaliser(nom)
        menu = self._menu()
        if demande in menu:
            return menu[demande]
        proches = difflib.get_close_matches(demande, menu, n=1, cutoff=SEUIL_RESSEMBLANCE)
        if proches:
            return menu[proches[0]]
        # Application installée depuis le lancement de Vision : on relit le menu une fois.
        if self._menu_demarrer is not None:
            self._menu_demarrer = None
            menu = self._menu()
            return menu.get(demande)
        return None

    def _message_introuvable(self, nom: str) -> str:
        proches = difflib.get_close_matches(normaliser(nom), self._menu(), n=3, cutoff=0.5)
        message = f"Aucune application « {nom} » trouvée sur ce PC."
        if proches:
            noms = ", ".join(self._menu()[p][0] for p in proches)
            message += f" Applications au nom proche : {noms}."
        return message

    def _menu(self) -> dict[str, tuple[str, str]]:
        """Applications du menu Démarrer : nom normalisé -> (nom affiché, AppID)."""
        if self._menu_demarrer is None:
            sortie = subprocess.run(
                ["powershell", "-NoProfile", "-Command", COMMANDE_MENU_DEMARRER],
                capture_output=True, check=True, encoding="utf-8",
            ).stdout
            donnees = json.loads(sortie)
            if isinstance(donnees, dict):  # une seule application : pas de liste
                donnees = [donnees]
            self._menu_demarrer = {normaliser(a["Name"]): (a["Name"], a["AppID"]) for a in donnees}
        return self._menu_demarrer

    @staticmethod
    def _lancer_depuis_menu(app_id: str) -> None:
        subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"])
