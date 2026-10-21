"""Notes vocales (« note que je dois appeler le dentiste »), stockées dans notes.json.

Le fichier est personnel (exclu de Git) et modifiable à la main tant que Vision est fermé.
"""

from datetime import datetime
from pathlib import Path

from vision.stockage import ListeJSON

FICHIER_NOTES = Path(__file__).resolve().parent.parent / "notes.json"


class Notes(ListeJSON):
    cle = "notes"

    def __init__(self, fichier: Path = FICHIER_NOTES):
        super().__init__(fichier)

    def noter(self, texte: str) -> str:
        if not texte.strip():
            raise ValueError("La note est vide.")
        note = self._ajouter(texte=texte.strip(), date=f"{datetime.now():%Y-%m-%d %H:%M}")
        return f"Note numéro {note['id']} enregistrée."

    def lister(self) -> str:
        if not self.elements:
            return "Aucune note pour l'instant."
        return "\n".join(f"[{n['id']}] ({n['date']}) {n['texte']}" for n in self.elements)

    def supprimer(self, ids: list[int]) -> str:
        supprimees = self._retirer(ids)
        return "Notes supprimées :\n" + "\n".join(f"[{n['id']}] {n['texte']}" for n in supprimees)
