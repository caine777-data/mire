"""
Essai : la page d'un film (FicheTitre.qml), prise seule, avec une bibliothèque factice, sans ouvrir Mire.

Sans affiche, pas de case : le titre prend toute la largeur et les cinq boutons tiennent sur une ligne en Canapé. Avec
une affiche, même encore en chargement, la case reste. « Depuis le début » n'existe que pour un film commencé et demande
la lecture à zéro. Les films liés sans affiche portent leur titre dans leur case. Un fondu dit que la page continue, et
le contour de focus n'est plus coupé au bord gauche.

Lancement : python test_fiche_sans_affiche.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Property, QObject, QPointF, Signal, Slot  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickItem  # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

DOSSIER_QML = Path(__file__).parent.parent / "appli" / "mire" / "qml"
REPOS_MS, CHARGEMENT_MS = 60, 300
H, MIN = 3600, 60
# Place de la page dans la fenêtre de Mire, sans le rail, le bandeau ni la barre d'outils : (largeur, hauteur, marge à droite).
BUREAU, CANAPE = (1190, 740, 33), (1560, 850, 96)
# Hauteur de fenêtre du Canapé : en 1080p, l'unité vaut 24 px, celle du téléviseur de salon.
HAUTEUR_CANAPE = 1080
TITRE_LONG = "L'Extraordinaire Voyage du professeur Barnabé au pays des horloges"
RESULTATS: list[bool] = []


def controler(libelle: str, obtenu, attendu=True) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    print(f"  {'ok    ' if reussi else 'ÉCHEC '} {libelle}" + ("" if reussi else f"\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}"))


class Bibliotheque(QObject):
    """Rend à la page ce que l'essai a posé, au même format que mire.bibliotheque."""

    marquageChanged = Signal()  # noqa: N815  (nom lu par le QML)

    def __init__(self) -> None:
        super().__init__()
        self.film, self.voisins, self.bonus, self.versions = {}, [], [], []

    @Slot(str, result="QVariantMap")
    def fiche(self, chemin: str) -> dict:
        return self.film

    @Slot(str, result="QVariantMap")
    def titresLies(self, chemin: str) -> dict:  # noqa: N802
        return {"titre": "Dans le même dossier", "cartes": self.voisins}

    @Slot(str, result="QVariantMap")
    def etatVu(self, chemin: str) -> dict:  # noqa: N802
        return {"nombre": 1, "vus": int(self.film.get("vu", False))}

    @Slot(str, result="QVariantList")
    def bonusDe(self, chemin: str) -> list:  # noqa: N802
        return self.bonus

    @Slot(str, result="QVariantList")
    def versionsDe(self, chemin: str) -> list:  # noqa: N802
        return self.versions


class Fiches(QObject):
    change = Signal()
    propositions = Signal(str, "QVariantList", str)

    @Slot(result=bool)
    def actives(self) -> bool:
        return False


class Application(QObject):
    mouvementReduit = Property(bool, lambda _soi: True, constant=True)  # noqa: N815


class Essai:
    """La page montée dans une fenêtre, et de quoi lire ce qu'elle montre."""

    def __init__(self, fenetre, bibliotheque: Bibliotheque) -> None:
        self.fenetre, self.bibliotheque = fenetre, bibliotheque
        self.page = fenetre.findChild(QQuickItem, "page")

    def montrer(self, attente_ms: int = REPOS_MS, voisins=(), bonus=(), versions=(), **film) -> None:
        b = self.bibliotheque
        b.film = {"chemin": "x", "titre": "Cendres et Mistral", "annee": 2018, "duree": 2 * H + 3 * MIN, "rayon": "Films", "genre": "video", "vignette": "",
                  "resume": "", "genres": "", "ficheEtat": 2, "vu": False, "reprise": 0.0, "avance": 0.0, "dossier": "D:/Films"} | film
        b.voisins, b.bonus, b.versions = list(voisins), list(bonus), list(versions)
        b.marquageChanged.emit()
        QTest.qWait(attente_ms)

    def passer_en(self, canape: bool) -> None:
        largeur, hauteur, marge = CANAPE if canape else BUREAU
        self.fenetre.setProperty("canape", canape)
        self.fenetre.setWidth(largeur)
        self.fenetre.setHeight(hauteur)
        self.page.setProperty("marge", marge)
        QTest.qWait(REPOS_MS)

    def trouver(self, nom: str) -> QQuickItem | None:
        # Le nom des éléments vient avec cette page : sur une version d'avant, l'absent se lit comme un échec, pas une panne.
        return self.page.findChild(QQuickItem, nom)

    def boutons(self) -> list[QQuickItem]:
        """Les boutons visibles de la rangée de lecture, dans l'ordre."""
        rangee = next(e for e in tous(self.page) if e.property("principal")).parentItem()
        return [e for e in rangee.childItems() if e.isVisible() and e.property("texte")]

    def vu(self, nom: str) -> bool:
        element = self.trouver(nom)
        return element is not None and element.isVisible()

    def lies(self) -> list[QQuickItem]:
        return [e for e in tous(self.page) if e.objectName() == "titreLie"]


def tous(racine: QQuickItem) -> list[QQuickItem]:
    trouves = []
    for enfant in racine.childItems():
        trouves += [enfant, *tous(enfant)]
    return trouves


def gauche(element: QQuickItem) -> float:
    return element.mapToScene(QPointF(0, 0)).x()


def essayer_la_forme(e: Essai, affiche: Path) -> None:
    for canape in (False, True):
        mode = "Canapé" if canape else "Bureau"
        e.passer_en(canape)
        e.montrer(reprise=55 * MIN + 21, avance=0.45)
        titre = e.trouver("titreFilm")
        controler(f"{mode}, sans affiche : pas de case", e.vu("jaquette"), False)
        controler(f"{mode}, sans affiche : le titre part du bord et prend la largeur", (titre and gauche(titre), titre and round(titre.width())),
                  (gauche(e.page), round(e.page.width() - e.page.property("marge"))))
        controler(f"{mode} : cinq boutons, sur une ligne", ([b.property("texte") for b in e.boutons()], len({b.y() for b in e.boutons()})),
                  (["Reprendre à 0:55:21", "Depuis le début", "Ajouter à une playlist", "Marquer comme vu", "Corriger"], 1))
        e.montrer(CHARGEMENT_MS, vignette=affiche.as_uri(), reprise=55 * MIN, avance=0.45)
        controler(f"{mode}, avec affiche : la case demeure, « Depuis le début » aussi", (e.vu("jaquette"), e.vu("depuisLeDebut")), (True, True))
        controler(f"{mode}, avec affiche : le titre à côté", e.vu("titreFilm") and gauche(e.trouver("titreFilm")) > gauche(e.trouver("jaquette")) + e.trouver("jaquette").width())
        e.montrer(titre=TITRE_LONG)
        controler(f"{mode} : un titre très long tient entier", e.vu("titreFilm") and e.trouver("titreFilm").property("truncated"), False)
        e.montrer(resume="Un hiver, une station fermée. " * 30)
        resume = next(t for t in tous(e.page) if str(t.property("text")).startswith("Un hiver"))
        controler(f"{mode}, résumé sans affiche : il garde sa largeur de lecture", resume.width() <= 44 * e.unite())

    e.passer_en(False)
    e.montrer(0, vignette=affiche.as_uri() + "?tard")
    controler("affiche en chargement : la case est là tout de suite", e.vu("jaquette"))
    e.montrer(CHARGEMENT_MS, vignette=(affiche.parent / "perdue.png").as_uri())
    controler("affiche disparue du disque : comme sans affiche", e.vu("jaquette"), False)


def essayer_la_lecture(e: Essai) -> None:
    e.montrer()
    controler("film pas commencé : pas de « Depuis le début »", [b.property("texte") for b in e.boutons()], ["Lire", "Ajouter à une playlist", "Marquer comme vu", "Corriger"])
    e.montrer(vu=True)
    controler("film vu : non plus", [b.property("texte") for b in e.boutons()], ["Revoir", "Ajouter à une playlist", "Remettre à voir", "Corriger"])
    e.montrer(reprise=20 * MIN, avance=0.2)
    demandes = []
    for bouton in e.boutons()[:2]:
        e.fenetre.setProperty("demande", "rien")
        bouton.forceActiveFocus()
        QTest.keyClick(e.fenetre, "\r")
        demandes.append(e.fenetre.property("demande"))
    controler("« Reprendre » laisse la fenêtre décider, « Depuis le début » demande zéro", demandes, ["indéfinie", "0"])


def essayer_les_lies(e: Essai, affiche: Path) -> None:
    noms = ("Transatlantique", "Le Verger des ombres", "Minuit, quai 9", "Le Dernier Bac", "Un hiver à Lisbonne", TITRE_LONG, "La Dernière Écluse", "Avec affiche")
    voisins = [{"chemin": n, "titre": n, "annee": 1974 + i, "vignette": "", "realisateur": None} for i, n in enumerate(noms)]
    for canape, par_ligne in ((False, 7), (True, 5)):
        mode = "Canapé" if canape else "Bureau"
        e.passer_en(canape)
        e.montrer(CHARGEMENT_MS, voisins=voisins)
        lies = e.lies()
        controler(f"{mode} : {par_ligne} films liés par ligne", sum(lie.y() == lies[0].y() for lie in lies) if lies else 0, par_ligne)
        lettres = [lie.findChild(QQuickItem, "titreAffiche") for lie in lies]
        controler(f"{mode} : chaque titre est écrit dans sa case", [t.property("text") if t and t.isVisible() else "" for t in lettres], list(noms[:par_ligne]))
        controler(f"{mode} : ... et y tient entier", [t.property("text")[:24] for t in lettres if t and (
            t.property("truncated") or t.property("contentWidth") > t.width() + 1 or t.property("contentHeight") > t.height() + 1)], [])
    e.passer_en(False)
    e.montrer(CHARGEMENT_MS, voisins=[voisins[0] | {"vignette": str(affiche).replace("\\", "/")}])
    lie = e.lies()[0] if e.lies() else None
    controler("film lié avec affiche : titre et année dessous, rien dans la case", lie is not None and (
        lie.findChild(QQuickItem, "sansAffiche").isVisible(), [t.property("text") for t in tous(lie) if t.isVisible() and t.property("text")]), (False, ["Transatlantique", "1974"]))


def essayer_les_bords(e: Essai) -> None:
    e.passer_en(True)
    bonus = [{"chemin": str(i), "titre": f"Bonus {i}", "duree": 120} for i in range(3)]
    versions = [{"chemin": str(i), "choisie": i == 0, "edition": f"Montage {i}", "fichier": "x.mkv", "duree": H, "definition": "1080p", "poids": "4 Go"} for i in range(2)]
    voisins = [{"chemin": str(i), "titre": f"Film {i}", "annee": 0, "vignette": "", "realisateur": None} for i in range(10)]
    e.montrer(voisins=voisins, bonus=bonus, versions=versions, reprise=20 * MIN, avance=0.2)
    defile, fondus = e.trouver("defile"), e.trouver("fondus")

    def montres() -> list[str]:
        return sorted("bas" if f.y() > 0 else "haut" for f in (fondus.childItems() if fondus else []) if f.isVisible() and f.height() > 0)

    controler("la page continue : fondu en bas", montres(), ["bas"])
    if defile is not None:
        defile.setProperty("contentY", defile.property("contentHeight") - defile.height())
        QTest.qWait(REPOS_MS)
    controler("au bout de la page : fondu en haut seulement", montres(), ["haut"])
    e.montrer()
    if defile is not None:
        defile.setProperty("contentY", 0)
        QTest.qWait(REPOS_MS)
    controler("page courte : aucun fondu", montres(), [])
    lire = e.boutons()[0]
    lire.forceActiveFocus()
    # La zone qui défile coupe ce qui dépasse d'elle : le contour déborde de 0,3 u autour du bouton.
    coupe = next(p for p in parents(lire) if p.property("clip"))
    controler("le contour de focus n'est pas coupé à gauche", gauche(lire) - 0.3 * e.unite() >= gauche(coupe))


def parents(element: QQuickItem) -> list[QQuickItem]:
    trouves = []
    while (element := element.parentItem()) is not None:
        trouves.append(element)
    return trouves


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    QQuickStyle.setStyle("Basic")      # celui de Mire : le style du système refuse les champs dessinés par ChoixFiche
    appli = QGuiApplication(sys.argv)  # noqa: F841
    plaintes: list[str] = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        affiche = Path(dossier) / "affiche.png"
        image = QImage(40, 60, QImage.Format.Format_RGB32)
        image.fill(QColor("#336699"))
        image.save(str(affiche))
        source = Path(dossier) / "essai.qml"
        source.write_text(f"""import QtQuick
import "{DOSSIER_QML.as_uri()}"
Window {{
    visible: true
    property bool canape: false
    property string demande: ""
    readonly property real unite: Jetons.u
    onCanapeChanged: Jetons.canape = canape
    Component.onCompleted: Jetons.hauteurFenetre = {HAUTEUR_CANAPE}
    FicheTitre {{
        objectName: "page"
        anchors.fill: parent
        anchors.leftMargin: 100
        chemin: "x"
        onLire: position => demande = position === undefined ? "indéfinie" : String(position)
    }}
}}""", encoding="utf-8")
        moteur = QQmlApplicationEngine()
        moteur.warnings.connect(lambda avis: plaintes.extend(a.toString() for a in avis))
        services = {"bibliotheque": Bibliotheque(), "fiches": Fiches(), "application": Application()}
        for nom, service in services.items():
            moteur.rootContext().setContextProperty(nom, service)
        moteur.load(str(source))
        if not moteur.rootObjects():
            print("\n".join(plaintes))
            return 1
        essai = Essai(moteur.rootObjects()[0], services["bibliotheque"])
        essai.unite = lambda: essai.fenetre.property("unite")
        essayer_la_forme(essai, affiche)
        essayer_la_lecture(essai)
        essayer_les_lies(essai, affiche)
        essayer_les_bords(essai)
        plaintes[:] = [p for p in plaintes if "perdue.png" not in p]       # celle-là est voulue
        controler("aucune plainte du QML", plaintes, [])
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)      # le moteur QML se détruit mal pendant l'arrêt de Python
