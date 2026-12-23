"""
Essai : l'ouverture couvre la construction de Mire au lieu de s'y ajouter (voir appli/mire/allumage.py).

Aucune durée n'est jugée, seulement l'ordre des étapes et le fait que l'animation arrive au bout quand le fil
d'interface est bloqué. Mire n'est pas lancée : une petite fenêtre tient lieu de Principal.qml, dessinée « à vide » (moteur Null de
Qt), ce qui marche sans carte graphique ni écran tout en gardant le vrai fil de rendu.

  1. avec ouverture : fenêtre montrée, animation partie, services, interface, première image, fondu, dans cet ordre ;
  2. sans fil de rendu à part, l'animation joue après la construction, comme autrefois ;
  3. sans ouverture, la fenêtre reste cachée jusqu'à ce que l'interface soit construite ;
  4. passer l'ouverture d'une touche découvre l'interface sans attendre la fin de l'animation ;
  5. dans Ouverture.qml, tout mouvement est mené par le fil de rendu ; dans Principal.qml, Amorce vient en premier.

Lancement : python test_allumage.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path

APPLI = Path(__file__).resolve().parent.parent / "appli"
QML = APPLI / "mire" / "qml"
SCENARIOS = {"complete": "threaded", "reduite": "threaded", "touche": "threaded", "sans_fil": "basic", "aucune": "threaded",
             "fichier": "threaded"}
DELAI_MAX_S = 60
FIN_MAX_S = 20
BLOCAGE_S = 3.2         # plus long que l'animation entière : elle se joue pendant que le fil d'interface ne répond pas
TOUCHE_MS = 100
NOM_DE_FICHIER = "Un film.mkv"

FENETRE = """
import QtQuick
import MireEssai
Window {
    id: fenetre
    Amorce { id: amorce }
    width: 640; height: 400; visible: true
    Item { id: scene; objectName: "scene"; anchors.fill: parent; focus: true }
    Component.onCompleted: { if (amorce.ouverture) amorce.ouverture.couvrir(scene); temoin.noter("interface") }
}
"""

echecs = 0


def verifier(quoi: str, obtenu, attendu) -> None:
    global echecs
    if obtenu == attendu:
        print(f"  ok     {quoi}")
        return
    echecs += 1
    print(f"  ÉCHEC  {quoi} : {obtenu!r} au lieu de {attendu!r}")


# --- Dans un processus à part : un lancement entier ---

def jouer(scenario: str, dossier: Path) -> None:
    """Mène un lancement et écrit ses étapes, une par ligne."""
    sys.path.insert(0, str(APPLI))
    from PySide6.QtCore import QEvent, QObject, Qt, QTimer, QUrl, Slot
    from PySide6.QtGui import QGuiApplication, QKeyEvent
    from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType
    from PySide6.QtQuick import QQuickWindow, QSGRendererInterface

    from mire.allumage import Allumage, Amorce

    def noter(etape: str) -> None:
        print("ETAPE", etape, flush=True)

    class Temoin(QObject):
        @Slot(str)
        def noter(self, etape: str) -> None:
            noter(etape)

    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.Null)
    application = QGuiApplication(sys.argv[:1])
    qmlRegisterType(Amorce, "MireEssai", 1, 0, "Amorce")
    moteur = QQmlApplicationEngine()
    temoin = Temoin()

    def preparer() -> None:
        if scenario == "fichier":
            noter("à l'écran " + repr(textes_visibles(allumage.ouverture)))
        noter("services, fenêtre " + ("visible" if allumage.fenetre.isVisible() else "cachée"))
        moteur.rootContext().setContextProperty("temoin", temoin)
        if scenario == "complete":
            time.sleep(BLOCAGE_S)

    mode = {"reduite": "reduite", "aucune": "aucune", "fichier": "fichier"}.get(scenario, "complete")
    allumage = Allumage(moteur, QUrl.fromLocalFile(str(QML / "Ouverture.qml")), mode, preparer, noter, NOM_DE_FICHIER)
    fichier = dossier / "Fenetre.qml"
    fichier.write_text(FENETRE, encoding="utf-8")
    allumage.charger(QUrl.fromLocalFile(str(fichier)))
    fenetre, ouverture = allumage.fenetre, allumage.ouverture
    noter("même fenêtre " + str(moteur.rootObjects()[0] is fenetre and len(QGuiApplication.topLevelWindows()) == 1))
    allumage.interface_construite().frameSwapped.connect(lambda: noter("première image"))
    noter("retenue longue " + str(allumage.retenue_longue))

    def fin() -> None:
        if ouverture is not None:
            noter("clavier rendu " + str(fenetre.activeFocusItem() is not ouverture))
        application.quit()

    if ouverture is None:
        allumage.premiere_image.frameSwapped.connect(lambda: QTimer.singleShot(0, fin))
    else:
        ouverture.opacityChanged.connect(lambda: noter("fondu achevé") if ouverture.opacity() == 0 else None)
        ouverture.terminee.connect(lambda: (noter("terminée"), QTimer.singleShot(0, fin)))
    if scenario == "touche":
        QTimer.singleShot(TOUCHE_MS, lambda: QGuiApplication.sendEvent(
            fenetre, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " ")))
        allumage.premiere_image.frameSwapped.connect(lambda: QTimer.singleShot(0, application.quit))
        ouverture.terminee.disconnect()
        ouverture.terminee.connect(lambda: noter("terminée"))
    if scenario == "complete":
        # Le nom est le dernier à bouger. Rangé dans une suite (SequentialAnimation), son mouvement commencerait pendant
        # le blocage et se perdrait : l'ouverture finirait sans lui.
        allumage.premiere_image.frameSwapped.connect(
            lambda: QTimer.singleShot(0, lambda: noter("nom affiché " + str(nom_affiche(ouverture)))))
    QTimer.singleShot(FIN_MAX_S * 1000, application.quit)
    application.exec()
    sys.stdout.flush()
    os._exit(0)


def elements(racine) -> Iterator:
    """Un élément QML et tous ceux qu'il contient, ceux des Repeater compris."""
    yield racine
    for enfant in racine.childItems():
        yield from elements(enfant)


def animations(ouverture) -> set[str]:
    """Les types d'animation employés dans l'ouverture."""
    from PySide6.QtCore import QObject

    noms = {objet.metaObject().className().split("_QML")[0] for element in elements(ouverture) for objet in element.findChildren(QObject)}
    return {nom for nom in noms if nom.endswith(("Animation", "Animator", "Action"))}


def textes_visibles(ouverture) -> list[str]:
    """Ce que l'ouverture donne à lire."""
    return [o.property("text") for o in elements(ouverture) if o.metaObject().className().startswith(("Texte", "QQuickText")) and o.isVisible()]


def nom_affiche(ouverture) -> bool:
    """Vrai si « Mire », le seul texte de l'ouverture, est entièrement apparu."""
    textes = [o for o in elements(ouverture) if o.metaObject().className().startswith("QQuickText")]
    return [t.property("opacity") for t in textes] == [1.0]


def lancer(scenario: str) -> list[str]:
    """Joue un scénario dans son processus. Rend ses étapes, dans l'ordre."""
    environnement = {n: v for n, v in os.environ.items() if not n.upper().startswith("MIRE_")}
    environnement |= {"QT_QPA_PLATFORM": "offscreen", "QSG_RENDER_LOOP": SCENARIOS[scenario], "PYTHONIOENCODING": "utf-8",
                      "QT_FORCE_STDERR_LOGGING": "1"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        resultat = subprocess.run([sys.executable, __file__, "--jouer", scenario, dossier], env=environnement, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False)
    etapes = [ligne.removeprefix("ETAPE ") for ligne in resultat.stdout.splitlines() if ligne.startswith("ETAPE ")]
    if resultat.returncode or "Traceback" in resultat.stderr or "Error" in resultat.stderr:
        print(resultat.stderr[-2000:])
    return etapes


# --- Les contrôles ---

def controler_l_ordre() -> None:
    print("L'ouverture couvre la construction")
    verifier("complète, fil d'interface bloqué plus longtemps qu'elle", lancer("complete"),
             ["ouverture lancée", "services, fenêtre visible", "interface", "même fenêtre True", "retenue longue False",
              "première image", "nom affiché True", "fondu achevé", "terminée", "clavier rendu True"])
    verifier("mouvement réduit", lancer("reduite"),
             ["ouverture lancée", "services, fenêtre visible", "interface", "même fenêtre True", "retenue longue False",
              "première image", "fondu achevé", "terminée", "clavier rendu True"])
    print("Une touche la passe")
    verifier("l'interface se dessine aussitôt", lancer("touche"),
             ["ouverture lancée", "services, fenêtre visible", "interface", "même fenêtre True", "retenue longue True",
              "terminée", "première image"])
    print("Sans fil de rendu à part")
    verifier("l'animation attend l'interface", lancer("sans_fil"),
             ["services, fenêtre visible", "interface", "même fenêtre True", "retenue longue False", "première image",
              "fondu achevé", "terminée", "clavier rendu True"])
    print("Lancée pour un fichier")
    verifier("son nom est à l'écran avant que les services se chargent", lancer("fichier"),
             ["nom du fichier à l'écran", f"à l'écran {['Mire ouvre', NOM_DE_FICHIER]!r}", "services, fenêtre visible", "interface", "même fenêtre True",
              "retenue longue False", "première image", "fondu achevé", "terminée", "clavier rendu True"])
    print("Sans ouverture")
    verifier("la fenêtre attend l'interface", lancer("aucune"),
             ["services, fenêtre cachée", "interface", "même fenêtre True", "retenue longue False", "première image"])


def controler_les_sources() -> None:
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from PySide6.QtQuick import QQuickItem

    print("Ce dont l'ordre dépend")
    application = QGuiApplication(sys.argv[:1])  # noqa: F841  (doit vivre autant que le moteur)
    moteur = QQmlEngine()
    composant = QQmlComponent(moteur, QUrl.fromLocalFile(str(QML / "Ouverture.qml")))
    ouverture = composant.create()
    assert isinstance(ouverture, QQuickItem), composant.errorString()
    verifier("Ouverture.qml : des Animator seuls, sans suite ni pause", animations(ouverture),
             {"QQuickXAnimator", "QQuickYAnimator", "QQuickOpacityAnimator"})
    principal = (QML / "Principal.qml").read_text(encoding="utf-8")
    verifier("Principal.qml : Amorce est le premier objet de la fenêtre",
             re.findall(r"^\s*([A-Z]\w+) \{", principal, re.M)[:2], ["ApplicationWindow", "Amorce"])


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--jouer":
        jouer(sys.argv[2], Path(sys.argv[3]))
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    controler_l_ordre()
    controler_les_sources()
    print("Tout passe." if not echecs else f"{echecs} échec(s).")
    sys.stdout.flush()
    os._exit(1 if echecs else 0)      # sans défaire Qt objet par objet
