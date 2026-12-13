"""
Prototype : trouver le générique commun à plusieurs épisodes par leur son, avec mpv seul.

1. mpv lit le début de chaque épisode sans image ni attente et écrit, au lieu du son, l'enveloppe de
   huit bandes de fréquences (un canal par bande) dans un petit fichier WAV.
2. Chaque dixième de seconde devient 7 bits (comparaison de bandes voisines, d'un instant au suivant).
3. Deux épisodes sont comparés à tous les décalages ; au meilleur, on cherche le passage où les bits
   coïncident : c'est le son commun, donc le générique.

Arguments : dossier de travail, puis les épisodes. N'écrit que dans le dossier de travail.
"""

import os
import sys
import time
import wave
from array import array
from pathlib import Path

RACINE_MIRE = Path(__file__).resolve().parents[2]
os.environ["PATH"] = str(RACINE_MIRE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

import mpv  # noqa: E402

DUREE_ANALYSEE_S = 600          # le générique de début est cherché dans les dix premières minutes
CADENCE_SORTIE_HZ = 1000        # cadence de l'enveloppe écrite par mpv
TRAMES_PAR_S = 10               # une empreinte par dixième de seconde
# Bandes de fréquences (Hz) : là où vivent la voix et la musique, espacées comme l'oreille les entend.
BANDES = [(200, 300), (300, 450), (450, 650), (650, 950), (950, 1400), (1400, 2000), (2000, 2800), (2800, 3700)]
BITS = len(BANDES) - 1

FENETRE_S = 4                   # la ressemblance est jugée sur quatre secondes glissantes
SEUIL_RESSEMBLANCE = 0.75       # part de bits identiques : 0,5 au hasard, près de 1 pour le même son
TROU_MAX_S = 3                  # un passage commun peut contenir un bref désaccord (bruitage, coupe)
DUREE_MIN_S = 15


def filtre() -> str:
    """Le graphe de filtres : une bande par canal, redressée, puis ramenée à une cadence très basse."""
    noms = [f"b{rang}" for rang in range(len(BANDES))]
    graphe = "aformat=channel_layouts=mono,aresample=8000,asplit=" + str(len(BANDES)) + "".join(f"[{nom}]" for nom in noms) + ";"
    for nom, (bas, haut) in zip(noms, BANDES):
        graphe += f"[{nom}]highpass=f={bas},lowpass=f={haut},aeval=abs(val(0))[e{nom}];"
    graphe += "".join(f"[e{nom}]" for nom in noms) + f"amerge=inputs={len(BANDES)},aresample={CADENCE_SORTIE_HZ}"
    return f"lavfi=[{graphe}]"


def extraire(episode: str, sortie: Path) -> None:
    """Fait écrire par mpv l'enveloppe des bandes du début de l'épisode."""
    lecteur = mpv.MPV(vid="no", sid="no", ao="pcm", ao_pcm_file=str(sortie), af=filtre(), audio_channels="7.1",
                      end=str(DUREE_ANALYSEE_S), ytdl=False, audio_file_auto="no", sub_auto="no")
    try:
        lecteur.play(episode)
        lecteur.wait_for_playback()
    finally:
        lecteur.terminate()


def empreinte(fichier: Path) -> bytes:
    """Un octet par dixième de seconde : 7 bits tirés des écarts entre bandes voisines."""
    with wave.open(str(fichier), "rb") as son:
        canaux, cadence, largeur = son.getnchannels(), son.getframerate(), son.getsampwidth()
        echantillons = array({2: "h", 4: "i"}[largeur], son.readframes(son.getnframes()))
    par_trame = cadence // TRAMES_PAR_S
    energies = []
    for debut in range(0, len(echantillons) // canaux - par_trame, par_trame):
        bloc = echantillons[debut * canaux:(debut + par_trame) * canaux]
        energies.append([sum(abs(v) for v in bloc[canal::canaux]) for canal in range(canaux)])
    octets = bytearray()
    for avant, ici in zip(energies, energies[1:]):
        octet = 0
        for bande in range(BITS):
            if (ici[bande] - ici[bande + 1]) - (avant[bande] - avant[bande + 1]) > 0:
                octet |= 1 << bande
        octets.append(octet)
    return bytes(octets)


def meilleur_decalage(a: bytes, b: bytes) -> tuple[int, float]:
    """Le décalage (en trames, b par rapport à a) où les deux empreintes se ressemblent le plus."""
    entier_a, entier_b = int.from_bytes(a, "little"), int.from_bytes(b, "little")
    meilleur, score = 0, 0.0
    minimum = DUREE_MIN_S * TRAMES_PAR_S
    for decalage in range(-(len(b) - minimum), len(a) - minimum):
        # decalage > 0 : la trame i de b est comparée à la trame i + decalage de a.
        x, y = (entier_a >> (8 * decalage), entier_b) if decalage >= 0 else (entier_a, entier_b >> (-8 * decalage))
        commun = min(len(a) - max(decalage, 0), len(b) - max(-decalage, 0))
        differents = ((x ^ y) & ((1 << (8 * commun)) - 1)).bit_count()
        # On compte les bits identiques au-delà du hasard : un long recouvrement médiocre ne doit pas gagner.
        gain = commun * BITS / 2 - differents
        if gain > score:
            meilleur, score = decalage, gain
    return meilleur, score


def passage_commun(a: bytes, b: bytes, decalage: int) -> tuple[float, float, float, float] | None:
    """À ce décalage, le plus long passage où le son coïncide : (début dans a, fin dans a, début dans b, fin dans b), en secondes."""
    depart_a, depart_b = max(decalage, 0), max(-decalage, 0)
    commun = min(len(a) - depart_a, len(b) - depart_b)
    pareils = [BITS - (a[depart_a + i] ^ b[depart_b + i]).bit_count() for i in range(commun)]
    fenetre = FENETRE_S * TRAMES_PAR_S
    semblables, somme = [], sum(pareils[:fenetre])
    for i in range(commun - fenetre):
        semblables.append(somme / (fenetre * BITS) >= SEUIL_RESSEMBLANCE)
        somme += pareils[i + fenetre] - pareils[i]
    meilleur, debut, dernier = None, None, None
    for i, semblable in enumerate(semblables + [False] * (TROU_MAX_S * TRAMES_PAR_S + 1)):
        if semblable:
            debut = i if debut is None else debut
            dernier = i
        elif debut is not None and i - dernier > TROU_MAX_S * TRAMES_PAR_S:
            if meilleur is None or dernier - debut > meilleur[1] - meilleur[0]:
                meilleur = (debut, dernier + fenetre)
            debut = None
    if meilleur is None or meilleur[1] - meilleur[0] < DUREE_MIN_S * TRAMES_PAR_S:
        return None
    return tuple((depart + trame) / TRAMES_PAR_S for depart in (depart_a, depart_b) for trame in meilleur)


def dire(secondes: float) -> str:
    return f"{int(secondes // 60)}:{secondes % 60:04.1f}"


def main() -> int:
    travail = Path(sys.argv[1])
    travail.mkdir(parents=True, exist_ok=True)
    empreintes = []
    for rang, episode in enumerate(sys.argv[2:]):
        sortie = travail / f"enveloppe_{rang}.wav"
        debut = time.time()
        extraire(episode, sortie)
        extrait = time.time() - debut
        debut = time.time()
        empreintes.append(empreinte(sortie))
        print(f"épisode {rang + 1} : extraction {extrait:.1f} s, empreinte {time.time() - debut:.1f} s, {sortie.stat().st_size // 1024} ko, {len(empreintes[-1])} trames")
    for i in range(len(empreintes)):
        for j in range(i + 1, len(empreintes)):
            debut = time.time()
            decalage, score = meilleur_decalage(empreintes[i], empreintes[j])
            passage = passage_commun(empreintes[i], empreintes[j], decalage)
            duree = time.time() - debut
            print(f"   décalage {decalage / TRAMES_PAR_S:+.1f} s, gain {score:.0f} bits")
            if passage is None:
                print(f"épisodes {i + 1} et {j + 1} : rien de commun (comparaison {duree:.1f} s)")
            else:
                print(f"épisodes {i + 1} et {j + 1} : {dire(passage[0])} à {dire(passage[1])} dans le {i + 1}, {dire(passage[2])} à {dire(passage[3])} dans le {j + 1} (comparaison {duree:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
