"""
Sagas et versions d'un film : les règles, sans base ni interface.

Une saga réunit les films d'une même collection TMDB (« Alien », « Mad Max ») : dans le rayon elle tient en une
carte, dès deux films possédés. Les versions sont plusieurs fichiers du même film (même fiche TMDB, même rayon) :
ils ne font qu'une carte, et un seul, la version « principale », est lu. bibliotheque.py range ces liens dans la
base ; ce module décide seulement qui va avec qui, dans quel ordre, et comment on nomme chaque version.
"""

from pathlib import Path

from mire.noms import definition_de, edition_de, est_une_partie

PREFIXE = "saga:"             # « chemin » d'une carte qui représente une saga entière
FILMS_MIN = 2                 # en dessous, un film reste une carte ordinaire : une saga d'un seul film n'apprend rien
# TMDB nomme ses collections « Alien - Saga » en français, « Alien Collection » en anglais : on ne garde que le nom.
_SUFFIXES = (" - saga", " – saga", " (saga)", " collection", " - collection")
_PREFIXES = ("saga ",)
OCTETS_PAR_GO = 1024 ** 3     # comme l'Explorateur de Windows, pour que les poids se recoupent
OCTETS_PAR_MO = 1024 ** 2


def nom_propre(nom: str) -> str:
    """Le nom d'une saga tel qu'on l'affiche : celui de TMDB, sans « - Saga » ni « Collection »."""
    propre = nom.strip()
    for suffixe in _SUFFIXES:
        if propre.casefold().endswith(suffixe):
            propre = propre[:-len(suffixe)].strip()
    for prefixe in _PREFIXES:
        if propre.casefold().startswith(prefixe):
            propre = propre[len(prefixe):].strip()
    return propre or nom.strip()


def cle_de_sortie(film: dict) -> tuple:
    """Clé de tri des films d'une saga : date de sortie (TMDB), à défaut l'année lue dans le nom, puis le titre.

    Un film sans date ni année passe en dernier plutôt qu'en premier : on ne sait pas où le mettre.
    """
    sortie = film["sortie"] or (f"{film['annee']:04d}" if film["annee"] else "9999")
    return sortie, film["titre"].casefold(), film["chemin"]


def peut_etre_une_version(chemin: str) -> bool:
    """Faux pour un morceau de film (« Partie 1 », « CD2 ») : il garde sa carte."""
    return not est_une_partie(Path(chemin).stem)


def principale(versions: list[dict]) -> str:
    """Le fichier lu par défaut parmi les versions d'un film (chacune : chemin, taille, choisie).

    Celle que l'utilisateur a choisie ; sinon la meilleure définition annoncée par le nom du fichier ; à définition
    égale ou inconnue, le plus gros fichier (c'est presque toujours la meilleure image). Le chemin départage enfin,
    pour que le choix ne change pas d'un lancement à l'autre.
    """
    def rang(version: dict) -> tuple:
        return -int(bool(version["choisie"])), -definition_de(Path(version["chemin"]).stem)[1], -version["taille"], version["chemin"]
    return min(versions, key=rang)["chemin"]


def poids(taille: int) -> str:
    """« 52 Go », « 4,3 Go », « 700 Mo » ; "" si la taille n'a pas été relevée."""
    if taille <= 0:
        return ""
    if taille < OCTETS_PAR_GO:
        return f"{round(taille / OCTETS_PAR_MO)} Mo"
    go = taille / OCTETS_PAR_GO
    return (f"{go:.0f}" if go >= 10 else f"{go:.1f}".replace(".", ",")) + " Go"


def decrire_version(chemin: str, taille: int) -> dict:
    """Ce qui distingue une version à l'écran : son montage et sa définition (lus dans le nom du fichier), son poids."""
    nom = Path(chemin).stem
    return {"edition": edition_de(nom), "definition": definition_de(nom)[0], "poids": poids(taille), "fichier": Path(chemin).name}
