"""
Essai de la section « Vie privée » des réglages : la clé TMDB saisie par l'utilisateur, au clavier, dans la vraie appli.

Mire est lancée sans fenêtre visible, en Canapé, avec la clé de Mire « refusée » (MIRE_CLE_REFUSEE=1, rien n'est
demandé à TMDB). La télécommande mène au champ, une clé FACTICE y est tapée puis validée par Entrée. On contrôle :
la clé est gardée dans le dossier de données, elle n'apparaît ni dans la sortie de Mire ni dans son journal ; un
texte qui n'a pas la forme d'une clé n'est pas gardé ; « Revenir à la clé de Mire » efface la clé saisie.
Recherche en ligne sur « Non » : le champ n'est plus là, et une clé déjà gardée peut encore être retirée.
La base est vide : Mire n'a aucun titre à chercher, donc la clé factice ne part pas chez TMDB.

Lancement : python test_vie_privee.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).parent.parent
LANCEUR = RACINE / "appli" / "lancer.py"
CLE_FACTICE = "essai-factice-pas-une-vraie-cle-0123456789"
# Clé « de Mire », factice elle aussi : sans clé de l'éditeur, la section n'a pas de champ. Le dépôt n'en contient
# pas (elle est posée par le build APRÈS les essais), donc l'essai apporte la sienne par la variable que lit
# fiches.lire_cle. Il ne dépend plus du fichier du poste, et la vraie clé ne sert jamais ici.
CLE_DE_MIRE_FACTICE = "essai-factice-cle-de-l-editeur-0123456789"
FICHIER_CLE = "cle_tmdb_perso.txt"
DELAI_MAX_S = 90
PAS_MS = 700            # entre deux touches : le temps que QML pose le focus
DEPART_MS = 4000        # la page des réglages s'ouvre et prend sa place


def gestes(*suite: str) -> str:
    """« touche:Right », « texte:abc »... espacés de PAS_MS, puis la capture qui ferme Mire."""
    morceaux = [f"{DEPART_MS + i * PAS_MS}:{geste}" for i, geste in enumerate(suite)]
    return ";".join(morceaux)


def lancer(donnees: Path, suite: tuple[str, ...], refusee: bool, en_ligne: bool = True) -> str:
    """Lance Mire sur ce dossier de données, rejoue les touches, rend tout ce qu'elle a écrit (sortie et journal)."""
    (donnees / "reglages.json").write_text(json.dumps({"general": {"depart": "fait", "canape": "oui", "fiches_en_ligne": en_ligne}}), encoding="utf-8")
    env = dict(os.environ, MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_VUE="reglages", MIRE_SECTION="vie-privee",
               MIRE_GESTES=gestes(*suite), MIRE_CAPTURE=str(donnees / "capture.png"),
               MIRE_DELAI_CAPTURE=str(DEPART_MS + (len(suite) + 2) * PAS_MS), MIRE_QUITTER="1",
               MIRE_CLE_REFUSEE="1" if refusee else "", MIRE_CLE_TMDB=CLE_DE_MIRE_FACTICE, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1",
               PYTHONIOENCODING="utf-8")
    env["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    resultat = subprocess.run([sys.executable, str(LANCEUR)], env=env, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=DELAI_MAX_S)
    journal = donnees / "journal" / "mire.log"
    return resultat.stdout + resultat.stderr + (journal.read_text(encoding="utf-8", errors="replace") if journal.exists() else "")


# Droite (sommaire), Droite (contenu), Bas (Relancer), Bas (le champ) : le chemin de la télécommande.
VERS_LE_CHAMP = ("touche:Right", "touche:Right", "touche:Down", "touche:Down")


def cle_gardee(donnees: Path) -> list[tuple[bool, str]]:
    sortie = lancer(donnees, VERS_LE_CHAMP + (f"texte:{CLE_FACTICE}", "touche:Return"), refusee=True)
    fichier = donnees / FICHIER_CLE
    return [
        (fichier.exists() and fichier.read_text(encoding="utf-8") == CLE_FACTICE,
         "la clé tapée dans le champ est gardée dans le dossier de données, telle quelle"),
        (CLE_FACTICE not in sortie, "la clé n'apparaît ni dans la sortie de Mire ni dans son journal"),
        ("ReferenceError" not in sortie and "TypeError" not in sortie, "aucune erreur QML"),
    ]


def cle_rendue(donnees: Path) -> list[tuple[bool, str]]:
    # Le fichier de départ est celui que cle_gardee contrôle à la lettre : les deux lancements peuvent aller ensemble.
    # TMDB n'a pas (encore) refusé cette clé : la section propose d'y renoncer, Bas y mène depuis « Relancer ».
    (donnees / FICHIER_CLE).write_text(CLE_FACTICE, encoding="utf-8")
    lancer(donnees, VERS_LE_CHAMP + ("touche:Return",), refusee=False)
    return [(not (donnees / FICHIER_CLE).exists(), "« Revenir à la clé de Mire » efface la clé saisie")]


def texte_mal_forme(donnees: Path) -> list[tuple[bool, str]]:
    lancer(donnees, VERS_LE_CHAMP + ("texte:abc", "touche:Return"), refusee=True)
    return [(not (donnees / FICHIER_CLE).exists(), "un texte qui n'a pas la forme d'une clé n'est pas gardé")]


def non_sans_champ(donnees: Path) -> list[tuple[bool, str]]:
    # Ni « Relancer » ni champ sur « Non » : les mêmes touches ne doivent rien garder.
    lancer(donnees, VERS_LE_CHAMP[:3] + (f"texte:{CLE_FACTICE}", "touche:Return"), refusee=True, en_ligne=False)
    return [(not (donnees / FICHIER_CLE).exists(), "recherche sur « Non » : pas de champ où taper une clé")]


def non_avec_cle_gardee(donnees: Path) -> list[tuple[bool, str]]:
    (donnees / FICHIER_CLE).write_text(CLE_FACTICE, encoding="utf-8")
    sortie = lancer(donnees, VERS_LE_CHAMP[:3] + ("touche:Return",), refusee=False, en_ligne=False)
    return [(not (donnees / FICHIER_CLE).exists(), "recherche sur « Non » : une clé gardée peut encore être retirée"),
            ("ReferenceError" not in sortie and "TypeError" not in sortie, "recherche sur « Non » : aucune erreur QML")]


def main() -> int:
    scenarios = (cle_gardee, cle_rendue, texte_mal_forme, non_sans_champ, non_avec_cle_gardee)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier, ThreadPoolExecutor(min(len(scenarios), os.cpu_count() or 1)) as groupe:
        def jouer(scenario) -> list[tuple[bool, str]]:
            donnees = Path(dossier) / scenario.__name__       # chacun son dossier : ils se jouent ensemble
            donnees.mkdir()
            return scenario(donnees)
        echecs = [quoi for controles in groupe.map(jouer, scenarios) for conforme, quoi in controles if not conforme]

    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Vie privée : tout est conforme." if not echecs else f"Vie privée : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
