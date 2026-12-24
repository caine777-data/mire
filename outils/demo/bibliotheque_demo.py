"""
Bibliothèque de démonstration : des titres inventés, avec leurs affiches et de vrais fichiers vidéo, pour les captures publiques.

Deux temps, car Pillow n'est pas dans l'environnement de Mire :
  1. python (du système) outils/demo/bibliotheque_demo.py titrer <images>       écrit les titres sur les affiches
  2. python (de Mire)    outils/demo/bibliotheque_demo.py garnir <images> <donnees>   crée les fichiers et la base
<images> vient d'images_demo.py. Les vidéos sont des images fixes à une image par seconde : une heure et demie tient en quelques
centaines de kilo-octets, et une chaîne prise en cours de route montre bien un plan du film.
"""

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
POLICES = Path(r"C:\Windows\Fonts")
MINUTE_S = 60
MOT_COURT = 4
TITRE_EN_BAS = {"herisson", "lilas"}         # affiches dont le haut est trop chargé pour porter un titre
JOUR_S = 86400

# clé d'image : (titre, année, minutes, genres, réalisateur, police, couleur du titre)
FILMS = {
    "brume": ("Brume sur le canal", 1951, 94, "Crime, Drame", "Hélène Vasseur", "BOD_BLAR.TTF", "#efe3a0"),
    "horn": ("Passage du Horn", 1962, 118, "Aventure, Histoire", "Yann Kerbrat", "ROCKEB.TTF", "#f4efe0"),
    "minuit": ("Cinq heures dix", 1978, 101, "Thriller, Mystère", "Hélène Vasseur", "impact.ttf", "#f6e9d2"),
    "bergen": ("Dernier train pour Bergen", 1969, 107, "Drame, Mystère", "Ola Lindqvist", "GILLUBCD.TTF", "#fff3cf"),
    "phare": ("L'Ombre du phare", 1973, 92, "Horreur, Mystère", "Yann Kerbrat", "BOD_PSTC.TTF", "#d9f2ea"),
    "pepin": ("Pépin le renard", 2008, 84, "Animation, Familial", "Studio Cabane", "COOPBL.TTF", "#6b2410"),
    "herisson": ("Le Hérisson et la Lune", 2014, 81, "Animation, Familial", "Studio Cabane", "COOPBL.TTF", "#ffffff"),
    "orbite": ("Orbite basse", 1976, 112, "Science-Fiction, Thriller", "Ola Lindqvist", "bahnschrift.ttf", "#ffd9a0"),
    "tramway": ("Dernier tramway", 1984, 88, "Drame, Mystère", "Hélène Vasseur", "BROADW.TTF", "#ffe27a"),
    "porto": ("Hiver à Porto", 1996, 97, "Romance, Drame", "Inês Carvalho", "GOUDOSI.TTF", "#4a2634"),
    "kiosque": ("Le Kiosque", 1987, 86, "Comédie", "Inês Carvalho", "ROCKB.TTF", "#7a1f14"),
    "sel": ("Soleil de sel", 1967, 104, "Western, Aventure", "Yann Kerbrat", "PLAYBILL.TTF", "#ffc06a"),
    "trieste": ("Escale à Trieste", 1964, 99, "Romance, Comédie", "Ola Lindqvist", "BOD_BI.TTF", "#ffffff"),
    "lilas": ("Impasse des Lilas", 1958, 90, "Comédie, Romance", "Hélène Vasseur", "GILLUBCD.TTF", "#fff6e6"),
}
SERIES = {
    "quais": ("Brigade des quais", 2011, 52, "Crime, Drame", ["Marée basse", "Le quai numéro 7", "Sous la grue", "Brouillard", "La dernière péniche", "Témoin muet"],
              "bahnschrift.ttf", "#ffffff"),
    "boreale": ("Station Boréale", 2019, 47, "Science-Fiction, Mystère", ["Soixante-dixième nuit", "Le signal", "Fenêtre éclairée", "Moins quarante", "La relève", "Retour du jour"],
                "GILLUBCD.TTF", "#eafff2"),
    "herbes": ("Les Herbes hautes", 2003, 26, "Drame, Familial", ["La clé", "L'orage", "Le puits", "La lettre", "Moisson", "La grange"], "CENTAUR.TTF", "#fff4cf"),
}
# clé d'image : (dossier, année, mois, minutes de chaque clip)
SOUVENIRS = {
    "mariage": ("Mariage à Saint-Lys", 1988, 6, (14, 11, 9)),
    "biarritz": ("Biarritz", 1997, 8, (8, 12, 6)),
    "jardin": ("Repas au jardin", 1995, 7, (17, 9, 13)),
    "noel": ("Noël chez Jeanne", 1994, 12, (12, 15, 8)),
    "neige": ("Sous la neige", 1996, 12, (7, 9, 11)),
}


def titrer(images: Path) -> None:
    """Pose le titre en haut de chaque affiche, sur deux ou trois lignes, aussi grand que la largeur le permet."""
    from PIL import Image, ImageDraw, ImageFont

    (images / "titrees").mkdir(exist_ok=True)
    demandes = {cle: (f[0], f[5], f[6]) for cle, f in FILMS.items()} | {cle: (s[0], s[5], s[6]) for cle, s in SERIES.items()}
    for cle, (titre, police, couleur) in demandes.items():
        affiche = Image.open(images / "affiches" / f"{cle}.png").convert("RGB")
        # Le modèle entoure ses affiches d'une marge de papier, toujours la même : elle trahirait la série.
        bord = round(0.06 * affiche.width)
        affiche = affiche.crop((bord, bord, affiche.width - bord, affiche.height - bord))
        largeur, hauteur = affiche.size
        dessin = ImageDraw.Draw(affiche)
        mots, lignes = titre.split(), []
        # Un petit mot ouvre la ligne et emmène le suivant : « L'Ombre / du phare », jamais une ligne finie par « du ».
        for mot in mots:
            if lignes and all(len(m) <= MOT_COURT for m in lignes[-1].split()):
                lignes[-1] += " " + mot
            else:
                lignes.append(mot)
        taille = 230
        while taille > 40:
            fonte = ImageFont.truetype(str(POLICES / police), taille)
            boites = [dessin.textbbox((0, 0), ligne, font=fonte) for ligne in lignes]
            if max(b[2] - b[0] for b in boites) <= 0.84 * largeur and 1.02 * taille * len(lignes) <= 0.27 * hauteur:
                break
            taille -= 4
        y = 0.05 * hauteur if cle not in TITRE_EN_BAS else 0.94 * hauteur - 1.02 * taille * len(lignes)
        for ligne in lignes:
            dessin.text((largeur / 2, y), ligne, font=fonte, fill=couleur, anchor="ma", stroke_width=4 if cle in TITRE_EN_BAS else 0, stroke_fill="#241a30")
            y += 1.02 * taille
        affiche.resize((500, 750), Image.LANCZOS).save(images / "titrees" / f"{cle}.jpg", quality=92)
        print("titrée", cle)
    # Les vidéos de famille au format des caméscopes, 4/3, sans le bord de diapositive que le modèle leur donne.
    (images / "cassettes").mkdir(exist_ok=True)
    for cle in SOUVENIRS:
        plan = Image.open(images / "plans" / f"{cle}.png").convert("RGB")
        hauteur = round(0.78 * plan.height)
        largeur = hauteur * 4 // 3
        gauche, haut = (plan.width - largeur) // 2, round(0.1 * plan.height)
        plan.crop((gauche, haut, gauche + largeur, haut + hauteur)).resize((960, 720), Image.LANCZOS).save(images / "cassettes" / f"{cle}.jpg", quality=90)


def filmer(image: Path, cible: Path, minutes: float) -> None:
    if cible.exists():
        return
    cible.parent.mkdir(parents=True, exist_ok=True)
    # Une minute encodée, puis répétée sans réencodage : trente fois plus rapide que d'encoder le film entier.
    minute = cible.with_suffix(".minute.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "1", "-i", str(image), "-t", str(MINUTE_S), "-vf", "scale=1280:-2,format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-g", "60", "-threads", "2", str(minute)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", str(minute), "-t", str(int(minutes * MINUTE_S)), "-c", "copy", str(cible)], check=True)
    minute.unlink()


def garnir(images: Path, donnees: Path) -> None:
    sys.path[:0] = [str(RACINE / "appli")]
    from PySide6.QtCore import QCoreApplication

    from mire.bibliotheque import SONDE_FAITE, Bibliotheque
    from mire.constantes import FICHE_TROUVEE

    maintenant = time.time()
    sources, plans = donnees.parent / "sources", images / "plans"
    lignes, videos = [], []

    def ligne(**valeurs) -> None:
        lignes.append({"sous_titre": "", "genre": "video", "sonde": SONDE_FAITE, "fiche_etat": FICHE_TROUVEE, "fiche_le": maintenant, **valeurs})

    for rang, (cle, (titre, annee, minutes, genres, auteur, _police, _couleur)) in enumerate(FILMS.items()):
        fichier = sources / "Films" / f"{titre} ({annee}).mp4"
        plan = plans / f"{cle}.png"
        videos.append((plan if plan.exists() else images / "affiches" / f"{cle}.png", fichier, minutes))
        ligne(chemin=fichier.as_posix(), titre=titre, titre_fiche=titre, sous_titre=str(annee), rayon="Films", duree=minutes * MINUTE_S, annee=annee, genres=genres, realisateur=auteur,
              fiche_id=rang + 1, vignette=str(images / "titrees" / f"{cle}.jpg"), affiche=1, ajoute=maintenant - (rang * 3 + 1) * JOUR_S)
    for rang, (cle, (serie, annee, minutes, genres, episodes, _police, _couleur)) in enumerate(SERIES.items()):
        for numero, titre in enumerate(episodes, 1):
            fichier = sources / "Séries" / serie / f"{serie} S01E{numero:02d}.mp4"
            plan = plans / f"{cle}.png"
            videos.append((plan if plan.exists() else images / "affiches" / f"{cle}.png", fichier, minutes))
            ligne(chemin=fichier.as_posix(), titre=titre, titre_fiche=titre, sous_titre=serie, serie=serie, saison=1, episode=numero, rayon="Séries", duree=minutes * MINUTE_S, annee=annee,
                  genres=genres, fiche_id=1000 + rang, vignette=str(videos[-1][0]), affiche_serie=str(images / "titrees" / f"{cle}.jpg"), ajoute=maintenant - (rang * 4 + 2) * JOUR_S)
    for cle, (dossier, annee, mois, clips) in SOUVENIRS.items():
        debut = time.mktime((annee, mois, 24, 15, 0, 0, 0, 0, -1))
        for numero, minutes in enumerate(clips, 1):
            fichier = sources / "Vidéos perso" / dossier / f"{dossier} {numero}.mp4"
            videos.append((images / "cassettes" / f"{cle}.jpg", fichier, minutes))
            ligne(chemin=fichier.as_posix(), titre=f"{dossier} {numero}", sous_titre=dossier, rayon="Vidéos perso", duree=minutes * MINUTE_S, vignette=str(images / "cassettes" / f"{cle}.jpg"),
                  tournage=debut + numero * 3600, tournage_origine="interne", date_fichier=debut + numero * 3600, ajoute=maintenant - 40 * JOUR_S, fiche_etat=0)
    with ThreadPoolExecutor(4) as groupe:
        list(groupe.map(lambda v: filmer(*v), videos))

    donnees.mkdir(parents=True, exist_ok=True)
    # Rien ne part en ligne, et Mire s'ouvre tout de suite sur l'accueil.
    (donnees / "reglages.json").write_text(json.dumps({"general": {
        "fiches_en_ligne": False, "generiques_auto": "non", "ouverture": "aucune", "depart": "fait", "decouvrir": "fait", "telecommande": "non", "partage": "non",
        "proposer_format": "non"}}), encoding="utf-8")
    application = QCoreApplication(sys.argv)  # noqa: F841  (Bibliotheque est un QObject)
    biblio = Bibliotheque(donnees)
    biblio.base.execute("DELETE FROM medias")
    for valeurs in lignes:
        biblio.base.execute(f"INSERT INTO medias ({', '.join(valeurs)}) VALUES ({', '.join('?' * len(valeurs))})", tuple(valeurs.values()))
    # Quelques titres commencés, pour la rangée « Reprendre ».
    for titre, minutes in (("Orbite basse", 47), ("Le signal", 21), ("Hiver à Porto", 62), ("Pépin le renard", 30)):
        biblio.base.execute("UPDATE medias SET position = ?, lu_le = ? WHERE titre = ?", (minutes * MINUTE_S, maintenant - minutes * 600, titre))
    biblio.base.commit()
    print(len(lignes), "titres")
    sys.stdout.flush()
    os._exit(0)         # comme l'appli : sans attendre les fils de fond de la bibliothèque


if __name__ == "__main__":
    if sys.argv[1] == "titrer":
        titrer(Path(sys.argv[2]).resolve())
    else:
        garnir(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
