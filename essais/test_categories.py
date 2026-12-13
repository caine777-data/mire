"""
Essai des catégories personnelles, de l'ordre de la colonne de gauche et des filtres d'un rayon.

Lancement : python test_categories.py   (code de sortie 1 si un contrôle échoue)
"""

import sys
import tempfile
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import categories  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

# (titre, rayon, genres, année, vu) : de quoi distinguer chaque filtre.
TITRES = [("Alpha", "Films", "Action, Drame", 1994, 0), ("Beta", "Films", "Drame", 2012, 1),
          ("Gamma", "Films", "Science-Fiction", 2019, 0), ("Delta", "Documentaires", "Documentaire", 2021, 0)]


def essai_des_voisins() -> None:
    """Les catégories vues d'ailleurs : la page du téléphone, les chaînes, le filtre par année des séries."""
    from mire import categories, chaines, partage
    from mire.telecommande import resultats_pour_telephone

    with tempfile.TemporaryDirectory() as dossier:
        biblio = Bibliotheque(Path(dossier))
        base = biblio.base
        assert biblio.creerCategorie("Documentaires") == ""
        base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde, annee) "
                     "VALUES ('D:\\Docs\\Abysses.mkv', 'Abysses', '2019', 'Documentaires', 'video', 5400, 1, 1, 2019)")
        # Une chaîne n'émet qu'avec six titres au moins (chaines.TITRES_MIN) : cinq films s'ajoutent au documentaire.
        for numero in range(1, 6):
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde) "
                         "VALUES (?, ?, '1952', 'Films', 'video', 5400, 1, 1)", (f"D:\\Films\\Film {numero}.mkv", f"Film {numero}"))
        for serie, numero in (("Dallas", 1), ("Dallas", 2), ("Lupin", 1)):
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde, serie, saison, episode) "
                         "VALUES (?, ?, ?, 'Séries', 'video', 2700, 1, 1, ?, 1, ?)", (f"S:\\{serie}\\E{numero}.mkv", f"E{numero}", serie, serie, numero))
        base.commit()

        # Le téléphone : la catégorie est un rayon comme un autre, à sa place, avec l'encre qu'elle a reprise.
        encre = categories.encres(base)["Documentaires"]
        assert encre in categories.NOMS_ENCRES and encre != "gris", encre
        rayons = partage.rayons(base)
        assert [r["nom"] for r in rayons] == ["Films", "Séries", "Documentaires"], rayons
        assert rayons[2]["encre"] == encre
        assert partage.titres_du_rayon(base, "Documentaires")[0]["encre"] == encre
        assert resultats_pour_telephone(biblio, "Abysses")[0]["encre"] == encre
        # L'ordre du téléphone suit celui de la colonne.
        biblio.rangerRail(["accueil", "Documentaires", "Films", "Séries", "Vidéos perso", "Musique", "playlists", "recherche"])
        assert [r["nom"] for r in partage.rayons(base)] == ["Documentaires", "Films", "Séries"]

        # Les chaînes : un film de catégorie passe au Ciné du soir, au même titre qu'un film du rayon Films.
        medias = [dict(m, cle=m["chemin"]) for m in base.execute("SELECT * FROM presents")]
        cine = next(c for c in chaines.composer(medias, [], date(2026, 12, 14)) if c.numero == chaines.NUMERO_CINE)
        assert {e.titre for e in cine.emissions} == {"Abysses"} | {f"Film {n}" for n in range(1, 6)}, [e.titre for e in cine.emissions]

        # Séries par année : la fiche en ligne donne l'année, répétée sur les épisodes ; le filtre s'en sert.
        biblio.noter_fiche("serie:Dallas", {"etat": 1, "identifiant": 7, "annee": 1978, "genres": "Drame"})
        biblio.noter_fiche("serie:Lupin", {"etat": 1, "identifiant": 8, "annee": 2021, "genres": "Crime"})
        biblio.montrerRayon("Séries")
        assert biblio.filtresPossibles("Séries")["decennies"] == [2020, 1970], biblio.filtresPossibles("Séries")
        biblio.filtrer("", 1970, False)
        assert [c.split(":")[1] for c in biblio.modele_rayon.chemins()] == ["Dallas"], biblio.modele_rayon.chemins()
        # Une fiche sans année ne l'efface pas.
        biblio.noter_fiche("serie:Dallas", {"etat": 1, "identifiant": 7, "genres": "Drame"})
        assert base.execute("SELECT DISTINCT annee FROM medias WHERE serie = 'Dallas'").fetchall()[0][0] == 1978
        biblio.fermer()


def main() -> int:
    echecs = []

    def verifier(nom: str, obtenu, attendu) -> None:
        if obtenu != attendu:
            echecs.append(f"{nom} : obtenu {obtenu!r}, attendu {attendu!r}")

    def refus(action) -> bool:
        try:
            action()
        except categories.ErreurCategorie:
            return True
        return False

    application = QCoreApplication.instance() or QCoreApplication(sys.argv)
    with tempfile.TemporaryDirectory() as racine:
        biblio = Bibliotheque(Path(racine) / "donnees")
        base = biblio._base

        # --- Création et noms refusés ---
        verifier("création, espaces resserrés", categories.creer(base, "  Documentaires   nature "), "Documentaires nature")
        categories.renommer(base, "Documentaires nature", "Documentaires")
        verifier("nom vide refusé", refus(lambda: categories.creer(base, "   ")), True)
        verifier("nom d'un rayon refusé", refus(lambda: categories.creer(base, "films")), True)
        verifier("doublon refusé, casse ignorée", refus(lambda: categories.creer(base, "documentaires")), True)
        verifier("nom réservé refusé", refus(lambda: categories.creer(base, "Réglages")), True)
        verifier("nom trop long refusé", refus(lambda: categories.creer(base, "x" * (categories.LONGUEUR_MAX + 1))), True)
        verifier("refus dit à l'interface", biblio.creerCategorie("Films") != "", True)
        verifier("création par l'interface", biblio.creerCategorie("Concerts"), "")
        encres = [c["encre"] for c in categories.liste(base)]
        verifier("deux catégories, deux encres", len(set(encres)), 2)
        verifier("jamais le gris de l'accueil", 0 in encres, False)

        # --- Ordre de la colonne ---
        verifier("ordre d'origine", categories.ordre(base),
                 ["accueil", "Films", "Séries", "Vidéos perso", "Musique", "Documentaires", "Concerts", "playlists", "recherche"])
        biblio.rangerRail(["Concerts", "accueil", "Films", "Séries", "Vidéos perso", "Musique", "Documentaires", "playlists", "recherche"])
        verifier("ordre posé", biblio.ordreRail()[0], "Concerts")
        categories.creer(base, "Enfants")
        verifier("une catégorie neuve se glisse avant Playlists", biblio.ordreRail()[-3:], ["Enfants", "playlists", "recherche"])
        categories.ranger(base, ["Films", "inconnue", "accueil"])
        verifier("clé inconnue ignorée, absentes rajoutées", sorted(categories.ordre(base)), sorted(
            ["accueil", "Films", "Séries", "Vidéos perso", "Musique", "Documentaires", "Concerts", "Enfants", "playlists", "recherche"]))
        verifier("l'ordre posé reste en tête", categories.ordre(base)[:2], ["Films", "accueil"])

        # --- Titres : filtres du rayon ---
        for titre, rayon, genres, annee, vu in TITRES:
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, genres, annee, vu) VALUES (?, ?, '', ?, 'video', ?, ?, ?, ?)",
                         (f"/essai/{titre}.mkv", titre, rayon, time.time(), genres, annee, vu))
        base.execute("INSERT INTO dossiers VALUES ('/essai/docs', 'Documentaires')")
        base.commit()

        def montres() -> list[str]:
            return [Path(c).stem for c in biblio.cheminsRayon()]

        biblio.montrerRayon("Films")
        verifier("rayon entier", montres(), ["Alpha", "Beta", "Gamma"])
        possibles = biblio.filtresPossibles("Films")
        verifier("genres proposés", possibles["genres"], ["Action", "Drame", "Science-Fiction"])
        verifier("décennies proposées, récentes d'abord", possibles["decennies"], [2010, 1990])
        biblio.filtrer("Drame", 0, False)
        verifier("par genre", montres(), ["Alpha", "Beta"])
        biblio.filtrer("Fiction", 0, False)
        verifier("un bout de genre ne suffit pas", montres(), [])
        biblio.filtrer("", 2010, False)
        verifier("par décennie", montres(), ["Beta", "Gamma"])
        biblio.filtrer("Drame", 0, True)
        verifier("genre et pas encore vus", montres(), ["Alpha"])
        biblio.montrerRayon("Documentaires")
        verifier("le filtre ne suit pas dans un autre rayon", montres(), ["Delta"])
        verifier("une catégorie reçoit des fiches de film", [c[0] for c in biblio.sans_fiche(time.time())].count("/essai/Delta.mkv"), 1)

        # --- Renommer et retirer ---
        verifier("renommage par l'interface", biblio.renommerCategorie("Documentaires", "Docs"), "")
        verifier("le titre suit", base.execute("SELECT rayon FROM medias WHERE titre = 'Delta'").fetchone()[0], "Docs")
        verifier("le dossier suit", base.execute("SELECT rayon FROM dossiers").fetchone()[0], "Docs")
        verifier("renommer vers un nom pris est refusé", biblio.renommerCategorie("Docs", "Concerts") != "", True)
        biblio.retirerCategorie("Docs")
        verifier("retirée", "Docs" in categories.noms(base), False)
        verifier("ses titres vont dans Films", base.execute("SELECT rayon FROM medias WHERE titre = 'Delta'").fetchone()[0], "Films")
        verifier("ses dossiers aussi", base.execute("SELECT rayon FROM dossiers").fetchone()[0], "Films")
        verifier("elle quitte la colonne", "Docs" in categories.ordre(base), False)
        biblio.fermer() if hasattr(biblio, "fermer") else base.close()
    del application

    essai_des_voisins()
    for echec in echecs:
        print("ECHEC", echec)
    print("tout est conforme" if not echecs else f"{len(echecs)} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
