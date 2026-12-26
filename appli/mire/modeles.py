"""
Modèles de liste Qt : les médias d'une grille ou d'une rangée, et les playlists.

Ils ne font qu'afficher ce que la bibliothèque leur donne ; ils ne touchent jamais à la base.
"""

import sqlite3

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, QUrl, Signal, Slot

from mire import versions
from mire.constantes import SEUIL_REPRISE_S
from mire.series import repere, titre_par_defaut


class ModeleMedias(QAbstractListModel):
    """Liste de médias pour une grille ou une rangée de l'interface."""

    ROLES = {
        Qt.ItemDataRole.UserRole + 1 + i: nom.encode()
        for i, nom in enumerate(("chemin", "titre", "sousTitre", "rayon", "genre", "avance", "vu", "vignette", "duree", "serie", "repere",
                                  "titreEpisode", "sousTitreCourt", "aVersions"))
    }
    nombreChanged = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._lignes: list[dict] = []

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._lignes)

    def roleNames(self):
        return self.ROLES

    def data(self, index, role):
        if not index.isValid() or role not in self.ROLES:
            return None
        return self._lignes[index.row()][self.ROLES[role].decode()]

    def charger(self, enregistrements: list[sqlite3.Row]) -> None:
        self.beginResetModel()
        self._lignes = [self._ligne(e) for e in enregistrements]
        self.endResetModel()
        self.nombreChanged.emit()

    def rafraichir(self, enregistrement: sqlite3.Row) -> None:
        """Met à jour la ligne d'un média déjà affiché (vignette arrivée, position notée)."""
        for rang, ligne in enumerate(self._lignes):
            if ligne["chemin"] == enregistrement["chemin"]:
                self._lignes[rang] = self._ligne(enregistrement)
                self.dataChanged.emit(self.index(rang), self.index(rang))

    def deplacer(self, depuis: int, vers: int) -> None:
        """Change une ligne de place, dans la liste seulement. Annoncé comme un déplacement et non comme une relecture :
        l'élément affiché est gardé, donc le focus aussi."""
        if not (0 <= depuis < len(self._lignes) and 0 <= vers < len(self._lignes)) or depuis == vers:
            return
        # Qt veut la place d'avant retrait : pour descendre d'un cran, c'est une place de plus.
        self.beginMoveRows(QModelIndex(), depuis, depuis, QModelIndex(), vers + 1 if vers > depuis else vers)
        self._lignes.insert(vers, self._lignes.pop(depuis))
        self.endMoveRows()

    @Slot(str, result=int)
    def rangDe(self, chemin: str) -> int:
        """Le rang d'un titre dans la liste, -1 s'il n'y est pas."""
        return next((rang for rang, ligne in enumerate(self._lignes) if ligne["chemin"] == chemin), -1)

    def chemins(self) -> list[str]:
        return [ligne["chemin"] for ligne in self._lignes]

    @staticmethod
    def _ligne(e: sqlite3.Row) -> dict:
        # Un épisode seulement : la carte d'une série, d'une saga ou d'un album n'a pas ces colonnes.
        episode = e["genre"] == "video" and "serie" in e.keys() and bool(e["serie"])
        avance = e["position"] / e["duree"] if e["duree"] > 0 and e["position"] > SEUIL_REPRISE_S else 0.0
        return {
            "chemin": e["chemin"], "titre": e["titre"], "sousTitre": e["sous_titre"], "rayon": e["rayon"],
            "genre": e["genre"], "avance": avance, "vu": bool(e["vu"]), "duree": e["duree"],
            "vignette": QUrl.fromLocalFile(e["vignette"]).toString() if e["vignette"] else "",
            "serie": e["serie"] if episode else "", "repere": repere(e["saison"], e["episode"]) if episode else "",
            # Vide quand le fichier ne donne pas de titre : « Saison 2 · Épisode 4 » n'en est pas un, et le repère le dit déjà.
            "titreEpisode": e["titre"] if episode and e["titre"] != titre_par_defaut(e["saison"], e["episode"]) else "",
            # Les cartes de série seulement en ont une ; les autres se disent en entier partout.
            "sousTitreCourt": e["sous_titre_court"] if "sous_titre_court" in e.keys() else e["sous_titre"],
            # Son sous-titre dit « 3 versions ». Dans une saga, il dit sa place à la même ligne (« Saga · 2 sur 4 »).
            "aVersions": "versions" in e.keys() and e["versions"] > 1 and e["sous_titre"].endswith(versions.mention(e["versions"])),
        }


class ModelePlaylists(QAbstractListModel):
    """Liste des playlists : identifiant, nom, nombre d'éléments."""

    ROLES = {Qt.ItemDataRole.UserRole + 1: b"identifiant", Qt.ItemDataRole.UserRole + 2: b"nom", Qt.ItemDataRole.UserRole + 3: b"nombre",
             Qt.ItemDataRole.UserRole + 4: b"parRegles"}

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._lignes: list[sqlite3.Row] = []

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._lignes)

    def roleNames(self):
        return self.ROLES

    def data(self, index, role):
        if not index.isValid() or role not in self.ROLES:
            return None
        return self._lignes[index.row()][self.ROLES[role].decode()]

    def lignes(self) -> list:
        return list(self._lignes)

    def charger(self, lignes: list[sqlite3.Row]) -> None:
        self.beginResetModel()
        self._lignes = lignes
        self.endResetModel()
