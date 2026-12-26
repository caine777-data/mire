"""
Page d'une série : ses saisons, leurs épisodes, et l'épisode à voir.

Règles pures, sans base ni Qt : elles reçoivent les épisodes lus par la bibliothèque, dans l'ordre des
saisons. La saison 0 (épisodes spéciaux) se range après les autres, sous le nom « Hors saison ».
"""

from collections.abc import Mapping, Sequence

from mire.constantes import SEUIL_REPRISE_S
from mire.langue import phrase, tr

HORS_SAISON = 0
# Ce qu'on propose de faire d'une série. Le code se compare et circule jusqu'au QML ; le libellé ne fait que s'afficher.
REPRENDRE, SUIVRE, REVOIR, COMMENCER = "reprendre", "suivre", "revoir", "commencer"


def libelle_du_geste(geste: str) -> str:
    return {REPRENDRE: tr("series", "Reprendre"), SUIVRE: tr("series", "Lire la suite"), REVOIR: tr("series", "Revoir"),
            COMMENCER: tr("series", "Commencer")}[geste]


# --- Nombres, tels qu'ils s'écrivent sous une carte. Les formes courtes sont pour le Canapé, où la place manque. ---

def nombre_de_saisons(nombre: int) -> str:
    return tr("series", "%n saison(s)", "", nombre)


def nombre_d_episodes(nombre: int) -> str:
    return tr("series", "%n épisode(s)", "", nombre)


def nombre_d_episodes_court(nombre: int) -> str:
    return tr("series", "%n ép.", "", nombre)


def nouveaux_episodes(nombre: int) -> str:
    """Toujours plusieurs : un épisode arrivé seul se montre lui-même (voir accueil.py)."""
    return tr("series", "%n nouveaux épisodes", "", nombre)


def nouveaux_episodes_court(nombre: int) -> str:
    return tr("series", "%n nouveaux ép.", "", nombre)


# --- Un épisode sans titre ---

def modele_du_titre_par_defaut() -> str:
    """Avec les noms de colonnes de la base : la vue « lisibles » (schema.py) en tire le même texte en SQL."""
    # Contexte « Jetons » : l'écran de fin d'épisode compare ce titre au sien (Jetons.nomEpisode) pour ne pas le répéter.
    return phrase(tr("Jetons", "Saison %1 · Épisode %2"), "{saison}", "{episode}")


def titre_par_defaut(saison: int, episode: int) -> str:
    """Le titre montré pour un épisode dont le fichier n'en donne pas."""
    return modele_du_titre_par_defaut().format(saison=saison, episode=episode)


def repere(saison: int, episode: int) -> str:
    """« S2 É4 » : la place d'un épisode, en bref, quand il se montre hors de la page de sa série."""
    return tr("series", "S{saison} É{episode}").format(saison=saison, episode=episode)


def dans_l_ordre(episodes: Sequence[Mapping]) -> list[Mapping]:
    """Saison puis numéro, les épisodes hors saison à la fin."""
    return sorted(episodes, key=lambda e: (e["saison"] == HORS_SAISON, e["saison"], e["episode"]))


def est_commence(episode: Mapping) -> bool:
    return not episode["vu"] and episode["position"] > SEUIL_REPRISE_S


def a_voir(episodes: Sequence[Mapping]) -> tuple[Mapping, str] | None:
    """L'épisode à voir et le geste qui va avec : REPRENDRE, SUIVRE, COMMENCER ou REVOIR.

    On part du dernier épisode lancé : commencé, on le reprend ; à peine essayé, on le propose encore ; fini, on propose
    le premier pas encore vu après lui. Quelqu'un qui suit la saison 3 n'est donc pas renvoyé à un épisode sauté de la saison 1.
    """
    ordonnes = dans_l_ordre(episodes)
    if not ordonnes:
        return None
    # Pour un épisode à lire depuis son début : la série est déjà entamée, ou pas.
    geste_du_debut = SUIVRE if any(e["vu"] for e in ordonnes) else COMMENCER
    dernier = max(ordonnes, key=lambda e: e["lu_le"])
    if dernier["lu_le"] > 0:
        if est_commence(dernier):
            return dernier, REPRENDRE
        if not dernier["vu"]:
            return dernier, geste_du_debut
        rang = ordonnes.index(dernier)
        suite = next((e for e in ordonnes[rang + 1:] if not e["vu"]), None)
        if suite is not None:
            return suite, SUIVRE
    non_vu = next((e for e in ordonnes if not e["vu"]), None)
    if non_vu is None:
        return ordonnes[0], REVOIR
    if est_commence(non_vu):
        return non_vu, REPRENDRE
    return non_vu, geste_du_debut


def nom_de_saison(saison: int) -> str:
    return tr("series", "Hors saison") if saison == HORS_SAISON else tr("series", "Saison {}").format(saison)


def saisons(episodes: Sequence[Mapping]) -> list[dict]:
    """[{numero, nom, nombre, vus}], dans l'ordre de la page."""
    trouvees: dict[int, dict] = {}
    for e in dans_l_ordre(episodes):
        saison = trouvees.setdefault(e["saison"], {"numero": e["saison"], "nom": nom_de_saison(e["saison"]), "nombre": 0, "vus": 0})
        saison["nombre"] += 1
        saison["vus"] += bool(e["vu"])
    return list(trouvees.values())
