"""Crée le raccourci « Vision » sur le Bureau (lancement sans console).

    python creer_raccourci.py                # raccourci sur le Bureau
    python creer_raccourci.py --demarrage    # et lancement avec Windows (réduit dans la barre système)
    python creer_raccourci.py --sans-demarrage  # retire le lancement automatique

Le lancement avec Windows est le même que `main.py --installer-demarrage` (vision/demarrage.py).
"""

import argparse
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from vision import demarrage

DOSSIER = Path(__file__).resolve().parent
ICONE = DOSSIER / "vision.ico"
PYTHONW = DOSSIER / ".venv" / "Scripts" / "pythonw.exe"
MAIN = DOSSIER / "main.py"


def dessiner_icone() -> None:
    """Disque sombre, anneau lumineux et gemme jaune (la pierre de l'esprit de Vision)."""
    taille = 256
    image = Image.new("RGBA", (taille, taille), (0, 0, 0, 0))
    dessin = ImageDraw.Draw(image)
    dessin.ellipse((8, 8, 248, 248), fill=(18, 22, 38, 255))

    halo = Image.new("RGBA", (taille, taille), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((34, 34, 222, 222), outline=(70, 200, 255, 255), width=14)
    image.alpha_composite(halo.filter(ImageFilter.GaussianBlur(10)))
    dessin.ellipse((40, 40, 216, 216), outline=(150, 230, 255, 255), width=6)

    gemme = [(128, 78), (170, 128), (128, 178), (86, 128)]
    lueur = Image.new("RGBA", (taille, taille), (0, 0, 0, 0))
    ImageDraw.Draw(lueur).polygon(gemme, fill=(255, 200, 40, 255))
    image.alpha_composite(lueur.filter(ImageFilter.GaussianBlur(14)))
    dessin.polygon(gemme, fill=(255, 205, 50, 255))
    dessin.polygon([(128, 78), (170, 128), (128, 128)], fill=(255, 235, 140, 255))

    image.save(ICONE, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])


def _powershell(script: str) -> str:
    return subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        capture_output=True, check=True, encoding="utf-8",
    ).stdout.strip()


def creer_raccourci(dossier_cible: str) -> Path:
    """Crée Vision.lnk dans un dossier spécial Windows (« Desktop », « Startup »...)."""
    # GetFolderPath gère le Bureau déplacé dans OneDrive.
    dossier = Path(_powershell(f"[Environment]::GetFolderPath('{dossier_cible}')"))
    raccourci = dossier / "Vision.lnk"
    _powershell(
        "$r = (New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}'); "
        "$r.TargetPath = '{cible}'; $r.Arguments = '\"{main}\"'; "
        "$r.WorkingDirectory = '{dossier}'; $r.IconLocation = '{icone}'; "
        "$r.Description = 'Vision, assistant vocal'; $r.Save()".format(
            lnk=raccourci, cible=PYTHONW, main=MAIN, dossier=DOSSIER, icone=ICONE
        )
    )
    return raccourci


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demarrage", action="store_true", help="lancer Vision avec Windows")
    parser.add_argument("--sans-demarrage", action="store_true", help="ne plus lancer Vision avec Windows")
    args = parser.parse_args()

    dessiner_icone()
    print(f"Raccourci créé : {creer_raccourci('Desktop')}")
    if args.demarrage:
        print(f"Lancement avec Windows activé : {demarrage.installer()}")
    if args.sans_demarrage:
        demarrage.retirer()
        print("Lancement avec Windows désactivé.")


if __name__ == "__main__":
    main()
