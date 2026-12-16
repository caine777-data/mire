"""
Essais du regroupement des morceaux en albums (albums.py) : lignes fabriquées, aucun fichier, aucune base.

Lancement : python test_albums.py   (code de sortie 1 si un cas échoue)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire import albums  # noqa: E402


def morceau(chemin, titre, artiste="", album="", annee=0, piste=0, vignette="", duree=200.0, vu=False):
    return {"chemin": chemin, "titre": titre, "artiste": artiste, "album": album, "annee": annee, "piste": piste,
            "vignette": vignette, "duree": duree, "vu": vu, "rayon": "Musique"}


MORCEAUX = [
    morceau("D:\\Musique\\Aubrac\\Boulevards\\02.mp3", "Rue des Martyrs", "Claire Aubrac", "Les Grands Boulevards", 1974, 2, "p2.jpg"),
    morceau("D:\\Musique\\Aubrac\\Boulevards\\01.mp3", "Nuit blanche", "Claire Aubrac", "Les Grands Boulevards", 1974, 1),
    morceau("D:/Musique/Aubrac/Boulevards/03.mp3", "Sans numéro", "Claire Aubrac", "", 1975),
    morceau("D:\\Musique\\Compil\\a.mp3", "Un", "Paul Estève", "Été 82"),
    morceau("D:\\Musique\\Compil\\b.mp3", "Deux", "Jeanne Lortal", "Été 82", vu=True),
    morceau("D:\\Musique\\Concert de juin\\x.mp3", "Ouverture", vu=True),
]


def main() -> int:
    cartes = albums.regrouper(MORCEAUX)
    par_nom = {c["titre"]: c for c in cartes}
    boulevards = par_nom.get("Les Grands Boulevards", {})
    cas = [
        ("trois dossiers, trois albums", len(cartes), 3),
        ("« / » et « \\ » mêlés restent un seul dossier", boulevards.get("nombre"), 3),
        ("nom : l'album le plus cité", "Les Grands Boulevards" in par_nom, True),
        ("sans étiquette d'album : le nom du dossier", "Concert de juin" in par_nom, True),
        ("un seul artiste : son nom", boulevards.get("sous_titre"), "Claire Aubrac"),
        ("plusieurs artistes : artistes variés", par_nom.get("Été 82", {}).get("sous_titre"), albums.ARTISTES_VARIES),
        ("année : la plus ancienne", boulevards.get("annee"), 1974),
        ("image : la première dans l'ordre des pistes qui en a une", boulevards.get("vignette"), "p2.jpg"),
        ("durée : la somme", boulevards.get("duree"), 600.0),
        ("vu seulement si tout est vu", (par_nom["Été 82"]["vu"], par_nom["Concert de juin"]["vu"]), (False, True)),
        ("carte : préfixe et dossier", boulevards.get("chemin"), albums.PREFIXE + "D:\\Musique\\Aubrac\\Boulevards"),
        ("ordre : artiste nommé d'abord, artistes variés et sans artiste ensuite",
         [c["titre"] for c in cartes], ["Les Grands Boulevards", "Concert de juin", "Été 82"]),
        ("pistes : numéro d'abord, sans numéro ensuite",
         [m["titre"] for m in sorted(MORCEAUX[:3], key=albums.ordre_des_pistes)], ["Nuit blanche", "Rue des Martyrs", "Sans numéro"]),
        ("rien à regrouper", albums.regrouper([]), []),
    ]
    echecs = 0
    for nom, obtenu, attendu in cas:
        if obtenu != attendu:
            echecs += 1
            print(f"ÉCHEC  {nom}\n   attendu {attendu!r}\n   obtenu  {obtenu!r}")
    print(f"{len(cas) - echecs} cas conformes sur {len(cas)}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
