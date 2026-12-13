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


def media(chemin: str, rayon: str, minutes: float, vu: int = 0, position: float = 0, age_jours: float = 400) -> dict:
    return {"chemin": chemin, "titre": chemin, "rayon": rayon, "duree": minutes * 60, "vu": vu, "position": position,
            "ajoute": MAINTENANT - age_jours * regles.JOUR_S}


def main() -> int:
    neuve = regles.lire("")
    controler("règle illisible : tout « peu importe »", neuve, {"rayon": "", "vu": "", "duree": "", "ajoute": "", "etiquette": ""})
    controler("choix inconnu ramené à « peu importe »", regles.lire('{"vu": "peut-être", "rayon": "Films", "intrus": 1}')["vu"], "")
    controler("aller et retour par la base", regles.lire(regles.ecrire({**neuve, "duree": "moins_30"}))["duree"], "moins_30")
    controler("une règle écrite n'est jamais vide", regles.ecrire(neuve) != "", True)

    regle = {**neuve, "rayon": "Vidéos perso", "vu": "non_vu", "duree": "moins_30", "etiquette": "cours"}
    dite = " ".join(f"{m['avant']} {m['mots']}" for m in regles.phrase(regle, ["cours", "famille"]))
    controler("la phrase", dite, "Dans les vidéos perso , tout ce qui est non vu , dure moins de 30 min , a été ajouté n'importe quand et porte l'étiquette cours")
    controler("une étiquette disparue reste dite", regles.phrase(regle, [])[-1]["mots"], "l'étiquette cours")

    controler("un appui passe au choix suivant", regles.suivante(neuve, "vu", [])["vu"], "non_vu")
    controler("après le dernier, retour au premier", regles.suivante({**neuve, "vu": "vu"}, "vu", [])["vu"], "")
    etapes, r = [], neuve
    for _ in range(4):
        r = regles.suivante(r, "etiquette", ["cours", "mer"])
        etapes.append(r["etiquette"])
    controler("les étiquettes défilent, puis « aucune », puis retour", etapes, ["cours", "mer", regles.SANS_ETIQUETTE, ""])
    controler("critère inconnu : règle inchangée", regles.suivante(neuve, "couleur", []), neuve)

    medias = [
        media("court non vu", "Vidéos perso", 12, age_jours=3),
        media("court vu", "Vidéos perso", 12, vu=1),
        media("long", "Vidéos perso", 45),
        media("film court", "Films", 20, age_jours=10),
        media("film commencé", "Films", 100, position=600, age_jours=200),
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
    controler("aucune étiquette", sorted(noms({**neuve, "etiquette": regles.SANS_ETIQUETTE})), ["film commencé", "film court", "pas mesuré"])

    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
