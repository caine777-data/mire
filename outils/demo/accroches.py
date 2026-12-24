"""
Trois accroches animées pour la vidéo de démonstration de Mire : image, sons de télé et musique, calés sur les temps.

Chaque accroche est une fonction « image à l'instant t » et une liste de sons. Le premier zap tombe sur un premier temps de la
musique, les suivants sur les temps d'après. Python du système (Pillow, numpy, scipy) et ffmpeg.
Lancement : python outils/demo/accroches.py <dossier video_mire> <dossier demo des images> <a|b|c> [musique bpm]
Avec une musique (nom du fichier de sons/, sans .flac) et son tempo mesuré, l'accroche A est montée sur elle.
"""

import functools
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, stft

VIDEO, DEMO = Path(sys.argv[1]), Path(sys.argv[2])
LETTRE = sys.argv[3] if len(sys.argv) > 3 else "a"         # film.py reprend ce module sans choisir d'accroche
MUSIQUE, TEMPO = (sys.argv[4], float(sys.argv[5])) if len(sys.argv) > 5 else ("musique_generique", 118)
RACINE = Path(__file__).resolve().parents[2]
POLICES = RACINE / "appli" / "mire" / "polices"
L, H, IPS, ECH = 1280, 720, 30, 44100
NOIR, CRETE, GRIS, TRAIT = "#0c0c0c", "#f6f6f0", "#a2a29b", "#2e2e2e"
ENCRES = ["#bdbdb6", "#e4cf1c", "#1cc4d2", "#33c04d", "#d443bd", "#e6432e", "#3a5be0"]
JAUNE, CYAN, VERT, ROUGE = ENCRES[1], ENCRES[2], ENCRES[3], ENCRES[5]
NEIGE_S = 0.13              # quatre images de neige : assez pour la reconnaître, trop court pour gêner
FREQUENCE_MIRE = 1000       # le bip des mires de télévision
PLANS = {1: "bergen", 3: "boreale", 5: "jardin", 12: "pepin", 13: "phare"}


# --- Image ---

@functools.cache
def fonte(taille: int, graisse: int = 700, nom: str = "Unbounded") -> ImageFont.FreeTypeFont:
    police = ImageFont.truetype(str(POLICES / f"{nom}.ttf"), taille)
    police.set_variation_by_axes([graisse])
    return police


@functools.cache
def grand_plan(cle: str) -> Image.Image:
    """Le plan d'un film, plus grand que l'écran pour laisser de la marge au mouvement."""
    image = Image.open(DEMO / "plans" / f"{cle}.png").convert("RGB")
    if cle == "jardin":         # sans le bord de diapositive
        image = image.crop((70, 40, 1274, 717))
    return image.resize((round(L * 1.3), round(L * 1.3 * image.height / image.width)), Image.LANCZOS)


@functools.cache
def bandeau(numero: int) -> Image.Image:
    """Le bandeau de chaîne, pris dans la vraie capture de Mire (sans sa ligne d'aide, inutile ici)."""
    return Image.open(VIDEO / "images" / f"chaine_{numero}.jpg").convert("RGB").crop((79, 500, 645, 654))


def chaine(numero: int, t: float) -> Image.Image:
    plan = grand_plan(PLANS[numero])
    zoom = 1.24 - 0.035 * t         # la caméra avance : le cadre se resserre
    l, h = L * zoom, H * zoom
    x, y = (plan.width - l) / 2, (plan.height - h) / 2
    image = plan.resize((L, H), Image.BILINEAR, box=(x, max(0, y), x + l, min(plan.height, y + h)))
    image.paste(bandeau(numero), (64, H - 154 - 52))
    return image


def neige(graine: int) -> Image.Image:
    hasard = np.random.default_rng(graine)
    grain = hasard.integers(20, 235, (H // 3, L // 3), dtype=np.uint8)
    return Image.fromarray(grain).resize((L, H), Image.NEAREST).convert("RGB")


def barres() -> Image.Image:
    image = Image.new("RGB", (L, H))
    dessin = ImageDraw.Draw(image)
    for rang, encre in enumerate(ENCRES):
        dessin.rectangle((rang * L / 7, 0, (rang + 1) * L / 7, H), fill=encre)
    return image


def dire(image: Image.Image, texte: str, encre: str = JAUNE, haut: bool = False, taille: int = 44) -> Image.Image:
    """Le cartouche de Mire : aplat noir, filet d'encre à gauche."""
    dessin = ImageDraw.Draw(image)
    lignes = texte.split("\n")
    large = max(dessin.textlength(ligne, font=fonte(taille)) for ligne in lignes)
    x, h = 64, round(taille * 1.3 * len(lignes) + 48)
    y = 52 if haut else H - 52 - h
    dessin.rectangle((x, y, x + 14 + 34 + large + 38, y + h), fill=NOIR, outline=TRAIT)
    dessin.rectangle((x, y, x + 13, y + h), fill=encre)
    for rang, ligne in enumerate(lignes):
        dessin.text((x + 48, y + 22 + rang * taille * 1.3), ligne, font=fonte(taille), fill=CRETE)
    return image


def plein(texte: str, taille: int, fond: Image.Image) -> Image.Image:
    dessin = ImageDraw.Draw(fond)
    large = dessin.textlength(texte, font=fonte(taille, 800))
    dessin.rectangle((0, H / 2 - taille * 0.95, L, H / 2 + taille * 0.95), fill=NOIR)
    dessin.text(((L - large) / 2, H / 2), texte, font=fonte(taille, 800), fill=CRETE, anchor="lm")
    return fond


@functools.cache
def mur() -> Image.Image:
    """Le mur d'affiches de l'accroche A : les titres de la bibliothèque de démonstration, en boucle."""
    affiches = [Image.open(p).convert("RGB").resize((200, 300), Image.LANCZOS) for p in sorted((DEMO / "titrees").glob("*.jpg"))]
    rangees = len(affiches)
    toile = Image.new("RGB", (L, rangees * 316), NOIR)
    for r in range(rangees):
        for c in range(6):
            toile.paste(affiches[(r * 6 + c + r) % len(affiches)], (4 + c * 214, r * 316))
    return Image.eval(toile, lambda v: int(v * 0.72))


# --- Son ---

def lire(nom: str) -> np.ndarray:
    brut = subprocess.run(["ffmpeg", "-v", "error", "-i", str(next((VIDEO / "sons").glob(f"{nom}.*"))), "-ac", "2", "-ar", str(ECH), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    son = np.frombuffer(brut, np.float32).reshape(-1, 2).copy()
    return son / np.abs(son).max()


def premier_temps(son: np.ndarray, bpm: float) -> float:
    """L'instant d'un premier temps, passé les deux premières mesures : là où attaques et graves s'additionnent le mieux."""
    if MUSIQUE.startswith("lyria"):         # composée pour la vidéo : elle part sur son premier temps, au tout début
        return int(np.argmax(np.abs(son).max(1) > 0.08)) / ECH
    f, t, z = stft(son.mean(1), ECH, nperseg=1024, noverlap=1024 - 441)
    force = np.maximum(0, np.diff(np.log1p(50 * np.abs(z[f < 6000])), axis=1)).sum(0) + 6 * np.maximum(0, np.diff(np.log1p(50 * np.abs(z[f < 160])), axis=1)).sum(0)
    mesure = 4 * 60 / bpm * 100
    phases = np.arange(0, mesure, 1)
    notes = [np.mean([force[int(p + k * mesure)] for k in range(int((len(force) - p - 1) // mesure))]) for p in phases]
    return (phases[int(np.argmax(notes))] + 2 * mesure) / 100


def bip(duree: float, frequence: float = FREQUENCE_MIRE) -> np.ndarray:
    t = np.arange(int(duree * ECH)) / ECH
    enveloppe = np.minimum(1, np.minimum(t, duree - t) / 0.006)
    return np.repeat((np.sin(2 * np.pi * frequence * t) * enveloppe)[:, None], 2, 1)


def souffle(duree: float = 0.2) -> np.ndarray:
    n = int(duree * ECH)
    bruit = sosfilt(butter(2, (700, 9000), "band", fs=ECH, output="sos"), np.random.default_rng(3).standard_normal((n, 2)), axis=0)
    t = np.arange(n) / n
    return bruit / np.abs(bruit).max() * (np.minimum(1, t / 0.03) * np.clip((1 - t) / 0.35, 0, 1))[:, None]


def declic(grave: bool = False) -> np.ndarray:
    t = np.arange(int(0.05 * ECH)) / ECH
    return np.repeat((np.sin(2 * np.pi * (900 if grave else 1900) * t) * np.exp(-t * 130))[:, None], 2, 1)


def coup() -> np.ndarray:
    """Le choc grave qui accompagne l'allumage de l'écran."""
    t = np.arange(int(0.7 * ECH)) / ECH
    return np.repeat((np.sin(2 * np.pi * (48 * t + 9 * (1 - np.exp(-t * 18)))) * np.exp(-t * 6))[:, None], 2, 1)


def monter(duree: float, sons: list[tuple[float, np.ndarray, float]]) -> np.ndarray:
    """Additionne les sons (instant, son, volume) ; la limite douce évite toute saturation."""
    piste = np.zeros((int(duree * ECH), 2))
    for quand, son, volume in sons:
        debut = int(quand * ECH)
        bout = min(len(piste), debut + len(son))
        piste[debut:bout] += son[:bout - debut] * volume
    fin = int(0.25 * ECH)
    piste[-fin:] *= np.linspace(1, 0, fin)[:, None]
    return np.tanh(piste * 1.1) * 0.86


def extrait(son: np.ndarray, debut: float, duree: float, entree: float = 0.01) -> np.ndarray:
    bout = son[int(debut * ECH):int((debut + duree) * ECH)].copy()
    n = max(1, int(entree * ECH))
    bout[:n] *= np.linspace(0, 1, n)[:, None]
    return bout


def enchainer(t: float, coupes: list[tuple[float, object]]) -> Image.Image:
    """L'image du plan en cours, ou la neige dans l'instant qui suit chaque zap."""
    debut, plan = [c for c in coupes if c[0] <= t][-1]
    return neige(int(t * IPS)) if debut > 0 and t - debut < NEIGE_S else plan(t - debut)


# --- Les trois accroches ---

def accroche_a():
    """« Vous cherchez encore » : le temps perdu à choisir."""
    musique, bpm = lire(MUSIQUE), TEMPO
    temps = 60 / bpm
    zap = 4.3

    def defile(t):
        rang = 520 * t + 420 * t * t
        toile = mur()
        haut = rang % (toile.height - H)
        image = toile.crop((0, int(haut), L, int(haut) + H))
        minutes = 50 + int(min(t, 3.3) / 3.3 * 52)
        horloge = f"{20 + minutes // 60}:{minutes % 60:02d}"
        dessin = ImageDraw.Draw(image)
        dessin.rectangle((L - 330, 52, L - 64, 158), fill=NOIR, outline=TRAIT)
        dessin.text((L - 197, 105), horloge, font=fonte(58, 800), fill=CRETE, anchor="mm")
        return dire(image, "Vous avez 400 films." if t < 1.6 else "Et vous cherchez encore.", ROUGE if t >= 1.6 else JAUNE, taille=50)

    coupes = [(0, defile), (3.4, lambda t: plein("Arrêtez de chercher.", 62, Image.new("RGB", (L, H), NOIR))), (zap, lambda t: dire(chaine(1, t), "Zappez.", haut=True, taille=60)),
              (zap + 4 * temps, lambda t: chaine(3, t)), (zap + 6 * temps, lambda t: chaine(12, t)), (zap + 8 * temps, lambda t: chaine(13, t))]
    instants, t = [], 0.1
    while t < 3.35:                 # l'horloge s'affole
        instants.append(t)
        t += max(0.07, 0.42 - 0.11 * t)
    sons = [(i, declic(k % 2 == 0), 0.35) for k, i in enumerate(instants)] + [(3.4, coup(), 0.7)]
    sons += [(zap, extrait(musique, premier_temps(musique, bpm), 8), 0.72), (zap, coup(), 0.5)] + [(c[0], souffle(), 0.45) for c in coupes[2:]]
    return coupes, zap + 12 * temps, sons


def accroche_b():
    """« Cette vidéo a 31 ans » : le souvenir oublié qui passe à la télé."""
    musique, bpm = lire("musique_chic"), 122
    temps = 60 / bpm
    zap = 4.4

    def fichier(t):
        image = Image.new("RGB", (L, H), NOIR)
        dessin = ImageDraw.Draw(image)
        police = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", 34)
        nom = "VID_19950716.mp4"
        lettres = min(len(nom), int(t / 0.05))
        curseur = "_" if int(t * 3) % 2 == 0 else " "
        dessin.text((64, 250), nom[:lettres] + curseur, font=police, fill=GRIS)
        if t > 1.0:
            dessin.text((64, 330), "Cette vidéo a 31 ans.", font=fonte(54), fill=CRETE)
        if t > 2.5:
            dessin.text((64, 410), "Personne ne l'a revue.", font=fonte(54), fill=CRETE)
        return image

    coupes = [(0, fichier), (zap, lambda t: dire(chaine(5, t), "Ce soir, elle passe à la télé.", VERT, haut=True, taille=46)), (zap + 8 * temps, lambda t: chaine(1, t)), (zap + 10 * temps, lambda t: chaine(12, t))]
    sons = [(0.05 * k, declic(), 0.16) for k in range(1, 17)] + [(1.0, declic(True), 0.4), (2.5, declic(True), 0.4)]
    sons += [(zap, extrait(musique, premier_temps(musique, bpm), 8), 0.62), (zap, extrait(lire("jardin"), 2.0, 4), 0.35), (zap, coup(), 0.5)] + [(c[0], souffle(), 0.45) for c in coupes[1:]]
    return coupes, zap + 14 * temps, sons


def accroche_c():
    """« À l'antenne » : le décompte, puis cinq chaînes en rafale."""
    musique, bpm = lire("musique_electro"), 120
    temps = 60 / bpm
    zap = 6 * temps

    def decompte(chiffre, mot):
        def dessiner(t):
            image = Image.new("RGB", (L, H), "#1f1f1f")
            dessin = ImageDraw.Draw(image)
            part = t / (2 * temps)
            dessin.pieslice((L / 2 - 900, H / 2 - 900, L / 2 + 900, H / 2 + 900), -90, -90 + 360 * part, fill="#3a3a38")
            for rayon in (300, 270):
                dessin.ellipse((L / 2 - rayon, H / 2 - rayon, L / 2 + rayon, H / 2 + rayon), outline=CRETE, width=4)
            dessin.line((0, H / 2, L, H / 2), fill=GRIS, width=2)
            dessin.line((L / 2, 0, L / 2, H), fill=GRIS, width=2)
            dessin.text((L / 2, H / 2), str(chiffre), font=fonte(300, 800), fill=CRETE, anchor="mm")
            return dire(image, mot, ENCRES[(chiffre * 2) % 7], taille=46)
        return dessiner

    coupes = [(0, decompte(3, "Votre disque dur")), (2 * temps, decompte(2, "passe à l'antenne")), (4 * temps, decompte(1, "dans une seconde."))]
    rafale = [(1, 2), (3, 2), (12, 1), (13, 1), (5, 6)]
    quand = zap
    for numero, longueur in rafale:
        texte = "Zappez dans vos films." if numero == 1 else "Et dans vos souvenirs." if numero == 5 else ""
        coupes.append((quand, lambda t, n=numero, m=texte: dire(chaine(n, t), m, VERT if n == 5 else JAUNE, haut=True, taille=46) if m else chaine(n, t)))
        quand += longueur * temps
    sons = [(2 * k * temps, bip(0.12), 0.32) for k in range(3)]
    sons += [(zap, extrait(musique, premier_temps(musique, bpm), 9), 0.7), (zap, coup(), 0.5)] + [(c[0], souffle(), 0.4) for c in coupes[3:]]
    return coupes, quand, sons


def main() -> int:
    coupes, duree, sons = {"a": accroche_a, "b": accroche_b, "c": accroche_c}[LETTRE]()
    nom = f"accroche_{LETTRE}" + (f"_{MUSIQUE}" if len(sys.argv) > 5 else "")
    son = VIDEO / f"{nom}.wav"
    wavfile.write(son, ECH, (monter(duree, sons) * 32767).astype(np.int16))
    sortie = VIDEO / f"{nom}.mp4"
    encodeur = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L}x{H}", "-r", str(IPS), "-i", "-", "-i", str(son), "-af", "loudnorm=I=-15:TP=-2.5:LRA=11",
                                 "-ar", "48000", "-c:v", "libx264", "-crf", "19", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(sortie)],
                                stdin=subprocess.PIPE)
    for k in range(math.floor(duree * IPS)):
        encodeur.stdin.write(enchainer(k / IPS, coupes).tobytes())
    encodeur.stdin.close()
    son.unlink() if encodeur.wait() == 0 else None
    print(LETTRE, f"{duree:.1f} s", "zaps", [round(c[0], 2) for c in coupes], sortie.stat().st_size // 1024, "Ko")
    return encodeur.returncode


if __name__ == "__main__":
    sys.exit(main())
