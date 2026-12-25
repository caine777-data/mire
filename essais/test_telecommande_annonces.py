"""
Essai : en Canapé, ce qui était hors de portée de la télécommande ne l'est plus.

L'annonce d'une nouvelle version et le voile d'une mise à jour obligatoire prennent la télécommande ; la colonne des playlists
défile, ses boutons de création restent à l'écran, et la page s'ouvre sur une playlist. Mire est lancée sans fenêtre visible,
sur une base factice, dans l'état voulu (MIRE_ESSAI_ETAT) : rien ne passe par le réseau.

Lancement : python test_telecommande_annonces.py   (code de sortie 1 si un contrôle échoue)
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

from test_debordements import DELAI_MAX_S, DEPART_MS, FACTEUR_BASE, ICI, LANCEUR, REPOS_MS, environnement

VARIABLE_FILS = "ESSAI_TELECOMMANDE_ANNONCES"
MARQUE = "ANNONCES "
ETATS = ("maj", "obligatoire")
NOMBRE_DE_PLAYLISTS = 14            # assez pour que la colonne ne tienne pas, même au Bureau
AGIR = ("Télécharger", "Mettre à jour")


def dans_mire(etat: str) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QPointF, Qt, QTimer
    from PySide6.QtQml import QQmlExpression, qmlContext
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from mire import essais_gestes

    def jouer(fenetre) -> None:
        vus: dict[str, bool] = {}

        def dire(script: str):
            expression = QQmlExpression(qmlContext(fenetre), fenetre, script)
            valeur = expression.evaluate()
            if expression.hasError():
                raise RuntimeError(expression.error().toString())
            return valeur[0] if isinstance(valeur, tuple) else valeur

        def touche(*touches) -> str:
            """Ces touches de la télécommande, puis le texte du bouton qui a le focus."""
            for une in touches:
                QTest.keyClick(fenetre, une)
                QTest.qWait(REPOS_MS)
            element = fenetre.activeFocusItem()
            return str(element.property("texte") or "") if element else ""

        def a_l_ecran(element: QQuickItem, marge_bas: float) -> bool:
            haut = element.mapToItem(None, QPointF(0, 0)).y()
            return haut >= 0 and haut + element.height() <= fenetre.height() - marge_bas + 1

        def annonce() -> None:
            vus["l'annonce prend la télécommande"] = touche() in AGIR
            carte = dire("annonceVersion")
            vus["elle reste dans la partie que le téléviseur ne rogne pas"] = a_l_ecran(carte, fenetre.property("margeV"))
            vus["Droite mène à « Plus tard »"] = touche(Qt.Key_Right) == "Plus tard"
            vus["Gauche revient de « Plus tard »"] = touche(Qt.Key_Left) in AGIR
            vus["Bas ne s'échappe pas vers la page"] = touche(Qt.Key_Down) in (*AGIR, "Plus tard")
            veille = dire("veille")

            def installation(etat_joue: str) -> str:
                """Joue cet état de l'installation (rien n'est téléchargé), puis dit quel bouton a le focus."""
                veille._etat_installation = etat_joue
                veille.installationChange.emit()
                QTest.qWait(REPOS_MS)
                return touche()

            installation("telechargement")
            focus = fenetre.activeFocusItem()
            vus["pendant le téléchargement, la page garde la télécommande"] = carte.isVisible() and focus is not None and focus.isVisible() and focus.window() is fenetre and not carte.isAncestorOf(focus)
            vus["s'il échoue, l'annonce la reprend"] = installation("erreur") == "Réessayer" or touche() in AGIR
            installation("")
            touche(Qt.Key_Escape)
            vus["Retour ferme l'annonce"] = not carte.isVisible()
            focus = fenetre.activeFocusItem()
            vus["et la page reprend la télécommande"] = focus is not None and focus.isVisible() and focus.property("texte") not in AGIR

        def playlists() -> None:
            dire(f"for (let n = 10; n < {10 + NOMBRE_DE_PLAYLISTS}; n++) bibliotheque.creerPlaylist('Liste ' + n); aller('playlists')")
            QTest.qWait(2 * REPOS_MS)
            page = dire("vuePlaylists")
            vus["la page s'ouvre sur une playlist"] = page.property("choisie") > 0

            def descendants(element: QQuickItem):
                for enfant in element.childItems():
                    yield enfant
                    yield from descendants(enfant)

            creer = next(e for e in descendants(page) if e.property("texte") == "Créer une playlist par règles" and e.isVisible())
            vus["les boutons de création restent à l'écran"] = a_l_ecran(creer, fenetre.property("margeV"))
            colonne = next(e for e in descendants(page) if e.inherits("QQuickFlickable") and e.property("contentHeight") > e.height() + 1)
            lignes = [e for e in descendants(colonne) if e.property("identifiant") is not None]
            vus["toutes les playlists sont dans la colonne"] = len(lignes) == NOMBRE_DE_PLAYLISTS
            lignes[0].forceActiveFocus()
            touche(*[Qt.Key_Down] * (NOMBRE_DE_PLAYLISTS - 1))
            focus = fenetre.activeFocusItem()
            vus["Bas mène à la dernière, que la colonne montre"] = (focus.property("nom") == lignes[-1].property("nom")
                                                                  and colonne.property("contentY") > 0 and a_l_ecran(focus, fenetre.property("margeV")))
            touche(Qt.Key_Down)
            vus["un appui de plus mène à la création"] = fenetre.activeFocusItem().property("placeholderText") == "Nouvelle playlist"
            colonne.setProperty("contentY", 0)
            dire("vuePlaylists.choisie = 0; vuePlaylists.creer(false)")
            QTest.qWait(REPOS_MS)
            choisie = next(e for e in descendants(colonne) if e.property("identifiant") == page.property("choisie"))
            haut = choisie.mapToItem(colonne, QPointF(0, 0)).y()
            vus["une playlist créée se montre dans la colonne"] = 0 <= haut and haut + choisie.height() <= colonne.height() + 1

        def voile() -> None:
            vus["le voile obligatoire prend la télécommande"] = touche() in AGIR
            vus["Droite mène à « Quitter »"] = touche(Qt.Key_Right) == "Quitter"
            vus["Gauche revient de « Quitter »"] = touche(Qt.Key_Left) in AGIR
            vus["ni Haut, ni Bas, ni Retour n'en sortent"] = all(touche(une) in (*AGIR, "Quitter") for une in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Escape))

        try:
            for partie in ((annonce, playlists) if etat == "maj" else (voile,)):
                partie()
        except Exception as erreur:         # Qt avalerait l'exception, et l'essai finirait sans rien dire
            vus[f"{type(erreur).__name__} : {erreur}"] = False
        finally:
            print(MARQUE + json.dumps(vus), flush=True)
            fenetre.close()

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: jouer(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


def jouer_un_etat(etat: str, base: Path) -> tuple[dict[str, bool], str]:
    donnees = base.parent / etat
    shutil.copytree(base, donnees)
    fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                          env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_GESTES="x", MIRE_LANGUE="fr", MIRE_ESSAI_ETAT=etat, **{VARIABLE_FILS: etat}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        return {f"{etat} : rien n'a été relevé (code {fini.returncode})": False}, fini.stderr[-1500:]
    plaintes = [p for p in fini.stderr.splitlines() if ".qml:" in p]
    return {**json.loads(ligne[len(MARQUE):]), f"{etat} : aucune plainte du QML": not plaintes}, "\n".join(plaintes[:5])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), nom, "--facteur", FACTEUR_BASE], check=True, capture_output=True,
                       timeout=DELAI_MAX_S, env=environnement())
        base = Path(nom) / "donnees"
        fichier = base / "reglages.json"
        reglages = json.loads(fichier.read_text(encoding="utf-8"))
        reglages.setdefault("general", {}).update({"canape": "oui", "depart": "fait", "fiches_en_ligne": False, "decouvrir": "fait"})
        fichier.write_text(json.dumps(reglages), encoding="utf-8")
        with ThreadPoolExecutor(len(ETATS)) as ensemble:
            resultats = list(ensemble.map(lambda etat: jouer_un_etat(etat, base), ETATS))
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
