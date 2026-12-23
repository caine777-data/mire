"""
Corrections partagées entre postes : ce que l'utilisateur a dit d'un titre ou d'un dossier (rangement.py), envoyé et reçu.

Quatre rubriques, chacune datée à part : la forme d'un titre (film, épisode, bonus), sa famille, sa fiche, et les règles de
dossier. Le dernier geste l'emporte, rubrique par rubrique : choisir la famille d'une série ici n'efface pas la fiche choisie
là-bas. Revenir au choix de Mire, ou annuler, est aussi un geste daté : sans cela, l'autre poste renverrait la correction.

synchro.py fournit les noms valables partout (clés portables). Une correction dont le titre, le film ou la série visés ne
sont pas encore ici n'est pas retenue : les états reçus sont relus après chaque parcours, elle s'appliquera à leur arrivée.
"""

import sqlite3
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from mire import episodes, familles, rangement
from mire.constantes import FICHE_A_CHERCHER, FICHE_CHOISIE, FICHE_REFUSEE, PREFIXE_SERIE, RAYON_SERIES
from mire.noms import analyser

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

RUBRIQUES = ("formes", "familles", "fiches", "dossiers")
PREFIXE_TITRE = "titre:"        # un bonus peut accompagner un film : son chemin ne vaut qu'ici, on envoie sa clé
SEPARATEUR_RACINE = "//"        # absent de toute clé portable
FICHE_DE_MIRE, SANS_FICHE = 0, -1       # sinon, l'identifiant choisi chez TMDB
FORMES = ("", rangement.FILM, rangement.EPISODE, rangement.BONUS)
FAMILLES = {"", *(f for du_rayon in familles.DU_RAYON.values() for f in du_rayon)}
NUMERO_MAX = 99_999
IDENTIFIANT_MAX = 2**53
Cle = Callable[[str], str]


# --- Envoyer ---

def _cible_portable(cible: str, cle_de: Cle) -> str | None:
    """La cible telle que tous les postes la comprennent ; None si elle n'est dans aucun dossier suivi."""
    if not cible or cible.startswith(PREFIXE_SERIE):
        return cible
    cle = cle_de(cible)
    return PREFIXE_TITRE + cle if cle else None


def _cle_du_dossier(dossier: str, cle_de: Cle) -> str:
    """Le nom d'un dossier valable partout.

    Un dossier donné à Mire n'a pour clé que son rayon : « Séries » désignerait n'importe quel autre dossier de séries du
    second poste. On y ajoute son nom ; un lecteur entier (« Z:/ »), qui n'en a pas, ne se partage pas.
    """
    cle = cle_de(dossier)
    if cle.count("/") != 1:
        return cle
    nom = dossier.replace("\\", "/").rstrip("/").rpartition("/")[2].casefold()
    return cle + SEPARATEUR_RACINE + nom if nom and not nom.endswith(":") else ""


def exporter(base: sqlite3.Connection, cle_de: Cle) -> dict[str, dict]:
    """Les corrections de ce poste : { rubrique: { clé: [date, ce qui a été dit…] } }."""
    etat: dict[str, dict] = {rubrique: {} for rubrique in RUBRIQUES}
    for t in base.execute("SELECT chemin, forme_le, famille_le, fiche_choisie_le, forme, famille_choisie, fiche_etat, fiche_id, serie, saison, episode, bonus_de "
                          "FROM medias WHERE forme_le > 0 OR famille_le > 0 OR fiche_choisie_le > 0"):
        if not (cle := cle_de(t["chemin"])):
            continue
        cible = _cible_portable({rangement.EPISODE: PREFIXE_SERIE + t["serie"], rangement.BONUS: t["bonus_de"]}.get(t["forme"], ""), cle_de)
        if t["forme_le"] > 0 and cible is not None:
            etat["formes"][cle] = [t["forme_le"], t["forme"], cible, t["saison"], t["episode"]]
        if t["famille_le"] > 0:
            etat["familles"][cle] = [t["famille_le"], t["famille_choisie"]]
        if t["fiche_choisie_le"] > 0:
            etat["fiches"][cle] = [t["fiche_choisie_le"], rangement.fiche_dite(t)]
    for r in base.execute("SELECT * FROM regles_dossiers WHERE modifie > 0"):
        cible = _cible_portable(r["cible"], cle_de)
        if (cle := _cle_du_dossier(r["dossier"], cle_de)) and cible is not None:
            etat["dossiers"][cle] = [r["modifie"], r["famille"], r["forme"], cible]
    return etat


# --- Lire ce qui arrive : le fichier d'un autre poste peut être abîmé ou venir d'une version à venir ---

def _entier(valeur, mini: int, maxi: int) -> bool:
    return isinstance(valeur, int) and not isinstance(valeur, bool) and mini <= valeur <= maxi


def _place_valide(forme, cible) -> bool:
    if forme not in FORMES or not isinstance(cible, str):
        return False
    d_une_serie = cible.startswith(PREFIXE_SERIE) and cible != PREFIXE_SERIE
    if forme == rangement.EPISODE:
        return d_une_serie
    return forme != rangement.BONUS or d_une_serie or cible.startswith(PREFIXE_TITRE)


VALIDES: dict[str, tuple[int, Callable[..., bool]]] = {
    "formes": (4, lambda forme, cible, saison, episode: _place_valide(forme, cible) and _entier(saison, 0, NUMERO_MAX) and _entier(episode, 0, NUMERO_MAX)),
    "familles": (1, lambda famille: isinstance(famille, str) and famille in FAMILLES),
    "fiches": (1, lambda fiche: _entier(fiche, SANS_FICHE, IDENTIFIANT_MAX)),
    "dossiers": (3, lambda famille, forme, cible: isinstance(famille, str) and famille in FAMILLES and _place_valide(forme, cible)),
}


def _bonnes_entrees(recu, date_valide: Callable) -> tuple[dict[str, dict], int]:
    """Les entrées bien formées, dans l'ordre des gestes (un bonus rangé après sa série la trouve en place), et combien ne le sont pas."""
    bonnes: dict[str, dict] = {}
    refusees = 0
    for rubrique, (longueur, valide) in VALIDES.items():
        entrees = recu.get(rubrique, {}) if isinstance(recu, dict) else {}
        entrees = entrees if isinstance(entrees, dict) else {}
        gardees = {cle: e for cle, e in entrees.items() if isinstance(e, list) and len(e) == longueur + 1 and date_valide(e[0]) and valide(*e[1:])}
        refusees += len(entrees) - len(gardees)
        bonnes[rubrique] = dict(sorted(gardees.items(), key=lambda entree: entree[1][0]))
    return bonnes, refusees


# --- Retenir ---

def _sans_doublon(paires: Iterable[tuple[str, str]]) -> dict[str, str]:
    """{ clé: chemin }, sans les clés que deux chemins d'ici se partagent : la correction irait peut-être au mauvais."""
    trouves: dict[str, str] = {}
    doubles = set()
    for cle, chemin in paires:
        if cle and rangement._normal(trouves.setdefault(cle, chemin)) != rangement._normal(chemin):
            doubles.add(cle)
    return {cle: chemin for cle, chemin in trouves.items() if cle not in doubles}


def _dossiers_de(chemins: Iterable[str]) -> Iterator[str]:
    vus = set()
    for chemin in chemins:
        dossier = rangement._dossier_de(chemin)
        while dossier and dossier not in vus:
            vus.add(dossier)
            yield dossier
            dossier = rangement._au_dessus(dossier)


def _cible_d_ici(biblio: "Bibliotheque", forme: str, cible: str, chemins: dict[str, str]) -> str | None:
    """La cible telle que ce poste la nomme ; None si elle n'y est pas encore."""
    if not forme or forme == rangement.FILM:
        return ""
    if cible.startswith(PREFIXE_TITRE):
        cible = chemins.get(cible[len(PREFIXE_TITRE):], "")
    else:
        connue = biblio._base.execute("SELECT serie FROM medias WHERE rayon = ? AND serie = ? COLLATE NOCASE LIMIT 1", (RAYON_SERIES, cible[len(PREFIXE_SERIE):])).fetchone()
        cible = PREFIXE_SERIE + connue["serie"] if connue else cible
    return cible if rangement._cible_existe(biblio, forme, cible) else None


def _rendre_au_nom(biblio: "Bibliotheque", chemin: str, rayon: str) -> None:
    """Le titre n'est plus corrigé : le nom de son fichier décide de nouveau, comme à son arrivée (voir bibliotheque.decrire)."""
    fichier = Path(chemin)
    identite = analyser(fichier.stem, (fichier.parent.name, fichier.parent.parent.name))
    rangement._changer_de_forme(biblio, [chemin], rangement.FILM, "")
    if identite.est_un_episode:
        episodes.poser(biblio, chemin, identite)
        rangement._prendre_la_fiche(biblio, chemin, identite.titre)
    else:
        biblio._base.execute("UPDATE medias SET rayon = ? WHERE chemin = ?", (rayon, chemin))
    biblio._base.execute("UPDATE medias SET forme = '' WHERE chemin = ?", (chemin,))


def _recevoir_formes(biblio: "Bibliotheque", recues: dict, rayon_de: Cle, chemins: dict[str, str]) -> int:
    changes = 0
    for cle, (date, forme, cible, saison, episode) in recues.items():
        avant = biblio._base.execute("SELECT * FROM medias WHERE chemin = ? AND genre = 'video'", (chemins.get(cle, ""),)).fetchone()
        if avant is None or date <= avant["forme_le"]:
            continue
        ici = _cible_d_ici(biblio, forme, cible, chemins)
        if ici is None or ici == avant["chemin"]:
            continue
        deja = forme == avant["forme"] and {
            rangement.EPISODE: (PREFIXE_SERIE + avant["serie"], avant["saison"], avant["episode"]) == (ici, saison, episode),
            rangement.BONUS: avant["bonus_de"] == ici}.get(forme, True)
        if not deja and forme:
            rangement._changer_de_forme(biblio, [avant["chemin"]], forme, ici, saison, episode)
        elif not deja:
            _rendre_au_nom(biblio, avant["chemin"], rayon_de(avant["chemin"]))
        biblio._base.execute("UPDATE medias SET forme_le = ? WHERE chemin = ?", (date, avant["chemin"]))
        changes += 1
    return changes


def _recevoir_choix(biblio: "Bibliotheque", recus: dict, colonne: str, poser: Callable, chemins: dict[str, str]) -> int:
    """Famille ou fiche : le choix fait pour une série vaut pour tous ses épisodes, ceux que l'autre poste n'a pas compris."""
    choix: dict[str, tuple[float, object]] = {}
    for cle, (date, valeur) in recus.items():       # du plus ancien au plus récent : le dernier reste
        titre = biblio._base.execute("SELECT chemin, rayon, serie, forme FROM medias WHERE chemin = ? AND genre = 'video'", (chemins.get(cle, ""),)).fetchone()
        if titre is not None and titre["forme"] != rangement.BONUS:
            choix[PREFIXE_SERIE + titre["serie"] if titre["rayon"] == RAYON_SERIES and titre["serie"] else titre["chemin"]] = date, valeur
    changes = 0
    for cible, (date, valeur) in choix.items():
        ou, qui = rangement.lignes_de(cible)
        if date <= biblio._base.execute(f"SELECT MAX({colonne}) FROM medias WHERE {ou}", qui).fetchone()[0]:
            continue
        poser(biblio, cible, valeur)
        biblio._base.execute(f"UPDATE medias SET {colonne} = ? WHERE {ou}", (date, *qui))
        changes += 1
    return changes


def _poser_la_famille(biblio: "Bibliotheque", cible: str, famille: str) -> None:
    ou, qui = rangement.lignes_de(cible)
    rayon = biblio._base.execute(f"SELECT rayon FROM medias WHERE {ou}", qui).fetchone()["rayon"]
    if not famille or famille in familles.DU_RAYON.get(rayon, ()):
        biblio._base.execute(f"UPDATE medias SET famille_choisie = ? WHERE {ou}", (famille, *qui))


def _poser_la_fiche(biblio: "Bibliotheque", cible: str, fiche: int) -> None:
    ou, qui = rangement.lignes_de(cible)
    dites = {rangement.fiche_dite(ligne) for ligne in biblio._base.execute(f"SELECT fiche_etat, fiche_id FROM medias WHERE {ou}", qui)}
    if fiche == FICHE_DE_MIRE:
        biblio._base.execute(f"UPDATE medias SET fiche_etat = {FICHE_A_CHERCHER}, fiche_id = 0, fiche_le = 0 "
                             f"WHERE {ou} AND fiche_etat IN ({FICHE_CHOISIE}, {FICHE_REFUSEE})", qui)
    elif dites != {fiche}:      # déjà la même : la reposer la ferait redemander pour rien
        rangement._poser_fiche(biblio, cible, fiche)


def _recevoir_regles(biblio: "Bibliotheque", recues: dict, cle_de: Cle, chemins: dict[str, str]) -> int:
    dates = {_cle_du_dossier(r["dossier"], cle_de): r["modifie"] for r in biblio._base.execute("SELECT dossier, modifie FROM regles_dossiers")}
    recues = {cle: regle for cle, regle in recues.items() if regle[0] > dates.get(cle, 0)}
    if not recues:
        return 0
    dossiers = _sans_doublon((_cle_du_dossier(d, cle_de), d) for d in _dossiers_de(chemins.values()))
    changes = 0
    for cle, (date, famille, forme, cible) in recues.items():
        ici = _cible_d_ici(biblio, forme, cible, chemins)
        if cle in dossiers and ici is not None:
            rangement._noter_regle(biblio, dossiers[cle], date=date, famille=famille, forme=forme, cible=ici)
            changes += 1
    if changes:
        rangement._refaire_familles_des_dossiers(biblio)
    return changes


def integrer(biblio: "Bibliotheque", recu, cle_de: Cle, rayon_de: Cle, date_valide: Callable) -> tuple[int, int]:
    """Retient d'un autre poste les corrections faites plus récemment qu'ici. Ne valide pas la base, ne rafraîchit rien.

    Rend le nombre de corrections reprises et celui des entrées refusées.
    """
    bonnes, refusees = _bonnes_entrees(recu, date_valide)
    if not any(bonnes.values()):
        return 0, refusees
    chemins = _sans_doublon((cle_de(t["chemin"]), t["chemin"]) for t in biblio._base.execute("SELECT chemin FROM medias WHERE genre = 'video'"))
    # Les formes d'abord : elles disent si un titre est un film ou l'épisode d'une série, dont dépendent la famille et la fiche.
    return (_recevoir_formes(biblio, bonnes["formes"], rayon_de, chemins)
            + _recevoir_choix(biblio, bonnes["familles"], "famille_le", _poser_la_famille, chemins)
            + _recevoir_choix(biblio, bonnes["fiches"], "fiche_choisie_le", _poser_la_fiche, chemins)
            + _recevoir_regles(biblio, bonnes["dossiers"], cle_de, chemins)), refusees
