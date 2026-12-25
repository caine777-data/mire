"""
Schéma de la base de Mire : tables, colonnes ajoutées, vues, index et reprises de données.

Appliqué à l'ouverture et après une restauration (voir preparer_schema). Tout changement du schéma ou
des données prend le numéro de révision suivant : c'est lui qui empêche une Mire plus ancienne d'ouvrir
une base qu'elle ne comprend pas. La bibliothèque est passée en paramètre : pas d'import circulaire.
"""

import re
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from mire import categories, episodes, etiquettes, familles, profils, rangement, seances, series, versions, vus
from mire.constantes import FICHE_CHOISIE, FICHE_INTROUVABLE, FICHE_REFUSEE, FICHE_TROUVEE, RAYON_PERSO, RAYON_SERIES
from mire.dates import date_de_tournage

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

# Numéro de révision de la base (PRAGMA user_version) : il dit quelles reprises de données ont déjà été faites.
# 1 : les fiches de séries rangées avant que Mire ne garde leur année sont redemandées une fois (version 0.42.0).
# 2 : les vidéos perso restées sans date de tournage sont datées (0.44.6). Avant, cette reprise se déclenchait sur
#     l'absence de la colonne : une Mire tuée en cours de route ne la refaisait jamais.
# 3 : aucune reprise de données. Le numéro marque une base qui a reçu les colonnes et la table arrivées de la 0.52 à
#     la 0.61 (bonus, sagas, versions, constats, journal des lectures) : une Mire d'avant la 0.61.3 la refuse,
#     au lieu de l'ouvrir sans les comprendre.
# 4 : colonne « version_a_part » (0.61.6), aucune reprise de données.
# 5 : colonne « serie » du journal des lectures ; les séances déjà notées reçoivent la série de leur épisode.
# 6 : familles et rangement à la main (0.85.0) ; les fiches de séries sont redemandées une fois, pour leur langue d'origine.
# 7 : dates des corrections, pour les partager entre postes (0.88.0) ; celles d'avant reçoivent la plus ancienne date possible.
# Tout changement à venir du schéma ou des données doit prendre le numéro suivant : c'est aussi ce numéro qui
# empêche une Mire plus ancienne d'ouvrir une base qu'elle ne comprend pas.
REVISION_ANNEE_DES_SERIES = 1
REVISION_DATES_DES_VIDEOS_PERSO = 2
REVISION_SCHEMA_0_61 = 3
REVISION_VERSIONS_A_PART = 4
REVISION_SERIE_DES_SEANCES = 5
REVISION_FAMILLES = 6
REVISION_CORRECTIONS_DATEES = 7
REVISION_LANGUE_DES_FICHES = 8
REVISION_COURANTE = REVISION_LANGUE_DES_FICHES
DATE_INCONNUE = 1.0         # plus vieille que tout geste daté, sans être « jamais »
# Index posés au lancement, sur les bases existantes aussi. Les séries se comparent sans la casse : l'index aussi,
# sinon SQLite ne s'en sert pas. Les étiquettes n'en ont pas besoin : leur clé (chemin, nom) commence par le chemin.
INDEX = (
    "CREATE INDEX IF NOT EXISTS medias_par_rayon ON medias (rayon, serie COLLATE NOCASE, saison, episode)",
    "CREATE INDEX IF NOT EXISTS medias_par_serie ON medias (serie COLLATE NOCASE, saison, episode)",
    "CREATE INDEX IF NOT EXISTS medias_par_ajout ON medias (ajoute)",
    # Lus une fois par saga et une fois par série pour faire leurs cartes (films_de_saga, _image_de_serie) : sans eux,
    # chacune de ces lectures parcourait toute la table, et le rayon Films mettait 3,8 s à 90 000 titres (audit de
    # rapidité 0.65, B2). « serie » en respectant la casse : c'est ainsi que ces requêtes comparent (medias_par_serie, sans la casse, ne leur sert pas). Un index de plus ne gêne
    # pas une Mire plus ancienne : pas de numéro de révision.
    "CREATE INDEX IF NOT EXISTS medias_par_saga ON medias (saga_id)",
    "CREATE INDEX IF NOT EXISTS medias_par_nom_de_serie ON medias (serie)",
    # Lu à chaque fiche en ligne rangée (versions.reunir_versions, « fiche_id IN (...) ») : sans lui, chaque fiche d'une
    # rafale parcourait deux fois toute la table (165 ms la fiche à 90 000 titres, audit de rapidité 0.65, B5).
    "CREATE INDEX IF NOT EXISTS medias_par_fiche ON medias (fiche_id)",
    # Les rares titres qui sont ou ont une version (reunir_versions les relit à chaque lancement et à chaque fiche) :
    # index partiel, presque vide, que SQLite ne prend que pour cette condition écrite à l'identique. Sans lui, la
    # relecture parcourait toute la table pour n'en garder que quelques lignes (65 ms à 90 000 titres).
    "CREATE INDEX IF NOT EXISTS medias_en_versions ON medias (chemin) WHERE (version_de != '' OR versions > 0)",
    # Tailles partagées, pour repérer les fichiers en double (Bibliotheque.fichiersAVerifier) sans relire la table.
    # Partiel : SQLite ne le prend que pour cette condition, il ne détourne aucune autre requête.
    "CREATE INDEX IF NOT EXISTS medias_par_taille ON medias (taille, duree) WHERE taille > 0 AND duree > 0",
    # Le même fichier sous un autre chemin (suivi_fichiers.reporter_historique), cherché pour chaque fichier disparu : sans
    # lui, chaque recherche relisait la table (12 ms à 90 000 titres, 12 s pour mille fichiers effacés). Le précédent ne
    # sert pas ici, il demande une durée connue. Partiel : la requête doit porter « taille > 0 » écrit en clair.
    "CREATE INDEX IF NOT EXISTS medias_par_empreinte ON medias (taille) WHERE taille > 0",
    # Titres sans fiche (Bibliotheque.titresSansFiche, relu à chaque rafale de fiches) : peu nombreux, lus sans relire
    # la table. SQLite le prend même quand l'état arrive en paramètre (valeur liée lue à la préparation, vu avec SQLite 3.50).
    f"CREATE INDEX IF NOT EXISTS medias_sans_fiche ON medias (rayon) WHERE fiche_etat = {FICHE_INTROUVABLE}",
    # Les bonus d'un film (Bibliotheque.bonusDe, à l'ouverture de sa page) : partiel, la requête doit porter
    # « bonus_de != '' » pour que SQLite le prenne. Un index entier serait choisi pour la vue « presents »
    # (bonus_de = '', vrai pour presque toutes les lignes) et la ralentirait.
    "CREATE INDEX IF NOT EXISTS medias_bonus ON medias (bonus_de) WHERE bonus_de != ''",
    # Titres commencés (accueil.a_reprendre, relu à chaque changement de l'accueil) : une poignée de lignes, rangées par
    # dernière lecture. Partiel : la requête doit porter « vu = 0 AND position > 0 » écrit en clair pour que SQLite le
    # prenne. Sans lui, « Reprendre » parcourait toute la table (audit expert 0.75.1, I3).
    "CREATE INDEX IF NOT EXISTS medias_en_cours ON medias (lu_le DESC) WHERE vu = 0 AND position > 0",
    # Les morceaux d'un album : son dossier se compare barres unifiées (les chemins rangés mêlent « / » et « \\ »), ce que
    # la clé de la table ne sait pas faire. L'expression et « genre = 'audio' » doivent être écrites à l'identique dans
    # la requête (musique.morceaux_du_rayon, partage.morceaux_de_l_album).
    "CREATE INDEX IF NOT EXISTS medias_album_norm ON medias (rayon, replace(chemin, '/', '\\')) WHERE genre = 'audio'",
    "CREATE INDEX IF NOT EXISTS elements_par_playlist ON elements (playlist, rang)",
    "CREATE INDEX IF NOT EXISTS extraits_par_chemin ON extraits (chemin)",
)


class BaseTropRecente(Exception):
    """La base a été écrite par une Mire plus récente que celle-ci (retour à une ancienne version)."""


# « cle » : nom universel d'une playlist, le même sur tous les postes synchronisés.
# « regle » : vide pour une playlist manuelle, sinon la règle (JSON, voir regles.py) d'une playlist qui se compose seule.
COLONNES_PLAYLISTS = {"cle": "TEXT NOT NULL DEFAULT ''", "modifie": "REAL NOT NULL DEFAULT 0", "regle": "TEXT NOT NULL DEFAULT ''"}
# Colonnes ajoutées après la première version, posées aussi sur les bases existantes.
COLONNES_AJOUTEES = {
    "annee": "INTEGER NOT NULL DEFAULT 0", "serie": "TEXT NOT NULL DEFAULT ''", "saison": "INTEGER NOT NULL DEFAULT 0",
    "episode": "INTEGER NOT NULL DEFAULT 0", "affiche": "INTEGER NOT NULL DEFAULT 0",
    # Date du fichier (dernière modification) : pour une vidéo de caméra ou de téléphone, c'est le jour du tournage.
    "date_fichier": "REAL NOT NULL DEFAULT 0",
    # Date de tournage d'une vidéo perso et d'où elle vient (voir dates.py) : lue dans le fichier, dans son nom, ou date du fichier.
    "tournage": "REAL NOT NULL DEFAULT 0", "tournage_origine": "TEXT NOT NULL DEFAULT ''",
    # Fiche en ligne (voir fiches.py) : identifiant TMDB, état (0 à chercher, 1 trouvée, 2 introuvable), date de la réponse.
    "fiche_id": "INTEGER NOT NULL DEFAULT 0", "fiche_etat": "INTEGER NOT NULL DEFAULT 0", "fiche_le": "REAL NOT NULL DEFAULT 0",
    "resume": "TEXT NOT NULL DEFAULT ''", "genres": "TEXT NOT NULL DEFAULT ''",
    # Langue dans laquelle cette fiche a été demandée. Celles d'avant cette colonne l'ont toutes été en français.
    "fiche_langue": "TEXT NOT NULL DEFAULT 'fr'",
    # Titre donné par la fiche en ligne d'un film ; vide tant qu'il n'y a pas de fiche (ou qu'elle date d'avant cette colonne).
    "titre_fiche": "TEXT NOT NULL DEFAULT ''",
    # Jaquette en ligne de la série, répétée sur chacun de ses épisodes (leur propre vignette reste l'image de l'épisode).
    "affiche_serie": "TEXT NOT NULL DEFAULT ''",
    # Réalisateur du film, pour la chaîne Cycle (plusieurs noms séparés par « , »). NULL : pas encore demandé ;
    # vide : demandé, TMDB n'en donne pas. Cette différence évite de reposer la question à chaque lancement.
    "realisateur": "TEXT",
    # Bonus d'un film (voir bonus.py) : chemin du film qu'il accompagne ; vide pour un titre ordinaire.
    "bonus_de": "TEXT NOT NULL DEFAULT ''",
    # Taille du fichier : avec sa date, elle reconnaît un fichier déplacé ou renommé (0 : pas encore relevée).
    "taille": "INTEGER NOT NULL DEFAULT 0",
    # Instant où le fichier a été constaté manquant, dossier joignable (0 : présent). Le titre est alors masqué, pas effacé.
    "absent_depuis": "REAL NOT NULL DEFAULT 0",
    # Ce qu'un morceau dit de lui-même (voir morceaux.py) ; son genre va dans « genres », son année dans « annee ».
    "artiste": "TEXT NOT NULL DEFAULT ''", "album": "TEXT NOT NULL DEFAULT ''", "piste": "INTEGER NOT NULL DEFAULT 0",
    # Nombre de fois où le titre a été lu jusqu'au bout : c'est ce que comptent les stations maison (voir stations.py).
    "lectures": "INTEGER NOT NULL DEFAULT 0",
    # Saga du film (collection TMDB, voir sagas.py). NULL : pas encore demandée ; 0 : demandée, le film n'en a pas.
    "saga_id": "INTEGER", "saga": "TEXT NOT NULL DEFAULT ''",
    # Date de sortie du film (« 1979-05-25 », donnée par TMDB) : elle range les films d'une saga.
    "sortie": "TEXT NOT NULL DEFAULT ''",
    # Versions d'un film (voir sagas.py). « version_de » : chemin de la version principale, vide pour elle et pour un
    # film ordinaire. « version_choisie » : 1 sur celle que l'utilisateur a choisie. « versions » : sur la principale,
    # le nombre de versions (0 pour un film ordinaire). « version_a_part » : 1 sur un fichier que l'utilisateur a sorti
    # du groupe (« Ce n'est pas le même film ») ; il garde sa carte, même s'il partage la fiche d'un autre.
    "version_de": "TEXT NOT NULL DEFAULT ''", "version_choisie": "INTEGER NOT NULL DEFAULT 0", "versions": "INTEGER NOT NULL DEFAULT 0",
    "version_a_part": "INTEGER NOT NULL DEFAULT 0",
    # Ce qui cloche dans le fichier (voir constats.py). « constat » : NULL tant que la sonde ne l'a pas relevé, vide
    # quand il n'y a rien à dire. « coupe_a » : position où une lecture s'est arrêtée avant la fin annoncée.
    # « constats_ignores » : ceux que l'utilisateur a écartés, tant que le fichier garde sa taille.
    "constat": "TEXT", "coupe_a": "REAL NOT NULL DEFAULT 0", "constats_ignores": "TEXT NOT NULL DEFAULT ''",
    # Famille du titre (voir familles.py) : langue d'origine donnée par la fiche (« ko »), famille choisie à la main pour ce
    # titre, famille choisie pour son dossier (recopiée de la table regles_dossiers). Vides : Mire décide.
    "langue": "TEXT NOT NULL DEFAULT ''", "famille_choisie": "TEXT NOT NULL DEFAULT ''", "famille_dossier": "TEXT NOT NULL DEFAULT ''",
    # Ce que l'utilisateur a dit de ce fichier (voir rangement.py) : « film », « episode » ou « bonus ». Vide : le nom décide.
    # Rempli, plus aucune relecture du nom ne change le rayon, la série ou le bonus.
    "forme": "TEXT NOT NULL DEFAULT ''",
    # Quand l'utilisateur a dit cela du titre, de sa famille, de sa fiche (0 : jamais). Le geste le plus récent l'emporte
    # d'un poste à l'autre (voir rangement_partage.py).
    "forme_le": "REAL NOT NULL DEFAULT 0", "famille_le": "REAL NOT NULL DEFAULT 0", "fiche_choisie_le": "REAL NOT NULL DEFAULT 0",
}
# « lisibles » : les titres tels qu'on les montre. Un film qui a sa fiche en ligne porte le titre de la fiche
# (« 20 000 lieues sous les mers ») ; le titre lu dans le nom du fichier reste dans la table, sous « titre_fichier » ici.
# La liste des colonnes est écrite au lancement (voir refaire_vues) : la vue doit connaître celles ajoutées depuis.
# Un épisode dont le fichier ne donne pas de titre (« S01E02 ») se montre « Saison 1 · Épisode 2 » : le code
# technique ne fait pas un titre (audit designer 0.61, I5). La table garde « S01E02 » : le suivi des renommages s'en sert.
VUE_LISIBLES = ("CREATE VIEW lisibles AS SELECT {colonnes}, CASE WHEN titre_fiche != '' THEN titre_fiche "
                "WHEN episode > 0 AND titre = printf('S%02dE%02d', saison, episode) "
                "THEN {titre_d_episode} ELSE titre END AS titre, "
                "titre AS titre_fichier, "
                # Un film en plusieurs versions le dit sous son titre, partout où sa carte se montre.
                "CASE WHEN versions > 1 THEN sous_titre || ' · ' || {mention} ELSE sous_titre END AS sous_titre FROM medias")
# Colonnes que la vue « lisibles » réécrit : elles ne sont pas reprises telles quelles de la table.
COLONNES_REECRITES = ("titre", "sous_titre")
# Sans les bonus : ils se montrent sur la page de leur film, nulle part ailleurs. Sans les versions non retenues
# d'un film non plus : une seule carte par film, les autres se choisissent sur sa page.
VUE_PRESENTS = "CREATE VIEW presents AS SELECT * FROM lisibles WHERE absent_depuis = 0 AND bonus_de = '' AND version_de = ''"

SCHEMA = """
CREATE TABLE IF NOT EXISTS dossiers (chemin TEXT PRIMARY KEY, rayon TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS medias (
    chemin TEXT PRIMARY KEY, titre TEXT NOT NULL, sous_titre TEXT NOT NULL, rayon TEXT NOT NULL,
    genre TEXT NOT NULL, duree REAL NOT NULL DEFAULT 0, position REAL NOT NULL DEFAULT 0,
    vu INTEGER NOT NULL DEFAULT 0, ajoute REAL NOT NULL, lu_le REAL NOT NULL DEFAULT 0,
    vignette TEXT NOT NULL DEFAULT '', sonde INTEGER NOT NULL DEFAULT 0,
    annee INTEGER NOT NULL DEFAULT 0, serie TEXT NOT NULL DEFAULT '', saison INTEGER NOT NULL DEFAULT 0,
    episode INTEGER NOT NULL DEFAULT 0, affiche INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS playlists (id INTEGER PRIMARY KEY, nom TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS elements (playlist INTEGER NOT NULL, rang INTEGER NOT NULL, chemin TEXT NOT NULL);
-- Playlists supprimées, par leur nom universel : sans cette trace, la synchronisation les ferait revenir d'un autre poste.
CREATE TABLE IF NOT EXISTS playlists_retirees (cle TEXT PRIMARY KEY, date REAL NOT NULL);
CREATE TABLE IF NOT EXISTS generiques (
    serie TEXT NOT NULL COLLATE NOCASE, saison INTEGER NOT NULL, debut REAL NOT NULL, fin REAL NOT NULL,
    PRIMARY KEY (serie, saison));
CREATE TABLE IF NOT EXISTS ecoutes (
    chemin TEXT PRIMARY KEY, empreinte BLOB NOT NULL DEFAULT x'', debut REAL NOT NULL DEFAULT 0, fin REAL NOT NULL DEFAULT 0,
    origine TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS extraits (
    id INTEGER PRIMARY KEY, chemin TEXT NOT NULL, debut REAL NOT NULL, fin REAL NOT NULL, cree REAL NOT NULL);
"""


def preparer_schema(biblio: "Bibliotheque", ranger: bool = True) -> None:
    """Met la base ouverte au schéma de cette version : tables, colonnes, reprises de données, vues, index.

    Appelée à l'ouverture ET après une restauration : une sauvegarde faite par une version plus ancienne
    n'a pas toutes les tables (journal des lectures, étiquettes, profils), et ce qui suit en a besoin.
    Chaque ordre est sans effet sur une base déjà à jour.
    « ranger » à faux : le contenu sera rangé plus tard (voir ranger_le_contenu et Bibliotheque.finir_le_lancement).
    """
    for schema in (SCHEMA, etiquettes.SCHEMA, categories.SCHEMA, profils.SCHEMA, vus.SCHEMA, rangement.SCHEMA):
        biblio._base.executescript(schema)
    seances.creer_table(biblio._base)
    ajouter_colonnes_manquantes(biblio)
    if ranger:
        ranger_le_contenu(biblio)
    biblio._base.commit()


def ranger_le_contenu(biblio: "Bibliotheque") -> None:
    """Repasse les règles de cette version sur les titres déjà connus : ils ont pu être rangés par une version plus ancienne.

    Sans effet sur une bibliothèque déjà rangée, mais il faut tout relire pour le savoir (0,3 s à 16 000 titres).
    """
    # Les épisodes numérotés sans saison (« Ashes of Love E01 »), pris pour des films par les versions d'avant.
    episodes.ranger(biblio)
    # Une bibliothèque rangée avant la colonne « bonus_de » y reçoit ses bonus dès ce lancement.
    biblio._rattacher_bonus()
    # Deux fichiers du même film, rangés avant que Mire ne les réunisse, ne font plus qu'une carte dès ce lancement.
    versions.reunir_versions(biblio)
    biblio._titrer_videos_perso()
    biblio._reunir_series()


def ajouter_colonnes_manquantes(biblio: "Bibliotheque") -> None:
    """Une base créée par une version précédente garde ses données : on lui ajoute les colonnes arrivées depuis."""
    for table, colonnes in (("medias", COLONNES_AJOUTEES), ("playlists", COLONNES_PLAYLISTS), ("seances", seances.COLONNES_AJOUTEES),
                            ("regles_dossiers", rangement.COLONNES_REGLES)):
        presentes = {c["name"] for c in biblio._base.execute(f"PRAGMA table_info({table})")}
        for nom, definition in colonnes.items():
            if nom not in presentes:
                biblio._base.execute(f"ALTER TABLE {table} ADD COLUMN {nom} {definition}")
    # Avant les titres datés des vidéos perso, qui ont besoin des dates de tournage.
    reprendre_donnees(biblio)
    # Une playlist née avant la synchronisation reçoit son nom universel et une date.
    for ligne in biblio._base.execute("SELECT id FROM playlists WHERE cle = ''").fetchall():
        biblio._base.execute("UPDATE playlists SET cle = ?, modifie = ? WHERE id = ?", (uuid.uuid4().hex, time.time(), ligne["id"]))
    refaire_vues(biblio)
    for ordre in INDEX:
        biblio._base.execute(ordre)


def reprendre_donnees(biblio: "Bibliotheque") -> None:
    """Reprises à ne faire qu'une fois par base, dans l'ordre de leur numéro de révision.

    Chacune est validée d'un bloc avec son numéro : une Mire tuée au milieu laisse la base comme avant,
    et la reprise est refaite en entier au lancement suivant.
    """
    reprises = ((REVISION_ANNEE_DES_SERIES, lambda: redemander_annee_des_series(biblio)),
                (REVISION_DATES_DES_VIDEOS_PERSO, lambda: dater_videos_perso(biblio)),
                (REVISION_SCHEMA_0_61, lambda: None),
                (REVISION_VERSIONS_A_PART, lambda: None),
                (REVISION_SERIE_DES_SEANCES, lambda: seances.completer_series(biblio._base)),
                (REVISION_FAMILLES, lambda: redemander_langue_des_series(biblio)),
                (REVISION_CORRECTIONS_DATEES, lambda: dater_les_corrections(biblio)),
                (REVISION_LANGUE_DES_FICHES, lambda: None))
    revision = biblio._base.execute("PRAGMA user_version").fetchone()[0]
    for numero, reprise in reprises:
        if revision >= numero:
            continue
        biblio._base.commit()
        # Transaction ouverte à la main : le module sqlite3 n'en ouvre pas de lui-même autour d'un PRAGMA.
        biblio._base.execute("BEGIN IMMEDIATE")
        try:
            reprise()
            biblio._base.execute(f"PRAGMA user_version = {numero}")
            biblio._base.commit()
        except BaseException:
            biblio._base.rollback()
            raise


def redemander_annee_des_series(biblio: "Bibliotheque") -> None:
    # Leur fiche est tenue pour périmée : la recherche en ligne la redemande et rapporte l'année de la série.
    biblio._base.execute(f"UPDATE medias SET fiche_le = 0 WHERE rayon = ? AND serie != '' AND annee = 0 "
                         f"AND fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE})", (RAYON_SERIES,))


def redemander_langue_des_series(biblio: "Bibliotheque") -> None:
    """Une série dont les genres ne disent pas la famille attend sa langue d'origine, que Mire ne gardait pas."""
    lignes = biblio._base.execute(f"SELECT serie FROM medias WHERE rayon = ? AND serie != '' AND fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE}) "
                                  f"GROUP BY serie HAVING {familles.FAMILLE_D_UNE_SERIE} = ?", (RAYON_SERIES, familles.COURANTE)).fetchall()
    biblio._base.executemany("UPDATE medias SET fiche_le = 0 WHERE rayon = ? AND serie = ?", [(RAYON_SERIES, ligne["serie"]) for ligne in lignes])


def dater_les_corrections(biblio: "Bibliotheque") -> None:
    """Les corrections faites avant d'être datées partent vers les autres postes, mais cèdent à tout geste daté."""
    for colonne, condition in (("forme_le", "forme != ''"), ("famille_le", "famille_choisie != ''"),
                               ("fiche_choisie_le", f"fiche_etat IN ({FICHE_CHOISIE}, {FICHE_REFUSEE})")):
        biblio._base.execute(f"UPDATE medias SET {colonne} = {DATE_INCONNUE} WHERE {condition} AND {colonne} = 0")
    biblio._base.execute(f"UPDATE regles_dossiers SET modifie = {DATE_INCONNUE} WHERE modifie = 0")


def _en_sql(modele: str) -> str:
    """« Saison {saison} · Épisode {episode} » en expression SQL : les noms entre accolades sont des colonnes.

    Une traduction peut les mettre dans un autre ordre, et contenir une apostrophe.
    """
    # Le découpage rend, en alternance, un texte puis un nom de colonne.
    morceaux = re.split(r"\{(\w+)\}", modele)
    return " || ".join(m if rang % 2 else "'" + m.replace("'", "''") + "'" for rang, m in enumerate(morceaux) if m)


def refaire_vues(biblio: "Bibliotheque") -> None:
    """Les vues sont refaites à chaque lancement : elles doivent connaître les colonnes ajoutées depuis leur création, et
    écrivent des textes dans la langue de l'interface."""
    biblio._base.execute("DROP VIEW IF EXISTS presents")
    biblio._base.execute("DROP VIEW IF EXISTS lisibles")
    colonnes = ", ".join(c["name"] for c in biblio._base.execute("PRAGMA table_info(medias)") if c["name"] not in COLONNES_REECRITES)
    biblio._base.execute(VUE_LISIBLES.format(colonnes=colonnes, titre_d_episode=_en_sql(series.modele_du_titre_par_defaut()),
                                              mention=_en_sql(versions.modele_de_la_mention())))
    # Un profil enfant ne voit que les rayons cochés (voir profils.py) : c'est ici que cela se décide, pour que
    # les rayons, la recherche, l'accueil, les chaînes et le téléphone soient tous restreints d'un coup.
    permis = profils.rayons_permis(biblio._base)
    if permis is None:
        biblio._base.execute(VUE_PRESENTS)
    else:
        # Une vue n'accepte pas de paramètre : les noms sont écrits dans la requête, apostrophes doublées.
        noms = ", ".join("'" + rayon.replace("'", "''") + "'" for rayon in permis)
        biblio._base.execute(f"{VUE_PRESENTS} AND rayon IN ({noms or 'NULL'})")


def dater_videos_perso(biblio: "Bibliotheque") -> None:
    """Une seule fois par base : date chaque vidéo perso rangée sans date de tournage.

    Le nom et la date du fichier donnent une date tout de suite. Les vidéos repassent ensuite à la sonde,
    qui seule peut lire la date inscrite dans le fichier : compter un fichier ouvert par vidéo perso.
    """
    for ligne in biblio._base.execute("SELECT chemin, date_fichier FROM medias WHERE rayon = ? AND genre = 'video' AND tournage = 0",
                                      (RAYON_PERSO,)).fetchall():
        tournage, origine = date_de_tournage({}, Path(ligne["chemin"]).name, ligne["date_fichier"])
        biblio._base.execute("UPDATE medias SET tournage = ?, tournage_origine = ?, sonde = 0 WHERE chemin = ?", (tournage, origine, ligne["chemin"]))
