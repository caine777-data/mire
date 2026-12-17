"""
Essai des chaînes thématiques : composition, grille du jour, prise en cours de route.

Travaille sur une bibliothèque fictive (aucun fichier n'est lu) : seul le calcul est contrôlé.
Lancement : python test_chaines.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QObject, Signal  # noqa: E402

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
             "lu_le": 0, "ajoute": RECENT, "date_fichier": 0, "annee": 0, "serie": "", "saison": 0, "episode": 0,
             "genres": "", "realisateur": None}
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


def bibliotheque_a_fiches() -> list[dict]:
    """Des films et une série qui ont reçu leur fiche en ligne : genres et réalisateur."""
    medias = []
    # Deux réalisateurs à trois films et plus, un à deux films seulement.
    for nom, nombre in (("Ada Morel", 4), ("Bo Lindqvist", 3), ("Carl Petit", 2)):
        medias += [media(f"films/{nom} {n}.mkv", "Films", 100, annee=1990 - n, realisateur=nom, genres="Drame, Histoire") for n in range(nombre)]
    medias += [media(f"films/Duo {n}.mkv", "Films", 100, annee=2000 + n, realisateur="Bo Lindqvist, Dana Roux", genres="Western") for n in range(2)]
    medias += [media(f"films/Peur {n}.mkv", "Films", 95, genres="Horreur, Thriller", realisateur="") for n in range(6)]
    medias += [media(f"films/Dessin {n}.mkv", "Films", 85, genres="Animation, Familial, Fantastique", realisateur="") for n in range(4)]
    medias.append(media("films/Dessin noir.mkv", "Films", 90, genres="Animation, Horreur", realisateur=""))
    medias += [media(f"series/Les Lutins/S01E{e:02d}.mkv", "Séries", 22, serie="Les Lutins", saison=1, episode=e, titre=f"S01E{e:02d}", genres="Kids, Animation")
               for e in range(1, 5)]
    medias += [media(f"series/Front/S01E{e:02d}.mkv", "Séries", 50, serie="Front", saison=1, episode=e, titre=f"S01E{e:02d}", genres="Animation, War & Politics")
               for e in range(1, 5)]
    medias += [media(f"films/Sans fiche {n}.mkv", "Films", 100) for n in range(6)]
    return medias


def controler_chaines_a_fiches() -> None:
    medias = bibliotheque_a_fiches()
    lundi = {c.numero: c for c in chaines.composer(medias, [], LUNDI)}
    titres = {numero: [e.titre for e in c.emissions] for numero, c in lundi.items()}

    print("Chaînes tirées des fiches")
    cycle = lundi[11]
    nom = cycle.origine.removeprefix("Cette semaine : les films de ")
    controler("Cycle : un réalisateur qui a au moins trois films", nom in ("Ada Morel", "Bo Lindqvist"))
    attendus = sorted((m for m in medias if nom in (m["realisateur"] or "").split(", ")), key=lambda m: m["annee"])
    controler("Cycle : tous ses films, co-réalisations comprises, du plus ancien au plus récent", titres[11] == [m["titre"] for m in attendus])
    dimanche = {c.numero: c for c in chaines.composer(medias, [], date(2026, 12, 20))}
    controler("Cycle : le même réalisateur du lundi au dimanche", dimanche[11].origine == cycle.origine)
    suivant = {c.numero: c for c in chaines.composer(medias, [], date(2026, 12, 21))}
    controler("Cycle : un autre la semaine suivante", suivant[11].origine != cycle.origine)

    jeunesse = titres[12]
    controler("Jeunesse : les dessins animés et la série pour enfants", sum(t.startswith("Dessin ") for t in jeunesse) == 4 and sum(t.startswith("Les Lutins") for t in jeunesse) == 4)
    controler("Jeunesse : ni l'animation d'horreur ni la série de guerre", not any(t == "Dessin noir" or t.startswith("Front") for t in jeunesse))
    lutins = [t for t in jeunesse if t.startswith("Les Lutins")]
    debut = jeunesse.index(lutins[0])
    controler("Jeunesse : les épisodes d'une saison se suivent", jeunesse[debut:debut + 4] == [f"Les Lutins, S01E{e:02d}" for e in range(1, 5)])
    controler("Séance de minuit : l'horreur, sans les contes pour enfants", set(titres[13]) == {f"Peur {n}" for n in range(6)} | {"Dessin noir"})
    controler("Drame (16) : les films de drame et d'histoire", len(titres[16]) == 9 and all(t[:3] in ("Ada", "Bo ", "Car") for t in titres[16]))
    controler("Policier et thriller (17) et Science-fiction et fantastique (18) : un film passe sur les deux", "Peur 0" in titres[17] and "Peur 0" in titres[18])
    controler("une famille trop maigre (Western, deux films) n'a pas de chaîne", 19 not in lundi)
    controler("un film sans fiche n'entre dans aucune de ces chaînes", not any(t.startswith("Sans fiche") for n in titres if n >= 11 for t in titres[n]))


class FausseBibliotheque(QObject):
    """Les seuls signaux que le service des chaînes écoute : aucune base, aucun fichier."""
    parcoursFini = Signal(str, int)
    playlistChanged = Signal()
    restauree = Signal()
    profilsChanged = Signal()
    ficheNotee = Signal()
    mediaMesure = Signal()


class ChainesFictives(chaines.Chaines):
    """Le service, nourri par une liste de titres au lieu de la base."""

    def __init__(self, medias: list[dict], horloge) -> None:
        super().__init__(FausseBibliotheque(), horloge)
        self.medias = medias

    def _lire_base(self):
        return self.medias, []


def controler_film_du_soir_tenu() -> None:
    """Une fois annoncé (18 h), le film du soir reste celui de la soirée, même vu et la grille recomposée."""
    print("Film du soir tenu pour la soirée")
    heure = [datetime(2026, 12, 12, 10, 0)]
    medias = bibliotheque_fictive()
    service = ChainesFictives(medias, lambda: heure[0])
    service.regler_rendez_vous("20:50")

    def film_du_soir() -> str:
        return service.du_jour(heure[0].date())[0].film_du_soir.pistes[0].chemin

    def voir(chemin: str) -> None:
        next(m for m in medias if m["chemin"] == chemin)["vu"] = 1
        service._oublier()

    matin = film_du_soir()
    voir(matin)
    controler("vu le matin, avant l'annonce : la grille recomposée en tire un autre", film_du_soir() != matin)
    heure[0] = datetime(2026, 12, 12, 21, 30)
    soir = film_du_soir()
    voir(soir)
    controler("vu le soir, grille recomposée : le film annoncé reste le film du soir", film_du_soir() == soir)
    controler("l'accueil annonce toujours ce film", service.rendezVous().get("chemin") == soir)
    heure[0] = datetime(2026, 12, 13, 19, 0)
    controler("le lendemain, un film à voir prend la place", film_du_soir() != soir)


def controler_ordre_des_sagas() -> None:
    """Ciné du soir ne tire que « la suite » d'une saga, jamais un film plus ancien (audit designer 0.61, I3)."""
    print("Ciné du soir et sagas")
    def film(numero: int, vu: int = 0, saga: int = 7) -> dict:
        return media(f"Films/Marées {numero}.mkv", "Films", 110, vu=vu, saga_id=saga, sortie=f"20{10 + numero}-01-01")
    seul = media("Films/Seul.mkv", "Films", 100)
    pas_commencee = [film(1), film(2), film(3), film(4), seul]
    controler("saga pas commencée : seul le n° 1 peut passer",
              chaines.hors_ordre_de_saga(pas_commencee) == {f["chemin"] for f in pas_commencee[1:4]})
    commencee = [film(1, vu=1), film(2), film(3, vu=1), film(4), film(5), seul]
    controler("saga commencée : seule la suite du dernier vu (n° 4), jamais le n° 2 plus ancien",
              chaines.hors_ordre_de_saga(commencee) == {commencee[1]["chemin"], commencee[4]["chemin"]})
    finie = [film(1, vu=1), film(2, vu=1), seul]
    controler("saga finie : rien d'écarté", chaines.hors_ordre_de_saga(finie) == set())
    cine = next(c for c in chaines.composer(commencee * 1 + [media(f"Films/Autre {i}.mkv", "Films", 100) for i in range(6)], [], SAMEDI) if c.numero == 1)
    titres = {e.titre for e in cine.emissions}
    controler("la chaîne n'a ni le n° 2 ni le n° 5", "Marées 2" not in titres and "Marées 5" not in titres and "Marées 4" in titres)
    jamais = next(c for c in chaines.composer(commencee + [media(f"Films/Autre {i}.mkv", "Films", 100) for i in range(6)], [], SAMEDI) if c.numero == 2)
    titres = {e.titre for e in jamais.emissions}
    controler("Jamais vus : même règle", "Marées 2" not in titres and "Marées 5" not in titres and "Marées 4" in titres)


def main() -> int:
    appli = QCoreApplication.instance() or QCoreApplication(sys.argv)  # noqa: F841 (les minuteries du service en ont besoin)
    medias = bibliotheque_fictive()
    playlist = ("Vacances", [m["chemin"] for m in medias if "Clip" in m["chemin"]])
    samedi = chaines.composer(medias, [playlist, ("Trop courte", [medias[0]["chemin"]])], SAMEDI)
    par_numero = {c.numero: c for c in samedi}

    print("Composition")
    controler("les numéros sont fixes et dans l'ordre", [c.numero for c in samedi] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21])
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
    controler("Ce jour-là : un 29 février se retrouve fin février", chaines.ecart_au_jour(date(2027, 2, 27), date(2024, 2, 29)) == 1)
    controler("Ce jour-là : le 31 décembre est à deux jours du 2 janvier", chaines.ecart_au_jour(date(2027, 1, 2), date(2020, 12, 31)) == 2)
    marathon = par_numero[9]
    controler("Marathon : une seule saison, dans l'ordre", len(marathon.emissions) == 5 and marathon.emissions[0].titre.endswith("E01"))
    controler("Marathon émet le samedi, Soir de semaine est en relâche", marathon.emet(SAMEDI) and not par_numero[10].emet(SAMEDI))
    controler("la playlist assez longue devient la chaîne 21, l'autre non", par_numero[21].nom == "Vacances" and par_numero[21].perso and 22 not in par_numero)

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

    print("Heures d'antenne")
    controler("« 08:00-19:30 » se lit", chaines.heures_d_antenne("08:00-19:30") == (8 * 3600, 19.5 * 3600))
    controler("un réglage vide ou illisible ne donne pas d'heures", chaines.heures_d_antenne("") is None and chaines.heures_d_antenne("19:30-08:00") is None and chaines.heures_d_antenne("matin") is None)
    controler("les heures se disent « 8 h » et « 19 h 30 »", chaines.heure_dite(8 * 3600) == "8 h" and chaines.heure_dite(19.5 * 3600) == "19 h 30")
    bornee = chaines.Chaine(99, "Bornée", "", "accueil", list(cine.emissions), ouverture_s=8 * 3600, fermeture_s=19.5 * 3600)
    passages = chaines.grille(bornee)
    controler("la grille commence à l'ouverture", passages[0].debut == 8 * 3600)
    controler("la dernière émission finit avant la fermeture, sans être coupée",
              passages[-1].fin <= 19.5 * 3600 and passages[-1].fin - passages[-1].debut == passages[-1].emission.duree)
    controler("rien avant l'ouverture ni après la dernière émission",
              chaines.passage_a(bornee, 7 * 3600) is None and chaines.passage_a(bornee, passages[-1].fin) is None and chaines.passage_a(bornee, 23 * 3600) is None)
    controler("à 10 h, la chaîne bornée émet", chaines.passage_a(bornee, 10 * 3600) is not None)
    controler("une chaîne sans heures émet encore à 23 h 59", chaines.passage_a(cine, chaines.JOUR_S - 1) is not None)

    print("Prise en cours de route")
    album = chaines.Passage(musique.emissions[0], 1000, 1000 + musique.emissions[0].duree)
    controler("dans un album : 9 minutes après le début, troisième morceau, à 1 minute", chaines.point_de_lecture(album, 1000 + 9 * MINUTE) == (2, 60))
    controler("au tout début : premier morceau, position 0", chaines.point_de_lecture(album, 1000) == (0, 0))

    print("Rendez-vous du soir")
    RDV = 20 * 3600 + 50 * MINUTE
    controler("« 20:50 » se lit, un réglage vide ou illisible non",
              chaines.heure_reglee("20:50") == RDV and chaines.heure_reglee("") is None and chaines.heure_reglee("soir") is None and chaines.heure_reglee("25:00") is None)
    controler("les durées se disent « 1 h 52 », « 38 min », jamais « 0 min »",
              chaines.duree_dite(112 * MINUTE) == "1 h 52" and chaines.duree_dite(38 * MINUTE) == "38 min" and chaines.duree_dite(5) == "1 min")
    controler("le film du soir est le premier de l'ordre du jour, jamais vu", cine.film_du_soir is cine.emissions[0] and cine.film_du_soir.titre != "Long 0")
    entames = [dict(m, position=20 * MINUTE) if m["rayon"] == "Films" and m["titre"] != "Long 3" else m for m in medias]
    soirs = [chaines.composer(entames, [], SAMEDI + timedelta(days=n))[0].film_du_soir.titre for n in range(14)]
    controler("un film déjà commencé n'est pas annoncé tant qu'il en reste un jamais entamé", set(soirs) == {"Long 3"})
    sans_choix = chaines.composer([dict(m, vu=1) if m["titre"] == "Long 3" else m for m in entames], [], SAMEDI)[0]
    controler("s'il ne reste que des films commencés, l'un d'eux est le film du soir", sans_choix.film_du_soir is not None)
    sans_heure = chaines.grille(cine)
    cine.rendez_vous_s = RDV
    passages = chaines.grille(cine)
    du_soir = next(p for p in passages if p.emission is cine.film_du_soir)
    controler("le film du soir commence pile à 20 h 50, en entier", du_soir.debut == RDV and du_soir.avance == 0)
    controler("il ne passe qu'une fois dans la journée", sum(p.emission is cine.film_du_soir for p in passages) == 1)
    attente = passages[passages.index(du_soir) - 1]
    controler("quatre minutes d'attente le précèdent, sans fichier à lire",
              attente.emission.rayon == chaines.RAYON_ATTENTE and not attente.emission.pistes and attente.fin - attente.debut == chaines.ATTENTE_S)
    controler("l'attente porte le titre du film et son heure", attente.emission.titre == cine.film_du_soir.titre and "20 h 50" in attente.emission.precision)
    controler("la journée va de minuit à minuit, sans trou", passages[0].debut == 0 and passages[-1].fin == chaines.JOUR_S and all(a.fin == b.debut for a, b in zip(passages, passages[1:])))
    controler("aucun film n'est coupé avant sa fin, sauf le dernier à minuit",
              all(abs(p.fin - p.debut + p.avance - p.emission.duree) < 1e-6 for p in passages[:-1] if p is not attente))
    controler("le premier du jour est pris en cours de route : il absorbe l'écart", 0 <= passages[0].avance < passages[0].emission.duree)
    controler("à minuit et demi, la lecture tient compte de cette avance",
              chaines.point_de_lecture(passages[0], 30 * MINUTE) == (0, passages[0].avance + 30 * MINUTE) if passages[0].fin > 30 * MINUTE else True)
    controler("à 20 h 48, c'est l'attente ; à 20 h 50, le film", chaines.passage_a(cine, RDV - 2 * MINUTE) is not None
              and chaines.passage_a(cine, RDV - 2 * MINUTE).emission.rayon == chaines.RAYON_ATTENTE and chaines.passage_a(cine, RDV).emission is cine.film_du_soir)
    controler("une attente n'a pas de point de lecture", chaines.point_de_lecture(attente, attente.debut + 60) == (0, 0.0))
    controler("la grille demandée jusqu'à midi s'arrête à midi", all(p.debut < 12 * 3600 for p in chaines.grille(cine, 12 * 3600)))
    controler("Ciné du soir compte ses films à voir : tous sauf le film déjà vu", cine.a_voir == len(cine.emissions) - 1)
    cine.rendez_vous_s = None
    controler("sans heure réglée, la grille est celle d'avant", chaines.grille(cine) == sans_heure)
    tout_vu = chaines.composer([dict(m, vu=1) for m in medias], [], SAMEDI)[0]
    tout_vu.rendez_vous_s = RDV
    controler("tout est vu : pas de film du soir, rien à voir, pas d'attente", tout_vu.film_du_soir is None and tout_vu.a_voir == 0 and all(p.emission.rayon != chaines.RAYON_ATTENTE for p in chaines.grille(tout_vu)))

    controler_chaines_a_fiches()
    controler_film_du_soir_tenu()
    controler_ordre_des_sagas()

    print()
    print("Chaînes : tout est conforme." if not echecs else f"Chaînes : {len(echecs)} contrôle(s) en échec.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
