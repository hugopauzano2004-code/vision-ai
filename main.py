"""Point d'entrée de Vision.

    python main.py          # mode vocal : dites « Vision, ... »
    python main.py --texte  # mode clavier, pratique pour tester sans micro
    pythonw main.py         # mode vocal sans console (raccourci du Bureau)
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
    sys.stdout = sys.stderr = open(FICHIER_JOURNAL, "w", encoding="utf-8", buffering=1)
# .env, derniere_photo.jpg... sont cherchés à côté de main.py, d'où qu'on le lance.
os.chdir(DOSSIER)

import argparse  # noqa: E402
import time  # noqa: E402

import anthropic  # noqa: E402

from vision import config  # noqa: E402
from vision.camera import Camera  # noqa: E402
from vision.cerveau import Cerveau  # noqa: E402
from vision.spotify import Spotify  # noqa: E402
from vision.systeme import (  # noqa: E402
    afficher_message,
    surveiller_raccourci,
    verrouiller_instance_unique,
)
from vision.voix import Voix  # noqa: E402

DELAI_COMMANDE = 8.0  # secondes pour parler après un « Vision » seul
MOTS_QUITTER = {"quitter", "quit", "exit", "stop"}  # à taper seuls en mode texte
MESSAGE_AU_REVOIR = "À bientôt !"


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


def demander(cerveau: Cerveau, texte: str) -> str:
    try:
        return cerveau.repondre(texte)
    except anthropic.AuthenticationError:
        return "Ma clé d'accès à l'API est invalide. Vérifiez le fichier point env."
    except anthropic.RateLimitError:
        return "Je suis momentanément surchargé, réessayez dans un instant."
    except anthropic.APIConnectionError:
        return "Je n'arrive pas à me connecter. Vérifiez votre connexion internet."
    except anthropic.APIStatusError as erreur:
        print(f"  [erreur API] {erreur.status_code} : {erreur.message}")
        return "Une erreur est survenue côté serveur."


def mode_texte(cerveau: Cerveau, voix: Voix | None) -> None:
    print(f"Mode texte. Tapez votre message ; pour fermer Vision : « quitter », « exit », "
          f"« stop », Ctrl+C ou {config.RACCOURCI_ARRET.upper()}.")
    while True:
        texte = input("\nVous : ").strip()
        if not texte:
            continue
        if texte.lower().strip(" .!") in MOTS_QUITTER:
            au_revoir(voix)
            return
        reponse = demander(cerveau, texte)
        print(f"Vision : {reponse}")
        if voix:
            voix.dire(reponse)
        cerveau.executer_actions_differees()
        if cerveau.arret_demande:
            return


def mode_vocal(cerveau: Cerveau, voix: Voix) -> None:
    from vision.ecoute import Oreille, chercher_commande

    print(f"Chargement de Whisper ({config.WHISPER_MODELE})...")
    oreille = Oreille(config.WHISPER_MODELE, config.WHISPER_DEVICE, config.WHISPER_COMPUTE)
    print("Calibrage du micro, restez silencieux une seconde...")
    oreille.demarrer()
    print(f"Prêt. Dites « {config.MOT_EVEIL.capitalize()}, ... » ; pour fermer Vision : "
          f"« {config.MOT_EVEIL.capitalize()}, éteins-toi », {config.RACCOURCI_ARRET.upper()} "
          f"ou Ctrl+C dans ce terminal.")

    def parler(texte: str) -> None:
        print(f"Vision : {texte}")
        oreille.pause()  # sinon Vision s'entend parler
        voix.dire(texte)
        oreille.reprendre()

    parler("Bonjour, je suis prêt.")
    ecoute_active_jusqua = 0.0
    try:
        while True:
            segments = oreille.transcrire(oreille.attendre_phrase())
            texte = " ".join(segments)
            if not texte:
                continue

            if time.monotonic() < ecoute_active_jusqua:
                commande = texte
            else:
                commande = chercher_commande(segments, config.MOT_EVEIL)
                if commande is None:
                    print(f"  (ignoré) {texte}")
                    continue
            ecoute_active_jusqua = 0.0

            if not commande:
                parler("Oui ?")
                ecoute_active_jusqua = time.monotonic() + DELAI_COMMANDE
                continue

            print(f"Vous : {commande}")
            oreille.pause()
            parler(demander(cerveau, commande))
            cerveau.executer_actions_differees()
            if cerveau.arret_demande:
                return
    finally:
        oreille.arreter()


def main() -> None:
    parser = argparse.ArgumentParser(description="Vision, assistant vocal qui voit.")
    parser.add_argument("--texte", action="store_true", help="dialoguer au clavier")
    parser.add_argument("--muet", action="store_true", help="en mode texte, ne pas lire les réponses")
    args = parser.parse_args()

    # Le verrou doit rester en mémoire tant que Vision tourne.
    verrou = None
    if not args.texte:
        verrou = verrouiller_instance_unique()
        if verrou is None:
            message = (
                "Vision est déjà lancé. Pour l'arrêter : dites « Vision, éteins-toi » "
                f"ou appuyez sur {config.RACCOURCI_ARRET.upper()}."
            )
            if SANS_CONSOLE:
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
    if not (args.texte and args.muet):
        voix = Voix(config.VOIX, config.VOIX_DEBIT, config.VOIX_HAUTEUR, config.VOIX_SECOURS)

    if not surveiller_raccourci(config.RACCOURCI_ARRET, lambda: fermer_immediatement(voix)):
        print(f"  [raccourci] {config.RACCOURCI_ARRET} est déjà pris, par un autre Vision "
              "ouvert ou une autre application (dans ce cas, changez RACCOURCI_ARRET dans .env).")
    try:
        if args.texte:
            mode_texte(cerveau, voix)
        else:
            mode_vocal(cerveau, voix)
        # Arrêt à la voix ou par écrit : Vision a déjà dit au revoir.
    except (KeyboardInterrupt, EOFError):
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
