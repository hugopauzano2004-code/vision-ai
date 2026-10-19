"""Blagues : tirage au hasard dans blagues.json, sans répéter les dernières racontées."""

import json
import random
from pathlib import Path

FICHIER_BLAGUES = Path(__file__).resolve().parent.parent / "blagues.json"


class Blagues:
    def __init__(self):
        self.racontees: list[str] = []  # de la plus ancienne à la plus récente

    def raconter(self) -> str:
        # Relu à chaque fois : une blague ajoutée au fichier sert sans redémarrer Vision.
        blagues = json.loads(FICHIER_BLAGUES.read_text(encoding="utf-8"))["blagues"]
        if not blagues:
            raise LookupError("La liste de blagues est vide.")
        # On écarte la moitié la plus récente : jamais deux fois la même de suite, et
        # assez de choix restant pour que l'ordre reste imprévisible.
        memoire = len(blagues) // 2
        recentes = set(self.racontees[-memoire:]) if memoire else set()
        blague = random.choice([b for b in blagues if b not in recentes] or blagues)
        self.racontees = (self.racontees + [blague])[-len(blagues):]
        return blague
