"""
Fabrique les textures de téléviseur à tube : le grain et les lignes de balayage de
l'ouverture « L'allumage du poste », et la neige du zapping.

Écrit dans appli/mire/icone : grain.png, balayage.png et neige.png, de petits motifs que
l'interface répète sur tout l'écran (Ouverture.qml, NeigeZapping.qml).
Lancement : python fabriquer_textures.py
"""

import random
import sys
from pathlib import Path

from PySide6.QtGui import QColor, QGuiApplication, QImage

SORTIE = Path(__file__).parent.parent / "appli" / "mire" / "icone"
# Grain : un carré assez grand pour que la répétition ne se voie pas à l'œil.
COTE_GRAIN = 220
# Graine fixe : le fichier produit est le même à chaque lancement, donc pas de bruit dans git.
GRAINE = 1953
# Neige : opaque, à la différence du grain, parce qu'elle doit cacher l'image et non la voiler.
COTE_NEIGE = 256
GRAINE_NEIGE = 1987
# Balayage : deux lignes vides, deux lignes sombres, comme dans la maquette.
HAUTEUR_BALAYAGE = 4
LIGNES_VIDES = 2
OPACITE_LIGNE = 0.45


def grain() -> QImage:
    """Bruit gris : chaque point a sa clarté et sa transparence tirées au hasard."""
    hasard = random.Random(GRAINE)
    image = QImage(COTE_GRAIN, COTE_GRAIN, QImage.Format.Format_ARGB32)
    for y in range(COTE_GRAIN):
        for x in range(COTE_GRAIN):
            clarte = hasard.randrange(256)
            image.setPixelColor(x, y, QColor(clarte, clarte, clarte, hasard.randrange(256)))
    return image


def neige() -> QImage:
    """Bruit gris opaque : la neige d'un poste qui ne reçoit rien."""
    hasard = random.Random(GRAINE_NEIGE)
    image = QImage(COTE_NEIGE, COTE_NEIGE, QImage.Format.Format_RGB32)
    for y in range(COTE_NEIGE):
        for x in range(COTE_NEIGE):
            clarte = hasard.randrange(256)
            image.setPixelColor(x, y, QColor(clarte, clarte, clarte))
    return image


def balayage() -> QImage:
    image = QImage(1, HAUTEUR_BALAYAGE, QImage.Format.Format_ARGB32)
    for y in range(HAUTEUR_BALAYAGE):
        opacite = 0 if y < LIGNES_VIDES else round(OPACITE_LIGNE * 255)
        image.setPixelColor(0, y, QColor(0, 0, 0, opacite))
    return image


def main() -> int:
    application = QGuiApplication(sys.argv)      # nécessaire pour dessiner avec Qt
    SORTIE.mkdir(parents=True, exist_ok=True)
    grain().save(str(SORTIE / "grain.png"))
    balayage().save(str(SORTIE / "balayage.png"))
    neige().save(str(SORTIE / "neige.png"))
    print(f"Textures écrites dans {SORTIE}")
    del application
    return 0


if __name__ == "__main__":
    sys.exit(main())
