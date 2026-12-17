"""
Banc de rapidité, étape 1 : fabrique une grande bibliothèque factice pour mesurer Mire à grande taille.

Les titres sont insérés directement dans la base (aucune sonde, aucun mpv) : films avec fiches, genres,
réalisateurs et sagas, séries en saisons, morceaux rangés en artistes et albums, vidéos perso datées.
Tout est marqué « déjà sondé », « fiche à jour » et « déjà écouté » : Mire n'envoie rien à TMDB et
n'ouvre aucun fichier au lancement. Les réglages posés coupent en plus la recherche en ligne et l'écoute.

Taille : facteur 1 = la « grande » base de l'audit de rapidité 0.65 (3 000 films, 7 000 épisodes,
80 000 morceaux, 2 000 vidéos perso, 92 000 titres) ; 0,25 = la moyenne ; 0,05 = la petite.

Avec --fichiers, un fichier vide est créé pour chaque titre sous <dossier>/sources, et les quatre
sources sont déclarées : Mire les parcourt au lancement (cas « quatre sources » de l'audit).
Compter une minute environ pour 92 000 fichiers vides.

Lancement : python banc_fabriquer.py <dossier> [--facteur 0.25] [--fichiers]
Ensuite   : python banc_mesurer.py <dossier>/donnees   (slots)   ou   --lancement (appli réelle)
"""

import argparse
import json
import os
import random
import sys
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire.bibliotheque import EMPREINTE_SANS_SON, SONDE_FAITE, SONDE_MORCEAU_LU, Bibliotheque  # noqa: E402
from mire.constantes import FICHE_TROUVEE  # noqa: E402
from mire.suivi_fichiers import relever  # noqa: E402

# Proportions de la grande base de l'audit (facteur 1).
FILMS = 3000
SAGAS = 137                 # trois films chacune
SERIES = 154
EPISODES = 7000
ARTISTES = 800              # dix albums de dix morceaux chacun
ALBUMS_PAR_ARTISTE = 10
PISTES_PAR_ALBUM = 10
PERSO = 2000

GENRES_FILMS = ["Drame", "Comédie", "Action", "Thriller", "Science-Fiction", "Animation", "Familial", "Aventure",
                "Horreur", "Romance", "Fantastique", "Crime", "Documentaire", "Histoire", "Guerre", "Western"]
GENRES_MUSIQUE = ["Rock", "Jazz", "Pop", "Classique", "Chanson", "Électronique", "Hip-Hop", "Folk", "Blues", "Soul"]
REALISATEURS = 400
JOUR_S = 86400
GRAINE = 65                 # même base à chaque fabrication, pour comparer deux mesures

COLONNES = ("chemin", "titre", "sous_titre", "rayon", "genre", "duree", "position", "vu", "ajoute", "lu_le", "sonde", "annee",
            "serie", "saison", "episode", "fiche_id", "fiche_etat", "fiche_le", "genres", "titre_fiche", "realisateur",
            "taille", "date_fichier", "tournage", "tournage_origine", "artiste", "album", "piste", "saga_id", "saga", "sortie", "constat", "lectures")


def lignes_a_inserer(racine: str, facteur: float, maintenant: float) -> list[dict]:
    """Toutes les lignes de « medias », chemins sous <racine>/<rayon> (os.path.join, comme le relevé des dossiers)."""
    hasard = random.Random(GRAINE)
    lignes: list[dict] = []

    def ligne(**valeurs) -> None:
        base = {c: 0 for c in COLONNES}
        base.update(sous_titre="", genre="video", sonde=SONDE_FAITE, fiche_etat=0, fiche_le=0.0, genres="", titre_fiche="",
                    realisateur=None, serie="", tournage_origine="", artiste="", album="", saga_id=None, saga="", sortie="",
                    constat="", ajoute=maintenant - hasard.uniform(0, 400) * JOUR_S)
        base.update(valeurs)
        lignes.append(base)

    nb_films, nb_sagas = int(FILMS * facteur), int(SAGAS * facteur)
    for n in range(nb_films):
        annee = 1950 + n % 75
        saga = n // 3 + 1 if n < nb_sagas * 3 else 0
        vu = 1 if hasard.random() < 0.3 else 0
        ligne(chemin=os.path.join(racine, "Films", f"Film {n:05d} ({annee}).mkv"), titre=f"Film {n:05d}", titre_fiche=f"Film {n:05d}",
              sous_titre=str(annee), rayon="Films", duree=hasard.uniform(80, 160) * 60, vu=vu, lu_le=maintenant if vu else 0,
              annee=annee, fiche_id=n + 1, fiche_etat=FICHE_TROUVEE, fiche_le=maintenant,
              genres=", ".join(hasard.sample(GENRES_FILMS, 2)), realisateur=f"Réalisateur {hasard.randrange(REALISATEURS)}",
              saga_id=saga, saga=f"Saga {saga} - Collection" if saga else "", sortie=f"{annee}-0{n % 3 + 1}-15" if saga else "")

    nb_series, nb_episodes = max(1, int(SERIES * facteur)), int(EPISODES * facteur)
    for n in range(nb_episodes):
        serie, rang = n % nb_series, n // nb_series
        saison, episode = rang // 12 + 1, rang % 12 + 1
        nom = f"Série {serie:04d}"
        ligne(chemin=os.path.join(racine, "Séries", nom, f"{nom} S{saison:02d}E{episode:02d}.mkv"), titre=f"S{saison:02d}E{episode:02d}",
              sous_titre=nom, rayon="Séries", duree=hasard.uniform(20, 55) * 60, vu=1 if hasard.random() < 0.2 else 0,
              serie=nom, saison=saison, episode=episode, annee=1990 + serie % 35, fiche_id=100000 + serie, fiche_etat=FICHE_TROUVEE,
              fiche_le=maintenant, genres=", ".join(hasard.sample(GENRES_FILMS, 2)))

    nb_artistes = max(1, int(ARTISTES * facteur))
    for a in range(nb_artistes):
        artiste, genre = f"Artiste {a:04d}", GENRES_MUSIQUE[a % len(GENRES_MUSIQUE)]
        for b in range(ALBUMS_PAR_ARTISTE):
            album, annee = f"Album {b:02d}", 1960 + (a + b) % 65
            for p in range(PISTES_PAR_ALBUM):
                ligne(chemin=os.path.join(racine, "Musique", artiste, album, f"{p + 1:02d} Morceau {p + 1}.mp3"),
                      titre=f"Morceau {a}-{b}-{p}", sous_titre=f"{artiste} · {album}", rayon="Musique", genre="audio",
                      duree=hasard.uniform(150, 400), sonde=SONDE_MORCEAU_LU, artiste=artiste, album=album, piste=p + 1,
                      genres=genre, annee=annee, lectures=hasard.randrange(5))

    for n in range(int(PERSO * facteur)):
        tournage = maintenant - hasard.uniform(30, 3650) * JOUR_S
        ligne(chemin=os.path.join(racine, "Vidéos perso", f"Dossier {n // 40:03d}", f"VID_{n:05d}.mp4"), titre=f"VID {n:05d}",
              sous_titre=f"Dossier {n // 40:03d}", rayon="Vidéos perso", duree=hasard.uniform(10, 300),
              tournage=tournage, tournage_origine="interne", date_fichier=tournage)
    return lignes


def creer_fichiers(lignes: list[dict]) -> None:
    """Un fichier vide par titre, daté d'une seconde différente : le suivi des fichiers reconnaît un fichier à sa taille et sa date."""
    debut = time.time() - 30 * JOUR_S
    for rang, ligne in enumerate(lignes):
        chemin = Path(ligne["chemin"])
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.touch()
        os.utime(chemin, (debut + rang, debut + rang))


def main() -> int:
    analyse = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    analyse.add_argument("dossier", type=Path)
    analyse.add_argument("--facteur", type=float, default=1.0)
    analyse.add_argument("--fichiers", action="store_true", help="créer les fichiers et déclarer les quatre sources")
    options = analyse.parse_args()

    donnees = options.dossier / "donnees"
    if (donnees / "mire.sqlite").exists():
        print(f"{donnees} contient déjà une base : choisissez un dossier neuf.", file=sys.stderr)
        return 1
    donnees.mkdir(parents=True)
    # Ni recherche en ligne ni écoute des génériques : la base est faite pour mesurer, pas pour être complétée.
    (donnees / "reglages.json").write_text(json.dumps(
        {"general": {"fiches_en_ligne": False, "generiques_auto": "non", "ouverture": "aucune", "depart": "fait"}}), encoding="utf-8")

    racine = str((options.dossier / "sources").resolve())
    maintenant = time.time()
    lignes = lignes_a_inserer(racine, options.facteur, maintenant)
    if options.fichiers:
        creer_fichiers(lignes)
        for rayon in ("Films", "Séries", "Musique", "Vidéos perso"):
            vus, _complet = relever(os.path.join(racine, rayon))
            for ligne in lignes:
                if ligne["chemin"] in vus:
                    ligne["taille"], ligne["date_fichier"] = vus[ligne["chemin"]]

    application = QCoreApplication(sys.argv)  # noqa: F841  (Bibliotheque est un QObject)
    biblio = Bibliotheque(donnees)              # crée le schéma complet de cette version
    base = biblio.base
    noms = ", ".join(COLONNES)
    base.executemany(f"INSERT INTO medias ({noms}) VALUES ({', '.join(':' + c for c in COLONNES)})", lignes)
    # Déjà écoutés : sinon l'écoute des génériques ouvrirait chaque épisode s'il était rallumé.
    base.executemany("INSERT INTO ecoutes (chemin, empreinte) VALUES (?, ?)",
                     [(ligne["chemin"], EMPREINTE_SANS_SON) for ligne in lignes if ligne["serie"]])
    if options.fichiers:
        base.executemany("INSERT INTO dossiers VALUES (?, ?)",
                         [(os.path.join(racine, rayon), rayon) for rayon in ("Films", "Séries", "Musique", "Vidéos perso")])
    base.commit()
    print(f"{len(lignes)} titres dans {donnees}{' (fichiers créés, 4 sources)' if options.fichiers else ''}")
    # Comme l'appli : sortie sans attendre les fils de fond de la bibliothèque.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    sys.exit(main())
