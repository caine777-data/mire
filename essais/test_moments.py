"""
Essais de la frise des vidéos perso : regroupement par jour, ordre, « Ce jour-là ».

Lancement : python test_moments.py   (code de sortie 1 si un contrôle échoue)
"""

import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire.moments import composer_frise, moment_de_ce_jour, moments_par_jour  # noqa: E402

RESULTATS: list[bool] = []


def controler(libelle: str, obtenu, attendu) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    if not reussi:
        print(f"ÉCHEC  {libelle}\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}")


def video(nom: str, quand: datetime | None, duree: float = 10.0) -> dict:
    return {"chemin": f"perso/{nom}.mp4", "titre": nom, "tournage": quand.timestamp() if quand else 0.0, "duree": duree, "vignette": ""}


VIDEOS = [
    video("plage 2", datetime(2025, 8, 12, 15, 7), 20),
    video("plage 1", datetime(2025, 8, 12, 10, 42), 30),
    video("rando", datetime(2025, 8, 14, 9, 30)),
    video("anniversaire", datetime(2025, 3, 9, 15, 2)),
    video("noel", datetime(2023, 12, 24, 19, 12)),
    video("patinoire", datetime(2023, 12, 14, 16, 50)),
    video("minuit", datetime(2024, 12, 31, 23, 59)),
    video("jour de l'an", datetime(2025, 1, 1, 0, 1)),
    video("inconnue", None),
]


def main() -> int:
    moments = moments_par_jour(VIDEOS)
    controler("moments du plus récent au plus ancien, sans date en dernier", [m["cle"] for m in moments],
              ["2025-08-14", "2025-08-12", "2025-03-09", "2025-01-01", "2024-12-31", "2023-12-24", "2023-12-14", ""])
    plage = moments[1]
    controler("clips d'un moment dans l'ordre du tournage", [c["titre"] for c in plage["clips"]], ["plage 1", "plage 2"])
    controler("heures de début et de fin", (plage["debut"], plage["fin"]), ("10:42", "15:07"))
    controler("durée d'un moment", plage["duree"], 50)
    controler("nom d'un jour", plage["jour"], "12 août")
    controler("minuit sépare deux moments", (moments[3]["jour"], moments[4]["jour"]), ("1er janvier", "31 décembre"))
    controler("moment sans date", (moments[-1]["jour"], moments[-1]["clips"][0]["heure"]), ("Sans date", ""))

    frise = composer_frise(VIDEOS, date(2026, 12, 13))
    controler("lignes de la frise", [(ligne["type"], ligne.get("titre") or ligne.get("nom")) for ligne in frise["lignes"]],
              [("annee", "2025"), ("mois", "Août"), ("mois", "Mars"), ("mois", "Janvier"), ("annee", "2024"), ("mois", "Décembre"),
               ("annee", "2023"), ("mois", "Décembre"), ("annee", "Sans date"), ("mois", "")])
    controler("compte et durée d'une année", (frise["lignes"][0]["nombre"], frise["lignes"][0]["duree"]), (5, 80))
    controler("deux moments dans le même mois", [m["jour"] for m in frise["lignes"][1]["moments"]], ["14 août", "12 août"])
    controler("ce jour-là : le plus proche dans la marge", (frise["ceJour"].get("cle"), frise["ceJour"].get("phrase")),
              ("2023-12-14", "Ce jour-là, il y a 3 ans"))
    controler("ce jour-là : il y a un an", moment_de_ce_jour(moments, date(2026, 8, 13)).get("phrase"), "Ce jour-là, il y a un an")
    controler("ce jour-là : à écart égal, le plus récent", moment_de_ce_jour(moments, date(2026, 8, 13)).get("cle"), "2025-08-14")
    controler("ce jour-là : rien hors de la marge", moment_de_ce_jour(moments, date(2026, 6, 1)), {})
    controler("ce jour-là : jamais l'année en cours", moment_de_ce_jour(moments, date(2025, 8, 12)), {})
    controler("ce jour-là : à cheval sur le nouvel an", moment_de_ce_jour(moments, date(2026, 1, 2)).get("cle"), "2025-01-01")
    controler("frise vide", composer_frise([], date(2026, 12, 13)), {"lignes": [], "ceJour": {}})

    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
