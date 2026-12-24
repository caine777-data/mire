"""
Essai des places à l'écran, dans la vraie appli : ce qui doit être visible à l'ouverture l'est, et rien ne déborde.

- Page Chaînes : la rangée « 0 · Le Guide » est entière à l'ouverture, et relire la grille (la demi-heure change) ne
  bouge ni le défilement ni le programme que tient la télécommande ;
- « En écoute » (Canapé) : les commandes ne passent jamais sous la file « À suivre », restent sur une ligne quand elles y
  tiennent, et les flèches les atteignent toutes dans l'ordre, sur une ligne comme sur deux ;
- Réglages : la dernière entrée du sommaire est entière en Canapé, et le sommaire du Bureau ne change pas.

Mire est lancée sans fenêtre visible, une fois par scène, sur une petite base factice.
Lancement : python test_places_ecran.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).parent
LANCEUR = ICI.parent / "appli" / "lancer.py"
FACTEUR_BASE = "0.01"
DELAI_MAX_S = 150
DEPART_MS = 5000                # l'appli s'ouvre, la grille des chaînes se remplit
REPOS_MS = 400                  # le temps que QML pose la mise en page et les appels différés
TOLERANCE_PX = 1
MARQUE = "CONTROLES "           # la ligne du fils que le père relit, au milieu de ce que Mire écrit
VARIABLE_SCENE = "ESSAI_PLACES_SCENE"      # posée : ce processus est Mire
HAUTEUR_ENTREE_BUREAU_PX = 43.5       # 2,9 u de 15 px : le sommaire des Réglages en Bureau, à ne pas changer
REFUS = "Ni artiste ni genre dans ce fichier"       # lignee.refus : le plus long des deux refus
SALON, GRAND_SALON = (1440, 900), (1920, 1080)


# --- Dans le processus de Mire : outils ---

def descendants(element) -> Iterator:
    for enfant in element.childItems():
        yield enfant
        yield from descendants(enfant)


def type_de(element) -> str:
    """Le type QML d'un élément (« PageChaines », « QQuickListView »), sans le numéro que Qt y ajoute."""
    return element.metaObject().className().split("_QML")[0]


def premier(element, type_qml: str):
    """Le premier élément de ce type sous un autre."""
    return next(e for e in descendants(element) if type_de(e) == type_qml)


def place(element, repere) -> tuple[float, float]:
    from PySide6.QtCore import QPointF
    return element.mapToItem(repere, QPointF(0, 0)).toTuple()


def attendre() -> None:
    from PySide6.QtTest import QTest
    QTest.qWait(REPOS_MS)


def appuyer(fenetre, touche: str) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    QTest.keyClick(fenetre, getattr(Qt.Key, "Key_" + touche))
    attendre()


# --- Dans le processus de Mire : une scène par écran ; chacune rend ses contrôles (libellé, obtenu, attendu) ---

def scene_chaines(fenetre) -> list[tuple]:
    from PySide6.QtCore import QMetaObject
    from PySide6.QtQuick import QQuickItem

    page = premier(fenetre.contentItem(), "PageChaines")
    # La grille est la liste qui a un en-tête ; l'autre, au-dessus, est la rangée des radios.
    liste = next(e for e in descendants(page) if type_de(e) == "QQuickListView" and e.property("headerItem") is not None)
    guide: QQuickItem = liste.property("headerItem")

    def relire() -> None:
        QMetaObject.invokeMethod(page, "relire")
        attendre()

    controles = [("la rangée du Guide est entière à l'ouverture", round(place(guide, liste)[1]), 0)]
    relire()
    controles.append(("et le reste quand la grille est relue", round(place(guide, liste)[1]), 0))
    fin = liste.property("originY") + liste.property("contentHeight") - liste.height()
    controles.append(("la base d'essai a plus de chaînes que l'écran n'en montre", fin > liste.property("originY")))
    for nom, position in (("à mi-chemin", (liste.property("originY") + fin) / 2), ("en bas", fin)):
        liste.setProperty("contentY", position)
        relire()
        controles.append((f"défilée {nom}, la grille relue ne bouge pas", abs(liste.property("contentY") - position) <= TOLERANCE_PX))

    # La télécommande tient un programme de la dernière chaîne montrée : la relecture le lui rend, à l'écran.
    QMetaObject.invokeMethod(page, "entrerGrille")
    for _ in range(3):
        appuyer(fenetre, "Down")
    avant = page.property("choix").toVariant()
    relire()
    tenu = fenetre.activeFocusItem()
    haut = place(tenu, liste)[1]
    controles += [("la relecture garde le programme tenu", (page.property("choix").toVariant(), page.property("choix").toVariant()["numero"] > 1), (avant, True)),
                  ("et il est entier à l'écran", 0 <= haut and haut + tenu.height() <= liste.height() + TOLERANCE_PX)]
    # Remonter depuis la première chaîne mène à la rangée du Guide, montrée en entier.
    for _ in range(4):
        appuyer(fenetre, "Up")
        if fenetre.activeFocusItem() == guide:
            break
    controles.append(("Haut mène à la rangée du Guide, entière", (fenetre.activeFocusItem() == guide, round(place(guide, liste)[1])), (True, 0)))
    return controles


def scene_ecoute(fenetre) -> list[tuple]:
    from PySide6.QtCore import QMetaObject

    ecran = premier(fenetre.contentItem(), "EnEcoute")
    fenetre.setProperty("file", ["un.mp3", "deux.mp3", "trois.mp3"])
    fenetre.setProperty("enCours", {"titre": "Valse du port", "genre": "audio", "rayon": "Musique"})
    fenetre.setProperty("aSuivre", ["deux.mp3", "trois.mp3"])
    fenetre.setProperty("enEcoute", True)
    attendre()

    def commandes() -> list:
        porteuse = premier(ecran, "ReglageVolume").parentItem()
        return [e for e in porteuse.childItems() if e.isVisible() and e.property("texte")]

    def mesurer(largeur: int, hauteur: int, refus: str) -> tuple[bool, int]:
        """Vrai si aucune commande ne passe sous la file, et le nombre de lignes qu'elles prennent."""
        fenetre.setProperty("refusDeLignee", refus)
        fenetre.setProperty("refusMontre", refus != "")
        fenetre.resize(largeur, hauteur)
        attendre()
        file = premier(ecran, "QQuickListView").parentItem()
        droite = max(place(b, ecran)[0] + b.width() for b in commandes())
        return droite <= place(file, ecran)[0], len({round(place(b, ecran)[1]) for b in commandes()})

    def parcourir() -> list[tuple]:
        """Les flèches, d'une commande à l'autre : toutes atteintes, dans l'ordre, puis d'une ligne à l'autre."""
        fenetre.setProperty("refusMontre", False)
        attendre()
        boutons = commandes()
        rang = lambda: boutons.index(fenetre.activeFocusItem()) if fenetre.activeFocusItem() in boutons else -1  # noqa: E731
        QMetaObject.invokeMethod(ecran, "entrer")
        attendre()
        vus = [rang()]
        for touche in ["Left", "Left"] + ["Right"] * len(boutons) + ["Left"]:
            appuyer(fenetre, touche)
            vus.append(rang())
        dernier = len(boutons) - 1
        return [("les flèches parcourent toutes les commandes, sans sortir", vus, [1, 0, 0, *range(1, dernier + 1), dernier, dernier - 1])]

    controles = []
    for taille in (GRAND_SALON, SALON):
        for refus in ("", REFUS):
            sous_la_file, lignes = mesurer(*taille, refus)
            quoi = f"{taille[0]} x {taille[1]}, " + ("bouton refusé" if refus else "au repos")
            controles.append((f"{quoi} : rien ne passe sous la file « À suivre »", sous_la_file))
            if taille == GRAND_SALON and not refus:
                controles.append((f"{quoi} : une seule ligne", lignes, 1))
        controles += [(f"{taille[0]} x {taille[1]} : {libelle}", *reste) for libelle, *reste in parcourir()]

    # Sur deux lignes (1440 x 900) : Bas et Haut passent de l'une à l'autre, Haut depuis la première mène à la file.
    boutons = commandes()
    seconde_ligne = [b for b in boutons if place(b, ecran)[1] > place(boutons[0], ecran)[1] + TOLERANCE_PX]
    controles.append(("1440 x 900 : une commande est passée à la ligne", len(seconde_ligne) > 0))
    if seconde_ligne:
        QMetaObject.invokeMethod(ecran, "entrer")
        appuyer(fenetre, "Down")
        controles.append(("Bas mène à la seconde ligne", fenetre.activeFocusItem() in seconde_ligne))
        appuyer(fenetre, "Up")
        controles.append(("Haut en remonte", fenetre.activeFocusItem() in boutons and fenetre.activeFocusItem() not in seconde_ligne))
    appuyer(fenetre, "Up")
    # La liste donne le focus à sa ligne choisie.
    file = premier(ecran, "QQuickListView")
    controles.append(("Haut depuis la première ligne mène à la file", file.isAncestorOf(fenetre.activeFocusItem())))
    return controles


def entree_a_propos(fenetre):
    """La dernière entrée du sommaire des Réglages, et la zone qui la montre."""
    page = premier(fenetre.contentItem(), "PageReglages")
    entree = next(e for e in descendants(page) if e.property("text") == "À propos").parentItem()
    return entree, entree.parentItem().parentItem().parentItem()


def scene_sommaire_bureau(fenetre) -> list[tuple]:
    entree, _sommaire = entree_a_propos(fenetre)
    return [("la hauteur des entrées ne change pas", entree.height(), HAUTEUR_ENTREE_BUREAU_PX)]


def scene_sommaire_canape(fenetre) -> list[tuple]:
    """Douze entrées dépassent en Canapé (maquette validée avec l'entrée « Langue ») : la liste défile, et la télécommande va au bout."""
    entree, sommaire = entree_a_propos(fenetre)
    entrees = [e for e in entree.parentItem().childItems() if e.property("modelData") is not None]
    controles = []
    # Une télévision en 16/9, un moniteur en 16/10, et la plus petite télévision.
    for largeur, hauteur in (SALON, GRAND_SALON, (1920, 1200), (1280, 720)):
        fenetre.resize(largeur, hauteur)
        entrees[0].forceActiveFocus()
        for _ in entrees[1:]:
            appuyer(fenetre, "Down")
        attendre()
        haut = place(entree, sommaire)[1]
        controles.append((f"{largeur} x {hauteur} : Bas mène jusqu'à « À propos »", fenetre.activeFocusItem() == entree))
        controles.append((f"{largeur} x {hauteur} : elle se montre alors en entier (de {haut:.0f} à {haut + entree.height():.0f} px sur {sommaire.height():.0f})",
                          haut >= -1 and haut + entree.height() <= sommaire.height() + 1))
    return controles


# Nom de la scène -> (fonction, vue ouverte, mode Canapé)
SCENES: dict[str, tuple[Callable, str, bool]] = {
    "Chaînes, Bureau": (scene_chaines, "chaines", False),
    "Chaînes, Canapé": (scene_chaines, "chaines", True),
    "En écoute": (scene_ecoute, "Musique", True),
    "Réglages, Canapé": (scene_sommaire_canape, "reglages", True),
    "Réglages, Bureau": (scene_sommaire_bureau, "reglages", False),
}


def jouer_la_scene(nom: str) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QTimer

    from mire import essais_gestes

    def controler(fenetre) -> None:
        try:
            controles = [(libelle, *(reste if len(reste) == 2 else (reste[0], True))) for libelle, *reste in SCENES[nom][0](fenetre)]
            print(MARQUE + json.dumps([(libelle, repr(obtenu), repr(attendu), obtenu == attendu) for libelle, obtenu, attendu in controles]), flush=True)
        finally:
            fenetre.close()

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: controler(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


# --- Dans l'essai : lancer Mire et juger ---

def environnement(**variables: str) -> dict[str, str]:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1", PYTHONIOENCODING="utf-8", **variables)
    env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    return env


def resultats_de(nom: str, modele: Path, dossier: Path) -> list[tuple]:
    """Joue une scène sur sa propre copie de la base."""
    _scene, vue, canape = SCENES[nom]
    donnees = dossier / nom
    shutil.copytree(modele, donnees)
    fichier = donnees / "reglages.json"
    reglages = json.loads(fichier.read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if canape else "non", "depart": "fait", "fiches_en_ligne": False})
    fichier.write_text(json.dumps(reglages), encoding="utf-8")
    env = environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_VUE=vue, MIRE_HEURE="21:07", MIRE_JOUR="2026-12-14", **{VARIABLE_SCENE: nom})
    mire = subprocess.run([sys.executable, __file__], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S)
    ligne = next((ligne for ligne in mire.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        return [("la scène a été jouée jusqu'au bout", f"code {mire.returncode}, {mire.stderr[-1200:]}", "", False)]
    return json.loads(ligne[len(MARQUE):])


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE],
                       check=True, capture_output=True, timeout=DELAI_MAX_S, env=environnement())
        modele = dossier / "base" / "donnees"
        with ThreadPoolExecutor(min(len(SCENES), os.cpu_count() or 1)) as equipe:
            resultats = dict(zip(SCENES, equipe.map(lambda scene: resultats_de(scene, modele, dossier), SCENES)))
    echecs = 0
    for scene, controles in resultats.items():
        for libelle, obtenu, attendu, reussi in controles:
            print(f"  {'ok    ' if reussi else 'ÉCHEC '} {scene} : {libelle}" + ("" if reussi else f"\n         attendu {attendu}, obtenu {obtenu}"))
            echecs += not reussi
    print("Places à l'écran : " + ("tout est conforme." if not echecs else f"{echecs} contrôle(s) en échec."))
    return 1 if echecs else 0


if __name__ == "__main__":
    if os.environ.get(VARIABLE_SCENE):
        jouer_la_scene(os.environ[VARIABLE_SCENE])
    else:
        sys.exit(main())
