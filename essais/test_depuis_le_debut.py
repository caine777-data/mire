"""
Essai : « Reprendre » et « Depuis le début » de la page d'un film, dans la vraie appli (lancer.py et Principal.qml).

test_fiche_sans_affiche.py contrôle ce que la page demande ; celui-ci, ce que la fenêtre en fait : à quelle seconde le
lecteur ouvre le film, et avec quelle file derrière, puis où « Réessayer » le rouvre après « Pas de signal ». Mire est lancée sans fenêtre visible sur une base fabriquée, le
bouton est atteint aux flèches en Canapé. Sans écran, la vidéo elle-même ne s'ouvre pas : on lit la demande faite au lecteur.

Lancement : python test_depuis_le_debut.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
APPLI = ICI.parent / "appli"
DEPART_MS = 5000            # le levier MIRE_FICHE ouvre la page après 3,5 s
PAS_MS = 500
DELAI_MAX_S = 90
MARQUE = "RELEVE "
REPRISE_S = 0.45 * 123 * 60     # « Cendres et Mistral » dans la base fabriquée
PANNE = "panne"             # dans une suite de touches : le lecteur annonce que le titre ne s'ouvre pas
echecs: list[str] = []


def controler(nom: str, obtenu, attendu) -> None:
    reussi = obtenu == attendu
    print(("  ok   " if reussi else "  ÉCHEC ") + nom + ("" if reussi else f"\n     attendu : {attendu!r}\n     obtenu  : {obtenu!r}"))
    if not reussi:
        echecs.append(nom)


def jouer_dans_mire(touches: list[str]) -> None:
    """Dans le processus de Mire : joue les touches, puis écrit ce que le lecteur a reçu."""
    sys.path.insert(0, str(APPLI))
    from PySide6.QtCore import QTimer
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from mire import essais_gestes

    def programmer(fenetre, _description: str, _telecommande=None) -> None:
        def relever() -> None:
            try:
                lecteur = fenetre.findChild(QQuickItem, "lecteur")
                file = fenetre.property("file")
                file = file.toVariant() if hasattr(file, "toVariant") else file     # QJSValue tant que rien n'a été lancé
                print(MARQUE + json.dumps({"film": Path(lecteur.property("chemin")).name, "position": round(lecteur.property("position")),
                                           "rang": fenetre.property("rangFile"), "file": len(file), "tenue": lecteur._reprise_tenue,
                                           "panne": fenetre.property("panneLecture")}), flush=True)
            finally:
                fenetre.close()     # quoi qu'il arrive : Mire laissée ouverte retiendrait l'essai jusqu'à son délai

        def jouer(touche: str) -> None:
            if touche == PANNE:
                fenetre.findChild(QQuickItem, "lecteur").echec.emit()
            else:
                QTest.keyClick(fenetre, *essais_gestes.lire_touche(touche))

        for i, touche in enumerate(touches):
            QTimer.singleShot(DEPART_MS + i * PAS_MS, lambda t=touche: jouer(t))
        QTimer.singleShot(DEPART_MS + len(touches) * PAS_MS, relever)

    essais_gestes.programmer_gestes = programmer
    sys.argv = [str(APPLI / "lancer.py")]
    runpy.run_path(sys.argv[0], run_name="__main__")


def lancer(donnees: Path, touches: str) -> dict:
    env = {cle: valeur for cle, valeur in os.environ.items() if not cle.startswith("MIRE_")}
    env |= {"QT_QPA_PLATFORM": "offscreen", "PYTHONIOENCODING": "utf-8", "MIRE_DONNEES": str(donnees), "MIRE_OUVERTURE": "aucune",
            "MIRE_VUE": "Films", "MIRE_FICHE": "1", "PATH": str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")}
    fini = subprocess.run([sys.executable, __file__, "--dans-mire", touches], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=DELAI_MAX_S, env=env)
    releve = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    return json.loads(releve[len(MARQUE):]) if releve else {"erreur": fini.stderr[-800:]}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        subprocess.run([sys.executable, str(ICI / "fabriquer_bibliotheque_fiche.py"), dossier], check=True, capture_output=True)
        donnees = Path(dossier) / "donnees"
        reglages = json.loads((donnees / "reglages.json").read_text(encoding="utf-8"))
        reglages.setdefault("general", {})["canape"] = "oui"
        (donnees / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
        reprendre = lancer(donnees, "Return")
        debut = lancer(donnees, "Right,Return")
        # Aller au rail et en revenir, puis « Depuis le début » : le film ne part que si le focus est bien revenu dans la page.
        rail = lancer(donnees, "Left,Right,Right,Return")
        # « Pas de signal » pose le focus sur « Réessayer » : OK suffit.
        annoncee = lancer(donnees, f"Return,{PANNE}")
        reprendre_encore = lancer(donnees, f"Return,{PANNE},Return")
        debut_encore = lancer(donnees, f"Right,Return,{PANNE},Return")
    film = {"film": "Cendres et Mistral (2018).mkv", "rang": 0}
    controler("« Reprendre » ouvre le film où on l'avait laissé", {c: reprendre.get(c) for c in ("film", "rang", "position")}, film | {"position": round(REPRISE_S)})
    controler("« Depuis le début », une flèche à droite, l'ouvre à zéro", {c: debut.get(c) for c in ("film", "rang", "position")}, film | {"position": 0})
    controler("... et la suite du rayon s'enchaîne de même", debut.get("file"), reprendre.get("file", "rien"))
    controler("L'ancienne reprise n'est tenue que pour « Depuis le début »", [reprendre.get("tenue"), debut.get("tenue")], [False, True])
    controler("Du rail, Droite ramène dans la page du film", {c: rail.get(c) for c in ("film", "position")}, {"film": film["film"], "position": 0})
    controler("« Pas de signal » s'affiche", annoncee.get("panne"), True)
    controler("« Réessayer » rouvre le film à la reprise demandée", {c: reprendre_encore.get(c) for c in ("film", "position", "tenue", "panne")},
              {"film": film["film"], "position": round(REPRISE_S), "tenue": False, "panne": False})
    controler("« Réessayer » après « Depuis le début » : à zéro, l'ancienne reprise toujours tenue",
              {c: debut_encore.get(c) for c in ("film", "position", "tenue", "panne")}, {"film": film["film"], "position": 0, "tenue": True, "panne": False})
    for releve in (reprendre, debut, rail, annoncee, reprendre_encore, debut_encore):
        if "erreur" in releve:
            print(releve["erreur"])
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--dans-mire"]:
        jouer_dans_mire(sys.argv[2].split(","))
    else:
        sys.exit(main())
