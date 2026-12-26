"""
Lanceur de tous les essais de Mire.

Joue chaque essais/test_*.py dans son propre processus (un essai qui plante ou
laisse traîner un fil n'entraîne pas les autres), avec un délai limite, puis
affiche un résumé. Sert au poste de développement et à la CI.

Un essai qui lit un fichier d'essais/echantillons/ est passé quand ce dossier
manque : il n'est pas dans le dépôt (vidéos trop lourdes). Un essai qui a
seulement besoin d'une vidéo la fabrique (voir petite_video.py). Sur GitHub,
--tout-jouer refuse les passés : un contrôle sauté là-bas ne se voyait pas.

Lancement : python essais/tout.py            (tous)
            python essais/tout.py accueil    (ceux dont le nom contient « accueil »)
            python essais/tout.py --de-front 4    (quatre à la fois, deux à trois fois plus vite)
De front, un essai en échec est rejoué seul avant d'être compté : une machine chargée en fait échouer sans raison.
Code de sortie : 0 si aucun échec (ni aucun essai passé, avec --tout-jouer), 1 sinon.
"""

import argparse
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).resolve().parent
ECHANTILLONS = ICI / "echantillons"
LIBMPV = ICI.parent / "banc_qml" / "libmpv"     # sous Windows, la bibliothèque de mpv du poste de développement
MOT_ECHANTILLONS = "echantillons"     # un essai qui écrit ce mot lit un fichier du dossier
DELAI_MAX_S = 180                     # le plus long (synchro) tient en moins d'une minute sur un poste ordinaire
# Joué seul, un essai en a davantage : sur une machine Windows de GitHub, test_clics_traversants a pris de 157 à plus de 180 s
# selon la machine, et a fait échouer une publication (2026-12-23). Un vrai blocage finit quand même par être compté.
DELAI_SEUL_S = 420
# Ce que Qt répète à la fermeture d'un essai : vingt-cinq de ces lignes cachaient l'assertion en échec (CI du 2026-12-21).
BRUIT_DE_QT = ("QObject::~QObject: Timers", "QObject::killTimer: Timers")
LIGNES_MONTREES = 25                  # fin de la sortie d'un essai en échec : assez pour voir l'assertion


def demande_les_echantillons(essai: Path) -> bool:
    return MOT_ECHANTILLONS in essai.read_text(encoding="utf-8")


def jouer(essai: Path, delai_s: int = DELAI_MAX_S) -> tuple[str, float, str]:
    """Lance un essai. Rend son verdict (« conforme », « ÉCHEC », « trop long »), sa durée et sa sortie."""
    debut = time.monotonic()
    # Tous les essais n'ajoutent pas eux-mêmes la bibliothèque de mpv au PATH : le lanceur le fait pour tous.
    environnement = dict(os.environ, PATH=str(LIBMPV) + os.pathsep + os.environ["PATH"], PYTHONIOENCODING="utf-8")
    # Les machines de la CI sont en anglais : une Mire neuve y parlerait anglais, et les essais lisent du français.
    environnement.setdefault("MIRE_LANGUE", "fr")
    try:
        fini = subprocess.run([sys.executable, str(essai)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=delai_s, check=False, env=environnement)
    except subprocess.TimeoutExpired as depasse:
        sortie = depasse.stdout if isinstance(depasse.stdout, str) else ""
        return "trop long", time.monotonic() - debut, sortie
    verdict = "conforme" if fini.returncode == 0 else "ÉCHEC"
    return verdict, time.monotonic() - debut, fini.stdout + fini.stderr


def jouer_de_front(essais: list[Path], nombre: int) -> list[Path]:
    """Joue ces essais plusieurs à la fois. Rend ceux qui n'ont pas réussi, à rejouer seuls."""
    a_rejouer = []
    with ThreadPoolExecutor(nombre) as groupe:
        for essai, (verdict, duree, _sortie) in zip(essais, groupe.map(jouer, essais), strict=True):
            if verdict == "conforme":
                print(f"  conforme   {essai.stem} ({duree:.1f} s)", flush=True)
            else:
                a_rejouer.append(essai)
                print(f"  à rejouer  {essai.stem} ({duree:.1f} s)", flush=True)
    return a_rejouer


def main() -> int:
    # Une console Windows d'un autre âge écorche les accents du résumé sans cela.
    sys.stdout.reconfigure(encoding="utf-8")
    options = argparse.ArgumentParser(description="Joue les essais de Mire.")
    options.add_argument("filtre", nargs="?", default="")
    options.add_argument("--de-front", type=int, default=1, metavar="N")
    options.add_argument("--tout-jouer", action="store_true", help="échouer si un essai est passé")
    choix = options.parse_args()
    filtre = choix.filtre
    essais = sorted(e for e in ICI.glob("test_*.py") if filtre in e.stem)
    if not essais:
        print(f"Aucun essai ne porte « {filtre} » dans son nom.")
        return 1
    passes = [e for e in essais if not ECHANTILLONS.is_dir() and demande_les_echantillons(e)]
    for essai in passes:
        print(f"  passé      {essai.stem} (pas de dossier echantillons)")
    a_jouer = [e for e in essais if e not in passes]
    if choix.de_front > 1:
        a_jouer = jouer_de_front(a_jouer, choix.de_front)
    echecs = []
    for essai in a_jouer:
        verdict, duree, sortie = jouer(essai, DELAI_SEUL_S)
        print(f"  {verdict:<10} {essai.stem} ({duree:.1f} s)", flush=True)
        if verdict != "conforme":
            echecs.append(essai.stem)
            utiles = [ligne for ligne in sortie.splitlines() if not ligne.startswith(BRUIT_DE_QT)]
            print("\n".join("      " + ligne for ligne in utiles[-LIGNES_MONTREES:]))
    joues = len(essais) - len(passes)      # ceux qui ont réussi de front ne repassent pas dans la boucle
    print(f"\n{joues - len(echecs)} conforme(s) sur {joues} joué(s), {len(passes)} passé(s).")
    if echecs:
        print("En échec : " + ", ".join(echecs))
    if passes and choix.tout_jouer:
        print("Passés, alors que tout devait être joué : " + ", ".join(essai.stem for essai in passes))
        return 1
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
