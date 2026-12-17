"""
Essais des sagas et des versions d'un film, sur une base vide garnie à la main : aucun fichier n'est lu, TMDB n'est
pas appelé. Versions réunies en une carte, version retenue, « vu » partagé, carte et page d'une saga, film suivant
proposé à l'accueil, saga au Marathon, et ce que le nom d'un fichier dit de son montage.

Lancement : python test_sagas.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import shutil
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import chaines, fiches, sagas  # noqa: E402
from mire.bibliotheque import FICHE_REFUSEE, FICHE_TROUVEE, RAYON_FILMS, Bibliotheque  # noqa: E402
from mire.noms import definition_de, edition_de, est_une_partie  # noqa: E402

SAGA_ALIEN, SAGA_MAD_MAX = 8091, 8945
ALIEN = "D:\\Films\\Alien.1979.1080p.mkv"
ALIENS = "D:\\Films\\Aliens.1986.1080p.mkv"
ALIEN_3 = "D:\\Films\\Alien3.1992.mkv"
MAD_MAX = "D:\\Films\\Mad.Max.1979.mkv"
BLADE_CINEMA = "D:\\Films\\Blade.Runner.1982.Version.cinema.1080p.mkv"
BLADE_FINAL = "D:\\Films\\Blade.Runner.1982.Final.Cut.2160p.mkv"
BLADE_DC = "D:\\Films\\Blade.Runner.1982.DC.720p.mkv"
VENT_1 = "D:\\Films\\Autant en emporte le vent Partie 1 1939.mkv"
VENT_2 = "D:\\Films\\Autant en emporte le vent Partie 2 1939.mkv"
# Fiches fausses (audit 0.61, I6) : deux films différents rapprochés de la même fiche TMDB.
KONG = "D:\\Films\\King Kong.mkv"
KONG_1933 = "D:\\Films\\King.Kong.1933.mkv"
KONG_2005 = "D:\\Films\\King.Kong.2005.1080p.mkv"
ATLANTIDE = "D:\\Films\\atlantide.avi"
ATLANTIS = "D:\\Films\\Atlantis.2001.mkv"
ATLANTIS_HD = "D:\\Films\\Atlantis (2001) 1080p.mkv"
SAMEDI = date(2026, 12, 19)
HEURE_S = 3600
ATTENTE_RELECTURE_S = 10      # la grille se relit par rafales, en différé (voir cadence.py)
echecs: list[str] = []


def controler(nom: str, vrai: bool) -> None:
    print(("  ok   " if vrai else "  ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def ranger(biblio: Bibliotheque, chemin: str, titre: str, tmdb: int, taille: int = 1000) -> None:
    biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, duree, taille) "
                        "VALUES (?, ?, '', ?, 'video', 100, 1, ?, ?)", (chemin, titre, RAYON_FILMS, 2 * HEURE_S, taille))
    biblio.noter_fiche(chemin, {"etat": FICHE_TROUVEE, "identifiant": tmdb, "titre": titre})


def essais_des_noms() -> None:
    controler("nom : « Director s Cut » et « DC » donnent Director's Cut",
              edition_de("Kingdom Of Heaven Director s Cut") == "Director's Cut" and edition_de("Blade.Runner.1982.DC.720p") == "Director's Cut")
    controler("nom : « DC » en tête est un titre, pas un montage", edition_de("DC Showcase 2010") == "")
    controler("nom : version longue, en français comme en anglais",
              edition_de("Le Grand Bleu version longue") == edition_de("Aliens.1986.Extended.1080p") == "Version longue")
    controler("nom : sans mention, pas de montage", edition_de("Alien.1979.1080p") == "")
    controler("nom : définition lue (4K, 1080p, rien)",
              (definition_de("Film.2160p.HDR"), definition_de("Film.1080p"), definition_de("Film 1979")) == (("4K", 2160), ("1080p", 1080), ("", 0)))
    controler("nom : « Partie 1 » et « CD2 » sont des morceaux de film", est_une_partie(Path(VENT_1).stem) and est_une_partie("Film.CD2") and not est_une_partie("Alien.1979"))
    controler("saga : le nom de TMDB perd « - Saga » et « Collection »",
              (sagas.nom_propre("Alien - Saga"), sagas.nom_propre("Mad Max Collection"), sagas.nom_propre("Saga")) == ("Alien", "Mad Max", "Saga"))
    controler("poids : 52 Go, 4,3 Go, 700 Mo", (sagas.poids(52 * 1024 ** 3), sagas.poids(int(4.3 * 1024 ** 3)), sagas.poids(700 * 1024 ** 2)) == ("52 Go", "4,3 Go", "700 Mo"))
    controler("TMDB : saga et date de sortie lues dans la fiche complète",
              fiches.saga_de({"belongs_to_collection": {"id": 8091, "name": "Alien - Saga"}, "release_date": "1979-05-25"})
              == {"saga_id": 8091, "saga": "Alien - Saga", "sortie": "1979-05-25"})
    controler("TMDB : un film seul n'a pas de saga", fiches.saga_de({"belongs_to_collection": None, "release_date": "1982-06-25"})["saga_id"] == 0)
    tordues = [{"belongs_to_collection": "Alien"}, {"belongs_to_collection": [8091]},
               {"belongs_to_collection": {"id": "huit", "name": "Alien"}}, {"belongs_to_collection": {"id": 8091, "name": 5}, "release_date": 1979}]
    controler("TMDB : une réponse tordue ne lève rien et ne donne pas de fausse saga",
              [fiches.saga_de(f)["saga_id"] for f in tordues] == [0, 0, 0, 8091]
              and fiches.saga_de(tordues[3])["saga"] == "" and fiches.saga_de(tordues[3])["sortie"] == "")


def essais_des_versions(biblio: Bibliotheque) -> None:
    ranger(biblio, BLADE_CINEMA, "Blade Runner", 78, taille=9000)
    ranger(biblio, BLADE_FINAL, "Blade Runner", 78, taille=5000)
    ranger(biblio, BLADE_DC, "Blade Runner", 78, taille=2000)
    ranger(biblio, VENT_1, "Autant en emporte le vent", 770)
    ranger(biblio, VENT_2, "Autant en emporte le vent", 770)
    biblio.montrerRayon(RAYON_FILMS)
    rayon = biblio.cheminsRayon()
    controler("trois fichiers du même film : une seule carte, la meilleure définition", [c for c in rayon if "Blade" in c] == [BLADE_FINAL])
    controler("les deux parties d'un film gardent chacune leur carte", VENT_1 in rayon and VENT_2 in rayon)
    ligne = biblio.base.execute("SELECT sous_titre FROM presents WHERE chemin = ?", (BLADE_FINAL,)).fetchone()
    controler("la carte annonce « 3 versions »", ligne["sous_titre"].endswith("3 versions"))
    versions = biblio.versionsDe(BLADE_FINAL)
    controler("la page du film rend ses trois versions, la lue d'abord", [v["chemin"] for v in versions][0] == BLADE_FINAL and len(versions) == 3 and versions[0]["choisie"])
    controler("chaque version porte son montage et sa définition",
              {(v["edition"], v["definition"]) for v in versions} == {("Final Cut", "4K"), ("Version cinéma", "1080p"), ("Director's Cut", "720p")})
    controler("un film ordinaire n'a pas de liste de versions", biblio.versionsDe(VENT_1) == [])
    controler("la recherche ne rend qu'une carte du film", [r["chemin"] for r in biblio.trouver("blade", 9)] == [BLADE_FINAL])

    identifiant = biblio.creerPlaylist("Soirée")
    biblio.ajouterAPlaylist(identifiant, BLADE_FINAL)
    biblio.choisirVersion(BLADE_CINEMA)
    controler("version retenue : sa carte remplace l'autre", [c for c in biblio.cheminsRayon() if "Blade" in c] == [BLADE_CINEMA])
    controler("la playlist suit la version retenue", biblio.chemins_de_playlist(identifiant) == [BLADE_CINEMA])
    biblio._reunir_versions()
    controler("le choix tient après un nouveau passage", biblio.versionsDe(BLADE_CINEMA)[0]["chemin"] == BLADE_CINEMA)

    biblio.noterPosition(BLADE_CINEMA, 2 * HEURE_S, 2 * HEURE_S)
    vus = [ligne["vu"] for ligne in biblio.base.execute("SELECT vu FROM medias WHERE fiche_id = 78")]
    controler("« vu » vaut pour le film entier", vus == [1, 1, 1])

    biblio.base.execute("UPDATE medias SET absent_depuis = ? WHERE chemin = ?", (time.time(), BLADE_CINEMA))
    biblio._reunir_versions()
    biblio.montrerRayon(RAYON_FILMS)
    controler("version retenue disparue : une autre reprend la carte", [c for c in biblio.cheminsRayon() if "Blade" in c] == [BLADE_FINAL])
    controler("... et il n'en reste que deux", len(biblio.versionsDe(BLADE_FINAL)) == 2)


def essais_des_fiches_fausses(biblio: Bibliotheque) -> None:
    controler("noms : même année, même film ; années différentes, deux films",
              sagas.meme_film(("blade runner", 1982), ("blade runner", 1982)) and not sagas.meme_film(("king kong", 1933), ("king kong", 2005)))
    controler("noms : sans année, le titre doit être le même",
              sagas.meme_film(("alien", 0), ("alien", 1979)) and not sagas.meme_film(("atlantide", 0), ("atlantis", 2001)))
    trois = [{"chemin": chemin, "a_part": 0} for chemin in (KONG, KONG_1933, KONG_2005)]
    controler("noms : un « King Kong » sans année ne relie pas celui de 1933 à celui de 2005", len(sagas.regrouper(trois)) == 3)
    controler("... mais reste une version du seul qui porte son titre", len(sagas.regrouper(trois[:2])) == 1)
    ranger(biblio, KONG_1933, "King Kong", 244)
    ranger(biblio, KONG_2005, "King Kong", 244)
    ranger(biblio, ATLANTIDE, "Atlantide", 10865)
    ranger(biblio, ATLANTIS, "Atlantide, l'empire perdu", 10865, taille=3000)
    ranger(biblio, ATLANTIS_HD, "Atlantide, l'empire perdu", 10865, taille=5000)
    biblio.montrerRayon(RAYON_FILMS)
    rayon = biblio.cheminsRayon()
    controler("même fiche, années différentes dans le nom : deux cartes", KONG_1933 in rayon and KONG_2005 in rayon)
    controler("« atlantide » sans année garde sa carte, les deux « Atlantis 2001 » n'en font qu'une",
              ATLANTIDE in rayon and [c for c in rayon if "Atlantis" in c] == [ATLANTIS_HD] and len(biblio.versionsDe(ATLANTIS_HD)) == 2)
    biblio.separerVersion(ATLANTIS)
    rayon = biblio.cheminsRayon()
    controler("« Ce n'est pas le même film » : le fichier retrouve sa carte", ATLANTIS in rayon and ATLANTIS_HD in rayon and biblio.versionsDe(ATLANTIS_HD) == [])
    biblio._reunir_versions()
    controler("... et le reste après un nouveau passage", ATLANTIS in biblio.cheminsRayon())


def essais_des_sagas(biblio: Bibliotheque) -> None:
    ranger(biblio, ALIEN_3, "Alien³", 8077)
    ranger(biblio, ALIEN, "Alien", 348)
    ranger(biblio, ALIENS, "Aliens, le retour", 679)
    ranger(biblio, MAD_MAX, "Mad Max", 9659)
    controler("fiches sans saga : toutes à demander", {chemin for chemin, _ in biblio.sans_saga()} >= {ALIEN, ALIENS, ALIEN_3, MAD_MAX})
    biblio.noter_saga(ALIEN, {"saga_id": SAGA_ALIEN, "saga": "Alien - Saga", "sortie": "1979-05-25"})
    biblio.noter_saga(ALIENS, {"saga_id": SAGA_ALIEN, "saga": "Alien - Saga", "sortie": "1986-07-18"})
    biblio.noter_saga(ALIEN_3, {"saga_id": SAGA_ALIEN, "saga": "Alien - Saga", "sortie": "1992-05-22"})
    biblio.noter_saga(MAD_MAX, {"saga_id": SAGA_MAD_MAX, "saga": "Mad Max - Saga", "sortie": "1979-04-12"})
    controler("saga notée : on ne la redemande pas", not {ALIEN, MAD_MAX} & {chemin for chemin, _ in biblio.sans_saga()})

    biblio.montrerRayon(RAYON_FILMS)
    cartes = biblio.modele_rayon.chemins()
    carte_saga = f"{sagas.PREFIXE}{SAGA_ALIEN}"
    controler("trois films d'une saga : une carte à leur place", carte_saga in cartes and not {ALIEN, ALIENS, ALIEN_3} & set(cartes))
    controler("un film seul de sa saga garde sa carte", MAD_MAX in cartes and f"{sagas.PREFIXE}{SAGA_MAD_MAX}" not in cartes)
    controler("la carte de saga n'est pas un titre à lire", carte_saga not in biblio.cheminsRayon())
    carte = biblio._carte_de_saga(SAGA_ALIEN)
    controler("carte : « Alien », « 3 films »", (carte["titre"], carte["sous_titre"], carte["genre"]) == ("Alien", "3 films", "saga"))
    titres = [biblio._carte_de_saga(SAGA_ALIEN)["titre"] if c == carte_saga else biblio.fiche(c)["titre"] for c in cartes]
    controler("le rayon reste dans l'ordre alphabétique", titres == sorted(titres, key=str.upper))
    controler("la recherche trouve toujours chaque film", [r["chemin"] for r in biblio.trouver("aliens", 9)] == [ALIENS])
    biblio.chercher("alien")
    places = {ligne["chemin"]: ligne["sousTitre"] for ligne in biblio.modele_rayon._lignes}
    controler("recherche : un film de saga dit sa place", places.get(ALIENS) == "Saga · 2 sur 3" and places.get(ALIEN_3) == "Saga · 3 sur 3")

    biblio.montrerSaga(SAGA_ALIEN)
    controler("page de la saga : ses films dans l'ordre de sortie", biblio.cheminsRayon() == [ALIEN, ALIENS, ALIEN_3])
    decrite = biblio.ficheSaga(SAGA_ALIEN)
    controler("en-tête : 3 films, 1979 à 1992, on commence par Alien",
              (decrite["nom"], decrite["films"], decrite["debut"], decrite["fin"], decrite["titreSuivant"], decrite["commencee"]) == ("Alien", 3, 1979, 1992, "Alien", False))
    controler("les cartes sont numérotées", [c["sous_titre"] for c in biblio._cartes_de_saga()] == ["1 · 1979", "2 · 1986", "3 · 1992"])

    biblio.noterPosition(ALIEN, 2 * HEURE_S, 2 * HEURE_S)
    decrite = biblio.ficheSaga(SAGA_ALIEN)
    controler("Alien vu : la suite est Aliens", (decrite["vus"], decrite["rangSuivant"], decrite["titreSuivant"], decrite["commencee"]) == (1, 1, "Aliens, le retour", True))
    controler("... et l'accueil le propose", ALIENS in [ligne["chemin"] for ligne in biblio._a_reprendre()])
    recents = [carte["chemin"] for carte in biblio._recents()]
    controler("accueil, « Ajoutés récemment » : une carte de saga, pas ses films", carte_saga in recents and not {ALIEN, ALIENS, ALIEN_3} & set(recents))
    films = [carte["chemin"] for carte in biblio._apercu(RAYON_FILMS)]
    controler("accueil, rangée Films : la saga en une carte", carte_saga in films and not {ALIENS, ALIEN_3} & set(films))
    controler("accueil, rangée Films : sans ce que « Ajoutés récemment » montre déjà",
              carte_saga not in [carte["chemin"] for carte in biblio._apercu(RAYON_FILMS, set(recents))])
    controler("la carte de la saga dit « 1 vu »", biblio._carte_de_saga(SAGA_ALIEN)["sous_titre"] == "3 films · 1 vu")
    biblio.montrerRayon(RAYON_FILMS)
    biblio.filtrer("", 0, True)
    controler("filtre « pas encore vus » : la saga reste, il lui reste des films", carte_saga in biblio.modele_rayon.chemins())
    biblio.filtrer("", 0, False)

    # Deux fiches refusées sur trois : la saga n'a plus qu'un film, sa carte s'en va de la grille déjà ouverte.
    for chemin in (ALIENS, ALIEN_3):
        biblio.noter_fiche(chemin, {"etat": FICHE_REFUSEE})
    fin = time.monotonic() + ATTENTE_RELECTURE_S
    while carte_saga in biblio.modele_rayon.chemins() and time.monotonic() < fin:
        QCoreApplication.processEvents()
        time.sleep(0.02)
    cartes = biblio.modele_rayon.chemins()
    controler("fiches refusées : la carte de saga laisse la place aux films", carte_saga not in cartes and {ALIEN, ALIENS, ALIEN_3} <= set(cartes))


def essais_du_marathon() -> None:
    def film(nom: str, saga: int, sortie: str) -> dict:
        return {"chemin": "Z:/" + nom, "cle": nom.casefold(), "titre": nom, "sous_titre": "", "rayon": "Films", "genre": "video",
                "duree": 2 * HEURE_S, "position": 0, "vu": 0, "lu_le": 0, "ajoute": 0, "date_fichier": 0, "annee": 0, "serie": "",
                "saison": 0, "episode": 0, "genres": "", "realisateur": None, "saga_id": saga, "saga": "", "sortie": sortie}
    medias = [film("Mad Max 2", 8945, "1981-12-24"), film("Mad Max", 8945, "1979-04-12"), film("Fury Road", 8945, "2015-05-13"),
              film("Seul", 0, "2000-01-01"), film("Orphelin de saga", 77, "1990-01-01")]
    marathon = {c.numero: c for c in chaines.composer(medias, [], SAMEDI)}.get(chaines.NUMERO_MARATHON)
    controler("Marathon : une saga passe, film par film, dans l'ordre de sortie",
              marathon is not None and [e.titre for e in marathon.emissions] == ["Mad Max", "Mad Max 2", "Fury Road"])
    controler("Marathon : chaque film reste une émission entière", marathon is not None and all(len(e.pistes) == 1 for e in marathon.emissions))
    sans_saga = {c.numero: c for c in chaines.composer([m for m in medias if m["saga_id"] != 8945], [], SAMEDI)}
    controler("Marathon : pas de saga d'un seul film", chaines.NUMERO_MARATHON not in sans_saga)


def main() -> int:
    appli = QCoreApplication(sys.argv)  # noqa: F841  (la bibliothèque a besoin d'une application Qt)
    racine = Path(tempfile.mkdtemp(prefix="mire_sagas_"))
    (racine / "donnees").mkdir()
    biblio = Bibliotheque(racine / "donnees")
    essais_des_noms()
    essais_des_versions(biblio)
    essais_des_fiches_fausses(biblio)
    essais_des_sagas(biblio)
    essais_du_marathon()
    biblio.fermer()
    shutil.rmtree(racine, ignore_errors=True)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
