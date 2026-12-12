"""
Essai des fiches en ligne, sans réseau : les réponses de TMDB sont écrites d'avance.

Contrôle le choix du bon résultat, la nouvelle tentative sans l'année, et le rangement
dans la base (la jaquette de l'utilisateur garde la priorité, les vidéos perso ne partent jamais).
Lancement : python test_fiches.py   (code de sortie 1 si un contrôle échoue)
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

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import fiches  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

echecs: list[str] = []

AMELIE = {"id": 194, "title": "Le Fabuleux Destin d'Amélie Poulain", "original_title": "Le Fabuleux Destin d'Amélie Poulain",
          "release_date": "2001-04-25", "overview": "Amélie, serveuse à Montmartre.", "poster_path": "/amelie.jpg", "genre_ids": [35, 10749]}
ALIEN_1979 = {"id": 348, "title": "Alien, le huitième passager", "original_title": "Alien", "release_date": "1979-05-25", "genre_ids": [27]}
ALIEN_AUTRE = {"id": 999, "title": "Alien", "original_title": "Alien", "release_date": "2011-01-01", "genre_ids": []}


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def main() -> int:
    print("Comparaison des titres")
    controler("accents, majuscules et ponctuation ne comptent pas", fiches.normaliser("L'Été, à MINUIT !") == fiches.normaliser("l ete a minuit"))

    controler("« & » et « et » se valent", fiches.normaliser("Astérix & Obélix : Mission Cléopâtre") == fiches.normaliser("Asterix et Obelix Mission Cleopatre"))

    print("Choix du résultat")
    controler("même titre : retenu", fiches.choisir([AMELIE], "le fabuleux destin d'amelie poulain", 2001) == AMELIE)
    controler("titre d'origine reconnu, l'année départage deux homonymes", fiches.choisir([ALIEN_AUTRE, ALIEN_1979], "Alien", 1979) == ALIEN_1979)
    controler("homonymes sans année connue : l'ordre de TMDB", fiches.choisir([ALIEN_AUTRE, ALIEN_1979], "Alien", 0) == ALIEN_AUTRE)
    controler("autre titre mais même année en tête de liste : retenu", fiches.choisir([AMELIE], "Amélie", 2001) == AMELIE)
    controler("autre titre, année inconnue : rien (pas de mauvaise jaquette)", fiches.choisir([AMELIE], "Amélie", 0) is None)
    controler("autre titre, autre année : rien", fiches.choisir([AMELIE], "Amélie", 1995) is None)
    controler("aucun résultat : rien", fiches.choisir([], "Inconnu", 2000) is None)
    serie = {"id": 7, "name": "Hautes Terres", "original_name": "Highlands", "first_air_date": "2020-01-01"}
    controler("série : comparée sur « name »", fiches.choisir([serie], "hautes terres", 0, est_une_serie=True) == serie)

    print("Recherche")
    demandes = []

    def appel(chemin, parametres, cle):
        demandes.append((chemin, dict(parametres)))
        return {"results": [] if "year" in parametres else [ALIEN_1979]}

    trouve = fiches.chercher("Alien", 1980, False, "cle", appel)
    controler("sans résultat avec l'année, on retente sans elle", [("year" in p) for _c, p in demandes] == [True, False] and trouve == ALIEN_1979)
    controler("la recherche part en français, vers /search/movie", demandes[0][0] == "/search/movie" and demandes[0][1]["language"] == "fr-FR")
    demandes.clear()
    fiches.chercher("Hautes Terres", 0, True, "cle", lambda c, p, k: demandes.append(c) or {"results": []})
    controler("une série part vers /search/tv", demandes == ["/search/tv"])

    print("Rangement dans la base")
    appli = QCoreApplication(sys.argv)
    donnees = Path(tempfile.mkdtemp(prefix="mire_fiches_"))
    biblio = Bibliotheque(donnees)
    for chemin, titre, rayon, serie_nom, affiche in (("f/Alien.mkv", "Alien", "Films", "", 0), ("f/Amelie.mkv", "Amélie", "Films", "", 1),
                                                      ("s/HT/S01E01.mkv", "S01E01", "Séries", "Hautes Terres", 0), ("s/HT/S01E02.mkv", "S01E02", "Séries", "Hautes Terres", 0),
                                                      ("p/Noel.mp4", "Noël", "Vidéos perso", "", 0), ("m/01.flac", "Piste", "Musique", "", 0)):
        biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, affiche, vignette) VALUES (?, ?, '', ?, 'video', 0, ?, ?, 'locale.jpg')",
                            (chemin, titre, rayon, serie_nom, affiche))
    attente = biblio.sans_fiche(time.time() - fiches.RAFRAICHIR_APRES_S)
    controler("à chercher : les deux films et une seule fois la série", sorted(c for c, *_ in attente) == ["f/Alien.mkv", "f/Amelie.mkv", "serie:Hautes Terres"])
    controler("jamais les vidéos perso ni la musique", not any("Noel" in c or "flac" in c for c, *_ in attente))
    fiche = {"etat": fiches.TROUVEE, "identifiant": 348, "resume": "Dans l'espace.", "genres": "Horreur", "affiche": "en_ligne.jpg"}
    biblio.noter_fiche("f/Alien.mkv", fiche)
    biblio.noter_fiche("f/Amelie.mkv", dict(fiche, identifiant=194))
    biblio.noter_fiche("serie:Hautes Terres", {"etat": fiches.TROUVEE, "identifiant": 7, "resume": "Des montagnes.", "genres": "Drame"})

    def ligne(chemin):
        return biblio.base.execute("SELECT * FROM medias WHERE chemin = ?", (chemin,)).fetchone()

    controler("le film reçoit résumé, genres et jaquette en ligne", (ligne("f/Alien.mkv")["resume"], ligne("f/Alien.mkv")["genres"], ligne("f/Alien.mkv")["vignette"]) == ("Dans l'espace.", "Horreur", "en_ligne.jpg"))
    controler("la jaquette posée par l'utilisateur n'est pas remplacée", ligne("f/Amelie.mkv")["vignette"] == "locale.jpg" and ligne("f/Amelie.mkv")["fiche_id"] == 194)
    controler("les deux épisodes de la série reçoivent la fiche", all(ligne(c)["genres"] == "Drame" for c in ("s/HT/S01E01.mkv", "s/HT/S01E02.mkv")))
    controler("plus rien à chercher ensuite", biblio.sans_fiche(time.time() - fiches.RAFRAICHIR_APRES_S) == [])
    controler("six mois plus tard, tout est à redemander", len(biblio.sans_fiche(time.time() + 1)) == 3)

    print("Fiche corrigée à la main")
    biblio.noter_fiche("f/Alien.mkv", {"etat": fiches.CHOISIE, "identifiant": 999, "resume": "Un autre.", "genres": "", "affiche": "autre.jpg"})
    controler("la fiche choisie remplace la jaquette", (ligne("f/Alien.mkv")["fiche_id"], ligne("f/Alien.mkv")["vignette"]) == (999, "autre.jpg"))
    redemande = [d for d in biblio.sans_fiche(time.time() + 1) if d[0] == "f/Alien.mkv"]
    controler("plus tard, elle se redemande par son identifiant, sans recherche", [d[4] for d in redemande] == [999])
    biblio.noter_fiche("f/Alien.mkv", {"etat": fiches.REFUSEE})
    controler("fiche refusée : plus de résumé ni de jaquette en ligne", (ligne("f/Alien.mkv")["resume"], ligne("f/Alien.mkv")["vignette"]) == ("", ""))
    controler("et plus jamais redemandée", not any(d[0] == "f/Alien.mkv" for d in biblio.sans_fiche(time.time() + 1)))
    biblio.noter_fiche("f/Amelie.mkv", {"etat": fiches.REFUSEE})
    controler("refuser ne touche pas la jaquette de l'utilisateur", ligne("f/Amelie.mkv")["vignette"] == "locale.jpg")
    controler("la page du titre reçoit résumé, genres et état", (biblio.fiche("s/HT/S01E01.mkv")["genres"], biblio.fiche("f/Alien.mkv")["ficheEtat"]) == ("Drame", fiches.REFUSEE))
    biblio.fermer()
    del appli
    shutil.rmtree(donnees, ignore_errors=True)

    print()
    print("Fiches en ligne : tout est conforme." if not echecs else f"Fiches en ligne : {len(echecs)} contrôle(s) en échec.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
