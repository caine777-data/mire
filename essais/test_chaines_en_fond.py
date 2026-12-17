"""
Essai de la composition des chaînes en fond (audit de rapidité 0.65, B4).

Sur une grande bibliothèque, l'accueil ne compose plus les chaînes sur le fil d'interface : antennePrete() rend
faux, un fil compose par sa propre connexion en lecture seule, puis le service annonce « change ». On vérifie que
le résultat est le même qu'une composition faite sur place, qu'un résultat devenu périmé (la bibliothèque a changé
pendant la composition) ne devient pas la grille du jour, qu'une grille d'un autre profil ne se montre jamais, qu'un
échec du fil ne boucle pas, et que tout ce qui a besoin de la grille tout de suite (page Chaînes, lecture)
la compose sans attendre le fil.
Le seuil de « grande bibliothèque » est abaissé à zéro pour l'essai : trente films suffisent.
Lancement : python essais/test_chaines_en_fond.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import sqlite3
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
sys.path.insert(0, str(RACINE / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import chaines  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

LUNDI_21H = datetime(2026, 12, 14, 21, 0)
FILMS = 30
DUREE_FILM_S = 5400         # 1 h 30 : assez long pour Ciné du soir
ATTENTE_MAX_S = 20          # le fil compose trente films en quelques millisecondes ; large marge pour un poste chargé

echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok    " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def attendre(condition, appli: QCoreApplication) -> bool:
    """Sert la boucle d'événements jusqu'à ce que la condition tienne (résultat du fil reçu), au plus ATTENTE_MAX_S."""
    fin = time.monotonic() + ATTENTE_MAX_S
    while time.monotonic() < fin:
        appli.processEvents()
        if condition():
            return True
        time.sleep(0.02)
    return False


def ranger_films(base) -> None:
    base.execute("INSERT INTO dossiers (chemin, rayon) VALUES ('F:\\', 'Films')")
    for numero in range(FILMS):
        base.execute(
            "INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde) VALUES (?, ?, '', 'Films', 'video', ?, 1, 1)",
            (f"F:\\Film {numero:02d}.mkv", f"Film {numero:02d}", DUREE_FILM_S))
    base.commit()


def main() -> int:
    appli = QCoreApplication.instance() or QCoreApplication(sys.argv)
    chaines.TITRES_COMPOSITION_EN_FOND = 0
    with tempfile.TemporaryDirectory() as dossier:
        # Un nom de session Windows peut porter ces signes : l'adresse « file: » d'avant les interprétait.
        donnees = Path(dossier) / "Films #1 50%41"
        donnees.mkdir()
        biblio = Bibliotheque(donnees)
        ranger_films(biblio.base)
        service = chaines.Chaines(biblio, lambda: LUNDI_21H)
        annonces = []
        service.change.connect(lambda: annonces.append(1))

        print("Accueil : composition en fond")
        controler("au premier appel, l'antenne n'est pas prête (le fil compose)", not service.antennePrete())
        controler("pendant ce temps, l'accueil n'a rien à montrer", service.enCeMoment() == [] and service.rendezVous() == {})
        controler("le résultat du fil arrive et l'annonce", attendre(lambda: annonces, appli))
        controler("l'antenne est prête", service.antennePrete())
        en_fond = [(t["numero"], t["chemin"]) for t in service.enCeMoment()]
        sur_place = chaines.Chaines(biblio, lambda: LUNDI_21H)
        attendu = [(t["numero"], t["chemin"]) for t in sur_place._a_l_antenne(chaines.TUILES_EN_CE_MOMENT_MAX)]
        controler(f"même programme qu'une composition sur place ({len(attendu)} chaînes)", en_fond == attendu and len(attendu) > 0)

        print("Résultat périmé")
        jour = LUNDI_21H.date()
        service._oublier()
        controler("après un changement, l'accueil garde la grille précédente", service.antennePrete() and len(service.enCeMoment()) > 0)
        controler("pendant que la suivante se compose", service._en_fond == jour and jour not in service._composees)
        service._oublier()      # la bibliothèque change encore pendant la composition
        annonces.clear()
        controler("le résultat périmé arrive et l'annonce", attendre(lambda: annonces, appli))
        controler("il ne devient pas la grille du jour", jour not in service._composees)
        service.antennePrete()
        controler("la composition suivante, elle, le devient", attendre(lambda: jour in service._composees, appli))

        print("Changement de profil")
        service._oublier()
        service.antennePrete()      # un fil part avec les titres de l'ancien profil
        service._tout_oublier()
        controler("la grille de l'ancien profil ne se montre plus", not service.antennePrete() and service.enCeMoment() == [])
        attendre(lambda: service._en_fond is None, appli)
        controler("ni celle que le fil composait encore pour lui", service._derniere is None)
        service.antennePrete()
        controler("celle du nouveau profil arrive", attendre(lambda: jour in service._composees, appli))

        print("Échec du fil")
        lire = chaines._lire_medias
        fils = []

        def lecture_impossible(base):
            # Seul le fil échoue : sur le fil d'interface, la base se lit.
            if threading.current_thread() is threading.main_thread():
                return lire(base)
            fils.append(1)
            raise sqlite3.OperationalError("database is locked")

        chaines._lire_medias = lecture_impossible
        service.change.connect(service.antennePrete)        # ce que fait l'accueil à chaque annonce
        service._tout_oublier()
        controler("l'antenne finit par être prête", attendre(lambda: jour in service._composees, appli))
        controler("après une seule tentative en fond", len(fils) == 1)
        chaines._lire_medias = lire

        print("Composition sur place pendant l'attente")
        service.change.disconnect(service.antennePrete)
        service._tout_oublier()
        service.antennePrete()
        annonces.clear()
        service.du_jour(jour)
        controler("l'accueil en est prévenu", attendre(lambda: annonces, appli))
        attendre(lambda: service._en_fond is None, appli)

        print("Ce qui n'attend pas")
        service._tout_oublier()
        controler("la page Chaînes compose sur place, sans attendre le fil", len(service.antenne(20 * 60, 120)) > 0)
        controler("l'accueil voit alors l'antenne prête", service.antennePrete())
        biblio.fermer()

    print("tout est conforme" if not echecs else f"{len(echecs)} échec(s)")
    sys.stdout.flush()
    # Comme les autres essais qui ouvrent la bibliothèque : ses fils de fond ne doivent pas survivre au dossier effacé.
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
