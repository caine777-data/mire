"""
Fabrique une petite bibliothèque dont presque chaque fichier cloche, pour la page « Fichiers à vérifier » : un
fichier vide, un fichier d'octets sans queue ni tête, une vidéo sans son, un « film » qui n'a que du son, un film
noté comme arrêté avant la fin, et un film présent en double. Les vrais fichiers sont de quelques secondes (mires
de ffmpeg) : la sonde de Mire les ouvre pour de bon et tire elle-même ses constats.

Nécessite ffmpeg dans le PATH. test_constats.py se sert de fabriquer_fichiers().

Lancement : python fabriquer_bibliotheque_constats.py <dossier de sortie>
Ensuite : MIRE_DONNEES=<dossier>/donnees MIRE_VUE=reglages MIRE_A_VERIFIER=1 python ../appli/lancer.py
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

VIDE = "Le Cercle rouge (1970).mkv"
ILLISIBLE = "Concert de juin.avi"
SANS_SON = "Plage, premier jour.mp4"
SANS_IMAGE = "Stalker (1979).mkv"
COUPE = "Brazil (1985).mkv"
ENTIER = "Charade (1963).mkv"
SAIN = "Le Trou (1960).mkv"
DOSSIER_FILMS, DOSSIER_DOUBLE = "Films", "Vrac"
# Durées différentes : deux fichiers sains de même taille et de même durée passeraient pour des doubles.
DUREE_COUPE_S, DUREE_ENTIER_S, DUREE_SAIN_S, DUREE_COURTE_S = 3, 4, 5, 2
# Ce que la base d'essai prétend du film coupé : une lecture arrêtée à 1 h 12 d'un film de 2 h 22.
POSITION_COUPURE_S, DUREE_ANNONCEE_S = 72 * 60, 142 * 60
OCTETS_SANS_SENS = bytes(range(256)) * 16


def _ffmpeg(sortie: Path, duree_s: int, *, image: bool = True, son: bool = True) -> None:
    """Écrit une mire de quelques secondes, avec ou sans image, avec ou sans son."""
    commande = ["ffmpeg", "-v", "error", "-y"]
    if image:
        commande += ["-f", "lavfi", "-i", f"testsrc=size=320x180:rate=5:duration={duree_s}"]
    if son:
        commande += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={duree_s}"]
    subprocess.run([*commande, str(sortie)], check=True)


def fabriquer_fichiers(racine: Path) -> dict[str, str]:
    """Écrit les fichiers d'essai sous racine ; rend leur chemin par nom (le double sous la clé « double »)."""
    films, vrac = racine / DOSSIER_FILMS, racine / DOSSIER_DOUBLE
    films.mkdir(parents=True, exist_ok=True)
    vrac.mkdir(exist_ok=True)
    (films / VIDE).write_bytes(b"")
    (films / ILLISIBLE).write_bytes(OCTETS_SANS_SENS)
    _ffmpeg(films / SANS_SON, DUREE_COURTE_S, son=False)
    _ffmpeg(films / SANS_IMAGE, DUREE_COURTE_S, image=False)
    _ffmpeg(films / COUPE, DUREE_COUPE_S)
    _ffmpeg(films / ENTIER, DUREE_ENTIER_S)
    _ffmpeg(films / SAIN, DUREE_SAIN_S)
    shutil.copyfile(films / ENTIER, vrac / ENTIER)
    chemins = {nom: str(films / nom) for nom in (VIDE, ILLISIBLE, SANS_SON, SANS_IMAGE, COUPE, ENTIER, SAIN)}
    chemins["double"] = str(vrac / ENTIER)
    return chemins


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    if shutil.which("ffmpeg") is None:
        print("ffmpeg est introuvable dans le PATH.")
        return 1
    from PySide6.QtCore import QCoreApplication

    from mire.bibliotheque import RAYON_FILMS, Bibliotheque
    from mire.reglages import Reglages

    appli = QCoreApplication(sys.argv)  # noqa: F841  (les signaux de la bibliothèque demandent une application)
    sortie = Path(sys.argv[1]).resolve()
    donnees = sortie / "donnees"
    donnees.mkdir(parents=True, exist_ok=True)
    chemins = fabriquer_fichiers(sortie)
    biblio = Bibliotheque(donnees)
    maintenant = time.time()
    for dossier in (DOSSIER_FILMS, DOSSIER_DOUBLE):
        biblio.base.execute("INSERT OR REPLACE INTO dossiers (chemin, rayon) VALUES (?, ?)", (str(sortie / dossier), RAYON_FILMS))
    # « sonde » à 0 : au lancement de Mire, la sonde ouvre chaque fichier et range elle-même son constat.
    for rang, chemin in enumerate(chemins.values()):
        coupe = Path(chemin).name == COUPE
        biblio.base.execute(
            "INSERT OR REPLACE INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, duree, taille, coupe_a) "
            "VALUES (?, ?, '', ?, 'video', ?, 0, ?, ?, ?)",
            (chemin, Path(chemin).stem, RAYON_FILMS, maintenant - rang, DUREE_ANNONCEE_S if coupe else 0,
             Path(chemin).stat().st_size, POSITION_COUPURE_S if coupe else 0))
    biblio.base.commit()
    biblio.fermer()
    Reglages(donnees / "reglages.json", lambda chemin: RAYON_FILMS).regler("depart", "fait")
    print(f"Base d'essai prête : MIRE_DONNEES={donnees}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
