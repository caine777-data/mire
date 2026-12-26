"""
Connexion SQLite de la bibliothèque, qui prévient quand elle ne peut plus écrire.

Disque plein ou dossier protégé : chaque reprise, chaque « vu », chaque playlist est alors perdu, et l'appelant ne reçoit qu'une
erreur parmi d'autres. Surveiller la connexion couvre toutes les écritures d'un coup, sans retoucher leurs dizaines d'endroits.
"""

import sqlite3
from collections.abc import Callable

# Le fichier ne peut pas grandir, ne s'écrit pas, est protégé, ou son journal ne peut pas être créé à côté.
ECRITURE_REFUSEE = frozenset({sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR, sqlite3.SQLITE_READONLY, sqlite3.SQLITE_CANTOPEN})
CODE_PRINCIPAL = 0xFF       # SQLite range ses précisions dans les octets au-dessus


class BaseSurveillee(sqlite3.Connection):
    """La connexion ordinaire ; « sur_refus » est appelée en plus, avant que l'erreur ne parte vers l'appelant."""

    sur_refus: Callable[[], None] | None = None

    def execute(self, *arguments):
        try:
            return super().execute(*arguments)
        except sqlite3.OperationalError as erreur:
            self._signaler(erreur)
            raise

    def executemany(self, *arguments):
        try:
            return super().executemany(*arguments)
        except sqlite3.OperationalError as erreur:
            self._signaler(erreur)
            raise

    def commit(self) -> None:
        try:
            super().commit()
        except sqlite3.OperationalError as erreur:
            self._signaler(erreur)
            raise

    def _signaler(self, erreur: sqlite3.OperationalError) -> None:
        if self.sur_refus is not None and erreur.sqlite_errorcode & CODE_PRINCIPAL in ECRITURE_REFUSEE:
            self.sur_refus()
