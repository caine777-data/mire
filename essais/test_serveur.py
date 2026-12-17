"""
Essai : le mode serveur (appli/serveur.py) démarre, sert la page du téléphone et refuse une demande mal écrite.

Aucun essai ne lançait ce fichier : deux erreurs l'empêchaient de démarrer depuis le 2026-12-13 sans que rien ne le
dise (un nom retiré de partage.py, et une variable de boucle qui masquait le module signal). Le serveur tourne ici
dans un processus à part, sur l'adresse de bouclage, avec un dossier de films vide : rien ne sort du poste.

Lancement : python test_serveur.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

SERVEUR = Path(__file__).parent.parent / "appli" / "serveur.py"
ATTENTE_MAX_S = 60
TENUE_S = 2             # le temps de voir tomber un serveur qui échouerait juste après avoir annoncé son adresse

echecs = 0


def verifier(quoi: str, vrai: bool, detail: str = "") -> None:
    global echecs
    print(f"  {'ok    ' if vrai else 'ÉCHEC '} {quoi}" + ("" if vrai else f"\n{detail}"))
    echecs += not vrai


def lancer(*arguments: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, str(SERVEUR), *arguments], env=os.environ | {"PYTHONIOENCODING": "utf-8"},
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        films = Path(dossier) / "films"
        films.mkdir()
        serveur = lancer("--donnees", str(Path(dossier) / "donnees"), "--dossier", f"Films={films}", "--hote", "127.0.0.1")
        lignes: queue.Queue[str] = queue.Queue()
        # Lu dans un fil : une lecture directe attendrait sans fin un serveur muet.
        threading.Thread(target=lambda: [lignes.put(ligne) for ligne in serveur.stdout], daemon=True).start()
        recu, adresse = [], None
        fin = time.monotonic() + ATTENTE_MAX_S
        try:
            while adresse is None and time.monotonic() < fin and (serveur.poll() is None or not lignes.empty()):
                try:
                    recu.append(lignes.get(timeout=0.2))
                except queue.Empty:
                    continue
                adresse = re.search(r"adresse : (http\S+)", recu[-1])
            verifier("le serveur annonce son adresse et son code", adresse is not None, "".join(recu))
            time.sleep(TENUE_S)
            while not lignes.empty():
                recu.append(lignes.get())
            verifier("il reste en marche", serveur.poll() is None, "".join(recu))
            if adresse is not None and serveur.poll() is None:
                with urllib.request.urlopen(adresse[1], timeout=10) as reponse:
                    verifier("il sert la page du téléphone", reponse.status == 200 and b"<html" in reponse.read().lower())
        finally:
            serveur.kill()
            serveur.wait()

        refus = lancer("--donnees", str(Path(dossier) / "donnees2"), "--dossier", f"Inconnu={films}")
        dit, _ = refus.communicate(timeout=ATTENTE_MAX_S)
        verifier("un rayon inconnu est refusé en le disant", refus.returncode != 0 and "Vidéos perso" in dit, dit)
    print("Tout passe." if not echecs else f"{echecs} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
