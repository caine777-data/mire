"""
Essai de la découverte des nouveaux fichiers pendant que Mire tourne (Bibliotheque.actualiser).

Copie de vrais fichiers dans un dossier temporaire et contrôle qu'un fichier arrivé après coup
est rangé, qu'un fichier encore en cours de copie attend, et qu'un passage sans nouveauté ne dérange rien.
Lancement : python test_actualisation.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire.bibliotheque import REPOS_FICHIER_S, Bibliotheque  # noqa: E402
from petite_video import petite_video  # noqa: E402

ECHANTILLON = petite_video(Path(tempfile.mkdtemp(prefix="mire_video_")) / "essai.mkv")
ATTENTE_MAX_S = 20
echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def main() -> int:
    appli = QCoreApplication(sys.argv)
    racine = Path(tempfile.mkdtemp(prefix="mire_actualisation_"))
    films = racine / "Films"
    films.mkdir()
    (racine / "donnees").mkdir()
    ancien = time.time() - 10 * REPOS_FICHIER_S

    def poser(nom: str, date: float) -> None:
        shutil.copyfile(ECHANTILLON, films / nom)
        os.utime(films / nom, (date, date))

    def titres() -> list[str]:
        return [ligne["titre"] for ligne in biblio.base.execute("SELECT titre FROM medias ORDER BY titre")]

    def attendre(condition) -> None:
        fin = time.time() + ATTENTE_MAX_S
        while not condition() and time.time() < fin:
            appli.processEvents()
            time.sleep(0.02)

    def actualiser() -> None:
        biblio._dernier_parcours = 0        # l'essai n'attend pas la pause entre deux parcours
        biblio.actualiser()
        attendre(lambda: not biblio._parcours_en_cours)

    poser("Premier (1990).mkv", ancien)
    biblio = Bibliotheque(racine / "donnees")
    parcours = []
    biblio.parcoursFini.connect(lambda dossier, nombre: parcours.append(nombre))
    biblio.ajouterDossier(QUrl.fromLocalFile(str(films)), "Films")
    attendre(lambda: len(parcours) == 1)
    controler("le dossier ajouté est parcouru", titres() == ["Premier"])

    actualiser()
    controler("sans nouveauté : rien n'est annoncé", len(parcours) == 1)
    # Parcours complet, comme au lancement : sans nouveauté, il ne relit rien non plus (audit de rapidité 0.65, B3).
    biblio.relireDossiers()
    attendre(lambda: not biblio._parcours_en_cours)
    controler("parcours complet sans nouveauté : rien n'est annoncé", len(parcours) == 1)

    poser("Second (1995).mkv", ancien)
    poser("En copie (2000).mkv", time.time())
    actualiser()
    controler("le fichier arrivé après coup est rangé", titres() == ["Premier", "Second"])
    controler("le fichier encore en cours de copie attend", "En copie" not in titres())
    controler("la nouveauté est annoncée (fiches et chaînes suivent)", parcours == [1, 1])

    os.utime(films / "En copie (2000).mkv", (ancien, ancien))
    actualiser()
    controler("une fois au repos, il est rangé au passage suivant", titres() == ["En copie", "Premier", "Second"])

    biblio._dernier_parcours = time.time()
    poser("Trop tot (2005).mkv", ancien)
    biblio.actualiser()
    controler("deux passages rapprochés : le second ne relance rien", not biblio._parcours_en_cours)

    # Le fil des vignettes sonde encore les fichiers copiés : on le laisse finir avant de fermer la base
    # et d'effacer le dossier sous ses pieds.
    attendre(lambda: biblio._file_sondes.empty() and not biblio._sonde_occupee)
    biblio.fermer()
    del appli
    shutil.rmtree(racine, ignore_errors=True)
    print()
    print("Actualisation : tout est conforme." if not echecs else f"Actualisation : {len(echecs)} contrôle(s) en échec.")
    sys.stdout.flush()
    # Sortie directe, comme l'appli elle-même (voir lancer.py) : le fil des vignettes tient un lecteur mpv ouvert,
    # et l'arrêt ordinaire de Python peut alors faire échouer l'essai alors que tous ses contrôles sont passés.
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    sys.exit(main())
