"""Journal de Vision quand il n'a pas de console (pythonw, démarrage avec Windows).

Tout ce qui est écrit sur la sortie standard ou d'erreur (messages, erreurs des fils,
traces d'exception) va dans vision.log, horodaté. Le fichier tourne : au-delà de
TAILLE_MAX, il devient vision.log.1, puis .2, .3, et le plus ancien est effacé.
"""

import io
import logging
import logging.handlers
import sys
from pathlib import Path

FICHIER_JOURNAL = Path(__file__).resolve().parent.parent / "vision.log"
TAILLE_MAX = 1_000_000  # octets
NB_ARCHIVES = 3


class _FluxJournal(io.TextIOBase):
    """Remplace sys.stdout / sys.stderr : chaque ligne écrite devient une entrée du journal."""

    def __init__(self, journal: logging.Logger):
        self._journal = journal
        self._tampon = ""

    def writable(self) -> bool:
        return True

    def write(self, texte: str) -> int:
        self._tampon += texte
        *lignes, self._tampon = self._tampon.split("\n")
        for ligne in lignes:
            if ligne.strip():
                self._journal.info(ligne.rstrip())
        return len(texte)

    def flush(self) -> None:
        if self._tampon.strip():
            self._journal.info(self._tampon.rstrip())
        self._tampon = ""


def _journal(fichier: Path = FICHIER_JOURNAL, taille_max: int = TAILLE_MAX) -> logging.Logger:
    """Le journal « vision », branché sur `fichier` à la première utilisation."""
    journal = logging.getLogger("vision")
    if not journal.handlers:
        # Une erreur d'écriture du journal ne doit jamais remonter (elle s'écrirait...
        # dans le journal) : logging l'ignore.
        logging.raiseExceptions = False
        gestionnaire = logging.handlers.RotatingFileHandler(
            fichier, maxBytes=taille_max, backupCount=NB_ARCHIVES, encoding="utf-8")
        gestionnaire.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%Y-%m-%d %H:%M:%S"))
        journal.setLevel(logging.INFO)
        journal.addHandler(gestionnaire)
        journal.propagate = False
    return journal


def journaliser_dans(fichier: Path, taille_max: int = TAILLE_MAX) -> None:
    """Redirige les sorties standard vers `fichier`, avec rotation."""
    sys.stdout = sys.stderr = _FluxJournal(_journal(fichier, taille_max))


def sortie_redirigee() -> bool:
    """True quand print() écrit déjà dans le journal (pas de console)."""
    return isinstance(sys.stdout, _FluxJournal)


def consigner(message: str) -> None:
    """Écrit `message` dans vision.log, même quand Vision a une console : les problèmes
    importants (voix muette...) y laissent toujours une trace."""
    _journal().warning(message)
