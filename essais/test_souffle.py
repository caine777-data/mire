"""
Essai : le mpv du souffle de la neige (zapping) est arrêté après un temps sans zapping, puis recréé au suivant.

Une sortie son tenue ouverte toute la séance empêche certains périphériques de se mettre en veille (audit 0.61, C2).
Le délai d'une minute est ramené ici à une demi-seconde. Aucun fichier requis : le souffle est fabriqué par mpv.

Lancement : python test_souffle.py   (code de sortie 1 si un contrôle échoue)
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

REPOS_ESSAI_MS = 500
ATTENTE_APRES_REPOS_MS = 1500
DUREE_SOUFFLE_MS = 300


def main() -> int:
    appli = QGuiApplication(sys.argv)
    lecteur = LecteurMpv()
    lecteur.mpv["vid"] = "no"
    lecteur.mpv["ao"] = "null"
    lecteur._repos_du_souffle.setInterval(REPOS_ESSAI_MS)
    echecs: list[str] = []

    def premier_zapping() -> None:
        lecteur.souffler()
        if lecteur._mpv_souffle is None:
            echecs.append("Le premier zapping n'a pas créé le souffle")
        QTimer.singleShot(DUREE_SOUFFLE_MS, lecteur.taireSouffle)
        QTimer.singleShot(DUREE_SOUFFLE_MS + ATTENTE_APRES_REPOS_MS, apres_le_repos)

    def apres_le_repos() -> None:
        if lecteur._mpv_souffle is not None:
            echecs.append("Le souffle est resté ouvert après le repos")
        lecteur.souffler()
        if lecteur._mpv_souffle is None or lecteur._mpv_souffle.pause:
            echecs.append("Le zapping suivant n'a pas recréé un souffle qui joue")
        # Deux zappings rapprochés : le souffle reste ouvert entre eux.
        lecteur.taireSouffle()
        QTimer.singleShot(REPOS_ESSAI_MS // 5, zapping_rapproche)

    def zapping_rapproche() -> None:
        souffle = lecteur._mpv_souffle
        lecteur.souffler()
        if souffle is None or lecteur._mpv_souffle is not souffle:
            echecs.append("Deux zappings rapprochés ont recréé le souffle")
        appli.quit()

    QTimer.singleShot(0, premier_zapping)
    QTimer.singleShot(20000, lambda: (echecs.append("Essai trop long"), appli.quit()))
    appli.exec()
    for echec in echecs:
        print("ÉCHEC ", echec)
    print("Souffle : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.stdout.flush()
    # Sortie directe : les mpv encore ouverts n'ont pas à être fermés proprement pour un essai.
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
