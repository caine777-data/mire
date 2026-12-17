"""
Essai : la cadence (cadence.py) sert la première demande tout de suite, regroupe les suivantes, et ne perd pas la dernière.

C'est elle qui empêche une rafale de fiches en ligne de relire l'affichage à chaque fiche (audit de rapidité 0.65, B5).

Lancement : python test_cadence.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire.cadence import Cadence  # noqa: E402

INTERVALLE_MS = 200


def main() -> int:
    appli = QCoreApplication(sys.argv)
    faites: list[float] = []
    cadence = Cadence(lambda: faites.append(time.perf_counter()), INTERVALLE_MS)
    echecs: list[str] = []

    def attendre(secondes: float) -> None:
        fin = time.perf_counter() + secondes
        while time.perf_counter() < fin:
            appli.processEvents()
            time.sleep(0.005)

    def controler(nom: str, condition: bool) -> None:
        print(("  conforme  " if condition else "  ÉCHEC    ") + nom)
        if not condition:
            echecs.append(nom)

    cadence.demander()
    controler("la première demande est servie tout de suite", len(faites) == 1)
    for _ in range(20):
        cadence.demander()
    controler("les suivantes attendent la fin de l'intervalle", len(faites) == 1)
    attendre(INTERVALLE_MS / 1000 * 1.5)
    controler("la rafale est servie une seule fois, à la fin de l'intervalle", len(faites) == 2)
    attendre(INTERVALLE_MS / 1000 * 2)
    controler("rien de plus sans nouvelle demande", len(faites) == 2)
    cadence.demander()
    controler("après un repos, une demande est de nouveau servie tout de suite", len(faites) == 3)
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
