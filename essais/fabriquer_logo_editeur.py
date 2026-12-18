"""Fabrique appli/mire/icone/icare_dedale.png, le logo de l'éditeur sans fond.

Usage : python essais/fabriquer_logo_editeur.py [logo source]

La source est le logo d'Icare & Dédale « sombre » (crème et or sur bleu marine, 600 × 600,
sans transparence), rangée hors du dépôt. Mire est noire : on retire le bleu marine pour que
le logo tienne sur son fond, puis on recadre sur ce qui reste visible. Le PNG produit est
versionné ; ce script ne sert qu'à le refaire si la source change.
"""
import sys
from pathlib import Path

from PySide6.QtGui import QColor, QGuiApplication, QImage

RACINE = Path(__file__).resolve().parent.parent
SOURCE_PAR_DEFAUT = Path.home() / "Downloads/IcareEtDedale/integration/ludus-latinus/logo_icare_dedale_sombre.png"
SORTIE = RACINE / "appli" / "mire" / "icone" / "icare_dedale.png"

FOND = QColor("#141b2d")    # bleu marine du fond de la source
ECART_OPAQUE = 140          # écart au fond à partir duquel un pixel est entièrement opaque
ALPHA_VISIBLE = 20          # en dessous, un pixel ne compte pas pour le recadrage


def detourer(image: QImage) -> QImage:
    """Retire le fond uni de l'image et la recadre sur le dessin.

    L'opacité d'un pixel suit son écart au fond (le crème et l'or en sont loin) ; sa
    couleur est « dé-mélangée » du fond, pour que les bords lissés ne gardent pas de
    liseré bleu une fois posés sur le noir de Mire.
    """
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    fr, fv, fb = FOND.red(), FOND.green(), FOND.blue()
    gauche, haut, droite, bas = image.width(), image.height(), -1, -1
    for y in range(image.height()):
        for x in range(image.width()):
            c = image.pixelColor(x, y)
            ecart = max(abs(c.red() - fr), abs(c.green() - fv), abs(c.blue() - fb))
            a = min(1.0, ecart / ECART_OPAQUE)
            if a * 255 < 1:
                image.setPixelColor(x, y, QColor(0, 0, 0, 0))
                continue
            r = min(255, max(0, round(fr + (c.red() - fr) / a)))
            v = min(255, max(0, round(fv + (c.green() - fv) / a)))
            b = min(255, max(0, round(fb + (c.blue() - fb) / a)))
            image.setPixelColor(x, y, QColor(r, v, b, round(a * 255)))
            if a * 255 > ALPHA_VISIBLE:
                gauche, haut = min(gauche, x), min(haut, y)
                droite, bas = max(droite, x), max(bas, y)
    if droite < 0:
        raise ValueError("aucun dessin trouvé : la source n'a-t-elle que le fond ?")
    return image.copy(gauche, haut, droite - gauche + 1, bas - haut + 1)


def main() -> int:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE_PAR_DEFAUT
    _application = QGuiApplication(sys.argv)
    image = QImage(str(source))
    if image.isNull():
        print(f"Source illisible : {source}", file=sys.stderr)
        return 1
    logo = detourer(image)
    if not logo.save(str(SORTIE), "PNG"):
        print(f"Image non écrite : {SORTIE}", file=sys.stderr)
        return 1
    print(f"{SORTIE.name} : {logo.width()} x {logo.height()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
