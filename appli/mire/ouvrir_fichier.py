"""
Fichiers ouverts depuis le système : double-clic dans l'Explorateur, « Ouvrir avec », ligne de commande.

Contient la lecture des arguments, la remise des fichiers à une Mire déjà ouverte (par le canal local qui servait
seulement à la réveiller), et `Ouvreur`, qui les tient prêts jusqu'à ce que la fenêtre puisse les lire. La fenêtre
décide du reste (blocage à distance, « Qui regarde ? ») : voir ouvrirFichiers dans Principal.qml.

Les fichiers lâchés dans la fenêtre suivent le même chemin ; un dossier lâché demande son rayon (voir Depot.qml).

Rien n'est ajouté à la bibliothèque : un fichier qu'elle connaît est lu comme depuis Mire, un autre est lu tel quel.
"""

import json
import logging
import ntpath
import os
import sys
import threading
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

from PySide6.QtCore import QEvent, QMetaObject, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from mire.constantes import EXTENSIONS_AUDIO
from mire.langue import tr
from mire.noms import titre_depuis_fichier
from mire.suivi_fichiers import EXTENSIONS_VIDEO

# --- Le message du canal : une ligne de JSON, {"ouvrir": ["chemin", ...]}, et rien d'autre ---
CLE_MESSAGE = "ouvrir"
FIN_DE_MESSAGE = b"\n"
ACCUSE = b"recu\n"
TAILLE_MAX_OCTETS = 256 * 1024      # la ligne de commande de Windows s'arrête à 32 767 caractères : largement au-dessus
FICHIERS_MAX = 200
DELAI_MESSAGE_MS = 2000             # un message arrive d'un coup ; au-delà, celui qui l'envoie s'est perdu en route

DELAI_CONNEXION_MS = 1000
PAUSE_ENTRE_ESSAIS_S = 0.2
# Une Mire qui démarre sur une grande bibliothèque, ou qui se ferme en déposant sa synchronisation sur un NAS lent,
# met plusieurs secondes à répondre ou à laisser la place.
DELAI_REMISE_S = 30.0

# L'Explorateur lance un Mire.exe par fichier choisi : ceux qui arrivent coup sur coup forment une seule suite.
DELAI_GROUPE_S = 2.0

TOUTE_APPLI = -1                    # ASFW_ANY : n'importe quel programme peut alors passer au premier plan
LONGUEUR_NOM_RESEAU = 1024


@dataclass
class Demande:
    """Ce que la ligne de commande demande : les fichiers à lire, et le message à montrer pour ceux qu'on écarte."""
    chemins: list[str] = field(default_factory=list)
    message: str = ""
    dossiers: list[str] = field(default_factory=list)       # lâchés dans la fenêtre seulement


# --- Arguments ---

def sans_prefixe_long(chemin: str) -> str:
    r"""Retire « \\?\ », que Windows met devant les chemins très longs : la bibliothèque ne l'écrit jamais."""
    if chemin.startswith("\\\\?\\UNC\\"):
        return "\\\\" + chemin[8:]
    return chemin[4:] if chemin.startswith("\\\\?\\") else chemin


def extension_connue(chemin: str) -> bool:
    return os.path.splitext(chemin)[1].lower() in EXTENSIONS_VIDEO | EXTENSIONS_AUDIO


def raison_du_refus(chemin: str) -> str:
    """Pourquoi ce chemin ne se lit pas, en une phrase à montrer telle quelle ; "" s'il se lit."""
    nom = os.path.basename(chemin.rstrip("\\/")) or chemin
    if os.path.isdir(chemin):
        return tr("ouvrir_fichier", "« {} » est un dossier. Pour le voir dans Mire, ajoutez-le dans les Réglages, section Sources.").format(nom)
    if not extension_connue(chemin):
        return tr("ouvrir_fichier", "Mire ne sait pas lire « {} ».").format(nom)
    if not os.path.isfile(chemin):
        return tr("ouvrir_fichier", "« {} » est introuvable.").format(nom)
    return ""


def lire_arguments(arguments: list[str]) -> Demande:
    """Trie la ligne de commande (sans le nom du programme). Les options, qui commencent par un tiret, sont pour Qt."""
    demande, refus, options_finies = Demande(), [], False
    for argument in arguments:
        if not options_finies and argument.startswith("-"):
            options_finies = argument == "--"
            continue
        if not argument:
            continue
        # Un bureau Linux peut passer une adresse file:// à la place d'un chemin.
        local = QUrl(argument).toLocalFile() if argument.lower().startswith("file:") else sans_prefixe_long(argument)
        chemin = os.path.abspath(local)
        raison = raison_du_refus(chemin)
        if raison:
            refus.append(raison)
        elif chemin not in demande.chemins:
            demande.chemins.append(chemin)
    demande.message = dire_les_refus(refus)
    return demande


def dire_les_refus(refus: list[str]) -> str:
    return refus[0] if len(refus) == 1 else tr("ouvrir_fichier", "{} fichiers n'ont pas pu être ouverts.").format(len(refus)) if refus else ""


def trier_le_depot(chemins: list[str]) -> Demande:
    """Trie ce qu'on a lâché dans la fenêtre. Consulte le disque : à appeler hors du fil d'interface.

    Des dossiers mêlés à des fichiers ne sont pas ajoutés : lire et ranger sont deux gestes, on fait le premier et on le dit.
    """
    demande, refus = Demande(), []
    for chemin in chemins:
        if not chemin:
            refus.append(tr("ouvrir_fichier", "Mire ne lit pas les adresses d'un site : enregistrez d'abord le fichier."))
        elif os.path.isdir(chemin):
            demande.dossiers.append(chemin)
        elif raison := raison_du_refus(chemin):
            refus.append(raison)
        else:
            demande.chemins.append(os.path.abspath(chemin))
    demande.message = dire_les_refus(refus)
    if demande.chemins and demande.dossiers:
        demande.dossiers = []
        demande.message = demande.message or tr("ouvrir_fichier", "Pour ajouter un dossier à Mire, déposez-le seul.")
    return demande


# --- Message du canal ---

def ecrire_message(chemins: list[str]) -> bytes:
    """Le message à envoyer. Une liste trop longue pour le canal est coupée : mieux vaut le début que rien."""
    gardes = chemins[:FICHIERS_MAX]
    while True:
        message = json.dumps({CLE_MESSAGE: gardes}, ensure_ascii=False).encode("utf-8", "surrogatepass") + FIN_DE_MESSAGE
        if len(message) <= TAILLE_MAX_OCTETS or not gardes:
            return message
        gardes = gardes[:len(gardes) // 2]


def chemin_recevable(chemin: object) -> bool:
    """Vrai pour un chemin complet vers un fichier que Mire sait lire.

    Le disque n'est pas consulté : on est sur le fil d'interface, et un NAS endormi le figerait. Celui qui envoie
    l'a déjà vérifié ; un fichier parti entre-temps donne « Pas de signal », comme n'importe quel titre.
    """
    return (isinstance(chemin, str) and not any(ord(c) < 32 for c in chemin) and os.path.isabs(chemin)
            and not chemin.startswith(("\\\\.\\", "\\\\?\\")) and extension_connue(chemin))


def lire_message(message: bytes) -> list[str]:
    """Les chemins d'un message reçu ; liste vide s'il est mal formé, ne serait-ce que par un seul chemin."""
    try:
        contenu = json.loads(message.decode("utf-8", "surrogatepass"))
    except (ValueError, RecursionError):
        return []
    if not isinstance(contenu, dict) or set(contenu) != {CLE_MESSAGE}:
        return []
    chemins = contenu[CLE_MESSAGE]
    if not isinstance(chemins, list) or len(chemins) > FICHIERS_MAX or not all(chemin_recevable(c) for c in chemins):
        return []
    return chemins


# --- Côté seconde Mire : remettre ses fichiers à la première ---

def _laisser_passer_devant() -> None:
    """Windows ne laisse passer devant que le programme que l'utilisateur vient de lancer : on cède ce droit à l'autre Mire."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.AllowSetForegroundWindow(TOUTE_APPLI)


def _remettre(canal: str, message: bytes, delai_s: float) -> bool:
    """Une tentative. Vrai si l'autre Mire a accusé réception, ou a répondu à l'appel s'il n'y a pas de message."""
    liaison = QLocalSocket()
    liaison.connectToServer(canal)
    if not liaison.waitForConnected(DELAI_CONNEXION_MS):
        return False
    _laisser_passer_devant()
    if not message:
        # Se raccrocher sans un mot, c'est demander à l'autre de se montrer (voir Ouvreur._raccrocher).
        liaison.disconnectFromServer()
        return True
    liaison.write(message)
    # Tout le délai pour cette seule réponse : une Mire qui démarre lira le message plus tard, le renvoyer ferait doublon.
    fin = time.monotonic() + delai_s
    while liaison.bytesAvailable() < len(ACCUSE):
        if not liaison.waitForReadyRead(max(1, int((fin - time.monotonic()) * 1000))):
            break
    recu = liaison.readAll().data() == ACCUSE
    liaison.abort()
    return recu


def remettre_ou_remplacer(canal: str, chemins: list[str], prendre_la_place: Callable[[], bool], delai_s: float = DELAI_REMISE_S) -> bool:
    """Remet les fichiers à la Mire déjà ouverte, ou la réveille s'il n'y en a pas. Vrai si elle s'est fermée entre-temps
    et que sa place est prise.

    Trois cas pendant l'attente : elle répond (le cas ordinaire) ; elle démarre et n'écoute pas encore ; elle se ferme
    et n'écoute plus. On insiste donc, en essayant à chaque tour de prendre sa place : sans cela, un double-clic au
    mauvais moment n'ouvrirait rien.
    """
    message = ecrire_message(chemins) if chemins else b""
    fin = time.monotonic() + delai_s
    while (reste := fin - time.monotonic()) > 0:
        if _remettre(canal, message, reste):
            return False
        if prendre_la_place():
            return True
        time.sleep(PAUSE_ENTRE_ESSAIS_S)
    logging.getLogger(__name__).warning("Mire est déjà ouverte sur ce dossier, mais ne répond pas.")
    return False


# --- Retrouver un fichier dans la bibliothèque ---

def nom_reseau_du_lecteur(lettre: str) -> str:
    r"""Le partage derrière un lecteur réseau (« Z: » donne « \\NAS\films »), ou "" : disque local, autre système.

    Windows répond de mémoire, sans interroger le réseau.
    """
    if sys.platform != "win32":
        return ""
    import ctypes
    from ctypes import wintypes

    nom, taille = ctypes.create_unicode_buffer(LONGUEUR_NOM_RESEAU), wintypes.DWORD(LONGUEUR_NOM_RESEAU)
    refus = ctypes.windll.mpr.WNetGetConnectionW(lettre, nom, ctypes.byref(taille))
    return "" if refus else nom.value


def comparable(chemin: str, windows: bool = os.name == "nt", partage_de: Callable[[str], str] = nom_reseau_du_lecteur) -> str:
    """Le chemin sous la forme qui permet d'en comparer deux : même fichier, même texte.

    Sous Windows, ni la casse ni le sens des barres ne comptent, et un lecteur réseau vaut le partage qu'il montre.
    `windows` et `partage_de` se remplacent pour essayer ces règles depuis un autre système.
    """
    if not windows:
        # macOS peut rendre un même accent en une ou deux lettres selon le programme qui donne le nom.
        return os.path.normpath(unicodedata.normalize("NFC", chemin) if sys.platform == "darwin" else chemin)
    propre = ntpath.normpath(sans_prefixe_long(chemin))
    lecteur, reste = ntpath.splitdrive(propre)
    if len(lecteur) == 2:
        propre = (partage_de(lecteur.upper()).rstrip("\\") or lecteur) + reste
    return ntpath.normcase(propre)


def chemin_connu(base, chemin: str) -> str:
    """Le chemin sous lequel la bibliothèque connaît ce fichier, ou "" s'il n'y est pas."""
    if base.execute("SELECT 1 FROM medias WHERE chemin = ?", (chemin,)).fetchone():
        return chemin
    partages: dict[str, str] = {}

    def partage_de(lettre: str) -> str:
        if lettre not in partages:
            partages[lettre] = nom_reseau_du_lecteur(lettre)
        return partages[lettre]

    def reduit(texte: str) -> str:
        return unicodedata.normalize("NFC", texte.lower())

    voulu, nom = comparable(chemin, partage_de=partage_de), reduit(os.path.basename(chemin))
    # Le nom d'abord, qui écarte presque tout : la comparaison entière est vingt fois plus longue, et ils peuvent être 90 000.
    for (connu,) in base.execute("SELECT chemin FROM medias"):
        if reduit(connu).endswith(nom) and comparable(connu, partage_de=partage_de) == voulu:
            return connu
    return ""


# --- Côté première Mire ---

class Ouvreur(QObject):
    """Reçoit les fichiers demandés au système et les donne à la fenêtre quand elle est prête."""

    ouvrir = Signal("QVariantList")     # à lire à la place de ce qui joue
    ajouter = Signal("QVariantList")    # arrivés juste derrière les précédents : à mettre à leur suite
    avertir = Signal(str)
    dossiersDeposes = Signal("QVariantList")    # [{ nom, adresse }] : la fenêtre demande leur rayon
    _depot_trie = Signal(object)        # du fil qui consulte le disque vers celui de l'interface

    def __init__(self, demande: Demande, bibliotheque=None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.bibliotheque = bibliotheque        # donnée plus tard : on écoute le canal avant de la charger
        self._en_attente = list(demande.chemins)
        self._message = demande.message
        self._dehors: set[str] = set()          # fichiers acceptés que la bibliothèque ne connaît pas
        self._fenetre = None
        self._dernier = 0.0
        self._serveur = QLocalServer(self)
        # Le canal n'est ouvert qu'à la session de l'utilisateur.
        self._serveur.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._serveur.newConnection.connect(self._accueillir)
        self._recus: dict[QLocalSocket, bytearray] = {}
        self._depot_trie.connect(self._suivre_le_depot)

    # --- Le canal ---

    def ecouter(self, canal: str) -> None:
        """À appeler dès que le verrou est pris : une seconde Mire peut arriver pendant que celle-ci se charge."""
        # Sous macOS et Linux, une Mire plantée laisse son canal derrière elle ; le verrou garantit qu'il n'est à personne.
        QLocalServer.removeServer(canal)
        if not self._serveur.listen(canal):
            logging.getLogger(__name__).warning("Canal de réveil indisponible : %s", self._serveur.errorString())

    def fermer(self) -> None:
        """Mire se ferme : ce qui arrive maintenant est pour la suivante, qui attend sa place."""
        self._serveur.close()
        liaisons = list(self._recus)
        self._recus.clear()
        for liaison in liaisons:
            liaison.abort()

    def _accueillir(self) -> None:
        while (liaison := self._serveur.nextPendingConnection()) is not None:
            self._recus[liaison] = bytearray()
            liaison.setReadBufferSize(TAILLE_MAX_OCTETS + 1)
            liaison.readyRead.connect(partial(self._lire, liaison))
            liaison.disconnected.connect(partial(self._raccrocher, liaison))
            QTimer.singleShot(DELAI_MESSAGE_MS, self, partial(self._abandonner, liaison))
            # Le message, ou même le départ de l'autre, a pu précéder ces branchements.
            self._lire(liaison)
            if liaison.state() == QLocalSocket.LocalSocketState.UnconnectedState:
                self._raccrocher(liaison)

    def _lire(self, liaison: QLocalSocket) -> None:
        recu = self._recus.get(liaison)
        if recu is None:
            return
        recu += liaison.readAll().data()
        if len(recu) > TAILLE_MAX_OCTETS:
            self._abandonner(liaison)
            return
        if FIN_DE_MESSAGE not in recu:
            return
        *messages, reste = bytes(recu).split(FIN_DE_MESSAGE)
        lots = [lire_message(message) for message in messages]
        if reste or not all(lots):
            self._abandonner(liaison)
            return
        chemins = [chemin for lot in lots for chemin in lot]
        del self._recus[liaison]
        liaison.write(ACCUSE)
        liaison.disconnectFromServer()      # attend de lui-même que l'accusé soit parti
        self.recevoir(chemins)

    def _abandonner(self, liaison: QLocalSocket) -> None:
        if self._recus.pop(liaison, None) is not None:
            liaison.abort()
            liaison.deleteLater()

    def _raccrocher(self, liaison: QLocalSocket) -> None:
        recu = self._recus.pop(liaison, None)
        liaison.deleteLater()
        # Raccroché sans un mot : une seconde Mire lancée sans fichier demande seulement à celle-ci de se montrer.
        if recu is not None and not recu:
            self._montrer()

    def _montrer(self) -> None:
        """Fait passer la fenêtre devant.

        Déposé dans la file de Qt, jamais appelé d'ici : l'appel garderait le verrou de Python pendant que Qt attend le fil
        de rendu, qui attend ce verrou pour dessiner la vidéo. Rouvrir une fenêtre réduite figerait Mire pour de bon.
        """
        if self._fenetre is None:
            return
        gestes = ["raise", "requestActivate"]
        if self._fenetre.visibility() == self._fenetre.Visibility.Minimized:
            gestes.insert(0, "showNormal")
        for geste in gestes:
            QMetaObject.invokeMethod(self._fenetre, geste, Qt.ConnectionType.QueuedConnection)

    # --- Les fichiers ---

    def recevoir(self, chemins: list[str]) -> None:
        """Des fichiers arrivent (canal, ou Finder d'un Mac). Gardés pour plus tard si la fenêtre n'est pas prête."""
        if self._fenetre is None:
            # Le même fichier deux fois : un double-clic répété pendant que Mire démarrait.
            self._en_attente += [c for c in chemins if c not in self._en_attente]
            return
        maintenant = time.monotonic()
        a_la_suite = maintenant - self._dernier < DELAI_GROUPE_S
        self._dernier = maintenant
        (self.ajouter if a_la_suite else self.ouvrir).emit(chemins)
        self._montrer()

    def fenetre_prete(self, fenetre) -> None:
        """La fenêtre est chargée et le lecteur branché : ce qui attendait part maintenant."""
        self._fenetre = fenetre
        if self._message:
            self.avertir.emit(self._message)
        chemins, self._en_attente = self._en_attente, []
        if chemins:
            self._dernier = time.monotonic()
            self.ouvrir.emit(chemins)

    @Slot(result=bool)
    def aOuvrir(self) -> bool:
        """Vrai si Mire a été lancée pour lire un fichier : ni animation d'ouverture ni tour de départ."""
        return bool(self._en_attente)

    def premier_nom(self) -> str:
        """Le nom du premier fichier à lire, pour le montrer pendant que Mire se charge."""
        return os.path.basename(self._en_attente[0]) if self._en_attente else ""

    # --- Lâchés dans la fenêtre ---

    @Slot("QVariantList", result=bool)
    def seLisent(self, adresses: list[QUrl]) -> bool:
        """Vrai si l'un de ces fichiers se lit, d'après son seul nom : appelée pendant le geste, sans consulter le disque."""
        return any(extension_connue(adresse.toLocalFile()) for adresse in adresses)

    @Slot("QVariantList")
    def deposer(self, adresses: list[QUrl]) -> None:
        chemins = [adresse.toLocalFile() for adresse in adresses]
        threading.Thread(target=self._trier, args=(chemins,), name="depot", daemon=True).start()

    def _trier(self, chemins: list[str]) -> None:
        demande = trier_le_depot(chemins)
        try:
            self._depot_trie.emit(demande)
        except RuntimeError:
            pass        # Mire s'est fermée pendant qu'un disque lent répondait : plus personne à qui le dire

    @Slot(object)
    def _suivre_le_depot(self, demande: Demande) -> None:
        if demande.message:
            self.avertir.emit(demande.message)
        if demande.chemins:
            # Toujours « ouvrir », même juste après un autre : lâcher un second fichier, c'est vouloir voir celui-là.
            self.ouvrir.emit(demande.chemins)
        elif demande.dossiers:
            self.dossiersDeposes.emit([{"nom": os.path.basename(d.rstrip("\\/")) or d, "adresse": QUrl.fromLocalFile(d)} for d in demande.dossiers])

    @Slot("QVariantList", result="QVariantList")
    def lisibles(self, chemins: list) -> list[str]:
        """Ces fichiers sous le nom que la bibliothèque leur connaît, sans ceux que le profil en cours ne peut pas lire.

        Un profil enfant ne lit que ce que sa bibliothèque lui montre : ni un titre d'un rayon fermé, ni un fichier
        que la bibliothèque ne connaît pas, dont on ne sait rien.
        """
        enfant = bool(self.bibliotheque.profilActif().get("enfant"))
        retenus = []
        for chemin in chemins:
            connu = chemin_connu(self.bibliotheque.base, chemin)
            if enfant and not (connu and self.bibliotheque.permis(connu)):
                continue
            # Un fichier lu tel quel a pu entrer dans la bibliothèque depuis.
            (self._dehors.discard if connu else self._dehors.add)(connu or chemin)
            retenus.append(connu or chemin)
        return retenus

    def est_hors_bibliotheque(self, chemin: str) -> bool:
        return chemin in self._dehors

    @Slot(str, result="QVariantMap")
    def decrire(self, chemin: str) -> dict:
        """Un fichier hors bibliothèque, comme bibliotheque.infos décrit un titre ; vide pour tout autre chemin."""
        if not self.est_hors_bibliotheque(chemin):
            return {}
        fichier = Path(chemin)
        return {"chemin": chemin, "titre": titre_depuis_fichier(fichier), "sousTitre": fichier.parent.name,
                "genre": "audio" if fichier.suffix.lower() in EXTENSIONS_AUDIO else "video", "rayon": "", "reprise": 0.0,
                "vu": False, "repere": "", "serie": "", "saison": 0, "episode": 0, "duree": 0.0, "annee": 0,
                "artiste": "", "album": "", "vignette": "", "horsBibliotheque": True}


# --- Mac : le Finder n'ajoute rien à la ligne de commande, il envoie un événement à l'application ---

class ApplicationMac(QGuiApplication):
    """Une méthode `event` et non un filtre d'événements : un filtre posé sur l'application verrait passer tous ceux de Qt."""

    ouvreur: Ouvreur | None = None

    def event(self, evenement: QEvent) -> bool:
        if evenement.type() == QEvent.Type.FileOpen and self.ouvreur is not None:
            chemin = evenement.file()
            if chemin_recevable(chemin):
                self.ouvreur.recevoir([chemin])
            return True
        return super().event(evenement)


def creer_application(arguments: list[str]) -> QGuiApplication:
    return ApplicationMac(arguments) if sys.platform == "darwin" else QGuiApplication(arguments)
