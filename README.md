# Vision — assistant vocal qui voit

Dites « Vision, ... » : il vous écoute, réfléchit avec Claude, regarde par la webcam si
besoin et vous répond à voix haute.

## Fonctionnement

```
terminal texte ─┐
terminal vocal ─┼──► moteur.py (le cœur, un seul fil) ──► événements ──► terminal ou fenêtre
fenêtre --gui ──┘      file de demandes : texte tapé, phrase entendue, clic Oui / Non

micro ──► ecoute.py ──► « Vision » détecté ? ──► cerveau.py (Claude) ──► voix.py ──► haut-parleurs
          (faster-whisper,                            │
           en local)                                  ├─ outil regarder_camera ──► camera.py (webcam)
                                                      ├─ outil meteo ──► meteo.py (Open-Meteo)
                                                      ├─ outils spotify_* ──► spotify.py (API Web Spotify)
                                                      ├─ outil ouvrir_application ──► applications.py
                                                      ├─ outils capture, regarder_ecran, sites, recherche, volume, controle_media, verrouillage ──► pc.py
                                                      ├─ outil raconter_blague ──► blagues.py (blagues.json)
                                                      ├─ outils memoriser, lister/oublier_souvenir ──► memoire.py (memoire.json)
                                                      ├─ outils noter, lister/supprimer_note ──► notes.py (notes.json)
                                                      ├─ outils minuteur, alarme ──► minuteurs.py (en mémoire)
                                                      ├─ outils ajouter/lister/supprimer_rappel ──► rappels.py (rappels.json)
                                                      ├─ recherche web (serveurs Anthropic)
                                                      └─ outil date_heure

minuteurs, alarmes et rappels échus ──► alerte (moteur.py), même au milieu d'une conversation
```

| Fichier | Rôle |
|---|---|
| `main.py` | Point d'entrée : terminal vocal (par défaut), `--texte` ou `--gui` |
| `vision/moteur.py` | Le cœur commun aux trois interfaces : demandes, Claude, voix, alertes, confirmations |
| `vision/interface.py` | La fenêtre (`--gui`, CustomTkinter) et l'icône de la barre système (pystray) |
| `vision/orbe.py` | L'orbe animé : rendu Pillow lissé, dans son propre fil |
| `vision/apparence.py` | Toutes les couleurs et tous les réglages visuels (fenêtre, orbe, icône) |
| `vision/ecoute.py` | Écoute du micro dans son propre fil, découpage en phrases, transcription, mot d'éveil |
| `vision/cerveau.py` | Dialogue avec Claude, personnalité (prompt système), outils |
| `vision/camera.py` | Photo à la demande (la webcam n'est allumée que le temps de la photo) |
| `vision/meteo.py` | Météo actuelle et prévisions (Open-Meteo, gratuit, sans clé) |
| `vision/spotify.py` | Recherche et contrôle de la lecture Spotify (spotipy) |
| `connexion_spotify.py` | Connexion OAuth à Spotify, à lancer une seule fois |
| `vision/applications.py` | Ouverture des applications Windows par leur nom |
| `applications.json` | Correspondance « nom prononcé → application », modifiable à la main |
| `vision/infos.py` | Calculatrice exacte, définitions Wikipédia |
| `vision/pc.py` | Capture d'écran (enregistrée ou analysée en mémoire), sites web, recherches dans le navigateur, volume du PC, touches média, verrouillage |
| `sites.json` | Sites web connus (nom prononcé → adresse), modifiable à la main |
| `vision/blagues.py` | Blague au hasard, sans répéter les dernières racontées |
| `blagues.json` | La liste des blagues, modifiable à la main |
| `vision/memoire.py` | Mémoire à long terme : « souviens-toi que... », « qu'est-ce que tu sais sur moi ? », « oublie... » |
| `memoire.json` | Vos souvenirs (personnel, exclu de Git), créé au premier souvenir |
| `vision/notes.py` | Notes vocales datées : « note que... », relire, supprimer |
| `vision/rappels.py` | Rappels datés, annoncés à l'heure dite, bilan au démarrage |
| `notes.json`, `rappels.json` | Vos notes et rappels (personnels, exclus de Git), créés au premier usage |
| `vision/minuteurs.py` | Minuteurs et alarmes de la session |
| `vision/stockage.py` | Listes numérotées en JSON, communes aux souvenirs, notes et rappels |
| `vision/dates.py` | Dates, heures et durées écrites comme on les dit |
| `vision/systeme.py` | Lancement sans console : instance unique (et rappel de la fenêtre existante), fenêtres de message |
| `vision/demarrage.py` | Lancement avec Windows : raccourci dans le dossier Démarrage, créé ou retiré sur demande |
| `vision/journal.py` | `vision.log` sans console : horodaté, avec rotation |
| `creer_raccourci.py` | Crée le raccourci du Bureau (et du démarrage de Windows) |
| `vision/voix.py` | Synthèse vocale : voix neuronale Rémy (edge-tts), voix Windows Paul en secours hors ligne |
| `tester_voix.py` | Écouter et comparer des voix avant d'en choisir une |
| `vision/config.py` | Réglages lus depuis `.env` |
| `.env` / `.env.example` | Vos clés et réglages (secret) / modèle vierge à copier |
| `installer.bat` | Installation en un double-clic sur un nouveau PC |
| `requirements.txt` | Bibliothèques Python nécessaires, avec les versions testées |

## Installer Vision sur un nouveau PC

### Prérequis

- Windows 10 ou 11, un micro, une connexion internet (une webcam pour la vision).
- Une clé API Anthropic (<https://console.anthropic.com>, rubrique « API Keys »).
- Facultatif : l'application Spotify et un compte Premium pour le contrôle de la musique.

### Étape 1 — Copier le dossier

Copiez le dossier du projet sur le nouveau PC (clé USB, disque externe...), par exemple
dans `C:\Users\<vous>\vision-ai`.

| À copier | À ne pas copier |
|---|---|
| Tout le reste, dont `.env` (vos clés et réglages) | `.venv` : il contient des chemins propres à l'ancien PC, `installer.bat` le recrée |
| `.spotify_cache` si vous voulez éviter de vous reconnecter à Spotify, `memoire.json`, `notes.json` et `rappels.json` pour garder vos souvenirs, notes et rappels | `__pycache__`, `vision.log`, `derniere_photo.jpg` |

`.env` et `.spotify_cache` sont des fichiers **secrets** : ne les faites pas transiter par
un mail, un dépôt Git ou un dossier partagé. Si vous ne les copiez pas, pas de souci :
l'étape 4 explique comment les recréer.

### Étape 2 — Installer Python 3.13

Téléchargez Python **3.13** sur <https://www.python.org/downloads/> (pas la 3.14 : certaines
bibliothèques audio n'y sont pas encore disponibles). Pendant l'installation, cochez
**« Add python.exe to PATH »**. Vérification dans PowerShell : `py -3.13 --version`.

### Étape 3 — Lancer l'installation

Double-cliquez sur **`installer.bat`** dans le dossier. Il crée l'environnement Python,
installe les dépendances de `requirements.txt` (versions testées), crée `.env` à partir
de `.env.example` s'il n'existe pas, puis le raccourci « Vision » sur le Bureau.
Comptez 1 à 5 minutes selon la connexion.

### Étape 4 — Configurer

- **Si vous n'avez pas copié `.env`** : ouvrez-le avec le Bloc-notes et remplissez au moins
  `ANTHROPIC_API_KEY`. Pour Spotify, recopiez `SPOTIFY_CLIENT_ID` et `SPOTIFY_CLIENT_SECRET`
  depuis <https://developer.spotify.com/dashboard> (rien à changer dans le tableau de bord).
- **Si vous n'avez pas copié `.spotify_cache`** : connectez-vous une fois à Spotify avec
  `.\.venv\Scripts\python.exe connexion_spotify.py`.

### Étape 5 — Premier lancement

Le premier lancement télécharge le modèle de reconnaissance vocale (environ 500 Mo).
Faites-le de préférence dans un terminal, pour voir la progression :

```powershell
cd C:\Users\<vous>\vision-ai
.\.venv\Scripts\python.exe main.py
```

Quand Vision dit « Bonjour, je suis prêt », tout fonctionne : fermez-le (Ctrl+C) et
utilisez désormais le raccourci du Bureau.

### En cas de problème

| Symptôme | Solution |
|---|---|
| « Python 3.13 est introuvable » | Réinstallez Python 3.13 en cochant « Add python.exe to PATH » |
| « Ma clé d'accès à l'API est invalide » | Vérifiez `ANTHROPIC_API_KEY` dans `.env` (sans espace ni guillemets) |
| Vision n'entend rien | Paramètres Windows > Confidentialité > Microphone : autorisez les applications de bureau |
| La voix de secours n'est pas Paul | Paramètres > Heure et langue > Voix : ajoutez la voix française |
| Image noire ou mauvaise caméra | Changez `CAMERA_INDEX` (0, 1...) dans `.env` |
| Une application ne s'ouvre pas | Son nom dans le menu Démarrer diffère : adaptez `applications.json` |
| Erreur au démarrage via le raccourci | Lisez `vision.log` dans le dossier du projet |
| La voix change (voix Windows au lieu de Rémy) | edge-tts injoignable : Vision réessaie (davantage juste après le démarrage), puis prend la voix de secours pour une minute ; la cause exacte est dans `vision.log`. Un « 403 » demande `pip install --upgrade edge-tts` |
| Vision ne parle plus du tout | Un bandeau « Voix muette » s'affiche dans la fenêtre (ligne `[voix]` dans le terminal) et l'erreur est écrite dans `vision.log`, même lancé depuis un terminal |

### Installation manuelle (sans `installer.bat`)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env          # puis remplissez-le
.\.venv\Scripts\python.exe creer_raccourci.py
```

## Utilisation

```powershell
.\.venv\Scripts\python.exe main.py            # mode vocal
.\.venv\Scripts\python.exe main.py --texte    # au clavier (réponses lues à voix haute)
.\.venv\Scripts\python.exe main.py --texte --muet
.\.venv\Scripts\python.exe main.py --gui      # fenêtre, micro ouvert
.\.venv\Scripts\python.exe main.py --gui --texte --muet   # fenêtre, sans micro ni voix au départ
```

### La fenêtre (`--gui`)

| Élément | Rôle |
|---|---|
| Orbe animé | Gris : chargement ; bleu : en veille ; vert : écoute (suit le volume du micro) ; violet : réflexion ; orange : parole (suit le volume de la voix) |
| Historique | Vos messages, les réponses de Vision, les alertes (aussi en bandeau en haut) |
| Zone de saisie | Écrire à Vision (Entrée ou « Envoyer »), même micro ouvert |
| Texte / Voix | Coupe ou ouvre le micro, sans recharger Whisper |
| Muet | Vision affiche ses réponses sans les lire ; les alertes sonnent toujours |
| Stop parole | Coupe la phrase en cours ; Vision reste à l'écoute |
| Minuteurs, alarmes et rappels | Décompte en direct des échéances actives |
| Oui / Non | N'apparaissent que lorsque Vision demande une confirmation ; équivalent à dire ou taper « oui » / « non » |

La croix réduit Vision dans la barre système (icône près de l'horloge) sans l'arrêter ;
clic droit sur l'icône pour l'afficher ou quitter. La fenêtre ne se fige jamais : Claude,
la voix et le micro tournent dans leurs propres fils et lui envoient leurs messages par une
file. Aucun clic ne déclenche d'action sensible, et rien n'écoute sur le réseau.

L'orbe (halo qui respire, anneaux qui tournent à des vitesses différentes, particules en
orbite) est dessiné à environ 30 images par seconde dans son propre fil, lissé par
suréchantillonnage ; les changements d'état sont fondus en une demi-seconde. Il s'arrête
complètement quand la fenêtre est réduite dans la barre système. Mesuré sur un PC à
12 cœurs logiques : 12 à 23 % d'un cœur fenêtre visible (1 à 2 % du processeur), environ
1 % fenêtre cachée. Couleurs, vitesses, taille et nombre d'images par seconde se règlent
dans `vision/apparence.py` (par exemple `IMAGES_PAR_SECONDE = 20` pour consommer moins).

Le raccourci du Bureau lance toujours le mode vocal sans fenêtre ; pour la fenêtre, lancez
`pythonw main.py --gui` (ou ajoutez `--gui` à la cible du raccourci).

### Lancer Vision sans terminal

```powershell
.\.venv\Scripts\python.exe creer_raccourci.py               # raccourci « Vision » sur le Bureau
.\.venv\Scripts\python.exe creer_raccourci.py --demarrage    # + lancement avec Windows
.\.venv\Scripts\python.exe creer_raccourci.py --sans-demarrage
```

Double-cliquez sur le raccourci : Vision démarre en arrière-plan (environ 7 s) et dit
« Bonjour, je suis prêt ». Les messages sont dans `vision.log` (horodatés ; au-delà de
1 Mo, le fichier devient `vision.log.1`, et les trois plus récents sont gardés) ; en cas
d'erreur au démarrage, une fenêtre vous prévient.

Un seul Vision peut tourner à la fois. Relancer Vision alors qu'il tourne déjà avec sa
fenêtre (même cachée) ramène simplement cette fenêtre au premier plan.

### Lancer Vision avec Windows

Vision démarre alors directement réduit dans la barre système (fenêtre cachée, micro
ouvert) : clic sur l'icône pour l'afficher. Ce n'est **jamais** activé tout seul.

| Pour | Faire |
|---|---|
| Activer | `.\.venv\Scripts\python.exe main.py --installer-demarrage`, ou cocher « Lancer avec Windows » dans le menu de l'icône |
| Désactiver | `.\.venv\Scripts\python.exe main.py --retirer-demarrage`, ou décocher « Lancer avec Windows » |
| Vérifier | La case du menu de l'icône reflète la présence réelle du raccourci |

Concrètement, c'est un raccourci `Vision.lnk` dans votre dossier Démarrage (`Win+R`,
`shell:startup`) qui lance `pythonw main.py --gui --demarrage` avec l'interpréteur du
`.venv` : pas de droits administrateur, pas de tâche planifiée, pas de service. Le
supprimer à la main a le même effet que le désactiver. `--demarrage` peut aussi être
utilisé seul pour lancer Vision réduit.

Au démarrage de Windows, le micro peut ne pas être encore prêt : Vision réessaie de
l'ouvrir six fois, toutes les cinq secondes, puis affiche « Micro indisponible » (il suffit
ensuite de repasser en mode Voix). L'icône de la barre système indique l'état par une
pastille, et son infobulle dit si le micro est ouvert :

| Pastille | État |
|---|---|
| Aucune | Micro fermé (mode Texte) |
| Grise | Chargement de Whisper ou ouverture du micro |
| Verte | Micro ouvert, à l'écoute |
| Orange | Muet (Vision ne lit pas ses réponses) |
| Rouge | Micro indisponible |

### Arrêter Vision

| Comment | Quand |
|---|---|
| « Vision, éteins-toi » | Toujours |
| **Ctrl+Alt+Q** | Toujours, même lancé depuis le Bureau et quelle que soit la fenêtre active (modifiable : `RACCOURCI_ARRET` dans `.env`) |
| Taper `quitter`, `exit` ou `stop` | Mode texte |
| Ctrl+C | Quand Vision tourne dans un terminal |

Vision dit « À bientôt ! » avant de se fermer.

Exemples : « Vision, qu'est-ce que tu vois ? », « Vision, quelle heure est-il ? »,
« Vision, raconte-moi une blague », « Vision, fais-moi rire »,
« Vision, quel temps fera-t-il demain ? », « Vision, quelles sont les nouvelles du jour ? »,
ou juste « Vision » puis, après son « Oui ? », votre question.

Après chaque photo, l'image envoyée à Claude est enregistrée dans `derniere_photo.jpg`.

## Spotify

1. Sur <https://developer.spotify.com/dashboard>, dans les réglages de l'app : cochez
   « Web API » et ajoutez l'URI de redirection `http://127.0.0.1:8888/callback`.
   En mode développement, seul le propriétaire de l'app et les comptes ajoutés dans
   « User Management » peuvent se connecter.
2. Renseignez `SPOTIFY_CLIENT_ID` et `SPOTIFY_CLIENT_SECRET` dans `.env`.
3. Connectez-vous une fois : `.\.venv\Scripts\python.exe connexion_spotify.py`.
   Le navigateur s'ouvre, acceptez ; le jeton est gardé dans `.spotify_cache`.

Commandes : « Vision, joue Get Lucky », « Vision, mets du Daft Punk », « Vision, lance ma
playlist Running », « Vision, lance Spotify », « Vision, pause », « Vision, chanson
suivante », « Vision, monte le son », « Vision, mets le volume à 30 », « Vision, c'est quoi
ce morceau ? ». Le contrôle de la lecture nécessite un compte **Premium**.

Avec la musique dans les haut-parleurs, la reconnaissance vocale est moins fiable :
parlez près du micro, ou utilisez un casque.

## Ouvrir des applications

« Vision, ouvre Chrome », « Vision, lance Discord », « Vision, ouvre la calculatrice »...
Toute application du menu Démarrer peut être ouverte par son nom, même sans configuration.
Pour ajouter des surnoms, éditez `applications.json` (pris en compte immédiatement, sans
redémarrer Vision) :

```json
"Microsoft Teams": ["teams", "la visio"],
"notepad.exe": ["bloc-notes"],
"https://mail.google.com": ["gmail"]
```

La clé est le nom exact affiché dans le menu Démarrer (liste complète :
`Get-StartApps` dans PowerShell), ou à défaut une commande, un chemin ou une adresse web.

## Contrôle du PC

| Phrase | Effet |
|---|---|
| « Vision, prends une capture d'écran » | Tous les écrans, dans `Captures Vision` sur le Bureau (`Capture 2026-09-30 13h00 11s.png`) |
| « Vision, regarde mon écran et explique-moi cette erreur » | Capture en mémoire envoyée à Claude, qui commente ; rien n'est enregistré sur le disque |
| « Vision, ouvre YouTube / Gmail / Netflix / Google » | Le site dans le navigateur par défaut ; d'autres sites marchent si Claude connaît leur adresse |
| « Vision, cherche des recettes de crêpes sur Google », « recherche YouTube de... » | La page de résultats dans le navigateur (Google, YouTube, Wikipédia ou Google Maps) |
| « Vision, monte / baisse le volume », « monte le son de 30 », « mets le volume à 40 » | Volume général du PC, par pas de 10 % sauf écart précisé |
| « Vision, mets en muet » / « remets le son » | Coupe ou rétablit le son (coupé juste après la confirmation) |
| « Vision, pause », « reprends », « suivant », « précédent », « arrête la musique » | Touches média de Windows, reçues par le lecteur actif (YouTube, Spotify, VLC...) ; « pause » et « reprends » envoient la même touche lecture/pause |
| « Vision, verrouille le PC » | Verrouille la session, comme Windows+L (après la confirmation) |

Pour ajouter un site, éditez `sites.json` :
`"Wikipédia": {"adresse": "https://fr.wikipedia.org", "noms": ["wikipedia", "wiki"]}`.
« Monte le son » règle le volume du PC ; pour le seul volume de Spotify, dites « monte la
musique ».

Les touches média marchent sans configuration et avec tous les lecteurs, mais Windows
ne dit pas si la lecture est en cours : Vision confirme d'un simple « C'est fait. ». Pour
passer par Spotify lui-même, nommez-le (« mets Spotify en pause ») ; c'est aussi lui qui
répond à « c'est quoi ce morceau ? ».

## Infos utiles

| Phrase | Comment |
|---|---|
| « Vision, combien font 235 fois 12 ? », « calcule douze fois trois » | Calcul exact par `vision/infos.py` (Claude traduit la phrase en opération) |
| « Vision, comment on dit merci en japonais ? » | Traduction par Claude, avec la prononciation pour les alphabets non latins |
| « Vision, c'est quoi la photosynthèse ? », « définis le mot algorithme » | Résumé de l'article Wikipédia (fr), reformulé en une ou deux phrases |

## Minuteurs, alarmes et rappels

| Phrase | Effet |
|---|---|
| « Vision, mets un minuteur de 10 minutes (pour les pâtes) » | Sonne et l'annonce à la fin, même si vous parlez d'autre chose entre-temps |
| « Vision, réveille-moi à 7 h 30 », « mets une alarme à 14 h » | Alarme dans les 24 heures qui viennent |
| « Vision, quels minuteurs sont en cours ? », « annule le minuteur » | Liste avec le temps restant, annulation |
| « Vision, rappelle-moi demain à 9 h d'appeler le dentiste » | Rappel enregistré dans `rappels.json`, annoncé à l'heure dite |
| « Vision, qu'est-ce que j'ai demain ? », « supprime le rappel du dentiste » | Agenda des rappels à venir, suppression (après confirmation) |

Minuteurs et alarmes disparaissent à la fermeture de Vision ; les rappels, eux, survivent
à un redémarrage. Au démarrage, Vision annonce les rappels manqués pendant son absence,
puis ceux du jour. Chaque alerte, en mode vocal comme en mode texte, s'affiche dans le
terminal (ou `vision.log`), part en notification Windows et sonne, avant d'être lue à voix
haute : même avec le son coupé ou en `--muet`, elle reste visible.

Quand Vision vous pose une question (« Vous confirmez ? »), répondez directement dans les
8 secondes, sans redire « Vision ».

## Notes et mémoire

| Phrase | Effet |
|---|---|
| « Vision, note que je dois appeler le dentiste » | Note datée dans `notes.json` |
| « Vision, relis-moi mes notes », « supprime la note sur les piles » | Lecture, suppression (après confirmation) |
| « Vision, souviens-toi que je préfère le thé » | Souvenir dans `memoire.json`, utilisé ensuite pour personnaliser les réponses |
| « Vision, qu'est-ce que tu sais sur moi ? », « oublie que je préfère le thé » | Liste des souvenirs, oubli (après confirmation) |

## Sécurité et vie privée

- Vision n'exécute que les actions prévues par ses outils, jamais de commande libre :
  applications de `applications.json` ou du menu Démarrer, sites en http/https, moteurs
  de recherche listés.
- Effacer un souvenir, une note ou un rappel demande votre confirmation. C'est garanti par
  le code : la première demande de suppression est toujours refusée, et seule la même
  demande répétée après votre réponse est exécutée.
- L'écran n'est regardé que sur votre demande explicite, une fois par demande. La capture
  reste en mémoire (elle fait partie de la conversation jusqu'à la fermeture de Vision),
  n'est jamais écrite sur le disque, et est envoyée à l'API Anthropic comme vos messages.
- `memoire.json`, `notes.json`, `rappels.json`, `.env` et `.spotify_cache` sont exclus de
  Git.

## Réglages utiles (`.env`)

- `VOIX`, `VOIX_DEBIT`, `VOIX_HAUTEUR` : voix edge-tts et réglages (ex. `-8Hz` pour plus
  grave). Essai : `python tester_voix.py fr-FR-HenriNeural`. `VOIX_SECOURS` : voix Windows
  utilisée sans internet.
- `VILLE` : ville par défaut pour la météo et les recherches locales.
- `WHISPER_MODELE` : `base` pour plus de rapidité, `medium` pour plus de précision.
- `WHISPER_DEVICE=cuda` + `WHISPER_COMPUTE=float16` si vous avez une carte NVIDIA.
- `EFFORT` : `low` (rapide) → `medium` / `high` pour des questions plus complexes.
- `CAMERA_INDEX` : si la mauvaise caméra est utilisée (0, 1, ...).

## Pistes pour la suite

- Nouveaux outils dans `cerveau.py` : domotique, fermer des applis, rappels récurrents...
- Interruption de Vision à la voix pendant qu'il parle (dans la fenêtre : bouton « Stop parole »).
- Minuteurs et alarmes qui survivent à un redémarrage.
