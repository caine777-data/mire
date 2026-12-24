"""
Séances de la chaîne Souvenirs : les vidéos perso réunies par saison de tournage (« Été 2024 »).

Sans elles, la chaîne passait des clips de deux minutes tirés au sort un à un, et la grille du Guide montrait un
peigne de blocs sans titre. Une séance dure assez pour porter un nom à l'écran ; chaines.py en fait une émission à plusieurs fichiers.
Calcul seul, à partir de lignes déjà lues en base : essayé par essais/test_seances_perso.py.
"""

from dataclasses import dataclass
from datetime import datetime

from mire.langue import tr

MINUTE_S = 60
SEANCE_MIN_S = 15 * MINUTE_S        # en dessous, le nom de la séance ne tient pas dans son bloc
SEANCE_MAX_S = 45 * MINUTE_S        # au-delà, un grand été occuperait la chaîne toute la soirée

# Mois (1 à 12) vers saison. Décembre ouvre l'hiver qui finit l'année suivante.
HIVER, PRINTEMPS, ETE, AUTOMNE = "hiver", "printemps", "ete", "automne"
SAISONS = (HIVER, HIVER, PRINTEMPS, PRINTEMPS, PRINTEMPS, ETE, ETE, ETE, AUTOMNE, AUTOMNE, AUTOMNE, HIVER)


@dataclass(frozen=True)
class Seance:
    nom: str
    videos: tuple[dict, ...]


def _quand(video: dict) -> float:
    """Date de tournage, à défaut celle du fichier (base d'avant la 0.21) ; 0 si l'on ne sait rien."""
    return video.get("tournage") or video.get("date_fichier") or 0


def _saison(video: dict) -> tuple[int, str]:
    """(année, nom) ; l'hiver porte ses deux années, « Hiver 2024-25 »."""
    jour = datetime.fromtimestamp(_quand(video))
    saison = SAISONS[jour.month - 1]
    if saison == HIVER:
        debut = jour.year if jour.month == 12 else jour.year - 1
        return debut, tr("seances_perso", "Hiver {debut}-{fin}").format(debut=debut, fin=f"{(debut + 1) % 100:02d}")
    noms = {PRINTEMPS: tr("seances_perso", "Printemps {}"), ETE: tr("seances_perso", "Été {}"), AUTOMNE: tr("seances_perso", "Automne {}")}
    return jour.year, noms[saison].format(jour.year)


def _duree(videos: list[dict]) -> float:
    return sum(v["duree"] for v in videos)


def _en_parts(nom: str, videos: list[dict]) -> list[Seance]:
    """Coupe une longue saison en séances d'au plus SEANCE_MAX_S, de durées proches."""
    nombre = int(-(-_duree(videos) // SEANCE_MAX_S)) or 1
    cible, parts, courante = _duree(videos) / nombre, [], []
    for video in videos:
        if courante and len(parts) < nombre - 1 and _duree(courante) + video["duree"] / 2 > cible:
            parts.append(courante)
            courante = []
        courante.append(video)
    return [Seance(nom, tuple(part)) for part in (*parts, courante) if part]


def decouper(videos: list[dict]) -> list[Seance]:
    """Les séances, de la plus ancienne à la plus récente, chaque clip dans l'ordre de son tournage.

    Une saison trop maigre rejoint les autres saisons maigres de son année (« Année 2019 ») ; une année trop maigre,
    les « Souvenirs mêlés », avec les clips sans date.
    """
    par_saison: dict[tuple[int, str], list[dict]] = {}
    restes: dict[int, list[dict]] = {}
    meles = [v for v in videos if not _quand(v)]
    for video in sorted((v for v in videos if _quand(v)), key=_quand):
        par_saison.setdefault(_saison(video), []).append(video)
    seances: list[Seance] = []
    for (annee, nom), clips in par_saison.items():
        if _duree(clips) >= SEANCE_MIN_S:
            seances += _en_parts(nom, clips)
        else:
            restes.setdefault(annee, []).extend(clips)
    for annee, clips in restes.items():
        if _duree(clips) >= SEANCE_MIN_S:
            seances += _en_parts(tr("seances_perso", "Année {}").format(annee), clips)
        else:
            meles += clips
    return seances + (_en_parts(tr("seances_perso", "Souvenirs mêlés"), meles) if meles else [])
