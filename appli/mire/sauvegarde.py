"""
Sauvegarde automatique de la base, sans Qt.

Positions de lecture, étiquettes, playlists, génériques marqués et fiches
choisies à la main sont du travail qu'on ne peut pas refaire. Une copie de la
base est donc rangée à côté d'elle, une par jour où Mire est lancé, et les plus
anciennes sont effacées. La copie passe par SQLite lui-même (backup) : elle
est cohérente même si une écriture est en cours.

Chaque copie est contrôlée avant d'être gardée : une base abîmée s'ouvre
souvent encore, et sans ce contrôle ses copies chasseraient en quelques
jours les dernières bonnes. Pour la même raison, on garde aussi une copie
par semaine et par mois : un dégât remarqué tard reste rattrapable.
"""

import sqlite3
from datetime import date, datetime
from pathlib import Path

from mire import temps
from mire.langue import tr

DOSSIER = "sauvegardes"
PREFIXE = "mire-"
SUFFIXE = ".sqlite"
SUFFIXE_PARTIEL = ".partiel"    # une copie interrompue ne doit jamais passer pour une sauvegarde
FORMAT_JOUR = "%Y-%m-%d"
A_GARDER = 5                    # les copies les plus récentes, quelles que soient leurs dates
SEMAINES_GARDEES = 3            # en plus : la dernière copie de chacune des dernières semaines où Mire a servi
MOIS_GARDES = 3                 # et la dernière de chacun des derniers mois
# Une copie qui échoue au contrôle : une seule, remplacée à chaque fois, gardée pour un éventuel dépannage.
NOM_COPIE_ABIMEE = "copie-abimee.sqlite"
# La base telle qu'elle était juste avant la dernière restauration : une seule, remplacée à chaque restauration.
# Son nom n'a pas de date : la liste des sauvegardes du jour ne la compte pas et ne l'efface pas.
NOM_AVANT_RESTAURATION = "avant-restauration.sqlite"
TABLES_ATTENDUES = frozenset({"medias", "playlists", "dossiers"})    # sans elles, ce n'est pas une base de Mire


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


class CopieAbimee(sqlite3.DatabaseError):
    """La copie du jour ne passe pas le contrôle de SQLite : la base en cours est sans doute abîmée."""


def jours_a_garder(jours: list[date]) -> set[date]:
    """Parmi ces jours de sauvegarde, ceux qu'on garde : les plus récents, puis un par semaine et un par mois."""
    du_plus_recent = sorted(jours, reverse=True)
    gardes = set(du_plus_recent[:A_GARDER])
    periodes = ((lambda jour: tuple(jour.isocalendar())[:2], SEMAINES_GARDEES), (lambda jour: (jour.year, jour.month), MOIS_GARDES))
    for periode_de, combien in periodes:
        vues: list[tuple] = []
        for jour in du_plus_recent:
            if periode_de(jour) in vues:
                continue
            if len(vues) == combien:
                break
            # Le premier jour rencontré d'une période est sa copie la plus récente.
            vues.append(periode_de(jour))
            gardes.add(jour)
    return gardes


def faire(base: sqlite3.Connection, dossier: Path, jour: date) -> Path | None:
    """Copie la base si ce jour n'a pas encore sa sauvegarde, puis efface celles qu'on ne garde plus.

    Rend le fichier écrit, ou None si la sauvegarde du jour existait déjà.
    Lève OSError ou sqlite3.Error si la copie échoue, CopieAbimee si elle ne passe pas le contrôle :
    à l'appelant de décider. Dans les deux cas, aucune ancienne sauvegarde n'est effacée.
    """
    cible = dossier / f"{PREFIXE}{jour.strftime(FORMAT_JOUR)}{SUFFIXE}"
    if cible.is_file():
        return None
    _copier(base, cible)
    if defaut := defaut_de(cible):
        # Sortie du rang des sauvegardes : elle ne doit ni être proposée, ni pousser une bonne copie dehors.
        cible.replace(dossier / NOM_COPIE_ABIMEE)
        raise CopieAbimee(f"la copie du jour est mise de côté ({defaut})")
    presentes = liste(dossier)
    gardes = jours_a_garder([sauvegarde["jour"] for sauvegarde in presentes])
    for ancienne in presentes:
        if ancienne["jour"] not in gardes:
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


def copier_et_controler(base: sqlite3.Connection, cible: Path) -> None:
    """Remplace une sauvegarde par une neuve, une fois celle-ci écrite à côté et contrôlée.

    L'ancienne reste intacte jusqu'au dernier moment : une clé retirée ou un disque plein ne coûte que la copie en cours.
    Lève OSError ou sqlite3.Error si la copie échoue, CopieAbimee si elle ne passe pas le contrôle.
    """
    provisoire = cible.with_name(cible.stem + "-nouvelle" + SUFFIXE)
    try:
        _copier(base, provisoire)
        if defaut := defaut_de(provisoire):
            raise CopieAbimee(defaut)
        provisoire.replace(cible)
    finally:
        for reste in (provisoire, provisoire.with_suffix(SUFFIXE_PARTIEL)):
            try:
                reste.unlink(missing_ok=True)
            except OSError:
                pass        # le disque de la sauvegarde n'est plus là : la première erreur est celle à dire


def garder_avant_restauration(base: sqlite3.Connection, dossier: Path) -> Path:
    """Met de côté la base en cours avant qu'une restauration l'écrase. Lève OSError ou sqlite3.Error en cas d'échec."""
    cible = dossier / NOM_AVANT_RESTAURATION
    _copier(base, cible)
    return cible


def defaut_de(fichier: Path, revision_max: int | None = None) -> str:
    """Pourquoi ce fichier ne peut pas être restauré, en clair pour l'utilisateur ; "" s'il est bon.

    revision_max : la révision de base la plus récente que cette version sait lire (PRAGMA user_version).
    Sans elle, la révision n'est pas contrôlée (copie du jour, faite par cette version même).
    Ouvert en lecture seule : contrôler une sauvegarde ne doit jamais la modifier.
    """
    try:
        source = sqlite3.connect(f"{fichier.resolve().as_uri()}?mode=ro", uri=True)
    except sqlite3.Error:
        return tr("sauvegarde", "Ce fichier ne s'ouvre pas.")
    try:
        etat = source.execute("PRAGMA quick_check").fetchone()
        tables = {ligne[0] for ligne in source.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        revision = source.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.Error:
        return tr("sauvegarde", "Ce fichier n'est pas une base lisible : il est peut-être incomplet.")
    finally:
        source.close()
    if etat is None or etat[0] != "ok":
        return tr("sauvegarde", "Cette sauvegarde est abîmée.")
    if not TABLES_ATTENDUES <= tables:
        return tr("sauvegarde", "Ce fichier n'est pas une bibliothèque de Mire.")
    if revision_max is not None and revision > revision_max:
        return tr("sauvegarde", "Cette sauvegarde vient d'une version plus récente de Mire : installez-la pour la restaurer.")
    return ""


def jour_en_clair(jour: date) -> str:
    """« 12 décembre 2026 » : la date telle qu'on la lit dans les Réglages."""
    return temps.date_dite(jour)
