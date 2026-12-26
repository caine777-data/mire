"""
Les dossiers donnés à Mire (« sources ») : quels titres appartiennent à chacun.

Deux sources peuvent se croiser : « Films » et « Films HD » commencent pareil, « Films/Enfants » est dans « Films ».
Un titre appartient à la source la plus proche de lui, comme dans la synchronisation (synchro.cle_portable).
Aucun import Qt : la base est passée en paramètre.
"""

import sqlite3

from mire.constantes import SOUS_DOSSIER

SEPARATEURS = "/\\"      # Qt écrit les dossiers avec « / », Windows ajoute la suite avec « \ » : les deux se mêlent en base


def normal(chemin: str) -> str:
    """Un chemin sans la casse ni le sens des barres, fini par une seule barre : deux écritures du même se valent."""
    return chemin.replace("\\", "/").rstrip("/").casefold() + "/"


def _toutes(base: sqlite3.Connection) -> list[sqlite3.Row]:
    return base.execute("SELECT chemin, rayon FROM dossiers").fetchall()


def dedans(base: sqlite3.Connection, dossier: str) -> list[str]:
    """Les autres sources rangées dans ce dossier, telles qu'elles ont été déclarées."""
    racine = normal(dossier)
    return [s["chemin"] for s in _toutes(base) if normal(s["chemin"]) != racine and normal(s["chemin"]).startswith(racine)]


def autour(base: sqlite3.Connection, dossier: str) -> sqlite3.Row | None:
    """La source la plus proche qui contient ce dossier (chemin et rayon), ou None."""
    racine = normal(dossier)
    larges = [s for s in _toutes(base) if normal(s["chemin"]) != racine and racine.startswith(normal(s["chemin"]))]
    return max(larges, key=lambda s: len(normal(s["chemin"])), default=None)


def _sous(dossier: str) -> tuple[str, list[str]]:
    # Un intervalle par barre possible, que l'index de la clé sait suivre. Le caractère d'après la barre ferme
    # l'intervalle : « Films HD » n'est pas sous « Films ».
    debut = dossier.rstrip(SEPARATEURS)
    bornes = [borne for barre in SEPARATEURS for borne in (debut + barre, debut + chr(ord(barre) + 1))]
    return f"(({SOUS_DOSSIER}) OR ({SOUS_DOSSIER}))", bornes


def titres_de(base: sqlite3.Connection, dossier: str) -> tuple[str, tuple[str, ...]]:
    """Condition SQL sur « chemin », et ses valeurs : les titres de cette source, sans ceux des sources rangées dedans."""
    condition, valeurs = _sous(dossier)
    for autre in dedans(base, dossier):
        exclue, bornes = _sous(autre)
        condition += f" AND NOT {exclue}"
        valeurs += bornes
    return condition, tuple(valeurs)
