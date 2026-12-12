"""
Gestes de souris rejoués pour les essais d'écran (variable MIRE_GESTES).

Les clics passent par le même chemin que ceux d'une vraie souris : ils
vérifient donc ce qu'une capture seule ne montre pas (zones cliquables,
éléments qui se recouvrent). Sans la variable, ce module ne fait rien.

Format : « délai_ms:geste:x,y » séparés par des points-virgules, gestes
« clic », « appui » et « relache ». Exemple :
    MIRE_GESTES=6000:clic:1148,144;7000:appui:1200,60;9000:relache:1200,60
"""

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QTest

_GESTES = {"clic": QTest.mouseClick, "appui": QTest.mousePress, "relache": QTest.mouseRelease}


def programmer_gestes(fenetre, description: str) -> None:
    for morceau in filter(None, (m.strip() for m in description.split(";"))):
        delai, geste, position = morceau.split(":")
        x, y = (int(v) for v in position.split(","))
        if geste not in _GESTES:
            raise ValueError(f"Geste inconnu dans MIRE_GESTES : {geste}")
        # Valeurs fixées par défaut dans la fonction : chaque minuterie garde son propre geste.
        QTimer.singleShot(int(delai), lambda g=_GESTES[geste], p=QPoint(x, y): g(fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p))
