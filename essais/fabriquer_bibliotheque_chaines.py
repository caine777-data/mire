"""
Fabrique une petite bibliothèque d'essai pour les chaînes : des films, deux séries, des vidéos
perso et deux albums, avec de vraies durées (mires de ffmpeg à une image par seconde, donc
quelques secondes de calcul et quelques Mo), puis la fait entrer dans une base Mire à part.

La mire affiche un compteur de secondes : on lit à l'écran où le titre a été pris en route.
Lancement : python fabriquer_bibliotheque_chaines.py <dossier de sortie>
Ensuite : MIRE_DONNEES=<dossier>/donnees MIRE_VUE=chaines python ../appli/lancer.py
          (MIRE_VUE=guide : le Guide, chaîne 0, avec son fond sonore tiré des deux albums étiquetés)
Nécessite ffmpeg dans le PATH.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire.bibliotheque import Bibliotheque  # noqa: E402

ATTENTE_MAX_S = 300
# (rayon, chemin sous le dossier du rayon, durée en minutes)
FILMS = [("La Dernière Écluse (2019)", 128), ("Les Marées de fer (2021)", 114), ("Un hiver à Lisbonne (2016)", 101), ("Le Verger des ombres (2023)", 142),
         ("Minuit, quai 9 (2011)", 86), ("Cendres et Mistral (2018)", 123), ("Le Dernier Bac (2015)", 82), ("Les Voisins du dessus (2018)", 79),
         ("Petit matin sur la Garonne (2022)", 84), ("Une place au soleil couchant (2020)", 88)]
SERIES = [("Brigade des canaux", 5, 52), ("Hautes Terres", 4, 44)]
PERSO = [("Noël chez Mamie", 32), ("Anniversaire, les 10 ans", 38), ("Le Marché de Muret", 22), ("Feu d'artifice du 14 juillet", 11),
         ("Balade à vélo, canal du Midi", 19), ("Première neige au jardin", 16), ("Timelapse du jardin", 12)]
# (album, artiste, genre, titres) : deux genres de la station « Détente », pour le fond sonore du Guide (guide.py).
ALBUMS = [("Les Heures bleues", "Trio Lambert", "Jazz",
           ("Septembre à Sète", "Blue Minuit", "Caves de Saint-Germain", "Le Dernier Tram", "Pluie sur le port", "Quai d'Orsay")),
          ("Routes du sud", "Claire Aubrac", "Folk",
           ("Garrigue", "Les Chemins de Lodève", "Rivière lente", "Mistral d'avril", "Col de Peyresourde", "Retour à Muret"))]
MORCEAU_MIN = 4


def fabriquer(fichier: Path, minutes: float, avec_image: bool = True, etiquettes: dict[str, str] | None = None) -> None:
    """Une mire (ou un son seul) de la durée voulue, aussi légère que possible, avec ses étiquettes (titre, artiste…)."""
    if fichier.exists():
        return
    fichier.parent.mkdir(parents=True, exist_ok=True)
    duree = str(int(minutes * 60))
    commande = ["ffmpeg", "-v", "error", "-y"]
    if avec_image:
        commande += ["-f", "lavfi", "-i", f"testsrc=size=320x180:rate=1:duration={duree}"]
    commande += ["-f", "lavfi", "-i", f"sine=frequency=220:duration={duree}", "-c:a", "aac", "-b:a", "24k"]
    if avec_image:
        commande += ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
    for cle, valeur in (etiquettes or {}).items():
        commande += ["-metadata", f"{cle}={valeur}"]
    subprocess.run(commande + [str(fichier)], check=True)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    racine = Path(sys.argv[1])
    for titre, minutes in FILMS:
        fabriquer(racine / "Films" / f"{titre}.mkv", minutes)
    for serie, episodes, minutes in SERIES:
        for episode in range(1, episodes + 1):
            fabriquer(racine / "Séries" / serie / f"{serie} S01E{episode:02d}.mkv", minutes)
    for titre, minutes in PERSO:
        fabriquer(racine / "Perso" / "2024" / f"{titre}.mp4", minutes)
    for album, artiste, genre, titres in ALBUMS:
        for rang, titre in enumerate(titres, start=1):
            fabriquer(racine / "Musique" / album / f"{rang:02d} {titre}.m4a", MORCEAU_MIN, avec_image=False,
                      etiquettes={"title": titre, "artist": artiste, "album": album, "genre": genre, "track": str(rang)})

    appli = QCoreApplication(sys.argv)
    donnees = racine / "donnees"
    donnees.mkdir(exist_ok=True)
    biblio = Bibliotheque(donnees)
    for dossier, rayon in (("Films", "Films"), ("Séries", "Séries"), ("Perso", "Vidéos perso"), ("Musique", "Musique")):
        biblio.ajouterDossier(QUrl.fromLocalFile(str(racine / dossier)), rayon)
    attendu = len(FILMS) + sum(e for _, e, _ in SERIES) + len(PERSO) + sum(len(titres) for *_, titres in ALBUMS)
    # On attend que tous les fichiers soient rangés et mesurés (la durée est lue en fond).
    limite = time.monotonic() + ATTENTE_MAX_S
    mesures = 0
    while time.monotonic() < limite and mesures < attendu:
        appli.processEvents()
        time.sleep(0.05)
        mesures = biblio.base.execute("SELECT COUNT(*) FROM medias WHERE duree > 0").fetchone()[0]
    biblio.fermer()
    print(f"{mesures} titres mesurés sur {attendu}, base dans {donnees}")
    return 0 if mesures == attendu else 1


if __name__ == "__main__":
    sys.exit(main())
