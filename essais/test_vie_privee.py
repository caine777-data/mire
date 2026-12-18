"""
Essai de la section « Vie privée » des réglages : la clé TMDB saisie par l'utilisateur, au clavier, dans la vraie appli.

Mire est lancée sans fenêtre visible, en Canapé, avec la clé de Mire « refusée » (MIRE_CLE_REFUSEE=1, rien n'est
demandé à TMDB). La télécommande mène au champ, une clé FACTICE y est tapée puis validée par Entrée. On contrôle :
la clé est gardée dans le dossier de données, elle n'apparaît ni dans la sortie de Mire ni dans son journal ; un
texte qui n'a pas la forme d'une clé n'est pas gardé ; « Revenir à la clé de Mire » efface la clé saisie.
La base est vide : Mire n'a aucun titre à chercher, donc la clé factice ne part pas chez TMDB.

Lancement : python test_vie_privee.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import subprocess
import sys
import tempfile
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


def lancer(donnees: Path, suite: tuple[str, ...], refusee: bool) -> str:
    """Lance Mire sur ce dossier de données, rejoue les touches, rend tout ce qu'elle a écrit (sortie et journal)."""
    (donnees / "reglages.json").write_text(json.dumps({"general": {"depart": "fait", "canape": "oui"}}), encoding="utf-8")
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


def main() -> int:
    echecs = []

    def controler(condition: bool, quoi: str) -> None:
        if not condition:
            echecs.append(quoi)

    # Droite (sommaire), Droite (contenu), Bas (Relancer), Bas (le champ) : le chemin de la télécommande.
    vers_le_champ = ("touche:Right", "touche:Right", "touche:Down", "touche:Down")
    with tempfile.TemporaryDirectory() as dossier:
        donnees = Path(dossier)
        sortie = lancer(donnees, vers_le_champ + (f"texte:{CLE_FACTICE}", "touche:Return"), refusee=True)
        fichier = donnees / FICHIER_CLE
        controler(fichier.exists() and fichier.read_text(encoding="utf-8") == CLE_FACTICE,
                  "la clé tapée dans le champ est gardée dans le dossier de données")
        controler(CLE_FACTICE not in sortie, "la clé n'apparaît ni dans la sortie de Mire ni dans son journal")
        controler("ReferenceError" not in sortie and "TypeError" not in sortie, "aucune erreur QML")

        # Clé gardée, TMDB ne l'a pas (encore) refusée : la section propose d'y renoncer, Bas y mène depuis « Relancer ».
        lancer(donnees, vers_le_champ + ("touche:Return",), refusee=False)
        controler(not fichier.exists(), "« Revenir à la clé de Mire » efface la clé saisie")

    with tempfile.TemporaryDirectory() as dossier:
        donnees = Path(dossier)
        lancer(donnees, vers_le_champ + ("texte:abc", "touche:Return"), refusee=True)
        controler(not (donnees / FICHIER_CLE).exists(), "un texte qui n'a pas la forme d'une clé n'est pas gardé")

    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Vie privée : tout est conforme." if not echecs else f"Vie privée : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
