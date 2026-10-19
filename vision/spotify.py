"""Contrôle de Spotify via l'API Web (spotipy).

La première connexion se fait une seule fois avec `python connexion_spotify.py` ;
le jeton est ensuite conservé dans .spotify_cache et renouvelé automatiquement.
"""

import os
import time
from pathlib import Path

import spotipy
from spotipy.oauth2 import SpotifyOAuth

FICHIER_JETON = Path(__file__).resolve().parent.parent / ".spotify_cache"
SCOPES = (
    "user-read-playback-state user-modify-playback-state "
    "user-read-currently-playing playlist-read-private"
)
PAS_VOLUME = 15  # points de pourcentage pour « monte / baisse le son »
TYPES = {"morceau": "track", "artiste": "artist", "album": "album", "playlist": "playlist"}


def creer_authentification(client_id: str, client_secret: str, redirect_uri: str,
                           ouvrir_navigateur: bool) -> SpotifyOAuth:
    return SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=SCOPES,
        cache_handler=spotipy.CacheFileHandler(cache_path=str(FICHIER_JETON)),
        open_browser=ouvrir_navigateur,
    )


def ouvrir_appli() -> None:
    """Ouvre l'application Spotify de Windows."""
    os.startfile("spotify:")


class Spotify:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        self._auth = creer_authentification(client_id, client_secret, redirect_uri, False)
        self._sp = spotipy.Spotify(auth_manager=self._auth)

    # --- Actions exposées à Claude ---

    def jouer(self, recherche: str, type_: str = "morceau") -> str:
        type_api = TYPES.get(type_, "track")
        element = None
        if type_api == "playlist":
            element = self._chercher_dans_mes_playlists(recherche)
        if element is None:
            # Pas de market="from_token" : il exigerait le scope user-read-private.
            resultats = self._appel(self._sp.search, q=recherche, type=type_api, limit=5)
            # L'API renvoie parfois des entrées nulles (playlists supprimées...).
            elements = [e for e in resultats[f"{type_api}s"]["items"] if e]
            if not elements:
                raise ValueError(f"Rien trouvé sur Spotify pour « {recherche} ».")
            element = elements[0]

        appareil = self._appareil()
        if type_api == "track":
            # Lancé dans le contexte de son album, pour que la musique continue après.
            self._appel(
                self._sp.start_playback,
                device_id=appareil,
                context_uri=element["album"]["uri"],
                offset={"uri": element["uri"]},
            )
            artistes = ", ".join(a["name"] for a in element["artists"])
            return f"Lecture du morceau « {element['name']} » de {artistes}."
        self._appel(self._sp.start_playback, device_id=appareil, context_uri=element["uri"])
        return f"Lecture {'de la playlist' if type_api == 'playlist' else 'de'} « {element['name']} »."

    def controler(self, action: str, niveau: int | None = None) -> str:
        if action == "pause":
            self._appel(self._sp.pause_playback)
            return "Lecture en pause."
        if action == "reprendre":
            self._appel(self._sp.start_playback, device_id=self._appareil())
            return "Lecture reprise."
        if action == "suivant":
            self._appel(self._sp.next_track)
            return "Morceau suivant."
        if action == "precedent":
            self._appel(self._sp.previous_track)
            return "Morceau précédent."
        if action in ("volume_plus", "volume_moins", "volume"):
            return self._regler_volume(action, niveau)
        if action == "en_cours":
            return self._en_cours()
        raise ValueError(f"Action inconnue : {action}")

    # --- Détails ---

    def _regler_volume(self, action: str, niveau: int | None) -> str:
        lecture = self._appel(self._sp.current_playback)
        if not lecture or not lecture.get("device"):
            raise RuntimeError("Aucun appareil Spotify actif.")
        appareil = lecture["device"]
        if not appareil.get("supports_volume", True):
            raise RuntimeError(f"L'appareil « {appareil['name']} » ne permet pas de régler le volume.")
        actuel = appareil["volume_percent"] or 0
        if action == "volume":
            if niveau is None:
                raise ValueError("Précise le niveau de volume voulu (0 à 100).")
            cible = niveau
        else:
            cible = actuel + (PAS_VOLUME if action == "volume_plus" else -PAS_VOLUME)
        cible = max(0, min(100, cible))
        self._appel(self._sp.volume, cible, device_id=appareil["id"])
        return f"Volume passé de {actuel} à {cible} %."

    def _en_cours(self) -> str:
        lecture = self._appel(self._sp.current_playback)
        if not lecture or not lecture.get("item"):
            return "Rien n'est en cours de lecture."
        morceau = lecture["item"]
        artistes = ", ".join(a["name"] for a in morceau.get("artists", []))
        etat = "en lecture" if lecture["is_playing"] else "en pause"
        return (
            f"« {morceau['name']} » de {artistes} ({etat}), sur « {lecture['device']['name']} », "
            f"volume {lecture['device']['volume_percent']} %."
        )

    def _chercher_dans_mes_playlists(self, recherche: str) -> dict | None:
        cible = recherche.lower()
        playlists = self._appel(self._sp.current_user_playlists, limit=50)["items"]
        return next((p for p in playlists if p and cible in p["name"].lower()), None)

    def _appareil(self) -> str:
        """Renvoie l'appareil de lecture, en ouvrant Spotify sur ce PC si besoin."""
        appareils = self._appel(self._sp.devices)["devices"]
        if not appareils:
            ouvrir_appli()
            # L'appli met quelques secondes à se déclarer auprès de Spotify.
            debut = time.monotonic()
            while not appareils and time.monotonic() - debut < 15:
                time.sleep(1)
                appareils = self._appel(self._sp.devices)["devices"]
        if not appareils:
            raise RuntimeError(
                "Aucun appareil Spotify disponible. Ouvrez Spotify sur ce PC et réessayez."
            )
        actif = next((a for a in appareils if a["is_active"]), None)
        ordinateur = next((a for a in appareils if a["type"] == "Computer"), None)
        return (actif or ordinateur or appareils[0])["id"]

    def _appel(self, fonction, *args, **kwargs):
        """Appelle l'API en traduisant ses erreurs en messages compréhensibles."""
        if self._auth.cache_handler.get_cached_token() is None:
            raise RuntimeError(
                "Spotify n'est pas encore connecté : lancez « python connexion_spotify.py »."
            )
        try:
            return fonction(*args, **kwargs)
        except spotipy.SpotifyException as erreur:
            if erreur.reason == "PREMIUM_REQUIRED":
                raise RuntimeError("Cette commande nécessite un compte Spotify Premium.") from None
            if erreur.reason == "NO_ACTIVE_DEVICE" or erreur.http_status == 404:
                raise RuntimeError(
                    "Aucun appareil Spotify actif : lancez d'abord de la musique."
                ) from None
            raise RuntimeError(f"Erreur Spotify ({erreur.http_status}) : {erreur.msg}") from None
