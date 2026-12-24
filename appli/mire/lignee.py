"""
« Dans la lignée de ce morceau » : choisir, à partir d'un morceau, ceux qui lui ressemblent.

Mire n'écoute pas le son : elle ne connaît d'un morceau que ses étiquettes (artiste, genres, année, voir
morceaux.py). La ressemblance se lit donc en trois cercles, du plus proche au plus lointain : le même artiste,
puis un genre commun dans la même décennie, puis un genre commun.

Ce module ne touche ni à la base ni à l'interface. Un morceau y est un dictionnaire : chemin, artiste (texte),
genres (liste de textes), annee (entier, 0 si inconnue). bibliotheque.py lui passe les morceaux du rayon.
"""

import functools
import random

from mire.langue import tr

TAILLE = 25                        # morceaux ajoutés d'un coup à « À suivre »
# Sur une fournée, pas plus de morceaux du même artiste : sans ce plafond, la lignée d'un artiste dont on a dix
# albums ne serait que lui, ce que « lire l'artiste » fait déjà.
PART_ARTISTE = 8
ARTISTE, EPOQUE, GENRE = "artiste", "epoque", "genre"
ANNEES_PAR_DECENNIE = 10
DEBUT_DEUX_CHIFFRES, FIN_DEUX_CHIFFRES = 1910, 2000    # entre les deux, une décennie se dit en deux chiffres : « années 70 »


def refus(origine: dict) -> str:
    """Pourquoi aucune lignée ne part de ce morceau, à montrer tel quel."""
    return tr("lignee", "Rien de proche dans ce rayon") if peut_partir(origine) else tr("lignee", "Ni artiste ni genre dans ce fichier")


@functools.lru_cache(maxsize=8192)
def _cle(nom: str) -> str:
    """« The  Beatles » et « the beatles » sont le même artiste.

    Gardée en mémoire : la lignée compare l'origine à chaque morceau du rayon, dont les artistes et les genres se
    répètent ; recalculer la clé de chacun coûtait 0,7 s à 80 000 morceaux (audit de rapidité 0.65, I4).
    """
    return " ".join(nom.split()).casefold()


def _decennie(annee: int) -> int:
    return annee // ANNEES_PAR_DECENNIE * ANNEES_PAR_DECENNIE if annee else 0


def cles(morceau: dict) -> tuple[str, set[str]]:
    """La clé de l'artiste et celles des genres d'un morceau. Une clé de genre vide est gardée : genre_commun la compare.

    Deux morceaux tombent dans un cercle seulement s'ils partagent l'une de ces clés : l'appelant peut donc
    écarter d'avance, par un index, tous les candidats qui n'en partagent aucune (voir cercle).
    """
    return _cle(morceau["artiste"]), set(map(_cle, morceau["genres"]))


def genre_commun(origine: dict, candidat: dict) -> str:
    """Le premier genre de l'origine que le candidat porte aussi, écrit comme dans l'origine ; "" s'il n'y en a pas."""
    portes = {_cle(genre) for genre in candidat["genres"]}
    return next((genre for genre in origine["genres"] if _cle(genre) in portes), "")


def cercle(origine: dict, candidat: dict) -> str:
    """Le cercle où tombe ce candidat (ARTISTE, EPOQUE ou GENRE), ou "" s'il n'a rien de commun avec l'origine."""
    if _cle(origine["artiste"]) and _cle(origine["artiste"]) == _cle(candidat["artiste"]):
        return ARTISTE
    if not genre_commun(origine, candidat):
        return ""
    meme_epoque = origine["annee"] and candidat["annee"] and _decennie(origine["annee"]) == _decennie(candidat["annee"])
    return EPOQUE if meme_epoque else GENRE


def nom_decennie(annee: int) -> str:
    """1974 : « années 70 » ; 2008 : « années 2000 » et 1905 : « années 1900 » (« années 00 » ne se dit pas)."""
    decennie = _decennie(annee)
    dite = f"{decennie % 100:02d}" if DEBUT_DEUX_CHIFFRES <= decennie < FIN_DEUX_CHIFFRES else str(decennie)
    return tr("lignee", "années {}").format(dite)


def raison(origine: dict, candidat: dict) -> str:
    """Pourquoi ce candidat est dans la lignée, en clair : « même artiste », « chanson · années 70 », « chanson »."""
    rang = cercle(origine, candidat)
    if rang == ARTISTE:
        return tr("lignee", "même artiste")
    genre = genre_commun(origine, candidat).lower()
    return f"{genre} · {nom_decennie(origine['annee'])}" if rang == EPOQUE else genre


def peut_partir(origine: dict) -> bool:
    """Sans artiste ni genre, rien ne dit à quoi ce morceau ressemble."""
    return bool(_cle(origine["artiste"]) or any(_cle(genre) for genre in origine["genres"]))


def composer(origine: dict, candidats: list[dict], deja: set[str], hasard: random.Random, combien: int = TAILLE) -> list[tuple[str, str]]:
    """Rend une fournée de la lignée : des couples (chemin, raison), du cercle le plus proche au plus lointain.

    L'ordre est tiré au sort dans chaque cercle. Les chemins de « deja » (l'origine, et ce que la lignée a déjà
    donné) sont écartés : aucun morceau ne passe deux fois. Une liste vide dit que la lignée est épuisée.
    """
    par_cercle: dict[str, list[dict]] = {ARTISTE: [], EPOQUE: [], GENRE: []}
    for candidat in candidats:
        rang = cercle(origine, candidat)
        if rang and candidat["chemin"] != origine["chemin"] and candidat["chemin"] not in deja:
            par_cercle[rang].append(candidat)
    for morceaux in par_cercle.values():
        hasard.shuffle(morceaux)
    # Le reste de l'artiste ne revient qu'en dernier recours, quand les genres ne remplissent pas la fournée.
    choisis = par_cercle[ARTISTE][:PART_ARTISTE] + par_cercle[EPOQUE] + par_cercle[GENRE] + par_cercle[ARTISTE][PART_ARTISTE:]
    return [(candidat["chemin"], raison(origine, candidat)) for candidat in choisis[:combien]]
