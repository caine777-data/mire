"""
Essai : Mire se ferme même quand mpv ne rend pas la main, sans rien perdre (audit 0.96.1, I4).

Une sortie son bloquée (HDMI éteint, casque perdu) peut retenir l'arrêt de mpv. La vraie appli tourne sans fenêtre visible,
un film en cours et un volume tout juste changé, puis sa fenêtre se ferme : une fois avec le vrai mpv, une fois avec un mpv
dont l'arrêt ne finit jamais. Dans les deux cas, la position et le volume sont gardés et la place est rendue.
Les deux passages jouent en même temps, chacun dans son programme et son dossier de données.

Lancement : python test_fermeture.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ["QT_QPA_PLATFORM"] = "offscreen"

FILM, DUREE_S, POSITION_S, VOLUME = "f/Alien.mkv", 7200.0, 1800.0, 37
OUVERTURE_MS = 3000             # le temps que l'interface soit chargée
SCENE_DEFAITE_MS = 50
BLOCAGE_S = 60                  # très au-delà de ce que Mire doit accepter d'attendre
SORTIE_MAX_S = 5.0
ATTENTE_MAX_S = 20
VERROU_LIBRE_MS = 500
ANNONCE = "fenêtre fermée à "

echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def jouer_dans_mire(bloque: bool) -> None:
    """La vraie appli : un film en cours, un volume changé à l'instant, puis la fenêtre se ferme."""
    import mpv
    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import qmlContext

    from mire.lecteur import LecteurMpv

    if bloque:
        mpv.MPV.terminate = lambda _soi: time.sleep(BLOCAGE_S)

    def fermer() -> None:
        fenetre = QGuiApplication.topLevelWindows()[0]
        lecteur = fenetre.findChild(LecteurMpv, "lecteur")
        lecteur._chemin, lecteur._charge, lecteur._garde_trace, lecteur._duree, lecteur._position = FILM, True, True, DUREE_S, POSITION_S
        qmlContext(fenetre).contextProperty("reglages").reglerVolumeSon("essai", VOLUME)
        print(f"{ANNONCE}{time.time()}", flush=True)
        fenetre.close()
        # Sans écran, Qt n'a pas de scène à défaire et ne prévient pas : on le fait à sa place, comme son fil de rendu.
        QTimer.singleShot(SCENE_DEFAITE_MS, lecteur.liberer_rendu)

    vrai_exec = QGuiApplication.exec
    QGuiApplication.exec = lambda *a: (QTimer.singleShot(OUVERTURE_MS, fermer), vrai_exec())[1]
    sys.argv = ["lancer.py"]
    runpy.run_path(str(RACINE / "appli" / "lancer.py"), run_name="__main__")


def preparer(cas: str) -> Path:
    """Un dossier de données où le film est rangé."""
    from mire.bibliotheque import Bibliotheque

    donnees = Path(tempfile.mkdtemp(prefix=f"mire_fermeture_{cas}_"))
    (donnees / "reglages.json").write_text(json.dumps({"general": {"depart": "fait", "fiches_en_ligne": False}}), encoding="utf-8")
    biblio = Bibliotheque(donnees)
    biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, affiche, vignette, sonde) "
                        "VALUES (?, 'Alien', '', 'Films', 'video', 0, '', 0, '', 1)", (FILM,))
    biblio.fermer()
    return donnees


def main() -> int:
    from PySide6.QtCore import QCoreApplication, QLockFile

    sys.stdout.reconfigure(encoding="utf-8")
    appli = QCoreApplication(sys.argv)      # noqa: F841 (la bibliothèque en a besoin, et elle doit rester en vie)
    dossiers = {cas: preparer(cas) for cas in ("ordinaire", "bloque")}
    environnement = {**os.environ, "MIRE_OUVERTURE": "aucune", "PYTHONIOENCODING": "utf-8"}
    mires = {cas: subprocess.Popen([sys.executable, __file__, "--dans-mire", cas], env={**environnement, "MIRE_DONNEES": str(donnees)},
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
             for cas, donnees in dossiers.items()}
    fins: dict[str, float] = {}
    limite = time.time() + ATTENTE_MAX_S
    while len(fins) < len(mires) and time.time() < limite:
        fins |= {cas: time.time() for cas, mire in mires.items() if cas not in fins and mire.poll() is not None}
        time.sleep(0.02)

    for cas, mire in mires.items():
        print(f"Arrêt de mpv {cas}")
        if cas not in fins:
            mire.kill()
        sortie = mire.communicate()[0]
        ferme_a = [float(ligne.removeprefix(ANNONCE)) for ligne in sortie.splitlines() if ligne.startswith(ANNONCE)]
        controler("la fenêtre s'est fermée", bool(ferme_a))
        duree = fins[cas] - ferme_a[0] if ferme_a and cas in fins else None
        controler(f"le programme a fini en moins de {SORTIE_MAX_S:.0f} s ({'toujours là' if duree is None else f'{duree:.1f} s'})",
                  duree is not None and duree < SORTIE_MAX_S)
        controler(f"sans erreur (code {mire.returncode})", mire.returncode == 0)
        donnees = dossiers[cas]
        base = sqlite3.connect(donnees / "mire.sqlite")
        position, vu = base.execute("SELECT position, vu FROM medias WHERE chemin = ?", (FILM,)).fetchone()
        base.close()
        controler(f"la position du film est gardée ({position})", (position, vu) == (POSITION_S, 0))
        volumes = json.loads((donnees / "reglages.json").read_text(encoding="utf-8")).get("volumes_son")
        controler(f"le dernier volume aussi ({volumes})", volumes == {"essai": VOLUME})
        controler("la place est rendue : Mire peut se rouvrir", QLockFile(str(donnees / "mire.verrou")).tryLock(VERROU_LIBRE_MS))
        force = "arrêt forcé" in (donnees / "journal" / "mire.log").read_text(encoding="utf-8")
        controler("le journal dit l'arrêt forcé" if cas == "bloque" else "aucun arrêt forcé", force == (cas == "bloque"))
        if echecs:
            print("\n".join("      " + ligne for ligne in sortie.splitlines()[-15:]))

    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--dans-mire"]:
        jouer_dans_mire(sys.argv[2] == "bloque")
    else:
        sys.exit(main())
