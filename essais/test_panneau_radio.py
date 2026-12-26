"""
Essai de la télécommande dans le panneau « Ajouter une radio » (PanneauRadio.qml), dans la vraie appli.

Mire est lancée sans fenêtre visible sur une petite base factice ; les touches sont rejouées par rejouer_touches.py,
qui dit après chacune où est le focus. L'annuaire est remplacé par vingt stations fabriquées : rien ne part en ligne.
En Canapé, les flèches doivent atteindre chaque élément sans sortir du panneau, la liste défiler, Retour fermer et le
focus revenir à la tuile « Ajouter une radio ». Avant, aucune flèche ne quittait le champ, et Retour envoyait le focus
dans la colonne en laissant le panneau ouvert. En Bureau, Tab et Échap gardent leur effet et les flèches n'en ont pas.

Lancement : python test_panneau_radio.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).parent
FACTEUR_BASE = "0.01"
DELAI_MAX_S = 150
DEPART_MS = 5000            # l'appli s'ouvre, la grille des chaînes se remplit
PAS_MS = 450                # entre deux touches, au moins : rejouer_touches attend d'avoir lu le focus de la précédente
VARIABLE_FILS = "ESSAI_PANNEAU_RADIO_FILS"      # posée : ce processus est Mire
STATIONS = 20
HAUTEUR_VISIBLE = 840       # fenêtre de 900 px moins la hauteur d'un bouton « Ajouter » en Canapé : au-delà, il est coupé

TUILE, CHAMP, CHERCHER, FERMER = "TuileRadio", "TextField", 'Bouton "Chercher"', 'Bouton "Fermer"'
PANNEAU, COLONNE = "PanneauRadio", '"Chaînes" < QQuickColumn < QQuickItem < QQuickFlickable < Rail'
SCENE = "QQuickItem < QQuickContentItem < QQuickControl < QQuickRootItem"      # la fin de tous les autres : à comparer en entier
# De la colonne à la tuile « Ajouter une radio » : la grille, la rangée du Guide, les boutons du programme, la tuile.
JUSQU_A_LA_TUILE = [("Right", ""), ("Up", ""), ("Up", ""), ("Up", TUILE)]
RECHERCHE = [("F", CHAMP), ("I", CHAMP), ("P", f'{CHAMP} "fip"'), ("Return", f'{CHAMP} "fip"')]
ADRESSE = [(touche, CHAMP) for touche in ("H", "T", "T", "P", "Colon", "Slash", "Slash", "A", "Period", "F", "R")]


def station(rang: int) -> str:
    return f'Bouton "Ajouter" < QQuickRectangle "Station {rang:02d}"'


# Pour chaque parcours : le mode Canapé, puis les touches et ce qui doit se lire dans la description du focus après chacune.
PARCOURS = {
    "liste entière": (True, [
        *JUSQU_A_LA_TUILE,
        ("Return", CHAMP),                              # à l'ouverture, un élément du panneau a le focus
        ("Right", CHERCHER), ("Right", FERMER), ("Right", FERMER), ("Up", FERMER), ("Left", CHERCHER), ("Left", CHAMP),
        ("Left", CHAMP), ("Down", CHAMP),               # rien en dessous tant qu'on n'a pas cherché
        *RECHERCHE,
        *[("Down", station(rang)) for rang in range(1, STATIONS + 1)],
        ("Down", station(STATIONS)),                    # dernière station : le focus ne s'échappe pas
        ("Return", station(STATIONS)),                  # ajoutée : le focus reste sur son bouton
        *[("Up", station(rang)) for rang in range(STATIONS - 1, 0, -1)],
        ("Up", FERMER),
        ("Return", TUILE),
    ]),
    "retour": (True, [
        *JUSQU_A_LA_TUILE,
        ("Return", CHAMP),
        ("Backspace", TUILE),                           # champ vide : Retour n'a rien à effacer, il ferme
        ("Return", CHAMP), ("Escape", TUILE),
        ("Return", CHAMP), *RECHERCHE,
        ("Backspace", f'{CHAMP} "fi"'),                 # champ rempli : il efface une lettre
        ("Down", station(1)), ("Backspace", TUILE),
        ("Backspace", COLONNE),                         # le panneau est bien fermé : Retour remonte de nouveau d'un cran
    ]),
    "adresse collée": (True, [
        *JUSQU_A_LA_TUILE,
        ("Return", CHAMP), *ADRESSE,
        ("Down", f"{CHAMP} < QQuickColumn"),            # le second champ, « Le nom à donner à cette radio »
        ("Down", f"{CHAMP} < QQuickColumn"),
        ("Up", f'{CHAMP} "http://a.fr"'), ("Right", 'Bouton "Ajouter"'),
        ("Backspace", TUILE),
    ]),
    # Pendant une radio, Bas depuis le bas d'une page ouvre l'écran « En écoute » : pas depuis le panneau. Le flux n'est
    # pas joué (sans fenêtre visible, mpv n'ouvre rien), mais la barre du bas est là : dans la page Playlists, à la fin, Bas l'ouvre.
    "radio en cours": (True, [
        *JUSQU_A_LA_TUILE,
        ("Return", CHAMP), *RECHERCHE, ("Down", station(1)), ("Return", station(1)), ("Backspace", TUILE),
        ("Left", f'{TUILE} "Station 01"'), ("Return", f'{TUILE} "Station 01"'), ("Right", TUILE),
        ("Return", CHAMP), ("Down", CHAMP), ("Right", CHERCHER), ("Down", CHERCHER), ("Backspace", TUILE),
        ("Backspace", COLONNE), ("Up", "Rail"), ("Up", "Rail"), ("Return", ""), ("Right", "PagePlaylists"),
        *[("Down", "")] * 4, ("Down", "< EnEcoute"),
    ]),
    "bureau": (False, [
        *[("Tab", "")] * 13, ("Tab", TUILE),
        ("Return", CHAMP), ("Down", CHAMP), ("Right", CHAMP), ("Backspace", CHAMP),
        ("Tab", CHERCHER), ("Down", CHERCHER), ("Backspace", CHERCHER), ("Tab", FERMER),
        ("Escape", SCENE),            # fermé ; en Bureau, les touches reviennent au fond de la fenêtre
    ]),
}


# --- Dans le processus de Mire : un annuaire fabriqué, puis le rejeu des touches ---

def rejouer_avec_annuaire() -> None:
    sys.path.insert(0, str(ICI.parent / "appli"))
    from mire import radios

    fabriquees = [{"nom": f"Station {rang:02d}", "adresse": f"http://essai.invalid/{rang}",
                   "precision": "France · MP3 · 128 kb/s", "genre": "Jazz"} for rang in range(1, STATIONS + 1)]
    radios.chercher = lambda texte: fabriquees
    runpy.run_path(str(ICI / "rejouer_touches.py"), run_name="__main__")


# --- Dans l'essai : lancer Mire et juger ---

def environnement(**variables: str) -> dict[str, str]:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_FORCE_STDERR_LOGGING="1", PYTHONIOENCODING="utf-8", **variables)
    env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    return env


def jouer(nom: str, modele: Path, dossier: Path) -> list[str]:
    """Rejoue un parcours sur sa propre copie de la base ; rend les contrôles en échec."""
    canape, etapes = PARCOURS[nom]
    donnees = dossier / nom
    shutil.copytree(modele, donnees)
    reglages = json.loads((donnees / "reglages.json").read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if canape else "non", "depart": "fait"})
    (donnees / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
    gestes = [f"{DEPART_MS + i * PAS_MS}:touche:{touche}" for i, (touche, _) in enumerate(etapes)]
    gestes.append(f"{DEPART_MS + len(etapes) * PAS_MS}:quitter:")
    resultat = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S,
                              env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_VUE="chaines", MIRE_HEURE="21:07",
                                                MIRE_JOUR="2026-12-14", MIRE_GESTES=";".join(gestes), **{VARIABLE_FILS: "1"}))
    focus = re.findall(r"focus : (.*)", resultat.stdout)
    if len(focus) != len(etapes):
        return [f"{nom} : {len(focus)} touches rejouées sur {len(etapes)}\n{resultat.stderr[-800:]}"]
    echecs = [f"{nom}, touche {i + 1} ({touche}) : attendu {attendu}, focus sur {vu}"
              for i, ((touche, attendu), vu) in enumerate(zip(etapes, focus)) if (vu != SCENE if attendu == SCENE else attendu not in vu)]
    # La liste suit le focus : aucun bouton « Ajouter » tenu ne se trouve sous le bas de la fenêtre.
    hauteurs = [int(y) for y in re.findall(r'focus : Bouton "Ajouter" < QQuickRectangle "Station.*\n\s*place : -?\d+,(-?\d+)', resultat.stdout)]
    if hauteurs and not 0 < min(hauteurs) <= max(hauteurs) <= HAUTEUR_VISIBLE:
        echecs.append(f"{nom} : un bouton tenu est hors de l'écran (de {min(hauteurs)} à {max(hauteurs)} px)")
    if re.search(r"ReferenceError|TypeError|is not a function", resultat.stderr):
        echecs.append(f"{nom} : erreur QML\n{resultat.stderr[-800:]}")
    return echecs


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE],
                       check=True, capture_output=True, timeout=DELAI_MAX_S, env=environnement())
        modele = dossier / "base" / "donnees"
        # Comme test_filtres_telecommande : joués ensemble, pas plus de lancements que de cœurs.
        with ThreadPoolExecutor(min(len(PARCOURS), os.cpu_count() or 1)) as groupe:
            echecs = [e for liste in groupe.map(lambda parcours: jouer(parcours, modele, dossier), PARCOURS) for e in liste]
    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Panneau des radios à la télécommande : " + ("tout est conforme." if not echecs else f"{len(echecs)} échec(s)."))
    return 1 if echecs else 0


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        rejouer_avec_annuaire()
    else:
        sys.exit(main())
