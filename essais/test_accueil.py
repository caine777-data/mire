"""
Essai de l'accueil, des index et de la sauvegarde automatique, sans interface.

Vérifie que « Reprendre » propose l'épisode qui suit celui qu'on vient de finir,
que « Ajoutés récemment » réunit une saison arrivée d'un coup en une carte,
que les index sont posés et servent, et que la sauvegarde du jour se fait une
seule fois, se relit et s'efface au-delà de cinq.

Lancement : python essais/test_accueil.py
"""

import os
import sqlite3
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
sys.path.insert(0, str(RACINE / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import sauvegarde, sources  # noqa: E402
from mire.reglages import VOLUME_D_USINE, Reglages  # noqa: E402
from mire import accueil  # noqa: E402
from mire.bibliotheque import PREFIXE_SERIE, RECENTS_MAX, Bibliotheque  # noqa: E402

JOUR_S = 24 * 3600


def poser(base, chemin, rayon, serie="", saison=0, episode=0, ajoute=0.0, position=0.0, vu=0, lu_le=0.0):
    """Range un titre dans la base, comme le ferait un parcours, sans toucher au disque."""
    base.execute(
        "INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, position, vu, ajoute, lu_le, sonde, serie, saison, episode) "
        "VALUES (?, ?, ?, ?, 'video', 3000, ?, ?, ?, ?, 1, ?, ?, ?)",
        (chemin, Path(chemin).stem, serie, rayon, position, vu, ajoute, lu_le, serie, saison, episode))


def chemins(modele):
    return modele.chemins()


def main() -> int:
    appli = QCoreApplication.instance() or QCoreApplication(sys.argv)
    maintenant = time.time()
    with tempfile.TemporaryDirectory() as dossier:
        donnees = Path(dossier)
        biblio = Bibliotheque(donnees)
        base = biblio.base

        # --- Reprendre : l'épisode suivant ---
        for numero in range(1, 5):
            poser(base, f"S:\\Dallas\\S01E0{numero}.mkv", "Séries", "Dallas", 1, numero, ajoute=maintenant - 90 * JOUR_S)
        base.execute("UPDATE medias SET vu = 1, lu_le = ? WHERE chemin LIKE '%E01.mkv'", (maintenant - 300,))
        base.execute("UPDATE medias SET vu = 1, lu_le = ? WHERE chemin LIKE '%E02.mkv'", (maintenant - 200,))
        poser(base, "F:\\Film commencé.mkv", "Films", ajoute=maintenant - 80 * JOUR_S, position=600, lu_le=maintenant - 100)
        base.commit()
        biblio.relire_tout()
        assert chemins(biblio.modele_reprendre) == ["F:\\Film commencé.mkv", "S:\\Dallas\\S01E03.mkv"], chemins(biblio.modele_reprendre)
        assert biblio.episodeSuivant("S:\\Dallas\\S01E04.mkv") == "", "le dernier épisode n'a pas de suivant"
        assert biblio.episodeSuivant("F:\\Film commencé.mkv") == "", "un film n'a pas d'épisode suivant"

        # Un épisode commencé puis laissé : il est dans la rangée une seule fois, comme titre commencé.
        biblio.noterPosition("S:\\Dallas\\S01E03.mkv", 900.0, 3000.0)
        assert chemins(biblio.modele_reprendre).count("S:\\Dallas\\S01E03.mkv") == 1
        assert chemins(biblio.modele_reprendre)[0] == "S:\\Dallas\\S01E03.mkv"
        # Fini : la rangée passe au suivant ; après le dernier, la série quitte la rangée.
        biblio.noterPosition("S:\\Dallas\\S01E03.mkv", 2990.0, 3000.0)
        assert chemins(biblio.modele_reprendre)[0] == "S:\\Dallas\\S01E04.mkv", chemins(biblio.modele_reprendre)
        # À peine essayé, l'épisode suivant reste proposé ; une série dont rien n'est vu n'entre pas pour si peu.
        poser(base, "S:\\Neuve\\S01E01.mkv", "Séries", "Neuve", 1, 1, ajoute=maintenant - 90 * JOUR_S, position=12, lu_le=maintenant - 50)
        biblio.noterPosition("S:\\Dallas\\S01E04.mkv", 12.0, 3000.0)
        biblio.relire_tout()
        assert chemins(biblio.modele_reprendre) == ["S:\\Dallas\\S01E04.mkv", "F:\\Film commencé.mkv"], chemins(biblio.modele_reprendre)
        base.execute("DELETE FROM medias WHERE serie = 'Neuve'")
        biblio.noterPosition("S:\\Dallas\\S01E04.mkv", 2990.0, 3000.0)
        assert chemins(biblio.modele_reprendre) == ["F:\\Film commencé.mkv"], chemins(biblio.modele_reprendre)

        # La position est notée toutes les cinq secondes : revoir un titre déjà vu ne doit pas relire l'accueil à chaque fois.
        relectures = []
        lire_accueil = accueil.charger_accueil
        accueil.charger_accueil = lambda b: (relectures.append(1), lire_accueil(b))
        for position in range(100, 140, 5):
            biblio.noterPosition("S:\\Dallas\\S01E02.mkv", float(position), 3000.0)
        assert len(relectures) == 1, f"titre déjà vu : {len(relectures)} relectures de l'accueil pour 8 notes"
        for position in (2960.0, 2965.0, 2970.0):
            biblio.noterPosition("S:\\Dallas\\S01E02.mkv", position, 3000.0)
        assert len(relectures) == 2, f"fin d'un titre déjà vu : {len(relectures) - 1} relectures pour 3 notes"
        accueil.charger_accueil = lire_accueil
        base.execute("UPDATE medias SET lu_le = ? WHERE chemin LIKE '%Dallas%E02.mkv'", (maintenant - 200,))
        biblio.relire_tout()

        # --- Ajoutés récemment : une saison d'un coup, une seule carte ---
        for numero in range(1, 9):
            poser(base, f"S:\\Maigret\\S02E0{numero}.mkv", "Séries", "Maigret", 2, numero, ajoute=maintenant - 3600 + numero)
        poser(base, "S:\\Maigret\\S01E01.mkv", "Séries", "Maigret", 1, 1, ajoute=maintenant - 200 * JOUR_S)
        poser(base, "S:\\Columbo\\S01E01.mkv", "Séries", "Columbo", 1, 1, ajoute=maintenant - 1800)
        poser(base, "F:\\Film neuf.mkv", "Films", ajoute=maintenant - 60)
        base.commit()
        biblio.relire_tout()
        recents = chemins(biblio.modele_recents)
        assert recents[:3] == ["F:\\Film neuf.mkv", "S:\\Columbo\\S01E01.mkv", PREFIXE_SERIE + "Maigret"], recents[:3]
        assert not any("Maigret\\S0" in chemin for chemin in recents), "les épisodes réunis ne reparaissent pas un par un"
        carte = biblio.modele_recents._lignes[2]
        assert carte["sousTitre"] == "8 nouveaux épisodes", carte["sousTitre"]
        # --- Une rangée par rayon : les films pas encore vus, et une carte par série ---
        # Sans doublon avec « Ajoutés récemment » (audit designer 0.61, I4) : ici tout y est déjà, les rangées sont vides.
        assert chemins(biblio.modele_films) == [] and chemins(biblio.modele_series) == [], (chemins(biblio.modele_films), chemins(biblio.modele_series))
        # Une bibliothèque plus fournie : la rangée Films montre ce que « Ajoutés récemment » n'a pas pu prendre.
        for numero in range(RECENTS_MAX + 3):
            poser(base, f"F:\\Ancien {numero:02d}.mkv", "Films", ajoute=maintenant - (300 + numero) * JOUR_S)
        poser(base, "F:\\Ancien vu.mkv", "Films", ajoute=maintenant - 400 * JOUR_S)
        base.execute("UPDATE medias SET vu = 1 WHERE chemin = 'F:\\Ancien vu.mkv'")
        base.commit()
        biblio.relire_tout()
        recents, films = chemins(biblio.modele_recents), chemins(biblio.modele_films)
        assert films and not set(films) & set(recents), (recents, films)
        assert "F:\\Ancien vu.mkv" not in films, "un film déjà vu n'est pas proposé sur l'accueil"
        series = chemins(biblio.modele_series)
        assert len(series) == len(set(series)) and not set(series) & set(recents), series

        # --- Ajoutés récemment : un disque copié tient en une carte, un morceau seul reste un morceau, les radios n'y sont pas ---
        def morceau(chemin, numero, vignette="", genre="audio"):
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde, artiste, album, piste, vignette) "
                         "VALUES (?, ?, '', 'Musique', ?, 200, ?, 3, 'Trio Lambert', 'Écluses', ?, ?)",
                         (chemin, Path(chemin).stem, genre, maintenant - 30 + numero, numero, vignette))
        for numero in range(1, 10):
            morceau(f"M:/Trio Lambert\\Écluses\\{numero:02d}.flac", numero)
        morceau("M:/Trio Lambert\\Écluses\\Bonus\\10.flac", 10)
        morceau("http://radio.exemple/flux", 20, genre="radio")
        base.commit()
        biblio.relire_tout()
        recents = chemins(biblio.modele_recents)
        assert recents[:3] == ["M:/Trio Lambert\\Écluses\\Bonus\\10.flac", "album:M:\\Trio Lambert\\Écluses", "F:\\Film neuf.mkv"], recents[:3]
        carte = biblio.modele_recents._lignes[1]
        assert (carte["titre"], carte["sousTitre"], carte["genre"]) == ("Écluses", "Trio Lambert", "album"), carte
        # La pochette trouvée par la sonde après coup arrive sur la carte de l'album.
        base.execute("UPDATE medias SET vignette = 'M:/pochette.jpg' WHERE chemin LIKE '%Écluses%03.flac'")
        biblio._rafraichir_media("M:/Trio Lambert\\Écluses\\03.flac")
        assert biblio.modele_recents._lignes[1]["vignette"].endswith("pochette.jpg"), biblio.modele_recents._lignes[1]

        # --- Index : posés, et suivis par les requêtes qu'ils visent ---
        noms = {ligne["name"] for ligne in base.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
        for attendu in ("medias_par_rayon", "medias_par_serie", "medias_par_ajout", "elements_par_playlist", "extraits_par_chemin"):
            assert attendu in noms, attendu
        condition, valeurs = sources.titres_de(base, "S:\\Dallas")
        plan = " ".join(ligne["detail"] for ligne in base.execute(f"EXPLAIN QUERY PLAN SELECT COUNT(*) FROM medias WHERE {condition}", valeurs))
        assert "SEARCH" in plan and "SCAN" not in plan, plan
        plan = " ".join(ligne["detail"] for ligne in base.execute(
            "EXPLAIN QUERY PLAN SELECT chemin FROM medias WHERE serie = ? COLLATE NOCASE ORDER BY saison, episode", ("Dallas",)))
        assert "medias_par_serie" in plan, plan

        # Les sources se comptent par intervalle : un dossier voisin au nom plus long n'est pas compté deux fois de travers.
        base.execute("INSERT INTO dossiers VALUES ('S:\\Dallas\\', 'Séries')")
        base.commit()
        assert [d["nombre"] for d in biblio.dossiers()] == [4], biblio.dossiers()
        biblio.retirerDossier("S:\\Dallas\\")
        assert base.execute("SELECT COUNT(*) FROM medias WHERE serie = 'Dallas'").fetchone()[0] == 0
        assert base.execute("SELECT COUNT(*) FROM medias WHERE serie = 'Maigret'").fetchone()[0] == 9

        # --- Sauvegarde automatique ---
        rangement = donnees / sauvegarde.DOSSIER
        assert sauvegarde.liste(rangement) == [], "une base neuve n'a rien à sauvegarder au premier lancement"
        aujourdhui = date.today()
        assert sauvegarde.faire(base, rangement, aujourdhui) is not None
        assert sauvegarde.faire(base, rangement, aujourdhui) is None, "une seule sauvegarde par jour"
        for recul in range(1, 8):
            sauvegarde.faire(base, rangement, aujourdhui - timedelta(days=recul))
        gardees = sauvegarde.liste(rangement)
        # Les plus récentes, plus au besoin la dernière d'une semaine ou d'un mois d'avant.
        attendues = sauvegarde.jours_a_garder([aujourdhui - timedelta(days=recul) for recul in range(8)])
        assert {s["jour"] for s in gardees} == attendues and len(gardees) >= sauvegarde.A_GARDER, gardees
        nombre_garde = len(gardees)
        # Un an de lancements quotidiens : cinq récentes, une par semaine et une par mois, jamais plus.
        annee = [date(2026, 12, 14) - timedelta(days=recul) for recul in range(365)]
        retenues = sorted(sauvegarde.jours_a_garder(annee), reverse=True)
        assert retenues[:5] == annee[:5], retenues
        assert date(2026, 12, 6) in retenues, "le dimanche de la semaine d'avant"
        assert date(2026, 11, 30) in retenues and date(2026, 10, 31) in retenues, "le dernier jour des deux mois d'avant"
        assert len(retenues) <= sauvegarde.A_GARDER + sauvegarde.SEMAINES_GARDEES + sauvegarde.MOIS_GARDES, retenues
        # Une base abîmée : sa copie est mise de côté, et aucune bonne sauvegarde ne lui cède la place.
        abimee = donnees / "abimee.sqlite"
        abimee.write_bytes(b"SQLite format 3\x00" + bytes(4096))
        try:
            fausse = sqlite3.connect(abimee)
            sauvegarde.faire(fausse, rangement, aujourdhui + timedelta(days=1))
            raise AssertionError("une copie abîmée a été gardée")
        except sqlite3.Error:
            fausse.close()
        assert len(sauvegarde.liste(rangement)) == nombre_garde, "la copie abîmée ne compte pas"
        # Plus sournois : la base s'ouvre et se copie sans une plainte, seule une page du milieu est détruite.
        # Le contrôle de la copie est alors le seul à le voir (la base ci-dessus, elle, ne se laisse même pas copier).
        saine = sauvegarde.faire(base, donnees / "a_part", aujourdhui)
        contenu = bytearray(saine.read_bytes())
        page = int.from_bytes(contenu[16:18], "big") or 65536
        milieu = len(contenu) // page // 2 * page
        contenu[milieu:milieu + page] = b"\xa5" * page
        saine.write_bytes(contenu)
        fausse = sqlite3.connect(saine)
        try:
            sauvegarde.faire(fausse, rangement, aujourdhui + timedelta(days=1))
            raise AssertionError("une copie dont une page est détruite a été gardée")
        except sauvegarde.CopieAbimee:
            pass
        finally:
            fausse.close()
        assert sauvegarde.liste(rangement) == gardees, "la copie détruite n'est ni proposée, ni mise à la place d'une bonne"
        assert (rangement / sauvegarde.NOM_COPIE_ABIMEE).is_file(), "la copie détruite est mise de côté"
        assert gardees[0]["jour"] == aujourdhui, "la plus récente d'abord"
        (rangement / "mire-brouillon.sqlite").write_text("pas une sauvegarde")
        assert len(sauvegarde.liste(rangement)) == nombre_garde, "un fichier sans date n'est pas pris"

        # Revenir à une sauvegarde : ce qui a été fait depuis disparaît, la base reste utilisable.
        proposees = biblio.sauvegardesAuto()
        assert proposees[0]["jour"] == sauvegarde.jour_en_clair(aujourdhui), proposees[0]
        base.execute("DELETE FROM medias")
        base.commit()
        assert biblio.revenirASauvegarde("C:\\ailleurs\\mire.sqlite") == "Cette sauvegarde n'existe plus."
        assert biblio.revenirASauvegarde(proposees[0]["fichier"]) == "Sauvegarde restaurée."
        assert base.execute("SELECT COUNT(*) FROM medias WHERE serie = 'Maigret'").fetchone()[0] == 9
        biblio.fermer()

        # Au lancement suivant, la base existe : la sauvegarde du jour est déjà là, rien n'est refait ni perdu.
        biblio = Bibliotheque(donnees)
        assert len(sauvegarde.liste(rangement)) == nombre_garde
        biblio.fermer()
        # --- Volume par sortie audio et file de la dernière séance, gardés d'un lancement à l'autre ---
        reglages = Reglages(donnees / "reglages.json", lambda chemin: "Films")
        assert reglages.volumeSon("casque") == VOLUME_D_USINE
        assert reglages.valeur("enchainer") == "proposer", "en fin d'épisode, le suivant est proposé d'origine"
        reglages.reglerVolumeSon("casque", 40)
        reglages.vider()      # le volume s'écrit avec un temps de retard, sauf à la fermeture
        reglages.noterSeance(["F:\\a.mkv", "F:\\b.mkv"], True)
        relus = Reglages(donnees / "reglages.json", lambda chemin: "Films")
        assert relus.volumeSon("casque") == 40 and relus.volumeSon("barre de son") == VOLUME_D_USINE
        assert relus.seance() == {"a_suivre": ["F:\\a.mkv", "F:\\b.mkv"], "soiree": True}, relus.seance()
        relus.oublierSeance()
        assert Reglages(donnees / "reglages.json", lambda chemin: "Films").seance() == {}
    appli.processEvents()
    print("tout est conforme")
    return 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    # Sortie directe, comme l'appli : le fil des sondes tourne encore, et l'arrêt ordinaire de Python le faisait parfois
    # tomber en pleine écriture, après que tous les contrôles avaient réussi.
    os._exit(code)
