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
que lui donne Qt (Up, Down, Space, Return, Ctrl+Up...). La molette s'écrit « délai_ms:molette:x,y,crans »
(crans négatifs pour descendre). Une action de la télécommande sur téléphone s'écrit « délai_ms:telecommande:action » (ou « action=valeur »), un clic droit « délai_ms:clicdroit:x,y », un texte tapé « délai_ms:texte:mot »,
un glisser « délai_ms:glisse:x1,y1,x2,y2 » (appui, déplacement par petits pas, relâchement), un survol « délai_ms:survol:x,y »,
un fichier de l'Explorateur tenu au-dessus de la fenêtre « délai_ms:survole:chemin », ou lâché dedans « délai_ms:depose:chemin »,
une photo de toute la fenêtre « délai_ms:photo:nom » (rangée à côté de MIRE_CAPTURE) :
elle entre là où le serveur la remet à l'interface, sans passer par le réseau. Exemple :
    MIRE_GESTES=6000:clic:1148,144;7000:appui:1200,60;9000:relache:1200,60;9500:touche:Up
"""

import importlib
import os
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QMimeData, QPoint, QPointF, Qt, QTimer, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QKeyEvent, QMouseEvent, QWheelEvent

DELAI_ACTIVATION_MS = 300
PAS_DE_GLISSE = 12        # déplacements entre l'appui et le relâchement d'un glisser
DELAI_PAS_MS = 30
ANGLE_PAR_CRAN = 120      # unité de Qt : un cran de molette vaut 120 huitièmes de degré
_APPUI, _RELACHE = QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease
_GESTES = {"clic": (_APPUI, _RELACHE), "appui": (_APPUI,), "relache": (_RELACHE,)}


def _souris(fenetre, natures: tuple, position: QPoint, gauche=Qt.MouseButton.LeftButton) -> None:
    """Dépose un appui, un relâchement ou les deux d'un bouton (le gauche, sauf mention), à cet endroit de la fenêtre."""
    aucun = Qt.MouseButton.NoButton
    for nature in natures:
        # Pendant un appui le bouton est tenu ; au relâchement il ne l'est plus.
        tenus = gauche if nature == _APPUI else aucun
        evenement = QMouseEvent(nature, QPointF(position), QPointF(fenetre.mapToGlobal(position)), gauche, tenus, Qt.KeyboardModifier.NoModifier)
        QCoreApplication.postEvent(fenetre, evenement)


def _glisser(fenetre, depart: QPoint, arrivee: QPoint) -> None:
    """Appuie, déplace le pointeur par petits pas jusqu'à l'arrivée, relâche : un glisser-déposer à la souris.

    Passe par QTest, qui fait entrer les gestes comme le ferait le système : un simple postEvent de déplacements
    n'éveille pas les DragHandler de Qt Quick. Les pas sont étalés dans le temps, sinon Qt n'y voit qu'un saut.
    """
    # Chargé par son nom, ici seulement : QtTest ne sert qu'à cet essai et n'a pas à être embarqué dans l'appli compilée.
    QTest = importlib.import_module("PySide6.QtTest").QTest
    gauche, aucune = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(fenetre, gauche, aucune, depart)
    for pas in range(1, PAS_DE_GLISSE + 1):
        point = QPoint(depart.x() + (arrivee.x() - depart.x()) * pas // PAS_DE_GLISSE, depart.y() + (arrivee.y() - depart.y()) * pas // PAS_DE_GLISSE)
        QTimer.singleShot(pas * DELAI_PAS_MS, lambda p=point: QTest.mouseMove(fenetre, p))
    QTimer.singleShot((PAS_DE_GLISSE + 1) * DELAI_PAS_MS, lambda: QTest.mouseRelease(fenetre, gauche, aucune, arrivee))


def lire_touche(nom: str) -> tuple[Qt.Key, Qt.KeyboardModifier]:
    """« Up » ou « Ctrl+Up » : la touche et ce qui est tenu avec elle."""
    avec, _, touche = nom.rpartition("+")
    return getattr(Qt.Key, "Key_" + touche), Qt.KeyboardModifier.ControlModifier if avec == "Ctrl" else Qt.KeyboardModifier.NoModifier


def _touche(fenetre, touche: Qt.Key, avec: Qt.KeyboardModifier) -> None:
    """Dépose l'appui puis le relâchement d'une touche."""
    for nature in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QCoreApplication.postEvent(fenetre, QKeyEvent(nature, touche, avec))


def _ecrire(fenetre, texte: str) -> None:
    """Tape un texte, caractère par caractère, là où est le focus (un champ de saisie)."""
    for caractere in texte:
        for nature in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            QCoreApplication.postEvent(fenetre, QKeyEvent(nature, Qt.Key.Key_unknown, Qt.KeyboardModifier.NoModifier, caractere))


def _tourner_molette(fenetre, position: QPoint, crans: int) -> None:
    """Fait défiler ce qui se trouve sous le point ; un nombre de crans négatif descend dans la page."""
    point = QPointF(position)
    evenement = QWheelEvent(point, QPointF(fenetre.mapToGlobal(position)), QPoint(), QPoint(0, crans * ANGLE_PAR_CRAN),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QCoreApplication.postEvent(fenetre, evenement)


def _deposer(fenetre, chemin: str, lacher: bool) -> None:
    """Un fichier ou un dossier venu de l'Explorateur : au-dessus de la fenêtre, puis lâché si on le demande."""
    contenu = QMimeData()
    contenu.setUrls([QUrl.fromLocalFile(chemin)])
    ou, avec = QPoint(fenetre.width() // 2, fenetre.height() // 2), Qt.KeyboardModifier.NoModifier
    QCoreApplication.sendEvent(fenetre, QDragEnterEvent(ou, Qt.DropAction.CopyAction, contenu, Qt.MouseButton.LeftButton, avec))
    if lacher:
        QCoreApplication.sendEvent(fenetre, QDropEvent(QPointF(ou), Qt.DropAction.CopyAction, contenu, Qt.MouseButton.LeftButton, avec))


def programmer_gestes(fenetre, description: str, telecommande=None) -> None:
    for morceau in filter(None, (m.strip() for m in description.split(";"))):
        delai, geste, position = morceau.split(":", 2)     # la valeur peut contenir des deux-points (un chemin Windows)
        if geste == "touche":
            # Un raccourci ne répond que dans la fenêtre active : on la demande d'abord, car une appli
            # lancée par un script ne l'est pas toujours.
            QTimer.singleShot(int(delai) - DELAI_ACTIVATION_MS, fenetre.requestActivate)
            QTimer.singleShot(int(delai), lambda t=lire_touche(position): _touche(fenetre, *t))
            continue
        if geste == "telecommande":
            # « action=valeur » pour celles qui en portent une (chaine=3).
            QTimer.singleShot(int(delai), lambda a=position: telecommande.recevoir(*a.split("=", 1)))
            continue
        if geste == "photo":
            # Toute la fenêtre, volets et menus compris (la capture ordinaire ne prend que la scène). Pas pendant une lecture :
            # le fil d'interface attendrait le fil de rendu, qui attend lui-même Python (voir AGENTS.md, blocage élucidé).
            cible = Path(os.environ["MIRE_CAPTURE"]).with_name(position + ".png")
            QTimer.singleShot(int(delai), lambda c=cible: fenetre.grabWindow().save(str(c)))
            continue
        if geste == "texte":
            QTimer.singleShot(int(delai), lambda t=position: _ecrire(fenetre, t))
            continue
        if geste in ("survole", "depose"):
            QTimer.singleShot(int(delai), lambda c=position, g=geste: _deposer(fenetre, c, g == "depose"))
            continue
        if geste == "clicdroit":
            x, y = (int(v) for v in position.split(","))
            QTimer.singleShot(int(delai), lambda p=QPoint(x, y): _souris(fenetre, (_APPUI, _RELACHE), p, Qt.MouseButton.RightButton))
            continue
        if geste == "glisse":
            x1, y1, x2, y2 = (int(v) for v in position.split(","))
            QTimer.singleShot(int(delai), lambda a=QPoint(x1, y1), b=QPoint(x2, y2): _glisser(fenetre, a, b))
            continue
        if geste == "survol":
            # Par QTest, comme le glisser : un déplacement déposé dans la file n'éveille pas les HoverHandler.
            x, y = (int(v) for v in position.split(","))
            QTimer.singleShot(int(delai), lambda p=QPoint(x, y): importlib.import_module("PySide6.QtTest").QTest.mouseMove(fenetre, p))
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
