"""
Visuels de l'installeur Windows (Inno Setup), aux couleurs de Mire.

Dessine deux images BMP dans le dossier donné en argument :
  - assistant.bmp : grand visuel de la première et de la dernière page (logo, filet, sept barres de mire,
                    logo de l'éditeur dans une bande noire en bas) ;
  - vignette.bmp  : petite mire carrée, en haut à droite des autres pages.
Elles sont redessinées à chaque build plutôt que gardées dans le dépôt : couleurs et police viennent de
l'appli, elles ne peuvent pas diverger.

Lancement : python outils/visuels_installeur.py <dossier de sortie>
Dépendance : PySide6 (déjà celle de l'appli), en rendu hors écran.
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")       # pas d'écran sur la machine de build

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QImage, QPainter  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
POLICE_TITRE = RACINE / "appli" / "mire" / "polices" / "Unbounded.ttf"
# Logo de l'éditeur, déjà détouré (essais/fabriquer_logo_editeur.py) : le même que dans « À propos ».
LOGO_EDITEUR = RACINE / "appli" / "mire" / "icone" / "icare_dedale.png"

# Les mêmes valeurs que dans appli/mire/qml/Jetons.qml (fond, blanc de crête, une encre par rayon).
FOND = "#0c0c0c"
CRETE = "#f6f6f0"
ENCRES = ("#bdbdb6", "#e4cf1c", "#1cc4d2", "#33c04d", "#d443bd", "#e6432e", "#3a5be0")

# Inno Setup attend 164 x 314 et 55 x 55 à l'échelle 100 % ; on dessine au double pour les écrans denses.
ECHELLE = 2
TAILLE_ASSISTANT = (164 * ECHELLE, 314 * ECHELLE)
TAILLE_VIGNETTE = (55 * ECHELLE, 55 * ECHELLE)

MARGE = 0.11                # marge du logo, en part de la largeur
HAUT_LOGO = 0.10            # haut du logo, en part de la hauteur
CORPS_LOGO = 0.17           # hauteur des lettres, en part de la largeur
FILET = 0.012               # épaisseur du filet sous le logo, en part de la hauteur
HAUT_BARRES = 0.38          # la mire occupe le bas du visuel, à partir de cette hauteur
PART_BANDE_EDITEUR = 0.24   # bande noire du bas, sous les barres, qui porte le logo de l'éditeur
PART_LOGO_EDITEUR = 0.86    # hauteur du logo de l'éditeur, en part de cette bande
GRAISSE_LOGO = 700


def peindre_barres(peintre: QPainter, zone: QRectF) -> None:
    """Sept barres verticales de même largeur, sans jour entre elles (la dernière absorbe l'arrondi)."""
    largeur = zone.width() / len(ENCRES)
    for rang, encre in enumerate(ENCRES):
        gauche = zone.left() + round(rang * largeur)
        droite = zone.right() if rang == len(ENCRES) - 1 else zone.left() + round((rang + 1) * largeur)
        peintre.fillRect(QRectF(gauche, zone.top(), droite - gauche, zone.height()), QColor(encre))


def peindre_logo_editeur(peintre: QPainter, zone: QRectF, logo: QImage) -> None:
    """Logo de l'éditeur centré dans la zone, aussi haut que PART_LOGO_EDITEUR le permet."""
    hauteur = PART_LOGO_EDITEUR * zone.height()
    largeur = logo.width() * hauteur / logo.height()
    peintre.drawImage(QRectF(zone.center().x() - largeur / 2, zone.center().y() - hauteur / 2, largeur, hauteur), logo)


def dessiner_assistant(famille: str, logo_editeur: QImage) -> QImage:
    largeur, hauteur = TAILLE_ASSISTANT
    image = QImage(largeur, hauteur, QImage.Format.Format_RGB32)
    image.fill(QColor(FOND))
    peintre = QPainter(image)
    peintre.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    police = QFont(famille)
    police.setPixelSize(round(CORPS_LOGO * largeur))
    police.setWeight(QFont.Weight(GRAISSE_LOGO))
    peintre.setFont(police)
    peintre.setPen(QColor(CRETE))
    marge = MARGE * largeur
    cadre = peintre.boundingRect(QRectF(marge, HAUT_LOGO * hauteur, largeur, hauteur), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, "Mire")
    peintre.drawText(cadre, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, "Mire")
    # Le filet aux sept couleurs sous le logo, comme dans la colonne de gauche de l'appli.
    peindre_barres(peintre, QRectF(marge, cadre.bottom() + 0.012 * hauteur, cadre.width(), max(2, round(FILET * hauteur))))
    # Les barres s'arrêtent au-dessus de la bande de l'éditeur, qui signe le bas du visuel.
    haut_barres = round(HAUT_BARRES * hauteur)
    haut_bande = hauteur - round(PART_BANDE_EDITEUR * hauteur)
    peindre_barres(peintre, QRectF(0, haut_barres, largeur, haut_bande - haut_barres))
    peintre.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    peindre_logo_editeur(peintre, QRectF(0, haut_bande, largeur, hauteur - haut_bande), logo_editeur)
    peintre.end()
    return image


def dessiner_vignette() -> QImage:
    largeur, hauteur = TAILLE_VIGNETTE
    image = QImage(largeur, hauteur, QImage.Format.Format_RGB32)
    image.fill(QColor(FOND))
    peintre = QPainter(image)
    peindre_barres(peintre, QRectF(0, 0, largeur, hauteur))
    peintre.end()
    return image


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    sortie = Path(sys.argv[1])
    sortie.mkdir(parents=True, exist_ok=True)
    application = QGuiApplication(sys.argv)     # noqa: F841 : nécessaire au dessin du texte
    identifiant = QFontDatabase.addApplicationFont(str(POLICE_TITRE))
    familles = QFontDatabase.applicationFontFamilies(identifiant)
    if not familles:
        print(f"Police du logo introuvable : {POLICE_TITRE}", file=sys.stderr)
        return 1
    logo_editeur = QImage(str(LOGO_EDITEUR))
    if logo_editeur.isNull():
        print(f"Logo de l'éditeur introuvable : {LOGO_EDITEUR}", file=sys.stderr)
        return 1
    for nom, image in (("assistant.bmp", dessiner_assistant(familles[0], logo_editeur)), ("vignette.bmp", dessiner_vignette())):
        if not image.save(str(sortie / nom), "BMP"):
            print(f"Image non écrite : {sortie / nom}", file=sys.stderr)
            return 1
        print(f"{nom} : {image.width()} x {image.height()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
