"""
Essai de l'onglet « Titres » du téléphone (audit designer 0.65, I13), sans serveur : partage.py seul.

Vérifie : la musique en albums (un par dossier, image tirée d'un morceau qui en a une), les morceaux d'un album dans
l'ordre des pistes, une saga de deux films ou plus en une ligne à sa place alphabétique, ses films dans l'ordre de
sortie avec leur rang, une saga d'un seul film laissée en titre ordinaire, un identifiant de saga illisible refusé,
et l'action « fin_programmes » acceptée par le serveur.

Lancement : python essais/test_titres_telephone.py
"""

import os
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
sys.path.insert(0, str(RACINE / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import partage, telecommande  # noqa: E402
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
        # Deux albums : le premier a une pochette sur sa piste 2 seulement, le second n'en a aucune.
        poser(base, "M:\\Aubrac\\Rue\\2.mp3", "Deux", "Musique", "audio", artiste="Claire Aubrac", album="Rue", piste=2, vignette="v2.jpg")
        poser(base, "M:\\Aubrac\\Rue\\1.mp3", "Un", "Musique", "audio", artiste="Claire Aubrac", album="Rue", piste=1)
        poser(base, "M:\\Docks\\a.mp3", "Tempo", "Musique", "audio", artiste="Quartette Vasseur", album="Docks", piste=1)
        # Une saga de trois films rangés à l'envers de leur sortie, une saga d'un seul film, un film seul.
        for numero, sortie in ((3, "2011-01-01"), (1, "2004-01-01"), (2, "2008-01-01")):
            poser(base, f"F:\\Marées {numero}.mkv", f"Les Marées de fer {numero}", "Films", saga_id=77, saga="Les Marées de fer", sortie=sortie)
        poser(base, "F:\\Seul.mkv", "Brume", "Films", saga_id=88, saga="Brume", sortie="2001-01-01")
        poser(base, "F:\\Zéphyr.mkv", "Zéphyr", "Films")
        base.commit()

        musique = partage.contenu_du_rayon(base, "Musique")
        albums = musique.get("albums", [])
        verifier([a["titre"] for a in albums] == ["Rue", "Docks"], f"un album par dossier, rangés par artiste : {[a['titre'] for a in albums]}")
        verifier(albums[0]["precision"] == "Claire Aubrac · 2 morceaux", f"artiste et nombre : {albums[0]['precision']}")
        verifier(albums[0]["image"] and albums[0]["cle"] == partage.cle_de("M:\\Aubrac\\Rue\\2.mp3"), "l'image vient du morceau qui en a une")
        verifier(not albums[1]["image"] and albums[1]["cle"] == "", "album sans pochette : la page dessine une mini-mire")
        pistes = partage.morceaux_de_l_album(base, "M:\\Aubrac\\Rue")
        verifier([p["titre"] for p in pistes] == ["Un", "Deux"], f"morceaux dans l'ordre des pistes : {[p['titre'] for p in pistes]}")

        films = partage.contenu_du_rayon(base, "Films").get("titres", [])
        verifier([f["titre"] for f in films] == ["Brume", "Les Marées de fer", "Zéphyr"], f"saga à sa place alphabétique : {[f['titre'] for f in films]}")
        saga = films[1]
        verifier(saga.get("saga") == "77" and saga["precision"] == "Saga · 3 films", f"la saga tient en une ligne : {saga}")
        verifier("saga" not in films[0], "une saga d'un seul film reste un titre ordinaire")
        de_la_saga = partage.films_de_la_saga(base, "77")
        verifier([f["titre"] for f in de_la_saga] == ["Les Marées de fer 1", "Les Marées de fer 2", "Les Marées de fer 3"], "films dans l'ordre de sortie")
        verifier(de_la_saga[1]["precision"].startswith("2 sur 3"), f"chaque film dit son rang : {de_la_saga[1]['precision']}")
        verifier(partage.films_de_la_saga(base, "77 OR 1=1") == [], "identifiant de saga illisible : rien")
        verifier("series" in partage.contenu_du_rayon(base, "Séries"), "le rayon Séries garde ses séries")

        # Familles : les onglets du poste, sans « À ranger ». Une saga ne réunit que ses films de l'onglet ouvert.
        poser(base, "F:\\Marées 4.mkv", "Les Marées de fer 4", "Films", saga_id=77, saga="Les Marées de fer", sortie="2014-01-01", genres="Animation")
        for serie, langue, genres in (("Quai Sud", "fr", "Drame"), ("Le Thé", "ko", "Drame"), ("Pépin", "fr", "Animation")):
            for n in (1, 2):
                poser(base, f"S:\\{serie}\\{n}.mkv", f"S01E0{n}", "Séries", serie=serie, saison=1, episode=n, langue=langue, genres=genres)
        poser(base, "S:\\Divers\\x.mkv", "x", "Séries")
        base.commit()

        def demande(texte: str) -> tuple:
            recu = partage.rayon_demande(base, texte)
            return recu["famille"], [(o["cle"], o["nombre"]) for o in recu["familles"]], [l.get("nom") or (l["titre"], l["precision"]) for l in recu.get("series", recu.get("titres"))]

        des_series, des_films = [("courant", 1), ("animation", 1), ("drama", 1), ("tout", 3)], [("courant", 5), ("animation", 1), ("tout", 6)]
        verifier(demande("Séries\n") == ("courant", des_series, ["Quai Sud"]), f"première famille d'office : {demande('Séries' + chr(10))}")
        verifier(demande("Séries\ndrama") == ("drama", des_series, ["Le Thé"]), "la famille demandée")
        verifier(demande("Séries\ntout")[2] == ["Le Thé", "Pépin", "Quai Sud"], "« Tout »")
        verifier(demande("Séries\nranger' OR 1=1")[0] == "courant", "famille inconnue : la première")
        verifier(demande("Films\n")[1] == des_films and ("Les Marées de fer", "Saga · 3 films") in demande("Films\n")[2], f"la saga compte ses films de l'onglet : {demande('Films' + chr(10))}")
        verifier([t for t, _ in demande("Films\nanimation")[2]] == ["Les Marées de fer 4"], "seul de sa saga dans cet onglet : un film ordinaire")
        verifier(("Les Marées de fer", "Saga · 4 films") in demande("Films\ntout")[2], "« Tout » réunit la saga entière")
        verifier("familles" not in partage.rayon_demande(base, "Films") and len(partage.rayon_demande(base, "Séries")["series"]) == 3, "une page ouverte avant cette version reçoit tout le rayon")
        verifier(partage.rayon_demande(base, "Musique\n")["familles"] == [], "la musique n'a pas d'onglets")
        verifier("fin_programmes" in telecommande.AUTRES_ACTIONS and "finProgrammes" in telecommande.ETAT_VIDE,
                 "la touche « Fin des programmes » passe par le serveur et l'état la publie")
        base.close()


if __name__ == "__main__":
    main()
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout est conforme.")
    sys.stdout.flush()
    os._exit(1 if echecs else 0)
