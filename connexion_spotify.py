"""Connexion à Spotify, à lancer une seule fois :

    .\\.venv\\Scripts\\python.exe connexion_spotify.py

Le navigateur s'ouvre sur la page d'autorisation Spotify ; une fois acceptée, le
jeton est enregistré dans .spotify_cache et Vision peut contrôler Spotify.
"""

import spotipy

from vision import config
from vision.spotify import FICHIER_JETON, creer_authentification


def main() -> None:
    if not config.SPOTIFY_CLIENT_ID or not config.SPOTIFY_CLIENT_SECRET:
        print("Renseignez SPOTIFY_CLIENT_ID et SPOTIFY_CLIENT_SECRET dans le fichier .env.")
        return

    auth = creer_authentification(
        config.SPOTIFY_CLIENT_ID,
        config.SPOTIFY_CLIENT_SECRET,
        config.SPOTIFY_REDIRECT_URI,
        ouvrir_navigateur=True,
    )
    print("Ouverture du navigateur : connectez-vous à Spotify puis cliquez sur « Accepter ».")
    sp = spotipy.Spotify(auth_manager=auth)
    utilisateur = sp.current_user()

    print(f"\nConnecté en tant que {utilisateur['display_name']} ({utilisateur['id']}).")
    print(f"Jeton enregistré dans {FICHIER_JETON}.")
    # Le type d'abonnement n'est renvoyé qu'avec le scope user-read-private, que
    # Vision ne demande pas : on se contente de rappeler la condition.
    print(
        "Rappel : Spotify réserve le contrôle de la lecture (jouer, pause, volume...) aux "
        "comptes Premium."
    )

    appareils = sp.devices()["devices"]
    if appareils:
        print("Appareils disponibles : " + ", ".join(f"{a['name']} ({a['type']})" for a in appareils))
    else:
        print("Aucun appareil actif pour l'instant : Vision ouvrira Spotify si besoin.")


if __name__ == "__main__":
    main()
