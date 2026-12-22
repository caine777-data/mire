"""
Lanceur de tous les essais de Mire.

Joue chaque essais/test_*.py dans son propre processus (un essai qui plante ou
laisse traîner un fil n'entraîne pas les autres), avec un délai limite, puis
affiche un résumé. Sert au poste de développement et à la CI.

Les essais qui lisent un fichier d'essais/echantillons/ sont passés quand ce
dossier manque : il n'est pas dans le dépôt (vidéos trop lourdes).

Lancement : python essais/tout.py            (tous)
            python essais/tout.py accueil    (ceux dont le nom contient « accueil »)
Code de sortie : 0 si aucun échec, 1 sinon.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
ECHANTILLONS = ICI / "echantillons"
LIBMPV = ICI.parent / "banc_qml" / "libmpv"     # sous Windows, la bibliothèque de mpv du poste de développement
MOT_ECHANTILLONS = "echantillons"     # un essai qui écrit ce mot lit un fichier du dossier
DELAI_MAX_S = 180                     # le plus long (synchro) tient en moins d'une minute sur un poste ordinaire
# Ce que Qt répète à la fermeture d'un essai : vingt-cinq de ces lignes cachaient l'assertion en échec (CI du 2026-12-21).
BRUIT_DE_QT = ("QObject::~QObject: Timers", "QObject::killTimer: Timers")
LIGNES_MONTREES = 25                  # fin de la sortie d'un essai en échec : assez pour voir l'assertion


def demande_les_echantillons(essai: Path) -> bool:
    return MOT_ECHANTILLONS in essai.read_text(encoding="utf-8")


def jouer(essai: Path) -> tuple[str, float, str]:
    """Lance un essai. Rend son verdict (« conforme », « ÉCHEC », « trop long »), sa durée et sa sortie."""
    debut = time.monotonic()
    # Tous les essais n'ajoutent pas eux-mêmes la bibliothèque de mpv au PATH : le lanceur le fait pour tous.
    environnement = dict(os.environ, PATH=str(LIBMPV) + os.pathsep + os.environ["PATH"], PYTHONIOENCODING="utf-8")
    try:
        fini = subprocess.run([sys.executable, str(essai)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=DELAI_MAX_S, check=False, env=environnement)
    except subprocess.TimeoutExpired as depasse:
        sortie = depasse.stdout if isinstance(depasse.stdout, str) else ""
        return "trop long", time.monotonic() - debut, sortie
    verdict = "conforme" if fini.returncode == 0 else "ÉCHEC"
    return verdict, time.monotonic() - debut, fini.stdout + fini.stderr


def main() -> int:
    # Une console Windows d'un autre âge écorche les accents du résumé sans cela.
    sys.stdout.reconfigure(encoding="utf-8")
    filtre = sys.argv[1] if len(sys.argv) > 1 else ""
    essais = sorted(e for e in ICI.glob("test_*.py") if filtre in e.stem)
    if not essais:
        print(f"Aucun essai ne porte « {filtre} » dans son nom.")
        return 1
    echecs, passes = [], []
    for essai in essais:
        if not ECHANTILLONS.is_dir() and demande_les_echantillons(essai):
            passes.append(essai.stem)
            print(f"  passé      {essai.stem} (pas de dossier echantillons)")
            continue
        verdict, duree, sortie = jouer(essai)
        print(f"  {verdict:<10} {essai.stem} ({duree:.1f} s)", flush=True)
        if verdict != "conforme":
            echecs.append(essai.stem)
            utiles = [ligne for ligne in sortie.splitlines() if not ligne.startswith(BRUIT_DE_QT)]
            print("\n".join("      " + ligne for ligne in utiles[-LIGNES_MONTREES:]))
    joues = len(essais) - len(passes)
    print(f"\n{joues - len(echecs)} conforme(s) sur {joues} joué(s), {len(passes)} passé(s).")
    if echecs:
        print("En échec : " + ", ".join(echecs))
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
