"""
Essais des playlists par règles (regles.py) : lecture de la règle, phrase, défilement des choix, tri des titres.

Lancement : python test_regles.py   (code de sortie 1 si un contrôle échoue)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire import regles  # noqa: E402

RESULTATS: list[bool] = []
MAINTENANT = 1_000 * regles.JOUR_S


def controler(libelle: str, obtenu, attendu) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    if not reussi:
        print(f"ÉCHEC  {libelle}\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}")


def media(chemin: str, rayon: str, minutes: float, vu: int = 0, position: float = 0, age_jours: float = 400,
          annee: int = 0, genres: str = "", serie: str = "") -> dict:
    return {"chemin": chemin, "titre": chemin, "rayon": rayon, "duree": minutes * 60, "vu": vu, "position": position,
            "ajoute": MAINTENANT - age_jours * regles.JOUR_S, "annee": annee, "genres": genres, "serie": serie, "saison": 0, "episode": 0}


def main() -> int:
    neuve = regles.lire("")
    controler("règle illisible : tout « peu importe »", (set(neuve.values()), len(neuve)), ({""}, 9))
    controler("choix inconnu ramené à « peu importe »", regles.lire('{"vu": "peut-être", "rayon": "Films", "intrus": 1}')["vu"], "")
    controler("aller et retour par la base", regles.lire(regles.ecrire({**neuve, "duree": "moins_30"}))["duree"], "moins_30")
    controler("une règle écrite n'est jamais vide", regles.ecrire(neuve) != "", True)

    regle = {**neuve, "rayon": "Vidéos perso", "vu": "non_vu", "duree": "moins_30", "etiquette": "cours"}
    listes = {"etiquette": ["cours", "famille"], "genre": ["Drame", "Western"], "serie": ["Columbo"]}
    dite = " ".join(f"{m['avant']} {m['mots']}" for m in regles.phrase(regle, listes))
    controler("la phrase", dite, "Dans les vidéos perso tout ce qui est non vu a n'importe quel genre vient de n'importe quelle série "
              "date de n'importe quelle année dure moins de 30 min a été ajouté n'importe quand et porte l'étiquette cours en rangeant les derniers ajoutés d'abord")
    controler("une étiquette disparue reste dite", regles.phrase(regle, {})[-2]["mots"], "l'étiquette cours")
    controler("choix d'un critère libre", [code for code, _ in regles.choix("etiquette", neuve, listes)], ["", "cours", "famille", regles.SANS_ETIQUETTE])
    controler("choix d'un critère inconnu", regles.choix("couleur", neuve, listes), [])
    controler("régler un critère", regles.regler(neuve, "genre", "Western", listes)["genre"], "Western")
    controler("un choix qui n'existe pas ne change rien", regles.regler(neuve, "genre", "Opéra", listes), neuve)
    controler("un critère qui n'existe pas ne change rien", regles.regler(neuve, "couleur", "bleu", listes), neuve)

    medias = [
        media("court non vu", "Vidéos perso", 12, age_jours=3),
        media("court vu", "Vidéos perso", 12, vu=1),
        media("long", "Vidéos perso", 45),
        media("film court", "Films", 20, age_jours=10, annee=1985, genres="Western, Drame"),
        media("film commencé", "Films", 100, position=600, age_jours=200, annee=2021, genres="Drame"),
        media("épisode", "Séries", 50, age_jours=500, annee=1971, serie="Columbo"),
        media("pas mesuré", "Vidéos perso", 0),
    ]
    portees = {"court non vu": ["cours"], "court vu": ["Cours"], "long": ["cours", "famille"]}
    noms = lambda regle: [m["chemin"] for m in regles.choisir(medias, regle, portees, MAINTENANT)]  # noqa: E731
    controler("règle neuve : tout, les derniers ajoutés d'abord", noms(neuve)[:3], ["court non vu", "film court", "film commencé"])
    controler("la phrase de la maquette", noms(regle), ["court non vu"])
    controler("rayon", noms({**neuve, "rayon": "Films"}), ["film court", "film commencé"])
    controler("commencé", noms({**neuve, "vu": "commence"}), ["film commencé"])
    controler("déjà vu", noms({**neuve, "vu": "vu"}), ["court vu"])
    controler("plus de 1 h 30, durée inconnue écartée", noms({**neuve, "duree": "plus_90"}), ["film commencé"])
    controler("moins de 10 min : personne", noms({**neuve, "duree": "moins_10"}), [])
    controler("ajouté depuis moins de 30 jours", noms({**neuve, "ajoute": "30_jours"}), ["court non vu", "film court"])
    controler("étiquette sans tenir compte de la casse", sorted(noms({**neuve, "etiquette": "COURS"})), ["court non vu", "court vu", "long"])
    controler("aucune étiquette", sorted(noms({**neuve, "etiquette": regles.SANS_ETIQUETTE})), ["film commencé", "film court", "pas mesuré", "épisode"])
    controler("genre", noms({**neuve, "genre": "Western"}), ["film court"])
    controler("série", noms({**neuve, "serie": "columbo"}), ["épisode"])
    controler("années 80", noms({**neuve, "annee": "1980"}), ["film court"])
    controler("depuis 2020", noms({**neuve, "annee": "2020"}), ["film commencé"])
    controler("années 70 : l'année inconnue n'entre pas", noms({**neuve, "annee": "1970"}), ["épisode"])
    controler("par ordre alphabétique", noms({**neuve, "ordre": "titre"})[:2], ["court non vu", "court vu"])
    controler("les plus anciens d'abord, sans année à la fin", noms({**neuve, "ordre": "annee"})[:3], ["épisode", "film court", "film commencé"])
    controler("les plus courts d'abord", noms({**neuve, "ordre": "duree"})[:2], ["pas mesuré", "court non vu"])
    controler("au hasard : même tirage dans la journée", noms({**neuve, "ordre": "hasard"}), noms({**neuve, "ordre": "hasard"}))
    controler("genres et séries de la bibliothèque", regles.listes_de(medias, ["cours"]),
              {"genre": ["Drame", "Western"], "serie": ["Columbo"], "etiquette": ["cours"]})

    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
