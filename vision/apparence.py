"""Couleurs et réglages visuels de la fenêtre et de l'orbe : tout est ici.

Les couleurs sont au format "#rrggbb". Les vitesses des anneaux sont en tours par
seconde (négatif : sens inverse), les fréquences en hertz, les rayons en fraction du
rayon de l'orbe.
"""

# --- Fenêtre ------------------------------------------------------------------------
FOND = "#15171e"
FOND_PANNEAU = "#1d2029"
TEXTE_DISCRET = "#8b93a7"
COULEUR_VOUS = "#7fb2ff"
COULEUR_VISION = "#ffb44d"

# Pastille de l'icône de la barre système (sans pastille : micro fermé)
COULEURS_BARRE = {"chargement": "#8b93a7", "ouvert": "#36d39a", "muet": "#ffb44d",
                  "erreur": "#ff5c5c"}

# --- Orbe : rendu ---------------------------------------------------------------------
TAILLE_ORBE = 220  # px à l'écran (avant mise à l'échelle de Windows)
SURECHANTILLONNAGE = 2  # dessin 2 fois plus grand puis réduit : bords lisses
IMAGES_PAR_SECONDE = 30
DUREE_TRANSITION = 0.5  # secondes pour passer en douceur d'un état à l'autre
RAYON_COEUR = 0.30  # rayon du cœur lumineux, en fraction de la demi-taille
NB_PARTICULES = 10

# Anneaux : (rayon, épaisseur en px, nombre de segments, longueur d'un segment en degrés)
ANNEAUX = [(0.50, 2.0, 3, 70), (0.64, 1.5, 2, 110), (0.78, 1.2, 4, 35)]

# --- Orbe : un style par état -------------------------------------------------------------
# libelle      texte affiché sous l'orbe
# couleur      couleur principale
# halo         intensité du halo (0 à 1)
# respiration  (amplitude, fréquence) : le halo et le cœur « respirent »
# anneaux      vitesse de chaque anneau (même ordre que ANNEAUX)
# particules   vitesse des particules en orbite (tours par seconde)
# reactivite   part du volume réel (micro ou voix) dans la pulsation (0 : aucune)
ETATS_ORBE = {
    "chargement": {"libelle": "Chargement…", "couleur": "#8b93a7", "halo": 0.40,
                   "respiration": (0.05, 0.8), "anneaux": (0.35, -0.25, 0.5),
                   "particules": 0.25, "reactivite": 0.0},
    "veille": {"libelle": "En veille", "couleur": "#4a78c2", "halo": 0.50,
               "respiration": (0.04, 0.25), "anneaux": (0.05, -0.035, 0.08),
               "particules": 0.04, "reactivite": 0.0},
    "ecoute": {"libelle": "Écoute…", "couleur": "#36d39a", "halo": 0.80,
               "respiration": (0.03, 1.0), "anneaux": (0.18, -0.12, 0.25),
               "particules": 0.15, "reactivite": 1.0},
    "reflexion": {"libelle": "Réflexion…", "couleur": "#a46bff", "halo": 0.75,
                  "respiration": (0.04, 0.7), "anneaux": (0.9, -0.65, 1.3),
                  "particules": 0.45, "reactivite": 0.0},
    "parole": {"libelle": "Parole…", "couleur": "#ffb44d", "halo": 0.85,
               "respiration": (0.02, 0.5), "anneaux": (0.2, -0.15, 0.3),
               "particules": 0.12, "reactivite": 1.0},
}
