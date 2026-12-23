"""
Contrôle de tous les écrans par qmllint, l'outil de Qt : un identifiant en double, une propriété masquée ou une faute de
syntaxe se voit ici, sans avoir à ouvrir la page concernée.

Lancement : python test_qmllint.py   (code de sortie 1 au premier signalement)
"""

import subprocess
import sys
from pathlib import Path

ECRANS = Path(__file__).parent.parent / "appli" / "mire" / "qml"
# Ce que l'outil ne peut pas savoir d'ici : les objets donnés par Python (bibliotheque, reglages, le lecteur) et ceux des
# parents lui sont inconnus. Le reste arrête l'essai.
SANS_OBJET = ("unqualified", "import", "unused-imports", "missing-property", "unresolved-type", "confusing-expression-statement")
# L'outil se lance par PySide6, et non par son nom : il n'est pas dans le PATH de toutes les machines.
LANCEUR = "from PySide6.scripts.pyside_tool import qmllint; qmllint()"


def main() -> int:
    fichiers = sorted(str(f) for f in ECRANS.glob("*.qml"))
    options = [mot for categorie in SANS_OBJET for mot in (f"--{categorie}", "disable")]
    resultat = subprocess.run([sys.executable, "-c", LANCEUR, "--max-warnings", "0", "-I", str(ECRANS), *options, *fichiers],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    signalements = [l for l in (resultat.stdout + resultat.stderr).splitlines() if l.startswith(("Warning:", "Error:"))]
    for ligne in signalements:
        print("ÉCHEC :", ligne)
    if resultat.returncode and not signalements:
        print("ÉCHEC : qmllint ne s'est pas lancé.", (resultat.stdout + resultat.stderr)[-600:])
    if not fichiers:
        print("ÉCHEC : aucun écran trouvé.")
    if not signalements and not resultat.returncode and fichiers:
        print(f"Écrans : {len(fichiers)} fichiers contrôlés, aucun signalement.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
