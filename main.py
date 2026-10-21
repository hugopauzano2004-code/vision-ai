"""Point d'entrée de Vision.

    python main.py          # mode vocal : dites « Vision, ... »
    python main.py --texte  # mode clavier, pratique pour tester sans micro
    python main.py --gui    # fenêtre (ajoutez --texte pour démarrer sans le micro)
    pythonw main.py         # mode vocal sans console (raccourci du Bureau)
    python main.py --installer-demarrage   # lancer Vision avec Windows, réduit dans la barre système
    python main.py --retirer-demarrage

Les trois interfaces s'appuient sur le même cœur, vision/moteur.py.
"""

import os
import sys
import traceback
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
FICHIER_JOURNAL = DOSSIER / "vision.log"
# Lancé par pythonw.exe (raccourci du Bureau), il n'y a pas de console : les messages
# vont dans vision.log. À faire avant les autres imports, dont certains écrivent déjà.
SANS_CONSOLE = sys.stdout is None
if SANS_CONSOLE:
    from vision.journal import journaliser_dans  # horodaté, avec rotation

    journaliser_dans(FICHIER_JOURNAL)
    print(f"--- Démarrage de Vision : {' '.join(sys.argv[1:]) or '(mode vocal)'}")
# .env, derniere_photo.jpg... sont cherchés à côté de main.py, d'où qu'on le lance.
os.chdir(DOSSIER)

import argparse  # noqa: E402
import threading  # noqa: E402

from vision import config, demarrage  # noqa: E402
from vision.camera import Camera  # noqa: E402
from vision.cerveau import Cerveau  # noqa: E402
from vision.ecoute import EcouteVocale  # noqa: E402
from vision.journal import sortie_redirigee  # noqa: E402
from vision.moteur import MESSAGE_AU_REVOIR, Moteur  # noqa: E402
from vision.spotify import Spotify  # noqa: E402
from vision.systeme import (  # noqa: E402
    afficher_message,
    demander_affichage,
    surveiller_raccourci,
    verrouiller_instance_unique,
)
from vision.voix import Voix  # noqa: E402

MOTS_QUITTER = {"quitter", "quit", "exit", "stop"}  # à taper seuls en mode texte


def au_revoir(voix: Voix | None) -> None:
    print(f"\nVision : {MESSAGE_AU_REVOIR}")
    if voix:
        voix.interrompre()  # coupe une éventuelle phrase en cours
        try:
            voix.dire(MESSAGE_AU_REVOIR)
        except Exception:
            pass  # on ferme de toute façon


def fermer_immediatement(voix: Voix | None) -> None:
    """Appelé par le raccourci clavier, depuis un autre thread.

    Vision peut être en train d'écouter, de parler ou d'attendre Claude : on ne peut
    pas attendre qu'il ait fini. Windows libère le micro et le verrou à la sortie.
    """
    au_revoir(voix)
    sys.stdout.flush()
    os._exit(0)


class AffichageTerminal:
    """Affiche dans la console les événements publiés par le cœur."""

    def __init__(self, vocal: bool):
        self.vocal = vocal
        self.en_saisie = False  # « Vous : » est affiché et attend une ligne

    def __call__(self, genre: str, contenu) -> None:
        if genre == "vous" and self.vocal:  # au clavier, la ligne tapée est déjà visible
            print(f"Vous : {contenu}")
        elif genre == "vision":
            print(f"Vision : {contenu}")
        elif genre == "alerte":
            print(f"\n[ALERTE] Vision : {contenu}", flush=True)
            if self.en_saisie:
                print("\nVous : ", end="", flush=True)
        elif genre == "info":
            print(contenu)
        elif genre == "erreur_voix" and not sortie_redirigee():  # sinon déjà dans vision.log
            print(f"  [voix] {contenu}")


def mode_texte(moteur: Moteur, affichage: AffichageTerminal) -> None:
    print(f"Mode texte. Tapez votre message ; pour fermer Vision : « quitter », « exit », "
          f"« stop », Ctrl+C ou {config.RACCOURCI_ARRET.upper()}.")

    # Le clavier est lu dans un autre fil pour que les minuteurs puissent sonner
    # pendant qu'on tape. Il n'affiche « Vous : » qu'une fois la réponse précédente donnée.
    def lire_clavier() -> None:
        moteur.pret.wait()  # après le bilan de démarrage
        while not moteur.termine.is_set():
            affichage.en_saisie = True
            try:
                ligne = input("\nVous : ")
            except (EOFError, OSError):
                moteur.quitter()
                return
            finally:
                affichage.en_saisie = False
            texte = ligne.strip()
            if not texte:
                continue
            if texte.lower().strip(" .!") in MOTS_QUITTER:
                moteur.quitter()
                return
            fait = moteur.demander(texte)
            while not fait.wait(0.2) and not moteur.termine.is_set():
                pass

    threading.Thread(target=lire_clavier, daemon=True, name="clavier").start()
    moteur.boucle(bilan=True)


def mode_vocal(moteur: Moteur, ecoute: EcouteVocale) -> None:
    eveil = config.MOT_EVEIL.capitalize()
    ecoute.demarrer(saluer=True, message_pret=(
        f"Prêt. Dites « {eveil}, ... » ; pour fermer Vision : « {eveil}, éteins-toi », "
        f"{config.RACCOURCI_ARRET.upper()} ou Ctrl+C dans ce terminal."))
    moteur.boucle(bilan=False)  # l'écoute demande le bilan après « Bonjour, je suis prêt. »
    ecoute.arreter()


def main() -> None:
    parser = argparse.ArgumentParser(description="Vision, assistant vocal qui voit.")
    parser.add_argument("--texte", action="store_true",
                        help="dialoguer au clavier (avec --gui : démarrer sans le micro)")
    parser.add_argument("--muet", action="store_true",
                        help="en mode texte, ne pas lire les réponses (avec --gui : « Muet » coché)")
    parser.add_argument("--gui", action="store_true", help="ouvrir la fenêtre de Vision")
    parser.add_argument("--demarrage", action="store_true",
                        help="fenêtre cachée, Vision réduit dans la barre système (implique --gui)")
    parser.add_argument("--installer-demarrage", action="store_true",
                        help="lancer Vision avec Windows (raccourci dans le dossier Démarrage)")
    parser.add_argument("--retirer-demarrage", action="store_true",
                        help="ne plus lancer Vision avec Windows")
    args = parser.parse_args()
    args.gui = args.gui or args.demarrage

    if args.installer_demarrage or args.retirer_demarrage:
        if args.installer_demarrage:
            message = f"Vision se lancera avec Windows, réduit dans la barre système.\n({demarrage.installer()})"
        else:
            message = ("Vision ne se lancera plus avec Windows." if demarrage.retirer()
                       else "Le lancement avec Windows n'était pas activé.")
        if SANS_CONSOLE:
            afficher_message(message)
        else:
            print(message)
        return

    # Le verrou doit rester en mémoire tant que Vision tourne.
    verrou = None
    if args.gui or not args.texte:
        verrou = verrouiller_instance_unique()
        if verrou is None:
            # Une fenêtre Vision existe déjà : on la ramène au premier plan, sans en
            # ouvrir une deuxième.
            if demander_affichage():
                print("Vision est déjà lancé : sa fenêtre a été ramenée au premier plan.")
                return
            message = (
                "Vision est déjà lancé. Pour l'arrêter : dites « Vision, éteins-toi » "
                f"ou appuyez sur {config.RACCOURCI_ARRET.upper()}."
            )
            if SANS_CONSOLE or args.gui:
                afficher_message(message)
            else:
                print(message)
            return

    spotify = None
    if config.SPOTIFY_CLIENT_ID and config.SPOTIFY_CLIENT_SECRET:
        spotify = Spotify(
            config.SPOTIFY_CLIENT_ID, config.SPOTIFY_CLIENT_SECRET, config.SPOTIFY_REDIRECT_URI
        )
    cerveau = Cerveau(
        Camera(config.CAMERA_INDEX), config.MODELE_CLAUDE, config.EFFORT, config.VILLE, spotify
    )
    voix = None
    # Dans la fenêtre, la voix reste disponible : --muet ne fait que cocher « Muet ».
    if args.gui or not (args.texte and args.muet):
        voix = Voix(config.VOIX, config.VOIX_DEBIT, config.VOIX_HAUTEUR, config.VOIX_SECOURS)

    if not surveiller_raccourci(config.RACCOURCI_ARRET, lambda: fermer_immediatement(voix)):
        print(f"  [raccourci] {config.RACCOURCI_ARRET} est déjà pris, par un autre Vision "
              "ouvert ou une autre application (dans ce cas, changez RACCOURCI_ARRET dans .env).")

    if args.gui:
        from vision.interface import lancer_interface  # CustomTkinter, seulement pour --gui

        lancer_interface(cerveau, voix, vocal=not args.texte, muet=args.muet,
                         cachee=args.demarrage)
        return

    affichage = AffichageTerminal(vocal=not args.texte)
    moteur = Moteur(cerveau, voix, affichage)  # sans voix (--texte --muet), le cœur se tait
    try:
        if args.texte:
            mode_texte(moteur, affichage)
        else:
            ecoute = EcouteVocale(moteur, affichage, config.MOT_EVEIL, config.WHISPER_MODELE,
                                  config.WHISPER_DEVICE, config.WHISPER_COMPUTE)
            mode_vocal(moteur, ecoute)
        # Arrêt à la voix ou par écrit : Vision a déjà dit au revoir.
    except KeyboardInterrupt:
        au_revoir(voix)


if __name__ == "__main__":
    try:
        main()
    except Exception as erreur:
        traceback.print_exc()
        if SANS_CONSOLE:
            # Sans console, une erreur passerait inaperçue : on la signale.
            afficher_message(
                f"Vision s'est arrêté à cause d'une erreur :\n{erreur}\n\n"
                f"Détails dans {FICHIER_JOURNAL}",
                erreur=True,
            )
        sys.exit(1)
