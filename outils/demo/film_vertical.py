"""
Vidéo de démonstration de Mire en 1080 x 1920, pour Instagram et TikTok.

Même durée, même son et mêmes coupes que le 16/9 : seuls les plans sont redessinés, puis donnés à film.py, qui rend et mixe.
Cadrage choisi par Cédric (2026-12-24) : films en plein écran, le bandeau de chaîne sous la phrase pour laisser voir les visages.
Entrées : celles de film.py, et <video_mire>/hd_vertical (capturer.py en TAILLE=3840x2160 SALON=1 : guide et chaine_*).
Lancement : python outils/demo/film_vertical.py <dossier video_mire> <dossier demo des images>
"""

import functools
import sys

import film
from accroches import (
    CRETE,
    CYAN,
    DEMO,
    ENCRES,
    GRIS,
    IPS,
    JAUNE,
    NEIGE_S,
    NOIR,
    ROUGE,
    TRAIT,
    VERT,
    VIDEO,
    fonte,
)
from film import APPUI, BATTEMENT, adoucir
from PIL import Image, ImageDraw

L, H = 1080, 1920
# L'interface d'Instagram et de TikTok couvre le haut, le bas et, plus bas que 850, le bord droit : rien à lire hors de ce cadre.
GAUCHE, HAUT, DROITE, BAS = 60, 230, 1020, 1150
SOUS_DEUX_LIGNES, SOUS_UNE_LIGNE = 515, 456        # place du bandeau de chaîne, selon la phrase posée au-dessus
OUVERT = 1.0                                       # instant où un cartouche a fini de s'ouvrir
TELE_H, TELEPHONE_Y = 1010, 905                    # la télé en haut, le téléphone qui mord sur elle
# Où regarde la caméra (part de la largeur du plan), au départ et à l'arrivée : un écran vertical ne montre qu'un tiers du film.
REGARD = {"bergen": (0.52, 0.60), "boreale": (0.50, 0.58), "pepin": (0.50, 0.50), "phare": (0.52, 0.55), "jardin": (0.33, 0.62), "horn": (0.30, 0.42),
          "orbite": (0.55, 0.60), "quais": (0.46, 0.46), "noel": (0.55, 0.50)}
GUIDE_ENTIER, GUIDE_GRILLE = (0, 0, 3840, 2160), (84, 692, 1330, 920)          # x, y, largeur, hauteur : sept chaînes et leur programme en cours


# --- Éléments ---

@functools.cache
def source(cle: str) -> Image.Image:
    image = Image.open(DEMO / "plans" / f"{cle}.png").convert("RGB")
    return image.crop(film.CADRES[cle]) if cle in film.CADRES else image


def plan(cle: str, t: float, duree: float = 2.1, taille: tuple[int, int] = (L, H), champ: float = 1) -> Image.Image:
    """Le plan d'un film, rogné à la taille voulue ; la caméra glisse et avance pendant `duree`.

    `champ` ne garde que cette part de la hauteur, prise en haut : les visages descendent alors dans le cadre.
    """
    image, (depart, arrivee) = source(cle), REGARD[cle]
    part = min(1, t / duree)
    haut = image.height * champ * (0.98 - 0.03 * part)
    large = haut * taille[0] / taille[1]
    x = min(max(0, image.width * (depart + (arrivee - depart) * part) - large / 2), image.width - large)
    y = (image.height * champ - haut) / 2
    return image.resize(taille, Image.BICUBIC, box=(x, y, x + large, y + haut))


@functools.cache
def capture(nom: str) -> Image.Image:
    return Image.open(VIDEO / "hd_vertical" / f"{nom}.png").convert("RGB")


@functools.cache
def bandeau(numero: int, large: int = 760) -> Image.Image:
    """Le vrai bandeau de Mire, resserré sur ses trois premières lignes pour rester lisible sur un téléphone."""
    vue = capture(f"chaine_{numero}").crop((192, 1408, 892, 1608))
    encre = vue.getpixel((5, 60))
    vue = vue.resize((large, round(large * vue.height / vue.width)), Image.LANCZOS)
    aere = Image.new("RGB", (large, vue.height + 18), vue.getpixel((40, 6)))        # la coupe rase la dernière ligne
    aere.paste(vue, (0, 0))
    dessin = ImageDraw.Draw(aere)
    dessin.rectangle((0, 0, large - 1, aere.height - 1), outline=TRAIT, width=2)
    dessin.rectangle((0, 0, 17, aere.height), fill=encre)
    return aere


def chaine(numero: int, t: float, y: int = SOUS_DEUX_LIGNES, duree: float = 2.1) -> Image.Image:
    image = plan(film.PLANS[numero], t, duree)
    image.paste(bandeau(numero), (GAUCHE, y))
    return image


@functools.cache
def cartouche(texte: str, encre: str, taille: int) -> Image.Image:
    """Le cartouche de Mire sur une ou deux lignes, réduit s'il le faut pour tenir dans le cadre lisible."""
    lignes, dessin = texte.split("\n"), ImageDraw.Draw(Image.new("RGB", (1, 1)))
    while (large := round(max(dessin.textlength(ligne, font=fonte(taille)) for ligne in lignes)) + 100) > DROITE - GAUCHE:
        taille -= 2
    pas = round(taille * 1.22)
    image = Image.new("RGB", (large, pas * len(lignes) + 60), NOIR)
    dessin = ImageDraw.Draw(image)
    dessin.rectangle((0, 0, large - 1, image.height - 1), outline=TRAIT, width=2)
    dessin.rectangle((0, 0, 19, image.height), fill=encre)
    for rang, ligne in enumerate(lignes):
        dessin.text((56, 30 + pas * (rang + 0.5)), ligne, font=fonte(taille), fill=CRETE, anchor="lm")
    return image


def dire(image: Image.Image, texte: str, t: float, encre: str = JAUNE, y: int = HAUT, taille: int = 84) -> Image.Image:
    """Pose le cartouche, qui s'ouvre depuis son filet de couleur ; rien avant l'instant 0."""
    if t >= 0:
        boite = cartouche(texte, encre, taille)
        image.paste(boite.crop((0, 0, round(20 + (boite.width - 20) * adoucir(t / 0.24)), boite.height)), (GAUCHE, y))
    return image


@functools.cache
def mur() -> Image.Image:
    affiches = [Image.open(p).convert("RGB").resize((344, 516), Image.LANCZOS) for p in sorted((DEMO / "titrees").glob("*.jpg"))]
    toile = Image.new("RGB", (L, len(affiches) * 540 + H), NOIR)
    # Un écran de plus que le tour complet : la boucle ne montre jamais le vide.
    for rang in range(len(affiches) + H // 540 + 1):
        for colonne in range(3):
            toile.paste(affiches[(rang * 7 + colonne * 5) % len(affiches)], (6 + colonne * 362, rang * 540))
    return Image.eval(toile, lambda valeur: int(valeur * 0.72))


# --- Plans ---

def cherche(t):
    """Le mur d'affiches s'emballe pendant que l'heure tourne. La phrase est là dès la première image : c'est elle qui arrête le pouce."""
    haut = int(780 * t + 630 * t * t) % (mur().height - H)
    image = mur().crop((0, haut, L, haut + H))
    minutes = 50 + int(min(t, 3.3) / 3.3 * 52)
    dessin = ImageDraw.Draw(image)
    dessin.rectangle((DROITE - 440, HAUT, DROITE, HAUT + 170), fill=NOIR, outline=TRAIT, width=2)
    dessin.text((DROITE - 220, HAUT + 85), f"{20 + minutes // 60}:{minutes % 60:02d}", font=fonte(100, 800), fill=CRETE, anchor="mm")
    return dire(image, "Vous avez\n400 films.", OUVERT, JAUNE, 680, 96) if t < 1.6 else dire(image, "Et vous cherchez\nencore.", t - 1.6, ROUGE, 680, 96)


def arret(t):
    image = Image.new("RGB", (L, H), NOIR)
    dessin = ImageDraw.Draw(image)
    for rang, ligne in enumerate(("Arrêtez", "de chercher.")):
        dessin.text((L / 2, 700 + rang * 140), ligne, font=fonte(112, 800), fill=CRETE, anchor="mm")
    return image


def souvenir(t):
    bascule = 4 * BATTEMENT
    image = chaine(5, t, duree=8 * BATTEMENT)
    return dire(image, "Cette vidéo\na 31 ans.", t, VERT) if t < bascule else dire(image, "Ce soir, elle passe\nà la télé.", t - bascule, VERT)


def guide(t):
    """Le Guide entier, puis la caméra entre dans la grille jusqu'à rendre les chaînes lisibles."""
    part = min(1, max(0, (t - 0.45) / 1.2))
    part = part * part * (3 - 2 * part)
    x, y, large, haut = (a + (b - a) * part for a, b in zip(GUIDE_ENTIER, GUIDE_GRILLE, strict=True))
    vue = capture("guide").resize((L, round(L * haut / large)), Image.BICUBIC, box=(x, y, x + large, y + haut))
    image = Image.new("RGB", (L, H), NOIR)
    image.paste(vue, (0, 480))
    return dire(image, "Mire transforme vos vidéos\nen chaînes de télé.", t - BATTEMENT, CYAN, taille=62)


def commande(t):
    """La télé en haut, le téléphone dessous : une touche, et la chaîne change."""
    apres = t - APPUI
    image = Image.new("RGB", (L, H), NOIR)
    if 0 <= apres < NEIGE_S:
        image.paste(film.neige(int(t * IPS)).crop((0, 0, L, TELE_H)), (0, 0))
    else:
        numero = 5 if apres < 0 else 11
        image.paste(plan(film.PLANS[numero], t if apres < 0 else apres, taille=(L, TELE_H), champ=0.8), (0, 0))
        image.paste(bandeau(numero, 600), (GAUCHE, 700))         # entre les visages et le téléphone
    coque, masque = film.telephone(1 if apres < NEIGE_S else 2, -0.12 < apres < 0.16, 648)
    image.paste(coque, (200, round(H - (H - TELEPHONE_Y) * adoucir(t / 0.5))), masque)
    return dire(image, "Le téléphone\nfait télécommande.", t - 0.3, ENCRES[4], taille=76)


def rafale(cle, texte, encre):
    return lambda t: dire(plan(cle, t), texte, t, encre, taille=120)


def fin(t):
    """La mire plein écran remonte en liseré et découvre la marque."""
    image = Image.new("RGB", (L, H), NOIR)
    dessin = ImageDraw.Draw(image)
    dessin.text((L / 2, 430), "Mire", font=fonte(250, 800), fill=CRETE, anchor="mm")
    dessin.text((L / 2, 720), "Vos vidéos deviennent", font=fonte(56, 600), fill=CRETE, anchor="mm")
    dessin.text((L / 2, 795), "des chaînes de télé.", font=fonte(56, 600), fill=CRETE, anchor="mm")
    dessin.text((L / 2, 880), "Gratuit, pour Windows et Mac", font=fonte(52, 500, "SchibstedGrotesk"), fill=GRIS, anchor="mm")
    dessin.rectangle((120, 950, 960, 1080), fill=CRETE)
    dessin.text((L / 2, 1015), film.ADRESSE, font=fonte(68, 700, "SchibstedGrotesk"), fill=NOIR, anchor="mm")
    bas = H - (H - 26) * adoucir((t - 0.5) / 0.55)
    for rang, encre in enumerate(ENCRES):
        dessin.rectangle((L / 2 - 350 + rang * 100, 600, L / 2 - 251 + rang * 100, 619), fill=encre)
    for rang, encre in enumerate(ENCRES):          # après la marque : la mire doit la cacher tant qu'elle n'est pas remontée
        dessin.rectangle((rang * L / 7, 0, (rang + 1) * L / 7, bas), fill=encre)
    return image


# --- Montage ---

PLANS_VERTICAUX = [
    cherche,
    arret,
    lambda t: dire(chaine(1, t, SOUS_UNE_LIGNE), "Zappez.", t - NEIGE_S, taille=120),
    lambda t: dire(chaine(3, t), "Un épisode\na déjà commencé.", t - NEIGE_S, CYAN),
    lambda t: dire(chaine(12, t), "Un dessin animé\naussi.", t - NEIGE_S),
    lambda t: chaine(13, t, HAUT),
    souvenir,
    guide,
    commande,
    rafale("orbite", "Vos films.", JAUNE),
    rafale("quais", "Vos séries.", CYAN),
    rafale("noel", "Vos souvenirs.", VERT),
    fin,
]
# Remplacé dès l'import, et non dans main() : chaque processus de calcul recharge ce module et doit y trouver les plans verticaux.
film.L, film.H = L, H
film.COUPES = [(debut, vertical, coupure) for (debut, _, coupure), vertical in zip(film.COUPES, PLANS_VERTICAUX, strict=True)]


if __name__ == "__main__":
    sys.exit(film.main("MIRE_demo_verticale"))
