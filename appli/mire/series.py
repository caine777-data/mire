"""
Page d'une série : ses saisons, leurs épisodes, et l'épisode à voir.

Règles pures, sans base ni Qt : elles reçoivent les épisodes lus par la bibliothèque, dans l'ordre des
saisons. La saison 0 (épisodes spéciaux) se range après les autres, sous le nom « Hors saison ».
"""

from collections.abc import Mapping, Sequence

from mire.constantes import SEUIL_REPRISE_S

HORS_SAISON = 0


def repere(saison: int, episode: int) -> str:
    """« S2 É4 » : la place d'un épisode, en bref, quand il se montre hors de la page de sa série."""
    return f"S{saison} É{episode}"


def dans_l_ordre(episodes: Sequence[Mapping]) -> list[Mapping]:
    """Saison puis numéro, les épisodes hors saison à la fin."""
    return sorted(episodes, key=lambda e: (e["saison"] == HORS_SAISON, e["saison"], e["episode"]))


def est_commence(episode: Mapping) -> bool:
    return not episode["vu"] and episode["position"] > SEUIL_REPRISE_S


def a_voir(episodes: Sequence[Mapping]) -> tuple[Mapping, str] | None:
    """L'épisode à voir et ce qu'on en dit : « Reprendre », « Lire la suite », « Commencer » ou « Revoir ».

    On part du dernier épisode regardé : commencé, on le reprend ; fini, on propose le premier pas encore vu
    après lui. Quelqu'un qui suit la saison 3 n'est donc pas renvoyé à un épisode sauté de la saison 1.
    """
    ordonnes = dans_l_ordre(episodes)
    if not ordonnes:
        return None
    dernier = max(ordonnes, key=lambda e: e["lu_le"])
    if dernier["lu_le"] > 0:
        if est_commence(dernier):
            return dernier, "Reprendre"
        rang = ordonnes.index(dernier)
        suite = next((e for e in ordonnes[rang + 1:] if not e["vu"]), None)
        if suite is not None:
            return suite, "Lire la suite"
    non_vu = next((e for e in ordonnes if not e["vu"]), None)
    if non_vu is None:
        return ordonnes[0], "Revoir"
    if est_commence(non_vu):
        return non_vu, "Reprendre"
    return non_vu, "Lire la suite" if any(e["vu"] for e in ordonnes) else "Commencer"


def nom_de_saison(saison: int) -> str:
    return "Hors saison" if saison == HORS_SAISON else f"Saison {saison}"


def saisons(episodes: Sequence[Mapping]) -> list[dict]:
    """[{numero, nom, nombre, vus}], dans l'ordre de la page."""
    trouvees: dict[int, dict] = {}
    for e in dans_l_ordre(episodes):
        saison = trouvees.setdefault(e["saison"], {"numero": e["saison"], "nom": nom_de_saison(e["saison"]), "nombre": 0, "vus": 0})
        saison["nombre"] += 1
        saison["vus"] += bool(e["vu"])
    return list(trouvees.values())
