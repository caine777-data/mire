"""
Essai du repérage des génériques : lecture des chapitres (generiques.depuis_chapitres) et repère
marqué pour une saison (Bibliotheque.marquerGenerique, generique, oublierGenerique).

De petits fichiers tiennent lieu d'épisodes : rien ici ne les ouvre, seul leur nom compte.
Lancement : python test_generiques.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import random
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire.bibliotheque import EMPREINTE_SANS_SON, REPOS_FICHIER_S, Bibliotheque  # noqa: E402
from mire.generiques import DUREE_MAX_S, TRAMES_PAR_S, depuis_chapitres, par_consensus  # noqa: E402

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
    biblio.ecoute_active = False        # de faux fichiers n'ont pas de son : l'écoute de fond est essayée à part, ci-dessous
    finis = []
    biblio.parcoursFini.connect(lambda dossier, nombre: finis.append(nombre))
    biblio.ajouterDossier(QUrl.fromLocalFile(str(series)), "Séries")
    controler("le parcours d'un dossier se dit dans l'activité", biblio.activite() == "Lecture des dossiers")
    fin = time.time() + ATTENTE_MAX_S
    while not finis and time.time() < fin:
        appli.processEvents()
        time.sleep(0.02)

    def chemin(nom: str) -> str:
        # Mire écrit les chemins à sa façon (barres du dossier tel que Qt le rend) : on les retrouve par comparaison.
        return next(l["chemin"] for l in biblio.base.execute("SELECT chemin FROM medias") if Path(l["chemin"]) == fichiers[nom])

    controler("après le parcours, l'activité parle des images ou se tait", biblio.activite() == "" or biblio.activite().startswith("Images et durées : encore "))
    premier, second, autre_saison, film = (chemin(nom) for nom in fichiers)
    controler("l'épisode dit sa série et sa saison", biblio.infos(premier)["serie"] == "Essai" and biblio.infos(premier)["saison"] == 1)
    controler("sans repère, rien", biblio.generique(premier) == {})
    controler("deux épisodes attendent d'être écoutés", biblio.episodesAEcouter() == 2)     # ceux de la saison 1 ; l'épisode seul de la saison 2 n'a personne à qui être comparé
    controler("le repère est accepté", biblio.marquerGenerique(premier, 40.0, 100.0))
    controler("il vaut pour un autre épisode de la saison", biblio.generique(second) == {"debut": 40.0, "fin": 100.0})
    controler("il ne vaut pas pour une autre saison", biblio.generique(autre_saison) == {})
    controler("un second marquage remplace le premier", biblio.marquerGenerique(second, 50.0, 110.0) and biblio.generique(premier) == {"debut": 50.0, "fin": 110.0})
    controler("une fin avant le début est refusée", not biblio.marquerGenerique(premier, 100.0, 40.0))
    controler("un générique de dix minutes est refusé", not biblio.marquerGenerique(premier, 0.0, 600.0))
    controler("le repère refusé n'a rien changé", biblio.generique(premier) == {"debut": 50.0, "fin": 110.0})
    controler("une vidéo hors série ne reçoit pas de repère", not biblio.marquerGenerique(film, 40.0, 100.0) and biblio.generique(film) == {})
    controler("le marquage vaut d'abord pour l'épisode où il est fait", biblio.generiqueEpisode(second) == {"debut": 50.0, "fin": 110.0, "origine": "manuel"})
    biblio.oublierGenerique(second)
    controler("le repère oublié disparaît pour toute la saison", biblio.generique(premier) == {} and biblio.generiqueEpisode(second) == {})

    # --- Ce que rapporte l'écoute de fond (ici donné à la main : les faux fichiers n'ont pas de son) ---
    controler("deux épisodes peuvent être écoutés", biblio.episodesDeSaisons() == 2)
    controler("un épisode marqué à la main reste à écouter", biblio.episodesAEcouter() == 2)
    biblio._noter_empreinte(premier, b"abc")
    controler("chaque épisode écouté est noté aussitôt", biblio.episodesAEcouter() == 1)
    biblio._noter_empreinte(second, EMPREINTE_SANS_SON)
    controler("un épisode écouté sans rien donner n'est pas réécouté", biblio.episodesAEcouter() == 0)
    biblio._noter_ecoute([(premier, b"abc"), (second, b"abc"), (autre_saison, b"abc")], [(premier, 30.0, 120.0), (second, 45.0, 135.0), (autre_saison, 0.0, 0.0)])
    controler("plus rien à écouter", biblio.episodesAEcouter() == 0)
    controler("l'écoute ne remplace pas un marquage fait à la main", biblio.generiqueEpisode(premier)["origine"] == "manuel")
    controler("ni un refus", biblio.generiqueEpisode(second) == {})
    controler("un épisode sans générique trouvé n'en a pas", biblio.generiqueEpisode(autre_saison) == {})
    biblio._noter_ecoute([], [(autre_saison, 20.0, 80.0)])
    controler("un générique trouvé par le son est noté pour l'épisode", biblio.generiqueEpisode(autre_saison) == {"debut": 20.0, "fin": 80.0, "origine": "son"})
    biblio.marquerGenerique(autre_saison, 25.0, 85.0)
    biblio._noter_ecoute([], [(autre_saison, 20.0, 80.0)])
    controler("marqué ensuite à la main, il n'est plus remplacé", biblio.generiqueEpisode(autre_saison)["debut"] == 25.0)
    biblio._base.execute("UPDATE ecoutes SET origine = 'son' WHERE chemin = ?", (autre_saison,))
    biblio.oublierGenerique(autre_saison)
    controler("oublier un générique trouvé par le son garde le repère de la saison", biblio.generiqueEpisode(autre_saison) == {} and biblio.generique(autre_saison) == {"debut": 25.0, "fin": 85.0})
    biblio.fermer()


def essayer_consensus() -> None:
    hasard = random.Random(1986)

    def bruit(trames: int) -> bytes:
        return bytes(hasard.randrange(128) for _ in range(trames))

    generique, chanson = bruit(90 * TRAMES_PAR_S), bruit(40 * TRAMES_PAR_S)

    def episode(debut_s: int | None, avec_chanson: bool = False) -> bytes:
        son = bytearray(bruit(600 * TRAMES_PAR_S))
        if debut_s is not None:
            son[debut_s * TRAMES_PAR_S:debut_s * TRAMES_PAR_S + len(generique)] = generique
        if avec_chanson:
            son[400 * TRAMES_PAR_S:400 * TRAMES_PAR_S + len(chanson)] = chanson
        return bytes(son)

    def proche(trouve, debut_s: int) -> bool:
        return trouve is not None and abs(trouve[0] - debut_s) <= 2 and abs(trouve[1] - (debut_s + 90)) <= 2

    # Le générique change de place ; le premier épisode n'en a pas ; une chanson n'est commune qu'à deux épisodes.
    saison = [episode(None, avec_chanson=True), episode(120), episode(40, avec_chanson=True), episode(25), b"", episode(200)]
    trouves = par_consensus(saison)
    controler("le générique est trouvé à sa place dans chaque épisode", all(proche(trouves[rang], debut) for rang, debut in ((1, 120), (2, 40), (3, 25), (5, 200))))
    controler("un épisode sans générique n'en reçoit pas", trouves[0] is None)
    controler("un épisode au son illisible est ignoré", trouves[4] is None)
    controler("deux épisodes suffisent quand la saison n'en a que deux", proche(par_consensus([episode(30), episode(75)])[1], 75))
    controler("des épisodes sans rien de commun ne donnent rien", par_consensus([episode(None), episode(None), episode(None)]) == [None, None, None])
    double = episode(60)
    controler("deux fichiers identiques ne sont pas pris pour un générique", par_consensus([double, double]) == [None, None])


def main() -> int:
    essayer_chapitres()
    essayer_consensus()
    essayer_repere()
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
