"""
Vidéo de démonstration de Mire, montage complet en 1920 x 1080 sur la musique « slap » de Lyria.

La musique part au premier zap ; tous les changements de plan tombent ensuite sur ses temps forts (fonction `temps`).
Entrées : <video_mire>/hd (captures de capturer.py en TAILLE=2560x1440 SALON=1, et telephone_1 / telephone_2), <video_mire>/sons, <demo>/plans et <demo>/titrees.
Python du système (Pillow, numpy, scipy) et ffmpeg, une minute environ.
Lancement : python outils/demo/film.py <dossier video_mire> <dossier demo des images>
"""

import functools
import math
import multiprocessing
import subprocess
import sys

import numpy as np
from accroches import CRETE, CYAN, DEMO, ECH, ENCRES, GRIS, IPS, JAUNE, NEIGE_S, NOIR, ROUGE, TRAIT, VERT, VIDEO, bip, coup, declic, extrait, fonte, lire, monter, souffle
from PIL import Image, ImageDraw
from scipy.io import wavfile

L, H = 1920, 1080
MARGE = 96
ZAP = 4.3                       # premier zap, départ de la musique
BATTEMENT = 60 / 114.1          # tempo mesuré du morceau
PREMIER = 0.348                 # premier battement, après la levée
ADRESSE = "icareetdedale.fr/mire"
PLANS = {1: "bergen", 3: "boreale", 5: "jardin", 11: "horn", 12: "pepin", 13: "phare"}
CADRES = {"jardin": (70, 40, 1274, 717), "noel": (72, 72, 1270, 680)}      # sans le bord de diapositive
TOUCHE_HAUT = (415, 712, 755, 924)                                         # la flèche haute, dans la capture du téléphone


def temps(battement: float) -> float:
    return ZAP + PREMIER + battement * BATTEMENT


def adoucir(part: float) -> float:
    """Départ vif, arrivée douce."""
    return 1 - (1 - min(1, max(0, part))) ** 3


# --- Éléments ---

@functools.cache
def grand_plan(cle: str) -> Image.Image:
    image = Image.open(DEMO / "plans" / f"{cle}.png").convert("RGB")
    if cle in CADRES:
        image = image.crop(CADRES[cle])
    return image.resize((round(L * 1.12), round(L * 1.12 * image.height / image.width)), Image.LANCZOS)


def plan(cle: str, t: float, recul: bool = False) -> Image.Image:
    """Le plan d'un film, avec un lent mouvement de caméra."""
    source = grand_plan(cle)
    large = L * (1.02 + 0.012 * t if recul else 1.11 - 0.02 * t)
    haut = min(source.height, large * H / L)
    x, y = (source.width - large) / 2, (source.height - haut) / 2
    return source.resize((L, H), Image.BICUBIC, box=(x, y, x + large, y + haut))


@functools.cache
def capture(nom: str) -> Image.Image:
    return Image.open(VIDEO / "hd" / f"{nom}.png").convert("RGB")


@functools.cache
def bandeau(numero: int) -> Image.Image:
    """Le vrai bandeau de chaîne de Mire, sans sa ligne d'aide."""
    return capture(f"chaine_{numero}").crop((128, 798, 992, 1024))


def chaine(numero: int, t: float) -> Image.Image:
    image = plan(PLANS[numero], t)
    image.paste(bandeau(numero), (MARGE, H - 226 - 84))
    return image


def neige(graine: int) -> Image.Image:
    grain = np.random.default_rng(graine).integers(20, 235, (H // 4, L // 4), dtype=np.uint8)
    return Image.fromarray(grain).resize((L, H), Image.NEAREST).convert("RGB")


def dire(image: Image.Image, texte: str, t: float, encre: str = JAUNE, haut: bool = True, taille: int = 68) -> Image.Image:
    """Le cartouche de Mire, qui s'ouvre depuis son filet de couleur."""
    dessin = ImageDraw.Draw(image)
    large = round(dessin.textlength(texte, font=fonte(taille))) + 136
    h = round(taille * 1.3 + 76)
    cartouche = Image.new("RGB", (large, h), NOIR)
    dessin = ImageDraw.Draw(cartouche)
    dessin.rectangle((0, 0, large - 1, h - 1), outline=TRAIT, width=2)
    dessin.rectangle((0, 0, 19, h), fill=encre)
    dessin.text((72, h / 2), texte, font=fonte(taille), fill=CRETE, anchor="lm")
    ouvert = round(20 + (large - 20) * adoucir(t / 0.24))
    image.paste(cartouche.crop((0, 0, ouvert, h)), (MARGE, 80 if haut else H - 80 - h))
    return image


@functools.cache
def mur() -> Image.Image:
    affiches = [Image.open(p).convert("RGB").resize((300, 450), Image.LANCZOS) for p in sorted((DEMO / "titrees").glob("*.jpg"))]
    toile = Image.new("RGB", (L, len(affiches) * 474), NOIR)
    for rang in range(len(affiches)):
        for colonne in range(6):
            toile.paste(affiches[(rang * 7 + colonne) % len(affiches)], (6 + colonne * 321, rang * 474))
    # La première hauteur d'écran est répétée au bout : la boucle ne montre jamais le vide.
    boucle = Image.new("RGB", (L, toile.height + H))
    boucle.paste(toile, (0, 0))
    boucle.paste(toile.crop((0, 0, L, H)), (0, toile.height))
    return Image.eval(boucle, lambda valeur: int(valeur * 0.72))


# --- Plans ---

def cherche(t):
    """Le mur d'affiches s'emballe pendant que l'heure tourne."""
    toile = mur()
    haut = int((780 * t + 630 * t * t) % (toile.height - H))
    image = toile.crop((0, haut, L, haut + H))
    minutes = 50 + int(min(t, 3.3) / 3.3 * 52)
    dessin = ImageDraw.Draw(image)
    dessin.rectangle((L - 495, 80, L - MARGE, 238), fill=NOIR, outline=TRAIT, width=2)
    dessin.text((L - 295, 159), f"{20 + minutes // 60}:{minutes % 60:02d}", font=fonte(87, 800), fill=CRETE, anchor="mm")
    return dire(image, "Vous avez 400 films.", t, JAUNE, haut=False, taille=75) if t < 1.6 else dire(image, "Et vous cherchez encore.", t - 1.6, ROUGE, haut=False, taille=75)


def arret(t):
    image = Image.new("RGB", (L, H), NOIR)
    ImageDraw.Draw(image).text((L / 2, H / 2), "Arrêtez de chercher.", font=fonte(94, 800), fill=CRETE, anchor="mm")
    return image


def souvenir(t):
    bascule = 4 * BATTEMENT
    return dire(chaine(5, t), "Cette vidéo a 31 ans.", t, VERT) if t < bascule else dire(chaine(5, t), "Ce soir, elle passe à la télé.", t - bascule, VERT)


def guide(t):
    """Le Guide entier, puis la caméra plonge sur la grille ; un volet noir porte la phrase sans cacher de chaîne."""
    part = min(1, max(0, (t - 0.45) / 1.5))
    part = part * part * (3 - 2 * part)
    large = 2560 - 660 * part
    x, y = 44 * part, 353 * part
    image = capture("guide").resize((L, H), Image.BICUBIC, box=(x, y, x + large, y + large * H / L))
    if part > 0:
        ImageDraw.Draw(image).rectangle((0, 0, L, 246 * part), fill=NOIR)
    return dire(image, "Mire transforme vos vidéos en chaînes de télé.", t - 1.4, CYAN, taille=54) if t > 1.4 else image


@functools.cache
def telephone(numero: int, appui: bool, large: int = 456) -> tuple[Image.Image, Image.Image]:
    """Le téléphone et son masque : la vraie page de Mire, sur `large` points, dans une coque sombre."""
    page = capture(f"telephone_{numero}").copy()
    if appui:
        zone = page.crop(TOUCHE_HAUT)
        page.paste(Image.eval(zone, lambda v: 255 - v), TOUCHE_HAUT[:2])
    haut = round(large * 935 / 456)
    page = page.resize((large, haut), Image.LANCZOS)
    coque = Image.new("RGB", (large + 32, haut + 32), "#050505")
    ImageDraw.Draw(coque).rounded_rectangle((0, 0, large + 31, haut + 31), 46, outline="#5a5a56", width=3)
    ecran = Image.new("L", page.size, 0)
    ImageDraw.Draw(ecran).rounded_rectangle((0, 0, large - 1, haut - 1), 32, fill=255)
    coque.paste(page, (16, 16), ecran)
    masque = Image.new("L", coque.size, 0)
    ImageDraw.Draw(masque).rounded_rectangle((0, 0, large + 31, haut + 31), 46, fill=255)
    return coque, masque


APPUI = 4 * BATTEMENT


def commande(t):
    """Une touche du téléphone, et la chaîne change sur la télé."""
    apres = t - APPUI
    if apres < 0:
        image = chaine(5, t + 4)
    else:
        image = neige(int(t * IPS)) if apres < NEIGE_S else chaine(11, apres)
    coque, masque = telephone(1 if apres < NEIGE_S else 2, -0.12 < apres < 0.16)
    x = round(L - 584 * adoucir(t / 0.5))
    image.paste(coque, (x, 58), masque)
    return dire(image, "Le téléphone fait télécommande.", t - 0.3, ENCRES[4], taille=46) if t > 0.3 else image


def rafale(cle, texte, encre):
    return lambda t: dire(plan(cle, t, recul=True), texte, t, encre, haut=False, taille=96)


def fin(t):
    """La mire plein écran remonte en liseré et découvre la marque."""
    image = Image.new("RGB", (L, H), NOIR)
    dessin = ImageDraw.Draw(image)
    bas = H - (H - 26) * adoucir((t - 0.5) / 0.55)
    dessin.text((L / 2, 330), "Mire", font=fonte(230, 800), fill=CRETE, anchor="mm")
    for rang, encre in enumerate(ENCRES):
        dessin.rectangle((L / 2 - 330 + rang * 660 / 7, 492, L / 2 - 330 + (rang + 1) * 660 / 7 - 1, 509), fill=encre)
    dessin.text((L / 2, 610), "Vos vidéos deviennent des chaînes de télé.", font=fonte(46, 600), fill=CRETE, anchor="mm")
    dessin.text((L / 2, 700), "Gratuit, pour Windows et Mac", font=fonte(44, 500, "SchibstedGrotesk"), fill=GRIS, anchor="mm")
    demi = dessin.textlength(ADRESSE, font=fonte(58, 700, "SchibstedGrotesk")) / 2 + 48
    dessin.rectangle((L / 2 - demi, 800, L / 2 + demi, 912), fill=CRETE)
    dessin.text((L / 2, 856), ADRESSE, font=fonte(58, 700, "SchibstedGrotesk"), fill=NOIR, anchor="mm")
    for rang, encre in enumerate(ENCRES):
        dessin.rectangle((rang * L / 7, 0, (rang + 1) * L / 7, bas), fill=encre)
    return image


# --- Montage : (instant, plan, neige avant le plan) ---

COUPES = [
    (0, cherche, False),
    (3.4, arret, False),
    (ZAP, lambda t: dire(chaine(1, t), "Zappez.", t - NEIGE_S, JAUNE, taille=96) if t > NEIGE_S else chaine(1, t), True),
    (temps(3), lambda t: dire(chaine(3, t), "Un épisode a déjà commencé.", t - NEIGE_S, CYAN), True),
    (temps(7), lambda t: dire(chaine(12, t), "Un dessin animé aussi.", t - NEIGE_S, JAUNE), True),
    (temps(11), lambda t: chaine(13, t), True),
    (temps(15), souvenir, True),
    (temps(23), guide, False),
    (temps(31), commande, False),
    (temps(39), rafale("orbite", "Vos films.", JAUNE), True),
    (temps(41), rafale("quais", "Vos séries.", CYAN), True),
    (temps(43), rafale("noel", "Vos souvenirs.", VERT), True),
    (temps(45), fin, False),
]
DUREE = ZAP + 28.9


def image_a(numero: int) -> bytes:
    t = numero / IPS
    debut, dessiner, coupure = [c for c in COUPES if c[0] <= t + 1e-6][-1]
    return (neige(numero) if coupure and t - debut < NEIGE_S else dessiner(t - debut)).tobytes()


def bande_son() -> np.ndarray:
    musique = lire("lyria_slap")
    musique = musique[int(np.argmax(np.abs(musique).max(1) > 0.08)) - int(0.085 * ECH):]       # la levée est à 85 ms, comme à la mesure du tempo
    # La musique s'efface sous le souvenir de famille, pour laisser entendre le jardin.
    instants = np.arange(len(musique)) / ECH + ZAP
    musique = musique * np.interp(instants, [temps(15) - 0.05, temps(15) + 0.25, temps(22), temps(23)], [1, 0.62, 0.62, 1])[:, None]
    jardin = lire("jardin")
    jardin = np.concatenate([extrait(jardin, 2.0, 2.2, 0.15), extrait(jardin, 8.0, 1.9, 0.1)])
    sons, t, rang = [(ZAP, musique, 0.72), (ZAP, coup(), 0.5), (3.4, coup(), 0.7), (temps(15), jardin, 0.5)], 0.1, 0
    while t < 3.35:                 # l'horloge s'affole
        sons.append((t, declic(rang % 2 == 0), 0.35))
        t, rang = t + max(0.07, 0.42 - 0.11 * t), rang + 1
    sons += [(debut, souffle(), 0.4) for debut, _, coupure in COUPES if coupure]
    sons += [(temps(23) + k * BATTEMENT, declic(), 0.22) for k in range(1, 7)]                   # une chaîne du Guide par temps
    sons += [(temps(35) - 0.1, declic(True), 0.6), (temps(35), souffle(), 0.4), (temps(45), bip(0.45), 0.2)]
    return monter(DUREE, sons)


def main(nom: str = "MIRE_demo") -> int:
    """Rend COUPES dans <video_mire>/<nom>.mp4, à la taille L x H (film_vertical.py change les trois)."""
    son, sortie = VIDEO / f"{nom}.wav", VIDEO / f"{nom}.mp4"
    wavfile.write(son, ECH, (bande_son() * 32767).astype(np.int16))
    # Deux passes de niveau : la mesure d'abord, puis un gain constant, sinon le traitement fait « pomper » la musique.
    mesure = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(son), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8").stderr
    niveau = float(mesure.rsplit("I:", 1)[1].split()[0])
    gain = f"volume={-15 - niveau:.2f}dB,aresample=192000,alimiter=limit=0.75:level=false,aresample=48000"
    encodeur = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L}x{H}", "-r", str(IPS), "-i", "-", "-i", str(son), "-af", gain,
                                 "-c:v", "libx264", "-crf", "20", "-maxrate", "14M", "-bufsize", "20M", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", str(sortie)],
                                stdin=subprocess.PIPE)
    with multiprocessing.Pool(min(8, multiprocessing.cpu_count() - 2)) as ouvriers:
        # Par deux : huit images brutes d'un coup font 50 Mo par message, et le rendu se fige quand la mémoire manque.
        for image in ouvriers.imap(image_a, range(math.floor(DUREE * IPS)), chunksize=2):
            encodeur.stdin.write(image)
    encodeur.stdin.close()
    if encodeur.wait() == 0:
        son.unlink()
    print(f"{DUREE:.1f} s, {sortie.stat().st_size / 1e6:.1f} Mo, coupes", [round(c[0], 2) for c in COUPES])
    return encodeur.returncode


if __name__ == "__main__":
    sys.exit(main())
