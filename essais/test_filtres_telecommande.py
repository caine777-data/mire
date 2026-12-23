"""
Essai de la télécommande dans la barre des filtres et du tri d'un rayon (BarreFiltres.qml), dans la vraie appli.

Mire est lancée sans fenêtre visible, en Canapé, sur une petite base factice ; les touches sont rejouées par
rejouer_touches.py, qui dit après chacune où est le focus. On contrôle le parcours : des cartes, Haut entre dans la
barre, puis mène aux boutons du haut ; Bas refait le chemin inverse. Avant la 0.75.15, la barre était enjambée dans
les deux sens. Les gestes qui font disparaître le bouton tenu (« Tout montrer », retrait d'une catégorie) doivent
laisser le focus quelque part.

Lancement : python test_filtres_telecommande.py   (code de sortie 1 si un contrôle échoue)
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
FACTEUR_BASE = "0.01"       # environ 900 titres : assez pour des genres, des décennies et des stations
DELAI_MAX_S = 150
DEPART_MS = 5000            # l'appli s'ouvre, les rayons se remplissent
PAS_MS = 450                # entre deux touches, au moins : rejouer_touches attend d'avoir lu le focus de la précédente
CATEGORIE = "Concerts"
ONGLET = '"Films" n°0 < QQuickFlow < Onglets'        # l'onglet ouvert, entre la barre et les boutons du haut
CARTE, BOUTON_DOSSIER = "QQuickGridView", 'Bouton "Ajouter un dossier"'

# Pour chaque rayon : les touches, et ce qui doit se lire dans la description du focus après chacune.
PARCOURS = {
    "Films": [
        ("Right", CARTE),
        ("Up", 'Bouton "Filtres"'),
        ("Right", '"Titre" < Choix'),
        ("Left", 'Bouton "Filtres"'),
        ("Return", 'Bouton "Filtres"'),             # dépliée : le focus reste sur le bouton
        ("Up", ONGLET),
        ("Up", BOUTON_DOSSIER),
        ("Down", ONGLET),
        ("Down", 'Bouton "Filtres"'),
        ("Down", '"Tous" < Choix'),                  # première ligne de genres
        ("Right", "< Choix"),
        ("Return", "< Choix"),                       # un genre posé : la grille se refait, le focus ne bouge pas
        ("Up", "Bouton"),                            # selon la largeur : « Filtres (1) » ou « Tout montrer »
        ("Up", ONGLET),
        ("Down", 'Bouton "Filtres (1)"'),
        ("Right", 'Bouton "Tout montrer"'),
        ("Return", 'Bouton "Filtres"'),             # « Tout montrer » s'efface : « Filtres » reprend le focus
        ("Left", "Rail"),
    ],
    "Musique": [
        ("Right", CARTE),
        ("Up", "EnTeteMusique"),
        ("Up", 'Bouton "Filtres"'),
        ("Up", BOUTON_DOSSIER),
        ("Down", 'Bouton "Filtres"'),
        ("Down", "EnTeteMusique"),
        ("Down", CARTE),
    ],
    # Catégorie personnelle encore vide : la mire de service tient lieu de contenu, et « Ajouter un dossier » est dedans.
    CATEGORIE: [
        ("Right", "MireService"),
        ("Up", 'Bouton "Filtres"'),
        ("Up", "BoutonBascule"),
        ("Down", 'Bouton "Filtres"'),
        ("Down", "MireService"),
        ("Up", 'Bouton "Filtres"'),
        *[("Right", "< Choix")] * 4,
        ("Right", 'Bouton "Renommer"'),
        ("Right", 'Bouton "Retirer la catégorie"'),
        ("Return", 'Bouton "Confirmer'),
        ("Return", '"Films"'),                       # retirée : la colonne, sur le rayon où ses titres sont partis
    ],
}


def environnement(**variables: str) -> dict[str, str]:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1", PYTHONIOENCODING="utf-8", **variables)
    env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    return env


def jouer(rayon: str, modele: Path, dossier: Path) -> list[str]:
    """Rejoue le parcours d'un rayon sur sa propre copie de la base ; rend les contrôles en échec."""
    etapes = PARCOURS[rayon]
    donnees = dossier / rayon
    shutil.copytree(modele, donnees)
    reglages = json.loads((donnees / "reglages.json").read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui", "depart": "fait"})
    (donnees / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
    gestes = [f"{DEPART_MS + i * PAS_MS}:touche:{touche}" for i, (touche, _) in enumerate(etapes)]
    gestes.append(f"{DEPART_MS + len(etapes) * PAS_MS}:quitter:")
    resultat = subprocess.run([sys.executable, str(ICI / "rejouer_touches.py")], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=DELAI_MAX_S,
                              env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_VUE=rayon,
                                                MIRE_GESTES=";".join(gestes)))
    focus = re.findall(r"focus : (.*)", resultat.stdout)
    if len(focus) != len(etapes):
        return [f"{rayon} : {len(focus)} touches rejouées sur {len(etapes)}\n{resultat.stderr[-800:]}"]
    echecs = [f"{rayon}, touche {i + 1} ({touche}) : attendu {attendu}, focus sur {vu}"
              for i, ((touche, attendu), vu) in enumerate(zip(etapes, focus)) if attendu not in vu]
    if re.search(r"ReferenceError|TypeError", resultat.stderr):
        echecs.append(f"{rayon} : erreur QML\n{resultat.stderr[-800:]}")
    return echecs


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE],
                       check=True, capture_output=True, timeout=DELAI_MAX_S, env=environnement())
        modele = dossier / "base" / "donnees"
        base = sqlite3.connect(modele / "mire.sqlite")
        with base:
            base.execute("INSERT INTO categories (nom, encre) VALUES (?, 2)", (CATEGORIE,))
        base.close()
        # Les rayons sont indépendants, chacun sur sa copie : joués ensemble, l'essai prend le temps du plus long. Pas plus
        # de lancements que de cœurs : les touches partent à heures fixes, Mire doit avoir fini de s'ouvrir.
        with ThreadPoolExecutor(min(len(PARCOURS), os.cpu_count() or 1)) as groupe:
            echecs = [e for liste in groupe.map(lambda rayon: jouer(rayon, modele, dossier), PARCOURS) for e in liste]
    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Filtres à la télécommande : tout est conforme." if not echecs else f"Filtres à la télécommande : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
