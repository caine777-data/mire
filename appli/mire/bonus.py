"""
Bonus d'un film : reconnaître, parmi les vidéos du rayon Films, celles qui accompagnent un film
(coulisses, scènes coupées, bande-annonce) et dire lequel.

Deux conventions, celles de Plex et de Jellyfin :
- un dossier « Extras », « Featurettes », « Behind The Scenes »… posé dans le dossier du film ;
- un fichier voisin du film dont le nom finit par « -trailer », « -featurette »…

Rien ici ne touche au disque ni à la base : on ne raisonne que sur des chemins, ce qui se teste sans fichier.
bibliotheque.py applique le résultat (colonne `bonus_de`) et sort les bonus des rayons.
"""

from collections import defaultdict

from mire.langue import tr

# Noms de dossiers reconnus, en minuscules. « Other », « Scenes » et « Shorts », que Plex accepte aussi, sont laissés
# de côté : ce sont des noms qu'on donne volontiers à un dossier de vrais films.
DOSSIERS_DE_BONUS = frozenset({"extras", "featurettes", "behind the scenes", "deleted scenes", "interviews", "trailers", "bonus"})
# Fin du nom de fichier (sans l'extension) qui annonce un bonus (voir nom_affiche pour ce qu'on en dit).
SUFFIXES_DE_BONUS = ("-trailer", "-behindthescenes", "-deleted", "-featurette", "-interview", "-scene", "-short", "-other")


def _decoupe(chemin: str) -> tuple[str, str]:
    """(dossier, nom sans extension), les deux en minuscules ; les séparateurs Windows et Mac sont confondus."""
    dossier, _, nom = chemin.replace("\\", "/").rpartition("/")
    return dossier.casefold(), nom.rpartition(".")[0].casefold() if "." in nom else nom.casefold()


def suffixe_de(chemin: str) -> str:
    """Le suffixe de bonus que porte ce fichier (« -trailer »), ou une chaîne vide."""
    nom = _decoupe(chemin)[1]
    return next((suffixe for suffixe in SUFFIXES_DE_BONUS if nom.endswith(suffixe) and len(nom) > len(suffixe)), "")


def nom_affiche(chemin: str, titre: str) -> str:
    """Le nom d'un bonus sur la page du film : son titre, ou « Bande-annonce » quand le fichier ne porte que le nom du film."""
    return {"-trailer": tr("bonus", "Bande-annonce"), "-behindthescenes": tr("bonus", "Coulisses"), "-deleted": tr("bonus", "Scène coupée"),
            "-featurette": tr("bonus", "Bonus"), "-interview": tr("bonus", "Entretien"), "-scene": tr("bonus", "Scène"),
            "-short": tr("bonus", "Court métrage"), "-other": tr("bonus", "Bonus")}.get(suffixe_de(chemin), titre)


def rattacher(chemins: list[str]) -> dict[str, str]:
    """Pour chaque bonus, le chemin de son film : { bonus: film }.

    Un bonus dont le film ne se devine pas sans risque (dossier « Extras » à côté de plusieurs films, fichier
    « -trailer » sans film du même nom et avec plusieurs voisins) n'est pas rattaché : il reste un titre ordinaire.
    """
    # Les fichiers qui peuvent être un film, par dossier : tout ce qui ne porte pas de suffixe de bonus.
    films_du_dossier: dict[str, list[str]] = defaultdict(list)
    for chemin in chemins:
        if not suffixe_de(chemin):
            films_du_dossier[_decoupe(chemin)[0]].append(chemin)
    liens: dict[str, str] = {}
    for chemin in chemins:
        dossier, nom = _decoupe(chemin)
        suffixe = suffixe_de(chemin)
        if suffixe:
            voisins = films_du_dossier.get(dossier, [])
            radical = nom[:-len(suffixe)]
            film = next((v for v in voisins if _decoupe(v)[1] == radical), voisins[0] if len(voisins) == 1 else "")
        elif dossier.rpartition("/")[2] in DOSSIERS_DE_BONUS:
            voisins = films_du_dossier.get(dossier.rpartition("/")[0], [])
            film = voisins[0] if len(voisins) == 1 else ""
        else:
            continue
        if film:
            liens[chemin] = film
    return liens
