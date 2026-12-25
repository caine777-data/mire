"""
Essai : un clic dans un panneau ou un voile n'atteint jamais la page qui est dessous, dans la vraie appli.

Un TapHandler ne prend pas l'appui pour lui seul : sans « gesturePolicy », celui d'une carte cachée le reçoit aussi, même
sous une MouseArea. « Fermer » du panneau des radios ouvrait ainsi le Guide. Mire est lancée sans fenêtre visible sur une
base factice ; chaque voile est balayé point par point. À chaque point on appuie, on note les TapHandler qui se croient
appuyés, puis on relâche hors de la fenêtre : rien n'est déclenché, et le voile reste ouvert pour le point suivant.
On contrôle aussi le geste entier : relâcher hors d'un bouton l'annule, et glisser depuis un bouton fait défiler la liste.

Lancement : python test_clics_traversants.py [racine d'une autre version] [mot d'un voile]   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).resolve().parent
FACTEUR_BASE = "0.01"
DELAI_MAX_S = 170
DEPART_MS = 4500            # l'appli s'ouvre et remplit sa page
REPOS_MS = 700              # le temps qu'un voile s'ouvre et que son contenu se place
PAS_PX = 16                 # plus petit que le plus petit bouton : aucun n'est sauté
DEHORS = (-60, -60)         # hors de la fenêtre : assez loin pour qu'aucun gestionnaire n'y voie un clic
GLISSE_PX = 120
EN_MEME_TEMPS = 12
STATIONS = 20
VARIABLE_FILS = "ESSAI_CLICS_FILS"      # posée : ce processus est Mire
VARIABLE_TAILLE = "ESSAI_CLICS_TAILLE"
MARQUE = "RELEVE "
TAILLES = ("1440x900", "1920x1080")

# Pour chaque voile : la page qui est dessous, le type QML du voile, et ce qui l'ouvre (une propriété de la fenêtre, ou « appel »).
VOILES = {
    "panneau des radios": ("chaines", "PanneauRadio", "radio"),
    "panneau des radios, liste ouverte": ("chaines", "PanneauRadio", "stations"),
    "Guide": ("chaines", "LeGuide", "guideOuvert"),
    "raccourcis du clavier": ("accueil", "FicheRaccourcis", "aideOuverte"),
    "qui regarde": ("chaines", "QuiRegarde", "profils"),
    "tour de départ": ("chaines", "MireReglage", "departOuvert"),
    "visite guidée": ("Films", "Visite", "visiteOuverte"),
    "en écoute": ("accueil", "EnEcoute", "enEcoute"),
    "pas de signal": ("chaines", "MireService", "panneLecture"),
    "fin des programmes": ("chaines", "MireRonde", "finAffichee"),
    "cartouche d'un titre": ("Films", "Cartouche", "cartouche"),
    "panneau Corriger": ("Films", "Corriger", "corriger"),
    "dossier déposé": ("Films", "Depot", "depot"),
    "page d'un titre": ("Films", "FicheTitre", "fiche"),
    "titres sans fiche": ("Films", "PageSansFiche", "sansFicheOuverte"),
    # Une page, pas un voile : elle est là pour le défilement, qui doit partir d'un bouton comme d'ailleurs.
    "page Réglages": ("reglages", "PageReglages", "glisser"),
}


# --- Dans le processus de Mire ---

class Sonde:
    """Balaie les voiles d'une fenêtre de Mire, et dit ce que chaque appui atteint."""

    def __init__(self, fenetre) -> None:
        self.fenetre = fenetre

    def elements(self, racine=None) -> Iterator:
        """Les éléments affichés, du fond vers le devant."""
        racine = racine or self.fenetre.contentItem()
        if racine.isVisible():
            yield racine
            for enfant in racine.childItems():
                yield from self.elements(enfant)

    def du_type(self, nom: str):
        """L'élément affiché de ce type QML ; le dernier, s'il y en a plusieurs : c'est lui qui est devant."""
        trouves = [e for e in self.elements() if e.metaObject().className().startswith(nom + "_QML") and e.width() > 0]
        return trouves[-1] if trouves else None

    def capteurs(self, voile) -> list[tuple]:
        """Chaque TapHandler affiché : l'objet, le nom de l'élément qui le porte, et s'il est dans ce voile.

        Tout est noté en descendant, et non en remontant après l'appui : l'élément touché a pu disparaître entre-temps.
        """
        trouves = []

        def visiter(element, parents: list[str], du_voile: bool) -> None:
            if not element.isVisible():
                return
            du_voile = du_voile or element == voile
            chemin = [self.nommer(element), *parents][:3]
            trouves.extend((enfant, " < ".join(chemin), du_voile) for enfant in element.children()
                           if enfant.metaObject().className().startswith("QQuickTapHandler"))
            for enfant in element.childItems():
                visiter(enfant, chemin, du_voile)

        visiter(self.fenetre.contentItem(), [], False)
        return trouves

    @staticmethod
    def nommer(element) -> str:
        textes = (porteur.property(p) for porteur in (element, *element.childItems()) for p in ("texte", "text", "mots", "titre"))
        texte = next((t for t in textes if isinstance(t, str) and t), "")
        return element.metaObject().className().split("_QML")[0] + (f' "{texte[:30]}"' if texte else "")

    def appuyer(self, point) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        QTest.mousePress(self.fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)

    def relacher_dehors(self) -> None:
        """Relâche hors de la fenêtre : aucun élément ne prend le geste pour un clic."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        QTest.mouseRelease(self.fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(*DEHORS))

    def balayer(self, voile) -> dict:
        """Les éléments de dessous atteints à travers ce voile, avec un point où cela arrive, et le nombre d'appuis reçus par lui."""
        from PySide6.QtCore import QPoint, QPointF, QRectF
        from shiboken6 import isValid
        coin = voile.mapToItem(None, QPointF(0, 0))
        zone = QRectF(coin.x(), coin.y(), voile.width(), voile.height()).intersected(QRectF(0, 0, self.fenetre.width(), self.fenetre.height()))
        # Un appui relâché au loin lance une page qui défile, et l'appui suivant ne sert plus qu'à l'arrêter.
        defilants = [e for e in self.elements() if e.property("interactive") is True and e.property("contentY") is not None]
        for defilant in defilants:
            defilant.setProperty("interactive", False)
        traverses, dessus, points = {}, 0, 0
        for y in range(int(zone.top()) + PAS_PX // 2, int(zone.bottom()), PAS_PX):
            # Relu à chaque ligne : la grille du Guide remplace ses rangées pendant le balayage.
            capteurs = self.capteurs(voile)
            for x in range(int(zone.left()) + PAS_PX // 2, int(zone.right()), PAS_PX):
                points += 1
                self.appuyer(QPoint(x, y))
                touches = [(nom, du_voile) for capteur, nom, du_voile in capteurs if isValid(capteur) and capteur.property("pressed")]
                self.relacher_dehors()
                dessus += sum(du_voile for _, du_voile in touches)
                for nom, du_voile in touches:
                    if not du_voile:
                        traverses.setdefault(nom, [x, y])
        for defilant in defilants:
            if isValid(defilant):
                defilant.setProperty("interactive", True)
        return {"points": points, "dessus": dessus, "traverses": traverses}


def ouvrir(fenetre, sonde: Sonde, comment: str) -> None:
    from PySide6.QtCore import Q_ARG, QMetaObject, QObject
    from PySide6.QtQml import QQmlEngine
    bibliotheque = QQmlEngine.contextForObject(fenetre).contextProperty("bibliotheque")
    if comment in ("radio", "stations"):
        panneau = next(o for o in fenetre.findChildren(QObject) if o.property("adresseSaisie") is not None)
        QMetaObject.invokeMethod(panneau, "ouvrir")
        if comment == "radio":
            return
        champ = next(e for e in sonde.elements(panneau) if e.property("placeholderText"))
        champ.setProperty("text", "essai")
        QMetaObject.invokeMethod(panneau, "valider")
    elif comment == "cartouche":
        QMetaObject.invokeMethod(next(e for e in sonde.elements() if e.metaObject().className().startswith("Carte_QML")), "menu")
    elif comment == "corriger":
        QMetaObject.invokeMethod(fenetre, "corrigerTitre", Q_ARG("QVariant", bibliotheque.cheminsRayon()[0]))
    elif comment == "depot":
        QMetaObject.invokeMethod(sonde.du_type("Depot"), "demander", Q_ARG("QVariant", [{"nom": "Concerts", "adresse": ""}]))
    elif comment == "fiche":
        fenetre.setProperty("ficheOuverte", bibliotheque.cheminsRayon()[0])
    elif comment == "profils":
        for nom in ("Camille", "Alex"):
            bibliotheque.creerProfil(nom)
        fenetre.setProperty("quiRegardeOuvert", True)
    else:
        fenetre.setProperty(comment, True)


class Souris:
    """Les gestes entiers, sur les boutons d'un élément désignés par leur libellé."""

    def __init__(self, sonde: Sonde, racine) -> None:
        self.sonde, self.racine = sonde, racine

    def bouton(self, type_qml: str, libelle: str = "", rang: int = 0):
        return [e for e in self.sonde.elements(self.racine) if e.metaObject().className().startswith(type_qml + "_QML")
                and e.property("texte") == (libelle or None)][rang]

    @staticmethod
    def centre(element):
        from PySide6.QtCore import QPointF
        return element.mapToItem(None, QPointF(element.width() / 2, element.height() / 2)).toPoint()

    def cliquer(self, element) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        QTest.mouseClick(self.sonde.fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, self.centre(element))
        QTest.qWait(REPOS_MS)

    def glisser(self, element, hauteur: int) -> None:
        """Glisse vers le haut en dix pas, comme une main : un seul bond ne ferait pas défiler une liste."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        depart = self.centre(element)
        self.sonde.appuyer(depart)
        for pas in range(1, 11):
            QTest.mouseMove(self.sonde.fenetre, depart - QPoint(0, hauteur * pas // 10))
            QTest.qWait(20)
        QTest.mouseRelease(self.sonde.fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, depart - QPoint(0, hauteur))
        QTest.qWait(REPOS_MS)

    def defile_depuis(self, element) -> bool:
        """Vrai si glisser depuis cet élément fait défiler la liste ou la page qui le porte."""
        from PySide6.QtTest import QTest
        liste = element
        while liste.property("contentY") is None:
            liste = liste.parentItem()
        # Depuis le haut : déjà au bout (la page garde sa position d'une section à l'autre), elle ne pourrait plus défiler.
        liste.setProperty("contentY", 0)
        QTest.qWait(REPOS_MS)
        avant = liste.property("contentY")
        self.glisser(element, GLISSE_PX)
        return liste.property("contentY") > avant + GLISSE_PX / 3


def gestes_du_panneau(sonde: Sonde) -> dict[str, bool]:
    """Relâcher hors de « Fermer », glisser depuis « Ajouter », puis un vrai clic sur « Fermer »."""
    panneau = sonde.du_type("PanneauRadio")
    souris = Souris(sonde, panneau)
    souris.glisser(souris.bouton("Bouton", "Fermer"), GLISSE_PX)
    releve = {"relâché hors de « Fermer », le panneau reste ouvert": panneau.isVisible(),
              "glisser depuis « Ajouter » fait défiler les stations": souris.defile_depuis(souris.bouton("Bouton", "Ajouter", 3)),
              "... sans ajouter de radio": panneau.property("message") == ""}
    souris.cliquer(souris.bouton("Bouton", "Fermer"))
    return releve | {"un vrai clic sur « Fermer » le ferme": not panneau.isVisible(),
                     "... et n'ouvre pas le Guide": not sonde.fenetre.property("guideOuvert")}


def gestes_des_reglages(sonde: Sonde) -> dict[str, bool]:
    """La page Réglages défile en glissant depuis un bouton comme depuis une option."""
    from PySide6.QtTest import QTest
    page = sonde.du_type("PageReglages")
    souris = Souris(sonde, page)
    # « Choisir un dossier » existe partout ; les boutons des partages, voisins, ne sont pas offerts sous Linux.
    # Une fenêtre basse : à la taille des autres essais, ces sections tiennent en entier et rien ne défile.
    # Celle des dossiers est plus courte sous Linux, et tient à 600 px ; à 420, l'option de l'autre sort de la vue.
    sonde.fenetre.resize(1200, 420)
    QTest.qWait(REPOS_MS)
    releve = {"glisser depuis un bouton fait défiler les Réglages": souris.defile_depuis(souris.bouton("Bouton", "Choisir un dossier"))}
    sonde.fenetre.resize(1200, 600)
    page.setProperty("section", "image-son")
    QTest.qWait(REPOS_MS)
    return releve | {"glisser depuis une option fait défiler les Réglages": souris.defile_depuis(souris.bouton("Choix", rang=1))}


GESTES = {"stations": gestes_du_panneau, "glisser": gestes_des_reglages}


def dans_mire() -> None:
    sys.path.insert(0, str(Path(os.environ[VARIABLE_FILS]) / "appli"))
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest

    from mire import essais_gestes, radios

    radios.chercher = lambda texte: [{"nom": f"Station {rang:02d}", "adresse": f"http://essai.invalid/{rang}", "precision": "France", "genre": "Jazz"}
                                     for rang in range(1, STATIONS + 1)]
    nom, comment = os.environ["ESSAI_CLICS_VOILE"], VOILES[os.environ["ESSAI_CLICS_VOILE"]]

    def programmer(fenetre, _description: str, _telecommande=None) -> None:
        def sonder() -> None:
            try:
                fenetre.resize(*map(int, os.environ[VARIABLE_TAILLE].split("x")))
                QTest.qWait(REPOS_MS)
                sonde = Sonde(fenetre)
                if comment[2] != "glisser":
                    ouvrir(fenetre, sonde, comment[2])
                QTest.qWait(REPOS_MS)
                voile = sonde.du_type(comment[1])
                releve = sonde.balayer(voile) if voile else {"absent": True}
                if comment[2] in GESTES:
                    releve["gestes"] = GESTES[comment[2]](sonde)
                print(MARQUE + json.dumps(releve), flush=True)
            finally:
                fenetre.close()     # quoi qu'il arrive : Mire laissée ouverte retiendrait l'essai jusqu'à son délai

        QTimer.singleShot(DEPART_MS, sonder)

    assert nom in VOILES
    essais_gestes.programmer_gestes = programmer
    lanceur = Path(os.environ[VARIABLE_FILS]) / "appli" / "lancer.py"
    sys.argv = [str(lanceur)]
    runpy.run_path(str(lanceur), run_name="__main__")


# --- Dans l'essai : lancer Mire et juger ---

def environnement(**variables: str) -> dict[str, str]:
    env = {cle: valeur for cle, valeur in os.environ.items() if not cle.startswith("MIRE_")}
    env |= {"QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1", "PYTHONIOENCODING": "utf-8", **variables}
    env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    return env


def jouer(racine: Path, voile: str, taille: str, canape: bool, modele: Path, dossier: Path) -> list[str]:
    """Balaie un voile, sur sa propre copie de la base ; rend les contrôles en échec."""
    cas = f"{voile}, {taille}, {'Canapé' if canape else 'Bureau'}"
    donnees = dossier / re.sub(r"\W+", "_", cas)
    shutil.copytree(modele, donnees)
    reglages = json.loads((donnees / "reglages.json").read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if canape else "non", "depart": "fait"})
    (donnees / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
    fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S,
                          env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_VUE=VOILES[voile][0], MIRE_HEURE="21:07",
                                            MIRE_JOUR="2026-12-14", MIRE_GESTES="x", **{VARIABLE_FILS: str(racine), VARIABLE_TAILLE: taille, "ESSAI_CLICS_VOILE": voile}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        return [f"{cas} : rien n'a été relevé\n{fini.stderr[-800:]}"]
    releve = json.loads(ligne[len(MARQUE):])
    if "absent" in releve:
        return [f"{cas} : le voile ne s'est pas ouvert"]
    print(f"  {cas} : {releve['points']} points, {releve['dessus']} appuis reçus par le voile, {len(releve['traverses'])} élément(s) atteint(s) dessous")
    echecs = [f"{cas} : ({x}, {y}) atteint {element}" for element, (x, y) in releve["traverses"].items()]
    if not releve["dessus"]:
        echecs.append(f"{cas} : aucun bouton du voile n'a reçu d'appui, le balayage ne prouve rien")
    return echecs + [f"{cas} : {nom}" for nom, reussi in releve.get("gestes", {}).items() if not reussi]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    racine = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ICI.parent
    seulement = sys.argv[2] if len(sys.argv) > 2 else ""
    # Les deux tailles pour le panneau, centré et de largeur bornée : ce qu'il a dessous en dépend. Les autres couvrent tout.
    # L'écran « En écoute » n'existe qu'en Canapé.
    cas = [(voile, taille, canape) for voile in VOILES for taille in (TAILLES if voile.startswith("panneau") else TAILLES[:1])
           for canape in (False, True) if seulement in voile and (canape or voile != "en écoute")]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        subprocess.run([sys.executable, str(racine / "essais" / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE],
                       check=True, capture_output=True, timeout=DELAI_MAX_S, env=environnement())
        modele = dossier / "base" / "donnees"
        with ThreadPoolExecutor(max(1, min(EN_MEME_TEMPS, os.cpu_count() or 1))) as groupe:
            echecs = [e for liste in groupe.map(lambda c: jouer(racine, *c, modele, dossier), cas) for e in liste]
    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Clics à travers les voiles : " + ("tout est conforme." if not echecs else f"{len(echecs)} échec(s)."))
    return 1 if echecs else 0


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        dans_mire()
    else:
        sys.exit(main())
