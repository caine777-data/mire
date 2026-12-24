"""
Constats : ce qui cloche dans un fichier de la bibliothèque, et comment le dire.

Règles pures, sans base ni interface : la sonde y trouve le constat à tirer de ce qu'elle a lu, le lecteur la
règle qui dit qu'un titre s'est arrêté avant sa fin, et la page « Fichiers à vérifier » les phrases à montrer.
Un constat est un mot court rangé dans la colonne « constat » de la table medias (vide : rien à signaler).
"""

from collections.abc import Iterable

from mire import temps
from mire.langue import tr

ILLISIBLE = "illisible"        # le fichier est là, mais mpv n'y a rien lu
VIDE = "vide"                  # 0 octet : une copie interrompue, le plus souvent
SANS_SON = "sans_son"          # une vidéo sans aucune piste son
SANS_IMAGE = "sans_image"      # un fichier rangé comme vidéo qui n'a que du son
COUPE = "coupe"                # la lecture s'est arrêtée bien avant la durée annoncée
DOUBLE = "double"              # le même fichier existe dans un autre dossier

# Réponse de la sonde quand le fichier n'a pas pu être atteint (disque éteint, NAS endormi) : on ne conclut rien,
# le constat reste à faire au prochain lancement.
INCONNU = "?"

# Du plus gênant au moins gênant : c'est l'ordre des groupes dans la page.
ORDRE = (VIDE, ILLISIBLE, SANS_SON, SANS_IMAGE, COUPE, DOUBLE)
# Un fichier vide et un fichier illisible vont dans le même groupe : pour l'utilisateur, aucun des deux ne s'ouvre.
def groupe(code: str) -> str:
    return {VIDE: tr("constats", "Ne s'ouvre pas"), ILLISIBLE: tr("constats", "Ne s'ouvre pas"), SANS_SON: tr("constats", "Sans le son"),
            SANS_IMAGE: tr("constats", "Sans image"), COUPE: tr("constats", "Arrêté avant la fin"), DOUBLE: tr("constats", "En double")}[code]


# Un film qui s'arrête à moins de deux minutes de sa durée annoncée n'est pas coupé : les conteneurs arrondissent,
# et certains génériques de fin sont comptés sans être là.
MARGE_FIN_S = 120.0
SEPARATEUR_IGNORES = ","
MARQUE_TAILLE = "@"


def constat_de_sonde(est_audio: bool, pistes: Iterable[dict], duree: float, a_une_image: bool, taille: int | None) -> str:
    """Le constat à tirer de ce que la sonde a lu d'un fichier.

    pistes : la liste « track-list » de mpv. taille : celle du fichier, ou None s'il n'a pas pu être atteint.
    """
    types = {piste.get("type") for piste in pistes}
    if not types and not duree and not a_une_image:
        if taille is None:
            return INCONNU
        return VIDE if taille == 0 else ILLISIBLE
    if est_audio or not types:
        # Un morceau n'a ni image ni son à réclamer au-delà de sa durée ; sans liste de pistes, on ne conclut pas.
        return ""
    if "video" not in types:
        return SANS_IMAGE
    if "audio" not in types:
        return SANS_SON
    return ""


def est_coupe(position: float, duree: float) -> bool:
    """Vrai si une lecture arrivée « au bout » s'est en fait arrêtée bien avant la durée annoncée."""
    return position > 0 and duree > 0 and duree - position > MARGE_FIN_S


def signature(code: str, taille: int) -> str:
    """Ce qu'on retient d'un constat ignoré : il le reste tant que le fichier garde sa taille."""
    return f"{code}{MARQUE_TAILLE}{taille}"


def est_ignore(ignores: str, code: str, taille: int) -> bool:
    return signature(code, taille) in ignores.split(SEPARATEUR_IGNORES)


def avec_ignore(ignores: str, code: str, taille: int) -> str:
    """La liste des constats ignorés d'un fichier, augmentée de celui-ci (les anciens, d'une autre taille, tombent)."""
    fin = f"{MARQUE_TAILLE}{taille}"
    gardes = [s for s in ignores.split(SEPARATEUR_IGNORES) if s.endswith(fin) and s != signature(code, taille)]
    return SEPARATEUR_IGNORES.join([*gardes, signature(code, taille)])


def doubles(fichiers: Iterable[tuple[str, int, float]]) -> dict[str, str]:
    """Les fichiers présents en double : chemin -> chemin de son double.

    fichiers : (chemin, taille, durée). Deux fichiers de même taille et de même durée à la seconde sont tenus
    pour le même ; le premier dans l'ordre des chemins est gardé, les suivants sont les doubles signalés.
    Sans taille ou sans durée connue, on ne compare pas : deux fichiers vides ne sont pas « le même film ».
    """
    premiers: dict[tuple[int, int], str] = {}
    trouves: dict[str, str] = {}
    for chemin, taille, duree in sorted(fichiers):
        if not taille or not duree:
            continue
        cle = (taille, round(duree))
        if cle in premiers:
            trouves[chemin] = premiers[cle]
        else:
            premiers[cle] = chemin
    return trouves


def duree_lisible(secondes: float) -> str:
    """« 1 h 12 », « 47 min » : une durée comme on la dit."""
    return temps.duree_dite(int(secondes // 60))


def phrase(code: str, *, coupe_a: float = 0.0, duree: float = 0.0, autre_dossier: str = "") -> str:
    """Ce que la page dit du fichier, en une ligne."""
    if code == VIDE:
        return tr("constats", "Fichier vide : 0 octet")
    if code == ILLISIBLE:
        return tr("constats", "Mire n'a rien pu y lire")
    if code == SANS_SON:
        return tr("constats", "Aucune piste son dans le fichier")
    if code == SANS_IMAGE:
        return tr("constats", "Une piste son, aucune piste image")
    if code == COUPE:
        return tr("constats", "S'est arrêté à {atteint} sur {annonce} annoncées").format(atteint=duree_lisible(coupe_a), annonce=duree_lisible(duree))
    if code == DOUBLE:
        return tr("constats", "Le même fichier est aussi dans {}").format(autre_dossier)
    return ""
