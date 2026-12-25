"""
Sauvegarde, restauration et playlists en fichiers, côté bibliothèque.

La copie d'une base et le choix des sauvegardes automatiques sont dans sauvegarde.py ; ce module recopie une
base par-dessus la base ouverte, relit tout, et lit ou écrit les listes .m3u8. Aucun import Qt : les adresses
choisies à l'écran sont converties en chemins par les slots de la bibliothèque, passée en paramètre.
"""

import json
import logging
import shutil
import sqlite3
import time
from pathlib import Path
from typing import TYPE_CHECKING

from mire import playlists, sauvegarde, schema
from mire.constantes import FICHE_CHOISIE, FICHE_TROUVEE
from mire.fichiers import remplacer_texte
from mire.langue import tr
from mire.schema import REVISION_COURANTE

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

NOM_SAUVEGARDE = "Sauvegarde Mire"
journal = logging.getLogger(__name__)


def sauvegarder(biblio: "Bibliotheque", dossier: Path) -> str:
    """Copie la bibliothèque et les réglages dans « Sauvegarde Mire » sous le dossier choisi. Rend un message pour l'écran."""
    cible = dossier / NOM_SAUVEGARDE
    try:
        cible.mkdir(parents=True, exist_ok=True)
        biblio._base.commit()
        # Copie par SQLite lui-même : cohérente même si un parcours écrit au même moment.
        copie = sqlite3.connect(cible / "mire.sqlite")
        with copie:
            biblio._base.backup(copie)
        copie.close()
        reglages = biblio._dossier_donnees / "reglages.json"
        if reglages.is_file():
            shutil.copy2(reglages, cible / "reglages.json")
    except (OSError, sqlite3.Error) as erreur:
        return tr("sauvegarde_base", "La sauvegarde a échoué : {}").format(erreur)
    return tr("sauvegarde_base", "Sauvegarde faite dans {}").format(cible)


def restaurer(biblio: "Bibliotheque", source: Path) -> str:
    """Remplace la bibliothèque et les réglages par ceux d'une sauvegarde. Les vignettes se refont seules."""
    if not (source / "mire.sqlite").is_file():
        source = source / NOM_SAUVEGARDE
    if not (source / "mire.sqlite").is_file():
        return tr("sauvegarde_base", "Ce dossier ne contient pas de sauvegarde de Mire.")
    return reprendre_base(biblio, source / "mire.sqlite", source / "reglages.json", autre_poste=True)


def sauvegardes_auto(biblio: "Bibliotheque") -> list[dict]:
    """Les sauvegardes automatiques, la plus récente d'abord, pour la page Réglages : fichier et jour en clair."""
    dossier = biblio._dossier_donnees / sauvegarde.DOSSIER
    connues = [{"fichier": str(s["fichier"]), "jour": sauvegarde.jour_en_clair(s["jour"])} for s in sauvegarde.liste(dossier)]
    # En tête : la base d'avant la dernière restauration, pour revenir sur une restauration malheureuse.
    avant = dossier / sauvegarde.NOM_AVANT_RESTAURATION
    return ([{"fichier": str(avant), "jour": tr("sauvegarde_base", "moment d'avant la dernière restauration")}] if avant.is_file() else []) + connues


def revenir_a_sauvegarde(biblio: "Bibliotheque", fichier: str) -> str:
    """Remplace la bibliothèque par une sauvegarde automatique. Les réglages ne changent pas."""
    # On ne relit que ce que la liste a montré : pas un fichier quelconque passé par l'interface.
    if fichier not in {s["fichier"] for s in sauvegardes_auto(biblio)}:
        return tr("sauvegarde_base", "Cette sauvegarde n'existe plus.")
    return reprendre_base(biblio, Path(fichier), None, autre_poste=False)


def lire_reglages(fichier: Path | None) -> str | None:
    """Le texte d'un fichier de réglages s'il est bien formé, "" s'il est abîmé, None s'il n'y en a pas.

    Contrôlé avant d'être repris : un fichier illisible ferait repartir Mire sur ses valeurs d'usine, et les
    réglages de ce poste seraient perdus pour rien.
    """
    if fichier is None or not fichier.is_file():
        return None
    try:
        texte = fichier.read_text(encoding="utf-8-sig")
        return texte if isinstance(json.loads(texte), dict) else ""
    except (OSError, ValueError):       # ValueError couvre le JSON abîmé et un mauvais encodage
        return ""


def _avec_la_langue_du_poste(texte: str, en_cours: str | None) -> str:
    """Ces réglages, avec la langue de ce poste et celle de ses fiches : une sauvegarde faite ailleurs, ou avant un changement de langue, ne les défait pas."""
    try:
        repris, actuels = json.loads(texte), json.loads(en_cours or "{}")
        general = repris.setdefault("general", {})
        for cle in ("langue", "langue_fiches"):
            general.pop(cle, None)
            if cle in actuels.get("general", {}):
                general[cle] = actuels["general"][cle]
    except (ValueError, AttributeError):        # réglages abîmés : Reglages les mettra de côté à la relecture
        return texte
    return json.dumps(repris, ensure_ascii=False, indent=1)


def reprendre_reglages(biblio: "Bibliotheque", texte: str) -> bool:
    """Met ces réglages à la place de ceux du poste. Faux s'ils sont abîmés ou n'ont pas pu être écrits."""
    if not texte:
        return False
    fichier = biblio._dossier_donnees / "reglages.json"
    try:
        remplacer_texte(fichier, _avec_la_langue_du_poste(texte, lire_reglages(fichier)))
    except OSError as erreur:
        journal.warning("Réglages de la sauvegarde non repris : %s", erreur)
        return False
    return True


def _oublier_images_absentes(base: sqlite3.Connection) -> None:
    """Les images que ce poste n'a pas (la sauvegarde vient d'un autre) sont à refaire ; les autres restent.

    Une image tirée du fichier revient par la sonde. Une jaquette de TMDB, elle, ne revient qu'avec sa fiche : sans effacer
    la date de celle-ci, films et séries restaient sans jaquette jusqu'au rafraîchissement, des mois plus tard.
    Une affiche posée près de la vidéo (« affiche = 1 ») se relit au parcours : elle n'est pas touchée.
    """
    refaire_la_fiche = f"fiche_le = CASE WHEN fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE}) THEN 0 ELSE fiche_le END"
    for colonne, condition, suite in (("vignette", "affiche = 0", f"sonde = 0, {refaire_la_fiche}"), ("affiche_serie", "1", refaire_la_fiche)):
        images = [i for (i,) in base.execute(f"SELECT DISTINCT {colonne} FROM medias WHERE {condition} AND {colonne} != ''")]
        # Par une table et non image par image : sur un autre poste elles manquent toutes, et chacune relirait toute la base.
        base.execute("CREATE TEMP TABLE images_absentes (image TEXT PRIMARY KEY)")
        base.executemany("INSERT INTO images_absentes VALUES (?)", [(image,) for image in images if not Path(image).is_file()])
        base.execute(f"UPDATE medias SET {colonne} = '', {suite} WHERE {condition} AND {colonne} IN (SELECT image FROM images_absentes)")
        base.execute("DROP TABLE images_absentes")


def reprendre_base(biblio: "Bibliotheque", fichier_base: Path, fichier_reglages: Path | None, autre_poste: bool) -> str:
    """Recopie une base sauvegardée par-dessus la base ouverte, puis relit tout. Rend un message pour l'écran.

    Rien n'est écrasé avant deux précautions : la source est contrôlée (une base étrangère ou tronquée
    est refusée), et la base en cours est mise de côté, pour pouvoir revenir en arrière.
    """
    defaut = sauvegarde.defaut_de(fichier_base, REVISION_COURANTE)
    if defaut:
        return tr("sauvegarde_base", "{} Rien n'a été changé.").format(defaut)
    dossier_sauvegardes = biblio._dossier_donnees / sauvegarde.DOSSIER
    # Revenir à la base d'avant restauration : on ne peut pas la remplacer pendant qu'on la relit.
    if fichier_base != dossier_sauvegardes / sauvegarde.NOM_AVANT_RESTAURATION:
        try:
            biblio._base.commit()
            sauvegarde.garder_avant_restauration(biblio._base, dossier_sauvegardes)
        except (OSError, sqlite3.Error) as erreur:
            journal.warning("Copie avant restauration impossible : %s", erreur)
            return tr("sauvegarde_base", "La bibliothèque en cours n'a pas pu être mise de côté (disque plein ?). Rien n'a été changé.")
    try:
        copie = sqlite3.connect(fichier_base)
        try:
            with biblio._base:
                copie.backup(biblio._base)
        finally:
            copie.close()
    except (OSError, sqlite3.Error) as erreur:
        return tr("sauvegarde_base", "La restauration a échoué : {}").format(erreur)
    try:
        schema.preparer_schema(biblio)
        biblio._oublier_morceaux()
    except sqlite3.Error as erreur:
        # La base est déjà recopiée : on le dit, et la base d'avant reste proposée dans les Réglages.
        journal.exception("Mise à niveau de la sauvegarde restaurée impossible")
        return tr("sauvegarde_base", "La sauvegarde a été recopiée mais n'a pas pu être mise à niveau ({}). "
                                     "Revenez au moment d'avant la restauration, dans Réglages, Bibliothèque.").format(erreur)
    if autre_poste:
        _oublier_images_absentes(biblio._base)
    biblio._base.commit()
    for ligne in biblio._base.execute("SELECT chemin FROM medias WHERE sonde = 0").fetchall():
        biblio._file_sondes.put(ligne["chemin"])
    reglages = lire_reglages(fichier_reglages)
    reglages_repris = reglages is None or reprendre_reglages(biblio, reglages)
    biblio._playlist_ouverte = 0
    biblio._parcours_en_cours: set[str] = set()   # dossiers dont le parcours n'est pas fini (un NAS éteint répond très tard)
    biblio._dernier_parcours = time.time()
    biblio._recharger()
    biblio._charger_playlists()
    playlists.charger_elements(biblio)
    biblio.dossiersChanged.emit()
    biblio.restauree.emit()
    return tr("sauvegarde_base", "Sauvegarde restaurée.") if reglages_repris else (
        tr("sauvegarde_base", "Sauvegarde restaurée, sauf les réglages : leur fichier n'a pas pu être repris. Ceux de ce poste sont gardés."))


def nom_de_fichier(nom: str, pris: set[str]) -> str:
    """Un nom de fichier pour cette playlist, différent de ceux déjà pris (« Rock_Pop », puis « Rock_Pop (2) »)."""
    propre = "".join(c if c not in '<>:"/\\|?*' else "_" for c in nom).strip() or "playlist"
    candidat, rang = propre, 1
    # Windows et macOS ne distinguent pas les majuscules : « Rock » et « rock » s'écraseraient aussi.
    while candidat.casefold() in pris:
        rang += 1
        candidat = f"{propre} ({rang})"
    pris.add(candidat.casefold())
    return candidat


def exporter_playlists(biblio: "Bibliotheque", dossier: Path) -> str:
    """Écrit une liste .m3u8 par playlist : le format que lisent VLC, Kodi et la plupart des lecteurs."""
    playlists = biblio._base.execute("SELECT id, nom FROM playlists ORDER BY nom, id").fetchall()
    pris: set[str] = set()
    try:
        for playlist in playlists:
            chemins = biblio.chemins_de_playlist(playlist["id"])
            (dossier / f"{nom_de_fichier(playlist['nom'], pris)}.m3u8").write_text("#EXTM3U\n" + "\n".join(chemins) + "\n", encoding="utf-8")
    except OSError as erreur:
        return tr("sauvegarde_base", "L'export a échoué : {}").format(erreur)
    return tr("sauvegarde_base", "%n playlist(s) écrite(s) dans {}", "", len(playlists)).format(dossier)


def importer_playlist(biblio: "Bibliotheque", fichier: Path) -> str:
    """Crée une playlist à partir d'un fichier .m3u ou .m3u8. Seuls les titres déjà connus de Mire sont repris."""
    try:
        lignes = fichier.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError as erreur:
        return tr("sauvegarde_base", "Ce fichier n'a pas pu être lu : {}").format(erreur)
    connus = {ligne["chemin"] for ligne in biblio._base.execute("SELECT chemin FROM medias")}
    # Les chemins relatifs d'une liste se lisent depuis le dossier de la liste.
    candidats = [ligne.strip() for ligne in lignes if ligne.strip() and not ligne.startswith("#")]
    chemins = [c if c in connus else str(fichier.parent / c) for c in candidats]
    chemins = [c for c in chemins if c in connus]
    if not chemins:
        return tr("sauvegarde_base", "Aucun titre de cette liste n'est dans votre bibliothèque.")
    identifiant = biblio.creerPlaylist(fichier.stem)
    playlists.ecrire_elements(biblio, chemins)
    return tr("sauvegarde_base", "Playlist « {nom} » créée : %n titre(s) sur {total}.", "", len(chemins)).format(nom=fichier.stem, total=len(candidats))
