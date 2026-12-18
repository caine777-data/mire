"""
Essai du préchargement des morceaux (Bibliotheque.precharger_morceaux_apres, décision de Cédric du 2026-12-18).

Sur une petite base fabriquée par banc_fabriquer.py :
- la liste lue en fond est retenue et vaut celle que le fil d'interface aurait lue ;
- une écriture faite pendant la lecture la fait refuser (elle serait périmée) ;
- un oubli de la liste (profil changé, base restaurée) pendant la lecture la fait refuser aussi.

Lancement : python test_prechargement.py
"""

import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire.bibliotheque import Bibliotheque, lire_morceaux  # noqa: E402

FACTEUR = 0.02      # environ 1 600 morceaux : assez pour un vrai fil, assez peu pour un essai rapide

echecs: list[str] = []


def verifier(vrai: bool, nom: str) -> None:
    print(("ok    " if vrai else "ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def attendre_la_lecture(application: QCoreApplication, biblio: Bibliotheque) -> None:
    """Attend la fin du fil de préchargement, puis sert la boucle pour que son résultat soit reçu."""
    for fil in threading.enumerate():
        if fil.name == "préchargement des morceaux":
            fil.join(timeout=30)
    fin = time.monotonic() + 5
    while biblio._lecture_morceaux_en_cours and time.monotonic() < fin:
        application.processEvents()
        time.sleep(0.01)


def main() -> None:
    application = QCoreApplication(sys.argv)
    dossier = Path(tempfile.mkdtemp(prefix="mire_prechargement_"))
    subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier), "--facteur", str(FACTEUR)],
                   check=True, capture_output=True)
    biblio = Bibliotheque(dossier / "donnees")
    base = biblio.base

    # 1. Lecture en fond retenue, identique à la lecture directe, et servie sans relire.
    biblio._oublier_morceaux()
    biblio._precharger_morceaux()
    verifier(biblio._lecture_morceaux_en_cours, "le fil de préchargement est parti")
    attendre_la_lecture(application, biblio)
    verifier(biblio._morceaux_a_jour(), "la liste lue en fond est retenue")
    attendue = lire_morceaux(base)
    verifier(len(attendue) > 500 and biblio._morceaux() == attendue, f"même liste que la lecture directe ({len(attendue)} morceaux)")
    verifier(biblio._morceaux() is biblio._cache_morceaux[1], "le geste suivant ne relit pas la base")

    # 2. Une écriture pendant la lecture : la liste reçue est périmée, elle n'est pas retenue.
    biblio._oublier_morceaux()
    biblio._essais_prechargement = 0
    biblio._precharger_morceaux()
    chemin = base.execute("SELECT chemin FROM presents WHERE genre = 'audio' LIMIT 1").fetchone()[0]
    base.execute("UPDATE medias SET lectures = 777 WHERE chemin = ?", (chemin,))
    attendre_la_lecture(application, biblio)
    verifier(not biblio._morceaux_a_jour(), "écriture pendant la lecture : liste refusée")
    verifier(any(m["lectures"] == 777 for m in biblio._morceaux()), "le geste suivant relit la base à jour")

    # 3. La liste oubliée pendant la lecture (profil changé) : refusée aussi, même sans écriture.
    biblio._oublier_morceaux()
    biblio._essais_prechargement = 0
    biblio._precharger_morceaux()
    biblio._oublier_morceaux()
    attendre_la_lecture(application, biblio)
    verifier(not biblio._morceaux_a_jour(), "liste oubliée pendant la lecture : refusée")
    biblio.fermer()


if __name__ == "__main__":
    main()
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout est conforme.")
    sys.stdout.flush()
    # Comme l'appli : sortie sans attendre les fils de fond de la bibliothèque.
    os._exit(1 if echecs else 0)
