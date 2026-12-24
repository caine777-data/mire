"""
Versions d'un film et sagas : le rangement en base et les cartes de l'interface.

Les règles pures (qui va avec qui, dans quel ordre) sont dans sagas.py ; ce module les applique à la
base et fabrique les cartes d'une saga. La bibliothèque est passée en paramètre.
"""

import sqlite3
from typing import TYPE_CHECKING

from PySide6.QtCore import QUrl

from mire import sagas
from mire.constantes import A_FICHES_DE_FILM, COLONNES, FICHE_CHOISIE, FICHE_TROUVEE, SEUIL_REPRISE_S
from mire.langue import tr

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

# Pour trier comme COLLATE NOCASE de SQLite, qui ne rapproche de leur majuscule que les lettres sans accent.
MAJUSCULES_ASCII = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")


def modele_de_la_mention() -> str:
    """Ce qu'un film en plusieurs versions dit sous son titre, avec le nom de la colonne : la vue « lisibles » l'écrit en SQL."""
    return tr("versions", "{versions} versions")


def mention(nombre: int) -> str:
    return modele_de_la_mention().format(versions=nombre)


def reunir_versions(biblio: "Bibliotheque", fiches_tmdb: tuple[int, ...] = ()) -> bool:
    """Réunit les fichiers d'un même film (même fiche TMDB, même rayon, noms qui concordent) : un seul garde sa carte.

    La fiche seule ne suffit pas : une fiche fausse cacherait un film derrière un autre (voir sagas.regrouper).

    Refait à chaque passage, pour ces fiches ou pour toutes : un fichier disparu, une fiche corrigée ou une
    version choisie changent la donne. « Vu » vaut pour le film entier. Une playlist qui tenait une version
    maintenant masquée suit la version principale. Rend vrai si une carte est apparue ou a disparu.
    """
    cible = f" AND fiche_id IN ({', '.join('?' * len(fiches_tmdb))})" if fiches_tmdb else ""
    avant = {ligne["chemin"]: (ligne["version_de"], ligne["versions"]) for ligne in biblio._base.execute(
        f"SELECT chemin, version_de, versions FROM medias WHERE (version_de != '' OR versions > 0){cible}", fiches_tmdb)}
    groupes: dict[tuple[int, str], list[dict]] = {}
    for film in biblio._base.execute(
            f"SELECT chemin, fiche_id, rayon, taille, vu, version_choisie AS choisie, version_a_part AS a_part FROM medias WHERE {A_FICHES_DE_FILM} "
            f"AND fiche_id > 0 AND fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE}) AND absent_depuis = 0 AND bonus_de = ''{cible}",
            fiches_tmdb):
        groupes.setdefault((film["fiche_id"], film["rayon"]), []).append(dict(film))
    apres: dict[str, tuple[str, int]] = {}
    # Une fiche portée par un seul fichier ne fait pas de versions : inutile de lire son nom (sagas.peut_etre_une_version,
    # sagas.identite_du_fichier), ce qui coûtait l'essentiel de ce passage à chaque lancement (audit de rapidité 0.65, I5).
    # Les morceaux de film (« Partie 1 ») ne sont écartés qu'ensuite : seuls, ils ne faisaient de toute façon pas de groupe.
    plusieurs = ([film for film in fiche if sagas.peut_etre_une_version(film["chemin"])] for fiche in groupes.values() if len(fiche) > 1)
    for versions in (groupe for fiche in plusieurs if len(fiche) > 1 for groupe in sagas.regrouper(fiche)):
        if len(versions) < 2:
            continue
        principale = sagas.principale(versions)
        vu = max(version["vu"] for version in versions)
        for version in versions:
            est_principale = version["chemin"] == principale
            apres[version["chemin"]] = ("" if est_principale else principale, len(versions) if est_principale else 0)
            biblio._base.execute("UPDATE medias SET version_de = ?, versions = ?, vu = MAX(vu, ?) WHERE chemin = ?",
                                 (*apres[version["chemin"]], vu, version["chemin"]))
            if not est_principale:
                biblio._base.execute("UPDATE elements SET chemin = ? WHERE chemin = ?", (principale, version["chemin"]))
    for chemin in avant.keys() - apres.keys():
        biblio._base.execute("UPDATE medias SET version_de = '', versions = 0 WHERE chemin = ?", (chemin,))
    return avant != apres


def versions_de(biblio: "Bibliotheque", chemin: str) -> list[dict]:
    """Les versions de ce film, pour sa page : [{ chemin, edition, definition, poids, fichier, duree, choisie }].

    Vide pour un film qui n'en a qu'une. La version lue (« choisie ») vient d'abord.
    """
    film = biblio._base.execute("SELECT version_de FROM medias WHERE chemin = ?", (chemin,)).fetchone()
    if film is None:
        return []
    principale = film["version_de"] or chemin
    versions = [{"chemin": v["chemin"], "duree": v["duree"], "choisie": v["chemin"] == principale,
                 **sagas.decrire_version(v["chemin"], v["taille"])}
                # La condition entre parenthèses fait prendre l'index partiel medias_en_versions au lieu de relire toute
                # la table ; elle n'écarte qu'une principale sans versions, qui rend de toute façon une liste vide.
                for v in biblio._base.execute("SELECT chemin, duree, taille FROM medias WHERE (version_de != '' OR versions > 0) "
                                              "AND (chemin = ? OR version_de = ?) AND absent_depuis = 0", (principale, principale))]
    if len(versions) < 2:
        return []
    return sorted(versions, key=lambda v: (not v["choisie"], v["fichier"].casefold()))


def choisir_version(biblio: "Bibliotheque", chemin: str) -> None:
    """Retient cette version du film : c'est elle que « Lire » lance désormais, et sa carte qui se montre."""
    film = biblio._base.execute("SELECT fiche_id, version_de FROM medias WHERE chemin = ?", (chemin,)).fetchone()
    if film is None or not film["fiche_id"]:
        return
    # Seulement dans son groupe : deux films séparés qui partagent une fiche gardent chacun leur choix.
    principale = film["version_de"] or chemin
    biblio._base.execute("UPDATE medias SET version_choisie = (chemin = ?) WHERE chemin = ? OR version_de = ?",
                         (chemin, principale, principale))
    apres_versions(biblio, film["fiche_id"])


def separer_version(biblio: "Bibliotheque", chemin: str) -> None:
    """« Ce n'est pas le même film » : ce fichier quitte le groupe de versions et retrouve sa propre carte."""
    film = biblio._base.execute("SELECT fiche_id FROM medias WHERE chemin = ?", (chemin,)).fetchone()
    if film is None or not film["fiche_id"]:
        return
    biblio._base.execute("UPDATE medias SET version_a_part = 1, version_choisie = 0 WHERE chemin = ?", (chemin,))
    apres_versions(biblio, film["fiche_id"])


def apres_versions(biblio: "Bibliotheque", fiche_tmdb: int) -> None:
    reunir_versions(biblio, (fiche_tmdb,))
    biblio._base.commit()
    biblio._recharger()
    biblio._charger_playlists()


def sagas_montrees(biblio: "Bibliotheque") -> set[int]:
    """Les sagas qui ont leur carte : celles dont on possède au moins deux films."""
    return {ligne["saga_id"] for ligne in biblio._base.execute(
        f"SELECT saga_id FROM presents WHERE saga_id > 0 AND {A_FICHES_DE_FILM} GROUP BY saga_id HAVING COUNT(*) >= ?", (sagas.FILMS_MIN,))}


def films_de_saga(biblio: "Bibliotheque", saga_id: int) -> list[sqlite3.Row]:
    """Les films possédés de cette saga, dans l'ordre de leur sortie."""
    films = biblio._base.execute(f"SELECT {', '.join(COLONNES)}, saga, sortie, annee, lu_le, versions FROM presents "
                                 f"WHERE saga_id = ? AND {A_FICHES_DE_FILM}", (saga_id,)).fetchall()
    return sorted(films, key=sagas.cle_de_sortie)


def place_dans_la_saga(rang: int, films: int) -> str:
    return tr("versions", "Saga · {rang} sur {films}").format(rang=rang, films=films)


def carte_de_saga(biblio: "Bibliotheque", saga_id: int) -> dict:
    """La carte d'une saga dans le rayon : son nom, le compte de ses films, l'affiche du premier."""
    films = films_de_saga(biblio, saga_id)
    vus = sum(1 for film in films if film["vu"])
    detail = " · ".join(filter(None, (tr("versions", "%n film(s)", "", len(films)), tr("versions", "%n vu(s)", "", vus) if vus else "")))
    return {"chemin": f"{sagas.PREFIXE}{saga_id}", "titre": sagas.nom_propre(films[0]["saga"]), "sous_titre": detail,
            "rayon": films[0]["rayon"], "genre": "saga", "duree": 0.0, "position": 0.0, "vu": vus == len(films),
            "vignette": films[0]["vignette"]}


def avec_sagas(biblio: "Bibliotheque", lignes: list) -> list:
    """Les films d'un rayon, où chaque saga possédée tient en une carte à la place de ses films."""
    montrees = sagas_montrees(biblio)
    cartes, faites = [], {}
    for ligne in lignes:
        saga_id = ligne["saga_id"]
        if saga_id not in montrees:
            cartes.append(ligne)
            continue
        if saga_id not in faites:
            faites[saga_id] = carte_de_saga(biblio, saga_id)
            cartes.append(faites[saga_id])
        # Pour les tris par ajout et par année du rayon (tri.py) : la saga prend son film le plus récemment ajouté
        # et sa sortie la plus récente. Les lignes de l'accueil ne portent pas ces colonnes, rien à faire alors.
        carte = faites[saga_id]
        for colonne in ("ajoute", "annee"):
            if colonne in ligne.keys():
                carte[colonne] = max(carte.get(colonne, 0), ligne[colonne] or 0)
    if not faites:
        return lignes
    # La carte d'une saga se range à son nom, pas à la place de son premier film. Même ordre que la requête
    # (COLLATE NOCASE : seules les lettres sans accent sont rapprochées de leur majuscule).
    return sorted(cartes, key=lambda carte: carte["titre"].translate(MAJUSCULES_ASCII))


def avec_rang_de_saga(biblio: "Bibliotheque", lignes: list) -> list:
    """Résultats d'une recherche : un film de saga dit sa place, « Saga · 2 sur 4 », le titre dit déjà laquelle (audit designer 0.61, C8).

    La recherche montre les films un par un, hors de leur carte de saga : sans cela on ne sait pas qu'il y en a d'autres.
    """
    montrees = sagas_montrees(biblio)
    if not montrees:
        return lignes
    sagas_de = {ligne["chemin"]: ligne["saga_id"] for ligne in biblio._base.execute(
        f"SELECT chemin, saga_id FROM presents WHERE saga_id > 0 AND {A_FICHES_DE_FILM}")}
    ordres: dict[int, list] = {}
    resultat = []
    for ligne in lignes:
        saga_id = sagas_de.get(ligne["chemin"])
        if saga_id not in montrees:
            resultat.append(ligne)
            continue
        films = ordres.setdefault(saga_id, films_de_saga(biblio, saga_id))
        rang = next((i for i, film in enumerate(films, start=1) if film["chemin"] == ligne["chemin"]), 0)
        place = place_dans_la_saga(rang, len(films))
        resultat.append({**{colonne: ligne[colonne] for colonne in COLONNES}, "sous_titre": place})
    return resultat


def cartes_de_saga(biblio: "Bibliotheque") -> list[dict]:
    """Les films de la saga ouverte, numérotés dans l'ordre de sortie : « 2 · 1986 »."""
    cartes = []
    for rang, film in enumerate(films_de_saga(biblio, biblio._saga_ouverte), start=1):
        annee = film["sortie"][:4] or (str(film["annee"]) if film["annee"] else "")
        versions = mention(film["versions"]) if film["versions"] > 1 else ""
        cartes.append({**{colonne: film[colonne] for colonne in COLONNES},
                       "sous_titre": " · ".join(filter(None, (str(rang), annee, versions)))})
    return cartes


def montrer_saga(biblio: "Bibliotheque", saga_id: int) -> None:
    """Ouvre une saga : ses films, dans l'ordre de sortie. Le rayon affiché reste le même."""
    biblio._recherche, biblio._saga_ouverte = "", saga_id
    biblio._recharger_grille()


def fiche_saga(biblio: "Bibliotheque", saga_id: int) -> dict:
    """Ce que l'en-tête d'une saga affiche : nom, compte, années, et le film à lire (le premier pas encore vu)."""
    films = films_de_saga(biblio, saga_id)
    if not films:
        return {}
    annees = [int(film["sortie"][:4]) if film["sortie"][:4].isdigit() else film["annee"] for film in films]
    annees = [annee for annee in annees if annee]
    vus = sum(1 for film in films if film["vu"])
    rang = next((i for i, film in enumerate(films) if not film["vu"]), 0)
    return {"nom": sagas.nom_propre(films[0]["saga"]), "films": len(films), "vus": vus,
            "debut": min(annees, default=0), "fin": max(annees, default=0),
            "rangSuivant": rang, "titreSuivant": films[rang]["titre"], "cheminSuivant": films[rang]["chemin"],
            "commencee": vus > 0 or any(film["position"] > SEUIL_REPRISE_S for film in films),
            "vignette": QUrl.fromLocalFile(films[0]["vignette"]).toString() if films[0]["vignette"] else ""}
