"""
Banc de rapidité, étape 2 : mesure Mire sur une base fabriquée par banc_fabriquer.py.

Deux modes :
- par défaut, les slots que l'interface appelle sur son fil (ouvrir un rayon, chercher, noter une position,
  composer les chaînes...) : chacun joué trois fois, médiane en millisecondes, comparée à un seuil ;
- --lancement : l'appli réelle (MIRE_CHRONO=1), temps jusqu'à la première image et gels de plus de 250 ms
  pendant les secondes qui suivent.

Les données sont recopiées avant chaque mesure (rien n'est écrit dans la base fabriquée). Les seuils valent
pour la grande base (facteur 1) sur le poste de Cédric ; un dépassement se signale, il ne fait pas échouer :
la charge du poste fait varier les mesures du simple au double. À jouer à la main avant une publication.

Lancement : python banc_mesurer.py <dossier donnees> [--lancement [--secondes 25]]
"""

import argparse
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ICI = Path(__file__).parent
RACINE = ICI.parent
sys.path.insert(0, str(RACINE / "appli"))
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPETITIONS = 3
# Seuils en millisecondes pour la grande base (92 000 titres), relevés en 0.65.x : au-delà, l'interface se fige visiblement.
SEUILS_MS = {
    "ouverture de la bibliothèque": 1000, "rayon Films": 150, "rayon Séries": 150, "rayon Musique": 300, "rayon Vidéos perso": 150,
    "série ouverte": 100, "saga ouverte": 100, "album ouvert": 100, "fiche d'un album": 100, "filtre Drame 1990 non vus": 150,
    "recherche « film 12 »": 200, "recherche « fi »": 200, "accueil": 100, "note de position": 100,
    "stations, à froid": 500, "stations, en mémoire": 50, "fond du Guide, à froid": 500, "fond du Guide, en mémoire": 50,
    "lignée, à froid": 500, "lignée, en mémoire": 150, "lignée après une note de position": 200, "refus de lignée": 150, "fichiers à vérifier": 200,
    "titres sans fiche": 50, "stations après une fiche de film": 50, "téléphone : albums": 100, "téléphone : un album": 100, "chaînes : lecture de la base": 500, "chaînes : composition du jour": 800,
    "50 fiches notées, rayon Films ouvert": 500,
}


def recopier(donnees: Path) -> Path:
    """Une copie jetable des données : les slots mesurés écrivent dans la base (positions, fiches)."""
    copie = Path(tempfile.mkdtemp(prefix="banc_mire_")) / "donnees"
    shutil.copytree(donnees, copie, ignore=shutil.ignore_patterns("sauvegardes", "journal"))
    return copie


def chronometrer(action) -> float:
    """Médiane de REPETITIONS passages, en millisecondes."""
    durees = []
    for _ in range(REPETITIONS):
        debut = time.perf_counter()
        action()
        durees.append((time.perf_counter() - debut) * 1000)
    return statistics.median(durees)


def mesurer_slots(donnees: Path) -> list[tuple[str, float]]:
    from PySide6.QtGui import QGuiApplication

    from mire import accueil
    from mire.bibliotheque import Bibliotheque
    from mire.chaines import Chaines
    from mire.constantes import FICHE_TROUVEE
    from mire.partage import Partage

    application = QGuiApplication(sys.argv)  # noqa: F841
    copie = recopier(donnees)
    resultats: list[tuple[str, float]] = []

    def noter(nom: str, action) -> None:
        resultats.append((nom, chronometrer(action)))

    # La première ouverture fait la copie du jour : on la fait avant, pour ne mesurer qu'une ouverture ordinaire.
    Bibliotheque(copie).base.close()
    ouvertures = []
    for _ in range(REPETITIONS):
        debut = time.perf_counter()
        biblio = Bibliotheque(copie)
        ouvertures.append((time.perf_counter() - debut) * 1000)
        if len(ouvertures) < REPETITIONS:
            biblio.base.close()
    resultats.append(("ouverture de la bibliothèque", statistics.median(ouvertures)))

    base = biblio.base
    film = base.execute("SELECT chemin, duree FROM presents WHERE rayon = 'Films' LIMIT 1").fetchone()
    morceau = base.execute("SELECT chemin, sous_titre FROM presents WHERE rayon = 'Musique' AND artiste != '' LIMIT 1").fetchone()
    serie = base.execute("SELECT serie FROM presents WHERE serie != '' LIMIT 1").fetchone()["serie"]
    saga = base.execute("SELECT saga_id FROM presents WHERE saga_id > 0 LIMIT 1").fetchone()["saga_id"]
    carte_album = "album:" + str(Path(morceau["chemin"]).parent)

    for rayon in ("Films", "Séries", "Musique", "Vidéos perso"):
        noter(f"rayon {rayon}", lambda r=rayon: biblio.montrerRayon(r))
    biblio.montrerRayon("Séries")
    noter("série ouverte", lambda: biblio.montrerSerie(serie))
    biblio.montrerRayon("Films")
    noter("saga ouverte", lambda: biblio.montrerSaga(saga))
    biblio.montrerRayon("Musique")
    noter("album ouvert", lambda: biblio.montrerAlbum(carte_album))
    noter("fiche d'un album", lambda: biblio.ficheAlbum(carte_album))
    biblio.montrerRayon("Films")
    noter("filtre Drame 1990 non vus", lambda: biblio.filtrer("Drame", 1990, True))
    biblio.filtrer("", 0, False)
    noter("recherche « film 12 »", lambda: biblio.chercher("film 12"))
    noter("recherche « fi »", lambda: biblio.chercher("fi"))   # une lettre seule ne cherche plus (recherche.LETTRES_MIN)
    biblio.chercher("")
    noter("accueil", lambda: accueil.charger_accueil(biblio))
    noter("note de position", lambda: biblio.noterPosition(film["chemin"], 600.0, film["duree"]))
    # Les morceaux sont gardés en mémoire tant que la base ne change pas (Bibliotheque._morceaux) : on mesure le
    # premier appel après un changement (« à froid », liste relue) et les suivants (« en mémoire »).
    noter("stations, à froid", lambda: (biblio._oublier_morceaux(), biblio.stationsMusique()))
    noter("stations, en mémoire", biblio.stationsMusique)
    noter("fond du Guide, à froid", lambda: (biblio._oublier_morceaux(), biblio.fondDuGuide()))
    noter("fond du Guide, en mémoire", biblio.fondDuGuide)
    noter("lignée, à froid", lambda: (biblio._oublier_morceaux(), biblio.lignee(morceau["chemin"], [])))
    noter("lignée, en mémoire", lambda: biblio.lignee(morceau["chemin"], []))
    # Le cas réel : pendant une écoute, la position est notée toutes les 5 s, puis le morceau change.
    noter("lignée après une note de position", lambda: (biblio.noterPosition(morceau["chemin"], 30.0, 200.0),
                                                        biblio.lignee(morceau["chemin"], [])))
    noter("refus de lignée", lambda: biblio.refusDeLignee(morceau["chemin"]))
    noter("fichiers à vérifier", biblio.fichiersAVerifier)
    noter("titres sans fiche", biblio.titresSansFiche)

    # Une fiche ou une note de film ne doit plus faire relire les morceaux (musique.suivre_les_ecritures).
    noter("stations après une fiche de film", lambda: (
        base.execute("UPDATE medias SET fiche_le = fiche_le + 1 WHERE chemin = ?", (film["chemin"],)), biblio.stationsMusique()))
    telephone = Partage(base, biblio.noterPosition, lambda: True, biblio.albums_en_memoire).fournisseurs()
    noter("téléphone : albums", lambda: telephone["rayon"]("Musique"))
    noter("téléphone : un album", lambda: telephone["album"](carte_album.removeprefix("album:")))

    chaines = Chaines(biblio)
    noter("chaînes : lecture de la base", chaines._lire_base)
    noter("chaînes : composition du jour", lambda: (chaines._oublier(), chaines.du_jour(date.today())))

    # Rafale de fiches telle que la recherche en ligne la produit : une fiche toutes les 25 ms (TMDB répond à
    # 40 requêtes par seconde), rayon Films affiché, boucle d'événements servie entre deux fiches. Comme fiches.py,
    # chaque fiche fait relire « titres sans fiche » à la page du rayon (signal change, regroupé par une cadence).
    # On compte le temps de calcul du fil d'interface (thread_time), pas l'attente entre deux fiches.
    from mire.cadence import Cadence
    from mire.fiches import INTERVALLE_ANNONCE_MS
    biblio.montrerRayon("Films")
    annonce = Cadence(biblio.titresSansFiche, INTERVALLE_ANNONCE_MS)
    films = [ligne["chemin"] for ligne in base.execute("SELECT chemin FROM presents WHERE rayon = 'Films' LIMIT 150")]

    def servir(secondes: float) -> None:
        fin = time.perf_counter() + secondes
        while time.perf_counter() < fin:
            application.processEvents()
            time.sleep(0.002)

    def rafale(rang=iter(range(0, 150, 50))) -> float:
        depart = next(rang)
        debut = time.thread_time()
        for numero, chemin in enumerate(films[depart:depart + 50]):
            biblio.noter_fiche(chemin, {"etat": FICHE_TROUVEE, "identifiant": 900000 + depart + numero, "titre": "Titre",
                                        "genres": "Drame", "realisateur": "Quelqu'un"})
            annonce.demander()
            servir(0.025)
        servir(1.0)     # les relectures regroupées en fin de rafale
        return (time.thread_time() - debut) * 1000
    resultats.append(("50 fiches notées, rayon Films ouvert", statistics.median(rafale() for _ in range(REPETITIONS))))
    return resultats


def mesurer_lancement(donnees: Path, secondes: int) -> tuple[float | None, list[tuple[float, float]], str]:
    """Lance l'appli réelle sur une copie des données ; rend la première image (ms), les gels (instant, durée) et la sortie."""
    copie = recopier(donnees)
    capture = copie.parent / "capture.png"
    environnement = {**os.environ, "MIRE_DONNEES": str(copie), "MIRE_CHRONO": "1", "MIRE_OUVERTURE": "aucune",
                     "MIRE_CAPTURE": str(capture), "MIRE_DELAI_CAPTURE": str(secondes * 1000), "MIRE_QUITTER": "1",
                     "QT_FORCE_STDERR_LOGGING": "1"}
    environnement.pop("QT_QPA_PLATFORM", None)
    sortie = subprocess.run([sys.executable, str(RACINE / "appli" / "lancer.py")], env=environnement, capture_output=True,
                            text=True, encoding="utf-8", errors="replace", timeout=secondes + 120).stderr
    premiere = re.search(r"chrono première image : (\d+) ms", sortie)
    gels = [(float(fin) - float(duree), float(duree))
            for duree, fin in re.findall(r"chrono interface figée (\d+) ms, jusqu'à : (\d+) ms", sortie)]
    return (float(premiere.group(1)) if premiere else None), gels, sortie


def main() -> int:
    analyse = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    analyse.add_argument("donnees", type=Path)
    analyse.add_argument("--lancement", action="store_true")
    analyse.add_argument("--secondes", type=int, default=25)
    options = analyse.parse_args()

    if options.lancement:
        premiere, gels, sortie = mesurer_lancement(options.donnees, options.secondes)
        print("\n".join(ligne for ligne in sortie.splitlines() if ligne.startswith("chrono") and "figée" not in ligne))
        print(f"Première image : {premiere:.0f} ms" if premiere else "Première image : non vue")
        for debut, duree in gels:
            print(f"  gel de {duree:.0f} ms, à partir de {debut:.0f} ms")
        print(f"{len(gels)} gels de plus de 250 ms, {sum(d for _, d in gels):.0f} ms au total")
        return 0

    depassements = 0
    for nom, duree in mesurer_slots(options.donnees):
        seuil = SEUILS_MS.get(nom)
        alerte = seuil is not None and duree > seuil
        depassements += alerte
        print(f"{nom:<40} {duree:8.0f} ms" + (f"   AU-DELÀ DU SEUIL ({seuil} ms)" if alerte else ""))
    print(f"{depassements} mesure(s) au-delà du seuil")
    sys.stdout.flush()
    os._exit(0)     # comme l'appli : sans attendre les fils de fond de la bibliothèque


if __name__ == "__main__":
    sys.exit(main())
