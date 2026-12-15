"""
Essais du repérage des bonus d'un film (bonus.py) : chemins seuls, aucun fichier, aucune base.

Lancement : python test_bonus.py   (code de sortie 1 si un cas échoue)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire import bonus  # noqa: E402

FILM = "D:\\Films\\Blade Runner (1982)\\Blade Runner (1982).mkv"
AUTRE = "D:\\Films\\Alien (1979)\\Alien (1979).mkv"
VRAC_1, VRAC_2 = "D:\\Films\\Vrac\\Playtime.mkv", "D:\\Films\\Vrac\\Mon oncle.mkv"

CAS = [
    ("dossier Extras dans le dossier du film", [FILM, "D:\\Films\\Blade Runner (1982)\\Extras\\Making of.mkv"],
     {"D:\\Films\\Blade Runner (1982)\\Extras\\Making of.mkv": FILM}),
    ("la casse du dossier et les séparateurs Mac ne comptent pas", ["/Volumes/Films/Alien/Alien.mkv", "/Volumes/Films/Alien/BEHIND THE SCENES/Tournage.mp4"],
     {"/Volumes/Films/Alien/BEHIND THE SCENES/Tournage.mp4": "/Volumes/Films/Alien/Alien.mkv"}),
    ("fichier -trailer voisin du film de même nom", [VRAC_1, VRAC_2, "D:\\Films\\Vrac\\Playtime-trailer.mkv"],
     {"D:\\Films\\Vrac\\Playtime-trailer.mkv": VRAC_1}),
    ("fichier -trailer sans film du même nom, un seul voisin : c'est lui", [FILM, "D:\\Films\\Blade Runner (1982)\\bande-trailer.mkv"],
     {"D:\\Films\\Blade Runner (1982)\\bande-trailer.mkv": FILM}),
    ("fichier -trailer sans film du même nom, deux voisins : pas rattaché", [VRAC_1, VRAC_2, "D:\\Films\\Vrac\\Inconnu-trailer.mkv"], {}),
    ("dossier Extras à côté de deux films : pas rattaché", [VRAC_1, VRAC_2, "D:\\Films\\Vrac\\Extras\\Scène.mkv"], {}),
    ("dossier Extras sans film à côté : pas rattaché", ["D:\\Films\\Extras\\Scène.mkv", AUTRE], {}),
    ("un dossier au nom ordinaire n'est pas un dossier de bonus", [FILM, "D:\\Films\\Blade Runner (1982)\\Other\\Court.mkv"], {}),
    ("un film qui s'appelle « -trailer » tout court n'est pas un bonus", ["D:\\Films\\X\\-trailer.mkv"], {}),
]


def main() -> int:
    echecs = 0
    for nom, chemins, attendu in CAS:
        obtenu = bonus.rattacher(chemins)
        if obtenu != attendu:
            echecs += 1
            print(f"ÉCHEC  {nom}\n   attendu {attendu}\n   obtenu  {obtenu}")
    noms = [(bonus.nom_affiche("D:\\F\\Alien-trailer.mkv", "Alien"), "Bande-annonce"), (bonus.nom_affiche("D:\\F\\Extras\\Making of.mkv", "Making of"), "Making of")]
    for obtenu, attendu in noms:
        if obtenu != attendu:
            echecs += 1
            print(f"ÉCHEC  nom affiché : attendu {attendu}, obtenu {obtenu}")
    total = len(CAS) + len(noms)
    print(f"{total - echecs} cas conformes sur {total}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
