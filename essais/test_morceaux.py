"""
Essais de la lecture des étiquettes d'un morceau (morceaux.py) : casse des clés, année, numéro de piste, sous-titre.

Lancement : python test_morceaux.py   (code de sortie 1 si un contrôle échoue)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire import morceaux  # noqa: E402

RESULTATS: list[bool] = []


def controler(libelle: str, obtenu, attendu) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    if not reussi:
        print(f"ÉCHEC  {libelle}\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}")


def main() -> int:
    vide = {"titre": "", "artiste": "", "album": "", "genre": "", "annee": 0, "piste": 0}
    controler("sans métadonnées, tout est vide", morceaux.lire_etiquettes({}), vide)
    controler("None est accepté", morceaux.lire_etiquettes(None), vide)

    lues = morceaux.lire_etiquettes({"TITLE": "  So   What ", "Artist": "Miles Davis", "album": "Kind of Blue", "GENRE": "Jazz",
                                     "DATE": "1959-08-17", "TRACKNUMBER": "1/5"})
    controler("clés de casse variable, texte resserré", lues,
              {"titre": "So What", "artiste": "Miles Davis", "album": "Kind of Blue", "genre": "Jazz", "annee": 1959, "piste": 1})
    controler("l'artiste de l'album sert à défaut d'artiste", morceaux.lire_etiquettes({"album_artist": "Divers"})["artiste"], "Divers")
    controler("l'artiste du morceau passe avant celui de l'album", morceaux.lire_etiquettes({"artist": "A", "album_artist": "B"})["artiste"], "A")
    controler("un champ vide laisse la clé suivante répondre", morceaux.lire_etiquettes({"artist": "  ", "albumartist": "B"})["artiste"], "B")
    controler("année seule", morceaux.lire_etiquettes({"date": "1974"})["annee"], 1974)
    controler("année au bout d'une date", morceaux.lire_etiquettes({"date": "01/05/1974"})["annee"], 1974)
    controler("une année hors bornes est écartée", morceaux.lire_etiquettes({"date": "0000"})["annee"], 0)
    controler("un texte sans année donne 0", morceaux.lire_etiquettes({"date": "inconnue"})["annee"], 0)
    controler("piste simple", morceaux.lire_etiquettes({"track": "07"})["piste"], 7)
    controler("piste illisible", morceaux.lire_etiquettes({"track": "A1"})["piste"], 0)
    controler("un champ démesuré est borné", len(morceaux.lire_etiquettes({"title": "x" * 500})["titre"]), morceaux.LONGUEUR_MAX)

    controler("sous-titre : artiste et album", morceaux.sous_titre(lues, "Dossier"), "Miles Davis · Kind of Blue")
    controler("sous-titre : l'album seul", morceaux.sous_titre({"artiste": "", "album": "Kind of Blue"}, "Dossier"), "Kind of Blue")
    controler("sous-titre : à défaut, le dossier", morceaux.sous_titre(vide, "Dossier"), "Dossier")

    print(f"{sum(RESULTATS)}/{len(RESULTATS)} contrôles réussis")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
