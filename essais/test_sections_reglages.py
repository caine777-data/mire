"""
Essai : une section des Réglages s'ouvre toujours à son début.

Les sections partagent une seule zone qui défile : la suivante s'ouvrait à la hauteur où l'on avait laissé la précédente.
Mire est lancée sans fenêtre visible, sur une base factice ; chaque section est ouverte depuis le sommaire, au clic puis à
Entrée, après avoir fait défiler celle d'avant.

Lancement : python test_sections_reglages.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

from test_debordements import DELAI_MAX_S, DEPART_MS, FACTEUR_BASE, ICI, LANCEUR, REPOS_MS, environnement

VARIABLE_FILS = "ESSAI_SECTIONS_REGLAGES"
MARQUE = "SECTIONS "
TAILLE = (1100, 520)                # assez basse pour que la plupart des sections ne tiennent pas
MIN_SECTIONS_LONGUES = 4            # en deçà, l'essai ne prouverait plus rien


def dans_mire() -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QPointF, Qt, QTimer
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from mire import essais_gestes

    def descendants(element: QQuickItem):
        for enfant in element.childItems():
            yield enfant
            yield from descendants(enfant)

    def jouer(fenetre) -> None:
        vus: dict[str, bool] = {}
        try:
            fenetre.resize(*TAILLE)
            QTest.qWait(REPOS_MS)
            page = next(e for e in descendants(fenetre.contentItem()) if e.metaObject().className().startswith("PageReglages"))
            sommaire, zone = [e for e in page.childItems() if e.inherits("QQuickFlickable")][:2]
            entrees = [e for e in descendants(sommaire) if e.property("actif") is not None]
            for moyen in ("clic", "Entrée"):
                longues, fautives = 0, []
                for rang, entree in enumerate(entrees):
                    # La section d'avant est laissée tout en bas.
                    fin = zone.property("contentHeight") - zone.height()
                    longues += fin > 0
                    zone.setProperty("contentY", max(0, fin))
                    if moyen == "clic":
                        haut = entree.y()
                        sommaire.setProperty("contentY", max(0, min(haut, sommaire.property("contentHeight") - sommaire.height())))
                        QTest.qWait(50)
                        centre = entree.mapToItem(None, QPointF(entree.width() / 2, entree.height() / 2)).toPoint()
                        QTest.mouseClick(fenetre, Qt.LeftButton, Qt.NoModifier, centre)
                    else:
                        entree.forceActiveFocus()
                        QTest.keyClick(fenetre, Qt.Key_Return)
                    QTest.qWait(150)
                    if not entree.property("actif") or zone.property("contentY") != 0:
                        fautives.append(rang)
                vus[f"{moyen} : les {len(entrees)} sections s'ouvrent à leur début (en faute : {fautives or 'aucune'})"] = not fautives
                vus[f"{moyen} : {longues} sections dépassaient de l'écran"] = longues >= MIN_SECTIONS_LONGUES
        except Exception as erreur:         # Qt avalerait l'exception, et l'essai finirait sans rien dire
            vus[f"{type(erreur).__name__} : {erreur}"] = False
        finally:
            print(MARQUE + json.dumps(vus), flush=True)
            fenetre.close()

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: jouer(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), nom, "--facteur", FACTEUR_BASE], check=True, capture_output=True,
                       timeout=DELAI_MAX_S, env=environnement())
        fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                              env=environnement(MIRE_DONNEES=str(Path(nom) / "donnees"), MIRE_OUVERTURE="aucune", MIRE_GESTES="x", MIRE_LANGUE="fr",
                                                MIRE_VUE="reglages", **{VARIABLE_FILS: "oui"}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        print(f"Rien n'a été relevé (code {fini.returncode}).", fini.stderr[-1500:], sep="\n")
        return 1
    vus = json.loads(ligne[len(MARQUE):])
    for quoi, juste in vus.items():
        print(f"  {'ok    ' if juste else 'ÉCHEC '} {quoi}")
    print(f"{sum(vus.values())} contrôles réussis sur {len(vus)}.")
    return 0 if all(vus.values()) else 1


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        dans_mire()
    else:
        sys.exit(main())
