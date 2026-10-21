"""Dates, heures et durées écrites comme on les dit, pour la synthèse vocale.

Indépendant de la langue configurée dans Windows, contrairement à strftime("%A").
"""

from datetime import datetime

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]


def jour_en_mots(d: datetime) -> str:
    """« mercredi 22 octobre »"""
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]}"


def heure_en_mots(d: datetime) -> str:
    """« 9 h », « 14 h 05 »"""
    return f"{d.hour} h {d.minute:02d}" if d.minute else f"{d.hour} h"


def date_en_francais(d: datetime) -> str:
    """« mercredi 22 octobre 2026, 14:05 »"""
    return f"{jour_en_mots(d)} {d.year}, {d:%H:%M}"


def duree_en_mots(secondes: float) -> str:
    """3 750 -> « 1 heure 2 minutes 30 secondes »"""
    heures, reste = divmod(max(0, round(secondes)), 3600)
    minutes, secondes = divmod(reste, 60)
    morceaux = [f"{n} {unite}{'s' if n > 1 else ''}"
                for n, unite in ((heures, "heure"), (minutes, "minute"), (secondes, "seconde")) if n]
    return " ".join(morceaux) or "0 seconde"
