"""
Essais du journal des lectures (appli/mire/seances.py) avec un faux lecteur : les secondes sont comptées à la main,
sans attendre l'horloge. Aucun fichier n'est lu.

Lancement : python test_seances.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QObject, QUrl, Signal  # noqa: E402

from mire.bibliotheque import GENRE_RADIO, RAYON_FILMS, RAYON_SERIES, Bibliotheque  # noqa: E402
from mire.schema import REVISION_COURANTE, REVISION_VERSIONS_A_PART  # noqa: E402
from mire.seances import SEUIL_SEANCE_S, Seances  # noqa: E402

FILM = "D:\\Films\\Alien (1979).mkv"
AUTRE = "D:\\Films\\Brazil (1985).mkv"
EPISODE = "D:\\Séries\\Le Prisonnier\\S01E02.mkv"
EPISODE_PARTI = "D:\\Séries\\Le Prisonnier\\S01E09.mkv"
RADIO = "https://exemple.invalid/flux"
DUREE_FILM_S = 7000.0
echecs: list[str] = []


class FauxLecteur(QObject):
    """Ce que le journal lit du lecteur : le titre ouvert, la pause, la position et la durée."""

    cheminChanged = Signal()
    enPauseChanged = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.chemin, self.enPause, self.position, self.duree = "", False, 0.0, 0.0

    def ouvrir(self, chemin: str, duree: float = 0.0) -> None:
        self.chemin, self.position, self.duree, self.enPause = chemin, 0.0, duree, False
        self.cheminChanged.emit()


def controler(nom: str, vrai: bool) -> None:
    print(("  ok   " if vrai else "  ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def base_d_avant_la_serie(dossier: Path) -> None:
    """Une bibliothèque à la révision 4, sans la colonne « serie » : un épisode et un film présents, un épisode parti."""
    Bibliotheque(dossier).fermer()
    base = sqlite3.connect(dossier / "mire.sqlite")
    base.execute("ALTER TABLE seances DROP COLUMN serie")
    base.execute(f"PRAGMA user_version = {REVISION_VERSIONS_A_PART}")
    for chemin, titre, rayon, serie in ((EPISODE, "S01E02", RAYON_SERIES, "Le Prisonnier"), (FILM, "Alien", RAYON_FILMS, "")):
        base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, constat, serie, saison, episode) "
                     "VALUES (?, ?, '', ?, 'video', 0, 1, '', ?, 1, 2)", (chemin, titre, rayon, serie))
    for chemin, titre in ((EPISODE, "Titre noté ce jour-là"), (EPISODE_PARTI, "S01E09"), (FILM, "Alien")):
        base.execute("INSERT INTO seances (chemin, titre, rayon, genre, debut, secondes, termine, profil, origine) "
                     "VALUES (?, ?, 'Rayon', 'video', 12.5, 600, 1, 'Papi', 'Chaîne 2')", (chemin, titre))
    base.commit()
    base.close()


def essais_de_la_serie(dossier: Path) -> None:
    """Une base d'avant la colonne « serie » s'ouvre et se restaure : séries complétées une fois, reste de la ligne intact."""
    dossier.mkdir()
    base_d_avant_la_serie(dossier)
    avant = sqlite3.connect(dossier / "mire.sqlite")
    lignes_avant = avant.execute("SELECT * FROM seances ORDER BY id").fetchall()
    # La même base servira de sauvegarde d'une ancienne version.
    sauvegarde = dossier / "ancienne"
    sauvegarde.mkdir()
    copie = sqlite3.connect(sauvegarde / "mire.sqlite")
    avant.backup(copie)
    copie.close()
    avant.close()

    def series(biblio: Bibliotheque) -> list[str]:
        return [ligne["serie"] for ligne in biblio.base.execute("SELECT serie FROM seances ORDER BY id")]

    attendues = ["Le Prisonnier", "", ""]
    biblio = Bibliotheque(dossier)
    controler("ancienne base : l'épisode encore là reçoit sa série, l'épisode parti et le film restent vides", series(biblio) == attendues)
    controler("... le reste de chaque ligne n'a pas bougé",
              [tuple(ligne)[:-1] for ligne in biblio.base.execute("SELECT * FROM seances ORDER BY id")] == lignes_avant)
    controler("... la base prend la révision du jour", biblio.base.execute("PRAGMA user_version").fetchone()[0] == REVISION_COURANTE)
    biblio.base.execute("UPDATE seances SET serie = '' WHERE chemin = ?", (EPISODE,))
    biblio.fermer()
    biblio = Bibliotheque(dossier)
    controler("la reprise ne se fait qu'une fois", series(biblio) == ["", "", ""])
    message = biblio.restaurer(QUrl.fromLocalFile(str(sauvegarde)))
    controler("ancienne sauvegarde restaurée : mêmes séries, aucune séance perdue", (message, series(biblio)) == ("Sauvegarde restaurée.", attendues))
    biblio.fermer()


def essai_restauration(dossier: Path) -> None:
    """Une sauvegarde restaurée pendant une lecture : ses séances restent intactes, la suite de la lecture a sa ligne."""
    ailleurs = Bibliotheque(dossier / "sauvegardee")
    for numero in range(5):
        ailleurs.base.execute("INSERT INTO seances (chemin, titre, debut, secondes, termine) VALUES (?, 'Ancienne', 1, 5000, 1)", (f"D:\\{numero}.mkv",))
    ailleurs.base.commit()
    copie = dossier / "copie"
    copie.mkdir()
    cible = sqlite3.connect(copie / "mire.sqlite")
    ailleurs.base.backup(cible)
    cible.close()
    ailleurs.fermer()

    biblio, lecteur = Bibliotheque(dossier / "en_cours"), FauxLecteur()
    journal = Seances(biblio)
    journal.suivre(lecteur)
    journal.situer("Chaîne 2")
    lecteur.ouvrir(FILM, DUREE_FILM_S)
    for _ in range(60):
        journal._compter()
    message = biblio.restaurer(QUrl.fromLocalFile(str(copie)))

    def anciennes() -> list:
        return [tuple(ligne) for ligne in biblio.base.execute("SELECT id, secondes FROM seances WHERE titre = 'Ancienne' ORDER BY id")]
    intactes = [(numero, 5000) for numero in range(1, 6)]
    controler("restauration pendant une lecture : rien n'est écrit sur le moment",
              message == "Sauvegarde restaurée." and biblio.base.execute("SELECT COUNT(*) FROM seances").fetchone()[0] == 5)
    for _ in range(SEUIL_SEANCE_S):
        journal._compter()
    journal.clore()
    controler("... les séances restaurées restent intactes", anciennes() == intactes)
    controler("... la lecture qui continue ouvre sa ligne, avec sa chaîne et son temps d'après la restauration",
              [tuple(ligne) for ligne in biblio.base.execute("SELECT chemin, secondes, origine FROM seances WHERE titre != 'Ancienne'")]
              == [(FILM, SEUIL_SEANCE_S, "Chaîne 2")])
    biblio.fermer()


def main() -> int:
    application = QCoreApplication.instance() or QCoreApplication(sys.argv)
    dossier = Path(tempfile.mkdtemp(prefix="mire_seances_"))
    try:
        biblio = Bibliotheque(dossier)
        base = biblio._base
        for chemin, titre, genre in ((FILM, "Alien", "video"), (AUTRE, "Brazil", "video"), (RADIO, "Radio d'essai", GENRE_RADIO)):
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde) VALUES (?, ?, '', ?, ?, 0, 1)", (chemin, titre, RAYON_FILMS, genre))
        base.commit()
        lecteur = FauxLecteur()
        journal = Seances(biblio)
        journal.suivre(lecteur)

        def lignes() -> list:
            return base.execute("SELECT * FROM seances ORDER BY id").fetchall()

        def laisser_passer(secondes: int) -> None:
            for _ in range(secondes):
                journal._compter()

        # Du zapping : rien n'est noté.
        lecteur.ouvrir(FILM, DUREE_FILM_S)
        laisser_passer(SEUIL_SEANCE_S - 1)
        lecteur.ouvrir(AUTRE, DUREE_FILM_S)
        controler("une séance plus courte que le seuil n'est pas notée", lignes() == [])

        # Une vraie séance, avec une pause au milieu, quittée avant la fin.
        laisser_passer(40)
        lecteur.enPause = True
        laisser_passer(100)
        lecteur.enPause = False
        laisser_passer(20)
        controler("la séance est écrite avant d'être finie", len(lignes()) == 1 and lignes()[0]["secondes"] == 60)
        lecteur.ouvrir(FILM, DUREE_FILM_S)
        seance = lignes()[0]
        controler("la pause n'est pas comptée", seance["secondes"] == 60)
        controler("titre, rayon et genre sont recopiés", (seance["titre"], seance["rayon"], seance["genre"]) == ("Brazil", RAYON_FILMS, "video"))
        controler("une séance quittée en route n'est pas terminée", seance["termine"] == 0)

        # Un film vu jusqu'au bout, pris sur une chaîne.
        journal.situer("Chaîne 2 · Jamais vus")
        laisser_passer(35)
        lecteur.position = DUREE_FILM_S - 1
        laisser_passer(1)
        journal.situer("")          # l'interface quitte la chaîne juste avant de lancer le titre suivant
        lecteur.ouvrir(RADIO)
        seance = lignes()[1]
        controler("un film vu jusqu'au bout est terminé", seance["termine"] == 1 and seance["secondes"] == 36)
        controler("la chaîne d'origine est notée", seance["origine"] == "Chaîne 2 · Jamais vus")

        # Une radio, puis la fermeture de Mire.
        lecteur.duree, lecteur.position = 45.0, 45.0
        laisser_passer(45)
        journal.clore()
        seance = lignes()[2]
        controler("une radio est notée à la fermeture, jamais terminée", (seance["genre"], seance["secondes"], seance["termine"]) == (GENRE_RADIO, 45, 0))
        controler("hors chaîne, pas d'origine", seance["origine"] == "")
        controler("sans profil, le profil reste vide", seance["profil"] == "")
        controler("trois séances au total", len(lignes()) == 3)

        # Le titre gardé est celui que l'utilisateur voit, pas celui du nom de fichier.
        base.execute("UPDATE medias SET titre = 'Alien 1979 VF', titre_fiche = 'Alien, le huitième passager' WHERE chemin = ?", (FILM,))
        base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, serie, saison, episode) "
                     "VALUES (?, 'S01E02', '', ?, 'video', 0, 1, 'Le Prisonnier', 1, 2)", (EPISODE, RAYON_SERIES))
        for chemin in (FILM, EPISODE):
            lecteur.ouvrir(chemin, DUREE_FILM_S)
            laisser_passer(SEUIL_SEANCE_S)
        journal.clore()
        controler("un film garde le titre de sa fiche", lignes()[3]["titre"] == "Alien, le huitième passager")
        controler("un épisode sans titre garde « Saison 1 · Épisode 2 »", lignes()[4]["titre"] == "Saison 1 · Épisode 2")
        controler("l'épisode garde le nom de sa série, le film n'en a pas", [ligne["serie"] for ligne in lignes()[3:5]] == ["", "Le Prisonnier"])
        controler("les séances déjà notées ne sont pas réécrites", lignes()[0]["titre"] == "Brazil" and lignes()[1]["titre"] == "Alien")

        # Le minuteur ne réveille l'appli que pendant une lecture.
        lecteur.ouvrir("")
        controler("lecteur vide : le minuteur dort", not journal._compte.isActive())
        lecteur.ouvrir(FILM, DUREE_FILM_S)
        controler("lecture : le minuteur tourne", journal._compte.isActive())

        def poser_pause(en_pause: bool) -> None:
            """Comme le vrai lecteur, qui annonce la pause depuis le fil de mpv."""
            def annoncer() -> None:
                lecteur.enPause = en_pause
                lecteur.enPauseChanged.emit()
            fil = threading.Thread(target=annoncer)
            fil.start()
            fil.join()
            QCoreApplication.processEvents()

        poser_pause(True)
        controler("pause : le minuteur dort", not journal._compte.isActive())
        poser_pause(False)
        controler("reprise : le minuteur repart", journal._compte.isActive())
        lecteur.ouvrir("")
        controler("fin de lecture : le minuteur se rendort", not journal._compte.isActive())
        neuf = Seances(biblio)
        neuf.suivre(lecteur)
        controler("au lancement de Mire, rien ne joue : le minuteur dort", not neuf._compte.isActive())
        del application
        essais_de_la_serie(dossier / "ancienne_base")
        essai_restauration(dossier)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    print("Tout passe." if not echecs else f"{len(echecs)} contrôle(s) en échec.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
