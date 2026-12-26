"""
Essai : tout ce qui se lit à l'écran passe par qsTr, et par phrases entières.

Un texte oublié resterait en français dans une autre langue, sans aucune erreur. On relève donc chaque chaîne des écrans
QML : soit elle est dans un qsTr, soit elle ne se lit pas (une clé, une touche, une couleur), soit elle est dans la courte
liste des exceptions, avec sa raison. Une phrase assemblée par « + » est signalée elle aussi : « "Rayon " + nom » fige
l'ordre des mots du français. On l'écrit Jetons.phrase(qsTr("Rayon %1"), nom).

Limite : un mot seul, en minuscules, ne se distingue d'un code que s'il est donné à une propriété affichée (AFFICHEES).

Lancement : python test_textes_ecrans.py   (code de sortie 1 au premier signalement)
"""
import re
import sys
from pathlib import Path
from typing import NamedTuple

ECRANS = Path(__file__).parent.parent / "appli" / "mire" / "qml"
# Les propriétés dont la valeur est montrée, ou lue par un lecteur d'écran : même « vu » doit y passer par qsTr.
AFFICHEES = re.compile(r"(?<![\w.])(text|texte|titre|aide|mots|droite|dit|phrase|t|title|placeholderText|libelle|nomAccessible|Accessible\.(?:name|description))"
                       r"\s*:(?:(?!,\s*[\w.]+\s*:)[^;{}\n])*$")
DANS_UN_QSTR = re.compile(r'\b(?:qsTr|qsTranslate)\((?:"(?:[^"\\]|\\.)*",\s*)*$')
COLLE = re.compile(r"(?<!\+)\+\s*$"), re.compile(r"^\s*\+(?!\+)")
UNE_CLE = re.compile(r"^(?:[a-z-]+[:@].*|\.\./.*|[a-z]+[A-Z]\w*|#[0-9a-fA-F]+|(?:https?|file):.*|rgb\(|[\W\d]*|\\u[0-9a-f]{4} ?|\\n)$")
SE_LIT = re.compile(r"[A-ZÀ-Ý]|[a-zà-ÿ].*\s.*[a-zà-ÿ]|[à-ÿ]")
UNE_TOUCHE = re.compile(r"\bsequences?\s*:")
VALEURS_DE_BASE = {"Films", "Séries", "Musique", "Vidéos perso"}        # des clés ; leur nom affiché vient de Jetons.nomDuRayon
NOMS_PROPRES = {"Mire", "Mire ", "mpv (libmpv)", "FFmpeg", "libass, libplacebo, dav1d", "segno, certifi", "python-mpv", "TMDB", "Radio Browser",
                "Unbounded, Schibsted Grotesk", "ISC, LGPL 2.1, BSD", "LGPL 3", "BSD, MPL 2.0"}
# Écrit tel quel sur le clavier, exemple de nom de fichier, lettres de la réglette.
# « CH » : le mot écrit sur la touche des télécommandes, gardé partout.
# « AM » et « PM » : les heures sur douze heures n'existent qu'en anglais.
AUTRES = {"OK", "AM", "PM", "CH", "F11", "Tab", "ctrl ⌘ F", "F1  ?", "M", "Abyss (1989).mkv", "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
          "%1, %2", "%1"}
# L'origine d'une séance est rangée dans le journal des lectures, en base : elle ne change pas avec la langue.
RANGE_EN_BASE = {("Principal.qml", "Chaîne ")}


class Chaine(NamedTuple):
    ligne: int
    avant: str       # le code qui précède, sur la même ligne
    texte: str
    apres: str


def chaines(source: str) -> list[Chaine]:
    """Chaque chaîne d'un écran, hors commentaires. Un automate : une expression régulière prendrait « // » d'une adresse pour un commentaire."""
    trouvees, i, ligne, debut_de_ligne = [], 0, 1, 0
    while i < len(source):
        c = source[i]
        if c == "\n":
            ligne, debut_de_ligne = ligne + 1, i + 1
        elif source.startswith("//", i):
            i = source.find("\n", i)
            if i < 0:
                break
            continue
        elif source.startswith("/*", i):
            fin = source.index("*/", i) + 2
            ligne += source.count("\n", i, fin)
            i = fin
            continue
        elif c == "/" and re.search(r"[(,=:!&|?]\s*$", source[debut_de_ligne:i]):      # une expression régulière de JavaScript
            i = re.compile(r"/(?:[^/\\\n]|\\.)+/").match(source, i).end()
            continue
        elif c in "\"'`":
            fin = re.compile(rf"(?:[^{c}\\]|\\.)*{c}", re.DOTALL).match(source, i + 1).end()
            avant = source[debut_de_ligne:i]
            # Une phrase coupée après « ? » ou « : » : ce qui la précède est à la ligne du dessus.
            if not avant.strip(" ?:+"):
                avant = source[source.rfind("\n", 0, max(0, debut_de_ligne - 1)) + 1:i].replace("\n", " ")
            trouvees.append(Chaine(ligne, avant, source[i + 1:fin - 1], source[fin:source.find("\n", fin) + 1 or None]))
            i = fin
            continue
        i += 1
    return trouvees


def reproche(fichier: str, c: Chaine) -> str:
    """Ce qui ne va pas dans cette chaîne, ou rien."""
    if DANS_UN_QSTR.search(c.avant):
        return "un bout de phrase : une espace au bord" if c.texte != c.texte.strip() else ""
    if UNE_CLE.match(c.texte) or c.texte in VALEURS_DE_BASE | NOMS_PROPRES | AUTRES or UNE_TOUCHE.search(c.avant):
        return ""
    if re.match(r"\s*:", c.apres) and re.search(r"(?:[{,]|^)\s*$", c.avant):        # une clé d'objet
        return ""
    if (fichier, c.texte) in RANGE_EN_BASE or re.search(r"[!=]==?\s*$", c.avant) or re.match(r"\s*[!=]==", c.apres):
        return ""
    if COLLE[0].search(c.avant) or COLLE[1].match(c.apres):
        return "une phrase assemblée"
    return "hors de qsTr" if SE_LIT.search(c.texte) or AFFICHEES.search(c.avant) else ""


def signalements(fichier: str, source: str) -> list[str]:
    return [f"{fichier}:{c.ligne} : « {c.texte} », {quoi}" for c in chaines(source) if (quoi := reproche(fichier, c))]


PIEGES = {'text: "Lecture"': 1, 'text: vu ? "vu" : ""': 1, 'texte: "Rayon " + nom': 1, 'text: n + " titres"': 1, 'text: qsTr("Rayon ") + nom': 1,
          'text: qsTr("Rayon %1")': 0, 'text: Jetons.phrase(qsTr("aucune", "playlist"), n)': 0, 'picto: "lecture"': 0, 'cle: "tri@" + rayon': 0,
          'source: "https://a.b/c"; text: "Oui"': 1, '// text: "Lecture"': 0, 'Shortcut { sequences: ["Escape", "Backspace"] }': 0}


def main() -> int:
    # Le relevé doit voir ce qu'il cherche : sans cela, un motif cassé passerait pour un code sans reproche.
    rates = [piege for piege, attendu in PIEGES.items() if len(signalements("Piege.qml", piege + "\n")) != attendu]
    fichiers = [*sorted(ECRANS.glob("*.qml")), *sorted(ECRANS.glob("*.js"))]
    trouves = [s for f in fichiers for s in signalements(f.name, f.read_text(encoding="utf-8"))]
    for echec in [f"le relevé se trompe sur « {p} »" for p in rates] + trouves:
        print("ÉCHEC :", echec)
    if not rates and not trouves:
        print(f"{len(fichiers)} écrans : tout ce qui se lit passe par qsTr, en phrases entières.")
    return 1 if rates or trouves else 0


if __name__ == "__main__":
    sys.exit(main())
