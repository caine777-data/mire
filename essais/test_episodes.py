"""
Essai : des épisodes numérotés sans saison (« Ashes of Love E01 ») se rangent sous une seule série, et les films restent des films.

D'abord sur des chemins seuls (episodes.episodes_reconnus), puis sur une bibliothèque où une version d'avant les avait pris
pour des films, avec leur fiche, leur position et leur place dans une playlist.
Lancement : python test_episodes.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import episodes  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.constantes import FICHE_CHOISIE, FICHE_TROUVEE  # noqa: E402

SERIES, FILMS = "A:/Drama", "A:/Films"
echecs: list[str] = []


def controler(nom: str, obtenu, attendu) -> None:
    print(("  ok   " if obtenu == attendu else "  ÉCHEC ") + nom)
    if obtenu != attendu:
        echecs.append(nom)
        print(f"         attendu {attendu}\n         obtenu  {obtenu}")


def lus(chemins: list[str], rayon: str = "Séries") -> list[tuple]:
    """(série, saison, épisode) de chaque chemin, None pour un film."""
    reconnus = episodes.episodes_reconnus([(c, rayon) for c in chemins], [SERIES, FILMS])
    return [(e.titre, e.saison, e.episode) if (e := reconnus.get(c)) else None for c in chemins]


def essai_des_noms() -> None:
    dossier = SERIES + "\\Ashes of Love (2018) {tmdb-82654}\\"
    for modele in ("Ashes.of.Love.E{:02d}.1080p.WEB-DL.x264.mkv", "Ashes of Love EP{:02d} VOSTFR.mp4", "Ashes of Love - Episode {}.mkv",
                   "[EngSub] Ashes of Love - {:02d} [1080p].mkv", "Ashes.of.Love.2018.{:02d}.1080p.AAC2.0.mkv", "Ashes_of_Love_{:02d}.mp4",
                   "{:02d}.mkv", "{:02d} - La fleur de givre.mkv", "Ashes of Love E{:02d}VOSTFR.mkv", "Ashes of Love 第{:02d}集.mp4",
                   "Ashes of Love S1 - {:02d}.mkv", "Ashes.of.Love.S01E{:02d}VOSTFR.mkv", "E{:02d}.mkv"):
        controler(f"« {modele.format(7)} »", lus([dossier + modele.format(n) for n in (1, 2, 7, 63)]),
                  [("Ashes of Love", 1, n) for n in (1, 2, 7, 63)])
    controler("un dossier par épisode", lus([f"{SERIES}\\Ashes.of.Love.E{n:02d}.1080p\\Ashes.of.Love.E{n:02d}.1080p.mkv" for n in (1, 2, 3)]),
              [("Ashes of Love", 1, n) for n in (1, 2, 3)])
    controler("deux saisons, numéros seuls", lus([f"{SERIES}\\Love\\Saison {s}\\{n:02d}.mkv" for s in (1, 2) for n in (1, 2, 3)]),
              [("Love", s, n) for s in (1, 2) for n in (1, 2, 3)])
    controler("épisodes spéciaux", lus([f"{SERIES}\\Love\\Saison 0\\{n:02d}.mkv" for n in (1, 2, 3)]), [("Love", 0, n) for n in (1, 2, 3)])
    controler("saisons allemandes et espagnoles", [lus([f"{SERIES}\\Love\\{dossier}\\{n:02d}.mkv" for n in (1, 2, 3)]) for dossier in ("Staffel 2", "Love Temporada 2")],
              [[("Love", 2, n) for n in (1, 2, 3)]] * 2)
    controler("... et leurs épisodes, au rayon des séries", lus([f"{SERIES}\\Love\\{mot} {n}.mkv" for n, mot in ((1, "Folge"), (2, "Episodio"), (3, "Capítulo"))]),
              [("Love", 1, n) for n in (1, 2, 3)])
    controler("saison dans le nom", lus([f"{SERIES}\\Love\\Love Saison 2 - {n:02d}.mkv" for n in (1, 2, 3)]), [("Love", 2, n) for n in (1, 2, 3)])
    controler("un nombre fait partie du titre", lus([f"{SERIES}\\The 100\\The 100 {n:02d}.mkv" for n in (1, 2, 3)]), [("The 100", 1, n) for n in (1, 2, 3)])
    controler("rangés à la racine de la source", lus([f"{SERIES}\\Ashes of Love {n:02d}.mkv" for n in (1, 2, 3)]), [("Ashes of Love", 1, n) for n in (1, 2, 3)])
    controler("chaque série garde les siens", lus([f"{SERIES}\\{t} E{n:02d}.mkv" for t in ("Goblin", "Vincenzo") for n in (1, 2)]),
              [(t, 1, n) for t in ("Goblin", "Vincenzo") for n in (1, 2)])
    for rayon, source in (("Séries", SERIES), ("Films", FILMS)):
        reconnus = episodes.episodes_reconnus([(f"{source}\\Goblin E03.mkv", rayon)], [SERIES, FILMS], [(f"{source}\\Goblin E{n:02d}.mkv", n) for n in (1, 2)])
        controler(f"un épisode seul, ses voisins déjà rangés, rayon {rayon}", [(e.titre, e.saison, e.episode) for e in reconnus.values()], [("Goblin", 1, 3)])
    controler("« The 100 07 » n'annonce pas une série « The »",
              episodes.episodes_reconnus([(f"{SERIES}\\The 300.mkv", "Séries")], [SERIES], [(f"{SERIES}\\The 100 07.mkv", 7)]), {})
    controler("soixante épisodes au rayon Films", lus([f"{FILMS}\\Ashes of Love E{n:02d}.mkv" for n in range(1, 61)], "Films"),
              [("Ashes of Love", 1, n) for n in range(1, 61)])


def essai_des_films() -> None:
    """Ce qui ne doit surtout pas devenir une série."""
    for nom, chemins, rayon in (
            ("une saga numérotée", [f"{FILMS}\\Rocky {n}.mkv" for n in range(1, 7)], "Films"),
            ("« Star Wars Episode 4 »", [f"{FILMS}\\Star Wars Episode {n}.mkv" for n in range(1, 10)], "Films"),
            ("des films numérotés à la main", [f"{FILMS}\\{n:02d} - {t}.mkv" for n, t in enumerate(("Iron Man", "Thor", "Hulk", "Avengers"), 1)], "Films"),
            ("deux suites au rayon Séries", [f"{SERIES}\\Shrek {n}.mkv" for n in (2, 3)], "Séries"),
            ("des numéros seuls à la racine de la source", [f"{SERIES}\\{n:02d}.mkv" for n in (1, 2, 3)], "Séries"),
            ("des années et des définitions", [f"{SERIES}\\Dark.Crystal.{a}.1080p.AAC5.1.mkv" for a in (1982, 1983, 1984)], "Séries"),
            ("des bonus numérotés", [f"{SERIES}\\Love\\Bonus\\Making of {n:02d}.mkv" for n in (1, 2, 3)], "Séries")):
        controler(nom, lus(chemins, rayon), [None] * len(chemins))


def essai_dans_la_base() -> None:
    dossier = Path(tempfile.mkdtemp(prefix="mire_episodes_")) / "donnees"
    biblio = Bibliotheque(dossier)
    base = biblio.base
    base.execute("INSERT INTO dossiers VALUES (?, 'Séries')", (SERIES,))
    chemins = [f"{SERIES}\\Ashes of Love\\Ashes of Love E{n:02d}.mkv" for n in (1, 2, 3)]
    for rang, chemin in enumerate(chemins):
        base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, position, vu, ajoute, sonde, constat, fiche_etat, fiche_id, titre_fiche, "
                     "vignette, saga_id, saga, version_de, versions) VALUES (?, 'Ashes of Love E', '', 'Séries', 'video', 2700, ?, ?, 1, 3, '', ?, 99, 'Un autre film', "
                     "'affiches/film.jpg', 5, 'Une saga', ?, ?)", (chemin, 600 if rang == 1 else 0, int(rang == 0), FICHE_TROUVEE, chemins[0] if rang else "", 0 if rang else 3))
    choisi = f"{SERIES}\\Ashes of Love\\Ashes of Love E09.mkv"
    base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, constat, fiche_etat, fiche_id) "
                 "VALUES (?, 'Choisi', '', 'Séries', 'video', 1, 3, '', ?, 12)", (choisi, FICHE_CHOISIE))
    base.execute("INSERT INTO elements VALUES (1, 0, ?)", (chemins[1],))
    base.commit()
    controler("trois épisodes rangés", episodes.ranger(biblio), 3)
    lignes = [tuple(ligne) for ligne in base.execute(
        "SELECT serie, saison, episode, titre, position, vu, duree, fiche_etat, fiche_id, titre_fiche, vignette, saga, version_de, versions "
        "FROM medias WHERE serie != '' ORDER BY episode")]
    controler("position, « vu » et durée gardés, fiche du film effacée", lignes,
              [("Ashes of Love", 1, n, f"S01E{n:02d}", 600 if n == 2 else 0, int(n == 1), 2700, 0, 0, "", "", "", "", 0) for n in (1, 2, 3)])
    controler("une fiche choisie à la main est respectée", base.execute("SELECT serie, fiche_id FROM medias WHERE chemin = ?", (choisi,)).fetchone()[:], ("", 12))
    controler("la playlist garde l'épisode", base.execute("SELECT chemin FROM elements").fetchone()[0], chemins[1])
    controler("rien à refaire au passage suivant", episodes.ranger(biblio), 0)
    # Le cas de chaque semaine : un seul épisode de plus. Un film posé à côté n'est pas emporté avec lui.
    for nom in ("Ashes of Love E04.mkv", "Le film des Cendres.mkv"):
        base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, constat) VALUES (?, 'x', '', 'Séries', 'video', 1, 3, '')",
                     (f"{SERIES}\\Ashes of Love\\{nom}",))
    controler("un épisode arrivé seul rejoint sa série", episodes.ranger(biblio), 1)
    controler("à sa place", [tuple(ligne) for ligne in base.execute("SELECT saison, episode FROM medias WHERE serie = 'Ashes of Love' AND episode = 4")], [(1, 4)])
    base.commit()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")        # une console Windows ordinaire ne sait pas écrire « 第01集 »
    application = QCoreApplication([])      # gardée : la bibliothèque a des minuteries
    essai_des_noms()
    essai_des_films()
    essai_dans_la_base()
    del application
    print(f"\n{len(echecs)} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)      # le fil des sondes attend encore : rien ne sert de l'attendre
