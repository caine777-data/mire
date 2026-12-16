"""
Fabrique une base Mire d'essai pour les écrans des sagas et des versions : des films inventés avec leur affiche
(un aplat et le titre), deux sagas, un film en trois versions. Aucun fichier vidéo n'est créé : les cartes, la page
d'une saga et la page d'un film se regardent, la lecture non. TMDB n'est pas appelé.

Lancement : python fabriquer_bibliotheque_sagas.py <dossier de sortie>
Ensuite : MIRE_DONNEES=<dossier>/donnees MIRE_VUE=Films python ../appli/lancer.py
          (MIRE_FICHE=1 MIRE_RANG=n ouvre la carte de rang n : une saga, ou la page d'un film)
"""

import os
import sys
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QImage, QPainter  # noqa: E402

from mire.bibliotheque import FICHE_TROUVEE, RAYON_FILMS, Bibliotheque  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

LARGEUR, HAUTEUR = 480, 720
GO = 1024 ** 3
MINUTE_S = 60
RESUME = "Résumé d'essai : quelques lignes pour juger de la mise en page de la fiche, sans rien dire d'un vrai film."
# (nom du fichier, titre, minutes, identifiant de fiche, saga (identifiant, nom) ou None, date de sortie, taille en Go, vu, teinte)
FILMS = [
    ("Les Marees de fer 2011 1080p.mkv", "Les Marées de fer", 117, 1, (900, "Les Marées de fer - Saga"), "2011-03-09", 8, 1, 200),
    ("Les Marees de fer 2 2014 1080p.mkv", "Les Marées de fer : le retour", 137, 2, (900, "Les Marées de fer - Saga"), "2014-06-18", 9, 0, 215),
    ("Les Marees de fer 3 2018 1080p.mkv", "Les Marées de fer : l'estuaire", 114, 3, (900, "Les Marées de fer - Saga"), "2018-10-03", 9, 0, 230),
    ("Les Marees de fer 4 2023 2160p.mkv", "Les Marées de fer : dernière écluse", 109, 4, (900, "Les Marées de fer - Saga"), "2023-02-01", 41, 0, 245),
    ("Quai 9 2009.mkv", "Minuit, quai 9", 86, 5, (901, "Quai 9 Collection"), "2009-11-11", 4, 0, 20),
    ("Quai 9 bis 2012.mkv", "Minuit, quai 9 bis", 92, 6, (901, "Quai 9 Collection"), "2012-11-14", 4, 0, 35),
    ("Le Verger des ombres 1982 Final Cut 2160p.mkv", "Le Verger des ombres", 117, 7, None, "1982-09-15", 52, 0, 130),
    ("Le Verger des ombres 1982 Version cinema 1080p.mkv", "Le Verger des ombres", 113, 7, None, "1982-09-15", 11, 0, 130),
    ("Le Verger des ombres 1982 Director's Cut 1080p.mkv", "Le Verger des ombres", 116, 7, None, "1982-09-15", 12, 0, 130),
    ("Cendres et Mistral 2018.mkv", "Cendres et Mistral", 123, 8, None, "2018-04-04", 6, 0, 60),
    ("Un hiver a Lisbonne 2016.mkv", "Un hiver à Lisbonne", 101, 9, None, "2016-01-20", 5, 1, 300),
    # Seul de sa saga : il garde sa carte.
    ("Le Dernier Bac 2015.mkv", "Le Dernier Bac", 82, 10, (902, "Le Bac - Saga"), "2015-07-08", 3, 0, 170),
    ("Petit matin sur la Garonne 2022.mkv", "Petit matin sur la Garonne", 84, 11, None, "2022-05-25", 4, 0, 95),
]


def dessiner_affiche(fichier: Path, titre: str, teinte: int, police: str) -> None:
    """Une affiche d'essai : un aplat sombre de la teinte donnée, le titre en bas."""
    image = QImage(LARGEUR, HAUTEUR, QImage.Format.Format_RGB32)
    image.fill(QColor.fromHsv(teinte, 140, 90))
    peintre = QPainter(image)
    peintre.fillRect(0, 0, LARGEUR, HAUTEUR // 3, QColor.fromHsv(teinte, 110, 150))
    peintre.setPen(QColor("#f6f6f0"))
    peintre.setFont(QFont(police, 26, QFont.Weight.Bold))
    peintre.drawText(QRect(36, HAUTEUR // 2, LARGEUR - 72, HAUTEUR // 2 - 40), Qt.AlignmentFlag.AlignBottom | Qt.TextFlag.TextWordWrap, titre)
    peintre.end()
    image.save(str(fichier), "JPG", 88)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    appli = QGuiApplication(sys.argv)  # noqa: F841  (dessiner du texte demande une application graphique)
    sortie = Path(sys.argv[1])
    donnees, affiches = sortie / "donnees", sortie / "affiches"
    donnees.mkdir(parents=True, exist_ok=True)
    affiches.mkdir(exist_ok=True)
    numero = QFontDatabase.addApplicationFont(str(ICI.parent / "appli" / "mire" / "polices" / "Unbounded.ttf"))
    police = QFontDatabase.applicationFontFamilies(numero)[0] if numero >= 0 else "Arial"
    biblio = Bibliotheque(donnees)
    maintenant = time.time()
    for rang, (nom, titre, minutes, tmdb, saga, sortie_film, go, vu, teinte) in enumerate(FILMS):
        chemin = str(sortie / "Films" / nom)
        affiche = affiches / f"{tmdb}.jpg"
        dessiner_affiche(affiche, titre, teinte, police)
        biblio.base.execute(
            "INSERT OR REPLACE INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, duree, taille, annee, vu, vignette, lu_le) "
            "VALUES (?, ?, ?, ?, 'video', ?, 1, ?, ?, ?, ?, ?, ?)",
            (chemin, titre, sortie_film[:4], RAYON_FILMS, maintenant - rang, minutes * MINUTE_S, go * GO, int(sortie_film[:4]), vu, str(affiche),
             maintenant - 3600 if vu else 0))
        biblio.noter_fiche(chemin, {"etat": FICHE_TROUVEE, "identifiant": tmdb, "titre": titre, "resume": RESUME, "genres": "Drame, Aventure",
                                    "saga_id": saga[0] if saga else 0, "saga": saga[1] if saga else "", "sortie": sortie_film})
    biblio.base.commit()
    biblio.fermer()
    # Sans dossier ajouté, Mire ouvrirait sur ses réglages de premier lancement : on les dit faits.
    Reglages(donnees / "reglages.json", lambda chemin: RAYON_FILMS).regler("depart", "fait")
    print(f"Base d'essai prête : MIRE_DONNEES={donnees}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
