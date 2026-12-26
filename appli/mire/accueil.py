"""
Rangées de l'accueil : « Reprendre », « Ajoutés récemment » et l'aperçu de chaque rayon.

Compose les cartes à partir de la base et les charge dans les modèles de la bibliothèque. L'épisode
qui suit un épisode vu sert aussi à la page d'une série. La bibliothèque est passée en paramètre.
"""

from typing import TYPE_CHECKING

from mire import albums, sagas, series, versions
from mire.constantes import (
    A_FICHES_DE_FILM, COLONNES, FIN_DE_PREFIXE, PREFIXE_SERIE, RAYON_FILMS, RAYON_PERSO, RAYON_SERIES, SEUIL_REPRISE_S, SOUS_DOSSIER,
)

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

REPRENDRE_MAX = 6                # cartes de la rangée « Reprendre » de l'accueil
RECENTS_MAX = 14                 # cartes de la rangée « Ajoutés récemment »
APERCU_MAX = 14                  # cartes de la rangée d'un rayon sur l'accueil
# Des épisodes arrivés à moins d'une semaine d'écart sont une même livraison : une seule carte pour la série.
FENETRE_NOUVEAUTES_S = 7 * 24 * 3600


def charger_accueil(biblio: "Bibliotheque") -> None:
    biblio.modele_reprendre.charger(a_reprendre(biblio))
    # Le nom de la fonction ne sert pas de variable : il la masquerait dans tout le corps.
    cartes_recentes = recents(biblio)
    biblio.modele_recents.charger(cartes_recentes)
    # Les rangées d'un rayon écartent ce que « Ajoutés récemment » montre déjà : sur une bibliothèque neuve,
    # les deux rangées étaient identiques (audit designer 0.61, I4).
    deja = {carte["chemin"] for carte in cartes_recentes}
    deja |= {PREFIXE_SERIE + carte["serie"] for carte in cartes_recentes if "serie" in carte.keys() and carte["serie"]}
    biblio.modele_films.charger(apercu(biblio, RAYON_FILMS, deja))
    biblio.modele_series.charger(apercu(biblio, RAYON_SERIES, deja))
    biblio.modele_perso.charger(apercu(biblio, RAYON_PERSO, deja))


def a_reprendre(biblio: "Bibliotheque") -> list:
    """La rangée « Reprendre » : les titres commencés, et l'épisode qui suit le dernier qu'on a fini.

    Finir S01E03 doit proposer S01E04 : sans cela, la série disparaît de l'accueil au moment où on la suit.
    Le tout est rangé par date de dernière lecture, la plus récente d'abord.
    """
    colonnes = ", ".join(COLONNES)
    cartes = [(ligne["lu_le"], ligne) for ligne in biblio._base.execute(
        # « position > 0 » redit le seuil en clair : c'est ce qui permet à SQLite de prendre l'index medias_en_cours.
        f"SELECT {colonnes}, lu_le FROM presents WHERE position > 0 AND position > ? AND vu = 0 ORDER BY lu_le DESC LIMIT ?",
        (SEUIL_REPRISE_S, REPRENDRE_MAX))]
    deja = {ligne["chemin"] for _, ligne in cartes}
    for serie in biblio._base.execute(
            "SELECT serie, MAX(lu_le) AS lu_le, MAX(vu) AS entamee FROM presents WHERE rayon = ? AND serie != '' AND lu_le > 0 "
            "GROUP BY serie COLLATE NOCASE ORDER BY lu_le DESC LIMIT ?", (RAYON_SERIES, REPRENDRE_MAX)).fetchall():
        dernier = biblio._base.execute(
            "SELECT chemin, vu FROM presents WHERE serie = ? COLLATE NOCASE AND lu_le = ?", (serie["serie"], serie["lu_le"])).fetchone()
        if dernier is None:
            continue
        # Un dernier épisode pas fini est déjà dans la rangée, comme titre commencé. À peine essayé, il n'y est pas : une série
        # déjà entamée garde alors cet épisode, sans quoi l'essayer douze secondes la ferait disparaître de l'accueil.
        if dernier["vu"]:
            suivant = biblio.episodeSuivant(dernier["chemin"])
        else:
            suivant = dernier["chemin"] if serie["entamee"] else ""
        if suivant and suivant not in deja:
            ligne = biblio._base.execute(f"SELECT {colonnes} FROM presents WHERE chemin = ?", (suivant,)).fetchone()
            if not ligne["vu"]:
                cartes.append((serie["lu_le"], ligne))
                deja.add(suivant)
    # Même règle pour une saga : finir « Alien » propose « Aliens, le retour ».
    for saga in biblio._base.execute(
            f"SELECT saga_id, MAX(lu_le) AS lu_le FROM presents WHERE saga_id > 0 AND lu_le > 0 AND {A_FICHES_DE_FILM} "
            "GROUP BY saga_id ORDER BY lu_le DESC LIMIT ?", (REPRENDRE_MAX,)).fetchall():
        films = versions.films_de_saga(biblio, saga["saga_id"])
        rang = next((i for i, film in enumerate(films) if film["lu_le"] == saga["lu_le"]), len(films))
        if rang + 1 >= len(films) or not films[rang]["vu"]:
            continue
        suivant = films[rang + 1]
        if not suivant["vu"] and suivant["chemin"] not in deja:
            cartes.append((saga["lu_le"], suivant))
            deja.add(suivant["chemin"])
    cartes.sort(key=lambda carte: carte[0], reverse=True)
    return [ligne for _, ligne in cartes[:REPRENDRE_MAX]]


def episode_suivant(biblio: "Bibliotheque", chemin: str) -> str:
    """L'épisode qui suit celui-ci dans sa série (saison puis numéro), ou « » : dernier épisode, ou pas un épisode."""
    episode = biblio._base.execute(
        "SELECT serie, saison, episode FROM presents WHERE chemin = ? AND rayon = ? AND serie != ''", (chemin, RAYON_SERIES)).fetchone()
    if episode is None:
        return ""
    suivant = biblio._base.execute(
        "SELECT chemin FROM presents WHERE rayon = ? AND serie = ? COLLATE NOCASE AND (saison > ? OR (saison = ? AND episode > ?)) "
        "ORDER BY saison, episode LIMIT 1",
        (RAYON_SERIES, episode["serie"], episode["saison"], episode["saison"], episode["episode"])).fetchone()
    return suivant["chemin"] if suivant else ""


def carte_d_album(biblio: "Bibliotheque", chemin: str) -> dict | None:
    """La carte de l'album de ce morceau, comme dans le rayon Musique ; None s'il est seul dans son dossier."""
    # Les morceaux d'un même dossier partagent le début de leur chemin, jusqu'au dernier séparateur : l'index de la clé
    # suffit. Le second test écarte les sous-dossiers, qui commencent pareil.
    prefixe = chemin[:max(chemin.rfind("/"), chemin.rfind("\\")) + 1]
    morceaux = [dict(m) for m in biblio._base.execute(
        f"SELECT {', '.join(COLONNES)}, artiste, album, annee, piste FROM presents WHERE genre = 'audio' AND {SOUS_DOSSIER} "
        "AND instr(replace(substr(chemin, ?), '/', '\\'), '\\') = 0", (prefixe, prefixe + FIN_DE_PREFIXE, len(prefixe) + 1))]
    return albums.regrouper(morceaux)[0] if len(morceaux) > 1 else None


def recents(biblio: "Bibliotheque") -> list:
    """La rangée « Ajoutés récemment ». Une saison copiée d'un coup tient en une carte : « 8 nouveaux épisodes » ; un disque aussi.

    Les radios n'y sont pas : elles ont leur rangée dans la page Chaînes, et passaient ici devant les films.
    """
    colonnes = ", ".join(COLONNES)
    cartes, series_vues, sagas_vues, albums_vus = [], set(), set(), set()
    montrees = versions.sagas_montrees(biblio)
    # Sans LIMIT : on s'arrête dès que la rangée est pleine, et une saison entière ne compte que pour une carte.
    for ligne in biblio._base.execute(f"SELECT {colonnes}, serie, ajoute, saga_id FROM presents WHERE genre != 'radio' ORDER BY ajoute DESC, titre"):
        if len(cartes) >= RECENTS_MAX:
            break
        # Réglage « cacher ce qui est déjà vu » : un épisode vu ne retire pas pour autant la carte de sa série.
        if biblio.accueil_sans_vus and ligne["vu"] and not (ligne["rayon"] == RAYON_SERIES and ligne["serie"]):
            continue
        # Un film de saga arrive sous la carte de sa saga, comme dans le rayon (audit designer 0.61, I3).
        if ligne["saga_id"] in montrees:
            if ligne["saga_id"] not in sagas_vues:
                sagas_vues.add(ligne["saga_id"])
                cartes.append(versions.carte_de_saga(biblio, ligne["saga_id"]))
            continue
        if ligne["genre"] == "audio":
            dossier = albums.dossier_de(ligne["chemin"])
            if dossier not in albums_vus:
                albums_vus.add(dossier)
                cartes.append(carte_d_album(biblio, ligne["chemin"]) or ligne)
            continue
        if ligne["rayon"] != RAYON_SERIES or not ligne["serie"]:
            cartes.append(ligne)
            continue
        cle = ligne["serie"].casefold()
        if cle in series_vues:
            continue
        series_vues.add(cle)
        nouveaux = biblio._base.execute(
            "SELECT COUNT(*) FROM presents WHERE rayon = ? AND serie = ? COLLATE NOCASE AND ajoute >= ?",
            (RAYON_SERIES, ligne["serie"], ligne["ajoute"] - FENETRE_NOUVEAUTES_S)).fetchone()[0]
        if nouveaux < 2:
            cartes.append(ligne)
            continue
        cartes.append({"chemin": PREFIXE_SERIE + ligne["serie"], "titre": ligne["serie"],
                       "sous_titre": series.nouveaux_episodes(nouveaux), "sous_titre_court": series.nouveaux_episodes_court(nouveaux),
                       "rayon": RAYON_SERIES, "genre": "serie", "duree": 0.0, "position": 0.0, "vu": False,
                       "vignette": biblio._image_de_serie(ligne["serie"])})
    return cartes


def apercu(biblio: "Bibliotheque", rayon: str, deja: set[str] = frozenset()) -> list:
    """La rangée d'un rayon sur l'accueil : de quoi donner envie d'y entrer, pas son contenu entier.

    Films : ceux qu'on n'a pas vus, les derniers arrivés d'abord, une carte par saga. Séries : une carte par
    série, celles qui ont reçu des épisodes le plus récemment d'abord. Vidéos perso : les dernières tournées.
    « deja » : les cartes (chemins, « serie:… », « saga:… ») qu'une autre rangée montre déjà ; elles sont écartées.
    """
    colonnes = ", ".join(COLONNES)
    if rayon == RAYON_FILMS:
        montrees = versions.sagas_montrees(biblio)
        cartes, sagas_vues = [], set()
        for ligne in biblio._base.execute(f"SELECT {colonnes}, saga_id FROM presents WHERE rayon = ? AND vu = 0 ORDER BY ajoute DESC, titre",
                                          (rayon,)):
            if len(cartes) >= APERCU_MAX:
                break
            if ligne["saga_id"] in montrees:
                if ligne["saga_id"] in sagas_vues or f"{sagas.PREFIXE}{ligne['saga_id']}" in deja:
                    continue
                sagas_vues.add(ligne["saga_id"])
                cartes.append(versions.carte_de_saga(biblio, ligne["saga_id"]))
            elif ligne["chemin"] not in deja:
                cartes.append(ligne)
        return cartes
    if rayon == RAYON_PERSO:
        sans_vus = " AND vu = 0" if biblio.accueil_sans_vus else ""
        lignes = biblio._base.execute(f"SELECT {colonnes} FROM presents WHERE rayon = ? AND genre = 'video'{sans_vus} ORDER BY tournage DESC, titre",
                                      (rayon,))
        return [ligne for ligne in lignes if ligne["chemin"] not in deja][:APERCU_MAX]
    cartes = []
    for serie in biblio._base.execute(
            "SELECT serie, COUNT(*) AS episodes, MIN(vu) AS toute_vue FROM presents WHERE rayon = ? AND serie != '' "
            "GROUP BY serie COLLATE NOCASE ORDER BY MAX(ajoute) DESC, serie", (RAYON_SERIES,)).fetchall():
        if len(cartes) >= APERCU_MAX:
            break
        if PREFIXE_SERIE + serie["serie"] in deja:
            continue
        episodes = serie["episodes"]
        cartes.append({"chemin": PREFIXE_SERIE + serie["serie"], "titre": serie["serie"],
                       "sous_titre": series.nombre_d_episodes(episodes), "sous_titre_court": series.nombre_d_episodes_court(episodes),
                       "rayon": RAYON_SERIES, "genre": "serie", "duree": 0.0, "position": 0.0, "vu": bool(serie["toute_vue"]),
                       "vignette": biblio._image_de_serie(serie["serie"])})
    return cartes
