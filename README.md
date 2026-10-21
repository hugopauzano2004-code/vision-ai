# Vision — assistant vocal qui voit

Dites « Vision, ... » : il vous écoute, réfléchit avec Claude, regarde par la webcam si
besoin et vous répond à voix haute.

## Fonctionnement

```
micro ──► ecoute.py ──► « Vision » détecté ? ──► cerveau.py (Claude) ──► voix.py ──► haut-parleurs
          (faster-whisper,                            │
           en local)                                  ├─ outil regarder_camera ──► camera.py (webcam)
                                                      ├─ outil meteo ──► meteo.py (Open-Meteo)
                                                      ├─ outils spotify_* ──► spotify.py (API Web Spotify)
                                                      ├─ outil ouvrir_application ──► applications.py
                                                      ├─ outils capture, sites, volume, verrouillage ──► pc.py
                                                      ├─ outil raconter_blague ──► blagues.py (blagues.json)
                                                      ├─ outils memoriser, lister/oublier_souvenir ──► memoire.py (memoire.json)
                                                      ├─ recherche web (serveurs Anthropic)
                                                      └─ outil date_heure
```

| Fichier | Rôle |
|---|---|
| `main.py` | Boucle principale (mode vocal ou `--texte`) |
| `vision/ecoute.py` | Écoute du micro, découpage en phrases, transcription, mot d'éveil |
| `vision/cerveau.py` | Dialogue avec Claude, personnalité (prompt système), outils |
| `vision/camera.py` | Photo à la demande (la webcam n'est allumée que le temps de la photo) |
| `vision/meteo.py` | Météo actuelle et prévisions (Open-Meteo, gratuit, sans clé) |
| `vision/spotify.py` | Recherche et contrôle de la lecture Spotify (spotipy) |
| `connexion_spotify.py` | Connexion OAuth à Spotify, à lancer une seule fois |
| `vision/applications.py` | Ouverture des applications Windows par leur nom |
| `applications.json` | Correspondance « nom prononcé → application », modifiable à la main |
| `vision/infos.py` | Calculatrice exacte, définitions Wikipédia |
| `vision/pc.py` | Capture d'écran, sites web, volume du PC, verrouillage |
| `sites.json` | Sites web connus (nom prononcé → adresse), modifiable à la main |
| `vision/blagues.py` | Blague au hasard, sans répéter les dernières racontées |
| `blagues.json` | La liste des blagues, modifiable à la main |
| `vision/memoire.py` | Mémoire à long terme : « souviens-toi que... », « qu'est-ce que tu sais sur moi ? », « oublie... » |
| `memoire.json` | Vos souvenirs (personnel, exclu de Git), créé au premier souvenir |
| `vision/systeme.py` | Lancement sans console : instance unique, fenêtres de message |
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
| `.spotify_cache` si vous voulez éviter de vous reconnecter à Spotify, `memoire.json` pour garder vos souvenirs | `__pycache__`, `vision.log`, `derniere_photo.jpg` |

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
```

### Lancer Vision sans terminal

```powershell
.\.venv\Scripts\python.exe creer_raccourci.py               # raccourci « Vision » sur le Bureau
.\.venv\Scripts\python.exe creer_raccourci.py --demarrage    # + lancement avec Windows
.\.venv\Scripts\python.exe creer_raccourci.py --sans-demarrage
```

Double-cliquez sur le raccourci : Vision démarre en arrière-plan (environ 7 s) et dit
« Bonjour, je suis prêt ». Les messages sont dans `vision.log` ; en cas d'erreur au
démarrage, une fenêtre vous prévient. Un seul Vision peut tourner à la fois.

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
| « Vision, ouvre YouTube / Gmail / Netflix / Google » | Le site dans le navigateur par défaut ; d'autres sites marchent si Claude connaît leur adresse |
| « Vision, monte / baisse le volume », « mets le volume à 40 » | Volume général du PC, par pas de 10 % |
| « Vision, mets en muet » / « remets le son » | Coupe ou rétablit le son (coupé juste après la confirmation) |
| « Vision, verrouille le PC » | Verrouille la session, comme Windows+L (après la confirmation) |

Pour ajouter un site, éditez `sites.json` :
`"Wikipédia": {"adresse": "https://fr.wikipedia.org", "noms": ["wikipedia", "wiki"]}`.
« Monte le son » règle le volume du PC ; pour le seul volume de Spotify, dites « monte la
musique ».

## Infos utiles

| Phrase | Comment |
|---|---|
| « Vision, combien font 235 fois 12 ? », « calcule douze fois trois » | Calcul exact par `vision/infos.py` (Claude traduit la phrase en opération) |
| « Vision, comment on dit merci en japonais ? » | Traduction par Claude, avec la prononciation pour les alphabets non latins |
| « Vision, c'est quoi la photosynthèse ? », « définis le mot algorithme » | Résumé de l'article Wikipédia (fr), reformulé en une ou deux phrases |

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

- Nouveaux outils dans `cerveau.py` : domotique, fermer des applis, rappels...
- Interruption de Vision pendant qu'il parle.
- Mémoire persistante entre les sessions.
