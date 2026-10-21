"""Fenêtre de Vision (python main.py --gui), avec une icône dans la barre système.

La fenêtre ne fait qu'afficher et transmettre : le cœur (vision.moteur.Moteur) tourne
dans son propre fil, l'écoute du micro dans un autre. Ils publient leurs événements
dans une file que la fenêtre lit toutes les 50 ms. Aucun appel à Claude, à la voix ou
au micro ne passe par le fil de la fenêtre, qui ne se fige donc jamais.

Aucun clic ne déclenche d'action sensible : les boutons Oui / Non ne font qu'envoyer
la réponse « oui » ou « non » à une confirmation que Vision a lui-même demandée.
"""

import math
import queue
import threading
import time
from datetime import datetime
from pathlib import Path

import customtkinter as ctk
import pystray
from PIL import Image, ImageDraw

from vision import config, demarrage
from vision.cerveau import Cerveau
from vision.dates import heure_en_mots, jour_en_mots
from vision.ecoute import EcouteVocale
from vision.moteur import Moteur
from vision.systeme import ecouter_demandes_affichage
from vision.voix import Voix

FICHIER_ICONE = Path(__file__).resolve().parent.parent / "vision.ico"
PERIODE_LECTURE = 50  # ms entre deux lectures de la file d'événements
PERIODE_ANIMATION = 33  # ms, environ 30 images par seconde
PERIODE_AGENDA = 1000  # ms
DUREE_BANDEAU_ALERTE = 15_000  # ms
DELAI_FERMETURE_FORCEE = 15_000  # ms : si le cœur est bloqué (appel à Claude très long)
MOTS_QUITTER = {"quitter", "quit", "exit"}

FOND = "#15171e"
FOND_PANNEAU = "#1d2029"
TEXTE_DISCRET = "#8b93a7"
ETATS = {  # libellé, couleur de l'orbe
    "veille": ("En veille", "#4a78c2"),
    "ecoute": ("Écoute…", "#36d39a"),
    "reflexion": ("Réflexion…", "#a46bff"),
    "parole": ("Parole…", "#ffb44d"),
    "chargement": ("Chargement…", "#8b93a7"),
}
# Pastille de l'icône de la barre système (sans pastille : micro fermé)
COULEURS_BARRE = {"chargement": "#8b93a7", "ouvert": "#36d39a", "muet": "#ffb44d",
                  "erreur": "#ff5c5c"}
# Pulsation de l'orbe : amplitude (px) et vitesse (rad/s)
PULSATIONS = {"veille": (3, 1.2), "ecoute": (9, 5.0), "reflexion": (3, 2.5), "parole": (11, 8.0),
              "chargement": (4, 3.0)}


def _melanger(couleur: str, fond: str, part: float) -> str:
    """Couleur intermédiaire entre `fond` (part 0) et `couleur` (part 1)."""
    a = [int(couleur[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(fond[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(y + (x - y) * part):02x}" for x, y in zip(a, b))


class Orbe(ctk.CTkCanvas):
    """Orbe animé : sa couleur et sa pulsation indiquent l'état de Vision."""

    TAILLE = 220
    RAYON = 50

    def __init__(self, master):
        super().__init__(master, width=self.TAILLE, height=self.TAILLE, bg=FOND_PANNEAU,
                         highlightthickness=0)
        self.etat = "veille"
        self._halos = [self.create_oval(0, 0, 0, 0, outline="") for _ in range(4)]
        self._coeur = self.create_oval(0, 0, 0, 0, outline="")
        self._reflet = self.create_oval(0, 0, 0, 0, outline="")
        self._arc = self.create_arc(0, 0, 0, 0, style="arc", width=4, extent=100)
        self._actif = True
        self._animer()

    def suspendre(self) -> None:
        """Fenêtre cachée : plus aucune image calculée."""
        self._actif = False

    def reprendre(self) -> None:
        if not self._actif:
            self._actif = True
            self._animer()

    def _cercle(self, element, rayon: float) -> None:
        c = self.TAILLE / 2
        self.coords(element, c - rayon, c - rayon, c + rayon, c + rayon)

    def _animer(self) -> None:
        if not self._actif:
            return
        t = time.monotonic()
        couleur = ETATS[self.etat][1]
        amplitude, vitesse = PULSATIONS[self.etat]
        onde = abs(math.sin(t * vitesse)) if self.etat == "parole" else math.sin(t * vitesse)
        rayon = self.RAYON + amplitude * onde
        for i, halo in enumerate(self._halos):  # du plus grand au plus petit
            ecart = (4 - i) * 11 * (1 + 0.12 * onde)
            self._cercle(halo, rayon + ecart)
            self.itemconfig(halo, fill=_melanger(couleur, FOND_PANNEAU, 0.08 + 0.07 * i))
        self._cercle(self._coeur, rayon)
        self.itemconfig(self._coeur, fill=couleur)
        self._cercle(self._reflet, rayon * 0.55)
        self.itemconfig(self._reflet, fill=_melanger("#ffffff", couleur, 0.18))
        if self.etat == "reflexion":  # arc qui tourne autour de l'orbe
            self._cercle(self._arc, rayon + 30)
            self.itemconfig(self._arc, state="normal", outline=_melanger("#ffffff", couleur, 0.5),
                            start=(t * 240) % 360)
        else:
            self.itemconfig(self._arc, state="hidden")
        self.after(PERIODE_ANIMATION, self._animer)


class FenetreVision(ctk.CTk):
    def __init__(self, cerveau: Cerveau, voix: Voix | None, vocal: bool, muet: bool,
                 cachee: bool = False):
        super().__init__()
        if cachee:  # --demarrage : directement dans la barre système, sans clignotement
            self.withdraw()
        self.evenements: queue.Queue = queue.Queue()
        self.moteur = Moteur(cerveau, voix, self._publier, muet=muet)
        self.ecoute = EcouteVocale(self.moteur, self._publier, config.MOT_EVEIL,
                                   config.WHISPER_MODELE, config.WHISPER_DEVICE,
                                   config.WHISPER_COMPUTE)
        self._fermee = False
        self._deja_masquee = cachee
        self._agenda_affiche = None
        self._bandeau_id = None
        self.etat_ecoute = "ferme"  # chargement, ouvert, ferme ou erreur
        self.etat_coeur = "veille"
        self._etat_barre = None

        self.title("Vision")
        self.geometry("1000x660")
        self.minsize(820, 520)
        self.configure(fg_color=FOND)
        if FICHIER_ICONE.exists():
            # CustomTkinter impose son icône peu après l'ouverture : on passe après lui.
            self.after(300, lambda: self.iconbitmap(str(FICHIER_ICONE)))
        self._construire(muet)
        if cachee:
            self.orbe.suspendre()
        self.protocol("WM_DELETE_WINDOW", self.masquer)
        self.icone = self._creer_icone_barre()
        self._actualiser_barre()
        # Une deuxième instance lancée (raccourci, menu Démarrer...) ramène cette fenêtre.
        ecouter_demandes_affichage(lambda: self._publier("barre", "afficher"))
        print("Fenêtre prête" + (", réduite dans la barre système." if cachee else "."))

        threading.Thread(target=self.moteur.boucle, daemon=True, name="coeur").start()
        if vocal:
            self.mode.set("Voix")
            self._changer_mode("Voix")
        self.after(PERIODE_LECTURE, self._lire_evenements)
        self._actualiser_agenda()

    # --- Construction ----------------------------------------------------------------

    def _construire(self, muet: bool) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        gauche = ctk.CTkFrame(self, fg_color=FOND_PANNEAU, corner_radius=12, width=280)
        gauche.grid(row=0, column=0, sticky="nsw", padx=(12, 6), pady=12)
        gauche.grid_propagate(False)
        gauche.grid_columnconfigure(0, weight=1)
        gauche.grid_rowconfigure(6, weight=1)

        self.orbe = Orbe(gauche)
        self.orbe.grid(row=0, column=0, pady=(16, 0))
        self.libelle_etat = ctk.CTkLabel(gauche, text="En veille", text_color=TEXTE_DISCRET)
        self.libelle_etat.grid(row=1, column=0, pady=(0, 12))

        self.mode = ctk.CTkSegmentedButton(gauche, values=["Texte", "Voix"],
                                           command=self._changer_mode)
        self.mode.set("Texte")
        self.mode.grid(row=2, column=0, padx=16, pady=4, sticky="ew")
        commandes = ctk.CTkFrame(gauche, fg_color="transparent")
        commandes.grid(row=3, column=0, padx=16, pady=4, sticky="ew")
        commandes.grid_columnconfigure((0, 1), weight=1)
        self.interrupteur_muet = ctk.CTkSwitch(commandes, text="Muet", command=self._changer_muet)
        if muet:
            self.interrupteur_muet.select()
        self.interrupteur_muet.grid(row=0, column=0, sticky="w")
        ctk.CTkButton(commandes, text="Stop parole", width=110,
                      command=self.moteur.interrompre_parole).grid(row=0, column=1, sticky="e")

        ctk.CTkLabel(gauche, text="Minuteurs, alarmes et rappels",
                     font=ctk.CTkFont(weight="bold")).grid(row=5, column=0, padx=16,
                                                           pady=(16, 4), sticky="w")
        self.agenda = ctk.CTkTextbox(gauche, fg_color=FOND, wrap="word", state="disabled")
        self.agenda.grid(row=6, column=0, padx=16, pady=(0, 16), sticky="nsew")

        droite = ctk.CTkFrame(self, fg_color="transparent")
        droite.grid(row=0, column=1, sticky="nsew", padx=(6, 12), pady=12)
        droite.grid_columnconfigure(0, weight=1)
        droite.grid_rowconfigure(1, weight=1)

        self.bandeau = ctk.CTkLabel(droite, text="", fg_color="#5a3a12", text_color="#ffd9a0",
                                    corner_radius=8, height=36)
        self.historique = ctk.CTkTextbox(droite, fg_color=FOND_PANNEAU, wrap="word",
                                         state="disabled", corner_radius=12)
        self.historique.grid(row=1, column=0, sticky="nsew")
        for etiquette, couleur in (("nom_vous", "#7fb2ff"), ("nom_vision", "#ffb44d"),
                                   ("alerte", "#ffb44d"), ("info", TEXTE_DISCRET)):
            self.historique.tag_config(etiquette, foreground=couleur)

        self.barre_confirmation = ctk.CTkFrame(droite, fg_color="#2a2440", corner_radius=10)
        self.barre_confirmation.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.barre_confirmation, text="Vision attend votre confirmation :"
                     ).grid(row=0, column=0, padx=12, pady=8, sticky="w")
        self.bouton_oui = ctk.CTkButton(self.barre_confirmation, text="Oui", width=80,
                                        command=lambda: self._repondre_confirmation(True))
        self.bouton_oui.grid(row=0, column=1, padx=4, pady=8)
        self.bouton_non = ctk.CTkButton(self.barre_confirmation, text="Non", width=80,
                                        fg_color="#444a5a", hover_color="#555c70",
                                        command=lambda: self._repondre_confirmation(False))
        self.bouton_non.grid(row=0, column=2, padx=(4, 12), pady=8)

        saisie = ctk.CTkFrame(droite, fg_color="transparent")
        saisie.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        saisie.grid_columnconfigure(0, weight=1)
        self.champ = ctk.CTkEntry(saisie, placeholder_text="Écrivez à Vision…", height=38)
        self.champ.grid(row=0, column=0, sticky="ew")
        self.champ.bind("<Return>", lambda _: self._envoyer())
        ctk.CTkButton(saisie, text="Envoyer", width=100, height=38,
                      command=self._envoyer).grid(row=0, column=1, padx=(8, 0))
        self.champ.focus_set()

    def _creer_icone_barre(self) -> pystray.Icon:
        self._images_barre = _images_barre()
        # Les clics sur l'icône arrivent dans le fil de pystray : ils passent par la file.
        # L'état de la case « Lancer avec Windows » est relu à chaque ouverture du menu :
        # il reflète toujours la présence réelle du raccourci.
        menu = pystray.Menu(
            pystray.MenuItem("Afficher Vision", lambda: self._publier("barre", "afficher"),
                             default=True),
            pystray.MenuItem("Lancer avec Windows", lambda: self._publier("barre", "demarrage"),
                             checked=lambda _: demarrage.est_installe()),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quitter Vision", lambda: self._publier("barre", "quitter")),
        )
        icone = pystray.Icon("Vision", self._images_barre["ferme"], "Vision", menu)
        icone.run_detached()
        return icone

    def _actualiser_barre(self) -> None:
        """Icône et infobulle de la barre système selon l'état du micro et de la voix."""
        if self.etat_ecoute in ("erreur", "chargement"):
            etat = self.etat_ecoute
        elif self.moteur.muet:
            etat = "muet"
        else:
            etat = "ouvert" if self.etat_ecoute == "ouvert" else "ferme"
        micro = {"chargement": "micro en cours d'ouverture", "ouvert": "micro ouvert, à l'écoute",
                 "ferme": "micro fermé", "erreur": "micro indisponible"}[self.etat_ecoute]
        infobulle = f"Vision : {micro}" + (" ; muet" if self.moteur.muet else "")
        if (etat, infobulle) != self._etat_barre:
            self._etat_barre = (etat, infobulle)
            self.icone.icon = self._images_barre[etat]
            self.icone.title = infobulle

    def _basculer_demarrage(self) -> None:
        """Interrupteur « Lancer avec Windows » du menu de l'icône (demande explicite)."""
        try:
            if demarrage.est_installe():
                demarrage.retirer()
                self._ecrire(None, "Vision ne se lancera plus avec Windows.", "info")
            else:
                demarrage.installer()
                self._ecrire(None, "Vision se lancera avec Windows, réduit dans la barre "
                                   "système.", "info")
        except OSError as erreur:
            self._ecrire(None, f"Lancement avec Windows : échec ({erreur}).", "info")
        self.icone.update_menu()

    # --- Événements (fil de la fenêtre uniquement) ------------------------------------

    def _publier(self, genre: str, contenu) -> None:
        """Seul point d'entrée des autres fils : une file, sûre entre fils."""
        self.evenements.put((genre, contenu))

    def _lire_evenements(self) -> None:
        for _ in range(200):  # borne : la fenêtre reste réactive même en rafale
            try:
                genre, contenu = self.evenements.get_nowait()
            except queue.Empty:
                break
            self._traiter(genre, contenu)
            if self._fermee:
                return
        self.after(PERIODE_LECTURE, self._lire_evenements)

    def _traiter(self, genre: str, contenu) -> None:
        if genre == "etat":
            self.etat_coeur = contenu
            self._actualiser_etat()
        elif genre == "vous":
            self._ecrire("Vous", contenu, "nom_vous")
        elif genre == "vision":
            self._ecrire("Vision", contenu, "nom_vision")
        elif genre == "alerte":
            self._ecrire("Alerte", contenu, "alerte")
            self._montrer_bandeau(contenu)
        elif genre == "info":
            self._ecrire(None, contenu.strip(), "info")
        elif genre == "confirmation":
            if contenu:
                self.barre_confirmation.grid(row=2, column=0, sticky="ew", pady=(8, 0))
            else:
                self.barre_confirmation.grid_remove()
        elif genre == "ecoute":
            self.etat_ecoute = contenu
            self.mode.set("Voix" if contenu in ("chargement", "ouvert") else "Texte")
            self._actualiser_etat()
            self._actualiser_barre()
        elif genre == "barre":
            {"afficher": self.afficher, "quitter": self.quitter,
             "demarrage": self._basculer_demarrage}[contenu]()
        elif genre == "fin":
            self._fermer()

    def _actualiser_etat(self) -> None:
        """Orbe et libellé : l'état du cœur, ou « chargement » tant que le micro s'ouvre."""
        etat = self.etat_coeur
        if etat == "veille" and self.etat_ecoute == "chargement":
            etat = "chargement"
        self.orbe.etat = etat
        libelle = ETATS[etat][0]
        if etat == "veille" and self.etat_ecoute == "ouvert":
            libelle = f"En veille, dites « {config.MOT_EVEIL.capitalize()} »"
        elif etat == "veille" and self.etat_ecoute == "erreur":
            libelle = "Micro indisponible"
        self.libelle_etat.configure(text=libelle)

    def _ecrire(self, nom: str | None, texte: str, etiquette: str) -> None:
        self.historique.configure(state="normal")
        if nom:
            self.historique.insert("end", f"{nom} : ", etiquette)
            self.historique.insert("end", f"{texte}\n\n", "alerte" if etiquette == "alerte" else ())
        else:
            self.historique.insert("end", f"{texte}\n\n", etiquette)
        self.historique.configure(state="disabled")
        self.historique.see("end")

    def _montrer_bandeau(self, texte: str) -> None:
        self.bandeau.configure(text=f"Alerte : {texte}")
        self.bandeau.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        if self._bandeau_id:
            self.after_cancel(self._bandeau_id)
        self._bandeau_id = self.after(DUREE_BANDEAU_ALERTE, self.bandeau.grid_remove)

    def _actualiser_agenda(self) -> None:
        """Toutes les secondes : le décompte avance même pendant que Vision réfléchit."""
        if self._fermee:
            return
        self._afficher_agenda(self.moteur.agenda())
        self.after(PERIODE_AGENDA, self._actualiser_agenda)

    def _afficher_agenda(self, elements: list[dict]) -> None:
        maintenant = datetime.now()
        lignes = []
        for e in elements:
            libelle = f" « {e['libelle']} »" if e["libelle"] and e["type"] != "rappel" else ""
            echeance = e["echeance"]
            if e["type"] == "minuteur":
                reste = max(0, int((echeance - maintenant).total_seconds()))
                h, reste = divmod(reste, 3600)
                quand = f"{h}:{reste // 60:02d}:{reste % 60:02d}" if h else f"{reste // 60}:{reste % 60:02d}"
                lignes.append(f"Minuteur{libelle}\n   reste {quand}")
            else:
                ecart = (echeance.date() - maintenant.date()).days
                jour = {0: "aujourd'hui", 1: "demain"}.get(ecart, jour_en_mots(echeance))
                titre = "Alarme" if e["type"] == "alarme" else "Rappel"
                suite = f" : {e['libelle']}" if e["type"] == "rappel" else libelle
                lignes.append(f"{titre}, {jour} à {heure_en_mots(echeance)}\n   {suite.lstrip(' :')}"
                              if suite else f"{titre}, {jour} à {heure_en_mots(echeance)}")
        texte = "\n\n".join(lignes) or "Rien de prévu."
        if texte != self._agenda_affiche:  # évite de redessiner à l'identique
            self._agenda_affiche = texte
            self.agenda.configure(state="normal")
            self.agenda.delete("1.0", "end")
            self.agenda.insert("end", texte)
            self.agenda.configure(state="disabled")

    # --- Actions de l'utilisateur ----------------------------------------------------

    def _envoyer(self) -> None:
        texte = self.champ.get().strip()
        if not texte:
            return
        self.champ.delete(0, "end")
        if texte.lower().strip(" .!") in MOTS_QUITTER:
            self.quitter()
        else:
            self.moteur.demander(texte)

    def _repondre_confirmation(self, oui: bool) -> None:
        # Un clic ne supprime rien par lui-même : il répond à la question de Vision,
        # exactement comme si on avait tapé ou dit « oui » ou « non ».
        self.barre_confirmation.grid_remove()
        self.moteur.demander("Oui, je confirme." if oui else "Non, n'efface rien.")

    def _changer_mode(self, valeur: str) -> None:
        if valeur == "Voix":
            self.ecoute.demarrer(message_pret=(
                f"Micro ouvert. Dites « {config.MOT_EVEIL.capitalize()}, ... »."))
        else:
            self.ecoute.arreter()
            self._ecrire(None, "Micro coupé : écrivez à Vision.", "info")

    def _changer_muet(self) -> None:
        self.moteur.muet = bool(self.interrupteur_muet.get()) or self.moteur.voix is None
        if self.moteur.muet:
            self.moteur.interrompre_parole()
        self._actualiser_barre()

    def masquer(self) -> None:
        """La croix réduit Vision dans la barre système, sans l'arrêter."""
        self.withdraw()
        self.orbe.suspendre()  # aucune image calculée tant que la fenêtre est cachée
        if not self._deja_masquee:
            self._deja_masquee = True
            self._ecrire(None, "Vision continue en arrière-plan : icône près de l'horloge, "
                               "clic droit pour afficher ou quitter.", "info")

    def afficher(self) -> None:
        self.deiconify()
        self.orbe.reprendre()
        self.lift()
        # Passage bref au premier plan absolu : sinon Windows se contente parfois de
        # faire clignoter le bouton de la barre des tâches.
        self.attributes("-topmost", True)
        self.after(300, lambda: self.attributes("-topmost", False))
        self.focus_force()

    def quitter(self) -> None:
        self.moteur.quitter()  # Vision dit au revoir, puis publie « fin »
        self.after(DELAI_FERMETURE_FORCEE, self._fermer)

    def _fermer(self) -> None:
        if self._fermee:
            return
        self._fermee = True
        self.ecoute.arreter()
        self.icone.stop()
        self.destroy()


def _images_barre() -> dict[str, Image.Image]:
    """Icône de la barre système pour chaque état : celle de Vision et une pastille."""
    if FICHIER_ICONE.exists():
        base = Image.open(FICHIER_ICONE).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
    else:
        base = Image.new("RGBA", (64, 64))
        ImageDraw.Draw(base).ellipse((4, 4, 60, 60), fill=ETATS["veille"][1])
    images = {"ferme": base}
    for etat, couleur in COULEURS_BARRE.items():
        image = base.copy()
        ImageDraw.Draw(image).ellipse((36, 36, 63, 63), fill=couleur, outline="#000000", width=3)
        images[etat] = image
    return images


def lancer_interface(cerveau: Cerveau, voix: Voix | None, vocal: bool, muet: bool,
                     cachee: bool = False) -> None:
    ctk.set_appearance_mode("dark")
    FenetreVision(cerveau, voix, vocal, muet, cachee).mainloop()
