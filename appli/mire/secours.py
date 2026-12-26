"""
Bibliothèque abîmée au lancement : le dire, et repartir d'une sauvegarde ou d'une bibliothèque vide.

Sans ce module, Mire se fermait sans un mot, à chaque lancement. L'interface n'existe pas encore : l'écran
(qml/BibliothequeAbimee.qml) se pose dans la fenêtre née avant elle (voir allumage.py), et le lancement attend la réponse.
L'ancien fichier n'est jamais effacé : il est rangé à côté des sauvegardes.
"""

import gc
import logging
import shutil
import sqlite3
from datetime import date
from pathlib import Path

from PySide6.QtCore import QEventLoop, QUrl
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickWindow

from mire import sauvegarde, temps
from mire.langue import tr
from mire.schema import REVISION_COURANTE

journal = logging.getLogger(__name__)

NOM_BASE = "mire.sqlite"
NOM_DE_COTE = "bibliotheque-abimee"     # ne commence pas par sauvegarde.PREFIXE : ni proposée, ni effacée avec les anciennes
# Ce que SQLite range à côté d'une base : sans eux, l'ancien fichier perdrait ses dernières écritures.
ANNEXES = ("-journal", "-wal", "-shm")
CODES_ABIMEE = frozenset({sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB})
CODE_PRINCIPAL = 0xFF                   # SQLite range ses précisions dans les octets au-dessus
FICHIER_ECRAN = "BibliothequeAbimee.qml"
# Les réponses que rend l'écran.
REPRENDRE, VIDE, QUITTER = "reprendre", "vide", "quitter"


def est_abimee(erreur: sqlite3.Error) -> bool:
    """Vrai si le fichier lui-même est en cause. Une base verrouillée ou un disque plein sont aussi des DatabaseError :
    proposer alors de la remplacer ferait perdre une bibliothèque en bon état."""
    return getattr(erreur, "sqlite_errorcode", 0) & CODE_PRINCIPAL in CODES_ABIMEE


def derniere_bonne(donnees: Path) -> dict | None:
    """La sauvegarde la plus récente que cette version sait reprendre ({"fichier", "jour"}), ou None."""
    presentes = sauvegarde.liste(donnees / sauvegarde.DOSSIER)
    return next((s for s in presentes if not sauvegarde.defaut_de(s["fichier"], REVISION_COURANTE)), None)


def jour_dit(jour: date) -> str:
    """« 24 décembre », avec l'année si ce n'est pas celle en cours."""
    return temps.jour_et_mois(jour) if jour.year == date.today().year else sauvegarde.jour_en_clair(jour)


def remplacer(donnees: Path, reprise: Path | None) -> Path:
    """Met la base abîmée de côté, et la sauvegarde « reprise » à sa place ; None : Mire en créera une vide.

    Rend l'endroit où l'ancien fichier est gardé. Lève OSError si le disque refuse.
    """
    base = donnees / NOM_BASE
    # Copiée d'abord : si la place manque, rien n'a encore bougé.
    copie = base.with_name(NOM_BASE + sauvegarde.SUFFIXE_PARTIEL)
    if reprise is not None:
        shutil.copyfile(reprise, copie)
    gc.collect()        # la connexion de la bibliothèque manquée tient encore le fichier, ce que Windows refuse
    ancienne = _place_libre(donnees / sauvegarde.DOSSIER)
    ancienne.parent.mkdir(exist_ok=True)
    base.replace(ancienne)
    for annexe in ANNEXES:
        voisin = donnees / f"{NOM_BASE}{annexe}"
        if voisin.exists():
            voisin.replace(ancienne.with_name(ancienne.name + annexe))
    if reprise is not None:
        copie.replace(base)
    return ancienne


def message_echec() -> str:
    """Le disque a refusé : ce que dit la boîte du système avant que Mire se ferme."""
    return tr("secours", "Mire n'a pas pu remettre votre bibliothèque en état : le disque est peut-être plein ou protégé. "
                         "L'ancien fichier et vos sauvegardes sont toujours là.")


def _place_libre(dossier: Path) -> Path:
    """Un nom qui n'écrase pas un fichier déjà mis de côté le même jour."""
    nom = f"{NOM_DE_COTE}-{date.today().strftime(sauvegarde.FORMAT_JOUR)}"
    cible, rang = dossier / f"{nom}{sauvegarde.SUFFIXE}", 2
    while cible.exists():
        cible, rang = dossier / f"{nom}-{rang}{sauvegarde.SUFFIXE}", rang + 1
    return cible


def demander(moteur: QQmlEngine, fenetre: QQuickWindow, dossier_qml: Path, jour: str, canape: bool) -> str:
    """Montre l'écran et attend la réponse : REPRENDRE, VIDE ou QUITTER. jour : celui de la sauvegarde proposée, "" sans elle."""
    composant = QQmlComponent(moteur, QUrl.fromLocalFile(str(dossier_qml / FICHIER_ECRAN)))
    ecran = composant.createWithInitialProperties({"parent": fenetre.contentItem(), "jour": jour, "canape": canape})
    if ecran is None:
        raise RuntimeError(composant.errorString())
    reponses: list[str] = []
    boucle = QEventLoop()

    def repondre(reponse: str) -> None:
        reponses.append(reponse)
        boucle.quit()

    def suivre_la_croix(visible: bool) -> None:
        if not visible:
            repondre(QUITTER)

    ecran.choisi.connect(repondre)
    fenetre.show()                      # sans animation d'ouverture, elle attendait l'interface pour se montrer
    fenetre.visibleChanged.connect(suivre_la_croix)
    boucle.exec()
    fenetre.visibleChanged.disconnect(suivre_la_croix)
    ecran.setParentItem(None)
    ecran.deleteLater()
    # Vide si Qt a arrêté la boucle de lui-même (fermeture de la session du poste).
    return reponses[0] if reponses else QUITTER


def proposer(moteur: QQmlEngine, fenetre: QQuickWindow, dossier_qml: Path, donnees: Path, canape: bool) -> str | None:
    """Demande quoi faire, puis le fait. Rend ce que Mire dira une fois ouverte ("" : rien), ou None s'il faut quitter.

    Lève OSError si le disque refuse de ranger l'ancien fichier ou de reprendre la sauvegarde.
    """
    bonne = derniere_bonne(donnees)
    jour = jour_dit(bonne["jour"]) if bonne else ""
    reponse = demander(moteur, fenetre, dossier_qml, jour, canape)
    journal.info("Bibliothèque abîmée : réponse « %s ».", reponse)
    if reponse == QUITTER:
        return None
    ancienne = remplacer(donnees, bonne["fichier"] if reponse == REPRENDRE else None)
    journal.info("Ancien fichier gardé : %s", ancienne.name)
    return tr("secours", "Sauvegarde du {} reprise. L'ancien fichier est gardé.").format(jour) if reponse == REPRENDRE else ""
