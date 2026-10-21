"""Mémoire à long terme : souvenirs sur l'utilisateur, stockés dans memoire.json.

Le fichier est personnel (exclu de Git) et modifiable à la main tant que Vision est fermé.
"""

import re
import unicodedata
from datetime import date
from pathlib import Path

from vision.stockage import ListeJSON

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


class Memoire(ListeJSON):
    cle = "souvenirs"

    def __init__(self, fichier: Path = FICHIER_MEMOIRE):
        super().__init__(fichier)

    def ajouter(self, texte: str, categorie: str = "autre") -> dict:
        texte = texte.strip()
        if not texte:
            raise ValueError("Le souvenir est vide.")
        if categorie not in CATEGORIES:
            categorie = "autre"
        return self._ajouter(texte=texte, date=date.today().isoformat(), categorie=categorie)

    def oublier(self, ids: list[int]) -> list[dict]:
        return self._retirer(ids)

    def pertinents(self, question: str) -> list[dict]:
        """Tous les souvenirs s'il y en a peu, sinon ceux qui partagent le plus de mots
        avec la question (les plus récents d'abord à égalité), dans l'ordre d'ajout."""
        if len(self.elements) <= MAX_SOUVENIRS_CONTEXTE:
            return list(self.elements)
        mots_question = _mots(question)
        classes = sorted(
            self.elements,
            key=lambda s: (len(mots_question & _mots(s["texte"])), s["id"]),
            reverse=True,
        )
        return sorted(classes[:MAX_SOUVENIRS_CONTEXTE], key=lambda s: s["id"])


def formater(souvenirs: list[dict]) -> str:
    return "\n".join(
        f"[{s['id']}] ({s['categorie']}, {s['date']}) {s['texte']}" for s in souvenirs
    )
