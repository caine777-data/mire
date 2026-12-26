"""
Essai : les écrans d'où l'on ne sortait pas, ou qui n'obéissaient pas (audit d'ergonomie de la 0.96.1).

Au Bureau, vrais clics : la première playlist se crée, son message ne couvre pas ses boutons, « Recherche » met le curseur dans
le champ, Échap ferme les volets du lecteur avant le film, retirer un profil demande un second appui. En Canapé, vraies touches :
la recherche s'atteint et se quitte, Retour renonce à une playlist, le retour sur l'accueil retrouve la carte quittée.
Mire est lancée sans fenêtre visible, sur une base factice sans playlist. La vidéo ne s'ouvre pas ainsi : « videoOuverte » la remplace.

Lancement : python test_impasses.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from test_debordements import DELAI_MAX_S, DEPART_MS, FACTEUR_BASE, ICI, LANCEUR, environnement

VARIABLE_FILS = "ESSAI_IMPASSES"
MARQUE = "IMPASSES "
MODES = ("bureau", "canape")
ATTENTE_MS = 450            # le temps qu'une page se place ou qu'un panneau s'ouvre


def dans_mire(mode: str) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QPointF, Qt, QTimer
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

        def touche(une) -> None:
            QTest.keyClick(fenetre, une)
            QTest.qWait(ATTENTE_MS)

        def taper(mots: str) -> None:
            for lettre in mots:         # keyClicks ne prend que des QWidget
                QTest.keyClick(fenetre, lettre)

        def element(texte: str, debut: bool = False) -> QQuickItem | None:
            """Le premier élément visible qui porte ce texte (ou le commence)."""
            for e in descendants(fenetre.contentItem()):
                for porte in (e.property("texte"), e.property("text"), e.property("placeholderText")):
                    if e.isVisible() and isinstance(porte, str) and (porte == texte or debut and porte.startswith(texte)):
                        return e
            return None

        def a_l_ecran(e: QQuickItem) -> bool:
            coin = e.mapToItem(None, QPointF(0, 0))
            return coin.y() >= 0 and coin.y() + e.height() <= fenetre.height()

        def cliquer(element: QQuickItem) -> None:
            centre = element.mapToItem(None, QPointF(element.width() / 2, element.height() / 2)).toPoint()
            QTest.mouseClick(fenetre, Qt.LeftButton, Qt.NoModifier, centre)
            QTest.qWait(ATTENTE_MS)

        def premiere_playlist() -> None:
            dire("aller('playlists')")
            cliquer(element("Nom de la playlist"))
            taper("Soir")
            cliquer(element("Créer la playlist"))
            vus["la première playlist se crée à la souris, avec son nom"] = dire("vuePlaylists.choisie") > 0 and dire("vuePlaylists.nomChoisie") == "Soir"
            message, renommer = element("Cette playlist est vide", debut=True), element("Renommer")
            vus["le message d'une playlist vide est sous ses boutons"] = bool(message and renommer) and (
                message.mapToItem(None, QPointF(0, 0)).y() >= renommer.mapToItem(None, QPointF(0, renommer.height())).y())
            dire("vuePlaylists.supprimer(); vuePlaylists.supprimer()")
            par_regles = element("Créer une playlist par règles")
            if par_regles:
                cliquer(par_regles)
            vus["une playlist par règles aussi"] = bool(par_regles) and dire("vuePlaylists.parRegles")

        def recherche_au_bureau() -> None:
            dire("aller('Films')")
            cliquer(element("Recherche"))
            taper("film")
            QTest.qWait(ATTENTE_MS)
            vus["« Recherche » : on tape tout de suite"] = dire("outils.champ.text") == "film"
            dire("aller('Films')")
            cliquer(element("Recherche"))
            vus["le texte présent est choisi, la première lettre le remplace"] = dire("outils.champ.selectedText") == "film"
            dire("outils.champ.text = ''")

        def echap_dans_le_lecteur() -> None:
            for quoi, ouvrir, reste in (("Image et son", "voletReglages.visible = true", "voletReglages.visible"),
                                        ("À suivre", "aSuivre = [bibliotheque.cheminsRayon()[0]]; voletSuite.ouvert = true", "voletSuite.visible")):
                dire("aller('Films'); videoOuverte = true")
                dire(ouvrir)
                ouvert = dire(reste)
                touche(Qt.Key_Escape)
                vus[f"Échap ferme « {quoi} », le film continue"] = bool(ouvert) and not dire(reste) and dire("videoOuverte")
                dire("videoOuverte = true; " + ouvrir)
                dire("arreterLecture()")
                vus[f"« {quoi} » se ferme avec le film"] = not dire(reste) and not dire("voletReglages.visible || voletSuite.ouvert")
            dire("videoOuverte = true")
            touche(Qt.Key_Escape)
            vus["sans volet, Échap arrête toujours le film"] = not dire("videoOuverte")
            dire("aSuivre = []")

        def retirer_un_profil() -> None:
            dire("bibliotheque.creerProfil('Alice', false, []); bibliotheque.creerProfil('Bob', false, [])")
            dire("aller('reglages'); pageReglages.section = 'famille'")
            noms = "bibliotheque.profils().map(p => p.nom).join()"
            avant = dire(noms)
            boutons = [e for e in descendants(dire("pageReglages")) if e.isVisible() and e.property("texte") == "Retirer"]
            actif = next(i for i, p in enumerate(dire("JSON.stringify(bibliotheque.profils().map(p => p.actif))").strip("[]").split(",")) if p in ("true", "1"))
            autre = boutons[1 - actif]
            cliquer(autre)
            vus["retirer un profil : le premier appui dit ce qui part"] = (
                dire(noms) == avant and autre.property("texte") == "Confirmer" and element("Si vous confirmez, ses reprises", debut=True) is not None)
            cliquer(autre)
            vus["le second le retire"] = dire("bibliotheque.profils().length") == 1

        def recherche_en_canape() -> None:
            dire("aller('accueil')")
            dire("outils.boutonCanape.forceActiveFocus()")
            touche(Qt.Key_Left)
            vus["Gauche depuis « Bureau » mène au champ"] = dire("outils.champ.activeFocus")
            touche(Qt.Key_Left)
            vus["puis à la colonne"] = not dire("outils.champ.activeFocus") and dire("activeFocusItem.actif === true")
            for nom, prendre, une in (("OK", "aller('Films'); focusRail()", Qt.Key_Return), ("Droite", "aller('recherche'); focusRail()", Qt.Key_Right)):
                dire(prendre)
                element("Recherche").parentItem().forceActiveFocus()
                touche(une)
                vus[f"{nom} sur « Recherche » entre dans le champ"] = dire("outils.champ.activeFocus") and dire("vue") == "recherche"
            touche(Qt.Key_Backspace)
            vus["Retour dans le champ vide revient à la colonne"] = dire("activeFocusItem.actif === true")
            dire("aller('accueil'); outils.champ.forceActiveFocus()")
            touche(Qt.Key_Down)
            vus["Bas quitte le champ"] = not dire("outils.champ.activeFocus")

        def renoncer_a_une_playlist() -> None:
            dire("aller('Films'); ouvrirCartouche(bibliotheque.cheminsRayon()[0], outils)")
            champ = "(activeFocusItem.placeholderText !== undefined ? activeFocusItem.text : null)"
            dire("cartouche.montrerVolet('playlists', 0)")
            propose = dire(champ)
            touche(Qt.Key_Backspace)
            vus[f"Retour sur le nom proposé (« {propose} ») renonce"] = bool(propose) and dire("cartouche.volet") == ""
            dire("cartouche.montrerVolet('playlists', 0)")
            taper("ab")
            touche(Qt.Key_Backspace)
            vus["sur un nom tapé, il efface une lettre"] = dire(champ) == "a"
            touche(Qt.Key_Backspace)
            vide = dire(champ) == ""
            touche(Qt.Key_Backspace)
            vus["sur le champ vidé, il renonce"] = vide and dire("cartouche.volet") == ""
            touche(Qt.Key_Backspace)
            vus["puis ferme le cartouche, sans playlist créée"] = not dire("cartouche.ouverte") and dire("bibliotheque.playlistsDe('').length") == 0

        def retour_sur_l_accueil() -> None:
            dire("aller('accueil'); focusRail()")
            touche(Qt.Key_Right)
            for _ in range(3):
                touche(Qt.Key_Down)
            for _ in range(2):
                touche(Qt.Key_Right)
            carte = "(activeFocusItem.nom || '?') + ' ' + (activeFocusItem.currentItem ? activeFocusItem.currentItem.chemin : '')"
            quittee = dire(carte)
            dire("videoOuverte = true")
            dire("arreterLecture(); bibliotheque.marquerVu(activeFocusItem.currentItem ? activeFocusItem.currentItem.chemin : '', false)")
            vus["au retour d'une vidéo, la carte quittée est retrouvée"] = dire(carte) == quittee
            vus["et elle est à l'écran"] = a_l_ecran(fenetre.activeFocusItem())
            touche(Qt.Key_Left)
            touche(Qt.Key_Left)
            touche(Qt.Key_Left)
            dire("focusRail()")
            touche(Qt.Key_Right)
            vus["depuis la colonne aussi, la rangée reprise est à l'écran"] = a_l_ecran(fenetre.activeFocusItem())

        try:
            for partie in ((premiere_playlist, recherche_au_bureau, echap_dans_le_lecteur, retirer_un_profil) if mode == "bureau"
                           else (recherche_en_canape, renoncer_a_une_playlist, retour_sur_l_accueil)):
                try:
                    partie()
                except Exception as erreur:         # une partie en panne n'empêche pas de jouer les autres
                    vus[f"{partie.__name__} : {type(erreur).__name__} {erreur}"] = False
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
    base_copiee = sqlite3.connect(donnees / "mire.sqlite")
    with base_copiee:
        for table in ("elements", "playlists", "extraits"):
            base_copiee.execute(f"DELETE FROM {table}")
    base_copiee.close()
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
