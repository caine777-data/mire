"""
Essais des étiquettes libres (etiquettes.py) : poser, retirer, compter, filtrer, et échange entre deux postes.

Lancement : python test_etiquettes.py   (code de sortie 1 si un contrôle échoue)
"""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire import etiquettes  # noqa: E402

RESULTATS: list[bool] = []


def controler(libelle: str, obtenu, attendu) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    if not reussi:
        print(f"ÉCHEC  {libelle}\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}")


def base_d_essai(chemins: dict[str, str]) -> sqlite3.Connection:
    """Une base en mémoire avec juste ce que lisent les étiquettes : la vue des fichiers présents et leur rayon."""
    base = sqlite3.connect(":memory:")
    base.row_factory = sqlite3.Row
    base.execute("CREATE TABLE presents (chemin TEXT PRIMARY KEY, rayon TEXT NOT NULL)")
    base.executemany("INSERT INTO presents VALUES (?, ?)", chemins.items())
    base.executescript(etiquettes.SCHEMA)
    return base


def main() -> int:
    base = base_d_essai({"a": "Vidéos perso", "b": "Vidéos perso", "c": "Vidéos perso", "f": "Films"})

    controler("nom resserré", etiquettes.normaliser("  Noël   chez  Mamie "), "Noël chez Mamie")
    controler("nom borné", len(etiquettes.normaliser("x" * 100)), etiquettes.LONGUEUR_MAX)
    etiquettes.poser(base, ["a"], "   ", 1)
    controler("un nom vide ne pose rien", etiquettes.connues(base), [])

    etiquettes.poser(base, ["a", "b"], "famille", 10)
    etiquettes.poser(base, ["a"], "mer", 11)
    etiquettes.poser(base, ["c"], "Famille", 12)
    etiquettes.poser(base, ["f"], "à revoir", 13)
    controler("même étiquette quelle que soit la casse, les plus portées d'abord",
              etiquettes.connues(base), [{"nom": "famille", "nombre": 3}, {"nom": "à revoir", "nombre": 1}, {"nom": "mer", "nombre": 1}])
    controler("limitées à un rayon", [e["nom"] for e in etiquettes.connues(base, "Vidéos perso")], ["famille", "mer"])
    controler("par vidéo", etiquettes.par_chemin(base)["a"], ["famille", "mer"])
    controler("portée dans une sélection", etiquettes.pour_selection(base, ["a", "b"], "Vidéos perso"),
              [{"nom": "famille", "portee": "toutes"}, {"nom": "mer", "portee": "partie"}])
    controler("une étiquette d'un autre rayon se voit si la sélection la porte",
              [e["nom"] for e in etiquettes.pour_selection(base, ["f"], "Vidéos perso")], ["à revoir", "famille", "mer"])

    videos = [{"chemin": c} for c in "abc"]
    posees = etiquettes.par_chemin(base)
    controler("filtre par nom", [v["chemin"] for v in etiquettes.garder(videos, posees, "MER")], ["a"])
    controler("sans filtre", len(etiquettes.garder(videos, posees, "")), 3)
    etiquettes.retirer(base, ["c"], "famille", 20)
    posees = etiquettes.par_chemin(base)
    controler("retirée, elle ne compte plus", "c" in posees, False)
    controler("filtre sans étiquette", [v["chemin"] for v in etiquettes.garder(videos, posees, etiquettes.SANS_ETIQUETTE)], ["c"])
    base.execute("DELETE FROM presents WHERE chemin = 'b'")
    controler("un fichier absent ne compte pas", etiquettes.connues(base, "Vidéos perso")[0], {"nom": "famille", "nombre": 1})

    # Deux postes voient les mêmes fichiers sous des chemins différents ; la clé portable est ici le nom en majuscule.
    autre = base_d_essai({"/nas/a": "Vidéos perso", "/nas/c": "Vidéos perso"})
    lignes = etiquettes.exporter(base, lambda chemin: chemin.upper() if chemin != "f" else "")
    controler("un fichier sans clé portable n'est pas partagé", sorted({ligne[0] for ligne in lignes}), ["A", "B", "C"])
    chemin_de = lambda cle: {"A": "/nas/a", "C": "/nas/c"}.get(cle, "")  # noqa: E731
    controler("l'autre poste reprend ce qui le concerne", etiquettes.integrer(autre, lignes, chemin_de), 3)
    controler("étiquettes reprises, retrait compris", etiquettes.par_chemin(autre), {"/nas/a": ["famille", "mer"]})
    controler("rien à reprendre la deuxième fois", etiquettes.integrer(autre, lignes, chemin_de), 0)
    etiquettes.poser(autre, ["/nas/c"], "famille", 30)      # reposée après le retrait : le dernier geste gagne
    retour = etiquettes.exporter(autre, lambda chemin: chemin[-1].upper())
    controler("le premier poste reprend le geste le plus récent", etiquettes.integrer(base, retour, lambda cle: cle.lower()), 1)
    controler("étiquette revenue", etiquettes.par_chemin(base).get("c"), ["famille"])
    etiquettes.retirer(base, ["a"], "mer", 5)               # geste plus ancien que celui de l'autre poste (11)
    controler("un geste plus ancien ne s'impose pas", etiquettes.integrer(autre, etiquettes.exporter(base, str.upper), chemin_de), 0)
    controler("lignes abîmées ignorées", etiquettes.integrer(autre, [["A"], ["A", "x", "hier", 0], None, ["A", "", 99, 0]], chemin_de), 0)

    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
