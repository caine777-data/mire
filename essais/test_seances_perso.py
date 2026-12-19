"""
Essais des séances de la chaîne Souvenirs (seances_perso.py) : découpage par saison, séances ni trop courtes ni
trop longues, clips sans date, puis la chaîne composée par chaines.py (mêmes clips, séances entières).

Lancement : python test_seances_perso.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
from datetime import date, datetime
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
sys.path.insert(0, str(ICI))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

import test_chaines  # noqa: E402  (la ligne de base fictive)
from mire import chaines, seances_perso  # noqa: E402

JOUR = date(2026, 12, 14)
echecs: list[str] = []


def controler(nom: str, vrai: bool) -> None:
    print(("  ok   " if vrai else "  ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def clip(nom: str, quand: datetime | None, minutes: float) -> dict:
    return {"chemin": nom, "tournage": quand.timestamp() if quand else 0, "date_fichier": 0, "duree": minutes * 60}


def serie(annee: int, mois: int, nombre: int, minutes: float) -> list[dict]:
    """Des clips d'un même mois, donnés du dernier au premier tourné : le découpage doit les remettre en ordre."""
    return [clip(f"{annee}-{mois}-{n}", datetime(annee, mois, n + 1, 12), minutes) for n in reversed(range(nombre))]


def noms(videos: list[dict]) -> list[str]:
    return [s.nom for s in seances_perso.decouper(videos)]


def essais_du_decoupage() -> None:
    print("Découpage")
    seance = seances_perso.decouper(serie(2024, 7, 12, 2.5))
    controler("douze clips d'été : une séance, dans l'ordre du tournage",
              [s.nom for s in seance] == ["Été 2024"] and [v["chemin"] for v in seance[0].videos] == [f"2024-7-{n}" for n in range(12)])
    controler("l'hiver réunit décembre et janvier sous ses deux années", noms(serie(2024, 12, 4, 3) + serie(2025, 1, 4, 3)) == ["Hiver 2024-25"])
    controler("l'hiver du changement de siècle s'écrit sur deux chiffres", noms(serie(1999, 12, 5, 4)) == ["Hiver 1999-00"])
    longues = seances_perso.decouper(serie(2023, 7, 30, 5))
    durees = [sum(v["duree"] for v in s.videos) / 60 for s in longues]
    controler("un long été se coupe en séances de durées proches, sans perdre un clip",
              len(longues) == 4 and {s.nom for s in longues} == {"Été 2023"} and max(durees) <= 45 and min(durees) >= 15
              and sum(len(s.videos) for s in longues) == 30)
    controler("des saisons maigres font une année", noms(serie(2019, 4, 3, 3) + serie(2019, 10, 3, 3)) == ["Année 2019"])
    reste = seances_perso.decouper(serie(2015, 4, 1, 3) + [clip("sans date", None, 2)])
    controler("le reste et les clips sans date : « Souvenirs mêlés »", [s.nom for s in reste] == ["Souvenirs mêlés"] and len(reste[0].videos) == 2)
    controler("une seule très longue vidéo reste entière", [len(s.videos) for s in seances_perso.decouper(serie(2022, 8, 1, 120))] == [1])
    controler("sans vidéo, aucune séance", seances_perso.decouper([]) == [])


def essais_de_la_chaine() -> None:
    print("Chaîne Souvenirs")
    medias = [test_chaines.media(f"perso/{a}-{m}-{n}.mp4", "Vidéos perso", 3, tournage=datetime(a, m, n + 1, 12).timestamp())
              for a, m in ((2023, 7), (2024, 4), (2024, 7)) for n in range(8)]
    chaine = next(c for c in chaines.composer(medias, [], JOUR) if c.numero == chaines.NUMERO_SOUVENIRS)
    controler("chaque clip passe une fois", sorted(p.chemin for e in chaine.emissions for p in e.pistes) == sorted(m["chemin"] for m in medias))
    ete = next(e for e in chaine.emissions if e.titre == "Été 2023")
    controler("une séance est une émission, clip après clip", len(chaine.emissions) == 3 and ete.precision == "Souvenirs, 8 clips"
              and [p.chemin for p in ete.pistes] == [f"Z:/perso/2023-7-{n}.mp4" for n in range(8)])
    passage = chaines.Passage(ete, 3600, 3600 + ete.duree)
    controler("prise en cours de route : le bon clip, au bon endroit", chaines.point_de_lecture(passage, 3600 + 2 * 180 + 30) == (2, 30))
    seule = chaines.composer([test_chaines.media("perso/Mariage.mp4", "Vidéos perso", 260, tournage=datetime(2024, 7, 1, 12).timestamp())], [], JOUR)
    controler("une séance d'une seule vidéo garde le titre de la vidéo",
              [e.titre for c in seule if c.numero == chaines.NUMERO_SOUVENIRS for e in c.emissions] == ["Mariage"])
    a_l_envers = next(c for c in chaines.composer(medias[::-1], [], JOUR) if c.numero == chaines.NUMERO_SOUVENIRS)
    controler("même ordre sur tous les postes", a_l_envers.emissions == chaine.emissions)
    ordres = {tuple(e.titre for e in next(c for c in chaines.composer(medias, [], date(2026, 12, j)) if c.numero == chaines.NUMERO_SOUVENIRS).emissions)
              for j in range(1, 15)}
    controler("l'ordre des séances change selon le jour", len(ordres) > 1)


def main() -> int:
    essais_du_decoupage()
    essais_de_la_chaine()
    if echecs:
        print(f"\n{len(echecs)} contrôle(s) en échec")
        return 1
    print("\nTout passe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
