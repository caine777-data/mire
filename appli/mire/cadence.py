"""
Cadence : faire tout de suite ce qu'on demande, puis au plus une fois par intervalle tant que les demandes pleuvent.

Sert aux rafales venues d'un fil de fond (des centaines de fiches en ligne d'affilée) : la première demande est
servie sans retard, celle d'un geste de l'utilisateur comprise ; les suivantes sont regroupées en une seule,
faite à la fin de l'intervalle. Aucune demande n'est perdue : la dernière d'une rafale est toujours servie.
"""

from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer


class Cadence(QObject):
    def __init__(self, action: Callable[[], None], intervalle_ms: int, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._action = action
        self._en_attente = False
        self._minuterie = QTimer(self, singleShot=True, interval=intervalle_ms)
        self._minuterie.timeout.connect(self._echeance)

    def demander(self) -> None:
        """Fait l'action maintenant, ou à la fin de l'intervalle en cours si elle vient d'être faite."""
        if self._minuterie.isActive():
            self._en_attente = True
            return
        self._action()
        self._minuterie.start()

    def _echeance(self) -> None:
        if self._en_attente:
            self._en_attente = False
            self._action()
            self._minuterie.start()
