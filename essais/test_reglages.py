"""
Essais des réglages : résolution à trois niveaux, puis acceptation par mpv.

1. Reglages : le titre l'emporte sur le dossier, le dossier sur le rayon, le rayon sur le général.
2. options_mpv : chaque valeur proposée dans l'interface est posée sur un vrai lecteur mpv
   (sans image ni son en sortie) ; on vérifie que l'option est acceptée et que le son
   continue d'être décodé après chaque chaîne de filtres.

Le grain (ombrage) ne se vérifie qu'à l'écran : il a besoin de la carte graphique.
Lancement : python test_reglages.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

import mpv  # noqa: E402

from mire.reglages import DEFAUTS, Reglages  # noqa: E402
from mire.reglages_mpv import (  # noqa: E402
    FILTRES_DIALOGUES, FILTRES_EGALISEUR, FORMATS, REGARDS, STYLES_SOUS_TITRES, TAILLES_SOUS_TITRES,
    a_besoin_d_ombrage, options_mpv, regard_effectif, texte_ombrage,
)
from petite_video import petite_video  # noqa: E402

ECHANTILLON = petite_video(Path(tempfile.mkdtemp(prefix="mire_video_")) / "essai.mkv")
ATTENTE_SON_S = 8.0   # large : l'échantillon tourne en boucle et la chaîne de son se relance à chaque réglage
echecs: list[str] = []


def controler(condition: bool, message: str) -> None:
    if not condition:
        echecs.append(message)


def essayer_niveaux() -> None:
    dossier = Path(tempfile.mkdtemp(prefix="mire_reglages_"))
    film = str(dossier / "Films" / "Sagas" / "film.mkv")
    voisin = str(dossier / "Films" / "Sagas" / "autre.mkv")
    r = Reglages(dossier / "reglages.json", lambda _chemin: "Films")

    controler(r.pour(film, "image") == {"valeur": "naturelle", "niveau": "general", "dossier": ""}, "valeur d'usine")
    r.regler("image@Films", "cinema")
    controler(r.pour(film, "image")["valeur"] == "cinema", "défaut du rayon")
    r.reglerTitre(film, "image", "vive")
    controler(r.pour(film, "image")["niveau"] == "titre" and r.pour(voisin, "image")["valeur"] == "cinema", "réglage du titre seul")
    r.etendreAuDossier(film, "image")
    controler(r.pour(voisin, "image") == {"valeur": "vive", "niveau": "dossier", "dossier": "Sagas"}, "extension au dossier")
    controler(r.pour(film, "image")["niveau"] == "dossier", "le titre rend la main au dossier")
    r.revenirAuGeneral(film, "image")
    controler(r.pour(voisin, "image") == {"valeur": "cinema", "niveau": "general", "dossier": ""}, "retour au général")
    r.reglerDecalageSon("casque", 150)
    r.reglerDecalageSousTitres(film, -200)
    effectifs = r.effectifs(film, "casque")
    controler(effectifs["decalage_son_ms"] == 150 and effectifs["decalage_st_ms"] == -200, "décalages")
    controler(r.effectifs(film, "enceintes")["decalage_son_ms"] == 0, "décalage du son propre à la sortie")
    # Le décalage du son propre au titre s'ajoute à celui de la sortie, et ne déborde pas sur le voisin.
    r.reglerDecalageSonTitre(film, 100)
    controler(r.effectifs(film, "casque")["decalage_son_ms"] == 250 and r.effectifs(voisin, "casque")["decalage_son_ms"] == 150,
              "décalage du son propre au titre")
    r.reglerDecalageSonTitre(film, 0)
    controler(r.effectifs(film, "casque")["decalage_son_ms"] == 150 and "decalage_son" not in r._donnees["titres"].get(film, {}),
              "décalage du titre remis à zéro : plus de trace")
    # Pistes retenues par série : une langue par genre, rien pour une série inconnue, rien sans nom de série.
    r.reglerPisteDeSerie("Code Quantum", "son", "eng")
    r.reglerPisteDeSerie("Code Quantum", "st", "fre")
    r.reglerPisteDeSerie("", "son", "eng")
    r.reglerPisteDeSerie("Code Quantum", "image", "eng")
    controler(r.pistesDeSerie("Code Quantum") == {"son": "eng", "st": "fre"} and r.pistesDeSerie("Maigret") == {}
              and "" not in r._donnees["series"], "pistes retenues par série")
    # Relu depuis le disque, tout doit y être.
    relu = Reglages(dossier / "reglages.json", lambda _chemin: "Films")
    controler(relu.valeur("image@Films") == "cinema" and relu.decalageSon("casque") == 150, "relecture du fichier")
    controler(relu.pistesDeSerie("Code Quantum") == {"son": "eng", "st": "fre"}, "pistes de série relues du fichier")


def essayer_regards() -> None:
    naturel = regard_effectif({"image": "naturelle"})
    controler(not a_besoin_d_ombrage(naturel), "le regard naturel ne doit rien toucher")
    affine = regard_effectif({"image": "cinema", "affiner": {"grain": 20, "contraste": -6}})
    controler(affine["grain"] == 75 and affine["contraste"] == 0, "les curseurs s'ajoutent au regard")
    entier, coupe = texte_ombrage(affine), texte_ombrage(affine, moitie=True)
    controler("HOOKED_pos.x > 0.5" in coupe and "HOOKED_pos.x > 0.5" not in entier, "seule la comparaison coupe l'image")
    controler("* 0.0750" in entier, "force du grain écrite dans l'ombrage")


def essayer_mpv() -> None:
    refus = []
    # Une plainte du décodeur vidéo (vue une fois sur une série complète, machine chargée) dit un accroc du fichier
    # pendant que mpv relance sa chaîne, pas un réglage refusé.
    lecteur = mpv.MPV(vo="null", ao="null", log_handler=lambda niveau, source, texte: refus.append(texte.strip())
                      if niveau in ("error", "fatal") and not str(source).startswith("ffmpeg/video") else None)
    lecteur.loop_file = "inf"
    lecteur.play(str(ECHANTILLON))
    lecteur.wait_until_playing(timeout=15)

    def poser(reglages: dict, nom: str) -> None:
        for option, valeur in options_mpv({**DEFAUTS, **reglages}).items():
            if option == "glsl-shaders":
                continue   # sans carte graphique ici : vérifié à l'écran
            try:
                lecteur[option] = valeur
            except Exception as erreur:  # noqa: BLE001 (on veut la liste complète des refus, quelle qu'en soit la nature)
                echecs.append(f"{nom} : option {option}={valeur!r} refusée ({erreur})")

    for cle, table in (("image", REGARDS), ("format", FORMATS), ("st_taille", TAILLES_SOUS_TITRES), ("st_style", STYLES_SOUS_TITRES)):
        for valeur in table:
            poser({cle: valeur}, f"{cle}={valeur}")
    for position in ("image", "bande"):
        poser({"st_position": position}, f"st_position={position}")
    for decodage in ("processeur", "auto"):
        poser({"decodage": decodage}, f"decodage={decodage}")

    # Chaînes de son : après chacune, le décodage doit continuer (une chaîne refusée coupe le son).
    for dialogues in FILTRES_DIALOGUES:
        for egaliseur in FILTRES_EGALISEUR:
            for volume_egal in (True, False):
                nom = f"dialogues={dialogues}, egaliseur={egaliseur}, volume_egal={volume_egal}"
                poser({"dialogues": dialogues, "egaliseur": egaliseur, "volume_egal": volume_egal}, nom)
                depart = lecteur.time_pos
                limite = time.monotonic() + ATTENTE_SON_S
                # On attend aussi le retour du son : mpv relance sa chaîne à chaque réglage, et pendant ce court
                # instant il n'annonce aucun format de son (c'était la cause des échecs occasionnels de cet essai).
                while time.monotonic() < limite and (lecteur.time_pos is None or lecteur.time_pos == depart or not lecteur.audio_params):
                    time.sleep(0.05)
                # La lecture avance et le son est toujours décodé : la chaîne de filtres a été acceptée.
                controler(lecteur.time_pos != depart and bool(lecteur.audio_params), f"{nom} : la lecture s'est figée ou le son n'est plus décodé")
    for message in refus:
        echecs.append("mpv signale : " + message)
    lecteur.terminate()


if __name__ == "__main__":
    essayer_niveaux()
    essayer_regards()
    essayer_mpv()
    for echec in echecs:
        print("ÉCHEC ", echec)
    print("Réglages : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.exit(1 if echecs else 0)
