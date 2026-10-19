"""Accès à la webcam : une photo à la demande, encodée en JPEG base64."""

import base64
import threading
import time
from pathlib import Path

import cv2

DERNIERE_PHOTO = Path("derniere_photo.jpg")
DUREE_CHAUFFE = 1.0  # secondes


class Camera:
    def __init__(self, index: int = 0):
        self.index = index
        self._verrou = threading.Lock()

    def photo_base64(self, largeur_max: int = 1024) -> str:
        """Prend une photo et la renvoie en JPEG base64.

        La caméra est ouverte puis libérée à chaque photo, pour que le voyant
        ne reste pas allumé en permanence.
        """
        with self._verrou:
            cap = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
            try:
                if not cap.isOpened():
                    raise RuntimeError(f"Impossible d'ouvrir la caméra n°{self.index}.")
                # Les premières images sont souvent sombres le temps que
                # l'exposition automatique se règle.
                debut = time.monotonic()
                while time.monotonic() - debut < DUREE_CHAUFFE:
                    cap.read()
                ok, image = cap.read()
                if not ok:
                    raise RuntimeError("La caméra n'a renvoyé aucune image.")
            finally:
                cap.release()

        hauteur, largeur = image.shape[:2]
        if largeur > largeur_max:
            echelle = largeur_max / largeur
            image = cv2.resize(image, (largeur_max, int(hauteur * echelle)))

        ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            raise RuntimeError("Échec de l'encodage JPEG.")
        # Copie sur disque pour pouvoir vérifier ce que Vision a vu.
        DERNIERE_PHOTO.write_bytes(jpeg.tobytes())
        return base64.standard_b64encode(jpeg.tobytes()).decode("ascii")
