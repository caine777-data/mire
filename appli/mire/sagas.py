"""
Sagas et versions d'un film : les règles, sans base ni interface.

Une saga réunit les films d'une même collection TMDB (« Alien », « Mad Max ») : dans le rayon elle tient en une
carte, dès deux films possédés. Les versions sont plusieurs fichiers du même film (même fiche TMDB, même rayon) :
ils ne font qu'une carte, et un seul, la version « principale », est lu. bibliotheque.py range ces liens dans la
base ; ce module décide seulement qui va avec qui, dans quel ordre, et comment on nomme chaque version.
"""

from pathlib import Path

from mire.langue import tr
from mire.noms import analyser, definition_de, edition_de, est_une_partie, normaliser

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


def identite_du_fichier(chemin: str) -> tuple[str, int]:
    """Titre normalisé et année (0 si absente) lus dans le nom du fichier, à défaut dans son dossier."""
    fichier = Path(chemin)
    identite = analyser(fichier.stem, tuple(dossier.name for dossier in fichier.parents if dossier.name)[:2])
    return normaliser(identite.titre), identite.annee or 0


def meme_film(a: tuple[str, int], b: tuple[str, int]) -> bool:
    """Deux fichiers rapprochés de la même fiche TMDB sont-ils vraiment le même film ? D'après leurs noms seulement.

    Une fiche fausse (environ un rapprochement sur cinquante) ne doit pas cacher un film derrière un autre (audit 0.61, I6).
    Même année annoncée par les deux noms : oui. Années différentes : non (« King Kong 1933 » et « King Kong 2005 »).
    Une année manque : le titre doit être le même (« atlantide » et « Atlantis 2001 » restent deux films).
    """
    (titre_a, annee_a), (titre_b, annee_b) = a, b
    if annee_a and annee_b:
        return annee_a == annee_b
    return bool(titre_a) and titre_a == titre_b


def regrouper(fichiers: list[dict]) -> list[list[dict]]:
    """Partage les fichiers d'une même fiche en groupes de versions (chacun : chemin, a_part).

    Un fichier relie un groupe dès qu'il est le même film qu'un de ses membres. Un fichier mis « à part » par
    l'utilisateur (« Ce n'est pas le même film ») reste seul. Les groupes d'un seul fichier sont rendus aussi.
    """
    groupes = [[fichier] for fichier in fichiers if fichier["a_part"]]
    a_relier = [fichier for fichier in fichiers if not fichier["a_part"]]
    identites = {fichier["chemin"]: identite_du_fichier(fichier["chemin"]) for fichier in a_relier}
    annee = lambda fichier: identites[fichier["chemin"]][1]  # noqa: E731
    relies: list[list[dict]] = []
    # Les noms datés d'abord : un nom sans année ne doit pas faire le pont entre deux films du même titre
    # (« King Kong », « King Kong 1933 », « King Kong 2005 » sur une même fiche fausse).
    for fichier in sorted(a_relier, key=lambda f: (annee(f) == 0, f["chemin"])):
        lies = [g for g in relies if any(meme_film(identites[fichier["chemin"]], identites[f["chemin"]]) for f in g)]
        if len({annee(f) for g in lies for f in g if annee(f)}) > 1:
            # Rien ne dit duquel il est une version : il n'en cache aucun, et garde sa carte.
            lies = [g for g in lies if not any(annee(f) for f in g)]
        relies = [g for g in relies if all(g is not lie for lie in lies)] + [[fichier] + [f for g in lies for f in g]]
    return groupes + relies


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
        return tr("sagas", "{} Mo").format(round(taille / OCTETS_PAR_MO))
    go = taille / OCTETS_PAR_GO
    return tr("sagas", "{} Go").format(f"{go:.0f}" if go >= 10 else f"{go:.1f}".replace(".", tr("Jetons", ",", "séparateur décimal")))


def decrire_version(chemin: str, taille: int) -> dict:
    """Ce qui distingue une version à l'écran : son montage et sa définition (lus dans le nom du fichier), son poids."""
    nom = Path(chemin).stem
    return {"edition": edition_de(nom), "definition": definition_de(nom)[0], "poids": poids(taille), "fichier": Path(chemin).name}
