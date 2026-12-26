"""
Essai : une bibliothèque abîmée ne ferme plus Mire sans un mot (appli/mire/secours.py).

Les règles d'abord, sans fenêtre : ce qui compte comme abîmé, la sauvegarde choisie, l'ancien fichier jamais perdu.
Puis Mire est lancée pour de vrai, sans fenêtre visible, sur une base factice abîmée exprès : reprise de la sauvegarde à la
souris pendant l'animation d'ouverture, départ à vide et « Quitter » à la télécommande, croix de la fenêtre.

Lancement : python test_bibliotheque_abimee.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from test_debordements import DELAI_MAX_S, FACTEUR_BASE, ICI, LANCEUR, environnement

VARIABLE_FILS = "ESSAI_BIBLIOTHEQUE_ABIMEE"
MARQUE = "ABIMEE "
ECRAN_POSE_MS = 900             # l'écran est mis en page et tient le clavier
INTERFACE_POSEE_MS = 6500       # l'animation d'ouverture est finie, le message encore à l'écran
FIN_DE_L_ESSAI_MS = 45000       # Mire n'attend pas une réponse que l'essai n'a pas su donner
OCTETS_GARDES = 60000
HIER, AVANT_HIER = date.today() - timedelta(1), date.today() - timedelta(2)


# --- Dans Mire ---

def dans_mire(geste: str) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QPointF, Qt, QTimer
    from PySide6.QtTest import QTest

    from mire import essais_gestes, secours

    vus: dict = {"textes": []}

    def descendants(element):
        for enfant in element.childItems():
            yield enfant
            yield from descendants(enfant)

    def repondre(fenetre) -> None:
        visibles = [e for e in descendants(fenetre.contentItem()) if e.isVisible()]
        vus["textes"] = [t for e in visibles if isinstance(t := e.property("text"), str) and t]
        if geste == "souris":
            bouton = next(e for e in visibles if str(e.property("texte") or "").startswith("Reprendre la sauvegarde"))
            centre = bouton.mapToItem(None, QPointF(bouton.width() / 2, bouton.height() / 2)).toPoint()
            QTest.mouseClick(fenetre, Qt.LeftButton, Qt.NoModifier, centre)
        elif geste == "entree":
            QTest.keyClick(fenetre, Qt.Key_Escape)      # ne doit rien faire
            QTest.keyClick(fenetre, Qt.Key_Return)
        elif geste == "quitter":
            print(MARQUE + json.dumps(vus), flush=True)
            QTest.keyClick(fenetre, Qt.Key_Right)
            QTest.keyClick(fenetre, Qt.Key_Right)
            QTest.keyClick(fenetre, Qt.Key_Return)
        else:
            print(MARQUE + json.dumps(vus), flush=True)
            fenetre.close()

    vraie_demande = secours.demander

    def demander(moteur, fenetre, *reste) -> str:
        vus["demandes"] = vus.get("demandes", 0) + 1
        QTimer.singleShot(FIN_DE_L_ESSAI_MS, lambda: os._exit(9))
        QTimer.singleShot(ECRAN_POSE_MS, lambda: repondre(fenetre))
        return vraie_demande(moteur, fenetre, *reste)

    def constater(fenetre) -> None:
        vus["message"] = fenetre.property("messageAlerte")
        print(MARQUE + json.dumps(vus), flush=True)
        fenetre.close()

    secours.demander = demander
    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(INTERFACE_POSEE_MS, lambda: constater(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


# --- Les lancements ---

def nombre_de_titres(base: Path) -> int:
    connexion = sqlite3.connect(base)
    try:
        return connexion.execute("SELECT count(*) FROM medias").fetchone()[0]
    finally:
        connexion.close()


def abimer(fichier: Path, entete: bool = False) -> bytes:
    """Coupe le fichier (SQLite le dit abîmé) ou écrase son début (SQLite n'y voit plus une base). Rend ce qu'il en reste."""
    reste = b"\0" * 100 + fichier.read_bytes()[100:] if entete else fichier.read_bytes()[:OCTETS_GARDES]
    fichier.write_bytes(reste)
    return reste


def lancer(base: Path, geste: str, mode: str, ouverture: str, avec_sauvegardes: bool, entete: bool = False) -> dict:
    donnees = base.parent / geste
    shutil.copytree(base, donnees)
    sauvegardes = donnees / "sauvegardes"
    shutil.rmtree(sauvegardes, ignore_errors=True)
    sauvegardes.mkdir()
    if avec_sauvegardes:
        for jour in (HIER, AVANT_HIER):
            shutil.copyfile(donnees / "mire.sqlite", sauvegardes / f"mire-{jour:%Y-%m-%d}.sqlite")
        abimer(sauvegardes / f"mire-{HIER:%Y-%m-%d}.sqlite")
    reste = abimer(donnees / "mire.sqlite", entete)
    fichier = donnees / "reglages.json"
    reglages = json.loads(fichier.read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if mode == "canape" else "non", "depart": "fait", "fiches_en_ligne": False, "decouvrir": "fait"})
    fichier.write_text(json.dumps(reglages), encoding="utf-8")
    fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                          env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE=ouverture, MIRE_LANGUE="fr", **{VARIABLE_FILS: geste}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), MARQUE + '{"textes": []}')
    return {**json.loads(ligne[len(MARQUE):]), "code": fini.returncode, "erreurs": fini.stderr, "donnees": donnees, "reste": reste,
            "de_cote": sorted(sauvegardes.glob("bibliotheque-abimee-*.sqlite"))}


def controler_les_lancements(base: Path) -> dict[str, bool]:
    titres = nombre_de_titres(base / "mire.sqlite")
    cas = {"souris": ("bureau", "complete", True), "entree": ("canape", "aucune", False, True), "quitter": ("canape", "aucune", True), "croix": ("bureau", "aucune", True)}
    with ThreadPoolExecutor(2) as groupe:       # deux à la fois : la machine sert aussi à d'autres
        souris, entree, quitter, croix = groupe.map(lambda c: lancer(base, c[0], *c[1]), cas.items())
    for vu in (souris, entree, quitter, croix):
        plaintes = [p for p in vu["erreurs"].splitlines() if ".qml:" in p or "Traceback" in p]
        if plaintes or not vu["textes"]:
            print(vu["donnees"].name, vu["code"], vu["erreurs"][-1200:])
        vu["propre"] = bool(vu["textes"]) and not plaintes
    dit = " ".join(souris["textes"])
    vide = " ".join(entree["textes"])
    return {
        "l'écran dit que la bibliothèque est abîmée": "Votre bibliothèque est abîmée" in souris["textes"],
        "aucune plainte du QML ni de Python": all(vu["propre"] for vu in (souris, entree, quitter, croix)),
        "reprise à la souris, pendant l'ouverture : tous les titres reviennent": nombre_de_titres(souris["donnees"] / "mire.sqlite") == titres > 0,
        "la question n'est posée qu'une fois": souris.get("demandes") == entree.get("demandes") == 1,
        "l'ancien fichier est gardé, intact": [f.read_bytes() for f in souris["de_cote"]] == [souris["reste"]],
        "la sauvegarde reprise reste dans la liste": (souris["donnees"] / "sauvegardes" / f"mire-{AVANT_HIER:%Y-%m-%d}.sqlite").is_file(),
        "Mire dit ce qu'elle a repris": str(souris.get("message", "")).startswith("Sauvegarde du ") and "en bon état" in dit,
        "sans sauvegarde, elle n'en propose pas": "Il n'y a pas de sauvegarde en bon état" in vide and "Reprendre la sauvegarde" not in vide,
        "départ à vide à la télécommande, Retour sans effet": nombre_de_titres(entree["donnees"] / "mire.sqlite") == 0 and entree.get("message") == "",
        "l'ancien fichier est gardé là aussi": [f.read_bytes() for f in entree["de_cote"]] == [entree["reste"]],
        "« Quitter » ferme sans rien toucher": quitter["code"] == 0 and not quitter["de_cote"] and (quitter["donnees"] / "mire.sqlite").read_bytes() == quitter["reste"],
        "la croix de la fenêtre aussi": croix["code"] == 0 and not croix["de_cote"] and (croix["donnees"] / "mire.sqlite").read_bytes() == croix["reste"],
    }


# --- Les règles ---

def controler_les_regles(base: Path, dossier: Path) -> dict[str, bool]:
    sys.path.insert(0, str(LANCEUR.parent))
    from mire import secours

    def erreur_de(fichier: Path, demande: str) -> sqlite3.Error | None:
        connexion = sqlite3.connect(fichier, timeout=0)
        try:
            connexion.execute(demande).fetchall()
        except sqlite3.Error as erreur:
            return erreur
        finally:
            connexion.close()
        return None

    dossier.mkdir()
    fichier = dossier / "mire.sqlite"
    shutil.copyfile(base / "mire.sqlite", fichier)
    occupant = sqlite3.connect(fichier, isolation_level=None)
    occupant.execute("BEGIN EXCLUSIVE")
    verrouillee = erreur_de(fichier, "SELECT count(*) FROM medias")
    occupant.close()
    vus = {"une base verrouillée n'est pas abîmée": verrouillee is not None and not secours.est_abimee(verrouillee)}

    sauvegardes = dossier / "sauvegardes"
    sauvegardes.mkdir()
    for jour in (HIER, AVANT_HIER):
        shutil.copyfile(fichier, sauvegardes / f"mire-{jour:%Y-%m-%d}.sqlite")
    recente = sqlite3.connect(sauvegardes / f"mire-{HIER:%Y-%m-%d}.sqlite")
    recente.execute("PRAGMA user_version = 9999")
    recente.close()
    vus["une sauvegarde d'une version plus récente n'est pas proposée"] = (secours.derniere_bonne(dossier) or {}).get("jour") == AVANT_HIER

    contenu = abimer(fichier)
    (dossier / "mire.sqlite-journal").write_bytes(b"journal")
    try:
        secours.remplacer(dossier, dossier / "absente.sqlite")
        refuse = False
    except OSError:
        refuse = True
    vus["une reprise impossible ne déplace rien"] = refuse and fichier.read_bytes() == contenu
    premiere = secours.remplacer(dossier, None)
    vus["ce que SQLite range à côté suit l'ancien fichier"] = premiere.with_name(premiere.name + "-journal").is_file() and not (dossier / "mire.sqlite-journal").exists()
    fichier.write_bytes(b"autre")
    seconde = secours.remplacer(dossier, None)
    vus["deux fois le même jour, le premier fichier n'est pas écrasé"] = premiere.read_bytes() == contenu and seconde.read_bytes() == b"autre"
    return vus


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), nom, "--facteur", FACTEUR_BASE], check=True, capture_output=True,
                       timeout=DELAI_MAX_S, env=environnement())
        base = Path(nom) / "donnees"
        vus = {**controler_les_regles(base, Path(nom) / "regles"), **controler_les_lancements(base)}
    for quoi, juste in vus.items():
        print(f"  {'ok    ' if juste else 'ÉCHEC '} {quoi}")
    print(f"{sum(vus.values())} contrôles réussis sur {len(vus)}.")
    return 0 if all(vus.values()) else 1


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        dans_mire(os.environ[VARIABLE_FILS])
    else:
        sys.exit(main())
