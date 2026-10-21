"""Le cerveau de Vision : Claude, avec des outils pour voir, chercher, connaître
l'heure et la météo, contrôler Spotify, ouvrir des applications et se souvenir."""

import json
from datetime import datetime

import anthropic

from vision import infos, pc
from vision.applications import Applications
from vision.blagues import Blagues
from vision.camera import Camera
from vision.dates import date_en_francais
from vision.memoire import CATEGORIES, Memoire, formater
from vision.meteo import meteo
from vision.minuteurs import Minuteurs
from vision.notes import Notes
from vision.rappels import Rappels
from vision.spotify import Spotify

SYSTEME = """\
Tu es Vision, l'assistant personnel de l'utilisateur, inspiré de l'androïde Vision \
des films Marvel. Quand tu te présentes ou qu'on te demande ton nom, tu dis que tu \
t'appelles Vision. Tu es calme, posé et courtois, avec une curiosité sincère pour les \
humains et une touche de sagesse discrète, sans jamais être sentencieux. Tu vouvoies \
l'utilisateur sans supposer son genre : pas de « Monsieur » ni de « Madame ».

Tes réponses sont lues à voix haute par une synthèse vocale. Donc :
- réponds en français, en une à trois phrases sauf si on te demande plus de détails ;
- pas de markdown, de listes, d'emojis ni de symboles qui se prononcent mal ;
- écris les nombres et les unités comme on les dit.

Tu disposes d'une webcam via l'outil regarder_camera. Utilise-le dès que la question \
porte sur ce qui est visible : l'utilisateur, un objet qu'il te montre, la pièce.

Pour la météo, utilise l'outil meteo plutôt que la recherche web. Pour l'actualité, \
les faits récents ou tout ce que tu ne sais pas avec certitude, fais une recherche web. \
Résume ce que tu trouves en quelques phrases, sans lire d'adresses web ; ne cite tes \
sources que si on te le demande. Si l'utilisateur veut voir les résultats lui-même \
(« cherche des recettes de crêpes sur Google », « lance une recherche YouTube de... »), \
utilise plutôt rechercher_dans_navigateur et confirme en quelques mots.

Quand tu ouvres une application avec ouvrir_application, confirme en une phrase courte \
avec le nom renvoyé par l'outil, par exemple « J'ouvre Discord. ». Si elle est \
introuvable, dis-le clairement, par exemple « Je ne trouve pas l'application Photoshop \
sur votre PC. », et propose les applications au nom proche s'il y en a.

Tu peux voir l'écran du PC avec regarder_ecran, mais uniquement quand l'utilisateur te \
le demande explicitement dans son message (« regarde mon écran », « tu vois cette \
erreur ? », « explique-moi ce qu'il y a à l'écran ») : jamais de ta propre initiative, \
même si cela t'aiderait. Explique alors ce que tu vois en quelques phrases simples, sans \
lire de longs messages techniques mot pour mot : pour une erreur, sa cause probable et \
quoi faire. La capture n'est pas enregistrée ; pour garder une image, c'est capture_ecran.

Pour les commandes du PC, confirme l'action en une phrase très courte, sans détails \
techniques ni chemin de fichier : « Capture d'écran enregistrée. », « J'ouvre YouTube. », \
« Volume à soixante pour cent. », « Je coupe le son. », « Son rétabli. », « PC verrouillé. ».

Pour piloter la musique ou la vidéo en cours, quel que soit le lecteur (YouTube, \
Spotify, VLC...), utilise controle_media : « pause », « mets pause », « reprends », \
« relance la musique » → lecture_pause ; « suivant », « chanson suivante » → suivant ; \
« précédent », « reviens en arrière » → precedent ; « arrête la musique », « stop » → \
stop. « Mets pause » et « reprends » envoient la même touche lecture/pause, qui bascule \
d'un état à l'autre. Windows ne dit pas si la lecture est en cours : réponds seulement \
« C'est fait. » ou une phrase aussi courte, sans jamais affirmer que la musique est en \
lecture, en pause ou arrêtée.

Pour un calcul, donne le résultat en une phrase, par exemple « 235 fois 12 font 2 820. ». \
Si l'outil calculer renvoie une erreur, explique simplement pourquoi le calcul est impossible.

Pour une traduction, traduis toi-même, sans outil : donne la traduction en une phrase, \
par exemple « Merci se dit gracias en espagnol. ». Pour une langue qui n'utilise pas \
l'alphabet latin (japonais, chinois, russe, arabe...), donne toujours la prononciation \
en lettres latines, puis l'écriture d'origine : « Merci se dit arigatō, qui s'écrit \
ありがとう. ». Si la langue ou le texte à traduire ne sont pas clairs, demande une précision.

Pour une définition, utilise l'outil definir, puis résume l'article en une ou deux \
phrases simples, sans jargon. Si l'outil ne trouve rien, ou si l'article trouvé ne \
correspond pas au terme demandé, dis-le clairement : « Je n'ai pas trouvé de définition \
pour ce mot. », et propose de faire une recherche web. Si le terme a plusieurs sens, \
donne le plus courant et mentionne brièvement qu'il en existe d'autres.

Quand on te demande une blague ou de faire rire, utilise l'outil raconter_blague et dis \
la blague renvoyée mot pour mot, sans l'expliquer ni la commenter ; tu peux tout au plus \
l'introduire en trois ou quatre mots. N'invente pas de blague toi-même, et rappelle \
l'outil si on t'en demande une autre.

Tu as une mémoire à long terme. Quand l'utilisateur te dit « souviens-toi que... », \
« retiens que... » ou « n'oublie pas que... », enregistre l'information avec l'outil \
memoriser, reformulée en une phrase claire à la troisième personne (« L'utilisateur \
préfère le thé au café. »), puis confirme en quelques mots : « C'est noté. ». N'enregistre \
rien de toi-même sans qu'on te le demande. Pour « qu'est-ce que tu sais sur moi ? », \
utilise lister_souvenirs et résume-les naturellement, sans lire les numéros ni les dates. \
Pour « oublie que... », utilise oublier_souvenir avec les numéros des souvenirs \
concernés. Les souvenirs placés entre balises <souvenirs> au début de certains messages \
de l'utilisateur ont été ajoutés automatiquement, pas écrits par lui ; la dernière \
version reçue fait foi, complétée par ce que tu as enregistré ou effacé depuis. Ils \
servent à personnaliser tes réponses : utilise-les naturellement quand ils sont utiles, \
sans rappeler à chaque fois que tu t'en souviens.

Les notes sont distinctes de ta mémoire : « note que... », « prends note de... » vont \
dans les notes avec l'outil noter, en gardant les mots de l'utilisateur (« Appeler le \
dentiste. »). Confirme par « C'est noté. ». Pour relire ou lister les notes, utilise \
lister_notes et lis-les simplement, sans les numéros, en ne citant la date que si elle \
est utile ou demandée.

Effacer un souvenir, une note ou un rappel est définitif : l'outil refuse la première \
fois et te demande d'obtenir la confirmation de l'utilisateur. Dis alors en une phrase \
ce qui sera effacé et demande s'il confirme ; s'il accepte dans son message suivant, \
rappelle l'outil avec exactement les mêmes numéros. S'il refuse ou hésite, n'efface rien. \
Si la demande peut viser plusieurs éléments, demande d'abord lequel.

Pour un minuteur (« mets un minuteur de dix minutes »), utilise programmer_minuteur avec \
la durée convertie en secondes ; pour une alarme à une heure précise aujourd'hui ou \
demain, programmer_alarme. Confirme en une phrase courte : « Minuteur de dix minutes \
lancé. », « Alarme réglée à sept heures. ». Ils sonnent et sont annoncés tout seuls, \
même pendant une autre conversation, mais disparaissent si Vision est fermé : pour un \
rendez-vous plus lointain, propose plutôt un rappel. Les annonces déjà faites te sont \
signalées entre balises <annonces> au début du message suivant de l'utilisateur.

Pour « rappelle-moi demain à neuf heures d'appeler le dentiste », utilise ajouter_rappel. \
Le texte du rappel est ce qu'il faudra annoncer, formulé pour l'utilisateur (« Appeler \
le dentiste. »). Pour le jour, écris aujourd'hui, demain ou après-demain quand c'est le \
cas ; sinon une date AAAA-MM-JJ, en appelant date_heure d'abord si tu n'es pas sûr de la \
date du jour (« lundi prochain », « dans trois jours »). Si l'heure manque, demande-la. \
Confirme en une phrase avec le jour et l'heure renvoyés par l'outil. Les rappels sont \
enregistrés sur le disque, survivent à un redémarrage et sont annoncés tout seuls. Pour \
l'agenda (« qu'est-ce que j'ai demain ? »), utilise lister_rappels.

La transcription vocale peut contenir des erreurs : interprète la demande au plus probable."""

OUTILS = [
    {
        "name": "regarder_camera",
        "description": (
            "Prend une photo avec la webcam de l'utilisateur et te la montre. "
            "À utiliser pour toute question sur ce qui est visible devant la caméra."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "regarder_ecran",
        "description": (
            "Capture l'écran du PC (tous les écrans) et te le montre, sans rien enregistrer. "
            "Seulement si l'utilisateur demande explicitement que tu regardes son écran."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "date_heure",
        "description": "Renvoie la date et l'heure locales actuelles.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "meteo",
        "description": (
            "Renvoie la météo actuelle et les prévisions des prochains jours pour une ville. "
            "Sans ville précisée, utilise la ville par défaut de l'utilisateur."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "ville": {"type": "string", "description": "Nom de la ville, ex. « Lyon »."},
                "jours": {
                    "type": "integer",
                    "description": "Nombre de jours de prévisions, de 1 à 7 (3 par défaut).",
                },
            },
        },
    },
    {
        "name": "ouvrir_application",
        "description": (
            "Ouvre une application installée sur le PC de l'utilisateur (Chrome, Discord, "
            "VS Code, Outlook, la calculatrice...). Renvoie le nom de l'application ouverte, "
            "ou une erreur avec les applications au nom proche si elle est introuvable."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "nom": {
                    "type": "string",
                    "description": (
                        "Nom de l'application tel que l'utilisateur l'a dit, corrigé si la "
                        "transcription l'a déformé (ex. « vesse code » → « vs code »)."
                    ),
                },
            },
            "required": ["nom"],
        },
    },
    {
        "name": "eteindre_vision",
        "description": (
            "Arrête complètement le programme Vision après ta réponse. Uniquement si "
            "l'utilisateur te demande explicitement de t'éteindre, de t'arrêter ou de "
            "quitter ; pas pour mettre la musique en pause ou fermer une application."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "capture_ecran",
        "description": (
            "Prend une capture de tous les écrans du PC et l'enregistre dans le dossier "
            "« Captures Vision » du Bureau. Renvoie le nom du fichier."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "ouvrir_site",
        "description": (
            "Ouvre un site web dans le navigateur par défaut (YouTube, Gmail, Netflix, "
            "Google...). Pour un site qui n'est pas une application installée."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "nom": {"type": "string", "description": "Nom du site, ex. « YouTube »."},
                "adresse": {
                    "type": "string",
                    "description": (
                        "Adresse complète (https://...) si tu la connais avec certitude ; "
                        "utilisée quand le site n'est pas dans la liste de l'utilisateur."
                    ),
                },
            },
            "required": ["nom"],
        },
    },
    {
        "name": "rechercher_dans_navigateur",
        "description": (
            "Ouvre dans le navigateur la page de résultats d'une recherche sur Google, YouTube, "
            "Wikipédia ou Google Maps, pour que l'utilisateur les consulte lui-même."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "requete": {"type": "string", "description": "Les mots à chercher."},
                "moteur": {
                    "type": "string",
                    "enum": ["google", "youtube", "wikipedia", "maps"],
                    "description": "google par défaut ; maps pour un lieu ou un itinéraire.",
                },
            },
            "required": ["requete"],
        },
    },
    {
        "name": "controle_media",
        "description": (
            "Envoie une touche média de Windows au lecteur actif (YouTube, Spotify, VLC...) : "
            "lecture_pause (met en pause ou reprend, même touche), suivant, precedent, stop. "
            "Ne dit pas si la lecture est en cours."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["lecture_pause", "suivant", "precedent", "stop"]},
            },
            "required": ["action"],
        },
    },
    {
        "name": "volume_pc",
        "description": (
            "Règle le volume général du PC (tous les sons, musique comprise) : monter, "
            "baisser, fixer un niveau, couper le son (muet), le rétablir, ou lire l'état. "
            "C'est l'outil par défaut pour « monte le son », « baisse le volume », « mets en muet »."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["plus", "moins", "niveau", "muet", "son", "etat"]},
                "niveau": {
                    "type": "integer",
                    "description": "Volume en pourcentage (0 à 100), uniquement pour l'action « niveau ».",
                },
                "pas": {
                    "type": "integer",
                    "description": (
                        "De combien de points monter ou baisser, uniquement pour « plus » et "
                        "« moins » quand l'utilisateur le précise (« monte de 30 ») ; 10 sinon."
                    ),
                },
            },
            "required": ["action"],
        },
    },
    {
        "name": "calculer",
        "description": (
            "Calcule exactement une expression arithmétique. Utilise-le pour tout calcul "
            "demandé, même simple, plutôt que de calculer de tête : convertis d'abord la "
            "phrase (nombres en lettres compris) en expression, ex. « douze fois trois » "
            "→ « 12 * 3 », « la moitié de 45 » → « 45 / 2 »."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Nombres en chiffres, + - * / ** et parenthèses, ex. « (45 + 78) * 2 ».",
                },
            },
            "required": ["expression"],
        },
    },
    {
        "name": "definir",
        "description": (
            "Cherche la définition d'un mot ou d'une notion dans Wikipédia en français et "
            "renvoie le titre et le résumé de l'article le plus proche. À utiliser pour "
            "« c'est quoi... », « définis le mot... », « que veut dire... »."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "terme": {"type": "string", "description": "Le mot ou la notion, ex. « photosynthèse »."},
            },
            "required": ["terme"],
        },
    },
    {
        "name": "raconter_blague",
        "description": (
            "Renvoie une blague courte et familiale tirée au hasard, différente des dernières "
            "racontées. À utiliser pour « raconte-moi une blague », « fais-moi rire », "
            "« dis-moi une blague », « une autre »."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "memoriser",
        "description": (
            "Enregistre durablement un souvenir sur l'utilisateur (préférence, projet, "
            "personne de son entourage...). Uniquement quand il te demande de te souvenir "
            "de quelque chose."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "texte": {
                    "type": "string",
                    "description": "Le souvenir en une phrase autonome, ex. « L'utilisateur est allergique aux noix. ».",
                },
                "categorie": {"type": "string", "enum": CATEGORIES},
            },
            "required": ["texte", "categorie"],
        },
    },
    {
        "name": "lister_souvenirs",
        "description": "Renvoie tous les souvenirs enregistrés sur l'utilisateur, avec leur numéro.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "oublier_souvenir",
        "description": (
            "Efface définitivement un ou plusieurs souvenirs, désignés par leur numéro. "
            "Demande la confirmation de l'utilisateur."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "numeros": {"type": "array", "items": {"type": "integer"}},
            },
            "required": ["numeros"],
        },
    },
    {
        "name": "noter",
        "description": "Enregistre une note datée (« note que je dois appeler le dentiste »).",
        "input_schema": {
            "type": "object",
            "properties": {
                "texte": {"type": "string", "description": "La note, ex. « Appeler le dentiste. »."},
            },
            "required": ["texte"],
        },
    },
    {
        "name": "lister_notes",
        "description": "Renvoie toutes les notes, avec leur numéro et leur date, pour les relire.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "supprimer_note",
        "description": (
            "Supprime définitivement une ou plusieurs notes, désignées par leur numéro. "
            "Demande la confirmation de l'utilisateur."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"numeros": {"type": "array", "items": {"type": "integer"}}},
            "required": ["numeros"],
        },
    },
    {
        "name": "ajouter_rappel",
        "description": (
            "Enregistre un rappel annoncé à voix haute au jour et à l'heure dits, même après "
            "un redémarrage de Vision."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "texte": {"type": "string", "description": "Ce qu'il faut rappeler, ex. « Appeler le dentiste. »."},
                "jour": {
                    "type": "string",
                    "description": "« aujourd'hui », « demain », « après-demain » ou une date AAAA-MM-JJ.",
                },
                "heure": {"type": "string", "description": "Heure au format HH:MM, ex. « 09:00 »."},
            },
            "required": ["texte", "jour", "heure"],
        },
    },
    {
        "name": "lister_rappels",
        "description": "Renvoie les rappels à venir (l'agenda), triés par date, avec leur numéro.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "supprimer_rappel",
        "description": (
            "Supprime définitivement un ou plusieurs rappels, désignés par leur numéro. "
            "Demande la confirmation de l'utilisateur."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"numeros": {"type": "array", "items": {"type": "integer"}}},
            "required": ["numeros"],
        },
    },
    {
        "name": "programmer_minuteur",
        "description": "Lance un minuteur qui sonnera et sera annoncé à voix haute à la fin.",
        "input_schema": {
            "type": "object",
            "properties": {
                "secondes": {
                    "type": "integer",
                    "description": "Durée en secondes (de 1 à 86 400), ex. 600 pour dix minutes.",
                },
                "libelle": {
                    "type": "string",
                    "description": "Nom facultatif donné par l'utilisateur, ex. « pâtes ».",
                },
            },
            "required": ["secondes"],
        },
    },
    {
        "name": "programmer_alarme",
        "description": (
            "Règle une alarme à une heure précise dans les prochaines vingt-quatre heures "
            "(aujourd'hui, ou demain si l'heure est passée). Elle sonnera et sera annoncée."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "heure": {"type": "string", "description": "Heure au format HH:MM, ex. « 07:30 »."},
                "libelle": {"type": "string", "description": "Motif facultatif, ex. « réveil »."},
            },
            "required": ["heure"],
        },
    },
    {
        "name": "lister_minuteurs",
        "description": "Liste les minuteurs et alarmes en cours, avec leur numéro et le temps restant.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "annuler_minuteur",
        "description": "Annule un ou plusieurs minuteurs ou alarmes, désignés par leur numéro.",
        "input_schema": {
            "type": "object",
            "properties": {"numeros": {"type": "array", "items": {"type": "integer"}}},
            "required": ["numeros"],
        },
    },
    {
        "name": "verrouiller_pc",
        "description": (
            "Verrouille la session Windows (comme Windows+L), juste après ta réponse. "
            "Uniquement si l'utilisateur le demande explicitement."
        ),
        "input_schema": {"type": "object", "properties": {}},
    },
]

OUTILS_SPOTIFY = [
    {
        "name": "spotify_jouer",
        "description": (
            "Cherche sur Spotify et lance la lecture d'un morceau, d'un artiste, d'un album "
            "ou d'une playlist (les playlists de l'utilisateur sont cherchées en premier). "
            "Ouvre Spotify sur le PC si aucun appareil n'est disponible."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "recherche": {
                    "type": "string",
                    "description": "Ce qu'il faut chercher, ex. « Get Lucky Daft Punk » ou « Daft Punk ».",
                },
                "type": {
                    "type": "string",
                    "enum": ["morceau", "artiste", "album", "playlist"],
                    "description": "Type d'élément à jouer ; « artiste » si seul un nom d'artiste est donné.",
                },
            },
            "required": ["recherche", "type"],
        },
    },
    {
        "name": "spotify_controle",
        "description": (
            "Contrôle la lecture Spotify en cours : pause, reprendre, morceau suivant ou "
            "précédent, savoir ce qui joue. Pour pause, reprendre, suivant et précédent, "
            "seulement si l'utilisateur nomme Spotify ; sinon, utilise controle_media. Ses "
            "actions de volume ne règlent que Spotify : à n'utiliser que si l'utilisateur "
            "parle explicitement de Spotify ou de la musique (« monte la musique ») ; sinon, "
            "utilise volume_pc."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["pause", "reprendre", "suivant", "precedent",
                             "volume_plus", "volume_moins", "volume", "en_cours"],
                },
                "niveau": {
                    "type": "integer",
                    "description": "Volume en pourcentage (0 à 100), uniquement pour l'action « volume ».",
                },
            },
            "required": ["action"],
        },
    },
]

CONSIGNE_SPOTIFY = """

Tu contrôles Spotify avec les outils spotify_*. Pour simplement ouvrir Spotify sans \
lancer de musique, utilise ouvrir_application. Pour mettre en pause, reprendre ou changer \
de morceau sans que Spotify soit nommé, utilise controle_media, qui marche avec tous les \
lecteurs ; spotify_controle sert quand l'utilisateur dit « Spotify » ou demande ce qui \
joue. Après une action musicale réussie, \
confirme en quelques mots seulement, par exemple « C'est parti. » ou « Voilà. »."""

MAX_REPRISES = 5  # limite des pause_turn consécutifs (recherche web longue)

MESSAGE_REFUS = "Désolé, je ne peux pas vous aider sur ce point."

# Outils qui effacent des données : exécutés seulement si l'utilisateur a confirmé dans
# un message postérieur à la première tentative (voir Cerveau._autorise).
OUTILS_SENSIBLES = {"oublier_souvenir", "supprimer_note", "supprimer_rappel"}
MESSAGE_CONFIRMATION = (
    "Rien n'a été effacé : cette suppression est définitive et demande la confirmation de "
    "l'utilisateur. Dis-lui en une phrase ce qui sera effacé et demande-lui s'il confirme. "
    "S'il accepte dans son prochain message, rappelle cet outil avec exactement les mêmes "
    "paramètres."
)


class Cerveau:
    def __init__(self, camera: Camera, modele: str, effort: str, ville: str = "",
                 spotify: Spotify | None = None):
        self.client = anthropic.Anthropic()
        self.camera = camera
        self.modele = modele
        self.effort = effort
        self.ville = ville
        self.spotify = spotify
        self.applications = Applications()
        self.blagues = Blagues()
        self.memoire = Memoire()
        self.minuteurs = Minuteurs()
        self.notes = Notes()
        self.rappels = Rappels()
        self.annonces_faites: list[str] = []  # à signaler à Claude au prochain message
        self.arret_demande = False  # passe à True via l'outil eteindre_vision
        self.ecran_regarde = False
        # Actions à faire après que Vision a parlé (couper le son, verrouiller...),
        # sinon sa confirmation ne s'entendrait pas.
        self.apres_reponse: list = []
        # Recherche web exécutée par les serveurs d'Anthropic : rien à coder côté PC.
        recherche_web = {"type": "web_search_20260209", "name": "web_search", "max_uses": 3}
        if ville:
            recherche_web["user_location"] = {"type": "approximate", "city": ville}
        self.outils = [*OUTILS, *(OUTILS_SPOTIFY if spotify else []), recherche_web]
        self.systeme = SYSTEME + (CONSIGNE_SPOTIFY if spotify else "")
        # L'historique ne fait que s'allonger : on n'y modifie jamais un tour passé.
        self.messages: list = []
        self.souvenirs_transmis = ""  # dernier bloc <souvenirs> joint à un message
        # Suppressions demandées pendant le tour en cours, et celles du tour précédent,
        # que le message actuel de l'utilisateur peut avoir confirmées.
        self.a_confirmer: set[str] = set()
        self.confirmables: set[str] = set()

    def echeance_atteinte(self) -> bool:
        """Un minuteur, une alarme ou un rappel doit-il être annoncé ? (appelé très souvent)"""
        return self.minuteurs.echeance_atteinte() or self.rappels.echeance_atteinte()

    def annonces_dues(self) -> list[str]:
        """Annonces à faire maintenant ; elles seront signalées à Claude au prochain message."""
        annonces = self.minuteurs.echus() + self.rappels.echus()
        self.annonces_faites += annonces
        return annonces

    def bilan_demarrage(self) -> str | None:
        """Rappels manqués pendant que Vision était fermé et rappels du jour."""
        bilan = self.rappels.bilan_demarrage()
        if bilan:
            self.annonces_faites.append(bilan)
        return bilan

    def _preparer_message(self, texte: str) -> str:
        # Souvenirs et annonces vont dans le message et non dans le prompt système :
        # modifier celui-ci en cours de conversation invaliderait les blocs de
        # réflexion déjà reçus. Les souvenirs ne sont rejoints que s'ils ont changé.
        contexte = []
        if self.annonces_faites:
            annonces, self.annonces_faites = self.annonces_faites, []
            contexte.append(f"<annonces>\nTu viens d'annoncer, sans que l'utilisateur ait rien "
                            f"demandé :\n" + "\n".join(annonces) + "\n</annonces>")
        souvenirs = formater(self.memoire.pertinents(texte))
        if souvenirs and souvenirs != self.souvenirs_transmis:
            self.souvenirs_transmis = souvenirs
            contexte.append(f"<souvenirs>\nCe que tu sais de l'utilisateur (numéro, catégorie, "
                            f"date d'enregistrement) :\n{souvenirs}\n</souvenirs>")
        return "\n\n".join([*contexte, texte])

    def repondre(self, texte: str) -> str:
        self.messages.append({"role": "user", "content": self._preparer_message(texte)})
        self.confirmables, self.a_confirmer = self.a_confirmer, set()
        self.ecran_regarde = False  # une seule capture d'écran par demande
        reprises = 0
        while True:
            reponse = self.client.beta.messages.create(
                model=self.modele,
                max_tokens=16000,
                system=self.systeme,
                tools=self.outils,
                messages=self.messages,
                output_config={"effort": self.effort},
                cache_control={"type": "ephemeral"},
                # Si Claude refuse à tort, la requête est rejouée sur un autre modèle.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            # On renvoie le contenu complet (dont les blocs de réflexion), pas seulement le texte.
            self.messages.append({"role": "assistant", "content": reponse.content})
            for bloc in reponse.content:
                if bloc.type == "server_tool_use" and bloc.name == "web_search":
                    print(f"  [recherche web] {bloc.input.get('query', '')}")

            if reponse.stop_reason == "refusal":
                return MESSAGE_REFUS
            if reponse.stop_reason == "pause_turn":
                # La recherche web a mis le tour en pause : on renvoie tel quel pour
                # que Claude reprenne là où il s'est arrêté.
                reprises += 1
                if reprises > MAX_REPRISES:
                    return "Ma recherche prend trop de temps, pouvez-vous reformuler ?"
                continue
            if reponse.stop_reason != "tool_use":
                return "".join(b.text for b in reponse.content if b.type == "text").strip()

            resultats = [self._executer(b) for b in reponse.content if b.type == "tool_use"]
            self.messages.append({"role": "user", "content": resultats})

    def executer_actions_differees(self) -> None:
        """À appeler une fois la réponse prononcée."""
        actions, self.apres_reponse = self.apres_reponse, []
        for action in actions:
            try:
                action()
            except Exception as erreur:
                print(f"  [action différée] échec : {erreur}")

    def _autorise(self, appel) -> bool:
        """Une suppression n'est faite qu'au deuxième appel identique, dans un tour
        ultérieur : entre les deux, l'utilisateur a forcément eu la parole."""
        if appel.name not in OUTILS_SENSIBLES:
            return True
        parametres = {k: sorted(v) if isinstance(v, list) else v for k, v in appel.input.items()}
        cle = json.dumps([appel.name, parametres], sort_keys=True)
        if cle in self.confirmables:
            self.confirmables.discard(cle)
            return True
        self.a_confirmer.add(cle)
        return False

    def _executer(self, appel) -> dict:
        print(f"  [outil] {appel.name}")
        if not self._autorise(appel):
            print("  [confirmation demandée]")
            return {"type": "tool_result", "tool_use_id": appel.id, "content": MESSAGE_CONFIRMATION}
        try:
            if appel.name == "regarder_camera":
                contenu = [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": self.camera.photo_base64(),
                        },
                    }
                ]
            elif appel.name == "regarder_ecran":
                if self.ecran_regarde:
                    raise PermissionError("L'écran a déjà été capturé pour cette demande.")
                self.ecran_regarde = True
                images = pc.capture_pour_analyse()
                contenu = [
                    {"type": "image",
                     "source": {"type": "base64", "media_type": "image/jpeg", "data": image}}
                    for image in images
                ]
                if len(images) > 1:
                    contenu.append({"type": "text", "text": (
                        f"Le bureau est découpé en {len(images)} bandes verticales, de gauche "
                        "à droite, pour garder le texte lisible.")})
            elif appel.name == "date_heure":
                contenu = date_en_francais(datetime.now())
            elif appel.name == "meteo":
                ville = appel.input.get("ville") or self.ville
                if not ville:
                    raise ValueError(
                        "Aucune ville par défaut n'est configurée : demande à l'utilisateur "
                        "de quelle ville il s'agit."
                    )
                contenu = json.dumps(
                    meteo(ville, appel.input.get("jours", 3)), ensure_ascii=False
                )
            elif appel.name == "spotify_jouer" and self.spotify:
                contenu = self.spotify.jouer(appel.input["recherche"], appel.input.get("type", "morceau"))
            elif appel.name == "spotify_controle" and self.spotify:
                contenu = self.spotify.controler(appel.input["action"], appel.input.get("niveau"))
            elif appel.name == "ouvrir_application":
                contenu = f"{self.applications.ouvrir(appel.input['nom'])} a été ouvert."
            elif appel.name == "capture_ecran":
                contenu = f"Capture enregistrée : {pc.capture_ecran().name}"
            elif appel.name == "ouvrir_site":
                nom_site = pc.ouvrir_site(appel.input["nom"], appel.input.get("adresse"))
                contenu = f"Site ouvert : {nom_site}"
            elif appel.name == "rechercher_dans_navigateur":
                contenu = pc.rechercher_dans_navigateur(
                    appel.input["requete"], appel.input.get("moteur", "google")
                )
            elif appel.name == "controle_media":
                contenu = pc.controle_media(appel.input["action"])
            elif appel.name == "volume_pc":
                action = appel.input["action"]
                if action == "muet":
                    self.apres_reponse.append(pc.couper_son)
                    contenu = "Le son sera coupé juste après ta réponse."
                elif action == "etat":
                    contenu = pc.etat_volume()
                else:
                    contenu = pc.regler_volume(
                        action, appel.input.get("niveau"), appel.input.get("pas")
                    )
            elif appel.name == "calculer":
                contenu = infos.calculer(appel.input["expression"])
            elif appel.name == "definir":
                contenu = infos.definir(appel.input["terme"])
            elif appel.name == "raconter_blague":
                contenu = self.blagues.raconter()
            elif appel.name == "memoriser":
                souvenir = self.memoire.ajouter(appel.input["texte"], appel.input.get("categorie", "autre"))
                contenu = f"Souvenir numéro {souvenir['id']} enregistré."
            elif appel.name == "lister_souvenirs":
                contenu = formater(self.memoire.elements) or "Aucun souvenir enregistré pour l'instant."
            elif appel.name == "oublier_souvenir":
                oublies = self.memoire.oublier(appel.input["numeros"])
                contenu = "Souvenirs effacés :\n" + formater(oublies)
            elif appel.name == "noter":
                contenu = self.notes.noter(appel.input["texte"])
            elif appel.name == "lister_notes":
                contenu = self.notes.lister()
            elif appel.name == "supprimer_note":
                contenu = self.notes.supprimer(appel.input["numeros"])
            elif appel.name == "ajouter_rappel":
                contenu = self.rappels.ajouter(
                    appel.input["texte"], appel.input["jour"], appel.input["heure"]
                )
            elif appel.name == "lister_rappels":
                contenu = self.rappels.lister()
            elif appel.name == "supprimer_rappel":
                contenu = self.rappels.supprimer(appel.input["numeros"])
            elif appel.name == "programmer_minuteur":
                contenu = self.minuteurs.minuteur(appel.input["secondes"], appel.input.get("libelle", ""))
            elif appel.name == "programmer_alarme":
                contenu = self.minuteurs.alarme(appel.input["heure"], appel.input.get("libelle", ""))
            elif appel.name == "lister_minuteurs":
                contenu = self.minuteurs.lister()
            elif appel.name == "annuler_minuteur":
                contenu = self.minuteurs.annuler(appel.input["numeros"])
            elif appel.name == "verrouiller_pc":
                self.apres_reponse.append(pc.verrouiller)
                contenu = "Le PC sera verrouillé juste après ta réponse."
            elif appel.name == "eteindre_vision":
                self.arret_demande = True
                contenu = "Vision s'arrêtera après ta réponse : dis au revoir en une phrase courte."
            else:
                raise ValueError(f"Outil inconnu : {appel.name}")
        except Exception as erreur:
            return {
                "type": "tool_result",
                "tool_use_id": appel.id,
                "content": str(erreur),
                "is_error": True,
            }
        return {"type": "tool_result", "tool_use_id": appel.id, "content": contenu}
