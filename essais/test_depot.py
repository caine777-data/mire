"""
Essai : des fichiers et des dossiers lâchés dans la fenêtre de Mire (Depot.qml, mire/ouvrir_fichier.py).

Le tri d'abord, seul ; puis la vraie appli, sans fenêtre visible, à qui l'on envoie les événements que Qt reçoit de
l'Explorateur ou du Finder. Le geste réel (la souris qui vient d'un autre programme) n'est pas couvert. Base et fichiers
fabriqués, rien ne touche aux vraies données.

Lancement : python test_depot.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import runpy
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from test_ouvrir_fichier import APPLI, controler, echecs, fabriquer

DELAI_S = 120
ATTENTE_MS = 6000
PAS_MS = 40


def essai_tri(dossier: Path) -> None:
    from mire.ouvrir_fichier import trier_le_depot

    film, texte, serie = dossier / "film.mkv", dossier / "notes.txt", dossier / "S.W.A.T"
    film.touch()
    texte.touch()
    serie.mkdir()

    def tri(*chemins) -> tuple:
        demande = trier_le_depot([str(c) for c in chemins])
        return [Path(c).name for c in demande.chemins], [Path(c).name for c in demande.dossiers], demande.message

    controler("un fichier se lit", tri(film), (["film.mkv"], [], ""))
    controler("un dossier, même nommé avec des points, se range", tri(serie), ([], ["S.W.A.T"], ""))
    controler("les deux ensemble : on lit, et on le dit", tri(serie, film), (["film.mkv"], [], "Pour ajouter un dossier à Mire, déposez-le seul."))
    controler("un fichier illisible est écarté, et dit", tri(texte), ([], [], "Mire ne sait pas lire « notes.txt »."))
    controler("l'image d'un site aussi", (tri("")[:2], "site" in tri("")[2]), (([], []), True))


# --- Dans le processus de Mire ---

def derouler(fenetre, dossier: Path) -> None:
    from PySide6.QtCore import Q_ARG, QCoreApplication, QMetaObject, QMimeData, QPoint, QPointF, Qt, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    lecteur = fenetre.findChild(QQuickItem, "lecteur")
    film, second, texte = dossier / "Films" / "alien.mkv", dossier / "Bureau" / "mes_vacances.2019.mov", dossier / "notes.txt"

    def elements(racine=None):
        racine = racine or fenetre.contentItem()
        if racine.isVisible():
            yield racine
            for enfant in racine.childItems():
                yield from elements(enfant)

    def textes() -> list[str]:
        return [t for e in elements() if isinstance(t := e.property("text"), str) and t]

    def boutons() -> dict:
        return {t: e for e in elements(depot) if isinstance(t := e.property("texte"), str) and t}

    def attendre(condition) -> bool:
        for _ in range(ATTENTE_MS // PAS_MS):
            if condition():
                return True
            QTest.qWait(PAS_MS)
        return bool(condition())

    def entrer(*chemins, mime: QMimeData | None = None) -> tuple:
        contenu = mime or QMimeData()
        if chemins:
            contenu.setUrls([QUrl.fromLocalFile(str(c)) for c in chemins])
        arrive = QDragEnterEvent(QPoint(400, 300), Qt.DropAction.CopyAction, contenu, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QCoreApplication.sendEvent(fenetre, arrive)
        QTest.qWait(50)
        return arrive.isAccepted(), contenu

    def lacher(*chemins) -> None:
        _, contenu = entrer(*chemins)
        QCoreApplication.sendEvent(fenetre, QDropEvent(QPointF(400, 300), Qt.DropAction.CopyAction, contenu, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))

    def sortir() -> None:
        QCoreApplication.sendEvent(fenetre, QDragLeaveEvent())
        QTest.qWait(50)

    depot = next(e for e in elements() if e.metaObject().className().startswith("Depot_QML"))
    question = lambda: depot.property("ouverte")  # noqa: E731
    alerte = lambda: fenetre.property("messageAlerte")  # noqa: E731

    controler("« Qui regarde ? » d'abord : rien ne se dépose", (fenetre.property("quiRegardeOuvert"), entrer(film)[0]), (True, False))
    sortir()
    QMetaObject.invokeMethod(fenetre, "changerProfil", Q_ARG("QVariant", 1))
    attendre(lambda: not fenetre.property("quiRegardeOuvert"))
    pris, _ = entrer(film)
    controler("un film au-dessus de la fenêtre : accepté, et annoncé", (pris, "Déposez pour lire" in textes()), (True, True))
    sortir()
    controler("... reparti, l'annonce s'en va", "Déposez pour lire" in textes(), False)
    entrer(dossier / "Neuf")
    controler("un dossier : une annonce qui n'en dit pas trop", "Déposez dans Mire" in textes())
    sortir()
    mot = QMimeData()
    mot.setText("un mot")
    controler("du texte est refusé", (entrer(mime=mot)[0], "Déposez dans Mire" in textes()), (False, False))
    sortir()

    lacher(texte)
    controler("un fichier illisible : dit, rien ne s'ouvre", (attendre(lambda: "notes.txt" in alerte()), lecteur.property("chemin")), (True, ""))

    lacher(dossier / "Neuf")
    controler("un dossier : on demande son rayon", attendre(question))
    controler("... tous les rayons sont proposés, et Annuler", list(boutons()), ["Films", "Séries", "Vidéos perso", "Musique", "Annuler"])
    QTest.keyClick(fenetre, Qt.Key.Key_Escape)
    controler("... Échap referme sans rien ajouter", (question(), sources()), (False, []))
    lacher(dossier / "Neuf")
    attendre(question)
    for _ in range(2):
        QTest.keyClick(fenetre, Qt.Key.Key_Tab)
    controler("... au clavier, Tab reste dans la question", fenetre.activeFocusItem().property("texte") in boutons())
    bouton = boutons()["Séries"]
    centre = bouton.mapToItem(None, QPointF(bouton.width() / 2, bouton.height() / 2)).toPoint()
    QTest.mouseClick(fenetre, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centre)
    controler("... le rayon choisi le reçoit", (question(), sources()), (False, [("Neuf", "Séries")]))
    controler("... et Mire le dit", alerte(), "« Neuf » ajouté au rayon Séries. Les titres arrivent.")

    lacher(film)
    controler("un film lâché est lu", attendre(lambda: Path(lecteur.property("chemin") or "x") == film))
    lacher(second)
    controler("un autre, lâché aussitôt, le remplace", attendre(lambda: Path(lecteur.property("chemin") or "x") == second))
    lacher(dossier / "Neuf")
    controler("un dossier pendant la lecture : on le dit, sans l'interrompre",
              (attendre(lambda: "Arrêtez la lecture" in alerte()), question(), Path(lecteur.property("chemin"))), (True, False, second))
    QMetaObject.invokeMethod(fenetre, "arreterLecture")
    attendre(lambda: not fenetre.property("videoOuverte"))

    # Enfant : ni dossier, ni fichier que sa bibliothèque ne montre pas.
    QMetaObject.invokeMethod(fenetre, "changerProfil", Q_ARG("QVariant", 2))
    QTest.qWait(200)
    lacher(dossier / "Neuf")
    controler("profil enfant : pas de dossier", (attendre(lambda: "ne peut pas ajouter" in alerte()), question()), (True, False))
    lacher(second)
    controler("... ni de fichier inconnu", (attendre(lambda: "ne peut pas lire" in alerte()), lecteur.property("chemin")), (True, ""))


def sources() -> list[tuple[str, str]]:
    import sqlite3
    base = sqlite3.connect(Path(os.environ["MIRE_DONNEES"]) / "mire.sqlite")
    lignes = [(Path(c).name, r) for c, r in base.execute("SELECT chemin, rayon FROM dossiers")]
    base.close()
    return lignes


def dans_mire(dossier: Path) -> None:
    from PySide6.QtCore import QTimer

    from mire import essais_gestes

    def jouer(fenetre) -> None:
        try:
            derouler(fenetre, dossier)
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
        dossier = Path(brut).resolve()
        (dossier / "tri").mkdir()
        essai_tri(dossier / "tri")
        donnees, _ = fabriquer(dossier / "appli", profils=(("Cédric", False, []), ("Petit", True, ["Films"])))
        (dossier / "appli" / "Neuf").mkdir()
        (dossier / "appli" / "notes.txt").touch()
        fini = subprocess.run([sys.executable, __file__, "--dans-mire", str(dossier / "appli")], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=DELAI_S, env=dict(os.environ, MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_GESTES="1:rien:", PYTHONIOENCODING="utf-8", QT_FORCE_STDERR_LOGGING="1"))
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
        dans_mire(Path(sys.argv[2]))
    else:
        code = main()
        sys.stdout.flush()
        os._exit(code)      # comme test_ouvrir_fichier : la bibliothèque fabriquée ici garde des fils de fond
