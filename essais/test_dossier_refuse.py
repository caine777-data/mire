"""
Essai : un dossier de données où Mire ne peut pas écrire se dit tout de suite (audit 0.96.1, C1).

Mire prenait ce refus pour « déjà ouverte sur ce dossier », attendait trente secondes puis se fermait sans un mot. La vraie appli
est lancée, sans fenêtre visible, sur un dossier interdit, sur le même avec un verrou oublié, et sur un dossier impossible à
créer ; la boîte de message du système est remplacée par une ligne écrite. Les trois jouent en même temps.

Lancement : python test_dossier_refuse.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ["QT_QPA_PLATFORM"] = "offscreen"

# Lancement compris, sur une machine chargée ; très en dessous des trente secondes d'attente de l'autre Mire.
MESSAGE_MAX_S = 12
MARQUE = "MESSAGE "
TOUT_LE_MONDE = "*S-1-1-0"
# Écrire, ajouter, effacer ; lire reste permis, comme dans un dossier protégé ordinaire.
DROITS_REFUSES = f"{TOUT_LE_MONDE}:(OI)(CI)(WD,AD,DE,DC)"
echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def jouer_dans_mire() -> None:
    """La vraie appli, dont la boîte de message s'écrit au lieu d'attendre un clic."""
    def dire(message: str) -> None:
        print(MARQUE + message, flush=True)

    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.MessageBoxW = lambda _fenetre, message, _titre, _genre: dire(message)
    else:
        subprocess.run = lambda boite, **_options: dire(" ".join(boite))
    sys.argv = ["lancer.py"]
    runpy.run_path(str(RACINE / "appli" / "lancer.py"), run_name="__main__")


def interdire(dossier: Path) -> None:
    if sys.platform == "win32":
        subprocess.run(["icacls", str(dossier), "/deny", DROITS_REFUSES], check=True, capture_output=True)
    else:
        dossier.chmod(0o555)


def permettre(dossier: Path) -> None:
    if sys.platform == "win32":
        subprocess.run(["icacls", str(dossier), "/remove:d", TOUT_LE_MONDE], check=True, capture_output=True)
    else:
        dossier.chmod(0o755)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    racine = Path(tempfile.mkdtemp(prefix="mire_refus_"))
    interdit, verrou_oublie = racine / "interdit", racine / "verrou oublié"
    for dossier in (interdit, verrou_oublie):
        dossier.mkdir()
    # Le verrou d'une Mire arrêtée brutalement : ce numéro de programme n'existe pas.
    (verrou_oublie / "mire.verrou").write_text("999999\nlancer\nposte\n", encoding="utf-8")
    (racine / "un fichier").write_text("x", encoding="utf-8")
    cas = {"dossier interdit en écriture": interdit, "le même, avec un verrou oublié": verrou_oublie, "dossier impossible à créer": racine / "un fichier" / "Mire"}
    for dossier in (interdit, verrou_oublie):
        interdire(dossier)
    try:
        debut = time.monotonic()
        mires = {nom: subprocess.Popen([sys.executable, __file__, "--dans-mire"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                       errors="replace", env={**os.environ, "MIRE_DONNEES": str(dossier), "MIRE_OUVERTURE": "aucune", "PYTHONIOENCODING": "utf-8"})
                 for nom, dossier in cas.items()}
        for nom, mire in mires.items():
            try:
                sortie = mire.communicate(timeout=max(1.0, MESSAGE_MAX_S - (time.monotonic() - debut)))[0]
                duree = f"{time.monotonic() - debut:.1f} s"
            except subprocess.TimeoutExpired:
                mire.kill()
                sortie, duree = mire.communicate()[0], "toujours muette"
            messages = [ligne for ligne in sortie.splitlines() if ligne.startswith(MARQUE)]
            controler(f"{nom} : dit en moins de {MESSAGE_MAX_S} s ({duree})", len(messages) == 1 and mire.returncode == 1)
            controler(f"... en nommant le dossier : {messages}", bool(messages) and str(cas[nom]) in messages[0])
            if not messages:
                print("\n".join("      " + ligne for ligne in sortie.splitlines()[-6:]))
    finally:
        for dossier in (interdit, verrou_oublie):
            permettre(dossier)
    shutil.rmtree(racine, ignore_errors=True)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--dans-mire"]:
        jouer_dans_mire()
    else:
        sys.exit(main())
