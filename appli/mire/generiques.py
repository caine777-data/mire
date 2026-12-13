"""
Génériques : où commence et où finit le générique de début d'un épisode.

Trois sources, sans service en ligne : les chapitres du fichier quand l'un d'eux est nommé comme un
générique, le son commun aux épisodes d'une saison (comme le font Plex et Jellyfin), et le repère que
l'utilisateur marque lui-même (rangé par bibliotheque.py).

Ce module ne contient que de la logique pure, sans Qt ni mpv : lecture des chapitres, empreinte d'un
son déjà extrait (voir ecoute.py), comparaison des empreintes.
"""

import re
import statistics
import wave
from array import array
from pathlib import Path

# Mots qui, dans le titre d'un chapitre, désignent à eux seuls le générique de début.
MOTS_DEBUT = frozenset({"opening", "intro", "op"})
# Mots ambigus : « Générique » ou « Credits » désignent aussi bien celui de fin.
MOTS_AMBIGUS = frozenset({"générique", "generique", "credits", "crédits", "titles"})
MOTS_FIN = frozenset({"fin", "end", "ending", "closing", "outro", "ed"})

DUREE_MIN_S = 15        # en dessous, c'est un carton ou un logo, pas un générique à passer
DUREE_MAX_S = 240       # au-delà, le chapitre couvre autre chose que le générique
PART_DEBUT = 0.5        # un générique de début commence dans la première moitié de l'épisode


def _est_generique_de_debut(titre: str) -> bool:
    mots = set(re.findall(r"[a-zà-ÿ]+", titre.lower()))
    if mots & MOTS_DEBUT:
        return True
    return bool(mots & MOTS_AMBIGUS) and not mots & MOTS_FIN


def depuis_chapitres(chapitres: list[dict], duree: float) -> tuple[float, float] | None:
    """Rend (début, fin) en secondes du générique de début d'après les chapitres, ou None.

    chapitres : la liste de mpv, dans l'ordre, chaque entrée avec « title » et « time ».
    Un chapitre se termine où commence le suivant, le dernier à la fin du fichier.
    """
    if duree <= 0:
        return None
    for rang, chapitre in enumerate(chapitres):
        debut = float(chapitre.get("time") or 0.0)
        fin = float(chapitres[rang + 1].get("time") or 0.0) if rang + 1 < len(chapitres) else duree
        if not _est_generique_de_debut(str(chapitre.get("title") or "")):
            continue
        if debut < PART_DEBUT * duree and DUREE_MIN_S <= fin - debut <= DUREE_MAX_S:
            return debut, fin
    return None


# --- Générique trouvé par le son commun aux épisodes ---
#
# mpv écrit, pour le début de chaque épisode, l'enveloppe de huit bandes de fréquences (un canal par
# bande). Chaque dixième de seconde devient 7 bits : pour deux bandes voisines, leur écart a-t-il grandi
# depuis l'instant d'avant ? Ces bits résistent au volume et au réencodage. Deux épisodes sont comparés
# à tous les décalages ; au meilleur, le passage où les bits coïncident est le son commun.

DUREE_ANALYSEE_S = 600          # le générique de début est cherché dans les dix premières minutes
CADENCE_ENVELOPPE_HZ = 1000     # cadence de l'enveloppe écrite par mpv
TRAMES_PAR_S = 10               # une empreinte par dixième de seconde
# Bandes de fréquences (Hz) : là où vivent la voix et la musique, espacées comme l'oreille les entend.
BANDES_HZ = ((200, 300), (300, 450), (450, 650), (650, 950), (950, 1400), (1400, 2000), (2000, 2800), (2800, 3700))
BITS_PAR_TRAME = len(BANDES_HZ) - 1

FENETRE_S = 4                   # la ressemblance est jugée sur quatre secondes glissantes
SEUIL_RESSEMBLANCE = 0.75       # part de bits identiques : 0,5 au hasard, près de 1 pour le même son
TROU_MAX_S = 3                  # un passage commun peut contenir un bref désaccord (bruitage, coupe)
# Chaque épisode est comparé à ses douze plus proches voisins de la saison. Quatre ne suffisaient pas : sur une vraie
# saison, le générique change par endroits (bruitages, variantes) et un épisode ne s'accorde qu'avec certains autres.
VOISINS_COMPARES = 12
ACCORD_MAX_S = 3.0              # deux comparaisons désignent le même générique si leurs bornes diffèrent de moins
MARGE_DEBUT_S = 1.0             # la fenêtre glissante accroche une seconde trop tôt (mesuré contre un chapitre)
# Elle lâche aussi trop tard : sur 11 épisodes d'une saison, le son commun s'arrête de 0 à 2 s avant la fin trouvée.
# Une seconde de moins ramène l'écart à une seconde au plus, dans un sens ou dans l'autre.
MARGE_FIN_S = 1.0
# Deux fichiers qui se ressemblent presque d'un bout à l'autre sont le même épisode en double, pas deux épisodes
# au même générique : au-delà de cette part du son écouté, le passage commun est écarté.
PART_DOUBLON = 0.8


def graphe_enveloppe() -> str:
    """Le filtre à donner à mpv : une bande par canal, redressée, puis ramenée à une cadence très basse."""
    noms = [f"b{rang}" for rang in range(len(BANDES_HZ))]
    graphe = f"aformat=channel_layouts=mono,aresample=8000,asplit={len(BANDES_HZ)}" + "".join(f"[{nom}]" for nom in noms) + ";"
    for nom, (bas, haut) in zip(noms, BANDES_HZ):
        graphe += f"[{nom}]highpass=f={bas},lowpass=f={haut},aeval=abs(val(0))[e{nom}];"
    graphe += "".join(f"[e{nom}]" for nom in noms) + f"amerge=inputs={len(BANDES_HZ)},aresample={CADENCE_ENVELOPPE_HZ}"
    return f"lavfi=[{graphe}]"


def empreinte_du_son(fichier: Path) -> bytes:
    """Lit l'enveloppe écrite par mpv (WAV, un canal par bande) et rend un octet par dixième de seconde.

    Rend une empreinte vide si le fichier n'a pas la forme attendue (piste son absente ou illisible).
    """
    with wave.open(str(fichier), "rb") as son:
        canaux, cadence, largeur = son.getnchannels(), son.getframerate(), son.getsampwidth()
        if canaux != len(BANDES_HZ) or largeur not in (2, 4) or cadence < TRAMES_PAR_S:
            return b""
        echantillons = array("h" if largeur == 2 else "i", son.readframes(son.getnframes()))
    par_trame = cadence // TRAMES_PAR_S
    energies = []
    for debut in range(0, len(echantillons) // canaux - par_trame, par_trame):
        bloc = echantillons[debut * canaux:(debut + par_trame) * canaux]
        energies.append([sum(abs(valeur) for valeur in bloc[canal::canaux]) for canal in range(canaux)])
    octets = bytearray()
    for avant, ici in zip(energies, energies[1:]):
        octet = 0
        for bande in range(BITS_PAR_TRAME):
            if (ici[bande] - ici[bande + 1]) - (avant[bande] - avant[bande + 1]) > 0:
                octet |= 1 << bande
        octets.append(octet)
    return bytes(octets)


def meilleur_decalage(a: bytes, b: bytes) -> int:
    """Le décalage, en trames, où les deux empreintes se ressemblent le plus (positif : b est en avance sur a)."""
    # Les empreintes deviennent deux grands entiers : un décalage est un glissement de bits, la
    # comparaison un OU exclusif dont on compte les bits. Python fait cela très vite, sans bibliothèque.
    entier_a, entier_b = int.from_bytes(a, "little"), int.from_bytes(b, "little")
    meilleur, gain_max = 0, 0.0
    minimum = DUREE_MIN_S * TRAMES_PAR_S
    for decalage in range(-(len(b) - minimum), len(a) - minimum):
        # decalage >= 0 : la trame i de b est comparée à la trame i + decalage de a.
        x, y = (entier_a >> (8 * decalage), entier_b) if decalage >= 0 else (entier_a, entier_b >> (-8 * decalage))
        commun = min(len(a) - max(decalage, 0), len(b) - max(-decalage, 0))
        differents = ((x ^ y) & ((1 << (8 * commun)) - 1)).bit_count()
        # On compte les bits identiques au-delà du hasard : un long recouvrement médiocre ne doit pas gagner.
        gain = commun * BITS_PAR_TRAME / 2 - differents
        if gain > gain_max:
            meilleur, gain_max = decalage, gain
    return meilleur


def passage_commun(a: bytes, b: bytes) -> tuple[float, float, float, float] | None:
    """Le plus long passage sonore commun à deux épisodes : (début dans a, fin dans a, début dans b, fin dans b), en secondes."""
    if len(a) <= DUREE_MIN_S * TRAMES_PAR_S or len(b) <= DUREE_MIN_S * TRAMES_PAR_S:
        return None
    decalage = meilleur_decalage(a, b)
    depart_a, depart_b = max(decalage, 0), max(-decalage, 0)
    commun = min(len(a) - depart_a, len(b) - depart_b)
    pareils = [BITS_PAR_TRAME - (a[depart_a + i] ^ b[depart_b + i]).bit_count() for i in range(commun)]
    fenetre = FENETRE_S * TRAMES_PAR_S
    semblables, somme = [], sum(pareils[:fenetre])
    for i in range(commun - fenetre):
        semblables.append(somme / (fenetre * BITS_PAR_TRAME) >= SEUIL_RESSEMBLANCE)
        somme += pareils[i + fenetre] - pareils[i]
    trou_max = TROU_MAX_S * TRAMES_PAR_S
    meilleur, debut, dernier = None, None, 0
    # Les « faux » ajoutés en queue ferment un passage qui irait jusqu'au bout.
    for i, semblable in enumerate(semblables + [False] * (trou_max + 1)):
        if semblable:
            debut = i if debut is None else debut
            dernier = i
        elif debut is not None and i - dernier > trou_max:
            if meilleur is None or dernier - debut > meilleur[1] - meilleur[0]:
                meilleur = (debut, dernier + fenetre)
            debut = None
    if meilleur is None or meilleur[1] - meilleur[0] < DUREE_MIN_S * TRAMES_PAR_S:
        return None
    if meilleur[1] - meilleur[0] > PART_DOUBLON * min(len(a), len(b)):
        return None
    return ((depart_a + meilleur[0]) / TRAMES_PAR_S, (depart_a + meilleur[1]) / TRAMES_PAR_S,
            (depart_b + meilleur[0]) / TRAMES_PAR_S, (depart_b + meilleur[1]) / TRAMES_PAR_S)


def par_consensus(empreintes: list[bytes]) -> list[tuple[float, float] | None]:
    """Le générique de chaque épisode d'une saison, d'après le son qu'il partage avec ses voisins.

    empreintes : dans l'ordre des épisodes ; une empreinte vide (son illisible) est ignorée.
    Dès que la saison compte trois épisodes écoutés, il faut deux comparaisons d'accord : un passage
    partagé avec un seul autre épisode (un rappel, une chanson) n'est pas un générique.

    Second temps : le générique d'une saison a une durée, celle que la plupart des épisodes ont donnée.
    Un épisode resté sans résultat, ou dont le résultat est nettement plus court (le générique y est
    couvert par endroits), reçoit le passage de cette durée qu'une seule comparaison a trouvé.
    """
    ecoutes = [rang for rang, empreinte in enumerate(empreintes) if empreinte]
    accords_voulus = 2 if len(ecoutes) >= 3 else 1
    passages: dict[tuple[int, int], tuple[float, float, float, float] | None] = {}
    resultats: list[tuple[float, float] | None] = [None] * len(empreintes)
    tous_candidats: dict[int, list[tuple[float, float]]] = {}
    for rang in ecoutes:
        voisins = sorted((autre for autre in ecoutes if autre != rang), key=lambda autre: abs(autre - rang))[:VOISINS_COMPARES]
        candidats = []
        for autre in voisins:
            paire = (min(rang, autre), max(rang, autre))
            if paire not in passages:
                passages[paire] = passage_commun(empreintes[paire[0]], empreintes[paire[1]])
            passage = passages[paire]
            if passage is not None:
                candidats.append(passage[:2] if rang == paire[0] else passage[2:])
        tous_candidats[rang] = candidats
        # Le groupe de comparaisons qui s'accordent le mieux, autour de chaque candidat.
        groupe = max(([c for c in candidats if abs(c[0] - pivot[0]) <= ACCORD_MAX_S and abs(c[1] - pivot[1]) <= ACCORD_MAX_S] for pivot in candidats),
                     key=len, default=[])
        if len(groupe) < accords_voulus:
            continue
        debut = statistics.median(c[0] for c in groupe) + MARGE_DEBUT_S
        fin = statistics.median(c[1] for c in groupe) - MARGE_FIN_S
        if DUREE_MIN_S <= fin - debut <= DUREE_MAX_S:
            resultats[rang] = (debut, fin)

    durees = [fin - debut for debut, fin in filter(None, resultats)]
    if len(durees) < accords_voulus:
        return resultats
    duree_saison = statistics.median(durees)
    for rang, candidats in tous_candidats.items():
        trouve = resultats[rang]
        if trouve is not None and trouve[1] - trouve[0] >= duree_saison - ACCORD_MAX_S:
            continue
        # Les candidats partent une seconde trop tôt et finissent une seconde trop tard, comme plus haut :
        # la durée se compare marges déduites.
        entiers = [c for c in candidats if abs(c[1] - c[0] - MARGE_DEBUT_S - MARGE_FIN_S - duree_saison) <= ACCORD_MAX_S]
        if entiers:
            choisi = min(entiers, key=lambda c: abs(c[1] - c[0] - MARGE_DEBUT_S - MARGE_FIN_S - duree_saison))
            resultats[rang] = (choisi[0] + MARGE_DEBUT_S, choisi[1] - MARGE_FIN_S)
    return resultats