"""
Essai des onglets d'un rayon, de la page « À ranger » et du panneau « Corriger » à la télécommande, dans la vraie appli.

Mire est lancée sans fenêtre visible, en Canapé, sur une petite base factice où quelques vidéos du rayon Séries n'ont pas
de série ; les touches sont rejouées par rejouer_touches.py, qui dit après chacune où est le focus. On contrôle qu'aucun
geste ne laisse la télécommande sans rien sous la main (un groupe rangé disparaît avec le bouton qui avait le focus), et
que la base a bien reçu les réponses. Les règles elles-mêmes sont dans test_rangement.py.

Lancement : python test_onglets_telecommande.py   (code de sortie 1 si un contrôle échoue)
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
PAS_MS = 500
SERIE = "Série 0000"
CARTE = "QQuickGridView"

# Pour chaque parcours : le rayon, les touches et ce que dit le focus après chacune, puis une requête et sa réponse.
PARCOURS = {
    "onglets": ("Films", [
        ("Right", CARTE), ("Up", 'Bouton "Filtres"'), ("Up", '"Films" n°0 < QQuickFlow < Onglets'),
        ("Right", '"Animation" n°1 < QQuickFlow < Onglets'),
        ("Return", '"Animation" n°1 < QQuickFlow < Onglets'),        # l'onglet s'ouvre, le focus y reste
        ("Down", 'Bouton "Filtres"'), ("Down", CARTE), ("Up", 'Bouton "Filtres"'),
        ("Up", '"Animation" n°1 < QQuickFlow < Onglets'),            # on revient à l'onglet ouvert, pas au premier
        ("Left", '"Films" n°0 < QQuickFlow < Onglets'), ("Left", "Rail"),
    ], "SELECT 1", [(1,)]),
    # Le premier groupe est accepté d'un OK : il s'en va, et le focus passe à ce qui prend sa place.
    "à ranger": ("Séries", [
        ("Right", CARTE), ("Up", 'Bouton "Filtres"'), ("Up", '"Séries" n°0 < QQuickFlow < Onglets'),
        *[("Right", "Onglets")] * 4, ("Return", '"À ranger" n°1 < QQuickFlow < Onglets'),
        ("Down", f'Bouton "Des bonus de {SERIE}"'), ("Return", 'Bouton "Un film"'),
        ("Up", "Onglets"),
    ], "SELECT forme, bonus_de, COUNT(*) FROM medias WHERE forme != '' GROUP BY 1, 2", [("bonus", f"serie:{SERIE}", 3)]),
    # Le même groupe, déclaré autrement : panneau ouvert, « Des films », Valider.
    "corriger un groupe": ("Séries", [
        ("Right", CARTE), ("Up", 'Bouton "Filtres"'), ("Up", "Onglets"), *[("Right", "Onglets")] * 4, ("Return", "Onglets"),
        ("Down", "GroupesARanger"), ("Right", 'Bouton "Autre chose"'), ("Return", '"Des épisodes" < Choix'),
        ("Right", '"Des films" < Choix'), ("Return", '"Des films" < Choix'), ("Down", 'Bouton "Valider"'), ("Return", 'Bouton "Un film"'),
    ], "SELECT rayon, forme, COUNT(*) FROM medias WHERE forme != '' GROUP BY 1, 2", [("Films", "film", 3)]),
    # Retour ferme le panneau sans rien changer, et rend le focus au bouton qui l'a ouvert.
    "renoncer": ("Films", [
        ("Right", CARTE), ("Down", CARTE), ("Return", 'Bouton "'), *[("Right", 'Bouton "')] * 3, ("Return", '"Un film" < Choix'),
        ("Backspace", 'Bouton "Corriger"'), ("Return", '"Un film" < Choix'), ("Escape", 'Bouton "Corriger"'), ("Backspace", CARTE),
    ], "SELECT COUNT(*) FROM medias WHERE forme != '' OR famille_choisie != ''", [(0,)]),
}


def environnement(**variables: str) -> dict[str, str]:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1", PYTHONIOENCODING="utf-8", **variables)
    env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    return env


def ajouter_sans_place(base: sqlite3.Connection) -> None:
    """Trois vidéos courtes dans un dossier « Bonus » de la première série, et une d'une heure et demie à part."""
    racine = Path(base.execute("SELECT chemin FROM medias WHERE serie = ? LIMIT 1", (SERIE,)).fetchone()[0]).parents[1]
    colonnes = "chemin, titre, sous_titre, rayon, genre, duree, sonde, ajoute"
    sonde = base.execute("SELECT MAX(sonde) FROM medias WHERE rayon = 'Séries'").fetchone()[0]
    # Mire ne cherche la série voisine que sous une source ; celle-ci n'existe pas, comme un disque débranché.
    base.execute("INSERT INTO dossiers (chemin, rayon) VALUES (?, 'Séries')", (str(racine),))
    videos = [(str(racine / SERIE / "Bonus" / f"Coulisses {n}.mkv"), 180) for n in range(3)] + [(str(racine / "Divers" / "Inconnu.mkv"), 5400)]
    base.executemany(f"INSERT INTO medias ({colonnes}) VALUES (?, ?, '', 'Séries', 'video', ?, ?, 0)",
                     [(chemin, Path(chemin).stem, duree, sonde) for chemin, duree in videos])


def jouer(nom: str, modele: Path, dossier: Path) -> list[str]:
    """Rejoue un parcours sur sa propre copie de la base ; rend les contrôles en échec."""
    rayon, etapes, requete, attendue = PARCOURS[nom]
    donnees = dossier / str(list(PARCOURS).index(nom))
    shutil.copytree(modele, donnees)
    gestes = [f"{DEPART_MS + i * PAS_MS}:touche:{touche}" for i, (touche, _) in enumerate(etapes)]
    gestes.append(f"{DEPART_MS + len(etapes) * PAS_MS}:quitter:")
    fini = subprocess.run([sys.executable, str(ICI / "rejouer_touches.py")], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=DELAI_MAX_S, env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_VUE=rayon, MIRE_GESTES=";".join(gestes)))
    focus = re.findall(r"focus : (.*)", fini.stdout)
    if len(focus) != len(etapes):
        return [f"{nom} : {len(focus)} touches rejouées sur {len(etapes)}\n{fini.stderr[-800:]}"]
    echecs = [f"{nom}, touche {i + 1} ({touche}) : attendu {attendu}, focus sur {vu}"
              for i, ((touche, attendu), vu) in enumerate(zip(etapes, focus)) if attendu not in vu]
    if re.search(r"ReferenceError|TypeError|Binding loop|is not a function", fini.stderr):
        echecs.append(f"{nom} : erreur QML\n{fini.stderr[-800:]}")
    base = sqlite3.connect(donnees / "mire.sqlite")
    if (vu := base.execute(requete).fetchall()) != attendue:
        echecs.append(f"{nom}, dans la base : attendu {attendue}, vu {vu}")
    base.close()
    return echecs


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE],
                       check=True, capture_output=True, timeout=DELAI_MAX_S, env=environnement())
        modele = dossier / "base" / "donnees"
        base = sqlite3.connect(modele / "mire.sqlite")
        with base:
            ajouter_sans_place(base)
        base.close()
        reglages = json.loads((modele / "reglages.json").read_text(encoding="utf-8"))
        reglages.setdefault("general", {}).update({"canape": "oui", "depart": "fait"})
        (modele / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
        with ThreadPoolExecutor(min(len(PARCOURS), os.cpu_count() or 1)) as groupe:
            echecs = [e for liste in groupe.map(lambda parcours: jouer(parcours, modele, dossier), PARCOURS) for e in liste]
    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Onglets à la télécommande : tout est conforme." if not echecs else f"Onglets à la télécommande : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
