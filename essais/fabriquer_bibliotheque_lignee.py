"""
Fabrique une base Mire d'essai pour « Dans la lignée de ce morceau » : un rayon Musique de morceaux inventés, étiquetés
(artiste, album, genre, année), dont un sans étiquette et un seul de son genre. Les fichiers sont de vrais sons de
quelques secondes écrits par ffmpeg : la lecture et le bouton de la barre s'essaient pour de bon.

Lancement : python fabriquer_bibliotheque_lignee.py <dossier de sortie>
Ensuite : MIRE_DONNEES=<dossier>/donnees MIRE_VUE=Musique MIRE_LIRE=1 MIRE_LIGNEE=1 python ../appli/lancer.py
          (lit le premier morceau du rayon, puis lance sa lignée et ouvre le volet « À suivre »)
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

DOSSIER_MUSIQUE = "Musique"
DUREE_S = 20
ORIGINE = "Nuit blanche"           # le morceau d'où part la lignée dans les essais
SANS_ETIQUETTE = "Piste 07"
SEUL_DE_SON_GENRE = "Blue Minuit"
# (titre, artiste, album, genre, année). L'origine est le plus récemment ajouté : le premier du rayon.
MORCEAUX = [
    (ORIGINE, "Claire Aubrac", "Les Grands Boulevards", "Chanson", 1974),
    ("Rue des Martyrs", "Claire Aubrac", "Les Grands Boulevards", "Chanson", 1974),
    ("Septembre à Sète", "Claire Aubrac", "Rivages", "Chanson", 1977),
    ("Le Dernier Tram", "Claire Aubrac", "Rivages", "Chanson", 1977),
    ("La Valse des lampions", "Paul Estève", "Bal perdu", "Chanson", 1972),
    ("Les Quais sous la pluie", "Paul Estève", "Bal perdu", "Chanson", 1972),
    ("Dimanche à Belleville", "Les Frères Morel", "En ville", "Chanson", 1976),
    ("Un café, l'addition", "Jeanne Lortal", "Comptoirs", "Chanson", 1979),
    ("Mademoiselle Printemps", "Lucien Garance", "Saisons", "Chanson", 1962),
    ("Le Phare d'Eckmühl", "Annick Kerdoncuff", "Finistères", "Chanson", 1988),
    ("Tempo des docks", "Quartette Vasseur", "Docks", "Rock", 1974),
    (SEUL_DE_SON_GENRE, "Trio Lambert", "Caves", "Jazz", 1959),
    (SANS_ETIQUETTE, "", "", "", 0),
]


def chemin_de(racine: Path, titre: str) -> Path:
    """Un dossier par album, sous celui de l'artiste, comme une vraie discothèque : le rayon Musique (un album =
    un dossier) montre donc plusieurs cartes. Le morceau sans étiquette tombe dans « Divers »."""
    artiste, album = next((m[1], m[2]) for m in MORCEAUX if m[0] == titre)
    if not album:
        return racine / DOSSIER_MUSIQUE / "Divers" / f"{titre}.flac"
    return racine / DOSSIER_MUSIQUE / artiste / album / f"{titre}.flac"


def fabriquer_fichiers(racine: Path) -> None:
    """Écrit un son par morceau, ses étiquettes dedans (une nouvelle sonde lirait donc les mêmes)."""
    for rang, (titre, artiste, album, genre, annee) in enumerate(MORCEAUX):
        etiquettes = [("title", titre), ("artist", artiste), ("album", album), ("genre", genre), ("date", str(annee) if annee else "")]
        chemin_de(racine, titre).parent.mkdir(parents=True, exist_ok=True)
        commande = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={220 + 40 * rang}:duration={DUREE_S}"]
        for cle, valeur in etiquettes:
            if valeur and titre != SANS_ETIQUETTE:
                commande += ["-metadata", f"{cle}={valeur}"]
        subprocess.run([*commande, str(chemin_de(racine, titre))], check=True)


def garnir(biblio, racine: Path, maintenant: float) -> None:
    """Range les morceaux dans la base, déjà sondés : leurs étiquettes y sont, comme après un premier lancement."""
    from mire import morceaux
    from mire.bibliotheque import RAYON_MUSIQUE

    for rang, (titre, artiste, album, genre, annee) in enumerate(MORCEAUX):
        sous_titre = morceaux.sous_titre({"artiste": artiste, "album": album}, DOSSIER_MUSIQUE)
        biblio.base.execute(
            "INSERT OR REPLACE INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, duree, taille, constat, artiste, album, genres, annee) "
            "VALUES (?, ?, ?, ?, 'audio', ?, 3, ?, 1, '', ?, ?, ?, ?)",
            (str(chemin_de(racine, titre)), titre, sous_titre, RAYON_MUSIQUE, maintenant - rang, DUREE_S, artiste, album, genre, annee))


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    if shutil.which("ffmpeg") is None:
        print("ffmpeg est introuvable dans le PATH.")
        return 1
    from PySide6.QtCore import QCoreApplication

    from mire.bibliotheque import RAYON_MUSIQUE, Bibliotheque
    from mire.reglages import Reglages

    appli = QCoreApplication(sys.argv)  # noqa: F841  (les signaux de la bibliothèque demandent une application)
    sortie = Path(sys.argv[1]).resolve()
    donnees = sortie / "donnees"
    donnees.mkdir(parents=True, exist_ok=True)
    fabriquer_fichiers(sortie)
    biblio = Bibliotheque(donnees)
    biblio.base.execute("INSERT OR REPLACE INTO dossiers (chemin, rayon) VALUES (?, ?)", (str(sortie / DOSSIER_MUSIQUE), RAYON_MUSIQUE))
    garnir(biblio, sortie, time.time())
    biblio.base.commit()
    biblio.fermer()
    Reglages(donnees / "reglages.json", lambda chemin: RAYON_MUSIQUE).regler("depart", "fait")
    print(f"Base d'essai prête : MIRE_DONNEES={donnees}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
