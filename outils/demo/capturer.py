"""
Captures publiques de Mire sur la bibliothèque de démonstration (voir bibliotheque_demo.py), en 1600 x 900.

Mire est lancée sans fenêtre visible (hors de l'écran pour les chaînes : la vidéo a besoin d'un vrai affichage), à une heure figée : mêmes images à chaque passage.
Lancement : python outils/demo/capturer.py <donnees> <dossier de sortie> [nom de capture ...]
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
JOUR = "2026-12-18"                 # un vendredi : « Ce jour-là » retrouve les Noëls d'autrefois
# Lancée ainsi, la fenêtre prend la taille voulue juste avant la boucle d'événements : Mire n'a pas de levier pour cela.
LANCEMENT = """
import runpy, sys
from PySide6.QtCore import QCoreApplication, Qt
from PySide6.QtGui import QGuiApplication
def tailler_puis_lancer(*_):
    for fenetre in QGuiApplication.topLevelWindows():
        fenetre.resize(1600, 900)
        if QGuiApplication.platformName() == "windows":
            fenetre.setFlag(Qt.WindowType.WindowDoesNotAcceptFocus)
            fenetre.setPosition(-6000, 100)
    return QCoreApplication.exec()
QGuiApplication.exec = tailler_puis_lancer
sys.argv = [sys.argv[1]]
sys.path.insert(0, str(__import__('pathlib').Path(sys.argv[0]).parent))
runpy.run_path(sys.argv[0], run_name="__main__")
"""
# nom : (heure, mode Canapé, variables)
CAPTURES = {
    "accueil": ("20:41", False, {}),
    "canape": ("20:41", True, {}),
    "guide": ("20:55", False, {"MIRE_VUE": "guide"}),
    "films": ("20:41", False, {"MIRE_VUE": "Films"}),
    **{f"chaine_{numero}": ("21:15", True, {"MIRE_CHAINE": str(numero)}) for numero in (1, 3, 5, 12, 13)},
}


def capturer(donnees: Path, sortie: Path, nom: str) -> str:
    heure, canape, variables = CAPTURES[nom]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as brut:
        copie = Path(brut) / "donnees"
        shutil.copytree(donnees, copie)
        reglages = json.loads((copie / "reglages.json").read_text(encoding="utf-8"))
        assert reglages["general"]["fiches_en_ligne"] is False
        reglages["general"]["canape"] = "oui" if canape else "non"
        (copie / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
        env = dict(os.environ, MIRE_DONNEES=str(copie), MIRE_HEURE=heure, MIRE_JOUR=JOUR, MIRE_OUVERTURE="aucune", MIRE_CAPTURE=str(sortie / f"{nom}.png"), MIRE_QUITTER="1",
                   MIRE_DELAI_CAPTURE="6500", QT_QPA_PLATFORM="windows" if "MIRE_CHAINE" in variables else "offscreen", QT_ENABLE_HIGHDPI_SCALING="0", PYTHONIOENCODING="utf-8", **variables)
        env["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + env["PATH"]
        fini = subprocess.run([sys.executable, "-c", LANCEMENT, str(RACINE / "appli" / "lancer.py")], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, check=False)
    return f"{nom} : {'faite' if (sortie / f'{nom}.png').exists() else 'MANQUE ' + fini.stderr[-400:]}"


def main() -> int:
    donnees, sortie = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    sortie.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as groupe:
        for compte in groupe.map(lambda nom: capturer(donnees, sortie, nom), sys.argv[3:] or CAPTURES):
            print(compte, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
