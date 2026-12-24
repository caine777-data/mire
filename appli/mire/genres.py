"""
Genres des films et des séries : le numéro que leur donne TMDB, et le nom sous lequel Mire les range.

Le nom français est une VALEUR DE BASE, pas un texte affiché : les onglets (familles.py), les chaînes de genre
(chaines.py) et les playlists par règles, qui se synchronisent entre postes, comparent ces mots. Il se choisit donc
d'après le numéro, jamais d'après le nom reçu, qui change avec la langue demandée à TMDB.
Module sans Qt ni réseau : il se teste seul (essais/test_genres.py).
"""

from collections.abc import Callable, Mapping

# Tels qu'ils sont déjà dans les bases, où TMDB les a donnés en français (relevé du 2026-12-24 ; « News » et « Talk », absents
# de ce relevé, sont ceux que familles.py attend). Quelques-uns y sont en anglais : les traduire ici viderait les chaînes et
# les règles qui les lisent.
NOMS = {
    # Films et séries
    16: "Animation", 18: "Drame", 35: "Comédie", 37: "Western", 80: "Crime", 99: "Documentaire", 9648: "Mystère", 10751: "Familial",
    # Films
    12: "Aventure", 14: "Fantastique", 27: "Horreur", 28: "Action", 36: "Histoire", 53: "Thriller", 878: "Science-Fiction",
    10402: "Musique", 10749: "Romance", 10752: "Guerre", 10770: "Téléfilm",
    # Séries
    10759: "Action & Adventure", 10762: "Kids", 10763: "News", 10764: "Reality", 10765: "Science-Fiction & Fantastique",
    10766: "Soap", 10767: "Talk", 10768: "War & Politics",
}


def a_ranger(resultat: Mapping, demander_les_noms: Callable[[], Mapping[int, str]]) -> list[str]:
    """Les genres d'une réponse de TMDB, sous les noms que Mire range.

    La fiche complète les donne avec leur nom (« genres »), la recherche par numéros seulement (« genre_ids »).
    « demander_les_noms » interroge TMDB : appelée seulement pour un numéro que Mire ne connaît pas encore. Un numéro que
    TMDB ne sait pas nommer non plus est passé.
    """
    recus = {g["id"]: g["name"] for g in resultat.get("genres", [])}
    numeros = list(recus) if "genres" in resultat else resultat.get("genre_ids", [])
    if any(n not in NOMS and n not in recus for n in numeros):
        recus = {**demander_les_noms(), **recus}
    trouves = (NOMS.get(n) or recus.get(n) for n in numeros)
    return [nom for nom in trouves if nom]
