"""
Mire serveur : la bibliothèque servie sur le réseau local, sans fenêtre ni lecteur.

Pour un NAS (conteneur Docker, voir le dossier serveur/) ou un poste qui reste allumé. Il tient
son propre index (dossiers, vignettes, fiches, positions), le sert aux téléphones et tablettes par
la page de la télécommande (onglet « Bibliothèque »), et échange ses positions de lecture avec les
postes Mire par le dossier de synchronisation, comme n'importe quel poste.

Lancement :
    python serveur.py --donnees DOSSIER --dossier "Films=/medias/films" --dossier "Séries=/medias/series"
                      [--synchro DOSSIER] [--hote 0.0.0.0]

Ce qu'il ne fait pas : lire lui-même (pas de sortie image ni son), convertir un fichier que le
navigateur ne connaît pas. L'adresse et le code à donner au téléphone s'affichent dans la console.
"""

import argparse
import locale
import os
import signal
import sys
from datetime import datetime
from pathlib import Path

DOSSIER = Path(__file__).parent
# Depuis les sources sous Windows, libmpv est dans le dossier du banc d'essai ; ailleurs (Linux, conteneur),
# c'est celle du système. python-mpv la cherche au moment de l'import (la bibliothèque s'en sert pour les vignettes).
DOSSIER_LIBMPV = DOSSIER.parent / "banc_qml" / "libmpv"
if DOSSIER_LIBMPV.is_dir():
    os.environ["PATH"] = str(DOSSIER_LIBMPV) + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QTimer, QUrl  # noqa: E402  (après la modification du PATH)

from mire import langue  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.categories import RAYONS_DE_FICHIERS  # noqa: E402
from mire.chaines import Chaines  # noqa: E402
from mire.fiches import Fiches  # noqa: E402
from mire.partage import Partage  # noqa: E402
from mire.reglages import Reglages  # noqa: E402
from mire.synchro import Synchro  # noqa: E402
from mire.telecommande import Telecommande, chaines_pour_telephone, resultats_pour_telephone  # noqa: E402
from mire.version import VERSION  # noqa: E402

INTERVALLE_RELECTURE_MS = 6 * 3600 * 1000     # les dossiers sont relus quatre fois par jour : un serveur ne redémarre pas souvent
INTERVALLE_SYNCHRO_MS = 15 * 60 * 1000        # un poste dépose son état en s'ouvrant et en se fermant ; le serveur, lui, ne se ferme pas
INTERVALLE_SIGNAUX_MS = 500                   # Python ne voit Ctrl+C que lorsqu'il a la main : on la lui rend deux fois par seconde


def lire_arguments() -> argparse.Namespace:
    lecteur = argparse.ArgumentParser(description=f"Mire serveur {VERSION} : la bibliothèque servie sur le réseau local.")
    lecteur.add_argument("--donnees", required=True, type=Path, help="dossier où le serveur range sa base, ses vignettes et ses réglages")
    lecteur.add_argument("--dossier", action="append", default=[], metavar="RAYON=CHEMIN",
                         help=f"un dossier à servir et son rayon ({', '.join(RAYONS_DE_FICHIERS)}) ; à répéter")
    lecteur.add_argument("--synchro", default="", help="dossier de synchronisation partagé avec les postes Mire (facultatif)")
    lecteur.add_argument("--hote", default="", help="adresse d'écoute (0.0.0.0 dans un conteneur) ; par défaut, celle de ce poste sur le réseau local")
    return lecteur.parse_args()


def dossiers_demandes(arguments: list[str]) -> list[tuple[str, str]]:
    """Les couples (rayon, chemin) de la ligne de commande. Arrête tout sur une demande mal écrite."""
    dossiers = []
    for argument in arguments:
        rayon, separateur, chemin = argument.partition("=")
        if not separateur or rayon not in RAYONS_DE_FICHIERS or not chemin:
            sys.exit(f"--dossier attend RAYON=CHEMIN, avec un rayon parmi : {', '.join(RAYONS_DE_FICHIERS)}. Reçu : {argument!r}")
        if not Path(chemin).is_dir():
            sys.exit(f"Dossier introuvable : {chemin}")
        dossiers.append((rayon, chemin))
    return dossiers


def main() -> int:
    arguments = lire_arguments()
    dossiers = dossiers_demandes(arguments.dossier)
    arguments.donnees.mkdir(parents=True, exist_ok=True)

    application = QCoreApplication(sys.argv)
    # Sous macOS et Linux, Qt règle le programme sur la langue du système ; mpv refuse alors de démarrer
    # (il lit ses nombres avec un point, pas une virgule). On lui rend l'écriture « C » des nombres.
    locale.setlocale(locale.LC_NUMERIC, "C")
    # Avant la bibliothèque : ses vues SQL écrivent des textes affichés.
    langue.charger(application, os.environ.get("MIRE_LANGUE") or
                   str(Reglages(arguments.donnees / "reglages.json", lambda _chemin: "").valeur("langue")))
    bibliotheque = Bibliotheque(arguments.donnees)
    reglages = Reglages(arguments.donnees / "reglages.json", lambda chemin: bibliotheque.infos(chemin).get("rayon", ""))
    bibliotheque.fichiersDeplaces.connect(reglages.suivre_deplacements)
    # Un serveur n'a pas de page Réglages : ce qui fait sa raison d'être est allumé d'office.
    for cle, valeur in (("telecommande", "oui"), ("partage", "oui"), ("synchro_dossier", arguments.synchro)):
        if reglages.valeur(cle) != valeur:
            reglages.regler(cle, valeur)
    bibliotheque.part_vu = float(reglages.valeur("part_vu"))
    # Pas d'écoute des génériques ici : elle sert au bouton « Passer le générique » du lecteur des postes.
    bibliotheque.ecoute_active = False

    connus = {d["chemin"] for d in bibliotheque.dossiers()}
    for rayon, chemin in dossiers:
        if chemin not in connus:
            bibliotheque.ajouterDossier(QUrl.fromLocalFile(chemin), rayon)

    fiches = Fiches(bibliotheque, reglages, arguments.donnees)     # noqa: F841  (travaille seul, en tâche de fond)
    chaines = Chaines(bibliotheque, datetime.now)
    synchro = Synchro(bibliotheque, reglages, arguments.donnees)
    telecommande = Telecommande(arguments.donnees, DOSSIER / "mire", reglages, hote=arguments.hote)
    partage = Partage(bibliotheque.base, bibliotheque.noterPosition, lambda: True, bibliotheque.albums_en_memoire)
    for changement in (bibliotheque.profilsChanged, bibliotheque.restauree):
        changement.connect(partage.oublier)
    telecommande.fournisseurs = {"chaines": lambda _texte: {"chaines": chaines_pour_telephone(chaines)},
                                 "recherche": lambda texte: {"resultats": resultats_pour_telephone(bibliotheque, texte)},
                                 # Pas de lecteur ici, donc pas de file « À suivre ».
                                 "suite": lambda _texte: {"suite": []}}
    telecommande.fournisseurs.update(partage.fournisseurs())
    if not telecommande.actif:
        print(f"Le serveur n'a pas pu démarrer : {telecommande.erreur}", file=sys.stderr)
        return 1

    def annoncer() -> None:
        # Le code change après chaque appareil relié : on le redit, c'est le seul endroit où le lire.
        print(f"Mire serveur {VERSION} · adresse : {telecommande.adresse} · code pour relier un appareil : {telecommande.code}", flush=True)

    telecommande.change.connect(annoncer)
    annoncer()

    relecture = QTimer(interval=INTERVALLE_RELECTURE_MS)
    relecture.timeout.connect(bibliotheque.relireDossiers)
    relecture.start()
    echange = QTimer(interval=INTERVALLE_SYNCHRO_MS)
    echange.timeout.connect(synchro.synchroniser)
    echange.start()

    # Arrêt par Ctrl+C ou par « docker stop » : on ferme proprement, la base d'abord déposée pour les postes.
    signal.signal(signal.SIGINT, lambda *_: application.quit())
    signal.signal(signal.SIGTERM, lambda *_: application.quit())
    reveil = QTimer(interval=INTERVALLE_SIGNAUX_MS)
    reveil.timeout.connect(lambda: None)
    reveil.start()

    code = application.exec()
    telecommande.fermer()
    synchro.fermer()
    bibliotheque.fermer()
    return code


if __name__ == "__main__":
    sys.exit(main())
