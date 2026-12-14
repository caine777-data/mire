"""
Journal de Mire : ce qui se passe mal est écrit dans un fichier, sur le poste de l'utilisateur.

L'appli installée n'a pas de console : sans ce journal, ses avertissements et ses erreurs partent dans
le vide, et quelqu'un qui signale « Mire se ferme quand j'ouvre ce film » ne peut rien fournir. On y
envoie les messages de `logging`, les erreurs Python non rattrapées (fil principal et fils de fond),
les avertissements de Qt et du QML, ce qui était écrit sur la sortie d'erreur, et la pile de chaque
fil si l'appli plante durement (`faulthandler`).

Rien ne sort du poste : le journal n'est jamais envoyé. Il peut contenir des noms de fichiers.
"""

import faulthandler
import logging
import logging.handlers
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QtMsgType, qInstallMessageHandler

NOM_DU_JOURNAL = "mire.log"
NOM_DES_PLANTAGES = "plantage.log"    # à part : faulthandler écrit par le système, hors de logging
TAILLE_MAX_OCTETS = 1_000_000         # au-delà, le journal tourne : on garde le fichier en cours et deux anciens
ANCIENS_GARDES = 2
BRUITS_DE_FERMETURE = ("QThreadStorage:",)
FORME = "%(asctime)s  %(levelname)-8s %(name)s : %(message)s"

# Gravité que logging donne à chaque nature de message de Qt.
GRAVITES_QT = {
    QtMsgType.QtDebugMsg: logging.DEBUG, QtMsgType.QtInfoMsg: logging.INFO, QtMsgType.QtWarningMsg: logging.WARNING,
    QtMsgType.QtCriticalMsg: logging.ERROR, QtMsgType.QtFatalMsg: logging.CRITICAL,
}


class _SortieVersJournal:
    """Tient lieu de sortie d'erreur quand il n'y en a pas (appli sans console) : chaque ligne écrite va au journal."""

    def __init__(self, journal: logging.Logger) -> None:
        self._journal = journal
        self._reste = ""

    def write(self, texte: str) -> int:
        self._reste += texte
        *lignes, self._reste = self._reste.split("\n")
        for ligne in lignes:
            if ligne.strip():
                self._journal.warning(ligne.rstrip())
        return len(texte)

    def flush(self) -> None:
        if self._reste.strip():
            self._journal.warning(self._reste.rstrip())
        self._reste = ""


def installer(dossier: Path, version: str) -> Path:
    """Ouvre le journal dans ce dossier et y dirige tout ce qui se perdait. Rend le dossier, pour le montrer à l'utilisateur.

    Un dossier où l'on ne peut pas écrire ne doit pas empêcher Mire de démarrer : on s'en passe alors,
    comme avant, et la raison est dite sur la sortie d'erreur s'il y en a une.
    """
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        fichier = logging.handlers.RotatingFileHandler(
            dossier / NOM_DU_JOURNAL, maxBytes=TAILLE_MAX_OCTETS, backupCount=ANCIENS_GARDES, encoding="utf-8")
        # Gardé ouvert jusqu'à la fin : faulthandler y écrit au moment du plantage, sans passer par Python.
        plantages = open(dossier / NOM_DES_PLANTAGES, "a", encoding="utf-8")  # noqa: SIM115
    except OSError as erreur:
        if sys.stderr is not None:
            print(f"Journal indisponible ({erreur}) : Mire continue sans.", file=sys.stderr)
        return dossier
    fichier.setFormatter(logging.Formatter(FORME))
    racine = logging.getLogger()
    racine.addHandler(fichier)
    racine.setLevel(logging.INFO)
    journal = logging.getLogger("mire")
    journal.info("Mire %s démarre (%s, Python %s)", version, sys.platform, sys.version.split()[0])

    faulthandler.enable(plantages)

    def erreur_non_rattrapee(nature, erreur, pile) -> None:
        journal.critical("Erreur non rattrapée", exc_info=(nature, erreur, pile))
        sys.__excepthook__(nature, erreur, pile)

    def erreur_d_un_fil(arguments: threading.ExceptHookArgs) -> None:
        journal.critical("Erreur non rattrapée dans le fil %s", arguments.thread.name if arguments.thread else "?",
                         exc_info=(arguments.exc_type, arguments.exc_value, arguments.exc_traceback))

    def message_de_qt(nature, contexte, message: str) -> None:
        # Bruit connu de la fermeture (sortie immédiate, voir lancer.py) : il noierait les vraies erreurs.
        if message.startswith(BRUITS_DE_FERMETURE):
            return
        # Les messages de mise au point de Qt sont nombreux et sans intérêt pour un diagnostic : on part de l'avertissement.
        gravite = GRAVITES_QT.get(nature, logging.WARNING)
        if gravite >= logging.WARNING:
            origine = f" ({Path(contexte.file).name}:{contexte.line})" if contexte.file else ""
            logging.getLogger("mire.qt").log(gravite, "%s%s", message, origine)
        # Depuis les sources, on garde le message à l'écran comme avant.
        if sys.__stderr__ is not None:
            print(message, file=sys.__stderr__)

    sys.excepthook = erreur_non_rattrapee
    threading.excepthook = erreur_d_un_fil
    qInstallMessageHandler(message_de_qt)
    # Appli sans console : ce que le code écrit encore sur la sortie d'erreur rejoint le journal.
    if sys.stderr is None:
        sys.stderr = _SortieVersJournal(logging.getLogger("mire.sortie"))
    return dossier


def fermer() -> None:
    """Vide les écritures en attente. À appeler avant une sortie immédiate (os._exit), qui ne le ferait pas."""
    logging.shutdown()
