"""
Mesure le temps que met Mire, fermée, à lire un fichier donné sur sa ligne de commande (le double-clic de l'Explorateur).

Travaille sur une COPIE de la bibliothèque de ce poste, sans ses dossiers : ni le NAS, ni Internet, ni la base réelle ne
sont touchés. Les temps viennent des repères de lancer.py (MIRE_CHRONO), comptés depuis le lancement du programme.

Lancement : python outils/mesurer_ouverture_fichier.py [fichier vidéo] [nombre de lancements]
Avec QT_QPA_PLATFORM=offscreen, rien ne s'affiche : les temps valent pour comparer deux versions, pas pour l'écran.
"""

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

RACINE = Path(__file__).parent.parent
DUREE_D_UN_LANCEMENT_S = 7


def copier_la_bibliotheque(cible: Path) -> int:
    """Copie la base de ce poste, ouverte en lecture seule, et rend son nombre de titres."""
    reelle = Path(os.environ["LOCALAPPDATA"]) / "Mire" / "mire.sqlite"
    source, copie = sqlite3.connect(f"file:{reelle.as_posix()}?mode=ro", uri=True), sqlite3.connect(cible / "mire.sqlite")
    source.backup(copie)
    copie.execute("DELETE FROM dossiers")       # aucun parcours : le NAS n'est pas interrogé
    copie.commit()
    nombre = copie.execute("SELECT COUNT(*) FROM medias").fetchone()[0]
    copie.close()
    source.close()
    (cible / "reglages.json").write_text(json.dumps({"general": {"fiches_en_ligne": False, "depart": "fait", "canape": "non", "telecommande": "non", "partage": "non"}}), encoding="utf-8")
    return nombre


def recherche_coupee(donnees: Path) -> bool:
    """Vrai si Mire lit bien « pas de recherche en ligne » dans ces réglages. Sous une autre forme, elle les ignorerait sans rien
    dire, et enverrait à TMDB les titres de la vraie bibliothèque."""
    sys.path.insert(0, str(RACINE / "appli"))
    from mire.reglages import Reglages

    return Reglages(donnees / "reglages.json", lambda _chemin: "").valeur("fiches_en_ligne") is False


def mesurer(donnees: Path, fichier: str) -> None:
    debut = time.perf_counter()
    mire = subprocess.Popen([sys.executable, str(RACINE / "appli" / "lancer.py"), fichier], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", env=dict(os.environ, MIRE_DONNEES=str(donnees), MIRE_CHRONO="1", PYTHONIOENCODING="utf-8"))
    arret = threading.Timer(DUREE_D_UN_LANCEMENT_S, mire.kill)
    arret.start()
    for ligne in mire.stderr:
        if ligne.startswith("chrono"):
            print(f"  {(time.perf_counter() - debut) * 1000:5.0f} ms  {ligne[7:].split(' : ')[0]}", flush=True)
    mire.wait()
    arret.cancel()


def main() -> int:
    fichier = sys.argv[1] if len(sys.argv) > 1 else str(RACINE / "essais" / "echantillons" / "cas_01.mkv")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as brut:
        print(f"{copier_la_bibliotheque(Path(brut))} titres")
        if not recherche_coupee(Path(brut)):
            print("La recherche en ligne n'est pas coupée dans la copie : rien n'est lancé.", file=sys.stderr)
            return 1
        for numero in range(int(sys.argv[2]) if len(sys.argv) > 2 else 3):
            print(f"lancement {numero + 1}" + (" (le premier de la journée)" if numero == 0 else ""))
            mesurer(Path(brut), fichier)
    return 0


if __name__ == "__main__":
    sys.exit(main())
