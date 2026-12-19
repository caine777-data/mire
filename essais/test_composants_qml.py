"""
Essai : deux composants QML pris seuls, sans ouvrir Mire.

- BarreFiltres : rien ne dépasse de la largeur donnée, quel que soit l'état (filtre posé, catégorie personnelle,
  renommage, confirmation), et le bouton « Retirer » ne se sauve pas sous la souris entre les deux appuis ;
- CroixEffacer : elle n'est là que s'il y a un texte, vide le champ et y laisse le curseur ;
- FondusVerticaux : un fondu de chaque côté où il reste à lire, jamais ailleurs ;
- ClicOuDouble : un double-clic ne laisse jamais la lecture dans un autre état que celui d'avant.

Les clics passent par QTest, qui les fait entrer comme le système : c'est Qt qui décide du double-clic.

Lancement : python test_composants_qml.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QPoint, QPointF, Qt, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication, QMouseEvent  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickItem  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

DOSSIER_QML = Path(__file__).parent.parent / "appli" / "mire" / "qml"
LARGEURS = (1100, 830, 640, 520)        # la dernière : fenêtre la plus étroite (960), colonne et marges ôtées
REPOS_MS = 60
CLIC_POSE_MS = 600                      # plus long que l'attente d'un second clic
SECOND_CLIC_TARDIF_MS = 350             # encore un double-clic pour Windows, mais la pause a déjà agi
TOLERANCE_PX = 0.5
RESULTATS: list[bool] = []


def controler(libelle: str, obtenu, attendu=True) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    print(f"  {'ok    ' if reussi else 'ÉCHEC '} {libelle}" + ("" if reussi else f"\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}"))


class Bibliotheque(QObject):
    @Slot(str, result="QVariantMap")
    def filtresPossibles(self, _rayon: str) -> dict:  # noqa: N802  (nom lu par le QML)
        return {"genres": [], "decennies": []}

    @Slot(str, int, bool)
    def filtrer(self, *_filtre) -> None:
        return

    @Slot()
    def retrier(self) -> None:
        return


class Reglages(QObject):
    @Slot(str, result=str)
    def valeur(self, _cle: str) -> str:
        return "titre"

    @Slot(str, str)
    def regler(self, *_reglage) -> None:
        return


def visibles(element: QQuickItem):
    """L'élément et tout ce qui se voit dedans."""
    if element.isVisible():
        yield element
        for enfant in element.childItems():
            yield from visibles(enfant)


def debordements(barre: QQuickItem) -> list[str]:
    trop = []
    for e in visibles(barre):
        droite = e.mapToItem(barre, e.width(), 0).x()
        if droite > barre.width() + TOLERANCE_PX and e is not barre:
            trop.append(f"{e.property('texte') or e.property('text') or e.metaObject().className()} à {droite:.0f}")
    return trop


def bouton(barre: QQuickItem, *textes: str) -> QQuickItem:
    return next(e for e in visibles(barre) if e.property("texte") in textes)


def cliquer(fenetre, element: QQuickItem) -> None:
    milieu = element.mapToScene(element.boundingRect().center()).toPoint()
    QTest.mouseClick(fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, milieu)
    QTest.qWait(REPOS_MS)


def deposer(fenetre, point: QPoint, *natures: QEvent.Type) -> None:
    for nature in natures:
        tenus = Qt.MouseButton.NoButton if nature == QEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
        QCoreApplication.postEvent(fenetre, QMouseEvent(nature, QPointF(point), QPointF(fenetre.mapToGlobal(point)), Qt.MouseButton.LeftButton, tenus,
                                                        Qt.KeyboardModifier.NoModifier))


def essayer_la_barre(fenetre) -> None:
    barre = fenetre.findChild(QQuickItem, "barre")
    for canape in (False, True):
        fenetre.setProperty("canape", canape)
        mode = "Canapé" if canape else "Bureau"
        for largeur in LARGEURS:
            barre.setProperty("width", largeur)
            for nom, etats in (("au repos", {}), ("filtre posé", {"nonVus": True}), ("renommage", {"renommage": True})):
                for cle, valeur in ({"nonVus": False, "renommage": False} | etats).items():
                    barre.setProperty(cle, valeur)
                QTest.qWait(REPOS_MS)
                controler(f"{mode}, {largeur} px, {nom} : rien ne dépasse", debordements(barre), [])
            barre.setProperty("renommage", False)
            QTest.qWait(REPOS_MS)
            avant = bouton(barre, "Retirer la catégorie")
            place = avant.mapToScene(QPoint(0, 0))
            cliquer(fenetre, avant)
            apres = bouton(barre, "Confirmer : ses titres iront dans Films", "Confirmer")
            consequence = any("iront dans Films" in (e.property("texte") or e.property("text") or "") for e in visibles(barre))
            controler(f"{mode}, {largeur} px : « Confirmer » reste sous la souris, sans dépasser, et dit la suite",
                      (apres.mapToScene(QPoint(0, 0)) == place, debordements(barre), consequence), (True, [], True))
            apres.setProperty("aConfirmer", False)


def essayer_la_croix(fenetre) -> None:
    champ, croix = (fenetre.findChild(QQuickItem, nom) for nom in ("champ", "croix"))
    controler("champ vide : pas de croix", croix.isVisible(), False)
    champ.setProperty("text", "quai")
    QTest.qWait(REPOS_MS)
    controler("un texte : la croix paraît", croix.isVisible())
    cliquer(fenetre, croix)
    controler("elle vide le champ, le dit, et y laisse le curseur",
              (champ.property("text"), fenetre.property("effaces"), champ.hasActiveFocus(), croix.isVisible()), ("", 1, True, False))


def essayer_les_fondus(fenetre) -> None:
    zone, fondus = (fenetre.findChild(QQuickItem, nom) for nom in ("zone", "fondus"))

    def montres() -> list[str]:
        QTest.qWait(REPOS_MS)
        return ["bas" if e.y() > 0 else "haut" for e in fondus.childItems() if e.isVisible() and e.height() > 0]

    controler("en haut du texte : fondu en bas seulement", montres(), ["bas"])
    zone.setProperty("contentY", 100)
    controler("au milieu : des deux côtés", sorted(montres()), ["bas", "haut"])
    zone.setProperty("contentY", 300)
    controler("au bout : en haut seulement", montres(), ["haut"])
    zone.setProperty("contentY", 0)
    zone.setProperty("contentHeight", 50)
    controler("tout tient : aucun fondu", montres(), [])


def essayer_le_double_clic(fenetre) -> None:
    centre = QPoint(int(fenetre.width() / 2), int(fenetre.height()) - 40)
    gauche, aucune = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier

    def etat() -> tuple:
        return fenetre.property("enPause"), fenetre.property("bascules"), fenetre.property("pleinsEcrans")

    QTest.mouseClick(fenetre, gauche, aucune, centre)
    QTest.qWait(CLIC_POSE_MS)
    controler("un clic met en pause", etat(), (True, 1, 0))
    QTest.mouseClick(fenetre, gauche, aucune, centre)
    QTest.qWait(CLIC_POSE_MS)
    controler("un second clic, posément, relance", etat(), (False, 2, 0))
    QTest.mouseDClick(fenetre, gauche, aucune, centre)
    QTest.qWait(CLIC_POSE_MS)
    controler("un double-clic passe en plein écran sans toucher à la lecture", etat(), (False, 2, 1))
    # Double-clic lent : la pause a eu le temps d'agir, elle est défaite.
    # QTest espace toujours deux clics séparés : la suite que Qt enverrait est donc déposée à la main.
    deposer(fenetre, centre, QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease)
    QTest.qWait(SECOND_CLIC_TARDIF_MS)
    controler("(la pause a bien eu le temps d'agir)", fenetre.property("enPause"))
    deposer(fenetre, centre, QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.MouseButtonRelease)
    QTest.qWait(CLIC_POSE_MS)
    controler("un double-clic lent ne laisse pas le film en pause", (fenetre.property("enPause"), fenetre.property("pleinsEcrans")), (False, 2))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    application = QGuiApplication(sys.argv)
    application.styleHints().setMouseDoubleClickInterval(500)       # la valeur de Windows ; l'écran factice n'en a pas
    QQuickStyle.setStyle("Basic")       # le style de Windows refuse les champs redessinés et le dit à chaque fois
    plaintes: list[str] = []
    with tempfile.TemporaryDirectory() as dossier:
        page = Path(dossier) / "essai.qml"
        page.write_text(f"""import QtQuick
import QtQuick.Controls
import "{DOSSIER_QML.as_uri()}"
Window {{
    visible: true; width: 1200; height: 500
    property bool canape: false
    onCanapeChanged: Jetons.canape = canape
    Component.onCompleted: Jetons.hauteurFenetre = 900
    property bool enPause: false
    property int bascules: 0
    property int pleinsEcrans: 0
    function basculer() {{ enPause = !enPause; bascules++ }}
    BarreFiltres {{ objectName: "barre"; width: 1100; rayon: "Ciné-club"; perso: true }}
    property int effaces: 0
    TextField {{ id: champ; objectName: "champ"; y: 280; width: 300; height: 40
        CroixEffacer {{ objectName: "croix"; champ: champ; onEfface: effaces++ }} }}
    Flickable {{ id: zone; objectName: "zone"; x: 400; y: 280; width: 300; height: 100; contentHeight: 400 }}
    FondusVerticaux {{ objectName: "fondus"; defilant: zone }}
    ClicOuDouble {{ y: 400; width: parent.width; height: 100; onClicSimple: basculer(); onClicAnnule: basculer(); onClicDouble: pleinsEcrans++ }}
}}
""", encoding="utf-8")
        moteur = QQmlApplicationEngine()
        moteur.warnings.connect(lambda avis: plaintes.extend(a.toString() for a in avis))
        bibliotheque, reglages = Bibliotheque(), Reglages()
        moteur.rootContext().setContextProperty("bibliotheque", bibliotheque)
        moteur.rootContext().setContextProperty("reglages", reglages)
        moteur.load(str(page))
        if not moteur.rootObjects():
            print("\n".join(plaintes))
            return 1
        fenetre = moteur.rootObjects()[0]
        QTest.qWaitForWindowExposed(fenetre)
        essayer_la_barre(fenetre)
        essayer_la_croix(fenetre)
        essayer_les_fondus(fenetre)
        essayer_le_double_clic(fenetre)
        controler("aucun avertissement QML", plaintes, [])
        # Avant le contexte : sinon les liaisons se réévaluent sur des objets déjà détruits.
        del moteur
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)
