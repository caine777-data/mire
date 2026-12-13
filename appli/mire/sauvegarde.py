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
    dossier.mkdir(parents=True, exist_ok=True)
    # On écrit sous un nom provisoire : une coupure en pleine copie ne laisse pas une sauvegarde tronquée.
    provisoire = cible.with_suffix(SUFFIXE_PARTIEL)
    provisoire.unlink(missing_ok=True)
    copie = sqlite3.connect(provisoire)
    try:
        with copie:
            base.backup(copie)
    finally:
        copie.close()
    provisoire.replace(cible)
    for ancienne in liste(dossier)[A_GARDER:]:
        ancienne["fichier"].unlink(missing_ok=True)
    return cible


def jour_en_clair(jour: date) -> str:
    """« 12 décembre 2026 » : la date telle qu'on la lit dans les Réglages."""
    return f"{jour.day} {MOIS[jour.month - 1]} {jour.year}"
