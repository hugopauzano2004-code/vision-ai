"""Listes numérotées enregistrées dans un fichier JSON (souvenirs, notes, rappels)."""

import json
import os
from pathlib import Path


class ListeJSON:
    """Éléments `{"id": ..., ...}` stockés sous la clé `cle` du fichier, relu au démarrage."""

    cle = "elements"

    def __init__(self, fichier: Path):
        self.fichier = fichier
        self.elements: list[dict] = []
        if fichier.exists():
            self.elements = json.loads(fichier.read_text(encoding="utf-8"))[self.cle]

    def _enregistrer(self) -> None:
        # Écriture dans un fichier temporaire puis remplacement : un arrêt brutal de
        # Vision (raccourci clavier) ne peut pas laisser un fichier à moitié écrit.
        temporaire = self.fichier.with_suffix(".tmp")
        temporaire.write_text(
            json.dumps({self.cle: self.elements}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporaire, self.fichier)

    def _ajouter(self, **champs) -> dict:
        element = {"id": max((e["id"] for e in self.elements), default=0) + 1, **champs}
        self.elements.append(element)
        self._enregistrer()
        return element

    def _retirer(self, ids: list[int]) -> list[dict]:
        retires = [e for e in self.elements if e["id"] in ids]
        if not retires:
            raise LookupError("Aucun élément ne porte ces numéros.")
        self.elements = [e for e in self.elements if e["id"] not in ids]
        self._enregistrer()
        return retires
