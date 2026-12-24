"""
Essai : la fiche Raccourcis se lit en entier dans la plus petite fenêtre, et se referme toujours d'un clic.

Trop haute pour 960 x 600, elle défile. Une zone qui défile garde pour elle l'appui de la souris : sans précaution, le clic
qui referme la fiche ne marcherait plus. Mire est lancée sans fenêtre visible, sur une base factice ; molette, flèches et
clics passent par le vrai chemin des événements.

Lancement : python test_fiche_raccourcis.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

from test_debordements import DELAI_MAX_S, DEPART_MS, FACTEUR_BASE, ICI, LANCEUR, REPOS_MS, environnement

VARIABLE_FILS = "ESSAI_FICHE_RACCOURCIS"
MARQUE = "FICHE "
ELAN_MAX_MS, PAS_MS = 5000, 100
PETITE, GRANDE = (960, 600), (1440, 900)


def dans_mire() -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QPoint, QPointF, Qt, QTimer
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from mire import essais_gestes

    def jouer(fenetre) -> None:
        vus: dict[str, bool] = {}

        def descendants(element: QQuickItem):
            for enfant in element.childItems():
                yield enfant
                yield from descendants(enfant)

        def zone() -> QQuickItem:
            fiche = next(e for e in descendants(fenetre.contentItem()) if e.metaObject().className().startswith("FicheRaccourcis"))
            return next(e for e in descendants(fiche) if e.inherits("QQuickFlickable"))

        def ouvrir(taille: tuple[int, int]) -> QQuickItem:
            fenetre.resize(*taille)
            fenetre.setProperty("aideOuverte", True)
            QTest.qWait(REPOS_MS)
            return zone()

        def cliquer() -> bool:
            """Un clic au milieu de la fiche ; vrai si elle s'est refermée."""
            QTest.mouseClick(fenetre, Qt.LeftButton, Qt.NoModifier, QPoint(fenetre.width() // 2, fenetre.height() // 2))
            QTest.qWait(REPOS_MS)
            return not fenetre.property("aideOuverte")

        try:
            defilement = ouvrir(PETITE)
            course = defilement.property("contentHeight") - defilement.height()
            vus["en petite fenêtre, la fiche est plus haute que la place"] = course > 0
            vus["elle s'ouvre en haut"] = defilement.property("contentY") == 0
            for _ in range(20):
                QTest.keyClick(fenetre, Qt.Key_Down)
            QTest.qWait(REPOS_MS)
            vus["la flèche du bas mène à la dernière ligne, pas plus loin"] = abs(defilement.property("contentY") - course) < 1
            for _ in range(20):
                QTest.keyClick(fenetre, Qt.Key_Up)
            QTest.qWait(REPOS_MS)
            vus["la flèche du haut ramène en haut"] = defilement.property("contentY") == 0
            milieu = QPointF(fenetre.width() / 2, fenetre.height() / 2)
            QApplication.sendEvent(fenetre, QWheelEvent(milieu, milieu, QPoint(), QPoint(0, -240), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
            QTest.qWait(REPOS_MS)
            vus["la molette fait défiler"] = defilement.property("contentY") > 0
            # Pendant l'élan, un clic arrête le défilement au lieu de refermer, comme dans toute liste : on attend qu'il retombe.
            attendu_ms = 0
            while defilement.property("moving") and attendu_ms < ELAN_MAX_MS:
                QTest.qWait(PAS_MS)
                attendu_ms += PAS_MS
            vus["un clic referme la fiche qui défile"] = cliquer()
            defilement = ouvrir(GRANDE)
            vus["en grande fenêtre, tout tient et rien ne défile"] = not defilement.property("interactive")
            vus["un clic la referme aussi"] = cliquer()
            print(MARQUE + json.dumps(vus), flush=True)
        finally:
            fenetre.close()     # laissée ouverte, Mire retiendrait l'essai jusqu'à son délai

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: jouer(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), nom, "--facteur", FACTEUR_BASE], check=True, capture_output=True,
                       timeout=DELAI_MAX_S, env=environnement())
        donnees = Path(nom) / "donnees"
        fichier = donnees / "reglages.json"
        reglages = json.loads(fichier.read_text(encoding="utf-8"))
        reglages.setdefault("general", {}).update({"canape": "non", "depart": "fait", "fiches_en_ligne": False})
        fichier.write_text(json.dumps(reglages), encoding="utf-8")
        fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                              env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_GESTES="x", **{VARIABLE_FILS: "1"}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        print(f"ÉCHEC : rien n'a été relevé (code {fini.returncode})\n{fini.stderr[-1500:]}")
        return 1
    vus = json.loads(ligne[len(MARQUE):])
    for quoi, juste in vus.items():
        print(f"  {'ok    ' if juste else 'ÉCHEC '} {quoi}")
    print(f"Fiche Raccourcis : {sum(vus.values())} contrôles réussis sur {len(vus)}.")
    return 0 if all(vus.values()) else 1


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        dans_mire()
    else:
        sys.exit(main())
