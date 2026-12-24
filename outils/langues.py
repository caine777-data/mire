"""
Tient les fichiers de langue de Mire : relève les textes du code, puis fabrique ce que l'appli charge.

Pour chaque langue de `mire.langue.LANGUES`, met à jour `appli/mire/langues/mire_xx.ts` (à traduire, versionné) avec les
textes des écrans QML et des modules Python, sans toucher aux traductions déjà faites, puis en tire `mire_xx.qm`
(versionné aussi : ni l'appli lancée depuis les sources ni la CI n'ont à le fabriquer).

Lancement : python outils/langues.py              à relancer après tout texte ajouté ou changé
            python outils/langues.py --controler  ne touche à rien ; code 1 si les fichiers ne sont plus à jour
"""

import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))

from mire.langue import DOSSIER, LANGUE_D_ORIGINE, LANGUES, en_francais  # noqa: E402

MIRE = RACINE / "appli" / "mire"
ENTETE = '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE TS>\n'
# lupdate ne connaît que les fonctions de Qt : on lui dit que `tr` de langue.py prend les mêmes arguments que `translate`.
NOTRE_PORTE = "translate+=tr"


def outil_de_qt(nom: str, *arguments: str) -> None:
    """Lance un outil de Qt livré avec PySide6. Par le module et non par son nom : il n'est pas dans le PATH partout."""
    lanceur = f"from PySide6.scripts.pyside_tool import {nom}; {nom}()"
    fini = subprocess.run([sys.executable, "-c", lanceur, *arguments], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
                          cwd=RACINE)
    if fini.returncode:
        raise RuntimeError(f"{nom} a échoué :\n{fini.stdout}{fini.stderr}")


def sources() -> list[str]:
    # langue.py définit `tr` et n'a aucun texte : lupdate y prendrait la définition pour un appel.
    modules = [m for m in sorted(MIRE.glob("*.py")) if m.name != "langue.py"]
    # Chemins courts : Windows borne la longueur d'une commande, et il y a plus de cent cinquante fichiers.
    return [str(f.relative_to(RACINE)) for f in (*sorted((MIRE / "qml").glob("*.qml")), *sorted((MIRE / "qml").glob("*.js")), *modules)]


def completer_le_francais(fichier: Path) -> None:
    """Remplit les pluriels du français, seuls textes que Qt ne sait pas rendre d'après l'original."""
    arbre = ET.parse(fichier)
    for message in arbre.iter("message"):
        if message.get("numerus") != "yes":
            continue
        traduction = message.find("translation")
        traduction.attrib.pop("type", None)
        original = message.findtext("source", "")
        for forme, nombre in zip(traduction.findall("numerusform"), (1, 2), strict=True):
            # « %n » reste : c'est Qt qui y écrit le nombre.
            forme.text = en_francais(original.replace("%n", "\0"), nombre).replace("\0", "%n")
    fichier.write_text(ENTETE + ET.tostring(arbre.getroot(), encoding="unicode") + "\n", encoding="utf-8", newline="\n")


def fabriquer(dossier: Path) -> None:
    """Met à jour les .ts de ce dossier et en tire les .qm."""
    for code in LANGUES:
        textes = dossier / f"mire_{code}.ts"
        # Sans numéros de ligne : ils changeraient à chaque retouche du code et noieraient les vraies différences.
        outil_de_qt("lupdate", *sources(), "-tr-function-alias", NOTRE_PORTE, "-locations", "none", "-no-obsolete",
                    "-source-language", LANGUE_D_ORIGINE, "-target-language", code, "-ts", str(textes))
        if code == LANGUE_D_ORIGINE:
            completer_le_francais(textes)
        outil_de_qt("lrelease", str(textes), "-qm", str(textes.with_suffix(".qm")))


def ecarts() -> list[str]:
    """Les fichiers de langue qui ne correspondent plus au code (refaits à part, puis comparés)."""
    with tempfile.TemporaryDirectory() as provisoire:
        copie = Path(provisoire)
        for textes in DOSSIER.glob("*.ts"):
            (copie / textes.name).write_bytes(textes.read_bytes())
        fabriquer(copie)
        return [refait.name for refait in sorted(copie.iterdir())
                if not (DOSSIER / refait.name).is_file() or refait.read_bytes() != (DOSSIER / refait.name).read_bytes()]


def main() -> int:
    if "--controler" in sys.argv[1:]:
        perimes = ecarts()
        print("Fichiers de langue à refaire (python outils/langues.py) : " + ", ".join(perimes) if perimes else "Fichiers de langue à jour.")
        return 1 if perimes else 0
    DOSSIER.mkdir(exist_ok=True)
    fabriquer(DOSSIER)
    print(f"{len(LANGUES)} langue(s) à jour dans {DOSSIER}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
