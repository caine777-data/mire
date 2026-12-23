"""
Banc : combien d'appels bloquants à libmpv partent du fil d'interface pendant une lecture, et combien ils durent.

Lance la vraie appli (une fenêtre s'ouvre) sur des données neuves, télécommande allumée, lit une vidéo, rejoue des
gestes de télécommande (son, pause, sauts, pistes), puis écrit pour chaque fonction de lecteur.py le nombre
d'appels, le temps total et le pire. Un appel bloquant attend le cœur de mpv, qui peut lui-même attendre le fil
de rendu : c'est ce qui a déjà figé Mire (voir lecteur._poser_options). Seuls ceux du démarrage sont admis.

Lancement : python essais/banc_appels_mpv.py <vidéo> [--secondes 30]
"""
import argparse
import json
import os
import runpy
import shutil
import sys
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
# Fonctions de libmpv qui attendent la réponse du cœur (les variantes « async » rendent la main aussitôt).
BLOQUANTES = ("_mpv_get_property", "_mpv_set_property", "_mpv_set_property_string", "_mpv_command", "_mpv_command_node", "_mpv_command_string")
DEBUT_DES_GESTES_MS = 8000
ENTRE_GESTES_MS = 400
GESTES = ["son_plus", "son_moins"] * 8 + ["muet", "muet", "lecture", "lecture", "avancer", "reculer", "piste_son", "sous_titres"]


def preparer(video: Path, dossier: Path) -> None:
    """Données neuves et un dossier qui ne contient que cette vidéo. Les fiches en ligne sont coupées : rien ne part à TMDB."""
    (dossier / "films").mkdir()
    shutil.copy2(video, dossier / "films" / video.name)
    # Un fichier modifié à l'instant est jugé « en cours de copie » et écarté du parcours.
    il_y_a_une_heure = time.time() - 3600
    os.utime(dossier / "films" / video.name, (il_y_a_une_heure, il_y_a_une_heure))
    (dossier / "donnees").mkdir()
    reglages = {"general": {"telecommande": "oui", "fiches_en_ligne": False, "generiques_auto": "non", "depart": "fait", "canape": "non"}}
    (dossier / "donnees" / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")


def mesurer(releves: dict) -> None:
    """Entoure chaque fonction bloquante d'un chronomètre, pour le seul fil d'interface."""
    import mpv
    principal = threading.main_thread()

    def chronometrer(fonction):
        def appel(*arguments):
            if threading.current_thread() is not principal:
                return fonction(*arguments)
            debut = time.perf_counter()
            try:
                return fonction(*arguments)
            finally:
                duree = time.perf_counter() - debut
                cadre = sys._getframe(1)
                while cadre is not None and "mire" not in Path(cadre.f_code.co_filename).parts:
                    cadre = cadre.f_back
                releves[cadre.f_code.co_name if cadre else "?"].append(duree)
        return appel

    for nom in BLOQUANTES:
        if hasattr(mpv, nom):
            setattr(mpv, nom, chronometrer(getattr(mpv, nom)))


def conclure(releves: dict, secondes: float) -> None:
    time.sleep(secondes)
    total = sum(sum(durees) for durees in releves.values())
    nombre = sum(len(durees) for durees in releves.values())
    print(f"\nFil d'interface : {nombre} appels bloquants à libmpv en {secondes:.0f} s, {total * 1000:.1f} ms en tout")
    for nom, durees in sorted(releves.items(), key=lambda paire: -sum(paire[1])):
        print(f"  {nom:28} {len(durees):4} appels  {sum(durees) * 1000:8.1f} ms  pire {max(durees) * 1000:6.1f} ms")
    sys.stdout.flush()
    os._exit(0)


def main() -> None:
    analyse = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    analyse.add_argument("video", type=Path)
    analyse.add_argument("--secondes", type=float, default=30)
    choix = analyse.parse_args()
    dossier = Path(tempfile.mkdtemp(prefix="banc_mpv_"))
    preparer(choix.video, dossier)
    gestes = [f"{DEBUT_DES_GESTES_MS + i * ENTRE_GESTES_MS}:telecommande:{geste}" for i, geste in enumerate(GESTES)]
    os.environ.update({"MIRE_DONNEES": str(dossier / "donnees"), "MIRE_DOSSIER": str(dossier / "films"), "MIRE_VUE": "Films",
                       "MIRE_LIRE": "1", "MIRE_OUVERTURE": "aucune", "MIRE_GESTES": ";".join(gestes)})
    os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
    releves: dict = defaultdict(list)
    mesurer(releves)
    threading.Thread(target=conclure, args=(releves, choix.secondes), daemon=True).start()
    sys.path.insert(0, str(RACINE / "appli"))
    sys.argv = ["lancer.py"]
    runpy.run_path(str(RACINE / "appli" / "lancer.py"), run_name="__main__")


if __name__ == "__main__":
    main()
