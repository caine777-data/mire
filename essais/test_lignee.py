"""
Essais de « Dans la lignée de ce morceau » : les règles (lignee.py : cercles, raisons, fournées), puis la
bibliothèque sur la base d'essai de fabriquer_bibliotheque_lignee.py, garnie sans écrire de fichier son.

Lancement : python test_lignee.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import random
import shutil
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
sys.path.insert(0, str(ICI))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

import fabriquer_bibliotheque_lignee as fabrique  # noqa: E402
from mire import lignee  # noqa: E402
from mire.bibliotheque import RAYON_FILMS, Bibliotheque  # noqa: E402

GRAINE = 7
echecs: list[str] = []


def controler(nom: str, vrai: bool) -> None:
    print(("  ok   " if vrai else "  ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def morceau(chemin: str, artiste: str = "", genres: tuple[str, ...] = (), annee: int = 0) -> dict:
    return {"chemin": chemin, "artiste": artiste, "genres": list(genres), "annee": annee}


def essais_des_regles() -> None:
    origine = morceau("o", "Claire Aubrac", ("Chanson", "Variété"), 1974)
    controler("cercle : même artiste, à la casse et aux espaces près", lignee.cercle(origine, morceau("a", "claire  AUBRAC")) == lignee.ARTISTE)
    controler("cercle : genre commun dans la même décennie", lignee.cercle(origine, morceau("b", "X", ("chanson",), 1979)) == lignee.EPOQUE)
    controler("cercle : genre commun, autre décennie", lignee.cercle(origine, morceau("c", "X", ("Variété",), 1980)) == lignee.GENRE)
    controler("cercle : genre commun, année inconnue", lignee.cercle(origine, morceau("d", "X", ("Chanson",), 0)) == lignee.GENRE)
    controler("cercle : rien de commun", lignee.cercle(origine, morceau("e", "X", ("Jazz",), 1974)) == "")
    controler("cercle : deux morceaux sans artiste ne sont pas du même artiste", lignee.cercle(morceau("o"), morceau("f")) == "")
    controler("raison : même artiste", lignee.raison(origine, morceau("a", "Claire Aubrac")) == "même artiste")
    controler("raison : genre et décennie", lignee.raison(origine, morceau("b", "X", ("Chanson",), 1979)) == "chanson · années 70")
    controler("raison : genre seul, celui qui est commun", lignee.raison(origine, morceau("c", "X", ("Variété",), 1980)) == "variété")
    controler("décennie : 2008 se dit « années 2000 », 1905 « années 1900 »", lignee.nom_decennie(2008) == "années 2000" and lignee.nom_decennie(1905) == "années 1900")
    controler("départ : impossible sans artiste ni genre", not lignee.peut_partir(morceau("o", " ", (), 1974)))
    controler("départ : un genre suffit", lignee.peut_partir(morceau("o", "", ("Jazz",))))

    artiste = [morceau(f"a{rang}", "Claire Aubrac") for rang in range(12)]
    epoque = [morceau(f"e{rang}", "X", ("Chanson",), 1970 + rang) for rang in range(6)]
    genre = [morceau(f"g{rang}", "X", ("Chanson",), 1990) for rang in range(4)]
    autres = [morceau("j", "Y", ("Jazz",), 1974), origine]
    tous = artiste + epoque + genre + autres
    fournee = lignee.composer(origine, tous, set(), random.Random(GRAINE))
    chemins = [chemin for chemin, _ in fournee]
    controler("fournée : tout ce qui est proche, rien d'autre, ni l'origine", sorted(chemins) == sorted(m["chemin"] for m in artiste + epoque + genre))
    controler("fournée : aucun morceau deux fois", len(set(chemins)) == len(chemins))
    cercles = [chemin[0] for chemin in chemins]
    controler("fournée : artiste (plafonné), puis époque, puis genre, puis le reste de l'artiste",
              cercles == ["a"] * lignee.PART_ARTISTE + ["e"] * 6 + ["g"] * 4 + ["a"] * (12 - lignee.PART_ARTISTE))
    controler("fournée : l'ordre d'un cercle est tiré au sort", chemins[:lignee.PART_ARTISTE] != sorted(chemins[:lignee.PART_ARTISTE])
              or lignee.composer(origine, tous, set(), random.Random(GRAINE + 1)) != fournee)
    controler("fournée : la raison accompagne chaque morceau", dict(fournee)["e0"] == "chanson · années 70" and dict(fournee)["g0"] == "chanson")
    controler("fournée : la taille demandée est respectée", len(lignee.composer(origine, tous, set(), random.Random(GRAINE), 5)) == 5)
    suite = lignee.composer(origine, tous, set(chemins[:20]), random.Random(GRAINE))
    controler("fournée suivante : ce qui est déjà passé n'y revient pas", sorted(c for c, _ in suite) == sorted(chemins[20:]))
    controler("fournée : lignée épuisée, liste vide", lignee.composer(origine, tous, set(chemins), random.Random(GRAINE)) == [])


def essais_de_la_bibliotheque(dossier: Path) -> None:
    biblio = Bibliotheque(dossier / "donnees")
    biblio._hasard = random.Random(GRAINE)
    fabrique.garnir(biblio, dossier, 1000.0)
    chemin = {titre: str(fabrique.chemin_de(dossier, titre)) for titre, *_ in fabrique.MORCEAUX}
    origine = chemin[fabrique.ORIGINE]
    # Un morceau du même artiste rangé dans un autre rayon, et un autre dont le disque est éteint : aucun ne doit sortir.
    biblio.base.execute("UPDATE medias SET rayon = ? WHERE chemin = ?", (RAYON_FILMS, chemin["Rue des Martyrs"]))
    biblio.base.execute("UPDATE medias SET absent_depuis = 5 WHERE chemin = ?", (chemin["Le Dernier Tram"],))

    fournee = biblio.lignee(origine, [])
    raisons = {Path(ligne["chemin"]).stem: ligne["raison"] for ligne in fournee}
    controler("lignée : les morceaux proches du rayon, et eux seuls", set(raisons) == {
        "Septembre à Sète", "La Valse des lampions", "Les Quais sous la pluie", "Dimanche à Belleville", "Un café, l'addition",
        "Mademoiselle Printemps", "Le Phare d'Eckmühl"})
    controler("lignée : le même artiste en tête", Path(fournee[0]["chemin"]).stem == "Septembre à Sète" and fournee[0]["raison"] == "même artiste")
    controler("lignée : la décennie avant le genre seul",
              [ligne["raison"] for ligne in fournee[1:]] == ["chanson · années 70"] * 4 + ["chanson"] * 2)
    controler("lignée : ni un autre rayon, ni un disque éteint, ni un autre genre",
              not {"Rue des Martyrs", "Le Dernier Tram", "Tempo des docks", fabrique.SEUL_DE_SON_GENRE} & set(raisons))
    suite = biblio.lignee(origine, [origine] + [ligne["chemin"] for ligne in fournee[:5]])
    controler("lignée : la suite ne redonne pas ce qui est passé", [ligne["chemin"] for ligne in suite] and
              {ligne["chemin"] for ligne in suite} == {ligne["chemin"] for ligne in fournee[5:]})
    controler("lignée : épuisée, plus rien", biblio.lignee(origine, [ligne["chemin"] for ligne in fournee]) == [])
    controler("lignée : chemin inconnu, rien", biblio.lignee("Z:\\nulle part.flac", []) == [])

    controler("refus : aucun pour un morceau qui a des proches", biblio.refusDeLignee(origine) == "")
    controler("refus : morceau sans étiquette", biblio.refusDeLignee(chemin[fabrique.SANS_ETIQUETTE]) == "Ni artiste ni genre dans ce fichier")
    controler("refus : seul de son genre et de son artiste", biblio.refusDeLignee(chemin[fabrique.SEUL_DE_SON_GENRE]) == "Rien de proche dans ce rayon")
    # Les candidats de la lignée sont gardés en mémoire (Bibliotheque._candidats_de_lignee) : un changement de la base
    # doit se voir à la fournée suivante. Le morceau seul de son genre prend celui de l'origine.
    biblio.base.execute("UPDATE medias SET genres = (SELECT genres FROM medias WHERE chemin = ?) WHERE chemin = ?",
                        (origine, chemin[fabrique.SEUL_DE_SON_GENRE]))
    biblio.base.commit()
    controler("lignée : un genre changé dans la base se voit aussitôt",
              chemin[fabrique.SEUL_DE_SON_GENRE] in {ligne["chemin"] for ligne in biblio.lignee(origine, [])})
    biblio.fermer()


def main() -> int:
    appli = QCoreApplication(sys.argv)  # noqa: F841  (les signaux de la bibliothèque demandent une application)
    dossier = Path(tempfile.mkdtemp(prefix="mire_lignee_"))
    try:
        essais_des_regles()
        essais_de_la_bibliotheque(dossier)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    if echecs:
        print(f"\n{len(echecs)} contrôle(s) en échec")
        return 1
    print("\nTout passe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
