"""
Marquer un titre comme vu, ou le remettre à voir, et faire voyager ce geste entre les postes synchronisés.

La colonne « vu » de la table des titres ne dit pas quand elle a changé. Sans date, un poste resté sur
l'ancien état ferait revenir un « vu » que l'on vient de corriger. Cette date est rangée à part, dans
« dates_vu », et non dans une colonne de plus : une Mire plus ancienne, qui recopie les états des profils
colonne par colonne, continue ainsi d'ouvrir la base.

Un titre sans date n'a jamais été marqué depuis cette version : s'il est vu, sa dernière lecture en tient lieu.
"""

import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS dates_vu (
    profil INTEGER NOT NULL, chemin TEXT NOT NULL, date REAL NOT NULL, PRIMARY KEY (profil, chemin));
"""
SANS_PROFIL = 0         # « profil » des dates d'un poste où personne n'a créé de profil
# Tous les « profils » qui peuvent avoir une date. Les nommer fait prendre la clé (profil, chemin) : chercher par le seul
# chemin relirait toute la table à chaque fichier déplacé, et un dossier renommé en déplace des milliers d'un coup.
TOUS_LES_PROFILS = f"SELECT id FROM profils UNION SELECT {SANS_PROFIL}"
LOT = 500               # SQLite limite le nombre de paramètres d'une requête


def _profil(base: sqlite3.Connection) -> int:
    ligne = base.execute("SELECT id FROM profils WHERE actif = 1").fetchone()
    return ligne["id"] if ligne else SANS_PROFIL


def _dater(base: sqlite3.Connection, profil: int, chemins: list[str], date: float) -> None:
    base.executemany("INSERT OR REPLACE INTO dates_vu VALUES (?, ?, ?)", [(profil, chemin, date) for chemin in chemins])


# --- Le geste, et son annulation ---

def versions_comprises(base: sqlite3.Connection, chemins: list[str]) -> list[str]:
    """Ces titres et toutes les versions de chaque film : « vu » vaut pour le film, pas pour un fichier."""
    trouves: dict[str, None] = {}
    for chemin in chemins:
        ligne = base.execute("SELECT version_de FROM medias WHERE chemin = ?", (chemin,)).fetchone()
        if ligne is None:
            continue
        principale = ligne["version_de"] or chemin
        if base.execute("SELECT 1 FROM medias WHERE chemin = ?", (principale,)).fetchone():
            trouves[principale] = None
        # Les autres versions, par l'index partiel medias_en_versions : une version a toujours version_de non vide, la
        # condition entre parenthèses n'écarte donc rien. Sans elle, chaque titre relisait toute la table, et marquer
        # une série de 46 épisodes comme vue figeait l'interface 2 s à 90 000 titres.
        for version in base.execute("SELECT chemin FROM medias WHERE (version_de != '' OR versions > 0) AND version_de = ?", (principale,)):
            trouves[version["chemin"]] = None
    return list(trouves)


def marquer(base: sqlite3.Connection, chemins: list[str], vu: bool) -> list[tuple]:
    """Marque ces titres et rend de quoi revenir en arrière (voir retablir). Ne valide pas : l'appelant le fait.

    Vu : la position s'efface, mais la date de dernière lecture ne bouge pas, car personne n'a rien regardé.
    À voir : la position et cette date s'effacent, le titre redevient comme neuf.
    """
    profil, maintenant = _profil(base), time.time()
    avant = []
    for debut in range(0, len(chemins), LOT):
        lot = chemins[debut:debut + LOT]
        avant += [tuple(ligne) for ligne in base.execute(
            "SELECT m.chemin, m.position, m.vu, m.lu_le, d.date FROM medias m LEFT JOIN dates_vu d ON d.chemin = m.chemin AND d.profil = ? "
            f"WHERE m.chemin IN ({', '.join('?' * len(lot))})", (profil, *lot))]
    changement = "vu = 1, position = 0" if vu else "vu = 0, position = 0, lu_le = 0"
    base.executemany(f"UPDATE medias SET {changement} WHERE chemin = ?", [(ligne[0],) for ligne in avant])
    _dater(base, profil, [ligne[0] for ligne in avant], maintenant)
    return avant


def retablir(base: sqlite3.Connection, avant: list[tuple]) -> None:
    """Rend à chaque titre l'état relevé par marquer, position comprise. Ne valide pas."""
    profil = _profil(base)
    for chemin, position, vu, lu_le, date in avant:
        base.execute("UPDATE medias SET position = ?, vu = ?, lu_le = ? WHERE chemin = ?", (position, vu, lu_le, chemin))
        base.execute("DELETE FROM dates_vu WHERE profil = ? AND chemin = ?", (profil, chemin))
        if date is not None:
            _dater(base, profil, [chemin], date)


def noter_lecture(base: sqlite3.Connection, chemins: list[str], fini: bool, date: float) -> None:
    """Suit une lecture : finie, le titre devient vu à cette date ; reprise d'un titre déjà vu, sa date d'avant est retenue.

    Sans ce second cas, revoir le début d'un film ferait passer son ancien « vu » pour plus récent
    qu'un « remettre à voir » fait entre-temps sur un autre poste.
    """
    profil = _profil(base)
    if fini:
        _dater(base, profil, chemins, date)
    else:
        base.executemany("INSERT OR IGNORE INTO dates_vu VALUES (?, ?, ?)", [(profil, chemin, date) for chemin in chemins])


# --- Profils et fichiers déplacés ---

def changer_de_profil(base: sqlite3.Connection, ancien: int, nouveau: int) -> None:
    """Le premier profil créé hérite de l'historique du poste ; le dernier retiré le lui rend."""
    base.execute("DELETE FROM dates_vu WHERE profil = ?", (nouveau,))
    base.execute("UPDATE dates_vu SET profil = ? WHERE profil = ?", (nouveau, ancien))


def suivre_deplacement(base: sqlite3.Connection, ancien_chemin: str, nouveau_chemin: str) -> None:
    """Les dates des « vu » suivent le fichier déplacé, pour tous les profils. Ne valide pas."""
    base.execute(f"UPDATE OR REPLACE dates_vu SET chemin = ? WHERE profil IN ({TOUS_LES_PROFILS}) AND chemin = ?", (nouveau_chemin, ancien_chemin))


def oublier_titre(base: sqlite3.Connection, chemin: str) -> None:
    """Efface les dates d'un titre oublié, pour tous les profils. Ne valide pas.

    Une date gardée seule serait nuisible : si le fichier revenait, le titre, rangé comme neuf, s'annoncerait aux autres
    postes « à voir » à cette ancienne date. Elle ne manque pas à la synchronisation, qui n'envoie que les titres présents en base.
    """
    base.execute(f"DELETE FROM dates_vu WHERE profil IN ({TOUS_LES_PROFILS}) AND chemin = ?", (chemin,))


def oublier_les_vus(base: sqlite3.Connection, condition: str, valeurs: tuple) -> None:
    """Avant de retirer une source : les dates de ses titres vus par le profil actif s'effacent. Ne valide pas.

    Le « vu » part avec le titre. Sa date seule, au retour de la source, ferait passer le titre pour remis à voir ce
    jour-là, et le « vu » d'un autre poste ne reviendrait pas. Restent les dates des titres remis à voir, toujours
    justes, et celles des profils au repos, dont l'état attend dans « suivis ».
    """
    base.execute(f"DELETE FROM dates_vu WHERE profil = ? AND chemin IN (SELECT chemin FROM medias WHERE vu = 1 AND {condition})",
                 (_profil(base), *valeurs))


# --- Synchronisation (voir synchro.py) ---

def dates(base: sqlite3.Connection) -> dict[str, float]:
    """La date du dernier changement de « vu » de chaque titre, pour le profil actif."""
    return {ligne["chemin"]: ligne["date"] for ligne in base.execute("SELECT chemin, date FROM dates_vu WHERE profil = ?", (_profil(base),))}


def exporter(base: sqlite3.Connection, cle_de) -> dict[str, list]:
    """{ clé portable : [vu, date] } des titres datés."""
    lignes = base.execute("SELECT m.chemin, m.vu, d.date FROM dates_vu d JOIN medias m ON m.chemin = d.chemin WHERE d.profil = ?", (_profil(base),))
    return {cle: [ligne["vu"], ligne["date"]] for ligne in lignes if (cle := cle_de(ligne["chemin"]))}


def retenir(base: sqlite3.Connection, chemin: str, vu: int, date: float) -> None:
    """Reprend d'un autre poste un « vu » plus récent. Ne valide pas.

    Une lecture commencée ici après le geste de l'autre poste garde sa position : elle est plus récente que lui.
    """
    base.execute("UPDATE medias SET vu = ? WHERE chemin = ?", (vu, chemin))
    base.execute("UPDATE medias SET position = 0, lu_le = CASE WHEN ? THEN lu_le ELSE 0 END WHERE chemin = ? AND lu_le <= ?", (vu, chemin, date))
    _dater(base, _profil(base), [chemin], date)
