"""
Fabrique l'icône de Mire : le M dessiné par sept barres aux couleurs de l'habillage.

Écrit dans appli/mire/icone : mire.svg (dessin de référence), mire.png (1024 px, sert
aussi à fabriquer l'icône du Mac) et mire.ico (Windows, plusieurs tailles).
Lancement : python fabriquer_icone.py
"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPainterPath

SORTIE = Path(__file__).parent.parent / "appli" / "mire" / "icone"
# Dessin sur une grille de 120 : carré noir arrondi, sept barres posées sur la même ligne de pied.
COTE = 120
RAYON_COIN = 26
FOND = "#0b0b0b"
PIED = 108
LARGEUR_BARRE = 12
PAS = 14
PREMIERE_BARRE = 12
# Couleurs des sept barres de la mire, hauteur de chacune : hautes au bord, basses au centre, d'où le M.
BARRES = [("#c9c9c1", 96), ("#e6d21a", 72), ("#1fb8cd", 52), ("#2fb344", 36), ("#d43fc0", 52), ("#e8452c", 72), ("#3a55e0", 96)]
TAILLES_ICO = (16, 24, 32, 48, 64, 128, 256)
TAILLE_PNG = 1024


def dessiner(taille: int) -> QImage:
    image = QImage(taille, taille, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    peintre = QPainter(image)
    peintre.setRenderHint(QPainter.RenderHint.Antialiasing)
    peintre.scale(taille / COTE, taille / COTE)
    fond = QPainterPath()
    fond.addRoundedRect(QRectF(0, 0, COTE, COTE), RAYON_COIN, RAYON_COIN)
    peintre.fillPath(fond, QColor(FOND))
    for rang, (couleur, hauteur) in enumerate(BARRES):
        peintre.fillRect(QRectF(PREMIERE_BARRE + rang * PAS, PIED - hauteur, LARGEUR_BARRE, hauteur), QColor(couleur))
    peintre.end()
    return image


def en_png(image: QImage) -> bytes:
    tampon = QBuffer()
    tampon.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(tampon, "PNG")
    return bytes(tampon.data())


def ecrire_ico(chemin: Path) -> None:
    """Un .ico est un petit index suivi d'images ; depuis Windows Vista, elles peuvent être des PNG."""
    images = [(taille, en_png(dessiner(taille))) for taille in TAILLES_ICO]
    entete = struct.pack("<HHH", 0, 1, len(images))
    index, donnees = b"", b""
    debut = len(entete) + 16 * len(images)
    for taille, png in images:
        cote = 0 if taille == 256 else taille       # 256 se note 0 dans l'index
        index += struct.pack("<BBBBHHII", cote, cote, 0, 0, 1, 32, len(png), debut + len(donnees))
        donnees += png
    chemin.write_bytes(entete + index + donnees)


def ecrire_svg(chemin: Path) -> None:
    barres = "".join(
        f'<rect x="{PREMIERE_BARRE + rang * PAS}" y="{PIED - hauteur}" width="{LARGEUR_BARRE}" height="{hauteur}" fill="{couleur}"/>'
        for rang, (couleur, hauteur) in enumerate(BARRES)
    )
    chemin.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {COTE} {COTE}">'
        f'<rect width="{COTE}" height="{COTE}" rx="{RAYON_COIN}" fill="{FOND}"/>{barres}</svg>\n',
        encoding="utf-8",
    )


def main() -> int:
    application = QGuiApplication(sys.argv)      # nécessaire pour dessiner avec Qt
    SORTIE.mkdir(parents=True, exist_ok=True)
    dessiner(TAILLE_PNG).save(str(SORTIE / "mire.png"))
    ecrire_ico(SORTIE / "mire.ico")
    ecrire_svg(SORTIE / "mire.svg")
    print(f"Icône écrite dans {SORTIE}")
    del application
    return 0


if __name__ == "__main__":
    sys.exit(main())
