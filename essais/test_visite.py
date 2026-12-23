"""
Essai de la visite guidée, dans la vraie appli et à la télécommande : du dernier écran des réglages de départ jusqu'à la fin.

Mire est lancée sans fenêtre visible, sur une petite base factice puis sur une base vide (le cas du premier lancement). Les
touches sont rejouées par rejouer_touches.py. On contrôle que OK suffit à tout traverser, que le focus ne sort jamais du
panneau, que le vrai menu d'une carte s'ouvre à l'étape « Corriger » et seulement là, qu'on revient d'où l'on est parti,
et que la visite n'a rien écrit dans la base.

Lancement : python test_visite.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).parent
FACTEUR_BASE = "0.01"
DELAI_MAX_S = 150
DEPART_MS = 5000
PAS_MS = 700                # la visite relit la place des endroits toutes les 300 ms
CONTINUER, PRECEDENT, QUITTER, TERMINER = ('Bouton "Continuer"', 'Bouton "Précédent"', 'Bouton "Quitter la visite"', 'Bouton "Terminer"')
VOIR, PLUS_TARD = 'Bouton "Voir la visite"', 'Bouton "Plus tard"'
OUVERTE, MENU = "visiteOuverte", "menuDeVisite"

# Pour chaque parcours : la base, les variables, puis chaque touche avec le focus attendu et les états qui doivent être vrais.
# Un état absent de la liste doit être faux.
PARCOURS = {
    "tout voir, d'un OK à l'autre": ("garnie", {"MIRE_VISITE": "1"}, [
        ("Return", CONTINUER, (OUVERTE,)), ("Return", CONTINUER, (OUVERTE,)),
        ("Return", CONTINUER, (OUVERTE, MENU)),                 # « Corriger »
        ("Return", CONTINUER, (OUVERTE,)), ("Return", CONTINUER, (OUVERTE,)), ("Return", TERMINER, (OUVERTE,)),
        ("Return", "Rail", ()),
    ]),
    "le focus reste dans le panneau": ("garnie", {"MIRE_VISITE": "3"}, [
        ("Left", PRECEDENT, (OUVERTE,)), ("Left", PRECEDENT, (OUVERTE,)), ("Down", CONTINUER, (OUVERTE,)),
        ("Right", QUITTER, (OUVERTE,)), ("Tab", PRECEDENT, (OUVERTE,)), ("Tab", CONTINUER, (OUVERTE,)),
        ("Return", CONTINUER, (OUVERTE, MENU)), ("Left", PRECEDENT, (OUVERTE, MENU)), ("Return", CONTINUER, (OUVERTE,)),
        ("Right", QUITTER, (OUVERTE,)), ("Return", "Rail", ()),
    ]),
    # Quitter pendant que le menu est ouvert : il part avec la visite, et la télécommande retrouve la colonne.
    "Retour quitte, menu compris": ("garnie", {"MIRE_VISITE": "4"}, [
        ("Right", QUITTER, (OUVERTE, MENU)), ("F1", "", (OUVERTE, MENU)), ("Backspace", QUITTER, (OUVERTE, MENU)),      # la fiche des raccourcis d'abord
        ("Backspace", "Rail", ()),
    ]),
    "premier lancement, bibliothèque vide": ("vide", {"MIRE_DEPART": "5"}, [
        ("Return", CONTINUER, (OUVERTE,)), *[("Return", CONTINUER, (OUVERTE,))] * 5, ("Return", TERMINER, (OUVERTE,)),
        ("Return", "Rail", ()),
    ]),
    # Le message « Découvrir Mire », pour qui avait déjà Mire : il tient la télécommande, et mène à la visite.
    "message à l'accueil, accepté": ("garnie", {"MIRE_DECOUVRIR": "1"}, [
        ("Up", VOIR, ()), ("Right", PLUS_TARD, ()), ("Down", PLUS_TARD, ()), ("Left", VOIR, ()), ("Return", CONTINUER, (OUVERTE,)),
        ("Backspace", "Rail", ()),
    ]),
    "message à l'accueil, refusé par Retour": ("garnie", {"MIRE_DECOUVRIR": "1"}, [("Backspace", "PageAccueil", ()), ("Left", "Rail", ())]),
    "message déjà proposé sur ce poste": ("proposee", {"MIRE_DECOUVRIR": "1"}, [("Up", "Rail", ())]),
    "pas de message sous le profil d'un enfant": ("enfant", {"MIRE_DECOUVRIR": "1"}, [("Up", "Rail", ())]),
    "message après les réglages de départ": ("vide", {"MIRE_DEPART": "5", "MIRE_DECOUVRIR": "1"}, [
        ("Right", 'Bouton "Ouvrir Mire"', ()), ("Return", "Rail", ()), ("F13", "Rail", ()), ("F13", "Rail", ()),
    ]),
    "ouvrir Mire sans la visite": ("vide", {"MIRE_DEPART": "5"}, [
        ("Right", 'Bouton "Ouvrir Mire"', ()), ("Return", "Rail", ()),
    ]),
}


def environnement(**variables: str) -> dict[str, str]:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1", PYTHONIOENCODING="utf-8", **variables)
    env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    return env


def titres(donnees: Path) -> list[tuple]:
    """Ce que l'utilisateur a pu décider de chaque titre : la visite ne doit rien y changer."""
    base = sqlite3.connect(donnees / "mire.sqlite")
    lignes = base.execute("SELECT chemin, rayon, vu, position, forme, famille_choisie FROM medias ORDER BY chemin").fetchall()
    base.close()
    return lignes


def preparer(donnees: Path, **autres: str) -> None:
    fichier = donnees / "reglages.json"
    reglages = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    reglages.setdefault("general", {}).update({"canape": "oui", "depart": "fait", **autres})
    fichier.write_text(json.dumps(reglages), encoding="utf-8")


def donner_un_profil_enfant(donnees: Path) -> None:
    sys.path.insert(0, str(ICI.parent / "appli"))
    from PySide6.QtCore import QCoreApplication

    from mire.bibliotheque import Bibliotheque

    appli = QCoreApplication.instance() or QCoreApplication(sys.argv)  # noqa: F841  (la bibliothèque en demande une)
    biblio = Bibliotheque(donnees)
    assert biblio.creerProfil("Lou") == "" and biblio.reglerProfil(1, "Lou", True, ["Films"]) == ""
    biblio.fermer()


def jouer(nom: str, dossier: Path) -> list[str]:
    """Rejoue un parcours sur sa propre copie de la base ; rend les contrôles en échec."""
    modele, variables, etapes = PARCOURS[nom]
    donnees = dossier / f"essai_{list(PARCOURS).index(nom)}"
    shutil.copytree(dossier / modele, donnees)
    gestes = [f"{DEPART_MS + i * PAS_MS}:touche:{etape[0]}" for i, etape in enumerate(etapes)]
    gestes.append(f"{DEPART_MS + len(etapes) * PAS_MS}:quitter:")
    fini = subprocess.run([sys.executable, str(ICI / "rejouer_touches.py")], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=DELAI_MAX_S, env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_GESTES=";".join(gestes), **variables))
    vus = re.findall(r"^\[touche [^\]]*\] (\{.*\})\n\s+focus : (.*)$", fini.stdout, re.M)
    if len(vus) != len(etapes):
        return [f"{nom} : {len(vus)} touches rejouées sur {len(etapes)}\n{fini.stderr[-800:]}"]
    echecs = []
    for i, ((touche, attendu, vrais), (etats, focus)) in enumerate(zip(etapes, vus)):
        ici = tuple(e for e in (OUVERTE, MENU) if f"'{e}': True" in etats)
        if attendu not in focus:
            echecs.append(f"{nom}, touche {i + 1} ({touche}) : attendu {attendu}, focus sur {focus}")
        if ici != vrais:
            echecs.append(f"{nom}, touche {i + 1} ({touche}) : états attendus {vrais}, vus {ici}")
    if re.search(r"ReferenceError|TypeError|Binding loop|is not a function|Unable to assign", fini.stderr):
        echecs.append(f"{nom} : erreur QML\n{fini.stderr[-800:]}")
    # Noté dès qu'il s'est montré. Pas sous un profil d'enfant : l'adulte doit encore le voir.
    propose = json.loads((donnees / "reglages.json").read_text(encoding="utf-8"))["general"].get("decouvrir") == "fait"
    if "MIRE_DECOUVRIR" in variables and propose != (modele != "enfant"):
        echecs.append(f"{nom} : message noté comme proposé : {propose}")
    if modele == "garnie" and titres(donnees) != titres(dossier / "temoin"):
        echecs.append(f"{nom} : la visite a changé des titres de la base")
    return echecs


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE],
                       check=True, capture_output=True, timeout=DELAI_MAX_S, env=environnement())
        shutil.move(dossier / "base" / "donnees", dossier / "garnie")
        (dossier / "vide").mkdir()
        for modele in ("garnie", "vide"):
            preparer(dossier / modele)
        shutil.copytree(dossier / "garnie", dossier / "proposee")
        preparer(dossier / "proposee", decouvrir="fait")
        shutil.copytree(dossier / "garnie", dossier / "enfant")
        donner_un_profil_enfant(dossier / "enfant")
        # Le témoin est la même base après un lancement sans visite : Mire y ajoute ses colonnes et ses propres relevés.
        shutil.copytree(dossier / "garnie", dossier / "temoin")
        subprocess.run([sys.executable, str(ICI / "rejouer_touches.py")], check=True, capture_output=True, timeout=DELAI_MAX_S,
                       env=environnement(MIRE_DONNEES=str(dossier / "temoin"), MIRE_OUVERTURE="aucune", MIRE_GESTES=f"{DEPART_MS}:quitter:"))
        with ThreadPoolExecutor(min(len(PARCOURS), os.cpu_count() or 1)) as groupe:
            echecs = [e for liste in groupe.map(lambda parcours: jouer(parcours, dossier), PARCOURS) for e in liste]
    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Visite guidée : tout est conforme." if not echecs else f"Visite guidée : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
