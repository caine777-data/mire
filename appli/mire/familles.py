"""
Familles d'un rayon : animation, dramas asiatiques, documentaires, émissions, et tout le reste.

« Film ou série » se lit dans le fichier ; la famille, elle, vient de la fiche en ligne (genres et langue d'origine),
sauf si l'utilisateur l'a choisie, pour un titre ou pour tout un dossier. Ce sont les onglets en haut des rayons
Films et Séries. Une catégorie personnelle n'en a pas : son contenu est déjà un choix de l'utilisateur.

La règle est écrite une seule fois, en SQL (`regle`) : les rayons comptent et filtrent des dizaines de milliers de titres.
Ses noms de genres sont ceux que TMDB rend en français (voir fiches.LANGUE), déjà lus par les filtres du rayon.
"""

import sqlite3

from mire import categories
from mire.constantes import RAYON_FILMS, RAYON_SERIES
from mire.langue import tr

COURANTE, ANIMATION, DRAMA, DOCUMENTAIRE, EMISSION = "courant", "animation", "drama", "documentaire", "emission"
TOUT, A_RANGER = "tout", "ranger"       # les deux onglets qui ne sont pas des familles
NOMMEES = frozenset({ANIMATION, DRAMA, DOCUMENTAIRE, EMISSION})     # celles qui ont un nom à elles
# Dans l'ordre des onglets.
DU_RAYON = {RAYON_FILMS: (COURANTE, ANIMATION, DOCUMENTAIRE), RAYON_SERIES: (COURANTE, ANIMATION, DRAMA, DOCUMENTAIRE, EMISSION)}

GENRES_D_EMISSION = ("Reality", "Talk", "News")
# Coréen, chinois (deux codes chez TMDB), japonais, thaï. C'est la langue d'origine, pas celle du fichier.
LANGUES_DES_DRAMAS = ("ko", "zh", "cn", "ja", "th")


def nom_de(famille: str, rayon: str) -> str:
    """Le nom d'une famille à l'écran. La famille courante porte celui du rayon : « Films » dans Films, « Séries » dans Séries."""
    return {ANIMATION: tr("familles", "Animation"), DRAMA: tr("familles", "Dramas asiatiques"), DOCUMENTAIRE: tr("familles", "Documentaires"),
            EMISSION: tr("familles", "Émissions")}.get(famille) or categories.nom_affiche(rayon)


def _a_le_genre(genres: str, *noms: str) -> str:
    # Les genres sont rangés « A, B » : on encadre la liste pour ne trouver que le genre entier.
    return "(" + " OR ".join(f"(', ' || {genres} || ', ') LIKE '%, {nom}, %'" for nom in noms) + ")"


def regle(est_une_serie: bool, sans_choix: bool = False) -> str:
    """L'expression SQL qui donne la famille d'un film (une ligne) ou d'une série (ses épisodes groupés).

    La première réponse gagne : le choix fait pour le titre, celui fait pour son dossier, l'animation, le documentaire,
    puis, pour une série, l'émission et la langue d'origine. Dans une série groupée, MAX retrouve la valeur commune
    aux épisodes : un épisode arrivé depuis n'a encore ni fiche ni choix. « sans_choix » : ce que Mire répondrait seule.
    """
    def lu(colonne: str) -> str:
        return f"MAX({colonne})" if est_une_serie else colonne

    genres = lu("genres")
    cas = [] if sans_choix else [f"WHEN {lu(choix)} != '' THEN {lu(choix)}" for choix in ("famille_choisie", "famille_dossier")]
    cas += [f"WHEN {_a_le_genre(genres, 'Animation')} THEN '{ANIMATION}'",
           f"WHEN {_a_le_genre(genres, 'Documentaire')} THEN '{DOCUMENTAIRE}'"]
    if est_une_serie:
        langues = ", ".join(f"'{langue}'" for langue in LANGUES_DES_DRAMAS)
        cas += [f"WHEN {_a_le_genre(genres, *GENRES_D_EMISSION)} THEN '{EMISSION}'", f"WHEN {lu('langue')} IN ({langues}) THEN '{DRAMA}'"]
    return f"CASE {' '.join(cas)} ELSE '{COURANTE}' END"


FAMILLE_D_UN_FILM, FAMILLE_D_UNE_SERIE = regle(False), regle(True)
FILM_SELON_MIRE, SERIE_SELON_MIRE = regle(False, sans_choix=True), regle(True, sans_choix=True)
_SERIES = "FROM presents WHERE rayon = ? AND serie != '' GROUP BY serie COLLATE NOCASE"


def compter(base: sqlite3.Connection, rayon: str) -> dict[str, int]:
    """Combien de films, ou de séries, dans chaque famille de ce rayon ; vide pour un rayon sans onglets."""
    if rayon == RAYON_SERIES:
        requete = f"SELECT famille, COUNT(*) FROM (SELECT {FAMILLE_D_UNE_SERIE} AS famille {_SERIES}) GROUP BY famille"
    elif rayon == RAYON_FILMS:
        requete = f"SELECT {FAMILLE_D_UN_FILM} AS famille, COUNT(*) FROM presents WHERE rayon = ? GROUP BY 1"
    else:
        return {}
    return dict(tuple(ligne) for ligne in base.execute(requete, (rayon,)))


def onglets(rayon: str, comptes: dict[str, int], a_ranger: int, sans_place: int = 0) -> list[dict]:
    """Les onglets à montrer : [{ cle, nom, nombre }]. Un onglet vide ne se montre pas ; un seul onglet non plus.

    « À ranger » fait exception : seul, il se montre, sinon ces vidéos ne seraient visibles nulle part. « sans_place » : les
    vidéos sans série qu'un profil enfant, qui ne range pas, retrouve dans « Tout ».
    """
    trouves = [{"cle": f, "nom": nom_de(f, rayon), "nombre": comptes[f]} for f in DU_RAYON.get(rayon, ()) if comptes.get(f)]
    if len(trouves) > 1:
        trouves.append({"cle": TOUT, "nom": tr("familles", "Tout"), "nombre": sum(comptes.values()) + sans_place})
    if a_ranger:
        trouves.append({"cle": A_RANGER, "nom": tr("familles", "À ranger"), "nombre": a_ranger})
    return trouves if len(trouves) > 1 or a_ranger else []


def condition(rayon: str, onglet: str) -> tuple[str, list]:
    """Le bout de WHERE qui ne garde que cette famille (commence par « AND », ou vide) et ses valeurs."""
    if onglet not in DU_RAYON.get(rayon, ()):
        return "", []
    if rayon == RAYON_SERIES:
        return f" AND serie COLLATE NOCASE IN (SELECT serie {_SERIES} HAVING {FAMILLE_D_UNE_SERIE} = ?)", [rayon, onglet]
    return f" AND {FAMILLE_D_UN_FILM} = ?", [onglet]
