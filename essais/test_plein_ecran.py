"""
Essai : on sort du plein écran sans connaître F11, depuis n'importe quelle page.

Le bouton de la barre d'outils y entre et en sort, à la souris comme à la télécommande. Au Bureau, Échap en sort aussi, mais
en dernier : un panneau, une page ou une saisie ouverts se referment d'abord. En Canapé, Échap est la touche Retour et ne touche
pas à la fenêtre. Mire est lancée sans fenêtre visible, sur une base factice.

Lancement : python test_plein_ecran.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from test_debordements import DELAI_MAX_S, DEPART_MS, FACTEUR_BASE, ICI, LANCEUR, environnement

VARIABLE_FILS = "ESSAI_PLEIN_ECRAN"
MARQUE = "PLEIN "
MODES = ("bureau", "canape")
PAGES = ("accueil", "Films", "Séries", "Musique", "playlists", "chaines", "recherche", "reglages")
ATTENTE_MS = 450            # le temps qu'une page se place ou qu'un panneau s'ouvre
ENTRER, SORTIR = "Plein écran", "Quitter le plein écran"


def dans_mire(mode: str) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QPointF, Qt, QTimer
    from PySide6.QtGui import QWindow
    from PySide6.QtQml import QQmlExpression, qmlContext
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from mire import essais_gestes

    def descendants(element: QQuickItem):
        for enfant in element.childItems():
            yield enfant
            yield from descendants(enfant)

    def jouer(fenetre) -> None:
        vus: dict[str, bool] = {}

        def dire(script: str):
            expression = QQmlExpression(qmlContext(fenetre), fenetre, script)
            valeur = expression.evaluate()
            if expression.hasError():
                raise RuntimeError(expression.error().toString())
            QTest.qWait(ATTENTE_MS)
            return valeur[0] if isinstance(valeur, tuple) else valeur

        def plein() -> bool:
            return fenetre.visibility() == QWindow.Visibility.FullScreen

        def mettre_en_plein() -> None:
            if not plein():
                dire("basculerPleinEcran()")

        def touche(une) -> None:
            QTest.keyClick(fenetre, une)
            QTest.qWait(ATTENTE_MS)

        def bouton(texte: str) -> QQuickItem | None:
            return next((e for e in descendants(dire("outils")) if e.property("texte") == texte and e.isVisible()), None)

        def cliquer(element: QQuickItem) -> None:
            centre = element.mapToItem(None, QPointF(element.width() / 2, element.height() / 2)).toPoint()
            QTest.mouseClick(fenetre, Qt.LeftButton, Qt.NoModifier, centre)
            QTest.qWait(ATTENTE_MS)

        def bouton_au_bureau() -> None:
            fautives = []
            for page in PAGES:
                dire(f"aller('{page}')")
                entrer = bouton(ENTRER)
                if entrer is None:
                    fautives.append(page)
                    continue
                cliquer(entrer)
                sortir = bouton(SORTIR) if plein() else None
                if sortir is None or sortir.property("picto") != "quitter_plein_ecran":
                    fautives.append(page)
                    continue
                cliquer(sortir)
                if fenetre.visibility() != QWindow.Visibility.Windowed or bouton(ENTRER) is None:
                    fautives.append(page)
            vus[f"le bouton entre en plein écran et en sort sur les {len(PAGES)} pages (en faute : {fautives or 'aucune'})"] = not fautives
            fenetre.showMaximized()
            QTest.qWait(ATTENTE_MS)
            cliquer(bouton(ENTRER))
            cliquer(bouton(SORTIR))
            vus["une fenêtre agrandie le redevient"] = fenetre.visibility() == QWindow.Visibility.Maximized
            fenetre.showNormal()
            QTest.qWait(ATTENTE_MS)

        def echap_au_bureau() -> None:
            dire("aller('accueil')")
            touche(Qt.Key_Escape)
            vus["en fenêtre, Échap ne change rien"] = fenetre.visibility() == QWindow.Visibility.Windowed
            for quoi, prendre in (("sans rien de choisi", "contentItem.forceActiveFocus()"), ("depuis la colonne de gauche", "focusRail()"),
                                  ("depuis la recherche", "outils.champ.forceActiveFocus()")):
                mettre_en_plein()
                dire(prendre)
                touche(Qt.Key_Escape)
                vus[f"Échap sort du plein écran {quoi}"] = not plein()
            # Ce qui est ouvert se referme d'abord ; l'appui suivant seulement sort du plein écran.
            film = "bibliotheque.cheminsRayon()[0]"
            for quoi, ouvrir, reste_ouvert in (
                    ("l'aide", "aideOuverte = true", "aideOuverte"),
                    ("la page d'un film", f"aller('Films'); ficheOuverte = {film}", "ficheOuverte !== ''"),
                    ("le menu d'un titre", f"aller('Films'); ouvrirCartouche({film}, outils)", "cartouche.ouverte"),
                    ("le panneau « Corriger »", f"aller('Films'); corrigerTitre({film})", "panneauCorriger.ouverte"),
                    ("le Guide", "ouvrirGuide()", "guideOuvert"),
                    ("le panneau des radios", "aller('chaines'); panneauRadio.ouvrir()", "panneauRadio.visible"),
                    ("les fichiers à vérifier", "aller('reglages'); pageReglages.aVerifierOuvert = true", "pageReglages.aVerifierOuvert")):
                mettre_en_plein()
                dire(ouvrir)
                ouvert = dire(reste_ouvert)
                touche(Qt.Key_Escape)
                ferme_d_abord = plein() and not dire(reste_ouvert)
                touche(Qt.Key_Escape)
                vus[f"{quoi} : Échap ferme, puis sort du plein écran"] = bool(ouvert) and ferme_d_abord and not plein()

        def telecommande() -> None:
            dire("aller('accueil')")
            dire("outils.boutonCanape.forceActiveFocus()")
            touche(Qt.Key_Right)
            focus = fenetre.activeFocusItem()
            vus["Droite mène au bouton du plein écran"] = focus.property("texte") == ENTRER
            touche(Qt.Key_Return)
            vus["Entrée met en plein écran"] = plein() and focus.property("texte") == SORTIR
            touche(Qt.Key_Escape)
            vus["Retour ne sort pas du plein écran"] = plein()
            focus.forceActiveFocus()
            touche(Qt.Key_Left)
            vus["Gauche revient au bouton d'à côté"] = fenetre.activeFocusItem() == dire("outils.boutonCanape")
            dire("aller('Films')")
            focus.forceActiveFocus()
            touche(Qt.Key_Down)
            en_main = fenetre.activeFocusItem()
            vus["Bas descend dans la page"] = en_main is not None and en_main != focus and en_main not in list(descendants(dire("outils")))
            focus.forceActiveFocus()
            touche(Qt.Key_Return)
            vus["Entrée en sort"] = not plein()

        try:
            for partie in ((bouton_au_bureau, echap_au_bureau) if mode == "bureau" else (telecommande,)):
                partie()
        except Exception as erreur:         # Qt avalerait l'exception, et l'essai finirait sans rien dire
            vus[f"{type(erreur).__name__} : {erreur}"] = False
        finally:
            print(MARQUE + json.dumps(vus), flush=True)
            fenetre.close()

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: jouer(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


def jouer_un_mode(mode: str, base: Path) -> tuple[dict[str, bool], str]:
    donnees = base.parent / mode
    shutil.copytree(base, donnees)
    fichier = donnees / "reglages.json"
    reglages = json.loads(fichier.read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if mode == "canape" else "non", "depart": "fait", "fiches_en_ligne": False,
                                               "decouvrir": "fait"})
    fichier.write_text(json.dumps(reglages), encoding="utf-8")
    fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                          env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_GESTES="x", MIRE_LANGUE="fr", **{VARIABLE_FILS: mode}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        return {f"{mode} : rien n'a été relevé (code {fini.returncode})": False}, fini.stderr[-1500:]
    plaintes = [p for p in fini.stderr.splitlines() if ".qml:" in p]
    return {**json.loads(ligne[len(MARQUE):]), f"{mode} : aucune plainte du QML": not plaintes}, "\n".join(plaintes[:5])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), nom, "--facteur", FACTEUR_BASE], check=True, capture_output=True,
                       timeout=DELAI_MAX_S, env=environnement())
        with ThreadPoolExecutor(len(MODES)) as ensemble:
            resultats = list(ensemble.map(lambda mode: jouer_un_mode(mode, Path(nom) / "donnees"), MODES))
    vus = {quoi: juste for controles, _detail in resultats for quoi, juste in controles.items()}
    for quoi, juste in vus.items():
        print(f"  {'ok    ' if juste else 'ÉCHEC '} {quoi}")
    for _controles, detail in resultats:
        if detail:
            print(detail)
    print(f"{sum(vus.values())} contrôles réussis sur {len(vus)}.")
    return 0 if all(vus.values()) else 1


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        dans_mire(os.environ[VARIABLE_FILS])
    else:
        sys.exit(main())
