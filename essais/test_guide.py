"""
Essais du Guide, chaîne 0 : les règles (guide.py : anneau du zapping, fenêtre de la soirée, rangées, chaînes
présentées, fond sonore), puis le service des chaînes nourri par une bibliothèque fictive (aucun fichier lu) :
le Guide doit dire les mêmes horaires que la page Chaînes.

Lancement : python test_guide.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import random
import sys
from datetime import datetime
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
sys.path.insert(0, str(ICI))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

import test_chaines  # noqa: E402  (bibliothèque fictive et service nourri sans base, déjà essayés là)
from mire import guide  # noqa: E402

GRAINE = 7
SOIREE = datetime(2026, 12, 14, 20, 47)     # un lundi : Soir de semaine émet, Marathon est en relâche
echecs: list[str] = []


def controler(nom: str, vrai: bool) -> None:
    print(("  ok   " if vrai else "  ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def programme(debut: float, fin: float, titre: str = "t") -> dict:
    return {"debut": debut, "fin": fin, "titre": titre, "precision": "", "rayon": "Films"}


def morceau(chemin: str, genre: str) -> dict:
    return {"chemin": chemin, "genres": genre, "annee": 0, "vu": 0, "lectures": 0, "lu_le": 0}


def essais_des_regles() -> None:
    print("Règles")
    a_l_antenne = [1, 2, 4, 10]
    controler("zapping : Chaîne moins depuis la première mène au Guide", guide.voisine(a_l_antenne, 1, -1) == guide.NUMERO_GUIDE)
    controler("zapping : Chaîne plus depuis le Guide ouvre la première", guide.voisine(a_l_antenne, 0, 1) == 1)
    controler("zapping : Chaîne moins depuis le Guide ouvre la dernière", guide.voisine(a_l_antenne, 0, -1) == 10)
    controler("zapping : Chaîne plus depuis la dernière revient au Guide", guide.voisine(a_l_antenne, 10, 1) == guide.NUMERO_GUIDE)
    controler("zapping : entre deux chaînes, rien ne change", guide.voisine(a_l_antenne, 2, 1) == 4 and guide.voisine(a_l_antenne, 4, -1) == 2)
    controler("zapping : une chaîne fermée entre-temps mène à la première", guide.voisine(a_l_antenne, 7, 1) == 1)
    controler("zapping : sans chaîne à l'antenne, on reste au Guide", guide.voisine([], 0, 1) == guide.NUMERO_GUIDE)

    controler("fenêtre : de la demi-heure qui précède, deux heures et demie", guide.fenetre_soiree(20 * 60 + 47) == (1230.0, 150.0))
    controler("fenêtre : pile à la demi-heure, elle commence là", guide.fenetre_soiree(21 * 60)[0] == 1260)

    maintenant = 1247.0
    lignes = [
        {"numero": 2, "nom": "Jamais vus", "relache": "", "programmes": [programme(1200, 1240, "Fini"), programme(1240, 1300, "En cours"), programme(1300, 1400, "Après")]},
        {"numero": 9, "nom": "Marathon", "relache": "Le week-end seulement", "programmes": []},
        {"numero": 12, "nom": "Jeunesse", "relache": "Fin des programmes, reprise à 8 h 00", "programmes": []},
        {"numero": 13, "nom": "Vide", "relache": "", "programmes": []},
    ]
    rangees = guide.rangees(lignes, maintenant)
    controler("rangées : ni relâche, ni chaîne fermée, ni chaîne sans programme", [r["numero"] for r in rangees] == [2])
    etats = {p["titre"]: (p["enCours"], p["passe"]) for p in rangees[0]["programmes"]}
    controler("rangées : l'émission en cours est marquée, et elle seule",
              etats == {"Fini": (False, True), "En cours": (True, False), "Après": (False, False)})
    controler("rangées : les lignes reçues ne sont pas modifiées", "enCours" not in lignes[0]["programmes"][1])

    courts = [programme(1200 + 3 * n, 1203 + 3 * n, f"c{n}") for n in range(14)]
    blocs = guide.regrouper([programme(1150, 1200, "Film"), *courts, programme(1242, 1300, "Suite")])
    controler("blocs : les titres courts se réunissent, coupés à la demi-heure ; les longs restent seuls",
              [(b["titre"], b["debut"], b["fin"]) for b in blocs] ==
              [("Film", 1150, 1200), ("10 vidéos courtes", 1200, 1230), ("4 vidéos courtes", 1230, 1242), ("Suite", 1242, 1300)])
    controler("blocs : un titre court isolé garde son titre",
              [b["titre"] for b in guide.regrouper([programme(0, 50, "A"), programme(50, 52, "B"), programme(52, 99, "C")])] == ["A", "B", "C"])

    def clip(debut: float, seance: str, rang: int, total: int) -> dict:
        return {**programme(debut, debut + 8), "seance": seance, "rangSeance": rang, "totalSeance": total}

    # Huit minutes par clip, donc au-delà du seuil des titres courts : c'est la séance qui réunit, pas la durée.
    clips = [clip(1230, "Été 2024", 1, 2), clip(1238, "Été 2024", 2, 2), clip(1246, "Été 2024", 1, 2), clip(1254, "Hiver 2024-25", 1, 1)]
    blocs = guide.regrouper(clips)
    controler("blocs : une séance fait un bloc, rejouée elle en fait un autre",
              [(b["titre"], b["debut"], b["detail"]) for b in blocs] ==
              [("Été 2024", 1230, "2 clips"), ("Été 2024", 1246, "2 clips"), ("Hiver 2024-25", 1254, "1 clip")])
    souvenirs = [{"numero": 5, "nom": "Souvenirs", "relache": "", "programmes": clips}]
    controler("rangées : un bloc fini avant la fenêtre n'y paraît pas", len(guide.rangees(souvenirs, maintenant, 1246)[0]["programmes"]) == 2)
    presentee = guide.a_presenter([{**clips[1], "numero": 5}], 1240.0, guide.rangees(souvenirs, 1240.0, 1230))[0]
    controler("présentées : la séance, avec sa vraie heure de début et le clip où l'on en est",
              (presentee["titre"], presentee["debut"], presentee["fin"], presentee["precision"]) == ("Été 2024", 1230, 1246, "Clip 2 sur 2"))

    en_cours = [{**programme(1200, 1320), "numero": 10, "nom": "Soir"}, {**programme(1230, 1250), "numero": 2, "nom": "Jamais"},
                {**programme(0, 1440), "numero": 0, "nom": "Le Guide"}]
    presentees = guide.a_presenter(en_cours, maintenant)
    controler("présentées : dans l'ordre des numéros, sans le Guide lui-même", [p["numero"] for p in presentees] == [2, 10])
    controler("présentées : part écoulée et minutes restantes", abs(presentees[1]["part"] - 47 / 120) < 1e-9 and presentees[1]["reste"] == 73)
    controler("présentées : part bornée à 1, reste jamais négatif",
              guide.a_presenter([{**programme(1200, 1240), "numero": 3}], maintenant)[0]["part"] == 1 and
              guide.a_presenter([{**programme(1200, 1240), "numero": 3}], maintenant)[0]["reste"] == 0)

    jazz = [morceau(f"j{n}", "Jazz") for n in range(6)]
    rock = [morceau(f"r{n}", "Rock") for n in range(8)]
    fond = guide.chemins_du_fond(jazz + rock, 0, random.Random(GRAINE))
    controler("fond : les morceaux de la station Détente, eux seuls", sorted(fond) == sorted(m["chemin"] for m in jazz))
    controler("fond : sans assez de morceaux doux, le Guide est muet", guide.chemins_du_fond(jazz[:4] + rock, 0) == [])
    controler("fond : sans musique, le Guide est muet", guide.chemins_du_fond([], 0) == [])
    # Grande discothèque : la liste est coupée avant d'aller en base (fondDuGuide passe un « ? » par morceau,
    # SQLite refuse au-delà de 32 766 variables).
    grande = [morceau(f"/m/doux{i}.mp3", "Jazz") for i in range(40_000)]
    fond = guide.chemins_du_fond(grande, 0, random.Random(GRAINE))
    controler("fond : 40 000 morceaux doux, la liste reste bornée",
              0 < len(fond) <= guide.FOND_MORCEAUX_MAX)


def essais_du_service() -> None:
    print("Service des chaînes")
    service = test_chaines.ChainesFictives(test_chaines.bibliotheque_fictive(), lambda: SOIREE)
    donnees = service.leGuide()
    page_chaines = service.antenne(donnees["debut"], donnees["duree"])
    rangees = donnees["rangees"]
    controler("Guide : la fenêtre part de 20 h 30", donnees["debut"] == 20 * 60 + 30 and donnees["duree"] == guide.DUREE_SOIREE_MIN)
    controler("Guide : au moins une rangée, aucune en relâche", rangees and all(not r["relache"] for r in rangees))
    controler("Guide : Marathon (lundi, relâche) n'a pas de rangée", 9 not in {r["numero"] for r in rangees})
    # Le Guide réunit des blocs : chacun doit commencer et finir avec un programme de la page Chaînes (ou plus tôt que la
    # fenêtre, pour une séance déjà commencée), sans trou entre eux ; les blocs d'un seul titre gardent ce titre.
    fideles = True
    for rangee in rangees:
        page = next(ligne for ligne in page_chaines if ligne["numero"] == rangee["numero"])["programmes"]
        debuts, fins = {p["debut"]: p["titre"] for p in page}, {p["fin"] for p in page}
        blocs = rangee["programmes"]
        fideles &= blocs[-1]["fin"] == page[-1]["fin"] and blocs[0]["debut"] <= page[0]["debut"]
        fideles &= all(b["fin"] in fins for b in blocs) and all(b["debut"] in debuts for b in blocs[1:])
        fideles &= all(a["fin"] == b["debut"] for a, b in zip(blocs, blocs[1:]))
        fideles &= all(b["titre"] == debuts[b["debut"]] for b in blocs[1:] if b["nombre"] == 1 and not b["seance"])
    controler("Guide : mêmes horaires que la page Chaînes, rangée par rangée", bool(fideles))
    controler("Guide : une émission en cours par rangée", all(sum(p["enCours"] for p in r["programmes"]) == 1 for r in rangees))
    presentees = donnees["presentees"]
    controler("Guide : toutes les chaînes à l'antenne sont présentées, au-delà des cinq tuiles de l'accueil",
              len(presentees) == len(rangees) and len(presentees) > len(service.enCeMoment()))
    controler("Guide : chaque présentation a son image à montrer", all(p["chemin"] for p in presentees))
    premiere = presentees[0]["numero"]
    controler("zapping du service : Chaîne moins depuis la première mène au Guide", service.voisineAvecGuide(premiere, -1) == guide.NUMERO_GUIDE)
    controler("zapping du service : Chaîne plus depuis le Guide ouvre la première", service.voisineAvecGuide(guide.NUMERO_GUIDE, 1) == premiere)
    controler("zapping d'avant le Guide inchangé : voisine() ne mène jamais à 0", service.voisine(premiere, -1) != guide.NUMERO_GUIDE)


def main() -> int:
    appli = QCoreApplication.instance() or QCoreApplication(sys.argv)  # noqa: F841 (les minuteries du service en ont besoin)
    essais_des_regles()
    essais_du_service()
    if echecs:
        print(f"\n{len(echecs)} contrôle(s) en échec")
        return 1
    print("\nTout passe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
