"""Minuteurs et alarmes de la session (perdus à la fermeture de Vision : pour un rendez-vous
qui doit survivre à un redémarrage, utiliser un rappel)."""

import threading
from datetime import datetime, timedelta


def duree_en_mots(secondes: int) -> str:
    """3 750 -> « 1 heure 2 minutes 30 secondes », écrit pour la synthèse vocale."""
    heures, reste = divmod(max(0, round(secondes)), 3600)
    minutes, secondes = divmod(reste, 60)
    morceaux = [f"{n} {unite}{'s' if n > 1 else ''}"
                for n, unite in ((heures, "heure"), (minutes, "minute"), (secondes, "seconde")) if n]
    return " ".join(morceaux) or "0 seconde"


def heure_en_mots(d: datetime) -> str:
    return f"{d.hour} h {d.minute:02d}" if d.minute else f"{d.hour} h"


class Minuteurs:
    def __init__(self):
        self._liste: list[dict] = []
        self._dernier_id = 0
        # La liste est lue par la boucle d'écoute et modifiée par les outils de Claude.
        self._verrou = threading.Lock()

    def _ajouter(self, type_: str, fin: datetime, libelle: str, duree: int = 0) -> dict:
        with self._verrou:
            self._dernier_id += 1
            element = {"id": self._dernier_id, "type": type_, "fin": fin,
                       "libelle": libelle.strip(), "duree": duree}
            self._liste.append(element)
            return element

    def minuteur(self, secondes: int, libelle: str = "") -> str:
        if not 1 <= secondes <= 24 * 3600:
            raise ValueError("Un minuteur doit durer entre 1 seconde et 24 heures.")
        element = self._ajouter("minuteur", datetime.now() + timedelta(seconds=secondes),
                                libelle, secondes)
        return (f"Minuteur numéro {element['id']} de {duree_en_mots(secondes)} lancé, "
                f"fin à {element['fin']:%H:%M:%S}.")

    def alarme(self, heure: str, libelle: str = "") -> str:
        """`heure` au format HH:MM ; aujourd'hui si elle n'est pas passée, sinon demain."""
        try:
            h, m = (int(x) for x in heure.split(":"))
            maintenant = datetime.now()
            fin = maintenant.replace(hour=h, minute=m, second=0, microsecond=0)
        except ValueError:
            raise ValueError(f"Heure invalide : « {heure} » (format attendu HH:MM).") from None
        if fin <= maintenant:
            fin += timedelta(days=1)
        element = self._ajouter("alarme", fin, libelle)
        jour = "aujourd'hui" if fin.date() == maintenant.date() else "demain"
        return f"Alarme numéro {element['id']} réglée {jour} à {fin:%H:%M}."

    def lister(self) -> str:
        with self._verrou:
            elements = sorted(self._liste, key=lambda e: e["fin"])
        if not elements:
            return "Aucun minuteur ni alarme en cours."
        maintenant = datetime.now()
        lignes = []
        for e in elements:
            libelle = f" « {e['libelle']} »" if e["libelle"] else ""
            if e["type"] == "minuteur":
                reste = duree_en_mots((e["fin"] - maintenant).total_seconds())
                lignes.append(f"[{e['id']}] minuteur{libelle} de {duree_en_mots(e['duree'])}, "
                              f"reste {reste}")
            else:
                lignes.append(f"[{e['id']}] alarme{libelle} le {e['fin']:%d/%m à %H:%M}")
        return "\n".join(lignes)

    def annuler(self, ids: list[int]) -> str:
        with self._verrou:
            annules = [e for e in self._liste if e["id"] in ids]
            if not annules:
                raise LookupError("Aucun minuteur ni alarme ne porte ces numéros.")
            self._liste = [e for e in self._liste if e["id"] not in ids]
        return f"{len(annules)} annulé{'s' if len(annules) > 1 else ''}."

    def echeance_atteinte(self) -> bool:
        maintenant = datetime.now()
        with self._verrou:
            return any(e["fin"] <= maintenant for e in self._liste)

    def echus(self) -> list[str]:
        """Retire les minuteurs et alarmes arrivés à échéance et renvoie leurs annonces."""
        maintenant = datetime.now()
        with self._verrou:
            echus = sorted((e for e in self._liste if e["fin"] <= maintenant), key=lambda e: e["fin"])
            self._liste = [e for e in self._liste if e["fin"] > maintenant]
        annonces = []
        for e in echus:
            libelle = f" « {e['libelle']} »" if e["libelle"] else ""
            if e["type"] == "minuteur":
                annonces.append(f"Le minuteur{libelle} de {duree_en_mots(e['duree'])} est terminé.")
            else:
                annonces.append(f"Il est {heure_en_mots(e['fin'])}, c'est l'heure de votre alarme{libelle}.")
        return annonces
