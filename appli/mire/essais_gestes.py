"""
Gestes de souris et touches rejoués pour les essais d'écran (variable MIRE_GESTES).

Les clics passent par le même chemin que ceux d'une vraie souris : ils
vérifient donc ce qu'une capture seule ne montre pas (zones cliquables,
éléments qui se recouvrent). Sans la variable, ce module ne fait rien.

Les gestes sont déposés dans la file d'événements (postEvent), jamais envoyés sur-le-champ : Qt les
traite alors depuis sa boucle, verrou de Python relâché, comme une vraie touche. Envoyés depuis du
Python (QTest), ils gardaient le verrou pendant que Qt attendait le fil de rendu, qui attendait ce
verrou pour dessiner la vidéo : l'appli se figeait, dans les essais seulement (constaté le 2026-12-13,
pile relevée par faulthandler).

Format : « délai_ms:geste:x,y » séparés par des points-virgules, gestes
« clic », « appui » et « relache ». Une touche s'écrit « délai_ms:touche:Nom », avec le nom
que lui donne Qt (Up, Down, Space, Return...). La molette s'écrit « délai_ms:molette:x,y,crans »
(crans négatifs pour descendre). Une action de la télécommande sur téléphone s'écrit « délai_ms:telecommande:action » (ou « action=valeur ») :
elle entre là où le serveur la remet à l'interface, sans passer par le réseau. Exemple :
    MIRE_GESTES=6000:clic:1148,144;7000:appui:1200,60;9000:relache:1200,60;9500:touche:Up
"""

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QKeyEvent, QMouseEvent, QWheelEvent

DELAI_ACTIVATION_MS = 300
ANGLE_PAR_CRAN = 120      # unité de Qt : un cran de molette vaut 120 huitièmes de degré
_APPUI, _RELACHE = QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease
_GESTES = {"clic": (_APPUI, _RELACHE), "appui": (_APPUI,), "relache": (_RELACHE,)}


def _souris(fenetre, natures: tuple, position: QPoint) -> None:
    """Dépose un appui, un relâchement ou les deux du bouton gauche, à cet endroit de la fenêtre."""
    gauche, aucun = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    for nature in natures:
        # Pendant un appui le bouton est tenu ; au relâchement il ne l'est plus.
        tenus = gauche if nature == _APPUI else aucun
        evenement = QMouseEvent(nature, QPointF(position), QPointF(fenetre.mapToGlobal(position)), gauche, tenus, Qt.KeyboardModifier.NoModifier)
        QCoreApplication.postEvent(fenetre, evenement)


def _touche(fenetre, touche: Qt.Key) -> None:
    """Dépose l'appui puis le relâchement d'une touche."""
    for nature in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QCoreApplication.postEvent(fenetre, QKeyEvent(nature, touche, Qt.KeyboardModifier.NoModifier))


def _tourner_molette(fenetre, position: QPoint, crans: int) -> None:
    """Fait défiler ce qui se trouve sous le point ; un nombre de crans négatif descend dans la page."""
    point = QPointF(position)
    evenement = QWheelEvent(point, QPointF(fenetre.mapToGlobal(position)), QPoint(), QPoint(0, crans * ANGLE_PAR_CRAN),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QCoreApplication.postEvent(fenetre, evenement)


def programmer_gestes(fenetre, description: str, telecommande=None) -> None:
    for morceau in filter(None, (m.strip() for m in description.split(";"))):
        delai, geste, position = morceau.split(":")
        if geste == "touche":
            # Un raccourci ne répond que dans la fenêtre active : on la demande d'abord, car une appli
            # lancée par un script ne l'est pas toujours.
            QTimer.singleShot(int(delai) - DELAI_ACTIVATION_MS, fenetre.requestActivate)
            QTimer.singleShot(int(delai), lambda t=getattr(Qt.Key, "Key_" + position): _touche(fenetre, t))
            continue
        if geste == "telecommande":
            # « action=valeur » pour celles qui en portent une (chaine=3).
            QTimer.singleShot(int(delai), lambda a=position: telecommande.recevoir(*a.split("=", 1)))
            continue
        if geste == "molette":
            x, y, crans = (int(v) for v in position.split(","))
            QTimer.singleShot(int(delai), lambda p=QPoint(x, y), c=crans: _tourner_molette(fenetre, p, c))
            continue
        x, y = (int(v) for v in position.split(","))
        if geste not in _GESTES:
            raise ValueError(f"Geste inconnu dans MIRE_GESTES : {geste}")
        # Valeurs fixées par défaut dans la fonction : chaque minuterie garde son propre geste.
        QTimer.singleShot(int(delai), lambda g=_GESTES[geste], p=QPoint(x, y): _souris(fenetre, g, p))
