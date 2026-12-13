"""
Essai du repérage des génériques : lecture des chapitres (generiques.depuis_chapitres) et repère
marqué pour une saison (Bibliotheque.marquerGenerique, generique, oublierGenerique).

De petits fichiers tiennent lieu d'épisodes : rien ici ne les ouvre, seul leur nom compte.
Lancement : python test_generiques.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire.bibliotheque import REPOS_FICHIER_S, Bibliotheque  # noqa: E402
from mire.generiques import DUREE_MAX_S, depuis_chapitres  # noqa: E402

ATTENTE_MAX_S = 20
DUREE_EPISODE_S = 1500.0
echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def chapitres(*entrees: tuple[str, float]) -> list[dict]:
    return [{"title": titre, "time": debut} for titre, debut in entrees]


def essayer_chapitres() -> None:
    classique = chapitres(("Avant-titre", 0), ("Opening", 45), ("Épisode", 135), ("Ending", 1380))
    controler("un chapitre « Opening » donne le générique", depuis_chapitres(classique, DUREE_EPISODE_S) == (45, 135))
    controler("« Générique » seul vaut pour le début", depuis_chapitres(chapitres(("Générique", 0), ("Partie 1", 60)), DUREE_EPISODE_S) == (0, 60))
    controler("« Opening Credits » est un générique de début", depuis_chapitres(chapitres(("Opening Credits", 10), ("Act 1", 70)), DUREE_EPISODE_S) == (10, 70))
    controler("« Générique de fin » n'est pas retenu", depuis_chapitres(chapitres(("Épisode", 0), ("Générique de fin", 60)), 200.0) is None)
    controler("un générique placé en fin d'épisode n'est pas retenu", depuis_chapitres(chapitres(("Épisode", 0), ("Générique", 1400)), DUREE_EPISODE_S) is None)
    controler("des chapitres sans nom ne donnent rien", depuis_chapitres(chapitres(("Chapter 1", 0), ("Chapter 2", 60), ("Chapter 3", 600)), DUREE_EPISODE_S) is None)
    controler("un chapitre trop long n'est pas un générique", depuis_chapitres(chapitres(("Intro", 0), ("Suite", DUREE_MAX_S + 60)), DUREE_EPISODE_S) is None)
    controler("un chapitre trop court n'est pas un générique", depuis_chapitres(chapitres(("Intro", 0), ("Suite", 5)), DUREE_EPISODE_S) is None)
    controler("aucun chapitre, aucun générique", depuis_chapitres([], DUREE_EPISODE_S) is None)
    controler("durée encore inconnue : on attend", depuis_chapitres(classique, 0.0) is None)


def essayer_repere() -> None:
    appli = QCoreApplication(sys.argv)
    racine = Path(tempfile.mkdtemp(prefix="mire_generiques_"))
    series = racine / "Series"
    series.mkdir()
    (racine / "donnees").mkdir()
    ancien = time.time() - 10 * REPOS_FICHIER_S - 3600      # des fichiers « au repos », pas en cours de copie
    fichiers = {}
    for rang, nom in enumerate(("Essai S01E01", "Essai S01E02", "Essai S02E01", "Film seul (1990)")):
        fichier = series / f"{nom}.mkv"
        fichier.write_bytes(b"x" * (1000 + rang))
        os.utime(fichier, (ancien + rang, ancien + rang))
        fichiers[nom] = fichier

    biblio = Bibliotheque(racine / "donnees")
    finis = []
    biblio.parcoursFini.connect(lambda dossier, nombre: finis.append(nombre))
    biblio.ajouterDossier(QUrl.fromLocalFile(str(series)), "Séries")
    fin = time.time() + ATTENTE_MAX_S
    while not finis and time.time() < fin:
        appli.processEvents()
        time.sleep(0.02)

    def chemin(nom: str) -> str:
        # Mire écrit les chemins à sa façon (barres du dossier tel que Qt le rend) : on les retrouve par comparaison.
        return next(l["chemin"] for l in biblio.base.execute("SELECT chemin FROM medias") if Path(l["chemin"]) == fichiers[nom])

    premier, second, autre_saison, film = (chemin(nom) for nom in fichiers)
    controler("l'épisode dit sa série et sa saison", biblio.infos(premier)["serie"] == "Essai" and biblio.infos(premier)["saison"] == 1)
    controler("sans repère, rien", biblio.generique(premier) == {})
    controler("le repère est accepté", biblio.marquerGenerique(premier, 40.0, 100.0))
    controler("il vaut pour un autre épisode de la saison", biblio.generique(second) == {"debut": 40.0, "fin": 100.0})
    controler("il ne vaut pas pour une autre saison", biblio.generique(autre_saison) == {})
    controler("un second marquage remplace le premier", biblio.marquerGenerique(second, 50.0, 110.0) and biblio.generique(premier) == {"debut": 50.0, "fin": 110.0})
    controler("une fin avant le début est refusée", not biblio.marquerGenerique(premier, 100.0, 40.0))
    controler("un générique de dix minutes est refusé", not biblio.marquerGenerique(premier, 0.0, 600.0))
    controler("le repère refusé n'a rien changé", biblio.generique(premier) == {"debut": 50.0, "fin": 110.0})
    controler("une vidéo hors série ne reçoit pas de repère", not biblio.marquerGenerique(film, 40.0, 100.0) and biblio.generique(film) == {})
    biblio.oublierGenerique(second)
    controler("le repère oublié disparaît pour toute la saison", biblio.generique(premier) == {})
    biblio.fermer()


def main() -> int:
    essayer_chapitres()
    essayer_repere()
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
