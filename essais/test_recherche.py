"""
Essai de la recherche rangée par rayon (audit designer 0.65, I11), sans interface.

Vérifie : une rangée par rayon, la plus fournie d'abord, au format de son rayon ; la saga en tête de sa rangée puis
ses films dans l'ordre de sortie ; la série dont le nom répond en une carte ; l'album en tête de la rangée Musique ;
la coupe d'une rangée trop longue avec son total gardé ; la grille (cachée) qui suit le même ordre.

Lancement : python essais/test_recherche.py
"""

import os
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
sys.path.insert(0, str(RACINE / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import recherche  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

echecs: list[str] = []


def verifier(condition: bool, libelle: str) -> None:
    print(("ok    " if condition else "ÉCHEC ") + libelle)
    if not condition:
        echecs.append(libelle)


def poser(base, chemin, titre, rayon, genre="video", **colonnes) -> None:
    valeurs = {"chemin": chemin, "titre": titre, "sous_titre": colonnes.pop("sous_titre", ""), "rayon": rayon, "genre": genre,
               "duree": 3000, "sonde": 1, "ajoute": 1.0, **colonnes}
    base.execute(f"INSERT INTO medias ({', '.join(valeurs)}) VALUES ({', '.join('?' * len(valeurs))})", tuple(valeurs.values()))


def main() -> None:
    QCoreApplication.instance() or QCoreApplication(sys.argv)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        biblio = Bibliotheque(Path(dossier))
        base = biblio.base
        # Une saga de trois films, rangés à l'envers de leur sortie, et un film seul.
        for numero, sortie in ((3, "2011-01-01"), (1, "2004-01-01"), (2, "2008-01-01")):
            poser(base, f"F:\\Marées {numero}.mkv", f"Les Marées de fer {numero}", "Films", saga_id=77, saga="Les Marées de fer", sortie=sortie)
        poser(base, "F:\\Marcel.mkv", "Marcel et Jo", "Films")
        # Une série dont le nom répond, et un épisode d'une autre série dont le titre répond.
        for episode in (1, 2):
            poser(base, f"S:\\Mare\\E{episode}.mkv", f"Ép {episode}", "Séries", sous_titre="Mare noire", serie="Mare noire", saison=1, episode=episode)
        poser(base, "S:\\Autre\\E1.mkv", "La marelle", "Séries", sous_titre="Autre", serie="Autre", saison=1, episode=1)
        # Un album dont l'artiste répond (deux morceaux d'un même dossier), et une vidéo perso.
        for piste in (1, 2):
            poser(base, f"M:\\Aubrac\\Rue\\{piste}.mp3", f"Chanson {piste}", "Musique", "audio", artiste="Marie Aubrac", album="Rue",
                  sous_titre="Marie Aubrac · Rue", piste=piste)
        poser(base, "P:\\marche.mp4", "Le marché", "Vidéos perso")
        base.commit()

        biblio.chercher("mar")
        rangees = biblio.resultatsParRayon()
        verifier([r["rayon"] for r in rangees] == ["Films", "Séries", "Musique", "Vidéos perso"], f"rayons, plus fourni d'abord : {[r['rayon'] for r in rangees]}")
        formats = {r["rayon"]: r["format"] for r in rangees}
        verifier(formats == {"Films": "affiche", "Séries": "affiche", "Musique": "carre", "Vidéos perso": "paysage"}, "format de chaque rayon")
        films = [c["titre"] for c in rangees[0]["cartes"]]
        verifier(films[0] == "Les Marées de fer" and rangees[0]["cartes"][0]["genre"] == "saga", "la saga en tête de sa rangée")
        verifier(films[1:4] == ["Les Marées de fer 1", "Les Marées de fer 2", "Les Marées de fer 3"], f"ses films dans l'ordre de sortie : {films}")
        verifier(rangees[0]["cartes"][2]["sousTitre"] == "Saga · 2 sur 3", "chaque film dit sa place dans la saga")
        verifier(films[-1] == "Marcel et Jo", "puis les autres films")
        series = rangees[1]["cartes"]
        verifier([c["chemin"] for c in series] == ["serie:Mare noire", "S:\\Autre\\E1.mkv"], f"série en une carte, puis l'épisode trouvé : {[c['chemin'] for c in series]}")
        musique = rangees[2]["cartes"]
        verifier(musique[0]["chemin"].startswith("album:") and len(musique) == 1, f"l'album en tête, ses morceaux ne sont pas répétés : {[c['chemin'] for c in musique]}")
        grille = biblio.modele_rayon.chemins()
        verifier(grille == [c["chemin"] for r in rangees for c in r["cartes"]], "la grille suit l'ordre des rangées")
        verifier(biblio.cheminsRayon()[0] == "F:\\Marées 1.mkv", "lire à la suite ne prend que des titres")

        # Une rangée trop longue est coupée, son total reste dit.
        for numero in range(recherche.RANGEE_MAX + 15):
            poser(base, f"P:\\v{numero:03}.mp4", f"Vidéo marine {numero:03}", "Vidéos perso")
        base.commit()
        biblio.chercher("marine")
        rangees = biblio.resultatsParRayon()
        verifier(len(rangees[0]["cartes"]) == recherche.RANGEE_MAX and rangees[0]["detail"] == f"{recherche.RANGEE_MAX + 15} vidéos", "rangée coupée, total gardé")

        # Une lettre seule ne lance rien (décision de Cédric, 2026-12-18), ni dans la grille ni au téléphone ; deux suffisent.
        biblio.chercher(" m ")
        verifier(biblio.resultatsParRayon() == [] and biblio.modele_rayon.chemins() == [], "une lettre : page Recherche vide")
        verifier(biblio.trouver("m", 30) == [], "une lettre au téléphone : rien")
        biblio.chercher("ma")
        verifier(len(biblio.resultatsParRayon()) == 4 and biblio.trouver("ma", 30), "deux lettres : la recherche part")

        # Sans accents ni casse, dans les deux sens, sur le titre, le sous-titre, l'étiquette, la série et l'album.
        poser(base, "F:\\Goélands.mkv", "Les Goélands", "Films")
        poser(base, "F:\\Ecole.mkv", "L'ecole du port", "Films")
        poser(base, "F:\\Coeur.mkv", "Cœur à prendre", "Films")
        poser(base, "F:\\Decompose.mkv", "Le Pe\u0301riple", "Films")      # l'accent rangé à part, comme dans un nom de fichier de macOS
        poser(base, "F:\\Taux.mkv", "100% marin", "Films")
        poser(base, "F:\\Pluie.mkv", "Pluie", "Films")
        poser(base, "S:\\Éclipse\\E1.mkv", "Un", "Séries", sous_titre="Éclipse", serie="Éclipse", saison=1, episode=1)
        for piste in (1, 2):
            poser(base, f"M:\\Dvorak\\{piste}.mp3", f"Danse {piste}", "Musique", "audio", artiste="Dvořák", album="Danses",
                  sous_titre="Dvořák · Danses", piste=piste)
        base.commit()
        biblio.etiqueter(["F:\\Pluie.mkv"], "Été en Bretagne", True)
        for tape, attendu in (("goelands", "F:\\Goélands.mkv"), ("GOÉLANDS", "F:\\Goélands.mkv"), ("école", "F:\\Ecole.mkv"),
                              ("coeur a", "F:\\Coeur.mkv"), ("cœur", "F:\\Coeur.mkv"), ("periple", "F:\\Decompose.mkv"),
                              ("eclipse", "serie:Éclipse"), ("dvorak", "album:"), ("ete en b", "F:\\Pluie.mkv"), ("100%", "F:\\Taux.mkv")):
            biblio.chercher(tape)
            chemins = biblio.modele_rayon.chemins()
            verifier(len(chemins) == 1 and chemins[0].startswith(attendu), f"« {tape} » : {chemins}")
            verifier(len(biblio.trouver(tape, 30)) == (2 if tape == "dvorak" else 1), f"« {tape} » au téléphone")
        base.close()


if __name__ == "__main__":
    main()
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout est conforme.")
    sys.stdout.flush()
    os._exit(1 if echecs else 0)
