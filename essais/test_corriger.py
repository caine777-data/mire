"""
Essai : le panneau « Corriger » et les onglets de famille, en Bureau, à la souris et au clavier, dans la vraie appli.

On contrôle qu'un clic à côté du panneau ne jette pas une réponse commencée, qu'une série proposée remplit le champ, qu'un
numéro manquant retient « Valider », que les flèches passent d'un onglet à l'autre, et ce que disent les cases de la visite à
un lecteur d'écran. Sans fenêtre visible, sur une base fabriquée. Les règles de rangement elles-mêmes : test_rangement.py.

Lancement : python test_corriger.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import runpy
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from test_ouvrir_fichier import APPLI, controler, echecs, fabriquer

DELAI_S = 120
ALIEN, TOTORO, YELLOW = "A:/Films/Alien.mkv", "A:/Films/Totoro.mkv", "A:/Séries/Yellowstone/Yellowstone S01E01.mkv"
MYSTERE = [f"A:/Séries/Divers/{nom}.mkv" for nom in ("abc", "xyz")]


def garnir(donnees: Path) -> None:
    from mire.bibliotheque import Bibliotheque
    from mire.constantes import FICHE_A_CHERCHER, FICHE_TROUVEE

    biblio = Bibliotheque(donnees)
    biblio.base.execute("DELETE FROM medias")
    for chemin, rayon, genres, serie in ((ALIEN, "Films", "Horreur", ""), (TOTORO, "Films", "Animation", ""), (YELLOW, "Séries", "Drame", "Yellowstone"),
                                         *((c, "Séries", "", "") for c in MYSTERE)):
        ligne = {"chemin": chemin, "titre": Path(chemin).stem, "sous_titre": serie, "rayon": rayon, "genre": "video", "ajoute": time.time(), "sonde": 3, "duree": 5000,
                 "genres": genres, "serie": serie, "saison": 1 if serie else 0, "episode": 1 if serie else 0, "fiche_etat": FICHE_TROUVEE if genres else FICHE_A_CHERCHER}
        biblio.base.execute(f"INSERT INTO medias ({', '.join(ligne)}) VALUES ({', '.join('?' * len(ligne))})", tuple(ligne.values()))
    biblio.base.commit()
    biblio.fermer()


def derouler(fenetre) -> None:
    from PySide6.QtCore import Q_ARG, QMetaObject, QPoint, QPointF, Qt
    from PySide6.QtGui import QAccessible
    from PySide6.QtTest import QTest

    def elements(racine=None):
        racine = racine or fenetre.contentItem()
        if racine.isVisible():
            yield racine
            for enfant in racine.childItems():
                yield from elements(enfant)

    def du_type(nom: str, racine=None) -> list:
        return [e for e in elements(racine) if e.metaObject().className().startswith(nom)]

    def nom_dit(element) -> str:
        interface = QAccessible.queryAccessibleInterface(element)
        return interface.text(QAccessible.Text.Name) if interface else ""

    def cliquer(element) -> None:
        QTest.mouseClick(fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         element.mapToItem(None, QPointF(element.width() / 2, element.height() / 2)).toPoint())
        QTest.qWait(80)

    def ecrire(texte: str) -> None:
        for lettre in texte:
            QTest.keyClick(fenetre, lettre)

    def bouton(texte: str, racine=None):
        return next(e for e in elements(racine or panneau()) if e.property("texte") == texte and e.metaObject().className().startswith("Bouton"))

    def reponse(texte: str):
        """Une option de « Choix » : on vise son libellé."""
        return next(e for e in elements(panneau()) if e.property("text") == texte)

    def panneau():
        return du_type("Corriger_QML")[0]

    def ouvert() -> bool:
        return bool(du_type("Corriger_QML"))

    def ouvrir(cible: str) -> None:
        QMetaObject.invokeMethod(fenetre, "corrigerTitre", Q_ARG("QVariant", cible))
        QTest.qWait(150)

    def a_cote() -> None:
        QTest.mouseClick(fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(8, 8))
        QTest.qWait(80)

    def champs() -> dict:
        return {nom_dit(e): e for e in elements(panneau()) if e.inherits("QQuickTextField")}

    # --- Le clic à côté ---
    for nom, cible in (("un film", ALIEN), ("une série", "serie:Yellowstone"), ("un épisode", YELLOW)):
        ouvrir(cible)
        rien = panneau().property("entamee")
        a_cote()
        controler(f"{nom}, rien de répondu : un clic à côté referme", (rien, ouvert()), (False, False))
    QMetaObject.invokeMethod(fenetre, "aller", Q_ARG("QVariant", "Séries"))
    QTest.qWait(300)

    ouvrir(ALIEN)
    cliquer(reponse("Un épisode de série"))
    a_cote()
    controler("une réponse donnée : le clic à côté ne la jette pas", (ouvert(), panneau().property("forme")), (True, "episode"))

    # --- La série proposée ---
    serie = champs()["Rattaché à"]
    cliquer(serie)
    ecrire("yell")
    QTest.qWait(100)
    cliquer(bouton("Yellowstone"))
    controler("la série proposée remplit le champ", (serie.property("text"), panneau().property("rattache")), ("Yellowstone", "serie:Yellowstone"))
    controler("... et « Valider » est prêt", panneau().property("valable"))
    croix = next(e for e in elements(serie) if e.metaObject().className().startswith("CroixEffacer"))
    cliquer(croix)
    controler("la croix vide le champ, et la série n'est plus retenue", (serie.property("text"), panneau().property("rattache"), panneau().property("valable")), ("", "", False))
    ecrire("Yellowstone")

    # --- Les numéros ---
    episode = champs()["Épisode"]
    episode.setProperty("text", "")
    controler("sans numéro d'épisode, « Valider » attend", (panneau().property("valable"), bouton("Valider").property("enabled")), (False, False))
    controler("... et le panneau dit pourquoi", any("Donnez la saison" in str(e.property("text")) for e in elements(panneau())))
    episode.setProperty("text", "7")
    controler("le numéro donné, il se rallume", panneau().property("valable"))
    QTest.keyClick(fenetre, Qt.Key.Key_Escape)
    QTest.qWait(80)
    controler("Échap, lui, referme toujours", ouvert(), False)

    # --- Les onglets, au clavier ---
    QMetaObject.invokeMethod(fenetre, "aller", Q_ARG("QVariant", "Films"))
    QTest.qWait(400)
    onglets = [e for e in elements(du_type("Onglets_QML")[0]) if isinstance(e.property("naturelle"), float)]
    onglets[0].forceActiveFocus()
    parcours = []
    for touche in (Qt.Key.Key_Right, Qt.Key.Key_Right, Qt.Key.Key_Left, Qt.Key.Key_Left, Qt.Key.Key_Left):
        QTest.keyClick(fenetre, touche)
        parcours.append(fenetre.activeFocusItem().property("texte"))
    controler("Droite et Gauche passent d'un onglet à l'autre, sans en sortir", parcours, ["Animation", "Tout", "Animation", "Films", "Films"])

    # --- Les cases de la visite ---
    QMetaObject.invokeMethod(fenetre, "visiter", Q_ARG("QVariant", "accueil"))
    QTest.qWait(500)
    cases = du_type("CasesEtapes_QML")[0].childItems()
    dits = [nom_dit(c) for c in cases if c.width() > 0]
    controler("les cases de la visite se disent", dits[:2], ["Étape 1 : Rayons, en cours", "Étape 2 : Fichiers"])


def dans_mire() -> None:
    from PySide6.QtCore import QTimer

    from mire import essais_gestes

    def jouer(fenetre) -> None:
        try:
            derouler(fenetre)
            print("FINI", flush=True)
        except Exception:
            traceback.print_exc()
        finally:
            sys.stdout.flush()
            os._exit(1 if echecs else 0)

    essais_gestes.programmer_gestes = lambda fenetre, *_: QTimer.singleShot(1500, fenetre, lambda: jouer(fenetre))
    sys.argv = [str(APPLI / "lancer.py")]
    runpy.run_path(sys.argv[0], run_name="__main__")


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as brut:
        donnees, _ = fabriquer(Path(brut).resolve() / "appli")
        garnir(donnees)
        fini = subprocess.run([sys.executable, __file__, "--dans-mire"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_S,
                              env=dict(os.environ, MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_GESTES="1:rien:", PYTHONIOENCODING="utf-8", QT_FORCE_STDERR_LOGGING="1"))
        print(fini.stdout)
        plaintes = [ligne for ligne in fini.stderr.splitlines() if any(m in ligne for m in ("ReferenceError", "TypeError", "Binding loop", "Unable to assign", "Traceback"))]
        controler("aucune erreur QML", plaintes, [])
        controler("tout s'est déroulé", (fini.returncode, "FINI" in fini.stdout), (0, True))
        if "FINI" not in fini.stdout:
            print(fini.stderr[-1500:])
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["--dans-mire"]:
        dans_mire()
    else:
        code = main()
        sys.stdout.flush()
        os._exit(code)      # comme test_ouvrir_fichier : la bibliothèque fabriquée ici garde des fils de fond
