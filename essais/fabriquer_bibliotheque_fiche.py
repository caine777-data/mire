"""
Fabrique une base Mire d'essai pour regarder la page d'un film (FicheTitre.qml) sous toutes ses formes : commencé et sans
affiche avec des bonus, avec affiche et deux versions, titre très long avec résumé, film pas commencé.
Les titres sont inventés, l'affiche est dessinée ici, et TMDB n'est pas appelé.

Lancement : python fabriquer_bibliotheque_fiche.py <dossier de sortie> [<vidéo>]
La vidéo, facultative, est copiée sous le nom de « Cendres et Mistral » : sans elle, les pages se regardent, la lecture non.
Ensuite : MIRE_DONNEES=<dossier>/donnees MIRE_VUE=Films MIRE_FICHE=1 MIRE_RANG=<rang écrit ci-dessous> python ../appli/lancer.py
"""

import os
import shutil
import sys
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402
from PySide6.QtGui import QColor, QImage  # noqa: E402

from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.constantes import FICHE_INTROUVABLE, FICHE_TROUVEE, RAYON_FILMS, RAYON_SERIES  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

MINUTE_S, JOUR_S = 60, 86400
RESUME = ("À la fermeture de la ligne, le gardien du phare refuse de rendre ses clés. Sa fille revient sur l'île pour le "
          "convaincre, et découvre dans le registre des tempêtes une page que personne n'aurait dû lire. ") * 2
COMMENCE = "Cendres et Mistral"
AVEC_VERSIONS = "Le Phare de Kerdoual"
# (titre, année, minutes, part déjà vue, a une affiche, a un résumé)
FILMS = [
    (COMMENCE, 2018, 123, 0.45, False, False),
    (AVEC_VERSIONS, 2003, 112, 0.3, True, True),
    ("L'Extraordinaire Voyage du professeur Barnabé au pays des horloges", 1974, 96, 0.6, False, True),
    ("Transatlantique", 1974, 88, 0, False, False),
    ("Le Verger des ombres", 1982, 117, 0, False, False),
    ("Minuit, quai 9", 2011, 95, 0, False, False),
    ("Le Dernier Bac", 2015, 101, 0.2, True, False),
    ("Un hiver à Lisbonne", 2016, 101, 0, False, False),
    ("Les Voisins du dessus", 2018, 92, 0, False, False),
    ("La Dernière Écluse", 2019, 104, 0, False, False),
]
BONUS = [("trailer", "Bande-annonce", 2), ("behindthescenes", "Coulisses", 24), ("deleted", "Scène coupée", 9)]
FICHE_VERSIONS = 4242       # identifiant TMDB inventé, commun aux deux versions : c'est lui qui les réunit


def dessiner_affiche(chemin: Path) -> str:
    image = QImage(400, 600, QImage.Format.Format_RGB32)
    for ligne in range(image.height()):
        for colonne in range(image.width()):
            image.setPixelColor(colonne, ligne, QColor(30 + ligne // 6, 60 + colonne // 8, 120))
    image.save(str(chemin))
    return str(chemin)


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    appli = QCoreApplication(sys.argv)  # noqa: F841  (les minuteries de la bibliothèque en demandent une)
    sortie = Path(sys.argv[1]).resolve()
    donnees = sortie / "donnees"
    donnees.mkdir(parents=True, exist_ok=True)
    affiche = dessiner_affiche(sortie / "affiche.png")
    biblio = Bibliotheque(donnees)
    maintenant = time.time()

    def ranger(chemin: str, rang: int, minutes: int, part: float = 0.0, **colonnes) -> None:
        """Une ligne de « medias ». Sonde et écoute sont dites faites : Mire n'ouvrira aucun de ces fichiers absents."""
        ligne = {"chemin": chemin, "ajoute": maintenant - rang * JOUR_S, "sonde": 3, "vignette": "", "constat": "", "genre": "video", "taille": 10 ** 9 + rang,
                 "fiche_etat": FICHE_INTROUVABLE, "realisateur": "", "duree": minutes * MINUTE_S, "position": minutes * MINUTE_S * part, "lu_le": maintenant if part else 0, **colonnes}
        biblio.base.execute(f"INSERT OR REPLACE INTO medias ({', '.join(ligne)}) VALUES ({', '.join('?' * len(ligne))})", tuple(ligne.values()))

    fichiers = {titre: str(sortie / "Films" / f"{titre.replace(':', '')} ({annee}).mkv") for titre, annee, *_ in FILMS}
    if len(sys.argv) == 3:
        (sortie / "Films").mkdir(exist_ok=True)
        shutil.copyfile(sys.argv[2], fichiers[COMMENCE])
    for rang, (titre, annee, minutes, part, illustre, resume) in enumerate(FILMS):
        fiche = {"fiche_etat": FICHE_TROUVEE, "fiche_id": FICHE_VERSIONS, "genres": "Drame"} if titre == AVEC_VERSIONS else {}
        ranger(fichiers[titre], rang, minutes, part, titre=titre, sous_titre=str(annee), annee=annee, rayon=RAYON_FILMS, sortie=f"{annee}-01-01",
               vignette=affiche if illustre else "", resume=RESUME if resume else "", **fiche)
    ranger(fichiers[AVEC_VERSIONS].replace(").mkv", ") {edition-Version longue}.mkv"), 20, 131, titre=AVEC_VERSIONS, sous_titre="2003", annee=2003, rayon=RAYON_FILMS,
           sortie="2003-01-01", vignette=affiche, resume=RESUME, fiche_etat=FICHE_TROUVEE, fiche_id=FICHE_VERSIONS)
    for rang, (suffixe, nom, minutes) in enumerate(BONUS):
        ranger(str(sortie / "Films" / f"{COMMENCE} (2018)-{suffixe}.mkv"), 30 + rang, minutes, titre=nom, sous_titre="", rayon=RAYON_FILMS, bonus_de=fichiers[COMMENCE])
    for episode in (1, 2):
        ranger(str(sortie / "Series" / "Rivière basse" / f"S01E0{episode}.mkv"), 40 + episode, 52, 0.4 if episode == 1 else 0, titre=f"S01E0{episode}",
               sous_titre="Rivière basse", serie="Rivière basse", saison=1, episode=episode, rayon=RAYON_SERIES)
    biblio.base.commit()
    biblio.montrerRayon(RAYON_FILMS)
    titres = {chemin: titre for titre, chemin in fichiers.items()}
    for rang, chemin in enumerate(biblio.cheminsRayon()):
        print(f"MIRE_RANG={rang} : {titres.get(chemin, Path(chemin).name)}")
    biblio.fermer()
    reglages = Reglages(donnees / "reglages.json", lambda chemin: RAYON_FILMS)
    # Sans dossier ajouté, Mire ouvrirait sur ses réglages de premier lancement ; et rien ne doit partir à TMDB.
    reglages.regler("depart", "fait")
    reglages.regler("fiches_en_ligne", False)
    print(f"Base d'essai prête : MIRE_DONNEES={donnees}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
