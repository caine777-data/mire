"""
Essai des chaînes thématiques : composition, grille du jour, prise en cours de route.

Travaille sur une bibliothèque fictive (aucun fichier n'est lu) : seul le calcul est contrôlé.
Lancement : python test_chaines.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import sys
from datetime import date, datetime
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from mire import chaines  # noqa: E402

SAMEDI = date(2026, 12, 12)
LUNDI = date(2026, 12, 14)
MINUTE = 60
ANCIEN = datetime(2020, 1, 1).timestamp()
RECENT = datetime(2026, 12, 1).timestamp()

echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def media(chemin: str, rayon: str, minutes: float, **plus) -> dict:
    fiche = {"chemin": "Z:/" + chemin, "cle": chemin.casefold(), "titre": Path(chemin).stem, "sous_titre": Path(chemin).parent.name,
             "rayon": rayon, "genre": "audio" if rayon == "Musique" else "video", "duree": minutes * MINUTE, "position": 0, "vu": 0,
             "lu_le": 0, "ajoute": RECENT, "date_fichier": 0, "annee": 0, "serie": "", "saison": 0, "episode": 0}
    fiche.update(plus)
    return fiche


def bibliotheque_fictive() -> list[dict]:
    medias = [media(f"films/Long {n}.mkv", "Films", 100 + n, annee=2000 + n) for n in range(8)]
    medias[0]["vu"], medias[0]["lu_le"] = 1, RECENT       # un film déjà vu : il doit passer après les autres
    medias += [media(f"films/Court {n}.mkv", "Films", 80 + n) for n in range(6)]
    for serie, saisons in (("Brigade", 2), ("Hautes Terres", 1)):
        for saison in range(1, saisons + 1):
            medias += [media(f"series/{serie}/S{saison:02d}E{e:02d}.mkv", "Séries", 45, serie=serie, saison=saison, episode=e, titre=f"S{saison:02d}E{e:02d}")
                       for e in range(1, 6)]
    medias += [media(f"perso/2024/Clip {n}.mp4", "Vidéos perso", 10 + n) for n in range(7)]
    medias += [media(f"musique/Album {a}/{p:02d}.flac", "Musique", 4) for a in range(4) for p in range(1, 13)]
    medias.append(media("films/Pas mesuré.mkv", "Films", 0))
    # Trois vidéos tournées autour du 12 décembre (deux les années passées, une cette année), une en été.
    for nom, quand in (("Sapin 2024", datetime(2024, 12, 10, 15)), ("Neige 2022", datetime(2022, 12, 14, 9)),
                       ("Sapin 2026", datetime(2026, 12, 11, 15)), ("Plage 2023", datetime(2023, 7, 20, 11))):
        medias.append(media(f"perso/souvenirs/{nom}.mp4", "Vidéos perso", 8, date_fichier=quand.timestamp()))
    medias += [media(f"films/Oublié {n}.mkv", "Films", 95, ajoute=ANCIEN) for n in range(6)]
    return medias


def main() -> int:
    medias = bibliotheque_fictive()
    playlist = ("Vacances", [m["chemin"] for m in medias if "Clip" in m["chemin"]])
    samedi = chaines.composer(medias, [playlist, ("Trop courte", [medias[0]["chemin"]])], SAMEDI)
    par_numero = {c.numero: c for c in samedi}

    print("Composition")
    controler("les numéros sont fixes et dans l'ordre", [c.numero for c in samedi] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])
    controler("le fichier non mesuré n'entre nulle part", all("Pas mesuré" not in p.chemin for c in samedi for e in c.emissions for p in e.pistes))
    cine = par_numero[1]
    controler("Ciné du soir : seulement des films de plus de 1 h 20", all(e.duree > 80 * MINUTE for e in cine.emissions))
    controler("Ciné du soir : le film déjà vu passe en dernier", cine.emissions[-1].titre == "Long 0")
    controler("Jamais vus : le film vu n'y est pas", all(e.titre != "Long 0" for e in par_numero[2].emissions))
    series = [e.titre for e in par_numero[3].emissions]
    controler("Séries en continu : les épisodes d'une saison se suivent", all(
        series[i + 1].endswith(f"E{int(series[i][-2:]) + 1:02d}") for i in range(len(series) - 1) if not series[i].endswith("E05")))
    controler("Formats courts : moins de 30 minutes", all(e.duree < 30 * MINUTE for e in par_numero[4].emissions))
    musique = par_numero[6]
    controler("Musique : quatre albums de douze morceaux", len(musique.emissions) == 4 and all(len(e.pistes) == 12 for e in musique.emissions))
    controler("Le fond du tiroir : seulement les anciens jamais ouverts", {e.titre[:6] for e in par_numero[8].emissions} == {"Oublié"})
    ce_jour = par_numero[7]
    controler("Ce jour-là : les deux vidéos des années passées, autour du 12 décembre", sorted(e.titre for e in ce_jour.emissions) == ["Neige 2022", "Sapin 2024"])
    controler("Ce jour-là : la précision donne la date du tournage", {e.precision for e in ce_jour.emissions} == {"Vidéo perso, 10 décembre 2024", "Vidéo perso, 14 décembre 2022"})
    controler("Ce jour-là : un 29 février se retrouve fin février", chaines._ecart_au_jour(date(2027, 2, 27), date(2024, 2, 29)) == 1)
    controler("Ce jour-là : le 31 décembre est à deux jours du 2 janvier", chaines._ecart_au_jour(date(2027, 1, 2), date(2020, 12, 31)) == 2)
    marathon = par_numero[9]
    controler("Marathon : une seule saison, dans l'ordre", len(marathon.emissions) == 5 and marathon.emissions[0].titre.endswith("E01"))
    controler("Marathon émet le samedi, Soir de semaine est en relâche", marathon.emet(SAMEDI) and not par_numero[10].emet(SAMEDI))
    controler("la playlist assez longue devient la chaîne 11, l'autre non", par_numero[11].nom == "Vacances" and par_numero[11].perso and 12 not in par_numero)

    print("Même grille sur tous les postes, autre grille le lendemain")
    autre_poste = [dict(m, chemin=m["chemin"].replace("Z:/", "/Volumes/video/")) for m in reversed(medias)]
    ailleurs = {c.numero: c for c in chaines.composer(autre_poste, [], SAMEDI)}
    controler("un autre poste (autres chemins, autre ordre) compose le même Ciné du soir",
              [e.titre for e in ailleurs[1].emissions] == [e.titre for e in cine.emissions])
    lundi = {c.numero: c for c in chaines.composer(medias, [playlist], LUNDI)}
    controler("le tirage change d'un jour à l'autre", [e.titre for e in lundi[1].emissions] != [e.titre for e in cine.emissions])
    controler("lundi : Marathon en relâche, Soir de semaine à l'antenne", not lundi[9].emet(LUNDI) and lundi[10].emet(LUNDI))
    dimanche = {c.numero: c for c in chaines.composer(medias, [], date(2026, 12, 13))}
    controler("Marathon : même saison le samedi et le dimanche", [e.titre for e in dimanche[9].emissions] == [e.titre for e in marathon.emissions])

    print("Grille")
    passages = chaines.grille(cine)
    controler("la grille commence à minuit et couvre la journée", passages[0].debut == 0 and passages[-1].fin == chaines.JOUR_S)
    controler("les passages se suivent sans trou", all(a.fin == b.debut for a, b in zip(passages, passages[1:])))
    courts = par_numero[4]
    controler("après le dernier titre, la boucle reprend au premier", chaines.grille(courts)[len(courts.emissions)].emission == courts.emissions[0])
    a_21h = chaines.passage_a(cine, 21 * 3600)
    controler("à 21 h, le passage trouvé couvre bien 21 h", a_21h.debut <= 21 * 3600 < a_21h.fin)

    print("Prise en cours de route")
    album = chaines.Passage(musique.emissions[0], 1000, 1000 + musique.emissions[0].duree)
    controler("dans un album : 9 minutes après le début, troisième morceau, à 1 minute", chaines.point_de_lecture(album, 1000 + 9 * MINUTE) == (2, 60))
    controler("au tout début : premier morceau, position 0", chaines.point_de_lecture(album, 1000) == (0, 0))

    print()
    print("Chaînes : tout est conforme." if not echecs else f"Chaînes : {len(echecs)} contrôle(s) en échec.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
