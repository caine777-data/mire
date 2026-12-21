"""
Outil (pas un test_*.py) : rejoue les mêmes touches dans deux versions de Mire et dit où le focus diffère.

Sert à contrôler un remaniement de la navigation qui ne doit rien changer. Chaque page est parcourue par une suite de
flèches tirée au sort avec une graine fixe, au clavier puis par les commandes de la télécommande du téléphone. Après
chaque touche on compare l'élément qui a le focus, ses parents, sa place à l'écran (donc le défilement) et l'état de
la fenêtre. Aucune touche OK n'est tirée au sort : elle ouvrirait un dossier ou l'explorateur.

Usage : python comparer_parcours.py <racine de l'ancienne version> [<racine de la nouvelle>] [--pages "films;fiche"]
Une racine contient appli/ et essais/ (« git archive <commit> appli essais ») ; par défaut, la nouvelle est ce dépôt.
Les deux versions sont jouées par le rejouer_touches.py de ce dépôt, recopié dans l'ancienne.
Durée : un peu plus de deux minutes pour toutes les pages. Code de sortie 1 s'il y a un écart.
"""
import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).parent
REJOUER = "rejouer_touches.py"
FACTEUR_BASE = "0.01"
GRAINE = 78
TOUCHES_PAR_PARCOURS = 36
DEPART_MS = 6000            # les leviers MIRE_FICHE, MIRE_SAGA et MIRE_A_VERIFIER ouvrent leur page après 2,5 à 3,5 s
PAS_MS = 450
ENSEMBLE = max(1, min(12, (os.cpu_count() or 2) // 2))
DELAI_MAX_S = 180
# Nom de chaque touche au clavier, et pour le téléphone.
SENS = {"Right": "droite", "Down": "bas", "Left": "gauche", "Up": "haut"}
POIDS = (3, 4, 2, 3)        # un peu plus à droite et en bas : sinon le parcours reste dans la colonne de gauche

# Ce qui ouvre chaque page : variables d'essai, puis gestes joués avant les flèches.
PAGES = {
    "accueil": ({"MIRE_VUE": "accueil"}, []),
    "films": ({"MIRE_VUE": "Films"}, []),
    "séries": ({"MIRE_VUE": "Séries"}, []),
    "une série": ({"MIRE_VUE": "Séries"}, ["touche:Right", "touche:Return"]),
    "une saga": ({"MIRE_VUE": "Films", "MIRE_SAGA": "1"}, []),
    "musique": ({"MIRE_VUE": "Musique"}, []),
    "vidéos perso": ({"MIRE_VUE": "Vidéos perso"}, []),
    "fiche": ({"MIRE_VUE": "Films", "MIRE_FICHE": "1", "MIRE_RANG": "3"}, []),
    "choix de fiche": ({"MIRE_VUE": "Films", "MIRE_FICHE": "2", "MIRE_RANG": "3"}, []),
    "sans fiche": ({"MIRE_VUE": "Films", "MIRE_FICHE": "3"}, []),
    "playlists": ({"MIRE_VUE": "playlists"}, []),
    "chaînes": ({"MIRE_VUE": "chaines"}, []),
    "réglages, lecture": ({"MIRE_VUE": "reglages", "MIRE_SECTION": "lecture"}, ["touche:Right"]),
    "réglages, vie privée": ({"MIRE_VUE": "reglages", "MIRE_SECTION": "vie-privee"}, ["touche:Right"]),
    "réglages, sauvegarde": ({"MIRE_VUE": "reglages", "MIRE_SECTION": "sauvegarde"}, ["touche:Right"]),
    "à vérifier": ({"MIRE_VUE": "reglages", "MIRE_A_VERIFIER": "1"}, []),
    "tour de départ": ({"MIRE_VUE": "accueil", "MIRE_DEPART": "2"}, []),
    "en écoute": ({"MIRE_VUE": "Musique"}, ["etat:enEcoute=1"]),
    "barre du lecteur": ({"MIRE_VUE": "Films"}, ["etat:videoOuverte=1", "touche:Down"]),
    "image et son": ({"MIRE_VUE": "Films", "MIRE_VOLET": "1"}, ["etat:videoOuverte=1"]),
    "pas de signal": ({"MIRE_VUE": "Films"}, ["etat:panneLecture=1"]),
}


def gestes_de(page: str, telephone: bool) -> list[str]:
    """Les gestes d'un parcours ; le tirage ne dépend que de la page, donc les deux versions reçoivent les mêmes."""
    hasard = random.Random(f"{GRAINE} {page}")
    tirage = hasard.choices(list(SENS), POIDS, k=TOUCHES_PAR_PARCOURS)
    suite = PAGES[page][1] + [f"telecommande:{SENS[t]}=" if telephone else f"touche:{t}" for t in tirage]
    return [f"{DEPART_MS + i * PAS_MS}:{geste}" for i, geste in enumerate(suite)] + ["0:quitter:"]


def jouer(racine: Path, page: str, telephone: bool, modele: Path, donnees: Path) -> list[str]:
    """Rejoue un parcours sur une copie de la base ; rend ce qui a été lu après chaque touche."""
    shutil.copytree(modele, donnees)
    env = {cle: valeur for cle, valeur in os.environ.items() if not cle.startswith("MIRE_")}
    env |= {"QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1", "PYTHONIOENCODING": "utf-8", "MIRE_DONNEES": str(donnees),
            # Une copie tirée de git n'a pas la clé : sans celle-ci, factice, « Vie privée » n'aurait pas le même contenu.
            # Rien ne part : la base factice coupe les fiches en ligne.
            "MIRE_CLE_TMDB": "cle-factice-pour-les-essais",
            "MIRE_OUVERTURE": "aucune", "MIRE_HEURE": "21:07", "MIRE_JOUR": "2026-12-14", "MIRE_GESTES": ";".join(gestes_de(page, telephone)),
            "PATH": str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")} | PAGES[page][0]
    resultat = subprocess.run([sys.executable, str(racine / "essais" / REJOUER)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=DELAI_MAX_S, env=env)
    erreurs = re.findall(r".*(?:ReferenceError|TypeError|is not a function).*", resultat.stderr)
    # « [ » ouvre chaque relevé : geste, état, focus, place.
    return re.split(r"\n(?=\[)", resultat.stdout.strip()) + [f"erreur QML : {re.sub(r'^.*/qml/', '', e)}" for e in erreurs]


def main() -> int:
    analyse = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyse.add_argument("ancienne", type=Path)
    analyse.add_argument("nouvelle", type=Path, nargs="?", default=ICI.parent)
    analyse.add_argument("--pages", default="", help="noms séparés par « ; » ; toutes par défaut")
    options = analyse.parse_args()
    racines = [options.ancienne.resolve(), options.nouvelle.resolve()]
    choisies = [page.strip() for page in options.pages.split(";") if page.strip()] or list(PAGES)
    if inconnues := set(choisies) - set(PAGES):
        sys.exit(f"Pages inconnues : {', '.join(inconnues)}. Pages : {' ; '.join(PAGES)}")
    if racines[0] != ICI.parent:
        shutil.copy(ICI / REJOUER, racines[0] / "essais" / REJOUER)
    echecs = 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        # Par l'ancienne version : elle refuserait une base au format de la nouvelle, qui sait, elle, mettre la sienne à niveau.
        subprocess.run([sys.executable, str(racines[0] / "essais" / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE], check=True, capture_output=True)
        modele = dossier / "base" / "donnees"
        reglages = json.loads((modele / "reglages.json").read_text(encoding="utf-8"))
        reglages.setdefault("general", {}).update({"canape": "oui", "depart": "fait"})
        (modele / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
        # Par le téléphone, une page sur trois suffit : passé la fenêtre, les touches suivent le même chemin.
        parcours = [(page, False) for page in choisies] + [(page, True) for page in choisies[::3]]
        with ThreadPoolExecutor(ENSEMBLE) as groupe:
            faits = [(page, tel, [groupe.submit(jouer, racine, page, tel, modele, dossier / f"{i}-{version}")
                                  for version, racine in enumerate(racines)]) for i, (page, tel) in enumerate(parcours)]
            for page, tel, (avant, apres) in faits:
                a, b = avant.result(), apres.result()
                attendus = len(PAGES[page][1]) + TOUCHES_PAR_PARCOURS
                lieux = len(set(re.findall(r"focus : (.*)", "\n".join(a))))
                ecart = next((f"\n  avant : {x}\n  après : {y}" for x, y in zip(a, b) if x != y), "" if len(a) == len(b) else f" {len(a)} relevés contre {len(b)}")
                manque = "" if sum(r.startswith("[") for r in a) == attendus else f" ({len(a)} relevés sur {attendus} attendus)"
                echecs += bool(ecart or manque)
                print(f"{'ÉCART' if ecart else 'INCOMPLET' if manque else 'identique'} {page}{', téléphone' if tel else ''} : {lieux} focus différents{manque}{ecart}", flush=True)
    print(f"{len(parcours) - echecs} parcours identiques sur {len(parcours)}")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
