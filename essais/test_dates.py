"""
Essais de la date de tournage : métadonnées, nom de fichier, date du fichier, fuseaux et refus.

Lancement : python test_dates.py   (code de sortie 1 si un contrôle échoue)
Les dates locales sont comparées à datetime(...).timestamp() : aucun essai ne suppose le fuseau de la machine.
"""

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire.dates import (  # noqa: E402
    ORIGINE_FICHIER, ORIGINE_INTERNE, ORIGINE_NOM,
    date_de_tournage, date_dans_metadonnees, date_dans_nom, jour_local, nom_d_appareil, titre_date,
)

# Horloge figée au 1er juin 2024 : le refus du futur ne dépend pas de la date réelle.
MAINTENANT = datetime(2024, 6, 1, 12, 0, 0).timestamp()


def local(annee: int, mois: int, jour: int, heure: int = 12, minute: int = 0, seconde: int = 0) -> float:
    return datetime(annee, mois, jour, heure, minute, seconde).timestamp()


def meta(metadonnees: dict) -> float:
    return date_dans_metadonnees(metadonnees, MAINTENANT)


def nom(texte: str) -> float:
    return date_dans_nom(texte, MAINTENANT)


UTC_JUILLET = 1689352330.0      # 2023-07-14T16:32:10Z

# (libellé, obtenu, attendu)
def controles() -> list[tuple[str, object, object]]:
    noel = local(2023, 12, 25, 14, 30, 12)
    noel_midi = local(2023, 12, 25)
    return [
        # --- Métadonnées : formats ---
        ("meta Z", meta({"creation_time": "2023-07-14T16:32:10.000000Z"}), UTC_JUILLET),
        ("meta Z sans fraction", meta({"creation_time": "2023-07-14T16:32:10Z"}), UTC_JUILLET),
        ("meta +0200", meta({"com.apple.quicktime.creationdate": "2023-07-14T18:32:10+0200"}), UTC_JUILLET),
        ("meta +02:00", meta({"creation_time": "2023-07-14T18:32:10+02:00"}), UTC_JUILLET),
        ("meta fractions et décalage", meta({"creation_time": "2023-07-14T18:32:10.123+02:00"}), UTC_JUILLET),
        ("meta espace au lieu de T", meta({"creation_time": "2023-07-14 16:32:10Z"}), UTC_JUILLET),
        ("meta sans fuseau = local", meta({"creation_time": "2023-07-14T16:32:10"}), local(2023, 7, 14, 16, 32, 10)),
        ("meta date seule = midi local", meta({"date": "2023-07-14"}), local(2023, 7, 14)),
        ("meta casse des clés", meta({"Creation_Time": "2023-07-14T16:32:10Z"}), UTC_JUILLET),
        ("meta Z = +0200 (même instant)", meta({"creation_time": "2023-07-14T16:32:10Z"}),
         meta({"creation_time": "2023-07-14T18:32:10+0200"})),
        # --- Métadonnées : ordre des clés ---
        ("clé apple avant creation_time",
         meta({"creation_time": "2020-01-01T00:00:00Z", "com.apple.quicktime.creationdate": "2023-07-14T18:32:10+0200"}), UTC_JUILLET),
        ("creation_time avant date_recorded",
         meta({"date_recorded": "2020-01-01", "creation_time": "2023-07-14T16:32:10Z"}), UTC_JUILLET),
        ("date_recorded avant date", meta({"date": "2020-01-01", "date_recorded": "2023-07-14T16:32:10Z"}), UTC_JUILLET),
        # --- Métadonnées : refus, puis clé suivante ---
        ("meta illisible", meta({"creation_time": "hier soir"}), 0.0),
        ("meta vide", meta({}), 0.0),
        ("meta année 1904", meta({"creation_time": "1904-01-01T00:00:00Z"}), 0.0),
        ("meta année 1970", meta({"creation_time": "1970-01-01T00:00:00Z"}), 0.0),
        ("meta futur", meta({"creation_time": "2030-01-01T00:00:00Z"}), 0.0),
        ("meta demain toléré", meta({"creation_time": "2024-06-02T08:00:00"}), local(2024, 6, 2, 8)),
        ("meta après demain refusé", meta({"creation_time": "2024-06-03T12:00:00"}), 0.0),
        ("meta refus puis clé suivante",
         meta({"com.apple.quicktime.creationdate": "n'importe quoi", "creation_time": "1904-01-01T00:00:00Z", "date": "2023-07-14"}),
         local(2023, 7, 14)),
        # --- Noms : formats ---
        ("nom compact", nom("20231225_143012"), noel),
        ("nom VID_", nom("VID_20231225_143012.mp4"), noel),
        ("nom IMG_", nom("IMG_20231225_143012"), noel),
        ("nom PXL_ millisecondes", nom("PXL_20231225_143012345.mp4"), noel),
        ("nom WhatsApp date seule", nom("VID-20231225-WA0001.mp4"), noel_midi),
        ("nom ISO points", nom("2023-12-25 14.30.12.mov"), noel),
        ("nom ISO tirets", nom("2023-12-25_14-30-12"), noel),
        ("nom ISO date seule", nom("2023-12-25.mp4"), noel_midi),
        ("nom français tirets", nom("25-12-2023.mp4"), noel_midi),
        ("nom français points", nom("25.12.2023"), noel_midi),
        # --- Noms : refus ---
        ("nom chiffres collés", nom("1234202312259999"), 0.0),
        ("nom mois 13", nom("VID_20231325_143012.mp4"), 0.0),
        ("nom 30 février", nom("20230230_143012"), 0.0),
        ("nom 30 février français", nom("30-02-2023.mp4"), 0.0),
        ("nom année avant 1990", nom("19851225_143012"), 0.0),
        ("nom futur", nom("VID_20301225_143012.mp4"), 0.0),
        ("nom GoPro", nom("GOPR0042.MP4"), 0.0),
        ("nom Nikon", nom("DSC_1234.MOV"), 0.0),
        ("nom année seule", nom("Vacances 2019.mp4"), 0.0),
        # --- Ordre des trois sources ---
        ("source interne", date_de_tournage({"creation_time": "2023-07-14T16:32:10Z"}, "20231225_143012.mp4", 5.0, MAINTENANT),
         (UTC_JUILLET, ORIGINE_INTERNE)),
        ("source nom", date_de_tournage({}, "20231225_143012.mp4", 5.0, MAINTENANT), (noel, ORIGINE_NOM)),
        ("source fichier", date_de_tournage({}, "GOPR0042.MP4", 1700000000.0, MAINTENANT), (1700000000.0, ORIGINE_FICHIER)),
        ("aucune source", date_de_tournage({}, "GOPR0042.MP4", 0.0, MAINTENANT), (0.0, "")),
        ("interne refusée, nom pris",
         date_de_tournage({"creation_time": "1904-01-01T00:00:00Z"}, "20231225_143012.mp4", 5.0, MAINTENANT), (noel, ORIGINE_NOM)),
        # --- Jour local ---
        ("jour_local", jour_local(local(2023, 12, 25, 23, 59)), "2023-12-25"),
        # --- Titre daté des vidéos au nom d'appareil ---
        ("noms d'appareil", [nom_d_appareil(n) for n in ("VID 20231225 143012", "IMG 1234", "GOPR0042", "20231225 143012",
                                                         "WhatsApp Video 2023-12-25 at 14 30 12", "PXL 20230101 123456789")], [True] * 6),
        ("noms donnés par quelqu'un", [nom_d_appareil(n) for n in ("Mariage Paul", "Noël 2023", "Vacances 2019 03", "")], [False] * 4),
        ("titre daté", titre_date(local(2023, 12, 25, 14, 5), ORIGINE_NOM), "25 décembre 2023, 14 h 05"),
        ("titre daté, premier du mois", titre_date(local(2024, 3, 1, 9, 0), ORIGINE_INTERNE), "1er mars 2024, 9 h 00"),
        ("titre daté sans heure quand la date vient du fichier", titre_date(local(2023, 12, 25, 14, 5), ORIGINE_FICHIER), "25 décembre 2023"),
        ("jour_local zéro", jour_local(0.0), ""),
    ]


def main() -> int:
    echecs = 0
    liste = controles()
    for libelle, obtenu, attendu in liste:
        if obtenu != attendu:
            echecs += 1
            print(f"ÉCHEC  {libelle}\n   attendu {attendu}\n   obtenu  {obtenu}")
    print(f"{len(liste) - echecs} contrôles réussis sur {len(liste)}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
