"""
Essai : quand rien ne s'enregistre plus (disque plein, dossier protégé), Mire le dit, une fois (audit 0.96.1, I9).

La base est bloquée à sa taille par SQLite, comme sur un disque plein ; le fichier des réglages, par un dossier posé à la place
de son fichier provisoire. Puis la vraie appli tourne sans fenêtre visible : le message passe par le bandeau d'alerte habituel,
et ne revient pas à chaque enregistrement manqué.

Lancement : python test_disque_plein.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QCoreApplication, QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

FILMS = 200
OUVERTURE_MS = 3000
REACTION_MS = 200
DELAI_MAX_S = 60
echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom, flush=True)
    if not condition:
        echecs.append(nom)


def controler_la_base(donnees: Path) -> None:
    from mire.bibliotheque import Bibliotheque

    biblio = Bibliotheque(donnees)
    for n in range(FILMS):
        biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, affiche, vignette, sonde) "
                            "VALUES (?, ?, '', 'Films', 'video', 0, '', 0, '', 1)", (f"f/{n}.mkv", f"Film {n}"))
    biblio.base.commit()
    signaux: list[bool] = []
    biblio.enregistrementImpossible.connect(lambda: signaux.append(True))
    biblio.noterPosition("f/0.mkv", 600.0, 6000.0)
    controler("tant qu'il y a de la place, rien n'est annoncé", signaux == [])

    pages = biblio.base.execute("PRAGMA page_count").fetchone()[0]
    biblio.base.execute(f"PRAGMA max_page_count = {pages}")
    refus = 0
    for n in range(FILMS):
        try:
            biblio.noterPosition(f"f/{n}.mkv", 1200.0 + n, 6000.0)
        except sqlite3.OperationalError:
            refus += 1
    controler(f"disque plein : {refus} positions refusées, et le signal part ({len(signaux)})", refus > 0 and len(signaux) >= refus)
    controler("la bibliothèque se lit toujours", biblio.base.execute("SELECT COUNT(*) FROM medias").fetchone()[0] == FILMS)
    signaux.clear()
    try:
        biblio.base.execute("SELECT * FROM table_absente")
    except sqlite3.OperationalError:
        pass
    controler("une autre erreur de la base n'est pas prise pour un disque plein", signaux == [])
    biblio.base.execute(f"PRAGMA max_page_count = {pages * 10}")
    biblio.noterPosition("f/1.mkv", 700.0, 6000.0)
    controler("la place revenue, tout s'enregistre de nouveau", signaux == [])
    biblio.fermer()


def controler_les_reglages(donnees: Path) -> None:
    from mire.reglages import Reglages

    fichier = donnees / "reglages.json"
    reglages = Reglages(fichier, lambda _chemin: "")
    signaux: list[bool] = []
    touches: list[str] = []
    reglages.enregistrementImpossible.connect(lambda: signaux.append(True))
    reglages.regle.connect(touches.append)
    fichier.with_suffix(".tmp").mkdir()
    try:
        reglages.regler("canape", "oui")
    except OSError as erreur:
        print(f"         le réglage a levé {type(erreur).__name__}")
    controler("un réglage qui ne s'écrit pas est annoncé", signaux == [True])
    controler("il vaut quand même pour cette séance : ses abonnés sont prévenus", (touches, reglages.valeur("canape")) == (["canape"], "oui"))
    fichier.with_suffix(".tmp").rmdir()
    reglages.regler("canape", "non")
    controler("la place revenue, il s'écrit", json.loads(fichier.read_text(encoding="utf-8"))["general"]["canape"] == "non" and signaux == [True])


def jouer_dans_mire() -> None:
    """La vraie appli : le bandeau d'alerte dit le premier refus, et se tait ensuite."""
    from PySide6.QtQml import qmlContext

    def etapes():
        fenetre = QGuiApplication.topLevelWindows()[0]
        services = {nom: qmlContext(fenetre).contextProperty(nom) for nom in ("bibliotheque", "reglages")}
        controler("aucune alerte au départ", fenetre.property("messageAlerte") == "")
        services["reglages"].enregistrementImpossible.emit()
        yield
        controler(f"le bandeau le dit : « {fenetre.property('messageAlerte')} »", "enregistrer" in fenetre.property("messageAlerte"))
        fenetre.setProperty("messageAlerte", "")
        for service in services.values():
            service.enregistrementImpossible.emit()
        yield
        controler("les refus suivants ne le répètent pas", fenetre.property("messageAlerte") == "")
        sys.stdout.flush()
        os._exit(1 if echecs else 0)

    suite = etapes()

    def avancer() -> None:
        next(suite)
        QTimer.singleShot(REACTION_MS, avancer)

    vrai_exec = QGuiApplication.exec
    QGuiApplication.exec = lambda *a: (QTimer.singleShot(OUVERTURE_MS, avancer), vrai_exec())[1]
    sys.argv = ["lancer.py"]
    runpy.run_path(str(RACINE / "appli" / "lancer.py"), run_name="__main__")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    appli = QCoreApplication(sys.argv)      # noqa: F841 (doit rester en vie)
    dossiers = [Path(tempfile.mkdtemp(prefix="mire_disque_plein_")) for _ in range(3)]
    print("Bibliothèque")
    controler_la_base(dossiers[0])
    print("Réglages")
    controler_les_reglages(dossiers[1])
    print("Bandeau")
    (dossiers[2] / "reglages.json").write_text(json.dumps({"general": {"depart": "fait", "fiches_en_ligne": False}}), encoding="utf-8")
    fini = subprocess.run([sys.executable, __file__, "--dans-mire"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S,
                          check=False, env={**os.environ, "MIRE_DONNEES": str(dossiers[2]), "MIRE_OUVERTURE": "aucune", "PYTHONIOENCODING": "utf-8"})
    print("\n".join(ligne for ligne in (fini.stdout if fini.returncode == 0 else fini.stdout + fini.stderr).splitlines()))
    if fini.returncode:
        echecs.append("bandeau")
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--dans-mire"]:
        jouer_dans_mire()
    else:
        sys.exit(main())
