"""
Essai de l'alignement des cartes dans les rangées de l'accueil (PageAccueil.qml), dans la vraie appli.

Mire est lancée sans fenêtre visible, en Bureau puis en Canapé, sur la base factice sans affiches. Une fois l'accueil
rempli, on relève la hauteur de chaque carte dans sa rangée : toutes doivent être sur la même ligne. Avant la
0.78.5, la première carte de chaque rangée était 12 px plus bas que les autres en Canapé.

Lancement : python test_rangees_accueil.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).parent
LANCEUR = ICI.parent / "appli" / "lancer.py"
DELAI_MAX_S = 90
RELEVE_MS = 5000                # l'accueil est rempli et les images (absentes) ont fini de se chercher
TOLERANCE_PX = 0.5
MARQUE = "RELEVE "              # la ligne du fils que le père relit, au milieu de ce que Mire écrit
VARIABLE_FILS = "ESSAI_RANGEES_FILS"
RANGEES_MIN = 3                 # « Reprendre », « Ajoutés récemment » et au moins un rayon : sinon la base d'essai a changé


# --- Dans le processus de Mire : relever la place des cartes ---

def relever(fenetre) -> None:
    from PySide6.QtCore import QPointF

    rangees: dict[str, list] = {}

    def parcourir(element, rangee) -> None:
        if not element.isVisible():
            return
        nom = element.metaObject().className()
        if "ListView" in nom or nom.startswith("Rangee"):
            rangee = element
        if nom.startswith("Carte_QML") and rangee is not None:
            hauteur = element.mapToItem(rangee, QPointF(0, 0)).y()
            rangees.setdefault(rangee.property("nom") or "sans nom", []).append([element.property("titre"), round(hauteur, 1)])
        for enfant in element.childItems():
            parcourir(enfant, rangee)

    parcourir(fenetre.contentItem(), None)
    print(MARQUE + json.dumps(rangees), flush=True)
    fenetre.close()


def lancer_et_relever() -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QTimer

    from mire import essais_gestes

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(RELEVE_MS, lambda: relever(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


# --- Dans l'essai : lancer Mire et juger ---

def rangees_de(canape: bool) -> dict[str, list]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
        env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
        subprocess.run([sys.executable, str(ICI / "fabriquer_bibliotheque_sans_affiches.py"), dossier], env=env, check=True,
                       capture_output=True, timeout=DELAI_MAX_S)
        donnees = Path(dossier) / "donnees"
        fichier = donnees / "reglages.json"
        reglages = json.loads(fichier.read_text(encoding="utf-8"))
        reglages["general"]["canape"] = "oui" if canape else "non"
        fichier.write_text(json.dumps(reglages), encoding="utf-8")
        env.update({VARIABLE_FILS: "1", "MIRE_DONNEES": str(donnees), "MIRE_OUVERTURE": "aucune", "MIRE_GESTES": "0:voir:"})
        sortie = subprocess.run([sys.executable, __file__], env=env, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=DELAI_MAX_S).stdout
        releve = next((ligne for ligne in sortie.splitlines() if ligne.startswith(MARQUE)), MARQUE + "{}")
        return json.loads(releve[len(MARQUE):])


def main() -> int:
    echecs = 0
    with ThreadPoolExecutor() as equipe:
        modes = {"Bureau": equipe.submit(rangees_de, False), "Canapé": equipe.submit(rangees_de, True)}
    for mode, releve in modes.items():
        rangees = releve.result()
        controles = [(len(rangees) >= RANGEES_MIN, f"{mode} : les rangées de l'accueil sont là ({len(rangees)})")]
        for nom, cartes in rangees.items():
            hauteurs = [hauteur for _titre, hauteur in cartes]
            alignees = max(hauteurs) - min(hauteurs) <= TOLERANCE_PX
            controles.append((alignees, f"{mode}, « {nom} » : {len(cartes)} cartes sur la même ligne {sorted(set(hauteurs))}"))
        for reussi, libelle in controles:
            print(f"  {'ok    ' if reussi else 'ÉCHEC '} {libelle}")
            echecs += not reussi
    print("Rangées de l'accueil : " + ("tout est conforme." if not echecs else f"{echecs} contrôle(s) en échec."))
    return 1 if echecs else 0


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        lancer_et_relever()
    else:
        sys.exit(main())
