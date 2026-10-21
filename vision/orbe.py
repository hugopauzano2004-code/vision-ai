"""Orbe animé de la fenêtre : halo qui respire, anneaux qui tournent, particules en orbite.

Le dessin (Pillow, suréchantillonné pour des bords lisses) est fait dans un fil dédié ;
le fil de la fenêtre ne fait que recopier la dernière image prête, ce qui ne le ralentit
pas. Chaque paramètre glisse vers celui du nouvel état : les changements sont fondus.
Tous les réglages sont dans vision/apparence.py.
"""

import math
import random
import threading
import time
import tkinter as tk
from collections.abc import Callable

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageTk

from vision import apparence as A

BLANC = (255, 255, 255)
PERIODE_VERIFICATION = 10  # ms : la fenêtre regarde si une nouvelle image est prête


def _rgb(couleur: str) -> tuple[int, int, int]:
    return tuple(int(couleur[i:i + 2], 16) for i in (1, 3, 5))


def _melange(couleur, fond, part: float) -> tuple[int, int, int]:
    """Entre `fond` (part 0) et `couleur` (part 1)."""
    return tuple(round(f + (c - f) * part) for c, f in zip(couleur, fond))


def _lumiere(couleur, intensite: float) -> tuple[int, int, int]:
    """Couleur d'une lumière ajoutée au halo (0 : rien, 1 : pleine couleur)."""
    return tuple(round(c * intensite) for c in couleur)


class RenduOrbe:
    """Dessine une image de l'orbe à partir de paramètres déjà calculés (sans Tk)."""

    def __init__(self, taille: int):
        self.taille = taille
        self.cote = taille * A.SURECHANTILLONNAGE
        self.fond = _rgb(A.FOND_PANNEAU)
        self._halos: dict[int, Image.Image] = {}
        self._fixes: Image.Image | None = None
        self._fixes_couleur = None
        hasard = random.Random(7)  # mêmes particules à chaque lancement
        self.particules = [
            (hasard.uniform(0.45, 0.92), hasard.uniform(0, 2 * math.pi),
             hasard.uniform(0.6, 1.4), hasard.uniform(1.0, 2.4), hasard.choice((-1, 1)))
            for _ in range(A.NB_PARTICULES)
        ]

    def _halo(self, rayon: float) -> Image.Image:
        """Masque du halo (dégradé radial, taille finale), mis en cache par rayon arrondi."""
        cle = max(2, round(rayon))
        if cle not in self._halos:
            axe = np.arange(self.taille) - self.taille / 2 + 0.5
            distance = np.hypot(*np.meshgrid(axe, axe))
            masque = np.exp(-(distance / (cle * 1.15)) ** 2 * 1.6)
            self._halos[cle] = Image.fromarray((masque * 255).astype(np.uint8), "L")
            if len(self._halos) > 64:  # le cache reste petit (64 × 75 Ko au plus)
                self._halos.pop(next(iter(self._halos)))
        return self._halos[cle]

    def _anneaux_fixes(self, couleur: tuple) -> Image.Image:
        """Les anneaux complets, discrets, sur fond noir : un cercle ne change pas en
        tournant, on ne le redessine donc que lorsque la couleur change (fondu)."""
        if self._fixes_couleur != couleur:
            image = Image.new("RGB", (self.cote, self.cote))
            dessin = ImageDraw.Draw(image)
            centre = self.cote / 2
            for rayon, *_ in A.ANNEAUX:
                r = centre * rayon
                dessin.ellipse((centre - r, centre - r, centre + r, centre + r),
                               outline=_lumiere(couleur, 0.16), width=max(1, A.SURECHANTILLONNAGE))
            self._fixes, self._fixes_couleur = image, couleur
        return self._fixes

    def rendre(self, p: dict) -> Image.Image:
        """`p` : couleur (r, g, b), halo, echelle, angles (degrés), particules (rad), temps.

        Deux couches additionnées comme de la lumière : le halo, flou, calculé
        directement à la taille finale ; les éléments nets (anneaux, particules, cœur),
        dessinés sur fond noir en plus grand puis réduits, pour des bords lisses.
        """
        taille, cote, s = self.taille, self.cote, A.SURECHANTILLONNAGE
        couleur = tuple(round(v) for v in p["couleur"])
        rayon_coeur = taille / 2 * A.RAYON_COEUR * p["echelle"]

        fond = Image.new("RGB", (taille, taille), self.fond)
        table = [round(v * min(1.0, p["halo"])) for v in range(256)]
        fond.paste(Image.new("RGB", (taille, taille), couleur), (0, 0),
                   self._halo(rayon_coeur * 1.9).point(table))

        net = self._anneaux_fixes(couleur).copy()
        dessin = ImageDraw.Draw(net)
        centre = cote / 2
        lumiere = _melange(BLANC, couleur, 0.25)
        for (rayon, epaisseur, segments, longueur), angle in zip(A.ANNEAUX, p["angles"]):
            r = centre * rayon
            boite = (centre - r, centre - r, centre + r, centre + r)
            teinte = _lumiere(lumiere, 0.6)
            for k in range(segments):
                debut = angle + k * 360 / segments
                dessin.arc(boite, debut, debut + longueur, fill=teinte, width=round(epaisseur * s))

        for rayon, phase, vitesse, grosseur, sens in self.particules:
            a = phase + sens * vitesse * p["particules"]
            r = centre * rayon * (1 + 0.02 * math.sin(p["temps"] * 0.7 + phase))
            x, y = centre + r * math.cos(a), centre + r * math.sin(a)
            t = grosseur * s
            eclat = 0.45 + 0.4 * math.sin(p["temps"] * 1.3 + phase * 3)
            dessin.ellipse((x - t, y - t, x + t, y + t), fill=_lumiere(lumiere, eclat))

        # Cœur : faux dégradé radial (disques concentriques de plus en plus lumineux).
        r_net = rayon_coeur * s
        # Intensités modérées : le halo éclaire déjà le centre, et trop de lumière
        # saturerait les couleurs (le vert virerait au cyan, l'orange au jaune).
        for part, teinte in ((1.0, _lumiere(couleur, 0.16)), (0.86, _lumiere(couleur, 0.24)),
                             (0.62, _lumiere(_melange(BLANC, couleur, 0.15), 0.28)),
                             (0.34, _lumiere(_melange(BLANC, couleur, 0.4), 0.32))):
            r = r_net * part
            dessin.ellipse((centre - r, centre - r, centre + r, centre + r), fill=teinte)
        return ImageChops.add(fond, net.reduce(s) if s > 1 else net)


class AnimationOrbe:
    """Calcule les images dans son propre fil, au rythme voulu, et garde la dernière."""

    def __init__(self, taille: int):
        self.rendu = RenduOrbe(taille)
        self.source_niveau: Callable[[], float | None] | None = None  # 0..1, ou None
        self._cible = A.ETATS_ORBE["veille"]
        self._courant = self._valeurs(self._cible)
        self._angles = [0.0] * len(A.ANNEAUX)
        self._phase_particules = 0.0
        self._phase_respiration = 0.0
        self._niveau = 0.0
        self._image: Image.Image | None = None
        self._numero = 0  # incrémenté à chaque nouvelle image
        self._verrou = threading.Lock()
        self._en_marche = threading.Event()
        self._arret = False
        self.duree_rendu = 0.0  # moyenne glissante, en secondes
        threading.Thread(target=self._boucle, daemon=True, name="orbe").start()

    @staticmethod
    def _valeurs(style: dict) -> dict:
        amplitude, frequence = style["respiration"]
        return {"couleur": list(_rgb(style["couleur"])), "halo": style["halo"],
                "amplitude": amplitude, "frequence": frequence,
                "anneaux": list(style["anneaux"]), "particules": style["particules"],
                "reactivite": style["reactivite"]}

    def changer_etat(self, etat: str) -> None:
        self._cible = A.ETATS_ORBE[etat]

    def demarrer(self) -> None:
        self._en_marche.set()

    def suspendre(self) -> None:
        self._en_marche.clear()

    def arreter(self) -> None:
        self._arret = True
        self._en_marche.set()

    def derniere_image(self) -> tuple[int, Image.Image | None]:
        with self._verrou:
            return self._numero, self._image

    def _boucle(self) -> None:
        periode = 1 / A.IMAGES_PAR_SECONDE
        precedent = time.perf_counter()
        while True:
            if not self._en_marche.is_set():
                self._en_marche.wait()  # suspendu : aucun calcul
                precedent = time.perf_counter()
            if self._arret:
                return
            debut = time.perf_counter()
            dt = min(0.1, debut - precedent)
            precedent = debut
            image = self.rendu.rendre(self._avancer(dt, debut))
            with self._verrou:
                self._image, self._numero = image, self._numero + 1
            self.duree_rendu = 0.9 * self.duree_rendu + 0.1 * (time.perf_counter() - debut)
            time.sleep(max(0.0, periode - (time.perf_counter() - debut)))

    def _avancer(self, dt: float, temps: float) -> dict:
        """Fait glisser chaque paramètre vers l'état visé, puis avance l'animation."""
        cible, c = self._valeurs(self._cible), self._courant
        k = 1 - math.exp(-dt / (A.DUREE_TRANSITION / 3))
        for nom in ("halo", "amplitude", "frequence", "particules", "reactivite"):
            c[nom] += (cible[nom] - c[nom]) * k
        for liste in ("couleur", "anneaux"):
            c[liste] = [v + (w - v) * k for v, w in zip(c[liste], cible[liste])]

        # Les angles s'accumulent : une vitesse qui change ne fait jamais sauter l'image.
        self._angles = [(a + v * 360 * dt) % 360 for a, v in zip(self._angles, c["anneaux"])]
        self._phase_particules += c["particules"] * 2 * math.pi * dt
        self._phase_respiration += c["frequence"] * 2 * math.pi * dt

        niveau = None
        if c["reactivite"] > 0.01 and self.source_niveau is not None:
            try:
                niveau = self.source_niveau()
            except Exception:
                niveau = None
        if niveau is None:  # volume inconnu : pulsation simulée, plus vive en parole
            niveau = 0.35 + 0.35 * abs(math.sin(temps * 6.5)) * abs(math.sin(temps * 2.1))
        # Montée rapide, descente plus lente : le cœur suit la voix sans trembler.
        douceur = 0.55 if niveau > self._niveau else 0.15
        self._niveau += (niveau - self._niveau) * douceur
        reaction = c["reactivite"] * self._niveau
        echelle = 1 + c["amplitude"] * math.sin(self._phase_respiration) + 0.22 * reaction
        return {"couleur": c["couleur"], "halo": c["halo"] * (1 + 0.3 * reaction),
                "echelle": echelle, "angles": self._angles,
                "particules": self._phase_particules, "temps": temps}


class Orbe(tk.Label):
    """Le widget : affiche les images calculées par AnimationOrbe."""

    def __init__(self, master, echelle_ecran: float = 1.0):
        self.taille = round(A.TAILLE_ORBE * echelle_ecran)
        self._photo = ImageTk.PhotoImage("RGB", (self.taille, self.taille))
        super().__init__(master, image=self._photo, bg=A.FOND_PANNEAU, borderwidth=0,
                         highlightthickness=0)
        self.animation = AnimationOrbe(self.taille)
        self._etat = "veille"
        self._affiche = 0  # numéro de la dernière image affichée
        self.images_affichees = 0
        self._actif = False
        self.reprendre()

    @property
    def etat(self) -> str:
        return self._etat

    @etat.setter
    def etat(self, etat: str) -> None:
        self._etat = etat
        self.animation.changer_etat(etat)

    @property
    def source_niveau(self):
        return self.animation.source_niveau

    @source_niveau.setter
    def source_niveau(self, source) -> None:
        self.animation.source_niveau = source

    def suspendre(self) -> None:
        """Fenêtre cachée : plus aucune image calculée ni affichée."""
        self._actif = False
        self.animation.suspendre()

    def reprendre(self) -> None:
        if not self._actif:
            self._actif = True
            self.animation.demarrer()
            self._afficher()

    def _afficher(self) -> None:
        if not self._actif:
            return
        numero, image = self.animation.derniere_image()
        if image is not None and numero != self._affiche:
            self._affiche = numero
            self._photo.paste(image)
            self.images_affichees += 1
        # Le rythme est donné par le fil de dessin (précis) ; ici on regarde souvent si
        # une image est prête, ce qui ne coûte presque rien. La minuterie de Tk, trop
        # grossière sous Windows (≈ 15 ms), ferait tomber un « 33 ms » à 22 images/s.
        self.after(PERIODE_VERIFICATION, self._afficher)

    def destroy(self) -> None:
        self.animation.arreter()
        super().destroy()
