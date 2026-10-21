"""Rappels datés (« rappelle-moi demain à 9 h d'appeler le dentiste »), stockés dans
rappels.json : ils survivent à un redémarrage, et ceux manqués pendant que Vision était
fermé sont annoncés au démarrage.

Le fichier est personnel (exclu de Git) et modifiable à la main tant que Vision est fermé.
"""

from datetime import date, datetime, timedelta
from pathlib import Path

from vision.dates import heure_en_mots, jour_en_mots
from vision.stockage import ListeJSON

FICHIER_RAPPELS = Path(__file__).resolve().parent.parent / "rappels.json"
FORMAT = "%Y-%m-%d %H:%M"
JOURS_RELATIFS = {"aujourd'hui": 0, "aujourdhui": 0, "demain": 1, "après-demain": 2, "apres-demain": 2}
RETARD_TOLERE = timedelta(minutes=5)  # au-delà, l'annonce précise que le rappel est en retard


def _quand(echeance: datetime, reference: datetime) -> str:
    """« à 9 h », « demain à 9 h », « mercredi 22 octobre à 9 h »"""
    ecart = (echeance.date() - reference.date()).days
    jour = {0: "", 1: "demain ", -1: "hier "}.get(ecart, f"{jour_en_mots(echeance)} ")
    return f"{jour}à {heure_en_mots(echeance)}"


class Rappels(ListeJSON):
    cle = "rappels"

    def __init__(self, fichier: Path = FICHIER_RAPPELS):
        super().__init__(fichier)

    def _echeance(self, rappel: dict) -> datetime:
        return datetime.strptime(rappel["echeance"], FORMAT)

    def ajouter(self, texte: str, jour: str, heure: str) -> str:
        """`jour` : « aujourd'hui », « demain », « après-demain » ou AAAA-MM-JJ ; `heure` : HH:MM."""
        if not texte.strip():
            raise ValueError("Le rappel est vide.")
        maintenant = datetime.now()
        try:
            if jour.strip().lower() in JOURS_RELATIFS:
                le_jour = maintenant.date() + timedelta(days=JOURS_RELATIFS[jour.strip().lower()])
            else:
                le_jour = date.fromisoformat(jour.strip())
            h, m = (int(x) for x in heure.split(":"))
            echeance = datetime.combine(le_jour, datetime.min.time()).replace(hour=h, minute=m)
        except ValueError:
            raise ValueError(
                f"Date ou heure invalide : « {jour} » « {heure} » (attendu : aujourd'hui, demain, "
                "après-demain ou AAAA-MM-JJ, et HH:MM)."
            ) from None
        if echeance <= maintenant:
            raise ValueError(f"Le {jour_en_mots(echeance)} à {heure_en_mots(echeance)} est déjà passé.")
        rappel = self._ajouter(texte=texte.strip(), echeance=f"{echeance:{FORMAT}}",
                               cree=f"{maintenant:{FORMAT}}")
        return (f"Rappel numéro {rappel['id']} enregistré pour le {jour_en_mots(echeance)} "
                f"{echeance.year} à {heure_en_mots(echeance)}.")

    def lister(self) -> str:
        if not self.elements:
            return "Aucun rappel prévu."
        maintenant = datetime.now()
        tries = sorted(self.elements, key=self._echeance)
        return "\n".join(f"[{r['id']}] {_quand(self._echeance(r), maintenant)} "
                         f"({r['echeance']}) : {r['texte']}" for r in tries)

    def supprimer(self, ids: list[int]) -> str:
        supprimes = self._retirer(ids)
        return "Rappels supprimés :\n" + "\n".join(f"[{r['id']}] {r['texte']}" for r in supprimes)

    def echeance_atteinte(self) -> bool:
        maintenant = datetime.now()
        return any(self._echeance(r) <= maintenant for r in self.elements)

    def _retirer_echus(self) -> list[dict]:
        maintenant = datetime.now()
        echus = sorted((r for r in self.elements if self._echeance(r) <= maintenant), key=self._echeance)
        if echus:
            self._retirer([r["id"] for r in echus])
        return echus

    def echus(self) -> list[str]:
        """Retire les rappels arrivés à échéance et renvoie leurs annonces."""
        maintenant = datetime.now()
        annonces = []
        for r in self._retirer_echus():
            echeance = self._echeance(r)
            if maintenant - echeance > RETARD_TOLERE:
                annonces.append(f"Rappel prévu {_quand(echeance, maintenant)}, avec du retard : {r['texte']}")
            else:
                annonces.append(f"Rappel : {r['texte']}")
        return annonces

    def bilan_demarrage(self) -> str | None:
        """Rappels manqués pendant que Vision était fermé (retirés une fois annoncés),
        puis ceux qui restent aujourd'hui."""
        maintenant = datetime.now()
        manques = self._retirer_echus()
        aujourdhui = sorted((r for r in self.elements if self._echeance(r).date() == maintenant.date()),
                            key=self._echeance)
        phrases = []
        if manques:
            pluriel = "s" if len(manques) > 1 else ""
            details = " ; ".join(f"{_quand(self._echeance(r), maintenant)}, {r['texte'].rstrip(' .')}" for r in manques)
            phrases.append(f"Pendant mon absence, vous avez manqué {len(manques)} rappel{pluriel} : {details}.")
        if aujourdhui:
            pluriel = "s" if len(aujourdhui) > 1 else ""
            details = " ; ".join(f"à {heure_en_mots(self._echeance(r))}, {r['texte'].rstrip(' .')}" for r in aujourdhui)
            phrases.append(f"Aujourd'hui, vous avez {len(aujourdhui)} rappel{pluriel} : {details}.")
        return " ".join(phrases) or None
