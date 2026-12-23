"""
Allumage : montre la fenêtre et joue l'animation d'ouverture pendant que Mire se construit.

La bibliothèque et l'interface occupent le fil d'interface une à quatre secondes. L'animation (qml/Ouverture.qml)
s'y ajoutait ; elle les couvre maintenant. L'ordre, dans un seul chargement de Principal.qml :

  1. Qt crée la fenêtre, puis son premier enfant, « Amorce » : à cet instant la fenêtre existe, vide et cachée ;
  2. Amorce y pose l'ouverture, montre la fenêtre et attend que l'écran l'ait affichée ;
  3. l'ouverture part, menée par le fil de rendu seul : le fil d'interface peut se bloquer sans la figer ;
  4. toujours dans Amorce, les services sont créés (lancer.relier_services), puis Qt construit le reste ;
  5. l'interface construite se dessine sous l'ouverture dès que le logo ne bouge plus (sa première image occupe
     le fil de rendu un quart de seconde : plus tôt, elle ferait sauter l'animation) ;
  6. cette première image autorise le fondu.

C'est la même fenêtre du début à la fin : ni échange, ni saut de place, ni clignotement.
Sans ouverture (réglage ou essais), la fenêtre n'apparaît qu'une fois l'interface construite.
Lancée pour lire un fichier (mode « fichier »), la fenêtre se montre aussi tout de suite, avec le seul nom de ce fichier :
un double-clic qui ne montre rien pendant plusieurs secondes passe pour un double-clic manqué.
"""

import logging
import os
import time
from collections.abc import Callable

from PySide6.QtCore import Property, QCoreApplication, QEvent, QEventLoop, QObject, Qt, QThread, QTimer, QUrl, Signal, Slot
from PySide6.QtQml import QPyQmlParserStatus, QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow

journal = logging.getLogger(__name__)

# Temps laissé à l'écran pour montrer une image. Dépassé (fenêtre née réduite, bureau à distance sans affichage),
# on construit sans l'attendre : une ouverture manquée vaut mieux qu'un lancement bloqué.
DELAI_IMAGE_S = 1.0
TRANCHE_ATTENTE_MS = 10
# Images à voir passer après le départ : la première prend les mouvements en charge, la suivante les joue.
IMAGES_DE_DEPART = 2
# L'animation part à l'image suivante, la retenue compte depuis la demande : une petite avance pour qu'elle ait fini.
MARGE_IMMOBILE_MS = 80
# Retenue assez longue pour qu'un travail de fond (composer les chaînes : 0,3 s pour 16 000 titres) y tienne sans
# déborder sur la première image de l'interface, qu'il ralentirait.
RETENUE_LONGUE_MS = 1000


class Retenue(QObject):
    """Retient les nouvelles images de la fenêtre tant que l'ouverture bouge.

    Seules les demandes de dessin sont mises de côté : minuteries, résultats des fils de fond et gestes suivent leur
    cours, et le fil de rendu continue de jouer l'ouverture. Passer l'ouverture d'une touche lève la retenue.
    """

    def __init__(self, fenetre: QQuickWindow, ouverture: QQuickItem, duree_ms: int) -> None:
        super().__init__(fenetre)
        self._fenetre = fenetre
        fenetre.installEventFilter(self)
        # À l'horloge : la fin d'un Animator n'est annoncée au fil d'interface qu'avec une image, celle qu'on retient.
        QTimer.singleShot(duree_ms, self.lever)
        ouverture.terminee.connect(self.lever)

    def eventFilter(self, _objet, evenement) -> bool:
        return evenement.type() == QEvent.Type.UpdateRequest

    @Slot()
    def lever(self) -> None:
        if self._fenetre is None:
            return
        fenetre, self._fenetre = self._fenetre, None
        fenetre.removeEventFilter(self)
        fenetre.requestUpdate()


class PremiereImage(QObject):
    """La première image de l'interface, quand la fenêtre est déjà à l'écran pour l'ouverture.

    Le signal porte le même nom que celui d'une fenêtre : les services qui attendent la première image
    (Chaines.attendre_premiere_image, Bibliotheque.precharger_morceaux_apres) reçoivent cet objet à la place de la
    fenêtre, dont les images sont d'abord celles de l'ouverture. Émis une seule fois, sur le fil d'interface.
    """

    frameSwapped = Signal()

    def __init__(self, fenetre: QQuickWindow) -> None:
        """À créer une fois l'interface construite : la prochaine synchronisation est alors la sienne."""
        super().__init__(fenetre)
        self._fenetre = fenetre
        # Mise en file : ces signaux partent du fil de rendu, et rien ne doit y appeler Python pendant l'animation.
        fenetre.afterSynchronizing.connect(self._scene_transmise, Qt.ConnectionType.QueuedConnection)
        fenetre.update()

    @Slot()
    def _scene_transmise(self) -> None:
        # Un signal déjà en file peut arriver après la déconnexion : on ne passe qu'une fois.
        if self._fenetre is None:
            return
        fenetre, self._fenetre = self._fenetre, None
        fenetre.afterSynchronizing.disconnect(self._scene_transmise)
        self._attendue = fenetre
        fenetre.frameSwapped.connect(self._image_montree, Qt.ConnectionType.QueuedConnection)
        fenetre.update()

    @Slot()
    def _image_montree(self) -> None:
        if self._attendue is None:
            return
        fenetre, self._attendue = self._attendue, None
        fenetre.frameSwapped.disconnect(self._image_montree)
        self.frameSwapped.emit()


class Amorce(QPyQmlParserStatus):
    """Premier enfant de la fenêtre dans Principal.qml : dit à Allumage que la fenêtre existe, et au QML quelle est l'ouverture."""

    # Posé par Allumage avant le chargement. Sans lui (essais qui chargent Principal.qml seul), rien ne se passe.
    a_la_naissance: Callable[["Amorce"], None] | None = None

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._ouverture: QQuickItem | None = None

    def poser_ouverture(self, ouverture: QQuickItem) -> None:
        self._ouverture = ouverture

    # Constante pour le QML : posée pendant classBegin, avant qu'aucune liaison ne la lise.
    ouverture = Property(QObject, lambda self: self._ouverture, constant=True)

    def classBegin(self) -> None:
        naissance, Amorce.a_la_naissance = Amorce.a_la_naissance, None
        if naissance is not None:
            naissance(self)

    def componentComplete(self) -> None:
        pass


class Allumage:
    """Mène le lancement dans l'ordre décrit en tête de module."""

    def __init__(self, moteur: QQmlEngine, fichier_ouverture: QUrl, mode: str, preparer: Callable[[], None],
                 chrono: Callable[[str], None] = lambda _etape: None, fichier: str = "") -> None:
        """mode : voir Ouverture.qml. fichier : le nom à montrer en mode « fichier ». preparer : crée les services et les donne au QML ; appelée une fois, pendant l'animation."""
        # Les animations avancent à l'horloge et non image par image. Par défaut, le fil de rendu laissé seul compte
        # 1/60 s (ou 1/120) par image dessinée ; quand l'écran ne le cadence plus (synchronisation verticale coupée
        # dans le pilote, fenêtre recouverte, écran éteint), l'ouverture passait en un éclair. À poser avant la
        # première fenêtre : Qt ne lit cette variable qu'une fois.
        os.environ.setdefault("QSG_USE_SIMPLE_ANIMATION_DRIVER", "1")
        self._moteur = moteur
        self._fichier_ouverture = fichier_ouverture
        self._mode = mode
        self._fichier = fichier
        self._preparer = preparer
        self._chrono = chrono
        self.fenetre: QQuickWindow | None = None
        self.ouverture: QQuickItem | None = None
        self.premiere_image: PremiereImage | None = None
        self.retenue_longue = False              # l'interface attend, prête : un travail de fond a le temps de se faire
        self._lancee_a: float | None = None      # instant du départ de l'animation ; None tant qu'elle n'a pas pu partir

    # --- Avant l'interface ---

    def charger(self, principal: QUrl) -> None:
        """Charge l'interface. « preparer » est appelée pendant ce temps : elle traite elle-même ses erreurs, une exception
        ne traverserait pas Qt (elle serait écrite, puis oubliée)."""
        Amorce.a_la_naissance = self._fenetre_nee
        self._moteur.load(principal)

    def _fenetre_nee(self, amorce: Amorce) -> None:
        self.fenetre = amorce.parent()
        if self._mode in ("complete", "reduite", "fichier"):
            self._montrer_ouverture(self.fenetre)
            amorce.poser_ouverture(self.ouverture)
        self._preparer()

    def _montrer_ouverture(self, fenetre: QQuickWindow) -> None:
        composant = QQmlComponent(self._moteur, self._fichier_ouverture)
        ouverture = composant.createWithInitialProperties({"parent": fenetre.contentItem(), "mode": self._mode, "fichier": self._fichier})
        if ouverture is None:
            journal.error("Ouverture impossible : %s", composant.errorString())
            return
        ouverture.setParent(fenetre)
        # Gardé en vie avec elle : le composant possède le contexte où ses liaisons se calculent.
        composant.setParent(ouverture)
        self.ouverture = ouverture
        fenetre.setColor(Qt.GlobalColor.black)
        fenetre.show()
        fil_du_dessin = self._attendre_images(fenetre, 1)
        if self._mode == "fichier":
            self._chrono("nom du fichier à l'écran")
            return      # rien à animer, et chaque image attendue retarderait le film
        # Certaines machines dessinent sur le fil d'interface (pilote ancien, écran factice) : l'animation s'y
        # figerait pendant la construction. Elle attend alors la fin, comme avant (voir interface_construite).
        if fil_du_dessin is None or fil_du_dessin is QThread.currentThread():
            journal.info("Pas de fil de rendu à part : l'ouverture jouera après la construction.")
            return
        self._lancer()
        self._attendre_images(fenetre, IMAGES_DE_DEPART)
        self._chrono("ouverture lancée")

    def _lancer(self) -> None:
        self.ouverture.setProperty("lancee", True)
        self._lancee_a = time.monotonic()
        # À l'horloge, et non par une attente dans l'animation : la première image de l'interface arrête un instant le
        # fil de rendu, et le fondu en serait retardé d'autant.
        # Rattaché à elle : fermer Mire avant la fin emporte la minuterie, qui viserait sinon un objet détruit.
        QTimer.singleShot(self.ouverture.property("debutFondu"), self.ouverture, lambda: self.ouverture.setProperty("dessinFini", True))

    def _attendre_images(self, fenetre: QQuickWindow, nombre: int) -> QThread | None:
        """Laisse passer ce nombre d'images à l'écran. Rend le fil qui les dessine, ou None si le délai est dépassé."""
        vues: list[QThread] = []

        def noter() -> None:
            vues.append(QThread.currentThread())

        # Connexion directe, pour savoir quel fil dessine ; retirée avant que la construction commence.
        fenetre.frameSwapped.connect(noter, Qt.ConnectionType.DirectConnection)
        echeance = time.monotonic() + DELAI_IMAGE_S
        while len(vues) < nombre and time.monotonic() < echeance:
            fenetre.update()      # redemandée à chaque tour : en mouvement réduit rien ne bouge, Qt ne dessinerait qu'une image
            # Sans les gestes : rien n'est encore construit pour y répondre, ils sont gardés pour la suite.
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents
                                           | QEventLoop.ProcessEventsFlag.WaitForMoreEvents, TRANCHE_ATTENTE_MS)
        fenetre.frameSwapped.disconnect(noter)
        return vues[-1] if len(vues) >= nombre else None

    # --- Une fois l'interface construite ---

    def interface_construite(self) -> PremiereImage:
        """Guette la première image de l'interface, qui autorise l'ouverture à se fondre dessus."""
        self.premiere_image = PremiereImage(self.fenetre)
        if self.ouverture is not None:
            if self._lancee_a is not None:
                ecoule_ms = (time.monotonic() - self._lancee_a) * 1000
                reste_ms = round(self.ouverture.property("debutImmobile") + MARGE_IMMOBILE_MS - ecoule_ms)
                if reste_ms > 0:
                    Retenue(self.fenetre, self.ouverture, reste_ms)
                    self.retenue_longue = reste_ms >= RETENUE_LONGUE_MS
            self.premiere_image.frameSwapped.connect(self._laisser_fondre)
        return self.premiere_image

    def _laisser_fondre(self) -> None:
        if self._lancee_a is None:      # sans fil de rendu à part, l'ouverture n'a pas encore joué
            self._lancer()
        self.ouverture.setProperty("interfacePrete", True)
