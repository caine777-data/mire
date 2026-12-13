"""
Ce qu'un morceau dit de lui-même : titre, artiste, album, genre, année et numéro de piste.

Ces informations sont rangées dans le fichier (ID3, Vorbis, MP4...) ; libmpv les rend sous forme d'un
dictionnaire dont les clés changent de casse d'un format à l'autre. Ce module n'ouvre aucun fichier :
il lit ce dictionnaire, ce qui le rend testable seul. La sonde de bibliotheque.py lui passe ce qu'elle a lu.
"""

import re

ANNEE_MIN, ANNEE_MAX = 1880, 2100      # hors de ces bornes, le champ « date » porte autre chose qu'une année
LONGUEUR_MAX = 200                     # caractères : certains fichiers rangent un commentaire entier dans un champ
SEPARATEUR = " · "                     # entre l'artiste et l'album, sous le titre d'un morceau
_ANNEE = re.compile(r"(?<!\d)(\d{4})(?!\d)")
_NOMBRE_EN_TETE = re.compile(r"\s*(\d+)")
# Pour chaque information, les clés où la chercher, de la plus fiable à la moins fiable.
_CLES = {
    "titre": ("title",),
    "artiste": ("artist", "album_artist", "albumartist"),
    "album": ("album",),
    "genre": ("genre",),
    "annee": ("date", "year", "originaldate", "originalyear"),
    "piste": ("track", "tracknumber"),
}


def _texte(valeur) -> str:
    return " ".join(str(valeur).split())[:LONGUEUR_MAX]


def lire_etiquettes(metadonnees: dict) -> dict:
    """Rend titre, artiste, album, genre (textes, vides si absents), annee et piste (entiers, 0 si absents)."""
    par_cle = {str(cle).lower(): valeur for cle, valeur in (metadonnees or {}).items()}

    def premier(nom: str) -> str:
        return next((_texte(par_cle[cle]) for cle in _CLES[nom] if _texte(par_cle.get(cle, ""))), "")

    annee = _ANNEE.search(premier("annee"))
    annee = int(annee.group(1)) if annee and ANNEE_MIN <= int(annee.group(1)) <= ANNEE_MAX else 0
    # « 3/12 » : troisième piste sur douze.
    piste = _NOMBRE_EN_TETE.match(premier("piste"))
    return {"titre": premier("titre"), "artiste": premier("artiste"), "album": premier("album"), "genre": premier("genre"),
            "annee": annee, "piste": int(piste.group(1)) if piste else 0}


def sous_titre(etiquettes: dict, dossier: str) -> str:
    """La ligne sous le titre : « Artiste · Album », ce qu'on en connaît, sinon le nom du dossier."""
    connus = [etiquettes[nom] for nom in ("artiste", "album") if etiquettes.get(nom)]
    return SEPARATEUR.join(connus) or dossier
