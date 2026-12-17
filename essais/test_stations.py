"""
Essais des stations maison (stations.py) : familles de genre, stations par écoute, ambiances, décennies, seuil.

Lancement : python test_stations.py   (code de sortie 1 si un contrôle échoue)
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire import stations  # noqa: E402

RESULTATS: list[bool] = []
MAINTENANT = 2_000 * stations.JOUR_S


def controler(libelle: str, obtenu, attendu) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    if not reussi:
        print(f"ÉCHEC  {libelle}\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}")


def morceau(chemin: str, genre: str = "", annee: int = 0, vu: int = 0, lectures: int = 0, ecoute_il_y_a_jours: float = 0) -> dict:
    lu_le = MAINTENANT - ecoute_il_y_a_jours * stations.JOUR_S if ecoute_il_y_a_jours else 0
    return {"chemin": chemin, "genres": genre, "annee": annee, "vu": vu, "lectures": lectures, "lu_le": lu_le}


def main() -> int:
    controler("genre simple", stations.famille_de("Jazz"), "Jazz")
    controler("casse et mot composé", stations.famille_de("HARD ROCK"), "Rock")
    controler("le métal n'est pas rangé en rock", stations.famille_de("Heavy Metal"), "Métal")
    controler("jazz rock : la première famille l'emporte", stations.famille_de("Jazz Rock"), "Jazz")
    controler("genre en français", stations.famille_de("Chanson française"), "Chanson française")
    controler("genre inconnu ou absent", (stations.famille_de("Divers"), stations.famille_de(""), stations.famille_de(None)), ("", "", ""))

    jazz = [morceau(f"j{i}", "Jazz", 1959) for i in range(6)]
    rock = [morceau(f"r{i}", "Rock", 1975, vu=1, lectures=i, ecoute_il_y_a_jours=400) for i in range(6)]
    blues = [morceau(f"b{i}", "Blues", 1961, vu=1, lectures=1, ecoute_il_y_a_jours=10) for i in range(3)]
    tous = jazz + rock + blues
    cles = {s["cle"]: s["nombre"] for s in stations.composer(tous, MAINTENANT)}
    controler("jamais entendus : ni vus ni comptés", cles.get("jamais"), 6)
    controler("perdus de vue : écoutés il y a plus d'un an", cles.get("perdus"), 6)
    controler("les usés : au moins deux lectures, en nombre insuffisant ici", "uses" in cles, False)
    controler("une station par genre assez fourni", (cles.get("genre:Jazz"), cles.get("genre:Rock")), (6, 6))
    controler("trois morceaux ne font pas une station", "genre:Blues" in cles, False)
    controler("ambiance : réunion de familles", (cles.get("ambiance:Sport"), cles.get("ambiance:Détente")), (6, 9))
    controler("décennies", (cles.get("decennie:1950"), cles.get("decennie:1970"), "decennie:1960" in cles), (6, 6, False))
    controler("sans morceaux, aucune station", stations.composer([], MAINTENANT), [])

    uses = [morceau(f"u{i}", lectures=i + 2, vu=1, ecoute_il_y_a_jours=1) for i in range(60)]
    controler("les usés sont bornés", {s["cle"]: s["nombre"] for s in stations.composer(uses, MAINTENANT)}.get("uses"), stations.USES_MAX)
    chemins = stations.chemins_de("uses", uses, MAINTENANT, random.Random(1))
    controler("les usés gardent les plus joués", set(chemins), {f"u{i}" for i in range(10, 60)})

    controler("les morceaux d'une station, mêlés", sorted(stations.chemins_de("genre:Jazz", tous, MAINTENANT, random.Random(1))), [f"j{i}" for i in range(6)])
    controler("le tirage dépend du hasard fourni", stations.chemins_de("genre:Jazz", tous, MAINTENANT, random.Random(1))
              != stations.chemins_de("genre:Jazz", tous, MAINTENANT, random.Random(2)), True)
    controler("station inconnue : liste vide", stations.chemins_de("genre:Polka", tous, MAINTENANT), [])

    # Calcul gardé pour la même liste et la même heure (audit de rapidité 0.65) ; une autre liste le refait.
    controler("même liste, même heure : calcul repris", stations._toutes(tous, MAINTENANT) is stations._toutes(tous, MAINTENANT + 60), True)
    controler("une heure plus tard : recalculé", stations._toutes(tous, MAINTENANT) is stations._toutes(tous, MAINTENANT + 3600), False)
    autre = list(tous) + [morceau(f"j{i}", "Jazz", 1959) for i in range(6, 9)]
    controler("autre liste : recalculée", {s["cle"]: s["nombre"] for s in stations.composer(autre, MAINTENANT)}["genre:Jazz"], 9)

    print(f"{sum(RESULTATS)}/{len(RESULTATS)} contrôles réussis")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
