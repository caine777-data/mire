"""
Synchronisation entre postes par un dossier partagé (le NAS, en général).

Chaque poste garde sa propre base et dépose dans le dossier partagé UN fichier
qui lui appartient (`mire-<poste>.json`) : ses positions de lecture et ses
playlists. Il lit ceux des autres et retient, titre par titre, l'état le plus
récent. Aucun fichier n'est écrit par deux postes : rien ne peut se corrompre,
contrairement à une base SQLite ouverte par plusieurs postes sur un partage.

Limites connues : les horloges des postes doivent être à peu près à l'heure
(c'est la date de lecture qui départage) ; un titre se reconnaît par son rayon
et son chemin sous la source, donc les deux postes doivent ranger la même
source dans le même rayon.
"""

import json
import logging
import os
import socket
import sqlite3
import threading
import time
import unicodedata
import uuid
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot

from mire import etiquettes, profils, rangement, rangement_partage, temps, vus
from mire.langue import tr

journal = logging.getLogger(__name__)

FORMAT = 1                       # change si le contenu du fichier change de sens : un autre format est ignoré
PREFIXE_FICHIER = "mire-"
CLE_REGLAGE = "synchro_dossier"
DELAI_FERMETURE_S = 3            # à la fermeture, on n'attend pas plus longtemps un NAS qui ne répond pas
AVANCE_MAX_S = 24 * 3600         # une date de lecture plus d'un jour dans le futur vient d'une horloge folle : ignorée
DUREE_MAX_S = 30 * 24 * 3600    # aucun titre ne dure un mois : au-delà, le fichier de l'autre poste est abîmé ou trafiqué
TOLERANCE_S = 1                # deux dates à moins d'une seconde sont tenues pour le même enregistrement


# --- Reconnaître un même fichier d'un poste à l'autre ---

def _normaliser(chemin: str) -> str:
    # Le Mac rend les accents décomposés, Windows composés : sans cela « Amélie » ne se retrouverait pas.
    return unicodedata.normalize("NFC", chemin.replace("\\", "/")).casefold()


def sources_suivies(base: sqlite3.Connection) -> list[tuple[str, str]]:
    """Dossiers suivis, du plus long au plus court : une source rangée dans une autre l'emporte."""
    lignes = [(_normaliser(d["chemin"]).rstrip("/"), d["rayon"]) for d in base.execute("SELECT chemin, rayon FROM dossiers")]
    return sorted(lignes, key=lambda source: -len(source[0]))


def cle_portable(chemin: str, sources: list[tuple[str, str]]) -> str:
    """Nom d'un titre valable sur tous les postes : « rayon/chemin sous la source ».

    Le même partage s'appelle `\\\\NAS\\video`, `Z:\\` ou `/Volumes/video` selon le poste :
    seul ce qui suit la source est commun. Renvoie "" si le fichier n'est sous aucune source.
    """
    normal = _normaliser(chemin)
    for dossier, rayon in sources:
        if normal.startswith(dossier + "/"):
            return rayon.casefold() + "/" + normal[len(dossier) + 1:]
    return ""


def _rayon_donne(chemin: str, sources: list[tuple[str, str]]) -> str:
    """Le rayon du dossier donné à Mire qui contient ce fichier."""
    normal = _normaliser(chemin)
    return next((rayon for dossier, rayon in sources if normal.startswith(dossier + "/")), "")


def _index(base: sqlite3.Connection) -> dict[str, sqlite3.Row]:
    """Titres de ce poste, rangés par clé portable."""
    sources = sources_suivies(base)
    index = {}
    for ligne in base.execute("SELECT chemin, lu_le, vu FROM medias"):
        cle = cle_portable(ligne["chemin"], sources)
        if cle:
            index[cle] = ligne
    return index


# --- Ce que ce poste partage, et ce qu'il retient des autres ---

def exporter(base: sqlite3.Connection) -> dict:
    """État de ce poste : positions des titres déjà lus, playlists et étiquettes."""
    sources = sources_suivies(base)
    positions = {}
    for ligne in base.execute("SELECT chemin, position, duree, vu, lu_le FROM medias WHERE lu_le > 0"):
        cle = cle_portable(ligne["chemin"], sources)
        if cle:
            positions[cle] = [round(ligne["position"], 1), round(ligne["duree"], 1), ligne["vu"], ligne["lu_le"]]
    playlists = []
    for playlist in base.execute("SELECT id, cle, nom, modifie, regle FROM playlists WHERE cle != ''").fetchall():
        chemins = base.execute("SELECT chemin FROM elements WHERE playlist = ? ORDER BY rang", (playlist["id"],))
        titres = [cle for cle in (cle_portable(e["chemin"], sources) for e in chemins) if cle]
        playlists.append({"cle": playlist["cle"], "nom": playlist["nom"], "modifie": playlist["modifie"], "titres": titres,
                          # Une playlist par règles voyage par sa phrase, pas par ses titres : chaque poste la compose avec ses fichiers.
                          "regle": playlist["regle"]})
    # Les positions sont celles du profil actif ici (voir profils.py) : un autre poste ne les retient que s'il est
    # sur le profil du même prénom, sinon les reprises de l'un se mêleraient à celles de l'autre.
    return {"format": FORMAT, "profil": _profil_actif(base), "positions": positions, "playlists": playlists,
            "etiquettes": etiquettes.exporter(base, lambda chemin: cle_portable(chemin, sources)),
            # À part des positions : un poste plus ancien refuserait une position à cinq valeurs. Il ignore ces clés.
            "vus": vus.exporter(base, lambda chemin: cle_portable(chemin, sources)),
            "rangement": rangement_partage.exporter(base, lambda chemin: cle_portable(chemin, sources)),
            "playlists_retirees": {ligne["cle"]: ligne["date"] for ligne in base.execute("SELECT cle, date FROM playlists_retirees")}}


def _profil_actif(base: sqlite3.Connection) -> str:
    """Prénom du profil actif, en minuscules ; "" sur un poste sans profils (et pour un poste d'avant les profils)."""
    profil = profils.actif(base)
    return profil["nom"].casefold() if profil else ""


def _position_valide(entree) -> bool:
    """Vrai si l'entrée est « [position, durée, vu, lu_le] » : quatre nombres, une position dans la durée (0 : inconnue), « vu » à
    0 ou 1, lu_le pas plus tard que demain (une horloge déréglée, ou un fichier trafiqué, gagnerait sinon pour toujours).

    Chaque nombre est borné des deux côtés : JSON laisse passer l'infini et les entiers sans limite, que SQLite garderait
    ou refuserait au milieu de la reprise. « Pas un nombre » échoue à toute comparaison."""
    if not isinstance(entree, (list, tuple)) or len(entree) != 4:
        return False
    # bool est un entier en Python : « true » n'est pas un nombre ici.
    if any(isinstance(valeur, bool) or not isinstance(valeur, (int, float)) for valeur in entree):
        return False
    position, duree, vu, lu_le = entree
    return (0 <= duree <= DUREE_MAX_S and 0 <= position <= (duree + TOLERANCE_S if duree else DUREE_MAX_S) and vu in (0, 1)
            and 0 <= lu_le <= time.time() + AVANCE_MAX_S)


def integrer(base: sqlite3.Connection, etat: dict) -> int:
    """Retient de l'état d'un autre poste ce qui est plus récent qu'ici. Renvoie le nombre de changements.

    Les entrées mal formées ou datées dans le futur sont ignorées une à une (et comptées dans le journal) : les
    bonnes qui les accompagnent sont reprises. Si l'intégration de ce poste échoue
    malgré tout, elle est annulée en entier : un état à moitié repris vaudrait pire que pas d'état.
    """
    try:
        index = _index(base)
        changements = 0
        ignorees = 0
        meme_profil = etat.get("profil", "") == _profil_actif(base)
        # Une rubrique absente (poste d'une version plus ancienne) est vide ; d'un autre type que prévu, elle est ignorée.
        rubriques = {"positions": {}, "vus": {}, "playlists_retirees": {}, "playlists": [], "etiquettes": []}
        for nom, vide in rubriques.items():
            recue = etat.get(nom, vide)
            if isinstance(recue, type(vide)):
                rubriques[nom] = recue
            else:
                ignorees += 1
        positions = rubriques["positions"] if meme_profil else {}
        vus_recus = rubriques["vus"] if meme_profil else {}
        dates, changes, refusees = _integrer_vus(base, vus_recus, index)
        changements += changes
        ignorees += refusees
        for cle, entree in positions.items():
            if not _position_valide(entree):
                ignorees += 1
                continue
            position, duree, vu, lu_le = entree
            local = index.get(cle)
            if local is None:
                continue
            date_vu = dates.get(local["chemin"], 0)
            # Une lecture d'avant le dernier « vu » ou « remettre à voir » n'apprend plus rien.
            if lu_le <= local["lu_le"] + TOLERANCE_S or lu_le < date_vu:
                continue
            if cle in vus_recus:
                vu = 0      # ce poste date ses « vu » : ils viennent d'être repris par _integrer_vus
            base.execute(
                # La durée d'ici, quand elle est connue, vient du fichier lui-même : on la garde.
                "UPDATE medias SET position = ?, vu = MAX(vu, ?), lu_le = ?, duree = CASE WHEN duree > 0 THEN duree ELSE ? END WHERE chemin = ?",
                (position, vu, lu_le, duree, local["chemin"]),
            )
            changements += 1
        changements += _integrer_retraits(base, rubriques["playlists_retirees"])
        for playlist in rubriques["playlists"]:
            if not _playlist_valide(playlist):
                ignorees += 1
                continue
            changements += _integrer_playlist(base, playlist, index)
        datees = [ligne for ligne in rubriques["etiquettes"] if _etiquette_datee(ligne)]
        ignorees += len(rubriques["etiquettes"]) - len(datees)
        changements += etiquettes.integrer(base, datees, lambda cle: index[cle]["chemin"] if cle in index else "")
        base.commit()
    except (sqlite3.Error, ValueError, KeyError, TypeError, AttributeError, OverflowError) as erreur:
        base.rollback()
        journal.warning("Synchronisation : état du poste « %s » non repris, annulé (%r).", _nom_du_poste(etat), erreur)
        return 0
    if ignorees:
        journal.warning("Synchronisation : %d entrée(s) mal formée(s) ignorée(s) dans l'état du poste « %s ».", ignorees, _nom_du_poste(etat))
    return changements


def integrer_rangement(biblio, etat: dict) -> int:
    """Retient les corrections (« Corriger », « À ranger ») faites plus récemment sur l'autre poste. Tout ou rien, comme integrer."""
    if "rangement" not in etat:
        return 0        # poste d'une version plus ancienne
    sources = sources_suivies(biblio.base)
    try:
        changements, ignorees = rangement_partage.integrer(
            biblio, etat["rangement"], lambda chemin: cle_portable(chemin, sources), lambda chemin: _rayon_donne(chemin, sources), _date_valide)
        biblio.base.commit()
    except (sqlite3.Error, ValueError, KeyError, TypeError, AttributeError, OverflowError) as erreur:
        biblio.base.rollback()
        journal.warning("Synchronisation : corrections du poste « %s » non reprises, annulées (%r).", _nom_du_poste(etat), erreur)
        return 0
    if ignorees:
        journal.warning("Synchronisation : %d correction(s) mal formée(s) ignorée(s) dans l'état du poste « %s ».", ignorees, _nom_du_poste(etat))
    return changements


def _nom_du_poste(etat) -> str:
    """Nom lisible pour le journal, sans rien supposer d'un fichier qui peut être mal formé."""
    return str(etat.get("nom", "?")) if isinstance(etat, dict) else "?"


def _date_valide(date) -> bool:
    return isinstance(date, (int, float)) and not isinstance(date, bool) and 0 < date <= time.time() + AVANCE_MAX_S


def _date_locale(date: float) -> float:
    """Une date rangée ici, ou 0 si elle est folle : une version d'avant a pu retenir une playlist datée dans le futur,
    qu'aucun autre poste ne pourrait plus ni changer ni supprimer."""
    return date if _date_valide(date) else 0


def _playlist_valide(playlist) -> bool:
    """Vrai si la playlist d'un autre poste a les champs attendus et une date plausible."""
    return (isinstance(playlist, dict) and isinstance(playlist.get("cle"), str) and playlist["cle"] != ""
            and isinstance(playlist.get("nom"), str) and _date_valide(playlist.get("modifie"))
            and isinstance(playlist.get("titres"), list) and all(isinstance(titre, str) for titre in playlist["titres"]))


def _etiquette_datee(ligne) -> bool:
    """Vrai si la ligne est « [titre, nom, date, retirée] » avec une date plausible ; etiquettes.integrer juge le reste."""
    return isinstance(ligne, list) and len(ligne) == 4 and isinstance(ligne[0], str) and _date_valide(ligne[2])


def _integrer_vus(base: sqlite3.Connection, recus: dict, index: dict[str, sqlite3.Row]) -> tuple[dict[str, float], int, int]:
    """Reprend les « vu » changés plus récemment qu'ici, dans un sens comme dans l'autre : le dernier geste l'emporte.

    Rend les dates d'ici une fois à jour, le nombre de changements et celui des entrées refusées.
    """
    dates = vus.dates(base)
    changements = refusees = 0
    for cle, entree in recus.items():
        if not (isinstance(entree, (list, tuple)) and len(entree) == 2 and entree[0] in (0, 1) and _date_valide(entree[1])):
            refusees += 1
            continue
        local = index.get(cle)
        if local is None:
            continue
        vu, date = int(entree[0]), entree[1]
        # Vu ici avant que Mire ne date ce geste : la dernière lecture en tient lieu.
        if date <= dates.get(local["chemin"], local["lu_le"] if local["vu"] else 0):
            continue
        vus.retenir(base, local["chemin"], vu, date)
        dates[local["chemin"]] = date
        changements += vu != local["vu"]
    return dates, changements, refusees


def _integrer_retraits(base: sqlite3.Connection, retraits: dict) -> int:
    """Supprime les playlists supprimées sur un autre poste, sauf si elles ont été changées ici depuis."""
    changements = 0
    for cle, date in retraits.items():
        if not _date_valide(date):
            continue
        locale = base.execute("SELECT id, modifie FROM playlists WHERE cle = ?", (cle,)).fetchone()
        if locale is not None:
            if _date_locale(locale["modifie"]) > date:
                continue
            base.execute("DELETE FROM elements WHERE playlist = ?", (locale["id"],))
            base.execute("DELETE FROM playlists WHERE id = ?", (locale["id"],))
            changements += 1
        # Retenu ici aussi : un troisième poste peut n'avoir que celui-ci pour l'apprendre.
        base.execute("INSERT INTO playlists_retirees VALUES (?, ?) ON CONFLICT (cle) DO UPDATE SET date = MAX(date, excluded.date)", (cle, date))
    return changements


def _integrer_playlist(base: sqlite3.Connection, playlist: dict, index: dict[str, sqlite3.Row]) -> int:
    regle = playlist.get("regle", "") if isinstance(playlist.get("regle", ""), str) else ""
    chemins = [index[cle]["chemin"] for cle in playlist["titres"] if cle in index]
    if playlist["titres"] and not chemins and not regle:
        return 0    # aucun de ses titres n'existe sur ce poste : une playlist vide n'apprendrait rien
    retrait = base.execute("SELECT date FROM playlists_retirees WHERE cle = ?", (playlist["cle"],)).fetchone()
    if retrait is not None:
        if playlist["modifie"] <= retrait["date"]:
            return 0    # supprimée ici depuis : l'autre poste ne le sait pas encore
        base.execute("DELETE FROM playlists_retirees WHERE cle = ?", (playlist["cle"],))
    locale = base.execute("SELECT id, modifie FROM playlists WHERE cle = ?", (playlist["cle"],)).fetchone()
    if locale is not None and playlist["modifie"] <= _date_locale(locale["modifie"]) + TOLERANCE_S:
        return 0
    if locale is None:
        identifiant = base.execute(
            "INSERT INTO playlists (nom, cle, modifie, regle) VALUES (?, ?, ?, ?)", (playlist["nom"], playlist["cle"], playlist["modifie"], regle)
        ).lastrowid
    else:
        identifiant = locale["id"]
        # La date reprise est celle de l'autre poste : ce poste n'a rien modifié lui-même.
        base.execute("UPDATE playlists SET nom = ?, modifie = ?, regle = ? WHERE id = ?", (playlist["nom"], playlist["modifie"], regle, identifiant))
        base.execute("DELETE FROM elements WHERE playlist = ?", (identifiant,))
    base.executemany("INSERT INTO elements VALUES (?, ?, ?)", [(identifiant, rang, chemin) for rang, chemin in enumerate(chemins)])
    return 1


# --- Fichiers du dossier partagé ---

# Un seul dépôt à la fois dans ce processus : la synchronisation de l'ouverture (fil de fond) et le dépôt
# de la fermeture passent par le même fichier provisoire. Sans verrou, une appli fermée aussitôt ouverte
# voyait le second remplacement échouer (fichier provisoire déjà parti) et l'état final n'était pas déposé.
_VERROU_DEPOT = threading.Lock()


def ecrire_etat(dossier: Path, poste: str, etat: dict) -> None:
    """Dépose le fichier de ce poste. Lève OSError si le dossier ne répond pas."""
    cible = dossier / f"{PREFIXE_FICHIER}{poste}.json"
    provisoire = cible.with_suffix(".tmp")
    with _VERROU_DEPOT:
        provisoire.write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")
        # Remplacement d'un seul geste : un autre poste ne lit jamais un fichier à moitié écrit.
        os.replace(provisoire, cible)


def lire_etats(dossier: Path, poste: str) -> list[dict]:
    """États déposés par les autres postes. Lève OSError si le dossier ne répond pas."""
    etats = []
    for fichier in sorted(dossier.glob(PREFIXE_FICHIER + "*.json")):
        if fichier.stem == PREFIXE_FICHIER + poste:
            continue
        try:
            etat = json.loads(fichier.read_text(encoding="utf-8"))
        except (OSError, ValueError) as erreur:
            journal.warning("Synchronisation : %s illisible (%s).", fichier.name, erreur)
            continue
        if isinstance(etat, dict) and etat.get("format") == FORMAT:
            etats.append(etat)
    return etats


def identifiant_du_poste(dossier_donnees: Path) -> str:
    """Identifiant propre à ce poste, tiré une fois. Il n'est pas dans la sauvegarde : restaurer
    celle d'un autre poste ne doit pas faire écrire deux postes dans le même fichier."""
    fiche = dossier_donnees / "poste.json"
    try:
        return json.loads(fiche.read_text(encoding="utf-8"))["poste"]
    except (OSError, ValueError, KeyError):
        poste = uuid.uuid4().hex[:12]
        fiche.write_text(json.dumps({"poste": poste}), encoding="utf-8")
        return poste


class Synchro(QObject):
    """Lance la synchronisation à l'ouverture, à la demande et à la fermeture, sans jamais figer l'interface."""

    change = Signal()
    _lus = Signal(list)          # états des autres postes, lus par le fil de fond
    _echec = Signal(str)

    def __init__(self, bibliotheque, reglages, dossier_donnees: Path, parent=None) -> None:
        super().__init__(parent)
        self._bibliotheque = bibliotheque
        self._reglages = reglages
        self._poste = identifiant_du_poste(dossier_donnees)
        self._etats: list[dict] = []     # gardés pour être relus quand un parcours ajoute des titres
        self._message = ""
        self._en_cours = False
        bibliotheque.est_synchronisee = lambda: self._dossier() is not None
        self._lus.connect(self._retenir)
        self._echec.connect(self._dire)
        # Un parcours qui se termine a pu ajouter des titres dont un autre poste connaît déjà la position.
        bibliotheque.parcoursFini.connect(lambda *_: self._appliquer(silencieux=True))
        QTimer.singleShot(0, self.synchroniser)

    def _dossier(self) -> Path | None:
        chemin = self._reglages.valeur(CLE_REGLAGE)
        return Path(chemin) if chemin else None

    def _a_deposer(self) -> dict:
        etat = exporter(self._bibliotheque.base)
        etat.update(poste=self._poste, nom=socket.gethostname(), ecrit_le=time.time())
        return etat

    @Property(str, notify=change)
    def message(self) -> str:
        return self._message

    @Property(str, notify=change)
    def dossier(self) -> str:
        return self._reglages.valeur(CLE_REGLAGE) or ""

    @Slot(QUrl)
    def choisirDossier(self, adresse: QUrl) -> None:
        self._reglages.regler(CLE_REGLAGE, adresse.toLocalFile())
        self.synchroniser()

    @Slot()
    def arreter(self) -> None:
        """Ce poste ne synchronise plus. Le fichier déjà déposé reste : les autres postes gardent ce qu'ils en ont retenu."""
        self._reglages.regler(CLE_REGLAGE, "")
        self._etats = []
        self._dire("")

    @Slot()
    def synchroniser(self) -> None:
        dossier = self._dossier()
        if dossier is None:
            return
        etat = self._a_deposer()    # la base ne se lit que depuis le fil d'interface
        self._dire(tr("synchro", "Synchronisation en cours…"))

        def echanger() -> None:
            # Dans un fil à part : un NAS endormi peut faire attendre plusieurs dizaines de secondes.
            try:
                ecrire_etat(dossier, self._poste, etat)
                self._lus.emit(lire_etats(dossier, self._poste))
            except OSError:
                self._echec.emit(tr("synchro", "Le dossier de synchronisation ne répond pas. Mire réessaiera à la prochaine ouverture."))

        threading.Thread(target=echanger, daemon=True).start()

    @Slot(list)
    def _retenir(self, etats: list) -> None:
        self._etats = etats
        self._appliquer(silencieux=False)

    def _appliquer(self, silencieux: bool) -> None:
        if self._en_cours:
            return      # conclure un rangement annonce un parcours fini, qui rappelle cette fonction
        corrections = sum(integrer_rangement(self._bibliotheque, etat) for etat in self._etats)
        changements = corrections + sum(integrer(self._bibliotheque.base, etat) for etat in self._etats)
        if corrections:
            self._en_cours = True
            try:
                rangement.conclure_des_corrections_recues(self._bibliotheque)
            finally:
                self._en_cours = False
        if changements > corrections:       # conclure a déjà tout relu
            self._bibliotheque.relire_tout()
            self._bibliotheque.etiquettesChanged.emit()
        if silencieux:
            return
        noms = ", ".join(sorted(_nom_du_poste(etat) for etat in self._etats))
        maintenant = time.localtime()
        heure = temps.heure_au_cadran(maintenant.tm_hour * temps.MINUTES_PAR_HEURE + maintenant.tm_min)
        if not self._etats:
            self._dire(tr("synchro", "Synchronisé à {}. Aucun autre poste n'a encore déposé son état dans ce dossier.").format(heure))
        else:
            self._dire(tr("synchro", "Synchronisé à {heure} avec {postes} : %n changement(s) repris.", "", changements).format(heure=heure, postes=noms))

    @Slot(str)
    def _dire(self, message: str) -> None:
        self._message = message
        self.change.emit()

    def fermer(self) -> None:
        """Dépose l'état final. À appeler avant la fermeture de la bibliothèque."""
        dossier = self._dossier()
        if dossier is None:
            return
        etat = self._a_deposer()

        def deposer() -> None:
            try:
                ecrire_etat(dossier, self._poste, etat)
            except OSError as erreur:
                journal.warning("Synchronisation : état final non déposé (%s).", erreur)

        fil = threading.Thread(target=deposer, daemon=True)
        fil.start()
        fil.join(DELAI_FERMETURE_S)
