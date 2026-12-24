"""
Chaînes thématiques : des chaînes de télévision composées avec les fichiers de l'utilisateur.

Contient la composition des chaînes (quels titres, dans quel ordre), le calcul de la grille
d'une journée, et la classe `Chaines` qui les sert à l'interface.

Tout découle de la date du jour et du contenu de la bibliothèque : deux postes qui ont la
même bibliothèque affichent la même grille sans rien échanger. La grille repart de minuit
chaque jour, avec un nouveau tirage.

Limites connues :
  - « Ce jour-là » se fie à la date du fichier (dernière modification), qui est le jour du
    tournage pour une vidéo de caméra ou de téléphone, pas pour un fichier retravaillé depuis.
  - Cycle, Jeunesse, Séance de minuit et les chaînes de genre vivent des fiches en ligne : un titre
    sans fiche n'y entre pas. Jeunesse se fie aux genres, pas à une classification par âge.
  - Un fichier dont la durée n'a pas encore été mesurée n'entre dans aucune chaîne.
"""

import functools
import logging
import random
import sqlite3
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

from . import guide, seances_perso, temps
from . import genres as noms_de_genres
from .albums import dossier_de
from .langue import tr
from .moments import ECART_CE_JOUR_LA, ecart_au_jour
from .bibliotheque import RAYON_MUSIQUE, RAYON_PERSO, RAYON_SERIES, Bibliotheque
from .constantes import RAYON_ATTENTE, SEUIL_REPRISE_S
from .synchro import cle_portable, sources_suivies

RAYON_FILMS = "Films"
# Clés d'encre de l'interface (Jetons.rayons) pour les chaînes qui n'ont pas la couleur d'un rayon.
ENCRE_MELEE = "accueil"         # gris : contenus mêlés
ENCRE_PERSO = "playlists"       # rouge : chaînes tirées des playlists

JOUR_S = 24 * 3600
MINUTE_S = 60
# Une chaîne n'apparaît que si elle a de quoi tenir l'antenne sans tourner en rond.
TITRES_MIN = 6
DUREE_MIN_S = 4 * 3600
FILM_LONG_S = 80 * MINUTE_S             # Ciné du soir : plus de 1 h 20
FILM_COURT_S = 90 * MINUTE_S            # Soir de semaine : moins de 1 h 30
FORMAT_COURT_S = 30 * MINUTE_S
ANCIENNETE_TIROIR_S = 365 * JOUR_S      # Le fond du tiroir : ajouté depuis plus d'un an
EPISODES_MIN_MARATHON = 4
FILMS_MIN_SAGA = 2              # une saga passe au Marathon dès deux films possédés (comme sa carte dans le rayon)
# Ce jour-là : les vidéos perso tournées autour de cette date, les années passées. Le jour exact
# donnerait trop peu : on prend la semaine qui l'entoure, et deux titres suffisent à ouvrir la chaîne.
# L'écart toléré et le calcul de l'anniversaire sont ceux de la frise des vidéos perso (moments.py).
TITRES_MIN_CE_JOUR_LA = 2
# Pris en route à moins d'une minute du début : autant commencer au début.
SEUIL_DEBUT_S = 60
# Les bornes d'un bloc font l'aller-retour par l'interface, en minutes à virgule : deux instants plus proches que cela
# sont le même.
MEME_INSTANT_S = 1
TUILES_EN_CE_MOMENT_MAX = 5      # rangée « En ce moment » de l'accueil : au-delà, la page Chaînes fait mieux
# Rendez-vous du soir : sur Ciné du soir, le film du soir commence pile à l'heure réglée.
# Les minutes qui le précèdent sont une attente (mire et horloge) : on a le temps de s'installer.
ATTENTE_S = 4 * MINUTE_S
DEBUT_ANNONCE_S = 18 * 3600     # l'accueil annonce le film du soir à partir de 18 h

# Jours d'émission, comptés comme datetime.weekday() : lundi = 0.
JOURS_MARATHON = (5, 6)
JOURS_SEMAINE = (0, 1, 2, 3)
SAMEDI = 5

# Numéros fixes : une chaîne garde le sien même quand une autre manque.
NUMERO_CINE, NUMERO_JAMAIS_VUS, NUMERO_SERIES, NUMERO_COURTS, NUMERO_SOUVENIRS = 1, 2, 3, 4, 5
NUMERO_MUSIQUE, NUMERO_CE_JOUR_LA, NUMERO_TIROIR, NUMERO_MARATHON, NUMERO_SEMAINE = 6, 7, 8, 9, 10
NUMERO_CYCLE, NUMERO_JEUNESSE, NUMERO_MINUIT = 11, 12, 13
PREMIER_NUMERO_FAMILLE = 14
PREMIER_NUMERO_PERSO = 21

# --- Chaînes tirées des fiches en ligne. Les genres sont ceux de TMDB en français (listes lues le 2026-12-13). ---
SEPARATEUR_LISTE = ", "         # entre deux genres, entre deux réalisateurs (écrit ainsi par fiches.py)
# Chaînes de genre : sept familles plutôt qu'une chaîne par genre, pour que la grille reste lisible.
# Films seulement : les séries ont leur chaîne. Un film à plusieurs genres passe sur plusieurs chaînes.
# Les genres sont ceux que la base range (genres.NOMS) ; _noms_des_familles donne les noms de ces chaînes, dans cet ordre.
FAMILLES = (
    ("Action", "Aventure"),
    ("Comédie",),
    ("Drame", "Romance", "Histoire"),
    ("Crime", "Thriller", "Mystère"),
    ("Science-Fiction", "Fantastique", "Horreur"),
    ("Western", "Guerre"),
    ("Documentaire",),
)
# Jeunesse : films et séries pour enfants, sauf ceux qui portent aussi un genre qui n'est pas pour eux.
GENRES_JEUNESSE = frozenset({"Familial", "Animation", "Kids"})
GENRES_PAS_JEUNESSE = frozenset({"Horreur", "Thriller", "Crime", "Guerre", "War & Politics"})
GENRES_DITS_MAX = 2             # écran d'attente du film du soir : au-delà, la ligne de détail déborde
GENRES_MINUIT = frozenset({"Horreur", "Thriller", "Mystère", "Fantastique"})
# Cycle : un réalisateur par semaine, parmi ceux qui ont de quoi faire un cycle.
FILMS_MIN_CYCLE = 3
JOURS_PAR_SEMAINE = 7
# Délai avant de recomposer quand les fiches arrivent en rafale : redessiner la grille à chacune ferait
# perdre le focus posé sur un bloc.
DELAI_FICHES_MS = 2000
# Les durées mesurées par la sonde arrivent une par seconde pendant des heures sur une grande bibliothèque (premier
# lancement d'une mise à jour qui relit tout) : la grille est refaite après un silence, au plus tard après le plafond.
SILENCE_MESURES_MS = 3000
PLAFOND_MESURES_S = 30
# Au-delà de ce nombre de titres, l'accueil fait composer les chaînes dans un fil à part (audit de rapidité 0.65, B4) :
# à 92 000 titres, lire la base et composer figeait l'interface 2 à 3 s juste avant la première image. En dessous,
# la composition tient en quelques millisecondes : la faire tout de suite évite que des tuiles vides apparaissent
# un instant puis disparaissent sur une bibliothèque qui n'a aucune chaîne.
TITRES_COMPOSITION_EN_FOND = 5000



@dataclass(frozen=True)
class Piste:
    """Un fichier à lire."""
    chemin: str
    duree: float        # secondes


@dataclass(frozen=True)
class Emission:
    """Ce qui occupe un bloc de la grille : un film, un épisode, une vidéo, une séance de souvenirs ou un album entier."""
    titre: str
    precision: str
    rayon: str
    pistes: tuple[Piste, ...]

    @property
    def duree(self) -> float:
        return sum(piste.duree for piste in self.pistes)


@dataclass
class Chaine:
    numero: int
    nom: str
    origine: str
    encre: str
    emissions: list[Emission] = field(default_factory=list)    # déjà dans l'ordre du jour
    jours: tuple[int, ...] | None = None    # None : émet tous les jours
    relache: str = ""                       # ce qu'affiche sa ligne les autres jours
    perso: bool = False
    # Heures d'antenne, en secondes depuis minuit. Par défaut la chaîne émet toute la journée.
    ouverture_s: float = 0.0
    fermeture_s: float = JOUR_S
    # Rendez-vous du soir (Ciné du soir seulement) : le film qui passe à l'heure dite, et cette heure en
    # secondes depuis minuit. Sans l'un ou l'autre, la grille est une simple boucle depuis minuit.
    film_du_soir: Emission | None = None
    rendez_vous_s: float | None = None
    # Combien d'émissions, en tête de l'ordre du jour, n'ont pas encore été vues (Ciné du soir seulement).
    a_voir: int = 0

    def emet(self, jour: date) -> bool:
        return self.jours is None or jour.weekday() in self.jours


@dataclass(frozen=True)
class Passage:
    """Une émission à l'antenne : début et fin en secondes depuis minuit."""
    emission: Emission
    debut: float
    fin: float
    # Secondes de l'émission déjà passées à « debut » : le premier passage d'un jour à rendez-vous
    # est pris en cours de route à minuit, pour que la soirée tombe juste.
    avance: float = 0.0


# --- Composition des chaînes ---

def _tient(emissions: list[Emission]) -> bool:
    """Assez de matière pour une chaîne : six titres (les morceaux d'un album comptent chacun), ou quatre heures."""
    return sum(len(e.pistes) for e in emissions) >= TITRES_MIN or sum(e.duree for e in emissions) >= DUREE_MIN_S


def _jamais_ouvert(media: dict) -> bool:
    return not media["vu"] and media["position"] == 0 and media["lu_le"] == 0


def _emission(media: dict) -> Emission:
    """Le bloc d'un titre vidéo, avec la précision qui dit d'où il vient."""
    piste = (Piste(media["chemin"], media["duree"]),)
    if media["rayon"] == RAYON_SERIES:
        return Emission(f"{media['serie']}, {media['titre']}", tr("chaines", "Série, saison {}").format(media["saison"]), RAYON_SERIES, piste)
    if media["rayon"] == RAYON_PERSO:
        return Emission(media["titre"], tr("chaines", "Vidéo perso, {}").format(media["sous_titre"]), RAYON_PERSO, piste)
    precision = tr("chaines", "Film, {}").format(media["annee"]) if media["annee"] else tr("chaines", "Film")
    return Emission(media["titre"], precision, media["rayon"], piste)


def _seance(seance: seances_perso.Seance) -> Emission:
    """Une séance de souvenirs : une seule émission à plusieurs fichiers, comme un album de la chaîne Musique."""
    if len(seance.videos) == 1:
        return _emission(seance.videos[0])      # seule, une vidéo se reconnaît mieux à son propre titre
    pistes = tuple(Piste(v["chemin"], v["duree"]) for v in seance.videos)
    return Emission(seance.nom, tr("chaines", "Souvenirs, %n clip(s)", "", len(pistes)), RAYON_PERSO, pistes)


def _souvenirs_du_jour(perso: list[dict], jour: date) -> list[Emission]:
    """Les vidéos perso tournées autour de ce jour, une année passée, avec leur date en précision."""
    emissions = []
    for video in perso:
        # La date de tournage quand elle est connue ; une base d'avant elle n'a que la date du fichier.
        quand_tourne = video.get("tournage") or video["date_fichier"]
        if not quand_tourne:
            continue
        tournage = datetime.fromtimestamp(quand_tourne).date()
        if tournage.year < jour.year and ecart_au_jour(jour, tournage) <= ECART_CE_JOUR_LA:
            precision = tr("chaines", "Vidéo perso, {}").format(temps.date_dite(tournage))
            emissions.append(Emission(video["titre"], precision, RAYON_PERSO, (Piste(video["chemin"], video["duree"]),)))
    return emissions


def _rang_universel(media: dict) -> tuple[str, str]:
    """Clé de tri d'un titre par son nom valable sur tous les postes, puis par son chemin."""
    return media["cle"], media["chemin"]


def _albums(morceaux: list[dict]) -> list[Emission]:
    """Les morceaux regroupés par dossier : un album passe en entier, dans l'ordre de ses fichiers.

    Par dossier et non par « Artiste · Album » : une compilation, où l'artiste change à chaque piste, reste entière.
    L'album porte le sous-titre de sa première piste.
    Les morceaux arrivent dans un ordre quelconque : rangés ici album par album, ce sont des tris de dix titres au lieu
    d'un tri de toute la musique. Le dossier se lit par découpe : pathlib y passait plus de la moitié de la composition.
    """
    par_dossier: dict[str, list[dict]] = {}
    for morceau in morceaux:
        par_dossier.setdefault(dossier_de(morceau["chemin"]), []).append(morceau)
    for pistes in par_dossier.values():
        pistes.sort(key=_rang_universel)
    albums = []
    # Rangés par nom d'album, puis par dossier : deux albums de même nom gardent toujours le même ordre.
    for _dossier, pistes in sorted(par_dossier.items(), key=lambda paire: (paire[1][0]["sous_titre"], paire[0])):
        nom = pistes[0]["sous_titre"]
        albums.append(Emission(nom, tr("chaines", "Album, %n morceau(x)", "", len(pistes)), RAYON_MUSIQUE, tuple(Piste(p["chemin"], p["duree"]) for p in pistes)))
    return albums


def _noms_des_familles() -> tuple[str, ...]:
    return (tr("chaines", "Action et aventure"), tr("chaines", "Comédie"), tr("chaines", "Drame"), tr("chaines", "Policier et thriller"),
            tr("chaines", "Science-fiction et fantastique"), tr("chaines", "Western et guerre"), tr("chaines", "Documentaire"))


def _liste(texte: str | None) -> list[str]:
    """Les noms d'une liste écrite « A, B » dans la base (genres, réalisateurs)."""
    return [nom for nom in (texte or "").split(SEPARATEUR_LISTE) if nom]


def _est_jeunesse(media: dict) -> bool:
    genres = set(_liste(media.get("genres")))
    return bool(genres & GENRES_JEUNESSE) and not genres & GENRES_PAS_JEUNESSE


def _saisons(episodes: list[dict]) -> dict[tuple[str, int], list[dict]]:
    """Les épisodes rangés par série et saison, dans l'ordre de diffusion."""
    saisons: dict[tuple[str, int], list[dict]] = {}
    for episode in sorted(episodes, key=lambda e: (e["serie"].casefold(), e["saison"], e["episode"], e["cle"])):
        saisons.setdefault((episode["serie"], episode["saison"]), []).append(episode)
    return saisons


def hors_ordre_de_saga(films: list[dict]) -> set[str]:
    """Les films pas encore vus d'une saga qui ne sont pas « la suite » : à ne pas tirer pour un soir.

    Dans une saga commencée, seul passe le premier film non vu après le dernier vu ; dans une saga pas commencée,
    son premier film. Sans cela Ciné du soir passait le n° 3 ce soir et annonçait le n° 2 pour demain
    (audit designer 0.61, I3). Les films déjà vus ne sont pas concernés : on revoit ce qu'on veut.
    """
    ecartes: set[str] = set()
    for saga in _sagas(films):
        derniers_vus = [rang for rang, film in enumerate(saga) if film["vu"]]
        depuis = derniers_vus[-1] + 1 if derniers_vus else 0
        suite = next((film for film in saga[depuis:] if not film["vu"]), None)
        ecartes |= {film["chemin"] for film in saga if not film["vu"] and film is not suite}
    return ecartes


def _sagas(films: list[dict]) -> list[list[dict]]:
    """Les sagas dont on possède au moins deux films, chacune dans l'ordre de sortie de ses films."""
    par_saga: dict[int, list[dict]] = {}
    for film in films:
        if film.get("saga_id"):
            par_saga.setdefault(film["saga_id"], []).append(film)
    # Rangées par identifiant : le tirage du week-end tombe ainsi sur la même saga sur tous les postes.
    return [sorted(par_saga[saga], key=lambda f: (f.get("sortie") or "9999", f["cle"]))
            for saga in sorted(par_saga) if len(par_saga[saga]) >= FILMS_MIN_SAGA]


# Les colonnes de « presents » que composer lit (et ses aides : _albums, _souvenir, hors_ordre_de_saga...).
# Une colonne qu'il se met à lire s'ajoute ici, sinon elle manquera à l'antenne et seulement là.
COLONNES_COMPOSEES = ("chemin", "titre", "sous_titre", "rayon", "genre", "duree", "position", "vu", "lu_le", "ajoute", "annee",
                      "serie", "saison", "episode", "date_fichier", "tournage", "genres", "realisateur", "saga_id", "sortie")


def composer(medias: list[dict], playlists: list[tuple[str, list[str]]], jour: date) -> list[Chaine]:
    """Les chaînes du jour, dans l'ordre de leurs numéros, chacune avec ses émissions dans l'ordre de passage.

    medias : les lignes de la table medias, plus « cle » (nom du titre valable sur tous les postes).
    playlists : (nom, chemins) dans l'ordre d'affichage.
    Fonction pure : même entrée, même sortie, sur tous les postes.
    """
    # Seuls les titres mesurés comptent, et chaque liste est triée par leur nom universel : l'ordre de départ
    # ne dépend ainsi ni de la lettre du lecteur ni de l'ordre d'arrivée dans la base.
    medias = [m for m in medias if m["duree"] > 0]
    videos = sorted((m for m in medias if m["genre"] == "video"), key=_rang_universel)
    # Films : le rayon Films et les catégories personnelles (Documentaires, Concerts...), qui sont faites sur son modèle.
    films = [m for m in videos if m["rayon"] not in (RAYON_SERIES, RAYON_PERSO)]
    episodes = [m for m in videos if m["rayon"] == RAYON_SERIES]
    perso = [m for m in videos if m["rayon"] == RAYON_PERSO]
    morceaux = [m for m in medias if m["genre"] == "audio"]      # rangés par _albums, seul à s'en servir
    minuit = datetime.combine(jour, datetime.min.time()).timestamp()

    def tirage(numero: int, repere: date = jour) -> random.Random:
        return random.Random(repere.toordinal() * 100 + numero)

    def melange(elements: list, hasard: random.Random) -> list:
        elements = list(elements)
        hasard.shuffle(elements)
        return elements

    chaines: list[Chaine] = []

    def proposer(chaine: Chaine) -> None:
        if _tient(chaine.emissions):
            chaines.append(chaine)

    # 1. Ciné du soir : les longs métrages, ceux qu'on n'a pas vus passent d'abord.
    hasard = tirage(NUMERO_CINE)
    hors_ordre = hors_ordre_de_saga(films)
    longs = [f for f in films if f["duree"] > FILM_LONG_S and f["chemin"] not in hors_ordre]
    # Parmi eux, un film déjà commencé passe après les autres : l'annoncer « ce soir » alors qu'il n'en reste qu'une
    # demi-heure trahissait le rendez-vous (audit designer 0.65, I7). Il n'est film du soir que s'il ne reste que lui.
    a_voir = sorted(melange([f for f in longs if not f["vu"]], hasard), key=lambda f: f["position"] > SEUIL_REPRISE_S)
    ordre = a_voir + melange([f for f in longs if f["vu"]], hasard)
    cine = Chaine(NUMERO_CINE, tr("chaines", "Ciné du soir"), tr("chaines", "Films de plus de 1 h 20, jamais vus d'abord"), RAYON_FILMS, [_emission(f) for f in ordre])
    # Le film du soir : le premier de l'ordre du jour, s'il n'a pas été vu. Tout est vu : pas de rendez-vous.
    cine.a_voir = len(a_voir)
    if cine.a_voir:
        cine.film_du_soir = cine.emissions[0]
    proposer(cine)

    # 2. Jamais vus. Même règle que Ciné du soir pour une saga : seule « la suite » peut passer.
    ordre = melange([v for v in videos if _jamais_ouvert(v) and v["chemin"] not in hors_ordre], tirage(NUMERO_JAMAIS_VUS))
    proposer(Chaine(NUMERO_JAMAIS_VUS, tr("chaines", "Jamais vus"), tr("chaines", "Ce que vous n'avez jamais ouvert"), ENCRE_MELEE, [_emission(v) for v in ordre]))

    # 3. Séries en continu : les saisons passent dans un ordre tiré au sort, leurs épisodes à la suite.
    saisons = _saisons(episodes)
    ordre = [e for saison in melange(list(saisons.values()), tirage(NUMERO_SERIES)) for e in saison]
    proposer(Chaine(NUMERO_SERIES, tr("chaines", "Séries en continu"), tr("chaines", "Vos séries, épisode après épisode"), RAYON_SERIES, [_emission(e) for e in ordre]))

    # 4. Formats courts.
    ordre = melange([v for v in videos if v["duree"] < FORMAT_COURT_S], tirage(NUMERO_COURTS))
    proposer(Chaine(NUMERO_COURTS, tr("chaines", "Formats courts"), tr("chaines", "Tout ce qui dure moins de 30 minutes"), ENCRE_MELEE, [_emission(v) for v in ordre]))

    # 5. Souvenirs.
    # Des séances tirées au sort, chaque séance dans l'ordre du tournage : on suit un été, pas des clips en vrac.
    ordre = melange(seances_perso.decouper(perso), tirage(NUMERO_SOUVENIRS))
    proposer(Chaine(NUMERO_SOUVENIRS, tr("chaines", "Souvenirs"), tr("chaines", "Vos vidéos perso"), RAYON_PERSO, [_seance(s) for s in ordre]))

    # 6. Musique : des albums entiers.
    proposer(Chaine(NUMERO_MUSIQUE, tr("chaines", "Musique"), tr("chaines", "Vos albums, en entier"), RAYON_MUSIQUE, melange(_albums(morceaux), tirage(NUMERO_MUSIQUE))))

    # 7. Ce jour-là.
    souvenirs = melange(_souvenirs_du_jour(perso, jour), tirage(NUMERO_CE_JOUR_LA))
    if len(souvenirs) >= TITRES_MIN_CE_JOUR_LA:
        chaines.append(Chaine(NUMERO_CE_JOUR_LA, tr("chaines", "Ce jour-là"), tr("chaines", "Vos vidéos perso de ces jours-ci, les années passées"), RAYON_PERSO, souvenirs))

    # 8. Le fond du tiroir.
    anciens = [v for v in videos if _jamais_ouvert(v) and v["ajoute"] < minuit - ANCIENNETE_TIROIR_S]
    ordre = melange(anciens, tirage(NUMERO_TIROIR))
    proposer(Chaine(NUMERO_TIROIR, tr("chaines", "Le fond du tiroir"), tr("chaines", "Ajoutés depuis plus d'un an, jamais ouverts"), ENCRE_MELEE, [_emission(v) for v in ordre]))

    # 9. Marathon : une saison ou une saga d'affilée, la même le samedi et le dimanche (tirage calé sur le samedi).
    # Une saga passe film par film, dans l'ordre de sortie.
    longues = [saison for saison in saisons.values() if len(saison) >= EPISODES_MIN_MARATHON]
    suites = _sagas(films)
    if longues or suites:
        samedi = jour - timedelta(days=(jour.weekday() - SAMEDI) % 7)
        rang = tirage(NUMERO_MARATHON, samedi).randrange(len(longues) + len(suites))
        programme, encre = (longues[rang], RAYON_SERIES) if rang < len(longues) else (suites[rang - len(longues)], RAYON_FILMS)
        chaines.append(Chaine(NUMERO_MARATHON, tr("chaines", "Marathon"), tr("chaines", "Le week-end : une saison ou une saga d'affilée"), encre,
                              [_emission(e) for e in programme], jours=JOURS_MARATHON, relache=tr("chaines", "Reprend samedi")))

    # 10. Soir de semaine.
    ordre = melange([f for f in films if f["duree"] < FILM_COURT_S], tirage(NUMERO_SEMAINE))
    proposer(Chaine(NUMERO_SEMAINE, tr("chaines", "Soir de semaine"), tr("chaines", "Du lundi au jeudi : films de moins de 1 h 30"), RAYON_FILMS,
                    [_emission(f) for f in ordre], jours=JOURS_SEMAINE, relache=tr("chaines", "Reprend lundi")))

    # 11. Cycle : les films d'un réalisateur, le même du lundi au dimanche, du plus ancien au plus récent.
    # Les réalisateurs passent à tour de rôle : l'ordre du tour est fixe, la semaine dit où l'on en est.
    par_realisateur: dict[str, list[dict]] = {}
    for film in films:
        for nom in _liste(film.get("realisateur")):
            par_realisateur.setdefault(nom, []).append(film)
    candidats = sorted(nom for nom, siens in par_realisateur.items() if len(siens) >= FILMS_MIN_CYCLE)
    if candidats:
        random.Random(NUMERO_CYCLE).shuffle(candidats)
        lundi = jour - timedelta(days=jour.weekday())
        realisateur = candidats[(lundi.toordinal() // JOURS_PAR_SEMAINE) % len(candidats)]
        ordre = sorted(par_realisateur[realisateur], key=lambda f: (f["annee"], f["cle"]))
        chaines.append(Chaine(NUMERO_CYCLE, tr("chaines", "Cycle"), tr("chaines", "Cette semaine : les films de {}").format(realisateur), RAYON_FILMS, [_emission(f) for f in ordre]))

    # 12. Jeunesse : films un par un, séries saison par saison, dans un ordre tiré au sort.
    blocs = [[f] for f in films if _est_jeunesse(f)] + [saison for saison in saisons.values() if _est_jeunesse(saison[0])]
    ordre = [titre for bloc in melange(blocs, tirage(NUMERO_JEUNESSE)) for titre in bloc]
    proposer(Chaine(NUMERO_JEUNESSE, tr("chaines", "Jeunesse"), tr("chaines", "Films et séries pour les enfants"), ENCRE_MELEE, [_emission(t) for t in ordre]))

    # 13. Séance de minuit. Le genre Fantastique couvre aussi les contes pour enfants : ce qui va sur Jeunesse n'y passe pas.
    ordre = melange([f for f in films if set(_liste(f.get("genres"))) & GENRES_MINUIT and not _est_jeunesse(f)], tirage(NUMERO_MINUIT))
    proposer(Chaine(NUMERO_MINUIT, tr("chaines", "Séance de minuit"), tr("chaines", "Horreur, thriller, mystère, fantastique"), RAYON_FILMS, [_emission(f) for f in ordre]))

    # 14 à 20. Chaînes de genre.
    for rang, (nom, genres) in enumerate(zip(_noms_des_familles(), FAMILLES, strict=True)):
        numero = PREMIER_NUMERO_FAMILLE + rang
        ordre = melange([f for f in films if set(_liste(f.get("genres"))) & set(genres)], tirage(numero))
        proposer(Chaine(numero, nom, tr("chaines", "Vos films : {}").format(noms_de_genres.liste_affichee(SEPARATEUR_LISTE.join(genres))), RAYON_FILMS, [_emission(f) for f in ordre]))

    # 21 et suivants. Vos chaînes : une par playlist, dans l'ordre que vous lui avez donné,
    # en partant chaque jour d'un autre titre.
    par_chemin = {m["chemin"]: m for m in medias}
    numero = PREMIER_NUMERO_PERSO
    for nom, chemins in playlists:
        titres = [par_chemin[c] for c in chemins if c in par_chemin]
        emissions = [_emission(t) if t["genre"] == "video" else Emission(t["titre"], tr("chaines", "Morceau, {}").format(t["sous_titre"]), RAYON_MUSIQUE, (Piste(t["chemin"], t["duree"]),))
                     for t in titres]
        if _tient(emissions):
            depart = tirage(numero).randrange(len(emissions))
            chaines.append(Chaine(numero, nom, tr("chaines", "Votre playlist « {} »").format(nom), ENCRE_PERSO, emissions[depart:] + emissions[:depart], perso=True))
            numero += 1

    return sorted(chaines, key=lambda chaine: chaine.numero)


# --- Grille d'une journée ---

def grille(chaine: Chaine, jusqua_s: float = JOUR_S) -> list[Passage]:
    """Les passages de la chaîne, de minuit jusqu'à l'instant demandé (au plus la fin du jour).

    Les émissions passent en boucle dans l'ordre du jour. Celle qui est à l'antenne à minuit
    est coupée là : le jour suivant a sa propre grille. Une chaîne qui a des heures d'antenne
    commence à son ouverture et ne lance rien qui ne finirait pas avant sa fermeture : la
    dernière émission passe en entier, puis c'est la fin des programmes.
    """
    passages: list[Passage] = []
    if not chaine.emissions:
        return passages
    if chaine.film_du_soir is not None and chaine.rendez_vous_s is not None and ATTENTE_S < chaine.rendez_vous_s < JOUR_S:
        return [passage for passage in _grille_a_rendez_vous(chaine, chaine.film_du_soir, chaine.rendez_vous_s) if passage.debut < jusqua_s]
    ferme_avant_minuit = chaine.fermeture_s < JOUR_S
    debut, rang, limite = chaine.ouverture_s, 0, min(jusqua_s, chaine.fermeture_s)
    while debut < limite:
        emission = chaine.emissions[rang % len(chaine.emissions)]
        # La première passe toujours, même trop longue : une chaîne ouverte n'est pas vide.
        if ferme_avant_minuit and passages and debut + emission.duree > chaine.fermeture_s:
            break
        passages.append(Passage(emission, debut, min(debut + emission.duree, JOUR_S)))
        debut += emission.duree
        rang += 1
    return passages


def _grille_a_rendez_vous(chaine: Chaine, soir: Emission, rendez_vous_s: float) -> list[Passage]:
    """La journée d'une chaîne dont le film du soir commence pile à l'heure du rendez-vous.

    Les autres émissions passent en boucle. On ne coupe aucun film avant sa fin et on ne laisse pas
    d'antenne vide dans la soirée : c'est la première émission du jour qui absorbe l'écart, prise en
    cours de route à minuit (l'émission de la veille y est coupée de toute façon). La dernière avant
    le rendez-vous finit ainsi exactement au début de l'attente.
    """
    autres = [emission for emission in chaine.emissions if emission is not soir] or [soir]
    debut_attente = rendez_vous_s - ATTENTE_S
    # Combien d'émissions pour atteindre l'attente, et de combien la première dépasse.
    nombre, cumul = 0, 0.0
    while cumul < debut_attente:
        cumul += autres[nombre % len(autres)].duree
        nombre += 1
    surplus = cumul - debut_attente
    passages: list[Passage] = []
    debut = 0.0
    for rang in range(nombre):
        emission = autres[rang % len(autres)]
        avance = surplus if rang == 0 else 0.0
        # Le dernier finit sur l'attente elle-même : une somme de flottants pourrait laisser un trou d'une fraction de seconde.
        fin = debut_attente if rang == nombre - 1 else debut + emission.duree - avance
        passages.append(Passage(emission, debut, fin, avance))
        debut = fin
    attente = Emission(soir.titre, tr("chaines", "Le film du soir commence à {}").format(heure_dite(rendez_vous_s)), RAYON_ATTENTE, ())
    passages.append(Passage(attente, debut_attente, rendez_vous_s))
    debut, emission, rang = rendez_vous_s, soir, nombre
    while debut < JOUR_S:
        passages.append(Passage(emission, debut, min(debut + emission.duree, JOUR_S)))
        debut += emission.duree
        emission = autres[rang % len(autres)]
        rang += 1
    return passages


def passage_a(chaine: Chaine, instant_s: float) -> Passage | None:
    """Ce qui passe sur la chaîne à cet instant : le dernier passage commencé avant lui.

    Rien avant l'ouverture de la chaîne, ni après sa dernière émission (fin des programmes).
    """
    instant_s = min(max(instant_s, 0), JOUR_S - 1)
    passages = grille(chaine, instant_s + 1)
    if not passages or instant_s >= passages[-1].fin:
        return None
    return passages[-1]


def heures_d_antenne(texte: str) -> tuple[float, float] | None:
    """Lit un réglage « 08:00-19:30 » : (ouverture, fermeture) en secondes depuis minuit. Vide ou illisible : None."""
    try:
        ouverture, fermeture = (int(h) * 3600 + int(m) * MINUTE_S for h, m in (borne.split(":") for borne in texte.split("-")))
    except ValueError:
        return None
    return (ouverture, fermeture) if 0 <= ouverture < fermeture <= JOUR_S else None


def heure_reglee(texte: str) -> float | None:
    """Lit un réglage « 20:50 » : secondes depuis minuit. Vide ou illisible : None."""
    try:
        heures, minutes = (int(partie) for partie in texte.split(":"))
    except ValueError:
        return None
    instant = heures * 3600 + minutes * MINUTE_S
    return instant if 0 <= instant < JOUR_S else None


def duree_dite(duree_s: float) -> str:
    """« 1 h 52 » ou « 38 min », arrondi à la minute du dessus : une attente n'est jamais de « 0 min »."""
    return temps.duree_dite(max(1, -int(-duree_s // MINUTE_S)))


def heure_dite(instant_s: float) -> str:
    """« 8 h » ou « 19 h 30 »."""
    return temps.heure_dite(int(instant_s // MINUTE_S))


def point_de_lecture(passage: Passage, instant_s: float) -> tuple[int, float]:
    """Où se trouve l'antenne dans ce passage : (rang de la piste, position dans la piste en secondes)."""
    if not passage.emission.pistes:
        return 0, 0.0       # une attente n'a rien à lire
    ecoule = max(0.0, instant_s - passage.debut) + passage.avance
    for rang, piste in enumerate(passage.emission.pistes):
        if ecoule < piste.duree:
            return rang, ecoule
        ecoule -= piste.duree
    return len(passage.emission.pistes) - 1, 0.0


def _lire_medias(base: sqlite3.Connection) -> list[dict]:
    """Les titres présents, avec leur clé portable, tels que composer les lit (base à lignes sqlite3.Row)."""
    sources = sources_suivies(base)
    # Vue « presents » : un titre dont le fichier a disparu ne passe pas à l'antenne. Seules les colonnes dont
    # composer se sert : « SELECT * » sur 90 000 titres coûtait plus d'une seconde (audit de rapidité 0.65, B4).
    curseur = base.execute(f"SELECT {', '.join(COLONNES_COMPOSEES)} FROM presents")
    curseur.row_factory = None
    medias = [dict(zip(COLONNES_COMPOSEES, ligne)) for ligne in curseur]
    for media in medias:
        media["cle"] = cle_portable(media["chemin"], sources)
    return medias


# --- Service pour l'interface ---

class Chaines(QObject):
    """Sert la grille à l'interface. Les instants y sont comptés en minutes depuis minuit ;
    au-delà de 1440, il s'agit du lendemain.

    Composition en fond : l'accueil (enCeMoment, rendezVous) ne l'attend pas sur une grande bibliothèque, il montre
    la grille précédente, ou des tuiles vides s'il n'y en a pas (antennePrete), le temps qu'elle se fasse. Tout le reste (page Chaînes, lecture d'une chaîne,
    zapping, Guide, téléphone) a besoin de la grille sur-le-champ et la compose lui-même si elle n'est pas prête.
    """

    change = Signal()       # la bibliothèque ou les playlists ont changé : la grille est à relire
    _composition_finie = Signal(object)    # (génération, jour, chaînes), émis par le fil de composition

    def __init__(self, bibliotheque: Bibliotheque, horloge: Callable[[], datetime] = datetime.now, parent=None) -> None:
        super().__init__(parent)
        self._bibliotheque = bibliotheque
        self._horloge = horloge
        # Les chaînes d'un jour sont composées une fois : regarder un titre en cours de journée
        # ne doit pas rebattre la grille qu'on a sous les yeux.
        self._composees: dict[date, list[Chaine]] = {}
        # Heures d'antenne de la chaîne Jeunesse (réglage « antenne_jeunesse »), None : toute la journée.
        self._heures_jeunesse: tuple[float, float] | None = None
        # Heure du rendez-vous du soir sur Ciné du soir (réglage « rendez_vous »), None : pas de rendez-vous.
        self._rendez_vous_s: float | None = None
        # Le film du soir une fois annoncé (jour, chemin) : il reste celui de la soirée, même si la grille est recomposée.
        self._film_annonce: tuple[date, str] | None = None
        # Chaque oubli et chaque composition faite ici ouvrent une génération : un résultat du fil de fond d'une
        # génération passée décrit une bibliothèque qui a changé depuis, il ne devient pas la grille du jour.
        self._generation = 0
        # Changer de profil ou restaurer une base ouvre une époque : rien de ce qui la précède ne se montre plus,
        # même un instant (un profil enfant verrait les titres des grands).
        self._epoque = 0
        self._en_fond: date | None = None       # jour que le fil compose ; un seul fil à la fois
        self._fond_en_echec = False             # la dernière composition en fond a échoué : la suivante se fait sur place
        # Dernière grille connue (jour, chaînes), montrée à l'accueil pendant qu'on en compose une autre : sans elle, ses
        # tuiles se vidaient toutes les deux secondes pendant une recherche de fiches (relecture 0.65.13).
        self._derniere: tuple[date, list[Chaine]] | None = None
        # Au lancement, le fil de composition attend la première image (voir attendre_premiere_image) ; ailleurs
        # (essais, mode serveur), il part tout de suite.
        self._image_montree = True
        self._jour_retenu: date | None = None   # composition demandée avant la première image
        self._composition_finie.connect(self._recevoir_composition)
        bibliotheque.parcoursFini.connect(self._oublier)
        bibliotheque.playlistChanged.connect(self._oublier)
        bibliotheque.restauree.connect(self._tout_oublier)
        # Changer de profil change les titres visibles : la grille est refaite tout de suite.
        bibliotheque.profilsChanged.connect(self._tout_oublier)
        # Genres, réalisateurs et durées arrivent un par un pendant la recherche en ligne ou l'indexation :
        # on attend la fin de la rafale, plutôt que de relire toute la base à chaque fichier.
        self._attente_fiches = QTimer(self, singleShot=True, interval=DELAI_FICHES_MS)
        self._attente_fiches.timeout.connect(self._oublier)
        bibliotheque.ficheNotee.connect(self._attendre_fiches)
        self._attente_mesures = QTimer(self, singleShot=True, interval=SILENCE_MESURES_MS)
        self._attente_mesures.timeout.connect(self._oublier)
        self._premiere_mesure = 0.0     # instant de la première mesure pas encore prise en compte (0 : aucune)
        bibliotheque.mediaMesure.connect(self._attendre_mesures)

    def _attendre_fiches(self, *_) -> None:
        # Le délai court depuis la première fiche de la rafale : la grille se complète toutes les deux secondes,
        # au lieu d'attendre la fin d'une recherche qui peut durer plusieurs minutes.
        if not self._attente_fiches.isActive():
            self._attente_fiches.start()

    def _attendre_mesures(self) -> None:
        # Chaque mesure repousse la recomposition (3 s de silence) ; une rafale sans fin la reçoit quand même toutes les 30 s.
        maintenant = time.monotonic()
        if not self._premiere_mesure:
            self._premiere_mesure = maintenant
        if maintenant - self._premiere_mesure >= PLAFOND_MESURES_S:
            self._attente_mesures.stop()
            self._oublier()
        else:
            self._attente_mesures.start()

    def regler_jeunesse(self, texte: str) -> None:
        """Pose les heures d'antenne de la chaîne Jeunesse, écrites « 08:00-19:30 » (vide : toute la journée)."""
        heures = heures_d_antenne(texte)
        if heures != self._heures_jeunesse:
            self._heures_jeunesse = heures
            self._oublier()

    def regler_rendez_vous(self, texte: str) -> None:
        """Pose l'heure du rendez-vous du soir, écrite « 20:50 » (vide : aucun)."""
        heure = heure_reglee(texte)
        if heure != self._rendez_vous_s:
            self._rendez_vous_s = heure
            self._oublier()

    def _oublier(self, *_) -> None:
        self._premiere_mesure = 0.0
        self._retenir_film_du_soir()
        self._composees.clear()
        self._generation += 1
        self.change.emit()

    def _tout_oublier(self, *_) -> None:
        """Comme _oublier, sans même garder la dernière grille pour l'accueil (profil changé, base restaurée)."""
        self._epoque += 1
        self._derniere = None
        self._oublier()

    def _retenir_film_du_soir(self) -> None:
        """À partir de l'heure où il s'annonce, le film du soir ne change plus de la journée.

        Sans cela, une grille recomposée en pleine soirée (un fichier arrive, une playlist change) en tirerait
        un autre dès que celui-ci est noté comme vu : l'accueil annoncerait un film « commencé à 20 h 50 »
        que personne n'a vu commencer. La mémoire ne tient que le temps de la séance.
        """
        maintenant = self._horloge()
        jour = maintenant.date()
        if self._film_annonce is not None and self._film_annonce[0] != jour:
            self._film_annonce = None
        if self._film_annonce is not None or self.minute() * MINUTE_S < DEBUT_ANNONCE_S:
            return
        cine = next((c for c in self._composees.get(jour, []) if c.numero == NUMERO_CINE), None)
        if cine is not None and cine.film_du_soir is not None and cine.rendez_vous_s is not None:
            self._film_annonce = (jour, cine.film_du_soir.pistes[0].chemin)

    def _lire_base(self) -> tuple[list[dict], list[tuple[str, list[str]]]]:
        return _lire_medias(self._bibliotheque.base), self._lire_playlists()

    def _lire_playlists(self) -> list[tuple[str, list[str]]]:
        playlists = []
        # Lus une fois pour toutes les playlists par règles : chacune relisait toute la bibliothèque sur le fil
        # d'interface (2,8 s pour deux playlists à 92 000 titres).
        titres = functools.cache(self._bibliotheque.medias_pour_regles)
        for playlist in self._bibliotheque.base.execute("SELECT id, nom FROM playlists ORDER BY nom COLLATE NOCASE, id").fetchall():
            # Par la bibliothèque : une playlist par règles n'a pas d'éléments rangés, elle se compose à la demande.
            playlists.append((playlist["nom"], self._bibliotheque.chemins_de_playlist(playlist["id"], titres)))
        return playlists

    def du_jour(self, jour: date) -> list[Chaine]:
        if jour not in self._composees:
            # Composée ici : une composition encore en cours dans le fil arrivera trop tard (voir _recevoir_composition).
            self._generation += 1
            self._installer(jour, composer(*self._lire_base(), jour))
            if jour in (self._en_fond, self._jour_retenu):
                # L'accueil attend le fil avec ses tuiles vides, et personne d'autre ne lui dirait que c'est prêt.
                # En différé : celui qui demande la grille est peut-être déjà en train de répondre à « change ».
                QTimer.singleShot(0, self.change.emit)
        return self._composees[jour]

    def _du_jour_sans_attendre(self, jour: date) -> list[Chaine] | None:
        """Les chaînes du jour si elles sont prêtes ; sinon la composition part dans un fil à part, et l'on rend en
        attendant la grille précédente du même jour, ou None s'il n'y en a pas.

        Sur une petite bibliothèque, ou une base sans fichier (essais en mémoire), elle est faite tout de suite.
        """
        if jour in self._composees:
            return self._composees[jour]
        base = self._bibliotheque.base
        sans_fichier = not base.execute("PRAGMA database_list").fetchone()[2]
        if sans_fichier or self._fond_en_echec or base.execute("SELECT COUNT(*) FROM medias").fetchone()[0] < TITRES_COMPOSITION_EN_FOND:
            self._fond_en_echec = False
            return self.du_jour(jour)
        if not self._image_montree:
            self._jour_retenu = jour
        elif self._en_fond is None:
            self._lancer_en_fond(jour)
        # Un fil déjà en route : sa fin sera annoncée, et l'accueil redemandera alors la grille à jour.
        return self._derniere[1] if self._derniere is not None and self._derniere[0] == jour else None

    def _lancer_en_fond(self, jour: date) -> None:
        self._en_fond = jour
        # Le fil lit la base par sa propre connexion : les écritures en attente de validation doivent y être.
        self._bibliotheque._valider()
        fichier = self._bibliotheque.base.execute("PRAGMA database_list").fetchone()[2]
        # Les playlists par règles se composent par la bibliothèque, qui ne se lit que depuis ce fil-ci.
        threading.Thread(target=self._composer_en_fond, args=(self._generation, self._epoque, jour, fichier, self._lire_playlists()),
                         name="composition des chaînes", daemon=True).start()

    def _composer_en_fond(self, generation: int, epoque: int, jour: date, fichier: str, playlists: list) -> None:
        """Dans le fil à part : lit les titres par sa propre connexion, compose, rend le résultat."""
        try:
            # Le chemin tel quel, et non une adresse « file:...?mode=ro » : un « # », un « %41 » ou un partage réseau
            # dans le dossier des données y désignait un autre fichier. La lecture seule se demande ensuite.
            base = sqlite3.connect(fichier, timeout=10)
            try:
                base.execute("PRAGMA query_only = ON")
                base.row_factory = sqlite3.Row
                medias = _lire_medias(base)
            finally:
                base.close()
            chaines = composer(medias, playlists, jour)
        except Exception:
            # Lecture impossible (base verrouillée trop longtemps) : la demande suivante composera sur le fil
            # d'interface. Le journal garde la trace.
            logging.getLogger(__name__).exception("Composition des chaînes en fond impossible")
            chaines = None
        self._composition_finie.emit((generation, epoque, jour, chaines))

    def _recevoir_composition(self, resultat: tuple) -> None:
        generation, epoque, jour, chaines = resultat
        self._en_fond = None
        if jour in self._composees:
            return
        if chaines is None:
            self._fond_en_echec = True
        elif generation == self._generation:
            self._installer(jour, chaines)
        elif epoque == self._epoque:
            # La bibliothèque a changé pendant la composition : la grille n'est plus tout à fait juste, mais l'accueil
            # la montre en attendant la suivante. Sans cela, une rafale de fiches le laissait vide jusqu'à la fin.
            self._poser_reglages(jour, chaines)
            self._derniere = (jour, chaines)
        # L'accueil relit, et lance par là même la composition suivante si celle-ci n'a pas suffi.
        self.change.emit()

    def attendre_premiere_image(self, fenetre) -> None:
        """Retient la composition en fond jusqu'à la première image de la fenêtre.

        Pendant ce temps le fil de rendu crée le rendu de mpv, en Python : un fil de composition qui calcule à côté
        lui dispute le verrou de Python et retardait la première image (mesuré à 92 000 titres : gel de 1,0 s au lieu
        de 0,6 s, première image 4,7 s au lieu de 4,3 s).
        """
        self._image_montree = False
        # Mise en file : frameSwapped est émis par le fil de rendu, le service ne se touche que depuis le fil d'interface.
        fenetre.frameSwapped.connect(self._image_vue, Qt.ConnectionType.QueuedConnection)

    @Slot()
    def _image_vue(self) -> None:
        fenetre = self.sender()
        if fenetre is not None:
            # Une seule fois : ne pas faire passer du Python à chaque image (voir AGENTS.md, 0.18.1).
            fenetre.frameSwapped.disconnect(self._image_vue)
        if self._image_montree:
            return
        self._image_montree = True
        jour, self._jour_retenu = self._jour_retenu, None
        if jour is not None and jour not in self._composees and self._en_fond is None:
            self._lancer_en_fond(jour)

    @Slot(result=bool)
    def antennePrete(self) -> bool:
        """Vrai quand les chaînes du jour sont composées : tant qu'elles ne le sont pas, l'accueil montre des tuiles vides."""
        return self._du_jour_sans_attendre(self._horloge().date()) is not None

    def _installer(self, jour: date, chaines: list[Chaine]) -> None:
        """Range les chaînes composées d'un jour et y pose les réglages de ce poste (Jeunesse, rendez-vous)."""
        # On ne garde que le jour demandé et ses voisins : la veille ne sert plus.
        self._composees = {j: c for j, c in self._composees.items() if abs((j - jour).days) <= 1}
        self._poser_reglages(jour, chaines)
        self._composees[jour] = chaines
        if jour == self._horloge().date():
            self._derniere = (jour, chaines)

    def _poser_reglages(self, jour: date, chaines: list[Chaine]) -> None:
        for chaine in chaines:
            if chaine.numero == NUMERO_JEUNESSE and self._heures_jeunesse:
                chaine.ouverture_s, chaine.fermeture_s = self._heures_jeunesse
            if chaine.numero == NUMERO_CINE:
                chaine.rendez_vous_s = self._rendez_vous_s
                if self._film_annonce is not None and self._film_annonce[0] == jour:
                    # Le film déjà annoncé garde sa place, même vu entre-temps. Retiré de la bibliothèque
                    # ou interdit au profil en cours, il laisse la place à celui de la nouvelle grille.
                    tenu = next((e for e in chaine.emissions if e.pistes[0].chemin == self._film_annonce[1]), None)
                    if tenu is not None:
                        chaine.film_du_soir = tenu

    @staticmethod
    def _hors_antenne(chaine: Chaine) -> str:
        """Ce qu'affiche la ligne d'une chaîne fermée à cette heure ; vide si elle émet toute la journée."""
        if chaine.ouverture_s == 0 and chaine.fermeture_s >= JOUR_S:
            return ""
        return tr("chaines", "Fin des programmes, reprise à {}").format(heure_dite(chaine.ouverture_s))

    def _chaine(self, numero: int, jour: date) -> Chaine | None:
        return next((c for c in self.du_jour(jour) if c.numero == numero), None)

    def _passage(self, numero: int, minute: float) -> tuple[Passage, float] | None:
        """Le passage de la chaîne à cette minute, et le décalage (en secondes) du jour où il se trouve."""
        aujourdhui = self._horloge().date()
        instant = minute * MINUTE_S
        decalage = JOUR_S if instant >= JOUR_S else 0
        jour = aujourdhui + timedelta(days=1) if decalage else aujourdhui
        chaine = self._chaine(numero, jour)
        if chaine is None or not chaine.emet(jour):
            return None
        passage = passage_a(chaine, instant - decalage)
        return (passage, decalage) if passage else None

    @staticmethod
    def _decrire(passage: Passage, decalage: float) -> dict:
        """Un programme pour l'interface ; « clips » dit combien de vidéos perso il réunit (0 pour tout autre programme).

        « dureeEntiere » dépasse « fin » - « debut » quand minuit coupe le programme : le lire depuis le début dure tout cela.
        """
        return {"debut": (passage.debut + decalage) / MINUTE_S, "fin": (passage.fin + decalage) / MINUTE_S,
                "titre": passage.emission.titre, "precision": passage.emission.precision, "rayon": passage.emission.rayon,
                "clips": len(passage.emission.pistes) if passage.emission.rayon == RAYON_PERSO else 0,
                "dureeEntiere": max(passage.emission.duree, passage.fin - passage.debut) / MINUTE_S}

    @Slot(result=float)
    def minute(self) -> float:
        """L'heure qu'il est, en minutes depuis minuit."""
        maintenant = self._horloge()
        return maintenant.hour * 60 + maintenant.minute + maintenant.second / 60

    @Slot(result=str)
    def jourDit(self) -> str:
        return temps.semaine_jour_et_mois(self._horloge().date())

    @Slot(result=str)
    def jourEtMoisDits(self) -> str:
        """« 24 décembre » : la date dans une phrase, comme le nom proposé pour une playlist."""
        return temps.jour_et_mois(self._horloge().date())

    @Slot(float, float, result="QVariantList")
    def antenne(self, debut_min: float, duree_min: float) -> list[dict]:
        """Les lignes de la grille pour la fenêtre demandée : une par chaîne, avec ses programmes visibles."""
        aujourdhui = self._horloge().date()
        demain = aujourdhui + timedelta(days=1)
        debut, fin = debut_min * MINUTE_S, (debut_min + duree_min) * MINUTE_S
        lignes = []
        for chaine in self.du_jour(aujourdhui):
            programmes = []
            if chaine.emet(aujourdhui):
                programmes += [self._decrire(p, 0) for p in grille(chaine, fin) if p.fin > debut]
            suite = self._chaine(chaine.numero, demain) if fin > JOUR_S else None
            if suite is not None and suite.emet(demain):
                programmes += [self._decrire(p, JOUR_S) for p in grille(suite, fin - JOUR_S)]
            relache = "" if chaine.emet(aujourdhui) else chaine.relache
            # Chaîne fermée sur toute la fenêtre montrée : sa ligne le dit, comme pour un jour de relâche.
            if not relache and not programmes:
                relache = self._hors_antenne(chaine)
            lignes.append({"numero": chaine.numero, "nom": chaine.nom, "origine": chaine.origine, "encre": chaine.encre,
                           "perso": chaine.perso, "relache": relache, "programmes": programmes})
        return lignes

    @Slot(float, float, float, result="QVariantList")
    def antenneRegroupee(self, debut_min: float, duree_min: float, lisible_min: float) -> list[dict]:
        """Les lignes d'`antenne` pour la page Chaînes : les titres courts voisins y font un seul bloc (voir guide.py).

        lisible_min : ce que dure le plus petit bloc lisible, que seule la page connaît (il dépend de sa largeur).
        Souvenirs garde sa ligne telle quelle : ses vidéos sont déjà réunies en séances, qui ont un nom.
        """
        lignes = self.antenne(debut_min, duree_min)
        for ligne in lignes:
            if ligne["numero"] != NUMERO_SOUVENIRS:
                ligne["programmes"] = guide.reunir_les_courts(ligne["programmes"], debut_min, debut_min + duree_min, lisible_min)
        return lignes

    @Slot(result="QVariantList")
    def enCeMoment(self) -> list[dict]:
        """Ce qui passe à cet instant, pour l'accueil : une entrée par chaîne à l'antenne, dans l'ordre des numéros.

        Une chaîne en relâche ou fermée à cette heure n'y figure pas : il n'y a rien à y prendre en route.
        « chemin » est le fichier en cours de lecture (celui dont l'accueil montre l'image).
        """
        chaines = self._du_jour_sans_attendre(self._horloge().date())
        return [] if chaines is None else self._a_l_antenne(TUILES_EN_CE_MOMENT_MAX, chaines)

    def _a_l_antenne(self, limite: int | None, chaines: list[Chaine] | None = None) -> list[dict]:
        """Les programmes en cours, une entrée par chaîne à l'antenne ; au plus « limite » (None : toutes)."""
        jour = self._horloge().date()
        instant = self.minute() * MINUTE_S
        en_cours = []
        for chaine in chaines if chaines is not None else self.du_jour(jour):
            passage = passage_a(chaine, instant) if chaine.emet(jour) else None
            if passage is None:
                continue
            rang, _position = point_de_lecture(passage, instant)
            # Pendant l'attente du rendez-vous, la tuile montre déjà l'image du film du soir.
            pistes = passage.emission.pistes or chaine.film_du_soir.pistes
            en_cours.append({**self._decrire(passage, 0), "numero": chaine.numero, "nom": chaine.nom, "encre": chaine.encre,
                             "chemin": pistes[rang].chemin, "rang": rang + 1})
            if len(en_cours) == limite:
                break
        return en_cours

    @Slot(result="QVariantMap")
    def leGuide(self) -> dict:
        """De quoi dresser le Guide (chaîne 0) : l'heure, la fenêtre de la soirée et ses rangées, les chaînes à présenter.

        Les rangées viennent de `antenne`, les présentations de `_a_l_antenne` : les mêmes horaires que la page Chaînes.
        """
        maintenant = self.minute()
        debut, duree = guide.fenetre_soiree(maintenant)
        rangees = guide.rangees(self.antenne(debut, duree), maintenant)
        return {"maintenant": maintenant, "debut": debut, "duree": duree, "rangees": rangees,
                "presentees": guide.a_presenter(self._a_l_antenne(None), maintenant)}

    @Slot(int, int, result=int)
    def voisineAvecGuide(self, numero: int, pas: int) -> int:
        """Comme `voisine`, mais le Guide (chaîne 0) prend place avant la première chaîne. Rend 0 pour le Guide."""
        jour = self._horloge().date()
        instant = self.minute() * MINUTE_S
        numeros = [c.numero for c in self.du_jour(jour) if c.emet(jour) and passage_a(c, instant) is not None]
        return guide.voisine(numeros, numero, pas)

    @Slot(result="QVariantMap")
    def rendezVous(self) -> dict:
        """Le film du soir, pour la ligne de l'accueil : de 18 h jusqu'à la fin du film. Vide hors de ces heures,
        et les jours sans rendez-vous (réglage sur « Aucun », ou plus aucun film long à voir).

        « commence » dit si le film est déjà à l'antenne : avant, la ligne mène à sa fiche ; après, à la chaîne.
        """
        jour = self._horloge().date()
        instant = self.minute() * MINUTE_S
        chaines = self._du_jour_sans_attendre(jour)
        chaine = next((c for c in chaines or [] if c.numero == NUMERO_CINE), None)
        if chaine is None or chaine.film_du_soir is None or chaine.rendez_vous_s is None or not chaine.emet(jour):
            return {}
        film, debut = chaine.film_du_soir, chaine.rendez_vous_s
        fin = min(debut + film.duree, JOUR_S)
        if instant < DEBUT_ANNONCE_S or instant >= fin:
            return {}
        commence = instant >= debut
        if commence:
            surtitre = tr("chaines", "En ce moment sur la {}").format(chaine.numero)
            detail = tr("chaines", "Commencé à {debut} · fin à {fin}").format(debut=heure_dite(debut), fin=heure_dite(fin))
        else:
            surtitre = tr("chaines", "Ce soir sur la {numero} · {heure}").format(numero=chaine.numero, heure=heure_dite(debut))
            detail = tr("chaines", "{film} · {duree} · dans {attente}").format(film=film.precision, duree=duree_dite(film.duree), attente=duree_dite(debut - instant))
        return {"numero": chaine.numero, "titre": film.titre, "chemin": film.pistes[0].chemin, "rayon": film.rayon, "commence": commence,
                "surtitre": surtitre, "detail": detail}

    @Slot(int, float, result="QVariantMap")
    def programme(self, numero: int, minute: float) -> dict:
        """Le programme de la chaîne à cette minute ; vide si la chaîne n'émet pas."""
        trouve = self._passage(numero, minute)
        return self._decrire(*trouve) if trouve else {}

    def _detail_du_film(self, film: Emission) -> str:
        """« Film, 2010 · 1 h 25 · Drame, Histoire · de Untel » : ce que la fiche en ligne sait s'ajoute à la durée."""
        parties = [film.precision, duree_dite(film.duree)]
        ligne = self._bibliotheque.base.execute("SELECT genres, realisateur FROM presents WHERE chemin = ?", (film.pistes[0].chemin,)).fetchone()
        if ligne is not None:
            genres, realisateurs = _liste(ligne["genres"])[:GENRES_DITS_MAX], _liste(ligne["realisateur"])
            if genres:
                parties.append(noms_de_genres.liste_affichee(SEPARATEUR_LISTE.join(genres)))
            if realisateurs:
                parties.append(tr("chaines", "de {}", "réalisateur").format(SEPARATEUR_LISTE.join(realisateurs)))
        return " · ".join(parties)

    def _film_de_demain(self, ce_soir: Emission) -> dict:
        """Le film du soir de demain, tel qu'on peut le prévoir : le premier film à voir de l'ordre de demain,
        celui de ce soir mis à part (il sera vu d'ici là). Vide s'il n'en reste pas, ou sans rendez-vous demain.

        Une prévision et non une promesse : regarder ce film avant demain soir en fait passer un autre.
        """
        demain = self._horloge().date() + timedelta(days=1)
        chaine = self._chaine(NUMERO_CINE, demain)
        if chaine is None or chaine.rendez_vous_s is None or not chaine.emet(demain):
            return {}
        film = next((e for e in chaine.emissions[:chaine.a_voir] if e.pistes != ce_soir.pistes), None)
        if film is None:
            return {}
        return {"titre": film.titre, "detail": f"{film.precision} · {duree_dite(film.duree)}", "heure": heure_dite(chaine.rendez_vous_s)}

    def _ensuite(self, numero: int, fin_min: float) -> dict:
        """Le programme qui suit celui qui finit à cette minute. L'attente du rendez-vous ne s'annonce pas :
        ce qu'on attend, c'est le film du soir, à son heure."""
        suivant = self.programme(numero, fin_min + 1 / MINUTE_S)
        if suivant.get("rayon") == RAYON_ATTENTE:
            return self.programme(numero, suivant["fin"] + 1 / MINUTE_S)
        return suivant

    def _bloc_entier(self, numero: int, premier: Passage, decalage: float, fin_min: float) -> Passage:
        """Les programmes qui se suivent de « premier » à fin_min, réunis en un seul passage à plusieurs fichiers.

        C'est la forme d'une séance de souvenirs ou d'un album : le lecteur enchaîne ses fichiers et revient sur la
        chaîne après le dernier, sans cas particulier. Rend « premier » lui-même s'il est seul dans le bloc.
        """
        fin_s = fin_min * MINUTE_S - decalage
        passages = [premier]
        while passages[-1].fin < fin_s - MEME_INSTANT_S:
            # Un bloc peut passer minuit : c'est `_passage` qui sait dans quelle journée chercher la suite.
            trouve = self._passage(numero, (passages[-1].fin + decalage + MEME_INSTANT_S) / MINUTE_S)
            if trouve is None:
                break
            suivant, son_decalage = trouve
            passages.append(Passage(suivant.emission, suivant.debut + son_decalage - decalage, suivant.fin + son_decalage - decalage))
        if len(passages) == 1:
            return premier
        emissions = [passage.emission for passage in passages]
        reunie = Emission(guide.titre_du_bloc([e.rayon for e in emissions]), "", emissions[0].rayon,
                          tuple(piste for e in emissions for piste in e.pistes))
        return Passage(reunie, premier.debut, passages[-1].fin)

    @Slot(int, float, result="QVariantMap")
    @Slot(int, float, float, result="QVariantMap")
    def lecture(self, numero: int, debut_min: float, fin_min: float = 0.0) -> dict:
        """De quoi lancer la chaîne dans le lecteur.

        debut_min négatif : on prend l'antenne en cours de route. Sinon : le programme qui
        commence à cette minute, depuis son début, et avec lui tous ceux qui le suivent jusqu'à fin_min
        (un bloc réuni de la page Chaînes ; sans fin_min, lui seul). Renvoie les chemins à lire, le rang du
        premier et la position où le prendre, plus de quoi remplir le bandeau de chaîne.
        """
        en_direct = debut_min < 0
        maintenant = self.minute()
        # Un programme demandé « depuis le début » se retrouve par un instant situé juste après son début.
        trouve = self._passage(numero, maintenant if en_direct else debut_min + 1 / MINUTE_S)
        chaine = self._chaine(numero, self._horloge().date())
        if chaine is None:
            return {}
        if trouve is None:
            # Chaîne fermée à cette heure : rien à lire, mais de quoi le dire à l'écran.
            return {"ferme": self._hors_antenne(chaine), "nom": chaine.nom} if chaine.emet(self._horloge().date()) else {}
        passage, decalage = trouve
        if passage.emission.rayon == RAYON_ATTENTE:
            # Demandée depuis la grille, l'attente mène au film du soir, depuis son début.
            if not en_direct:
                return self.lecture(numero, (passage.fin + decalage) / MINUTE_S)
            # À l'antenne : rien à lire, mais de quoi dresser l'écran d'attente jusqu'à « fin ».
            # « chemin » mène l'interface à la fiche du film (affiche, résumé) ; « demain » peut être vide.
            film = chaine.film_du_soir
            return {**self._decrire(passage, decalage), "attente": True, "nom": chaine.nom, "encre": chaine.encre,
                    "chaine": numero, "heure": heure_dite(passage.fin), "chemin": film.pistes[0].chemin,
                    "detail": self._detail_du_film(film), "demain": self._film_de_demain(film)}
        if not en_direct:
            passage = self._bloc_entier(numero, passage, decalage, fin_min)
        rang, position = point_de_lecture(passage, maintenant * MINUTE_S - decalage) if en_direct else (0, 0.0)
        if en_direct and rang == 0 and position < SEUIL_DEBUT_S:
            position = 0.0
        description = self._decrire(passage, decalage)
        description.update({
            "numero": numero, "nom": chaine.nom, "encre": chaine.encre, "enDirect": en_direct,
            "chemins": [piste.chemin for piste in passage.emission.pistes], "rang": rang, "position": position,
            # Ce qui suit à l'antenne ; hors direct on a quitté l'horaire, la suite est le retour sur la chaîne.
            "ensuite": self._ensuite(numero, description["fin"]) if en_direct else {},
        })
        return description

    @Slot(int, int, result=int)
    def voisine(self, numero: int, pas: int) -> int:
        """Numéro de la chaîne suivante (pas = 1) ou précédente (pas = -1) qui émet aujourd'hui.

        Une chaîne en relâche ou fermée à cette heure est sautée : il n'y a rien à y prendre en route.
        """
        jour = self._horloge().date()
        instant = self.minute() * MINUTE_S
        numeros = [c.numero for c in self.du_jour(jour) if c.emet(jour) and passage_a(c, instant) is not None]
        if not numeros:
            return 0
        if numero not in numeros:
            return numeros[0]
        return numeros[(numeros.index(numero) + pas) % len(numeros)]
