"""Le cœur de Vision, commun au terminal (texte ou voix) et à la fenêtre (--gui).

Un seul fil exécute le cœur : il reçoit les demandes par une file (texte tapé, phrase
entendue, clic), appelle Claude, fait parler Vision et annonce les échéances. Les
interfaces ne font que déposer des demandes et afficher les événements publiés par
`publier(genre, contenu)` :

    etat          "veille", "ecoute", "reflexion" ou "parole"
    vous          ce que l'utilisateur a dit ou tapé
    vision        une réponse de Vision
    alerte        un minuteur, une alarme ou un rappel arrivé à échéance
    info          un message de service (chargement, phrase ignorée...)
    confirmation  True quand une suppression attend le « oui » de l'utilisateur
    erreur_voix   une phrase n'a pu être lue à voix haute (aussi écrite dans vision.log)
    ecoute        état du micro (vision.ecoute) : "chargement", "ouvert", "ferme" ou "erreur"
    fin           Vision s'arrête

Les minuteurs, alarmes et rappels actifs se lisent à tout moment avec `agenda()`.
"""

import queue
import threading
import time
from collections.abc import Callable
from datetime import datetime

import anthropic

from vision.cerveau import Cerveau
from vision.rappels import FORMAT as FORMAT_RAPPEL
from vision.journal import consigner
from vision.systeme import initialiser_com, liberer_com, notifier
from vision.voix import Voix, sonner

MESSAGE_AU_REVOIR = "À bientôt !"
DELAI_REPONSE_LIBRE = 8.0  # secondes pour parler sans mot d'éveil après « Oui ? » ou une question


class Moteur:
    def __init__(self, cerveau: Cerveau, voix: Voix | None,
                 publier: Callable[[str, object], None], muet: bool = False):
        self.cerveau = cerveau
        self.voix = voix
        self.publier = publier
        self.muet = muet or voix is None  # modifiable à tout moment (bouton muet)
        self._demandes: queue.Queue = queue.Queue()
        # Branchés par l'écoute vocale : couper le micro pendant que Vision parle ou sonne.
        self.avant_parole: Callable[[], None] = lambda: None
        self.apres_parole: Callable[[], None] = lambda: None
        self.ecoute_active = False  # le micro est-il ouvert ?
        self.ecoute_libre_jusqua = 0.0  # avant cet instant, pas besoin du mot d'éveil
        self.pret = threading.Event()  # bilan de démarrage fait
        self.termine = threading.Event()

    # --- Appelable depuis n'importe quel fil -------------------------------------------

    def demander(self, texte: str) -> threading.Event:
        """Message de l'utilisateur ; l'événement renvoyé est levé une fois traité."""
        return self._deposer("texte", texte)

    def reveiller(self) -> threading.Event:
        """« Vision » prononcé seul."""
        return self._deposer("eveil")

    def dire(self, texte: str) -> threading.Event:
        return self._deposer("dire", texte)

    def faire_bilan(self) -> threading.Event:
        return self._deposer("bilan")

    def quitter(self) -> threading.Event:
        return self._deposer("quitter")

    def interrompre_parole(self) -> None:
        """Coupe la phrase (ou la sonnerie) en cours ; Vision reste à l'écoute."""
        if self.voix:
            self.voix.interrompre()

    def _deposer(self, *demande) -> threading.Event:
        fait = threading.Event()
        if self.termine.is_set():
            fait.set()
        else:
            self._demandes.put((demande, fait))
        return fait

    # --- Fil du cœur -------------------------------------------------------------------

    def boucle(self, bilan: bool = True) -> None:
        """À lancer dans un seul fil ; rend la main quand Vision s'arrête."""
        # Ce fil utilise des objets COM (voix de secours, volume du PC) : COM doit y être
        # initialisé, puis libéré à la fin, après les objets eux-mêmes.
        com = initialiser_com()
        try:
            self._boucle(bilan)
        finally:
            if self.voix:
                self.voix.liberer()
            if com:
                liberer_com()

    def _boucle(self, bilan: bool) -> None:
        if bilan:
            self._bilan()
        self.pret.set()
        self._etat("veille")
        while not self.termine.is_set():
            try:
                # Attente par petites tranches : un get() sans délai ignorerait Ctrl+C
                # sous Windows, et les échéances doivent être surveillées.
                demande, fait = self._demandes.get(timeout=0.5)
            except queue.Empty:
                self._surveiller()
                continue
            try:
                # Une échéance passée pendant une longue réponse est annoncée avant de
                # traiter la demande suivante, même déjà déposée.
                self._surveiller()
                self._executer(*demande)
            finally:
                fait.set()
        # Libère ceux qui attendaient une demande qui ne sera jamais traitée.
        while not self._demandes.empty():
            self._demandes.get_nowait()[1].set()

    def _executer(self, genre: str, *arguments) -> None:
        if genre == "texte":
            self._traiter(*arguments)
        elif genre == "eveil":
            self.parler("Oui ?")
            self.ecoute_libre_jusqua = time.monotonic() + DELAI_REPONSE_LIBRE
        elif genre == "dire":
            self.parler(*arguments)
        elif genre == "bilan":
            self._bilan()
        elif genre == "quitter":
            self.parler(MESSAGE_AU_REVOIR)
            self._terminer()

    def _traiter(self, texte: str) -> None:
        self.publier("vous", texte)
        self._etat("reflexion")
        reponse = self._interroger(texte)
        self.parler(reponse)
        self.cerveau.executer_actions_differees()
        self.publier("confirmation", bool(self.cerveau.a_confirmer))
        if self.cerveau.arret_demande:  # Vision a déjà dit au revoir
            self._terminer()
            return
        if reponse.rstrip().endswith("?") and self.ecoute_active:
            # Vision attend une réponse (« Vous confirmez ? ») : comme au clavier, on peut
            # répondre directement, sans redire le mot d'éveil.
            self.publier("info", "  (répondez directement, sans dire « Vision »)")
            self.ecoute_libre_jusqua = time.monotonic() + DELAI_REPONSE_LIBRE

    def _interroger(self, texte: str) -> str:
        try:
            return self.cerveau.repondre(texte)
        except anthropic.AuthenticationError:
            return "Ma clé d'accès à l'API est invalide. Vérifiez le fichier point env."
        except anthropic.RateLimitError:
            return "Je suis momentanément surchargé, réessayez dans un instant."
        except anthropic.APIConnectionError:
            return "Je n'arrive pas à me connecter. Vérifiez votre connexion internet."
        except anthropic.APIStatusError as erreur:
            self.publier("info", f"  [erreur API] {erreur.status_code} : {erreur.message}")
            return "Une erreur est survenue côté serveur."

    def parler(self, texte: str) -> None:
        self.publier("vision", texte)
        if self.muet:
            self._etat("veille")
            return
        self._etat("parole")
        self.avant_parole()  # sinon Vision s'entend parler
        try:
            self.voix.dire(texte)
        except Exception as erreur:
            self._voix_muette("dire sa réponse", erreur)
        finally:
            self.apres_parole()
            self._etat("veille")

    def _alerter(self, texte: str) -> None:
        """Identique quelle que soit l'interface : affichée, notification Windows et
        sonnerie avant la voix, pour rester visible et audible même sans synthèse vocale."""
        self.publier("alerte", texte)
        try:
            notifier("Vision", texte)
        except OSError as erreur:
            self.publier("info", f"  [notification] impossible : {erreur}")
        self.avant_parole()
        try:
            sonner()  # même en muet : sans sonnerie, un minuteur passerait inaperçu
            if not self.muet:
                self._etat("parole")
                self.voix.dire(texte)
        except Exception as erreur:
            self._voix_muette("annoncer l'alerte", erreur)
        finally:
            self.apres_parole()
            self._etat("veille")

    def agenda(self) -> list[dict]:
        """Minuteurs, alarmes et rappels actifs, triés par échéance.

        Lisible depuis n'importe quel fil, même pendant que le cœur réfléchit ou parle :
        les minuteurs sont protégés par un verrou, la liste des rappels est copiée d'un bloc.
        """
        elements = [{"type": m["type"], "libelle": m["libelle"], "echeance": m["fin"]}
                    for m in self.cerveau.minuteurs.en_cours()]
        elements += [{"type": "rappel", "libelle": r["texte"],
                      "echeance": datetime.strptime(r["echeance"], FORMAT_RAPPEL)}
                     for r in list(self.cerveau.rappels.elements)]
        return sorted(elements, key=lambda e: e["echeance"])

    def _voix_muette(self, quoi: str, erreur: Exception) -> None:
        """Vision ne se tait jamais sans qu'on le voie : l'erreur va dans vision.log et
        s'affiche (bandeau dans la fenêtre, ligne dans le terminal)."""
        message = (f"Vision n'a pas pu {quoi} à voix haute (aucune voix disponible : "
                   f"{erreur!r}). Le texte reste affiché.")
        consigner(f"[voix] {message}")
        self.publier("erreur_voix", message)

    def _surveiller(self) -> None:
        if self.cerveau.echeance_atteinte():
            for texte in self.cerveau.annonces_dues():
                self._alerter(texte)

    def _bilan(self) -> None:
        bilan = self.cerveau.bilan_demarrage()  # rappels manqués, rappels du jour
        if bilan:
            self.parler(bilan)

    def _etat(self, etat: str) -> None:
        self.publier("etat", etat)

    def _terminer(self) -> None:
        self.termine.set()
        self.publier("fin", None)
