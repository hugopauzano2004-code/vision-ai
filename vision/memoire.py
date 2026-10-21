"""Mémoire à long terme : souvenirs sur l'utilisateur, stockés dans memoire.json.

Le fichier est personnel (exclu de Git) et modifiable à la main tant que Vision est fermé.
"""

import json
import os
import re
import unicodedata
from datetime import date
from pathlib import Path

FICHIER_MEMOIRE = Path(__file__).resolve().parent.parent / "memoire.json"
CATEGORIES = ["préférence", "projet", "personne", "autre"]
MAX_SOUVENIRS_CONTEXTE = 40  # au-delà, seuls les plus pertinents sont donnés à Claude

# Mots trop courants pour juger de la pertinence d'un souvenir.
MOTS_VIDES = {
    "les", "des", "une", "est", "que", "qui", "quoi", "pour", "dans", "sur", "avec", "pas",
    "mon", "ma", "mes", "ton", "ta", "tes", "son", "sa", "ses", "vous", "votre", "vos",
    "moi", "toi", "je", "tu", "il", "elle", "on", "nous", "ils", "elles", "et", "ou", "le",
    "la", "de", "du", "en", "un", "au", "aux", "ce", "cette", "ces", "suis", "sont", "fait",
    "tout", "plus", "bien", "vision",
}


def _mots(texte: str) -> set[str]:
    sans_accents = unicodedata.normalize("NFKD", texte.lower()).encode("ascii", "ignore").decode()
    return {m for m in re.findall(r"[a-z0-9]+", sans_accents) if len(m) > 2 and m not in MOTS_VIDES}


class Memoire:
    def __init__(self, fichier: Path = FICHIER_MEMOIRE):
        self.fichier = fichier
        self.souvenirs: list[dict] = []
        if fichier.exists():
            self.souvenirs = json.loads(fichier.read_text(encoding="utf-8"))["souvenirs"]

    def _enregistrer(self) -> None:
        # Écriture dans un fichier temporaire puis remplacement : un arrêt brutal de
        # Vision (raccourci clavier) ne peut pas laisser un memoire.json à moitié écrit.
        temporaire = self.fichier.with_suffix(".tmp")
        temporaire.write_text(
            json.dumps({"souvenirs": self.souvenirs}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporaire, self.fichier)

    def ajouter(self, texte: str, categorie: str = "autre") -> dict:
        texte = texte.strip()
        if not texte:
            raise ValueError("Le souvenir est vide.")
        if categorie not in CATEGORIES:
            categorie = "autre"
        souvenir = {
            "id": max((s["id"] for s in self.souvenirs), default=0) + 1,
            "texte": texte,
            "date": date.today().isoformat(),
            "categorie": categorie,
        }
        self.souvenirs.append(souvenir)
        self._enregistrer()
        return souvenir

    def oublier(self, ids: list[int]) -> list[dict]:
        oublies = [s for s in self.souvenirs if s["id"] in ids]
        if not oublies:
            raise LookupError("Aucun souvenir ne correspond à ces numéros.")
        self.souvenirs = [s for s in self.souvenirs if s["id"] not in ids]
        self._enregistrer()
        return oublies

    def pertinents(self, question: str) -> list[dict]:
        """Tous les souvenirs s'il y en a peu, sinon ceux qui partagent le plus de mots
        avec la question (les plus récents d'abord à égalité), dans l'ordre d'ajout."""
        if len(self.souvenirs) <= MAX_SOUVENIRS_CONTEXTE:
            return list(self.souvenirs)
        mots_question = _mots(question)
        classes = sorted(
            self.souvenirs,
            key=lambda s: (len(mots_question & _mots(s["texte"])), s["id"]),
            reverse=True,
        )
        return sorted(classes[:MAX_SOUVENIRS_CONTEXTE], key=lambda s: s["id"])


def formater(souvenirs: list[dict]) -> str:
    return "\n".join(
        f"[{s['id']}] ({s['categorie']}, {s['date']}) {s['texte']}" for s in souvenirs
    )
