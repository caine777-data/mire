"""
Essai de la synchronisation : deux « postes » (deux dossiers de données) voient les
mêmes films sous des chemins différents et échangent par un dossier partagé.

Lancement : python test_synchro.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.reglages import Reglages  # noqa: E402
from mire.synchro import Synchro, cle_portable, integrer, sources_suivies  # noqa: E402
from petite_video import petite_video  # noqa: E402

ECHANTILLON = petite_video(Path(tempfile.mkdtemp(prefix="mire_video_")) / "essai.mkv")
FILMS = ["Alien (1979).mkv", "Amélie/Le Fabuleux Destin (2001).mkv"]
ATTENTE_MAX_S = 60
ECART_S = 1.2     # plus que la tolérance de la synchronisation : deux lectures successives doivent se départager


def attendre(appli: QCoreApplication, condition) -> bool:
    """Fait tourner la boucle d'événements jusqu'à ce que la condition soit vraie."""
    limite = time.monotonic() + ATTENTE_MAX_S
    while time.monotonic() < limite:
        appli.processEvents()
        if condition():
            return True
        time.sleep(0.02)
    return False


def monter_poste(appli, racine: Path, nom: str, dossier_films: str, partage: Path):
    """Un poste : ses films (sous un chemin qui lui est propre), sa base, ses réglages, sa synchronisation."""
    films = racine / nom / dossier_films
    for relatif in FILMS:
        (films / relatif).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ECHANTILLON, films / relatif)
    donnees = racine / nom / "donnees"
    donnees.mkdir()
    biblio = Bibliotheque(donnees)
    finis = []
    biblio.parcoursFini.connect(lambda dossier, nombre: finis.append(nombre))
    biblio.ajouterDossier(QUrl.fromLocalFile(str(films)), "Films")
    attendre(appli, lambda: finis)
    reglages = Reglages(donnees / "reglages.json", lambda chemin: "Films")
    reglages.regler("synchro_dossier", str(partage))
    synchro = Synchro(biblio, reglages, donnees)
    biblio.montrerRayon("Films")
    return biblio, synchro, sorted(biblio.cheminsRayon())


def synchroniser(appli, synchro) -> str:
    synchro.synchroniser()
    attendre(appli, lambda: synchro.message.startswith(("Synchronisé", "Le dossier")))
    return synchro.message


def main() -> int:
    appli = QCoreApplication(sys.argv)
    racine = Path(tempfile.mkdtemp(prefix="mire_synchro_"))
    partage = racine / "nas"
    partage.mkdir()
    echecs = []
    try:
        salon, synchro_salon, films_salon = monter_poste(appli, racine, "salon", "video/Films", partage)
        bureau, synchro_bureau, films_bureau = monter_poste(appli, racine, "bureau", "Mes films", partage)
        if len(films_salon) != 2 or len(films_bureau) != 2:
            echecs.append(f"Parcours : {films_salon} / {films_bureau}")

        # 1. Le salon regarde un film et fait une playlist ; le bureau les reprend.
        salon.noterPosition(films_salon[0], 600.0, 5400.0)
        liste = salon.creerPlaylist("Soir calme")
        for chemin in films_salon:
            salon.ajouterAPlaylist(liste, chemin)
        synchroniser(appli, synchro_salon)
        message = synchroniser(appli, synchro_bureau)
        if bureau.infos(films_bureau[0]).get("reprise") != 600.0:
            echecs.append(f"Position non reprise au bureau : {bureau.infos(films_bureau[0])} ({message})")
        playlists = bureau.base.execute("SELECT id, nom FROM playlists").fetchall()
        if [p["nom"] for p in playlists] != ["Soir calme"]:
            echecs.append(f"Playlist non reprise : {[p['nom'] for p in playlists]}")
        else:
            bureau.ouvrirPlaylist(playlists[0]["id"])
            if sorted(bureau.cheminsPlaylist()) != films_bureau:
                echecs.append(f"Titres de la playlist : {bureau.cheminsPlaylist()}")

        # 2. Le bureau continue le film plus tard : c'est sa position qui vaut au salon.
        time.sleep(ECART_S)
        bureau.noterPosition(films_bureau[0], 1200.0, 5400.0)
        synchroniser(appli, synchro_bureau)
        synchroniser(appli, synchro_salon)
        if salon.infos(films_salon[0]).get("reprise") != 1200.0:
            echecs.append(f"Position du bureau non reprise au salon : {salon.infos(films_salon[0])}")

        # 3. Le salon va plus loin : l'état plus ancien du bureau ne doit pas l'écraser.
        time.sleep(ECART_S)
        salon.noterPosition(films_salon[0], 1500.0, 5400.0)
        synchroniser(appli, synchro_salon)
        if salon.infos(films_salon[0]).get("reprise") != 1500.0:
            echecs.append("Un état plus ancien a écrasé la position la plus récente.")

        # 4. Synchroniser deux fois ne doit rien dédoubler.
        synchroniser(appli, synchro_bureau)
        synchroniser(appli, synchro_bureau)
        if bureau.base.execute("SELECT COUNT(*) FROM playlists").fetchone()[0] != 1:
            echecs.append("La playlist a été dédoublée.")

        # 4 bis. Un fichier de poste avec une entrée mal formée parmi de bonnes : les bonnes sont reprises,
        # la mauvaise est ignorée ; une date de lecture dans le futur lointain l'est aussi.
        sources = sources_suivies(salon.base)
        cle_bonne, cle_futur = (cle_portable(chemin, sources) for chemin in films_salon)
        maintenant = time.time()
        etat_etranger = {"format": 1, "profil": "", "playlists": [], "etiquettes": [], "positions": {
            "films/inconnu.mkv": [10.0, "pas un nombre"],
            # Datée d'une heure plus tard : elle l'emporte sur tout le reste, tout en restant dans le jour permis.
            cle_bonne: [300.0, 5400.0, 1, maintenant + 3600],
            cle_futur: [400.0, 5400.0, 1, maintenant + 10 * 365 * 24 * 3600],
        }}
        if integrer(bureau.base, etat_etranger) != 1:
            echecs.append("Entrée mal formée : le nombre de changements n'est pas celui des seules bonnes entrées.")
        if bureau.infos(films_bureau[0]).get("reprise") != 300.0:
            echecs.append(f"Entrée valide non reprise à côté d'une mal formée : {bureau.infos(films_bureau[0])}")
        if bureau.infos(films_bureau[1]).get("reprise") == 400.0:
            echecs.append("Une date de lecture dans le futur lointain a été reprise.")

        # 5. Dossier injoignable : un message, pas de plantage.
        shutil.rmtree(partage)
        message = synchroniser(appli, synchro_salon)
        if "ne répond pas" not in message:
            echecs.append(f"Dossier absent : message « {message} »")
        synchro_salon.fermer()
    finally:
        for biblio in (salon, bureau):
            biblio.fermer()
        shutil.rmtree(racine, ignore_errors=True)

    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Synchronisation : tout est conforme." if not echecs else f"Synchronisation : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    # Même sortie que l'appli : les fils de sonde de mpv ne rendent pas toujours la main.
    os._exit(code)
