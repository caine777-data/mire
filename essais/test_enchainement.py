"""
Essai : un titre ouvert juste après un titre arrivé au bout démarre bien (il ne reste pas en pause à 0:00).

Avec keep-open, mpv garde une pause interne en fin de fichier ; tant que le lecteur remettait la pause à
« non » AVANT de charger le titre suivant, l'épisode lancé par l'annonce restait figé (défaut vu en 0.61.0).
Les deux titres sont des sons fabriqués par mpv lui-même (lavfi) : aucun fichier d'échantillon n'est requis.

Lancement : python test_enchainement.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from mire.lecteur import LecteurMpv  # noqa: E402

PREMIER = "av://lavfi:sine=frequency=440:duration=2"
SECOND = "av://lavfi:sine=frequency=300:duration=8"
ATTENTE_MAX_MS = 20000
PERIODE_MS = 50
LECTURE_ATTENDUE_S = 1.0       # le second doit avoir avancé d'au moins cela...
DELAI_CONTROLE_MS = 2500       # ...ce temps après son ouverture
# Dans Mire, l'annonce décompte 10 s sur la dernière image : sans ce temps passé au bout, mpv ne montre pas le défaut.
REPOS_EN_FIN_MS = 1000


def main() -> int:
    appli = QGuiApplication(sys.argv)
    lecteur = LecteurMpv()
    lecteur.mpv["vid"] = "no"
    lecteur.mpv["ao"] = "null"
    lecteur.contexte_rendu = object()     # sans surface de rendu, « ouvrir » attendrait une fenêtre
    lecteur.garderTrace(False)            # rien à noter en base : il n'y en a pas
    echecs: list[str] = []
    fins: list[str] = []
    lecteur.fini.connect(lambda: fins.append(lecteur.chemin))
    etape = {"nom": "ouverture"}

    def controler() -> None:
        position = lecteur.mpv.time_pos or 0.0
        if lecteur.mpv.pause or position < LECTURE_ATTENDUE_S:
            echecs.append(f"Le titre suivant ne joue pas : pause = {lecteur.mpv.pause}, position = {position:.2f} s")
        appli.quit()

    def avancer() -> None:
        if etape["nom"] == "ouverture":
            lecteur.ouvrir(PREMIER, 0)
            etape["nom"] = "premier"
        elif etape["nom"] == "premier" and fins:
            etape["nom"] = "repos"
            QTimer.singleShot(REPOS_EN_FIN_MS, ouvrir_second)

    def ouvrir_second() -> None:
        # Comme l'annonce de l'épisode suivant : le premier est au bout depuis un moment, on ouvre le suivant.
        lecteur.ouvrir(SECOND, 0)
        etape["nom"] = "second"
        QTimer.singleShot(DELAI_CONTROLE_MS, controler)

    minuterie = QTimer()
    minuterie.timeout.connect(avancer)
    minuterie.start(PERIODE_MS)
    QTimer.singleShot(ATTENTE_MAX_MS, lambda: (echecs.append(f"Trop long, arrêté à l'étape « {etape['nom']} »"), appli.quit()))
    appli.exec()

    for echec in echecs:
        print("ÉCHEC ", echec)
    print("Enchaînement : " + ("conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.stdout.flush()
    # Sortie directe, comme test_lecteur.py : défaire mpv et Qt objet par objet n'apporte rien à un essai.
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
