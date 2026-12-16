"""
Sonde : ouvre chaque fichier de la bibliothèque avec libmpv pour en tirer une image, sa durée et ce qu'il dit de lui.

Une vidéo rend une vignette (prise à 10 % du film), sa durée et, pour une caméra ou un téléphone, sa date de
tournage. Un morceau rend sa pochette, sa durée et ses étiquettes (artiste, album...). Sans Qt : la fonction tourne
dans un fil de fond et rend ses résultats par les fonctions qu'on lui donne (bibliotheque.py y branche ses signaux).
Elle dit aussi ce qui cloche dans le fichier (rien de lisible, pas de son, pas d'image : voir constats.py).
"""

import hashlib
import queue
import shutil
import time
from collections.abc import Callable
from pathlib import Path

import mpv

from mire import constats, morceaux
from mire.dates import date_dans_metadonnees

LARGEUR_VIGNETTE = 480
PAS_ATTENTE_DUREE_S = 0.02    # attente entre deux regards sur la durée d'un morceau
DELAI_MAX_VIGNETTE_S = 20     # un NAS endormi ou un fichier abîmé ne doit pas bloquer la file
PISTE_POCHETTE = "1"          # mpv présente l'image rangée dans un morceau comme sa première piste vidéo
DOSSIER_EN_COURS = "_en_cours"   # sous le dossier des vignettes : là où mpv écrit avant qu'on range l'image


def sonder(
    file: queue.Queue, dossier_vignettes: Path, extensions_audio: set[str], *,
    au_debut: Callable[[], None], sur_morceau: Callable[[str, dict], None],
    sur_tournage: Callable[[str, float], None], sur_fin: Callable[[str, str, float, str], None],
) -> None:
    """Ouvre un à un les fichiers de la file, jusqu'à y lire None.

    Pour chacun : au_debut(), puis sur_morceau(chemin, étiquettes) ou sur_tournage(chemin, date) selon le cas, et
    toujours sur_fin(chemin, vignette, durée, constat) en dernier ; la vignette est vide et la durée nulle si rien
    n'a pu être lu, et le constat dit alors pourquoi. Écrit les vignettes dans dossier_vignettes.
    """
    dossier_sortie = dossier_vignettes / DOSSIER_EN_COURS
    dossier_sortie.mkdir(exist_ok=True)
    # « vo=image » écrit l'image décodée dans un fichier : pas besoin d'embarquer ffmpeg.
    sonde = mpv.MPV(
        vo="image", vo_image_format="jpg", vo_image_outdir=str(dossier_sortie), vo_image_jpeg_quality=85,
        ao="null", aid="no", sid="no", frames=1, start="10%", hwdec="no",
        vf=f"scale={LARGEUR_VIGNETTE}:-2", network_timeout=10,
    )
    durees: dict[str, float] = {}
    sonde.observe_property("duration", lambda _nom, valeur: valeur and durees.__setitem__("valeur", valeur))
    # Les métadonnées du conteneur portent la date de tournage des caméras et des téléphones (voir dates.py).
    metadonnees: dict[str, dict] = {}
    sonde.observe_property("metadata", lambda _nom, valeur: valeur and metadonnees.__setitem__("valeur", valeur))
    # Les pistes du fichier, connues dès son ouverture même si on n'en joue aucune : elles disent s'il lui manque
    # le son ou l'image.
    pistes: dict[str, list] = {}
    sonde.observe_property("track-list", lambda _nom, valeur: valeur and pistes.__setitem__("valeur", valeur))

    def constater(chemin: str, est_audio: bool, vignette: str) -> str:
        """Ce qui cloche dans le fichier qu'on vient d'ouvrir (voir constats.py) ; rien, le plus souvent."""
        try:
            taille = Path(chemin).stat().st_size
        except OSError:
            # Disque éteint ou NAS endormi : le fichier n'est pas en cause, on ne conclut rien.
            taille = None
        return constats.constat_de_sonde(est_audio, pistes["valeur"], durees["valeur"], bool(vignette), taille)

    def garder_image(chemin: str) -> str:
        """Range la dernière image écrite par mpv sous le nom du média ; rend son chemin, ou rien."""
        images = sorted(dossier_sortie.glob("*.jpg"))
        if not images:
            return ""
        destination = dossier_vignettes / (hashlib.sha1(chemin.encode()).hexdigest() + ".jpg")
        shutil.move(images[-1], destination)
        for reste in images[:-1]:
            reste.unlink(missing_ok=True)
        return str(destination)

    while (chemin := file.get()) is not None:
        au_debut()
        durees["valeur"] = 0.0
        metadonnees["valeur"] = {}
        pistes["valeur"] = []
        vignette = ""
        if Path(chemin).suffix.lower() in extensions_audio:
            # Pochette rangée dans le morceau : sans piste son, mpv ne la choisit pas de lui-même, on la désigne.
            # Un morceau sans pochette n'a pas cette piste : mpv refuse aussitôt, et l'on passe à la suite.
            sonde["vid"] = PISTE_POCHETTE
            sonde["start"] = "0"
            try:
                sonde.play(chemin)
                sonde.wait_for_playback(timeout=DELAI_MAX_VIGNETTE_S)
            except Exception:  # noqa: BLE001  (pas de pochette, fichier abîmé, disque absent : le morceau reste sans image)
                sonde.command("stop")
            sonde["vid"] = "auto"
            vignette = garder_image(chemin)
            if not durees["valeur"]:
                # Sans image ni piste son choisie mpv n'ouvre rien : on lui rend le son (muet, sortie « null »),
                # le temps de lire la durée, puis on arrête.
                sonde["aid"] = "auto"
                sonde.play(chemin)
                limite = time.monotonic() + DELAI_MAX_VIGNETTE_S
                while not durees["valeur"] and time.monotonic() < limite:
                    time.sleep(PAS_ATTENTE_DUREE_S)
                sonde.command("stop")
                sonde["aid"] = "no"
            sur_morceau(chemin, morceaux.lire_etiquettes(metadonnees["valeur"]))
            sur_fin(chemin, vignette, durees["valeur"], constater(chemin, True, vignette))
            continue
        # Image prise à 10 % du film ; certains conteneurs (TS, M2TS) ne savent pas s'y
        # rendre sans durée connue : on retente alors depuis le début.
        for depart in ("10%", "0"):
            sonde["start"] = depart
            try:
                sonde.play(chemin)
                sonde.wait_for_playback(timeout=DELAI_MAX_VIGNETTE_S)
            except Exception:  # noqa: BLE001  (fichier abîmé, disque absent, délai dépassé : le média reste sans vignette)
                sonde.command("stop")
            vignette = garder_image(chemin)
            if vignette:
                break
        tournage = date_dans_metadonnees(metadonnees["valeur"])
        if tournage:
            sur_tournage(chemin, tournage)
        sur_fin(chemin, vignette, durees["valeur"], constater(chemin, False, vignette))
