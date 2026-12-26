"""
Résultats d'une recherche rangés par rayon (audit designer 0.65, I11).

Avant, films, épisodes, vidéos perso et morceaux tombaient dans une seule grille alphabétique : une saga dans
l'ordre 1, 4, 3, 2, une vidéo perso rognée en affiche, aucun album. Ici, une rangée par rayon, la plus fournie
d'abord, chacune au format de son rayon ; en tête de rangée ce qui regroupe (saga, série, album), puis les titres.

Les fonctions prennent la bibliothèque en premier paramètre, comme accueil.py : elles lisent sa base sans la changer.
"""
import heapq
from functools import lru_cache
from typing import TYPE_CHECKING

from mire import accueil, series, tri, versions
from mire.constantes import COLONNES, RAYON_PERSO, RAYON_SERIES
from mire.langue import tr

if TYPE_CHECKING:
    import sqlite3

    from mire.bibliotheque import Bibliotheque

RAYON_MUSIQUE = "Musique"
# Une recherche ne part qu'à partir de deux lettres (décision de Cédric, 2026-12-18) : une lettre seule trouve presque
# toute la bibliothèque, ne resserre rien et coûtait 0,3 à 0,9 s à 92 000 titres (audit de rapidité 0.65). Vaut pour la
# grille et pour la recherche tapée au téléphone ; l'interface le dit à la place des résultats.
LETTRES_MIN = 2


def assez_long(texte: str) -> bool:
    return len(texte.strip()) >= LETTRES_MIN


# --- Comparer sans accents ni casse : « goelands » trouve « Les Goélands », « coeur » trouve « Cœur » ---

_LIGATURES = str.maketrans({"œ": "oe", "æ": "ae"})
# Lettres qui portent couramment un accent dans un titre. Les autres (« ğ », « ť ») ne se trouvent que tapées avec le leur :
# les ajouter ferait confirmer presque tous les titres à presque chaque recherche.
_LETTRES_A_ACCENT = frozenset("aceinorsuyz")
TEXTES_RETENUS = 1 << 17      # assez pour les titres et sous-titres d'une base de 92 000 titres


@lru_cache(maxsize=TEXTES_RETENUS)
def plier(texte: str) -> str:
    """Le texte sans casse, sans accents ni ligatures."""
    return texte.lower() if texte.isascii() else tri.sans_accents(texte.casefold()).translate(_LIGATURES)


def brancher(base: "sqlite3.Connection") -> None:
    """Donne à la base la comparaison dont porte() a besoin."""
    base.create_function("mire_contient", 2, lambda texte, plie: plie in plier(texte), deterministic=True)


def porte(colonne: str) -> str:
    """La condition SQL « cette colonne contient le texte cherché », à remplir avec parametres().

    LIKE ne connaît pas les accents, et appeler Python pour chacun des 92 000 titres de la grande base quadruple la durée
    de la requête. LIKE écarte donc d'abord presque tout, avec un joker à la place des lettres qui peuvent porter un accent ;
    Python ne confirme que ce qui reste.
    """
    return f"({colonne} LIKE ?1 AND mire_contient({colonne}, ?2))"


def parametres(texte: str) -> tuple[str, str]:
    """Les deux premiers paramètres d'une requête qui emploie porte()."""
    texte = texte.strip()
    # « % » et non « _ » : une lettre peut en valoir deux (« œ » pour « oe », ou un accent rangé à part par macOS).
    jokers = "".join("%" if not c.isascii() or c in _LETTRES_A_ACCENT or c in "%_" else c for c in texte.casefold())
    return f"%{jokers}%", plier(texte)


# Format des cartes d'une rangée, lu par l'interface : affiche (2/3), paysage (16/9), carré.
FORMATS = {RAYON_PERSO: "paysage", RAYON_MUSIQUE: "carre"}
# Ordre des rayons à nombre égal de cartes : celui de la colonne de gauche.
ORDRE_DES_RAYONS = ("Films", RAYON_SERIES, RAYON_PERSO, RAYON_MUSIQUE)
# Cartes montrées par rangée. Une lettre seule trouve 88 000 morceaux à 92 000 titres : les ranger tous prenait 5 s, et
# personne ne fait défiler une rangée aussi loin. Le compte de la rangée dit le total, la saisie d'un mot de plus resserre.
RANGEE_MAX = 60


def _contient(texte: str, cherche: str) -> bool:
    """Même comparaison que la recherche de la base (voir porte)."""
    return plier(cherche) in plier(texte or "")


def _premiers(lignes: list, nombre: int) -> list:
    """Les « nombre » premiers titres dans l'ordre du rayon (tri.cle_titre), sans trier tout le reste."""
    return heapq.nsmallest(max(0, nombre), lignes, key=lambda ligne: tri.cle_titre(ligne["titre"]))


def _films(biblio: "Bibliotheque", lignes: list) -> tuple[list, str]:
    """Rayon Films ou catégorie : chaque saga touchée en tête, puis ses films dans l'ordre de sortie, puis les autres."""
    montrees = versions.sagas_montrees(biblio)
    sagas_touchees = []
    for ligne in lignes:
        if ligne["saga_id"] in montrees and ligne["saga_id"] not in sagas_touchees:
            sagas_touchees.append(ligne["saga_id"])
    cartes, places = [], set()
    trouves_par_saga: dict[int, set[str]] = {}
    for ligne in lignes:
        if ligne["saga_id"] in montrees:
            trouves_par_saga.setdefault(ligne["saga_id"], set()).add(ligne["chemin"])
    cartes_de_saga = {saga_id: versions.carte_de_saga(biblio, saga_id) for saga_id in sagas_touchees}
    for saga_id in sorted(sagas_touchees, key=lambda s: tri.cle_titre(cartes_de_saga[s]["titre"])):
        cartes.append(cartes_de_saga[saga_id])
        trouves = trouves_par_saga[saga_id]
        # Chaque film dit sa place, « Saga · 2 sur 4 » (comme versions.avec_rang_de_saga, qui relit toute la table
        # à chaque appel : 137 sagas touchées par « film » coûtaient 0,4 s).
        films = versions.films_de_saga(biblio, saga_id)
        cartes += [{**dict(film), "sous_titre": versions.place_dans_la_saga(rang, len(films))}
                   for rang, film in enumerate(films, start=1) if film["chemin"] in trouves]
        places |= trouves
    autres = _premiers([ligne for ligne in lignes if ligne["chemin"] not in places], RANGEE_MAX - len(cartes))
    films = len(lignes)
    detail = " · ".join(filter(None, [tr("recherche", "%n titre(s)", "", films),
                                      tr("recherche", "%n saga(s)", "", len(sagas_touchees)) if sagas_touchees else ""]))
    return cartes + autres, detail


def _series(biblio: "Bibliotheque", lignes: list, cherche: str) -> tuple[list, str]:
    """Rayon Séries : la carte de chaque série dont le nom répond, puis les épisodes des autres séries et les vidéos isolées.

    Un épisode trouvé seulement parce que sa série porte le mot cherché n'est pas répété : la carte de la série suffit.
    """
    noms = sorted({ligne["serie"] for ligne in lignes if ligne["serie"] and _contient(ligne["serie"], cherche)}, key=tri.cle_titre)
    cartes_series = [carte for carte in biblio._series() if carte["titre"] in noms] if noms else []
    autres = [ligne for ligne in lignes if not (ligne["serie"] and ligne["serie"] in noms)]
    detail = " · ".join(filter(None, [tr("recherche", "%n série(s)", "", len(cartes_series)) if cartes_series else "",
                                      series.nombre_d_episodes(len(autres)) if autres else ""]))
    return cartes_series + _premiers(autres, RANGEE_MAX - len(cartes_series)), detail


def _musique(biblio: "Bibliotheque", lignes: list, cherche: str) -> tuple[list, str]:
    """Rayon Musique : la carte de chaque album dont le nom ou l'artiste répond, puis les morceaux dont le titre répond."""
    cartes_albums, dossiers_vus = [], set()
    # Boucle sur des dizaines de milliers de morceaux pour une lettre tapée : le mot cherché n'est plié qu'une fois,
    # et le dossier se prend par une simple coupe du chemin (albums.dossier_de normalise, dix fois plus cher).
    plie = plier(cherche)
    for ligne in lignes:
        if not (plie in plier(ligne["album"] or "") or plie in plier(ligne["artiste"] or "")):
            continue
        # Une carte d'album coûte une requête : une seule par dossier, pas une par morceau trouvé.
        chemin = ligne["chemin"]
        dossier = chemin[:max(chemin.rfind("/"), chemin.rfind("\\"))]
        if dossier in dossiers_vus:
            continue
        dossiers_vus.add(dossier)
        if len(cartes_albums) < RANGEE_MAX:
            carte = accueil.carte_d_album(biblio, ligne["chemin"])
            if carte is not None:
                cartes_albums.append(carte)
    # Au-delà de la rangée, les dossiers sont comptés sans faire leur carte : un dossier d'un seul morceau n'est pas un
    # album (carte_d_album), le compte peut donc dépasser d'autant le nombre réel d'albums.
    albums_trouves = len(cartes_albums) if len(cartes_albums) < RANGEE_MAX else len(dossiers_vus)
    morceaux = [ligne for ligne in lignes if not cartes_albums or plie in plier(ligne["titre"])]
    detail = " · ".join(filter(None, [tr("recherche", "%n album(s)", "", albums_trouves) if cartes_albums else "",
                                      tr("recherche", "%n morceau(x)", "", len(morceaux)) if morceaux else ""]))
    return cartes_albums + _premiers(morceaux, RANGEE_MAX - len(cartes_albums)), detail


def par_rayon(biblio: "Bibliotheque", lignes: list, cherche: str) -> list[dict]:
    """Les rangées d'une recherche : [{rayon, format, detail, cartes}], la plus fournie d'abord.

    « lignes » sont les titres que la recherche de la base a trouvés, avec les colonnes saga_id, artiste, album.
    Les cartes ont toutes les colonnes d'une ligne de la grille (COLONNES) : la bibliothèque les donne telles quelles
    au modèle de la grille et, converties en rôles (ModeleMedias._ligne), à l'interface.
    """
    par_rayon_: dict[str, list] = {}
    for ligne in lignes:
        par_rayon_.setdefault(ligne["rayon"], []).append(ligne)
    rangees = []
    for rayon, titres in par_rayon_.items():
        if rayon == RAYON_SERIES:
            cartes, detail = _series(biblio, titres, cherche)
        elif rayon == RAYON_MUSIQUE:
            cartes, detail = _musique(biblio, titres, cherche)
        elif rayon == RAYON_PERSO:
            cartes = _premiers(titres, RANGEE_MAX)
            detail = tr("recherche", "%n vidéo(s)", "", len(titres))
        else:
            cartes, detail = _films(biblio, titres)
        if cartes:
            rangees.append({"rayon": rayon, "format": FORMATS.get(rayon, "affiche"), "detail": detail, "nombre": len(titres),
                            "cartes": [_complete(carte) for carte in cartes[:RANGEE_MAX]]})
    # La plus fournie d'abord, au nombre de titres trouvés (avant la coupe de la rangée).
    rang = {nom: i for i, nom in enumerate(ORDRE_DES_RAYONS)}
    rangees.sort(key=lambda r: (-r["nombre"], rang.get(r["rayon"], len(rang)), r["rayon"]))
    return rangees


def _complete(carte) -> dict:
    """Une carte de série, de saga ou d'album n'a pas toutes les colonnes d'une ligne : celles qui manquent valent vide."""
    d = dict(carte)
    for colonne in COLONNES:
        d.setdefault(colonne, "" if colonne in ("serie", "sous_titre", "vignette") else 0)
    return d
