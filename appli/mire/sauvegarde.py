"""
Sauvegarde automatique de la base, sans Qt.

Positions de lecture, étiquettes, playlists, génériques marqués et fiches
choisies à la main sont du travail qu'on ne peut pas refaire. Une copie de la
base est donc rangée à côté d'elle, une par jour où Mire est lancé, et les plus
anciennes sont effacées. La copie passe par SQLite lui-même (backup) : elle
est cohérente même si une écriture est en cours.
"""

import sqlite3
from datetime import date, datetime
from pathlib import Path

DOSSIER = "sauvegardes"
PREFIXE = "mire-"
SUFFIXE = ".sqlite"
SUFFIXE_PARTIEL = ".partiel"    # une copie interrompue ne doit jamais passer pour une sauvegarde
FORMAT_JOUR = "%Y-%m-%d"
A_GARDER = 5
# La base telle qu'elle était juste avant la dernière restauration : une seule, remplacée à chaque restauration.
# Son nom n'a pas de date : la liste des sauvegardes du jour ne la compte pas et ne l'efface pas.
NOM_AVANT_RESTAURATION = "avant-restauration.sqlite"
TABLES_ATTENDUES = frozenset({"medias", "playlists", "dossiers"})    # sans elles, ce n'est pas une base de Mire
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def liste(dossier: Path) -> list[dict]:
    """Les sauvegardes présentes, la plus récente d'abord : {"fichier": Path, "jour": date}."""
    trouvees = []
    for fichier in dossier.glob(f"{PREFIXE}*{SUFFIXE}"):
        try:
            jour = datetime.strptime(fichier.name[len(PREFIXE):-len(SUFFIXE)], FORMAT_JOUR).date()
        except ValueError:
            # Un fichier au nom voisin mais sans date lisible n'est pas à nous : on n'y touche pas.
            continue
        trouvees.append({"fichier": fichier, "jour": jour})
    return sorted(trouvees, key=lambda s: s["jour"], reverse=True)


def faire(base: sqlite3.Connection, dossier: Path, jour: date) -> Path | None:
    """Copie la base si ce jour n'a pas encore sa sauvegarde, puis efface les plus anciennes.

    Rend le fichier écrit, ou None si la sauvegarde du jour existait déjà.
    Lève OSError ou sqlite3.Error si la copie échoue : à l'appelant de décider.
    """
    cible = dossier / f"{PREFIXE}{jour.strftime(FORMAT_JOUR)}{SUFFIXE}"
    if cible.is_file():
        return None
    _copier(base, cible)
    for ancienne in liste(dossier)[A_GARDER:]:
        ancienne["fichier"].unlink(missing_ok=True)
    return cible


def _copier(base: sqlite3.Connection, cible: Path) -> None:
    """Copie la base vers ce fichier, sous un nom provisoire d'abord : une coupure ne laisse pas une copie tronquée."""
    cible.parent.mkdir(parents=True, exist_ok=True)
    provisoire = cible.with_suffix(SUFFIXE_PARTIEL)
    provisoire.unlink(missing_ok=True)
    copie = sqlite3.connect(provisoire)
    try:
        with copie:
            base.backup(copie)
    finally:
        copie.close()
    provisoire.replace(cible)


def garder_avant_restauration(base: sqlite3.Connection, dossier: Path) -> Path:
    """Met de côté la base en cours avant qu'une restauration l'écrase. Lève OSError ou sqlite3.Error en cas d'échec."""
    cible = dossier / NOM_AVANT_RESTAURATION
    _copier(base, cible)
    return cible


def defaut_de(fichier: Path) -> str:
    """Pourquoi ce fichier ne peut pas être restauré, en clair pour l'utilisateur ; "" s'il est bon.

    Ouvert en lecture seule : contrôler une sauvegarde ne doit jamais la modifier.
    """
    try:
        source = sqlite3.connect(f"{fichier.resolve().as_uri()}?mode=ro", uri=True)
    except sqlite3.Error:
        return "Ce fichier ne s'ouvre pas."
    try:
        etat = source.execute("PRAGMA quick_check").fetchone()
        tables = {ligne[0] for ligne in source.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    except sqlite3.Error:
        return "Ce fichier n'est pas une base lisible : il est peut-être incomplet."
    finally:
        source.close()
    if etat is None or etat[0] != "ok":
        return "Cette sauvegarde est abîmée."
    if not TABLES_ATTENDUES <= tables:
        return "Ce fichier n'est pas une bibliothèque de Mire."
    return ""


def jour_en_clair(jour: date) -> str:
    """« 12 décembre 2026 » : la date telle qu'on la lit dans les Réglages."""
    return f"{jour.day} {MOIS[jour.month - 1]} {jour.year}"
