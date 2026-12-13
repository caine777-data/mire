"""
Gestes de souris et touches rejoués pour les essais d'écran (variable MIRE_GESTES).

Les clics passent par le même chemin que ceux d'une vraie souris : ils
vérifient donc ce qu'une capture seule ne montre pas (zones cliquables,
éléments qui se recouvrent). Sans la variable, ce module ne fait rien.

Format : « délai_ms:geste:x,y » séparés par des points-virgules, gestes
« clic », « appui » et « relache ». Une touche s'écrit « délai_ms:touche:Nom », avec le nom
que lui donne Qt (Up, Down, Space, Return...). La molette s'écrit « délai_ms:molette:x,y,crans »
(crans négatifs pour descendre). Exemple :
    MIRE_GESTES=6000:clic:1148,144;7000:appui:1200,60;9000:relache:1200,60;9500:touche:Up
"""

from PySide6.QtCore import QCoreApplication, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest

DELAI_ACTIVATION_MS = 300
ANGLE_PAR_CRAN = 120      # unité de Qt : un cran de molette vaut 120 huitièmes de degré
_GESTES = {"clic": QTest.mouseClick, "appui": QTest.mousePress, "relache": QTest.mouseRelease}


def _tourner_molette(fenetre, position: QPoint, crans: int) -> None:
    """Fait défiler ce qui se trouve sous le point ; un nombre de crans négatif descend dans la page."""
    point = QPointF(position)
    evenement = QWheelEvent(point, QPointF(fenetre.mapToGlobal(position)), QPoint(), QPoint(0, crans * ANGLE_PAR_CRAN),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QCoreApplication.sendEvent(fenetre, evenement)


def programmer_gestes(fenetre, description: str) -> None:
    for morceau in filter(None, (m.strip() for m in description.split(";"))):
        delai, geste, position = morceau.split(":")
        if geste == "touche":
            # Un raccourci ne répond que dans la fenêtre active : on la demande d'abord, car une appli
            # lancée par un script ne l'est pas toujours.
            QTimer.singleShot(int(delai) - DELAI_ACTIVATION_MS, fenetre.requestActivate)
            QTimer.singleShot(int(delai), lambda t=getattr(Qt.Key, "Key_" + position): QTest.keyClick(fenetre, t))
            continue
        if geste == "molette":
            x, y, crans = (int(v) for v in position.split(","))
            QTimer.singleShot(int(delai), lambda p=QPoint(x, y), c=crans: _tourner_molette(fenetre, p, c))
            continue
        x, y = (int(v) for v in position.split(","))
        if geste not in _GESTES:
            raise ValueError(f"Geste inconnu dans MIRE_GESTES : {geste}")
        # Valeurs fixées par défaut dans la fonction : chaque minuterie garde son propre geste.
        QTimer.singleShot(int(delai), lambda g=_GESTES[geste], p=QPoint(x, y): g(fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p))
