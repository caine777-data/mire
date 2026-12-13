"""
Stations maison : des « radios » qui piochent dans les morceaux rangés, comme des playlists toutes faites.

Quatre familles : par l'écoute (jamais entendus, perdus de vue, les plus joués), par genre, par ambiance
(un regroupement de genres : il n'y a aucune mesure du tempo, seul le genre inscrit dans le fichier compte)
et par décennie. Une station n'existe que si elle a assez de morceaux. Rien n'est enregistré : une station
se recompose à chaque ouverture, dans un ordre tiré au sort.

Ce module ne lit ni fichier ni base : il trie la liste de morceaux qu'on lui passe (dictionnaires avec chemin,
genres, annee, vu, lectures, lu_le), ce qui le rend testable seul. bibliotheque.py lui fournit cette liste.
"""

import random

JOUR_S = 24 * 3600
PREFIXE = "station:"            # « chemin » de la carte d'une station dans le rayon Musique
MORCEAUX_MIN = 5                # en dessous, ce n'est pas une station : la même poignée de titres tournerait en rond
PERDU_DE_VUE_APRES_S = 365 * JOUR_S
USES_MAX = 50                   # « Les usés » : les cinquante morceaux les plus joués
LECTURES_MIN_USE = 2            # joué une seule fois, un morceau n'est pas encore « usé »
DECENNIE_MIN, DECENNIE_MAX = 1900, 2090

# Genres : chaque famille reconnaît les mots qu'on trouve dans les fichiers (en minuscules, anglais et français mêlés).
# L'ordre compte : « jazz rock » est rangé en Jazz, le premier mot reconnu l'emporte dans l'ordre des familles.
GENRES = (
    ("Jazz", ("jazz", "swing", "bebop", "be-bop", "bossa", "big band")),
    ("Blues", ("blues",)),
    ("Métal", ("metal", "métal", "hardcore", "grindcore")),
    ("Rock", ("rock", "punk", "grunge", "new wave")),
    ("Hip-hop", ("hip-hop", "hip hop", "rap", "trap")),
    ("Électro", ("electro", "électro", "techno", "house", "trance", "dance", "drum", "dubstep", "edm", "synth", "ambient")),
    ("Soul et funk", ("soul", "funk", "r&b", "rnb", "disco", "motown", "gospel")),
    ("Reggae", ("reggae", "ska", "dub")),
    ("Classique", ("classi", "baroque", "opera", "opéra", "symphon", "chamber", "orchestr", "choral")),
    ("Chanson française", ("chanson", "variété", "variete", "french")),
    ("Folk et country", ("folk", "country", "bluegrass", "americana", "celt")),
    ("Musiques du monde", ("world", "monde", "latin", "afro", "salsa", "flamenco", "fado", "raï", "tango", "samba")),
    ("Bandes originales", ("soundtrack", "bande originale", "score", "ost", "film", "game")),
    ("Pop", ("pop",)),
)
# Ambiances : des familles de genres réunies par l'usage qu'on en fait.
AMBIANCES = (
    ("Sport", "De quoi tenir la cadence", ("Rock", "Métal", "Électro", "Hip-hop")),
    ("Détente", "Pour ralentir", ("Jazz", "Blues", "Classique", "Folk et country", "Reggae")),
    ("Concentration", "Peu de paroles, pour travailler", ("Classique", "Bandes originales", "Jazz")),
    ("Fête", "Pour pousser les meubles", ("Soul et funk", "Pop", "Électro", "Musiques du monde")),
)


def famille_de(genre: str) -> str:
    """La famille de genre d'un morceau, d'après le genre inscrit dans son fichier ; vide s'il n'en dit rien de reconnu."""
    genre = (genre or "").lower()
    return next((nom for nom, mots in GENRES if any(mot in genre for mot in mots)), "")


def _a_ete_joue(morceau: dict) -> bool:
    return bool(morceau.get("vu")) or (morceau.get("lectures") or 0) > 0


def _decennie(morceau: dict) -> int:
    annee = morceau.get("annee") or 0
    return annee // 10 * 10 if DECENNIE_MIN <= annee <= DECENNIE_MAX + 9 else 0


def _toutes(morceaux: list[dict], maintenant: float) -> list[tuple[str, str, str, list[dict]]]:
    """Toutes les stations possibles, vides comprises : (clé, nom, détail, morceaux), dans l'ordre d'affichage."""
    stations = [
        ("jamais", "Jamais entendus", "Ce que vous n'avez pas encore écouté", [m for m in morceaux if not _a_ete_joue(m)]),
        ("perdus", "Perdus de vue", "Pas écoutés depuis un an",
         [m for m in morceaux if _a_ete_joue(m) and 0 < (m.get("lu_le") or 0) < maintenant - PERDU_DE_VUE_APRES_S]),
        ("uses", "Les usés", "Vos morceaux les plus joués",
         sorted((m for m in morceaux if (m.get("lectures") or 0) >= LECTURES_MIN_USE), key=lambda m: -m["lectures"])[:USES_MAX]),
    ]
    par_famille: dict[str, list[dict]] = {}
    for morceau in morceaux:
        par_famille.setdefault(famille_de(morceau.get("genres", "")), []).append(morceau)
    stations += [("genre:" + nom, nom, "Par genre", par_famille.get(nom, [])) for nom, _mots in GENRES]
    stations += [("ambiance:" + nom, nom, detail, [m for famille in familles for m in par_famille.get(famille, [])])
                 for nom, detail, familles in AMBIANCES]
    decennies = sorted({_decennie(m) for m in morceaux} - {0})
    stations += [(f"decennie:{d}", f"Années {d}", "Par décennie", [m for m in morceaux if _decennie(m) == d]) for d in decennies]
    return stations


def composer(morceaux: list[dict], maintenant: float) -> list[dict]:
    """Les stations qui ont assez de morceaux : cle, nom, detail, nombre."""
    return [{"cle": cle, "nom": nom, "detail": detail, "nombre": len(retenus)}
            for cle, nom, detail, retenus in _toutes(morceaux, maintenant) if len(retenus) >= MORCEAUX_MIN]


def chemins_de(cle: str, morceaux: list[dict], maintenant: float, hasard: random.Random | None = None) -> list[str]:
    """Les morceaux d'une station, mêlés ; liste vide si la station n'existe pas (ou plus)."""
    retenus = next((retenus for autre, _nom, _detail, retenus in _toutes(morceaux, maintenant) if autre == cle), [])
    chemins = [m["chemin"] for m in retenus]
    (hasard or random.Random()).shuffle(chemins)
    return chemins
