"""
Essais du lot « bibliothèque » sur une base vide garnie à la main : bonus sortis des rayons et rendus par la page
du film, accueil sans les titres déjà vus. Aucun fichier n'est lu.

Lancement : python test_lot_bibliotheque.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire.bibliotheque import RAYON_FILMS, RAYON_PERSO, Bibliotheque  # noqa: E402

FILM = "D:\\Films\\Alien (1979)\\Alien (1979).mkv"
BANDE = "D:\\Films\\Alien (1979)\\Alien (1979)-trailer.mkv"
COULISSES = "D:\\Films\\Alien (1979)\\Extras\\Tournage.mkv"
echecs: list[str] = []


def controler(nom: str, vrai: bool) -> None:
    print(("  ok   " if vrai else "  ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def ranger(biblio: Bibliotheque, chemin: str, titre: str, rayon: str, vu: int, ajoute: float) -> None:
    biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, vu, duree) VALUES (?, ?, '', ?, 'video', ?, 1, ?, 600)",
                        (chemin, titre, rayon, ajoute, vu))


def main() -> int:
    appli = QCoreApplication(sys.argv)  # noqa: F841  (la bibliothèque a besoin d'une application Qt)
    racine = Path(tempfile.mkdtemp(prefix="mire_lot_"))
    (racine / "donnees").mkdir()
    biblio = Bibliotheque(racine / "donnees")
    ranger(biblio, FILM, "Alien", RAYON_FILMS, 1, 100)
    ranger(biblio, BANDE, "Alien", RAYON_FILMS, 0, 101)
    ranger(biblio, COULISSES, "Tournage", RAYON_FILMS, 0, 102)
    ranger(biblio, "D:\\Perso\\vue.mp4", "Noël vu", RAYON_PERSO, 1, 103)
    ranger(biblio, "D:\\Perso\\neuve.mp4", "Été pas vu", RAYON_PERSO, 0, 104)
    biblio._rattacher_bonus()
    biblio.base.commit()

    # --- Bonus ---
    biblio.montrerRayon(RAYON_FILMS)
    controler("le rayon Films ne montre que le film", biblio.cheminsRayon() == [FILM])
    controler("la page du film rend ses deux bonus, nommés", [(b["chemin"], b["titre"]) for b in biblio.bonusDe(FILM)] == [(BANDE, "Bande-annonce"), (COULISSES, "Tournage")])
    controler("un bonus reste lisible (ses informations se lisent)", biblio.infos(BANDE).get("titre") == "Alien")
    controler("la recherche ne trouve pas les bonus", [r["chemin"] for r in biblio.trouver("tournage", 5)] == [])
    biblio.base.execute("DELETE FROM medias WHERE chemin = ?", (FILM,))
    biblio._rattacher_bonus()
    controler("sans leur film, les bonus redeviennent des titres ordinaires",
              biblio.base.execute("SELECT COUNT(*) FROM presents WHERE rayon = ?", (RAYON_FILMS,)).fetchone()[0] == 2)

    # --- Accueil sans les titres déjà vus ---
    perso = lambda: [ligne["titre"] for ligne in biblio._apercu(RAYON_PERSO)]  # noqa: E731
    recents = lambda: [ligne["titre"] for ligne in biblio._recents()]  # noqa: E731
    controler("par défaut, l'accueil montre aussi le vu", "Noël vu" in perso() and "Noël vu" in recents())
    biblio.regler_accueil_sans_vus(True)
    controler("réglage posé : « Vidéos perso » sans le vu", perso() == ["Été pas vu"])
    controler("réglage posé : « Ajoutés récemment » sans le vu", "Noël vu" not in recents() and "Été pas vu" in recents())

    biblio.fermer()
    shutil.rmtree(racine, ignore_errors=True)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
