"""
Fabrique une base Mire d'essai où aucun titre n'a d'image : films (dont une saga, un titre très long, un sans année),
séries, vidéos perso et morceaux. C'est l'allure d'une bibliothèque sans fiches en ligne, pour regarder Carte.qml.
Aucun fichier vidéo n'est créé et TMDB n'est pas appelé : les cartes se regardent, la lecture non.

Lancement : python fabriquer_bibliotheque_sans_affiches.py <dossier de sortie>
Ensuite : MIRE_DONNEES=<dossier>/donnees MIRE_VUE=Films python ../appli/lancer.py
"""

import os
import sys
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.constantes import FICHE_INTROUVABLE, RAYON_FILMS, RAYON_MUSIQUE, RAYON_PERSO, RAYON_SERIES  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

MINUTE_S, JOUR_S = 60, 86400
SAGA = (900, "Les Marées de fer - Saga")
# (titre, année ou 0, minutes, part déjà vue, vu, fait partie de la saga)
FILMS = [
    ("Le Verger des ombres", 1982, 117, 0, 0, False),
    ("Cendres et Mistral", 2018, 123, 0.45, 0, False),
    ("Un hiver à Lisbonne", 2016, 101, 0, 1, False),
    ("L'Extraordinaire Voyage du professeur Barnabé au pays des horloges", 1974, 96, 0, 0, False),
    ("Transatlantique", 0, 88, 0, 0, False),
    ("317", 2009, 92, 0, 0, False),
    ("Petit matin sur la Garonne", 2022, 84, 0, 0, False),
    ("Les Marées de fer", 2011, 117, 0, 1, True),
    ("Les Marées de fer : le retour", 2014, 137, 0, 0, True),
]
# (série, saison, épisode, titre ou vide, minutes, part déjà vue)
EPISODES = [
    ("Rivière basse", 2, 4, "Crue", 52, 0.6),
    ("Rivière basse", 2, 5, "Décrue", 51, 0),
    ("Les Veilleurs du canal", 1, 1, "", 44, 0),
    ("Les Veilleurs du canal", 1, 2, "", 45, 0),
    ("Sémaphore", 1, 3, "Le Brouillard", 26, 0.3),
]
PERSO = [("Mariage de Paul", 12), ("25 décembre 2023, 14 h 30", 3), ("Vacances à Collioure", 41)]
MORCEAUX = [("Sous le préau", "Les Tilleuls", 3), ("Valse du port", "Les Tilleuls", 4)]


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    appli = QCoreApplication(sys.argv)  # noqa: F841  (les minuteries de la bibliothèque en demandent une)
    sortie = Path(sys.argv[1])
    donnees = sortie / "donnees"
    donnees.mkdir(parents=True, exist_ok=True)
    biblio = Bibliotheque(donnees)
    maintenant = time.time()

    def ranger(dossier: str, nom: str, rang: int, **colonnes) -> None:
        """Une ligne de « medias ». Sonde et écoute sont dites faites : Mire n'ouvrira aucun de ces fichiers absents."""
        # Une semaine d'écart entre deux titres : « Ajoutés récemment » les montre un par un au lieu de les réunir.
        ligne = {"chemin": str(sortie / dossier / nom), "ajoute": maintenant - rang * 8 * JOUR_S, "sonde": 3, "vignette": "", "constat": "",
                 "taille": 10 ** 9 + rang, "fiche_etat": FICHE_INTROUVABLE, **colonnes}
        biblio.base.execute(f"INSERT OR REPLACE INTO medias ({', '.join(ligne)}) VALUES ({', '.join('?' * len(ligne))})", tuple(ligne.values()))

    def avancement(minutes: int, part: float, rang: int) -> dict:
        return {"duree": minutes * MINUTE_S, "position": minutes * MINUTE_S * part, "lu_le": maintenant - rang * MINUTE_S if part else 0}

    for rang, (titre, annee, minutes, part, vu, de_saga) in enumerate(FILMS):
        ranger("Films", f"film {rang}.mkv", rang * 3, titre=titre, sous_titre=str(annee or ""), annee=annee, rayon=RAYON_FILMS, genre="video", vu=vu,
               saga_id=SAGA[0] if de_saga else 0, saga=SAGA[1] if de_saga else "", sortie=f"{annee}-01-01", **avancement(minutes, part, rang))
    for rang, (serie, saison, episode, titre, minutes, part) in enumerate(EPISODES):
        repere = f"S{saison:02d}E{episode:02d}"
        ranger(f"Series/{serie}", f"{repere}.mkv", rang * 3 + 1, titre=titre or repere, sous_titre=serie, serie=serie, saison=saison, episode=episode,
               rayon=RAYON_SERIES, genre="video", **avancement(minutes, part, rang + 20))
    for rang, (titre, minutes) in enumerate(PERSO):
        ranger("Perso", f"{titre.replace(':', ' ')}.mp4", rang * 3 + 2, titre=titre, sous_titre="Famille", rayon=RAYON_PERSO, genre="video", **avancement(minutes, 0, 0))
    for rang, (titre, artiste, minutes) in enumerate(MORCEAUX):
        ranger(f"Musique/{artiste}/Album {rang}", f"{titre}.mp3", rang * 5 + 3, titre=titre, sous_titre=artiste, artiste=artiste, album=f"Album {rang}",
               rayon=RAYON_MUSIQUE, genre="audio", **avancement(minutes, 0, 0))
    biblio.base.commit()
    biblio.fermer()
    reglages = Reglages(donnees / "reglages.json", lambda chemin: RAYON_FILMS)
    # Sans dossier ajouté, Mire ouvrirait sur ses réglages de premier lancement ; et rien ne doit partir à TMDB.
    reglages.regler("depart", "fait")
    reglages.regler("fiches_en_ligne", False)
    print(f"Base d'essai prête : MIRE_DONNEES={donnees}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
