"""
Épisodes numérotés sans saison : « Ashes of Love E01 », « Ashes.of.Love.01.1080p », « 01.mkv » dans le dossier de la série.

Un nom seul ne dit pas si « 02 » est un épisode ou une suite (« Rocky 2 ») : noms.analyser les laisse donc passer pour des
films, et chaque épisode avait sa propre jaquette. Ici on regarde les voisins : plusieurs fichiers au même nom, dont seul
le numéro change, sont une série.

Contenu : `episodes_reconnus` (que des chemins, ni disque ni base, donc testable) et `ranger`, qui corrige la base.
"""

import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import PureWindowsPath
from typing import TYPE_CHECKING

from mire.albums import dossier_de
from mire.bonus import DOSSIERS_DE_BONUS
from mire.constantes import FICHE_A_CHERCHER, FICHE_CHOISIE, RAYON_FILMS, RAYON_SERIES
from mire.fiches_base import image_tiree
from mire.noms import MOT_EPISODE, MOT_SAISON, Identite, analyser, est_un_dossier_de_saison, normaliser, saison_en_fin, sans_marques, titre_et_annee

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

# Combien de numéros différents font une série. « E01 » le dit déjà : deux suffisent. Un nombre nu peut être une suite de
# films : il en faut trois, et seulement au rayon Séries.
NUMEROS_MIN_MARQUES, NUMEROS_MIN_NUS = 2, 3
# Au rayon Films, « Star Wars Episode 4 » est un film : aucune saga n'atteint dix épisodes, une série en a presque toujours plus.
NUMEROS_MIN_AU_RAYON_FILMS = 10
SAISON_UNIQUE = 1
# « E01 », « EP.01 », « Episode 1 », « 第01集 » : le repère peut être collé à la suite (« E01VOSTFR »), jamais à un autre chiffre.
_MARQUE = re.compile(rf"(?:(?<![^\W_])(?:{MOT_EPISODE}|ep|e)[ ._-]*|第)(\d{{1,3}})(?!\d)", re.I)
# Un nombre à lui seul, entre deux séparateurs ; « 01v2 » est une version corrigée de l'épisode 1.
_NOMBRE_NU = re.compile(r"(?<![^\s._-])(\d{1,3})(?:v\d)?(?![^\s._-])", re.I)
_SAISON_COLLEE = re.compile(r"[ ._-]+s(\d{1,2})[ ._-]*$", re.I)     # « Ashes of Love S2 - 01 »


def _dossiers(chemin: str) -> tuple[str, str]:
    """Les noms des deux dossiers qui portent ce fichier, du plus proche au plus lointain."""
    parent = PureWindowsPath(chemin).parent
    return parent.name, parent.parent.name


def _identite(chemin: str, debut: str, numero: int, suite: str, racines: frozenset[str]) -> Identite | None:
    """L'épisode que dit ce découpage du nom, ou None si rien ne nomme la série."""
    proche, lointain = _dossiers(chemin)
    saison = est_un_dossier_de_saison(proche)
    if saison is None:      # et non « or » : la saison 0 (épisodes spéciaux) est une réponse
        saison = saison_en_fin(proche)
    if m := _SAISON_COLLEE.search(debut):
        debut, saison = debut[:m.start()], int(m.group(1))
    elif (dite := saison_en_fin(debut.rstrip(" ._-"))) is not None:
        debut, saison = re.sub(rf"[ ._-]+{MOT_SAISON}.*$", "", debut, flags=re.I), dite
    titre, annee = titre_et_annee(debut)
    if not titre:
        # « 01.mkv » : c'est le dossier de la série qui la nomme. Une source (« A:/Serie ») n'est le nom d'aucune série.
        dossier = dossier_de(chemin)
        nom = proche
        if est_un_dossier_de_saison(proche) is not None:
            dossier, nom = dossier_de(dossier), lointain
        if dossier.casefold() in racines:
            return None
        titre, annee = titre_et_annee(_SAISON_COLLEE.sub("", re.sub(rf"[ ._-]+{MOT_SAISON}[ ._-]*\d{{1,2}}$", "", nom, flags=re.I)))
    return Identite(titre, annee, SAISON_UNIQUE if saison is None else saison, numero, titre_et_annee(suite)[0]) if titre else None


def _lectures(chemin: str) -> Iterator[tuple[bool, str, str, int, str, str]]:
    """Chaque numéro d'épisode possible d'un nom : (repère franc ou nombre nu, dossier, début normalisé, numéro, début, suite)."""
    texte = sans_marques(PureWindowsPath(chemin).stem)
    dossier = dossier_de(chemin).casefold()
    for marque, motif in ((True, _MARQUE), (False, _NOMBRE_NU)):
        for m in motif.finditer(texte):
            debut = texte[:m.start()]
            cle = normaliser(debut)
            # Avec un nom, on compte un dossier plus haut : certains téléchargements ont un dossier par épisode.
            yield marque, dossier_de(dossier) if cle else dossier, cle, int(m.group(1)), debut, texte[m.end():]


def episodes_reconnus(videos: list[tuple[str, str]], racines: list[str], deja_ranges: list[tuple[str, int]] | None = None) -> dict[str, Identite]:
    """Parmi des vidéos (chemin, rayon) prises pour des films, celles qui sont des épisodes, et lesquels.

    racines : les dossiers donnés à Mire, dont le nom ne peut pas être celui d'une série.
    deja_ranges : (chemin, numéro) des épisodes déjà en place. Un seul voisin de même nom suffit alors à reconnaître un nouveau venu.
    """
    sources = frozenset(dossier_de(racine.rstrip("/\\") + "/x").casefold() for racine in racines)
    reconnus: dict[str, Identite] = {}
    # (marqué ou non, dossier, début du nom) -> numéro -> [(chemin, découpage)]
    groupes: dict[tuple, dict[int, list[tuple]]] = defaultdict(lambda: defaultdict(list))
    for chemin, rayon in videos:
        proche, lointain = _dossiers(chemin)
        if proche.casefold() in DOSSIERS_DE_BONUS:
            continue        # « Bonus/Making of 01 » : des bonus numérotés ne sont pas une série
        nom = PureWindowsPath(chemin).stem
        identite = analyser(nom, (proche, lointain))
        if identite.est_un_episode:
            # Rangé par une version de Mire qui ne lisait pas encore ce nom (« S01E01WEB »).
            reconnus[chemin] = identite
            continue
        for marque, lieu, cle, numero, debut, suite in _lectures(chemin):
            if marque or rayon == RAYON_SERIES:
                groupes[marque, rayon, lieu, cle][numero].append((chemin, debut, suite))
    # Le numéro doit être celui retenu : dans « The 100 07 », « The » suivi de 100 n'annonce pas une série « The ».
    en_place = {(marque, lieu, cle) for chemin, episode in deja_ranges or () for marque, lieu, cle, numero, _debut, _suite in _lectures(chemin)
                if numero == episode}
    # Les repères francs d'abord, puis le groupe le plus fourni : dans « The 100 07 », c'est « 07 » qui change d'un fichier à l'autre.
    for (marque, rayon, lieu, cle), numeros in sorted(groupes.items(), key=lambda g: (not g[0][0], -len(g[1]))):
        seuil = NUMEROS_MIN_AU_RAYON_FILMS if rayon == RAYON_FILMS else NUMEROS_MIN_MARQUES if marque else NUMEROS_MIN_NUS
        if len(numeros) < seuil and (marque, lieu, cle) not in en_place:
            continue
        for numero, fichiers in numeros.items():
            for chemin, debut, suite in fichiers:
                if chemin not in reconnus and (identite := _identite(chemin, debut, numero, suite, sources)):
                    reconnus[chemin] = identite
    return reconnus


def ranger(biblio: "Bibliotheque") -> int:
    """Range comme épisodes les vidéos prises à tort pour des films. Rend leur nombre. Ne valide pas la base : l'appelant le fait.

    Refait à chaque ouverture et après chaque arrivée de fichiers : le deuxième épisode d'une série peut arriver des jours
    après le premier. Position, « vu », durée et playlists sont gardés. Une fiche choisie à la main est respectée : l'utilisateur
    a dit que c'était ce film-là.
    """
    videos = biblio._base.execute(
        "SELECT chemin, rayon FROM medias WHERE genre = 'video' AND serie = '' AND rayon IN (?, ?) AND bonus_de = '' AND fiche_etat != ? AND forme = ''",
        (RAYON_FILMS, RAYON_SERIES, FICHE_CHOISIE)).fetchall()
    racines = [ligne["chemin"] for ligne in biblio._base.execute("SELECT chemin FROM dossiers")]
    # Les épisodes déjà en place comptent comme voisins : sans eux, celui qui arrive seul chaque semaine resterait un film.
    deja_ranges = [(ligne["chemin"], ligne["episode"]) for ligne in biblio._base.execute(
        "SELECT chemin, episode FROM medias WHERE genre = 'video' AND serie != '' AND rayon = ?", (RAYON_SERIES,))] if videos else []
    reconnus = episodes_reconnus([(v["chemin"], v["rayon"]) for v in videos], racines, deja_ranges)
    for chemin, episode in reconnus.items():
        poser(biblio, chemin, episode)
    return len(reconnus)


def poser(biblio: "Bibliotheque", chemin: str, e: Identite) -> None:
    """Fait de cette vidéo l'épisode donné. Position, « vu », durée et playlists sont gardés ; ne valide pas la base."""
    numero = f"S{e.saison:02d}E{e.episode:02d}"
    # Tout ce que la fiche d'un film avait posé s'en va : la fiche de la série est à chercher. L'image de film aussi,
    # sauf si elle vient de l'utilisateur (affiche = 1) : l'épisode retrouve celle tirée de sa vidéo.
    biblio._base.execute(
        "UPDATE medias SET rayon = ?, titre = ?, sous_titre = ?, serie = ?, saison = ?, episode = ?, annee = ?, "
        "vignette = CASE WHEN fiche_id > 0 AND affiche = 0 THEN ? ELSE vignette END, "
        "fiche_etat = ?, fiche_id = 0, fiche_le = 0, resume = '', genres = '', titre_fiche = '', realisateur = NULL, "
        "saga_id = NULL, saga = '', sortie = '', version_de = '', versions = 0, version_choisie = 0 WHERE chemin = ?",
        (RAYON_SERIES, numero + (" · " + e.titre_episode if e.titre_episode else ""), e.titre, e.titre, e.saison, e.episode,
         e.annee or 0, image_tiree(biblio, chemin), FICHE_A_CHERCHER, chemin))
