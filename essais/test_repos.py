"""
Essai : Mire ouverte sur l'accueil, sans chaîne, ne refait pas sans cesse des relevés que personne ne regarde (audit 0.75.1, I5 et C1).

La vraie appli tourne sans fenêtre visible, base vide, horloge figée ; on compte les appels reçus par Python :
  - l'antenne n'est pas redemandée à chaque battement de l'horloge (deux par seconde) ;
  - les fichiers à vérifier et les sauvegardes attendent l'ouverture des Réglages ;
  - une source ajoutée pendant que les Réglages sont fermés est tout de même interrogée une fois (adresse de réveil).

Lancement : python test_repos.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import sys
import tempfile
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
REPOS_MS = 5000             # dix battements de l'horloge de l'accueil
OUVERTURE_MS = 3000         # le temps que l'interface soit chargée et l'antenne lue une première fois
REACTION_MS = 1500
RELECTURES_MAX = 2          # la première, et une éventuelle annonce « les chaînes ont changé »

donnees = Path(tempfile.mkdtemp(prefix="mire_repos_"))
(donnees / "reglages.json").write_text(json.dumps({"general": {"depart": "fait", "fiches_en_ligne": "non"}}), encoding="utf-8")
(donnees / "source").mkdir()
os.environ.update({"MIRE_DONNEES": str(donnees), "MIRE_OUVERTURE": "aucune", "MIRE_HEURE": "15:07", "QT_QPA_PLATFORM": "offscreen",
                   "QT_FORCE_STDERR_LOGGING": "1"})
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
sys.path.insert(0, str(RACINE / "appli"))

from PySide6.QtCore import QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from mire import lecteur  # noqa: E402,F401  (charge libmpv avant l'interface, comme lancer.py)
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.chaines import Chaines  # noqa: E402
from mire.reseau import Reseau  # noqa: E402

appels: Counter = Counter()
echecs: list[str] = []
bibliotheques: list[Bibliotheque] = []


def compter(classe, nom: str) -> None:
    """Fait compter les appels à cette méthode, venus du QML ou d'ailleurs."""
    vraie = getattr(classe, nom)

    def compteur(soi, *arguments):
        appels[nom] += 1
        if isinstance(soi, Bibliotheque) and soi not in bibliotheques:
            bibliotheques.append(soi)
        return vraie(soi, *arguments)
    setattr(classe, nom, compteur)


def controler(condition: bool, message: str) -> None:
    if not condition:
        echecs.append(message)


def au_repos() -> None:
    controler(appels["profils"] > 0, "le comptage ne voit pas les appels du QML : l'essai ne prouve rien")
    controler(1 <= appels["enCeMoment"] <= RELECTURES_MAX, f"antenne lue {appels['enCeMoment']} fois au repos (attendu : 1 ou {RELECTURES_MAX})")
    for nom in ("fichiersAVerifier", "sauvegardesAuto", "verifierSources"):
        controler(appels[nom] == 0, f"{nom} appelé {appels[nom]} fois sans ouvrir les Réglages")
    bibliotheques[0].ajouterDossier(QUrl.fromLocalFile(str(donnees / "source")), "Films")
    QTimer.singleShot(REACTION_MS, source_ajoutee)


def source_ajoutee() -> None:
    controler(appels["verifierSources"] == 1, f"source nouvelle, Réglages fermés : interrogée {appels['verifierSources']} fois au lieu d'une")
    controler(appels["fichiersAVerifier"] == 0, "source nouvelle, Réglages fermés : fichiers à vérifier relevés pour rien")
    QGuiApplication.topLevelWindows()[0].setProperty("vue", "reglages")
    QTimer.singleShot(REACTION_MS, reglages_ouverts)


def reglages_ouverts() -> None:
    for nom in ("fichiersAVerifier", "sauvegardesAuto"):
        controler(appels[nom] >= 1, f"Réglages ouverts : {nom} n'a pas été appelé")
    controler(appels["verifierSources"] == 2, f"Réglages ouverts : sources interrogées {appels['verifierSources']} fois au lieu de 2")
    for echec in echecs:
        print("ÉCHEC ", echec)
    print(f"Repos : {'tout est conforme.' if not echecs else f'{len(echecs)} contrôle(s) en échec.'}  {dict(appels)}")
    sys.stdout.flush()
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    for classe, nom in ((Chaines, "enCeMoment"), (Bibliotheque, "fichiersAVerifier"), (Bibliotheque, "sauvegardesAuto"),
                        (Bibliotheque, "profils"), (Reseau, "verifierSources")):
        compter(classe, nom)
    # Posée avant l'application : la minuterie partirait sans boucle d'événements. On la pose donc à son premier tour.
    vrai_exec = QGuiApplication.exec
    QGuiApplication.exec = lambda *a: (QTimer.singleShot(OUVERTURE_MS + REPOS_MS, au_repos), vrai_exec())[1]
    sys.argv = ["lancer.py"]
    runpy.run_path(str(RACINE / "appli" / "lancer.py"), run_name="__main__")
