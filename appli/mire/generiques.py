"""
Génériques : où commence et où finit le générique de début d'un épisode.

Deux sources, sans service en ligne : les chapitres du fichier quand l'un d'eux est nommé comme un
générique (ici), et le repère que l'utilisateur marque une fois pour une saison (rangé par
bibliotheque.py). Ce module ne contient que la lecture des chapitres : logique pure, sans Qt ni mpv.
"""

import re

# Mots qui, dans le titre d'un chapitre, désignent à eux seuls le générique de début.
MOTS_DEBUT = frozenset({"opening", "intro", "op"})
# Mots ambigus : « Générique » ou « Credits » désignent aussi bien celui de fin.
MOTS_AMBIGUS = frozenset({"générique", "generique", "credits", "crédits", "titles"})
MOTS_FIN = frozenset({"fin", "end", "ending", "closing", "outro", "ed"})

DUREE_MIN_S = 15        # en dessous, c'est un carton ou un logo, pas un générique à passer
DUREE_MAX_S = 240       # au-delà, le chapitre couvre autre chose que le générique
PART_DEBUT = 0.5        # un générique de début commence dans la première moitié de l'épisode


def _est_generique_de_debut(titre: str) -> bool:
    mots = set(re.findall(r"[a-zà-ÿ]+", titre.lower()))
    if mots & MOTS_DEBUT:
        return True
    return bool(mots & MOTS_AMBIGUS) and not mots & MOTS_FIN


def depuis_chapitres(chapitres: list[dict], duree: float) -> tuple[float, float] | None:
    """Rend (début, fin) en secondes du générique de début d'après les chapitres, ou None.

    chapitres : la liste de mpv, dans l'ordre, chaque entrée avec « title » et « time ».
    Un chapitre se termine où commence le suivant, le dernier à la fin du fichier.
    """
    if duree <= 0:
        return None
    for rang, chapitre in enumerate(chapitres):
        debut = float(chapitre.get("time") or 0.0)
        fin = float(chapitres[rang + 1].get("time") or 0.0) if rang + 1 < len(chapitres) else duree
        if not _est_generique_de_debut(str(chapitre.get("title") or "")):
            continue
        if debut < PART_DEBUT * duree and DUREE_MIN_S <= fin - debut <= DUREE_MAX_S:
            return debut, fin
    return None
