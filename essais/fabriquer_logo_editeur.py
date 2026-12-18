"""Fabrique le logo d'Icare & Dédale à fond transparent, pour Mire.

Usage : python essais/fabriquer_logo_editeur.py [dossier des logos du studio] [dossier de sortie] [--clair]

Sorties (dans appli/mire/icone, versionnées ; ce script ne sert qu'à les refaire) :
  - icare_dedale.svg : logo vertical sans fond, recadré sur le dessin ;
  - icare_dedale.png : le même, rendu à 1600 px de haut avant recadrage.
Avec --clair, les variantes à encre foncée (pour un fond clair) sont écrites dans le dossier
de sortie sous les noms icare_dedale_clair.svg / .png : elles ne servent qu'aux planches de contrôle.

Pourquoi pas un simple détourage : dans les logos du studio, chaque plume de l'aile porte un
contour de la couleur du fond (« paint-order: stroke »), qui la sépare de la plume d'avant et du
labyrinthe. Sans fond, ce contour deviendrait un liseré bleu marine. On le remplace par une
DÉCOUPE : chaque plume est masquée par le contour des plumes posées après elle, et le labyrinthe
par le contour de toutes. Le résultat est vraiment transparent entre les plumes, quel que soit le
fond, et reste vectoriel.

Le rendu PNG passe par Microsoft Edge sans fenêtre, comme le script du studio
(IcareEtDedale/logo/generer_logos.py) : le module SVG de Qt ne gère pas les masques.
Windows seulement, ce n'est qu'un outil de fabrication.
"""
import copy
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from PySide6.QtGui import QGuiApplication, QImage

RACINE = Path(__file__).resolve().parent.parent
LOGOS_PAR_DEFAUT = Path.home() / "Downloads" / "IcareEtDedale" / "logo"
SORTIE = RACINE / "appli" / "mire" / "icone"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
N = f"{{{SVG_NS}}}"

COTE_RENDU = 1600        # côté du rendu carré, en pixels, avant recadrage
ALPHA_VISIBLE = 8        # en dessous, un pixel ne compte pas pour le recadrage
MARGE_VB = 4             # marge laissée autour du dessin dans le viewBox recadré (unités du SVG)
# Région des masques, en unités du repère de l'aile : large pour ne jamais rogner un trait.
REGION = {"maskUnits": "userSpaceOnUse", "x": "-1000", "y": "-1000", "width": "3000", "height": "3000"}


def masque(ident: str, chemins: list[ET.Element], trait: dict[str, str]) -> ET.Element:
    """Masque blanc partout, sauf le contour (en noir) des chemins donnés."""
    m = ET.Element(N + "mask", {"id": ident, **REGION})
    ET.SubElement(m, N + "rect", {"x": "-1000", "y": "-1000", "width": "3000", "height": "3000", "fill": "white"})
    groupe = ET.SubElement(m, N + "g", {"fill": "none", "stroke": "black", **trait})
    for chemin in chemins:
        groupe.append(copy.deepcopy(chemin))
    return m


def sans_fond(source: Path) -> ET.ElementTree:
    """Retire le fond du logo et change le contour des plumes en découpe (voir l'en-tête)."""
    arbre = ET.parse(source)
    racine = arbre.getroot()
    for rect in racine.findall(N + "rect"):
        racine.remove(rect)
    labyrinthe = racine.find(f".//{N}g[@id='labyrinthe']")
    aile = racine.find(f".//{N}g[@id='aile']")
    if labyrinthe is None or aile is None:
        raise ValueError(f"labyrinthe ou aile introuvable dans {source.name} : le logo a-t-il changé ?")
    # Le contour gardé pour les masques : même épaisseur et mêmes jointures que dans le logo.
    trait = {"stroke-width": aile.get("stroke-width", "8"), "stroke-linejoin": aile.get("stroke-linejoin", "round")}
    for attribut in ("stroke", "stroke-width", "paint-order"):
        aile.attrib.pop(attribut, None)
    plumes = [g for g in aile if g.tag == N + "g"]
    chemins = [g.find(N + "path") for g in plumes]

    defs = ET.Element(N + "defs")
    # Le labyrinthe et l'aile ont le même repère (même translate) : les masques y sont écrits.
    defs.append(masque("decoupe-labyrinthe", chemins, trait))
    labyrinthe.set("mask", "url(#decoupe-labyrinthe)")
    for rang, plume in enumerate(plumes[:-1]):
        defs.append(masque(f"decoupe-plume-{rang}", chemins[rang + 1:], trait))
        plume.set("mask", f"url(#decoupe-plume-{rang})")
    racine.insert(0, defs)
    return arbre


def rendre(svg: Path, png: Path) -> None:
    """Rendu carré par Edge sans fenêtre, sur fond transparent."""
    page = svg.with_suffix(".html")
    page.write_text(f'<html><body style="margin:0"><img src="{svg.name}" '
                    f'style="width:{COTE_RENDU}px;height:{COTE_RENDU}px;display:block"></body></html>', encoding="utf-8")
    profil = Path(tempfile.gettempdir()) / "mire_logo_edge"
    # Pas de capture des sorties : les processus enfants d'Edge gardent les tubes ouverts (même piège
    # que dans le script du studio).
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--default-background-color=00000000", f"--user-data-dir={profil}",
                    f"--window-size={COTE_RENDU},{COTE_RENDU}", f"--screenshot={png}", page.as_uri()],
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    page.unlink()


def boite_visible(image: QImage) -> tuple[int, int, int, int]:
    """Plus petit rectangle (gauche, haut, droite, bas) qui contient tout pixel assez opaque."""
    gauche, haut, droite, bas = image.width(), image.height(), -1, -1
    for y in range(image.height()):
        for x in range(image.width()):
            if image.pixelColor(x, y).alpha() > ALPHA_VISIBLE:
                gauche, haut = min(gauche, x), min(haut, y)
                droite, bas = max(droite, x), max(bas, y)
    if droite < 0:
        raise ValueError("rendu vide : Edge a-t-il échoué ?")
    return gauche, haut, droite, bas


def fabriquer(source: Path, svg_sortie: Path, png_sortie: Path) -> None:
    arbre = sans_fond(source)
    racine = arbre.getroot()
    _, _, largeur_vb, hauteur_vb = (float(v) for v in racine.get("viewBox").split())
    with tempfile.TemporaryDirectory() as dossier:
        svg_tmp = Path(dossier) / "logo.svg"
        png_tmp = Path(dossier) / "logo.png"
        arbre.write(svg_tmp, encoding="utf-8", xml_declaration=False)
        rendre(svg_tmp, png_tmp)
        image = QImage(str(png_tmp))
    if image.isNull():
        raise RuntimeError("rendu d'Edge illisible")
    gauche, haut, droite, bas = boite_visible(image)
    # Le PNG garde une marge de 2 px, pour que le lissage du bord ne soit pas coupé.
    g, h = max(0, gauche - 2), max(0, haut - 2)
    d, b = min(image.width() - 1, droite + 2), min(image.height() - 1, bas + 2)
    image.copy(g, h, d - g + 1, b - h + 1).save(str(png_sortie), "PNG")
    # Le SVG est recadré de même : viewBox ramené au dessin (pixels → unités du SVG).
    echelle = largeur_vb / image.width()
    x0, y0 = gauche * echelle - MARGE_VB, haut * echelle - MARGE_VB
    l, hh = (droite - gauche) * echelle + 2 * MARGE_VB, (bas - haut) * echelle + 2 * MARGE_VB
    racine.set("viewBox", f"{x0:.1f} {y0:.1f} {l:.1f} {hh:.1f}")
    racine.set("width", f"{l:.0f}")
    racine.set("height", f"{hh:.0f}")
    arbre.write(svg_sortie, encoding="utf-8", xml_declaration=False)
    print(f"{svg_sortie.name}, {png_sortie.name} : {d - g + 1} x {b - h + 1} px")


def main() -> int:
    arguments = [a for a in sys.argv[1:] if not a.startswith("--")]
    logos = Path(arguments[0]) if arguments else LOGOS_PAR_DEFAUT
    sortie = Path(arguments[1]) if len(arguments) > 1 else SORTIE
    clair = "--clair" in sys.argv
    _application = QGuiApplication(sys.argv)
    if not EDGE.exists():
        print(f"Edge introuvable : {EDGE}", file=sys.stderr)
        return 1
    if clair:
        fabriquer(logos / "logo-vertical-clair.svg", sortie / "icare_dedale_clair.svg", sortie / "icare_dedale_clair.png")
    else:
        fabriquer(logos / "logo-vertical-sombre.svg", sortie / "icare_dedale.svg", sortie / "icare_dedale.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
