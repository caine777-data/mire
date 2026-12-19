"""
Essai : deux titres au même format de son, l'un après l'autre, ne font pas croire à Mire que le second est muet.

mpv n'annonce pas le retour d'un format inchangé ; de la 0.75.5 à la 0.76.1, le deuxième titre affichait « Le son de ce
fichier n'a pas pu être décodé », et un épisode à plusieurs pistes changeait de langue tout seul.
Les titres sont des sons fabriqués par mpv (lavfi) : aucun échantillon n'est requis.

Lancement : python test_son_reconnu.py   (code de sortie 1 si un contrôle échoue)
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

from mire.lecteur import DELAI_VERIFICATION_MS, LecteurMpv  # noqa: E402

TITRES = ["av://lavfi:sine=frequency=440:duration=1", "av://lavfi:sine=frequency=300:duration=30"]
APRES_VERIFICATION_MS = DELAI_VERIFICATION_MS + 1500
ATTENTE_MAX_MS = 20000


def main() -> int:
    appli = QGuiApplication(sys.argv)
    lecteur = LecteurMpv()
    lecteur.mpv["vid"] = "no"
    lecteur.mpv["ao"] = "null"
    lecteur.contexte_rendu = object()     # sans surface de rendu, « ouvrir » attendrait une fenêtre
    lecteur.garderTrace(False)
    alertes: list[str] = []
    verifications: list[str] = []
    lecteur.alerte.connect(alertes.append)
    lecteur._params_relus.connect(lambda: verifications.append(lecteur.chemin))

    def ouvrir_second() -> None:
        lecteur.ouvrir(TITRES[1], 0)
        QTimer.singleShot(APRES_VERIFICATION_MS, appli.quit)

    lecteur.fini.connect(ouvrir_second)
    QTimer.singleShot(0, lambda: lecteur.ouvrir(TITRES[0], 0))
    QTimer.singleShot(ATTENTE_MAX_MS, appli.quit)
    appli.exec()

    echecs = [f"alerte à tort : {alerte}" for alerte in alertes]
    if TITRES[1] not in verifications:
        echecs.append("le second titre n'a jamais été vérifié : l'essai ne prouve rien")
    for echec in echecs:
        print("ÉCHEC ", echec)
    print("Son reconnu : " + ("conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.stdout.flush()
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
