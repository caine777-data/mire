"""
Sonde : ouvre chaque fichier de la bibliothèque avec libmpv pour en tirer une image, sa durée et ce qu'il dit de lui.

Une vidéo rend une vignette (prise à 10 % du film), sa durée et, pour une caméra ou un téléphone, sa date de
tournage. Un morceau rend sa pochette, sa durée et ses étiquettes (artiste, album...). Sans Qt : la fonction tourne
dans un fil de fond et rend ses résultats par les fonctions qu'on lui donne (bibliotheque.py y branche ses signaux).
Elle dit aussi ce qui cloche dans le fichier (rien de lisible, pas de son, pas d'image : voir constats.py).
"""

import hashlib
import logging
import queue
import shutil
from collections.abc import Callable
from pathlib import Path

import mpv

from mire import constats, morceaux
from mire.dates import date_dans_metadonnees
from mire.reglages_mpv import couper_ytdl

journal = logging.getLogger(__name__)

LARGEUR_VIGNETTE = 480
DELAI_MAX_VIGNETTE_S = 20     # un NAS endormi ou un fichier abîmé ne doit pas bloquer la file
DOSSIER_EN_COURS = "_en_cours"   # sous le dossier des vignettes : là où mpv écrit avant qu'on range l'image
# Un morceau s'ouvre en pause : tout se lit à l'arrêt (pochette, durée, étiquettes, pistes), en une seule ouverture.
# « frames » reprend sa valeur ordinaire, sinon la limite d'une image des vidéos fermerait le morceau aussitôt ;
# « keep-open » retient de même un son de quelques centièmes de seconde. Une libmpv n'affiche pas les pochettes
# d'elle-même (« audio-display ») ; désigner leur piste par son numéro ne suffit pas, mpv oublie ce numéro dès que
# le fichier d'avant avait d'autres pistes (constaté le 2026-12-21).
OPTIONS_MORCEAU = {
    "aid": "auto", "audio-display": "embedded-first", "start": "0", "frames": "all", "pause": "yes", "keep-open": "yes",
}


def ouvrir_et_attendre(sonde: mpv.MPV, chemin: str, *evenements: str, options: dict[str, str] | None = None) -> None:
    """Ouvre le fichier et attend l'un de ces événements de mpv, ou la fin du fichier, échec compris.

    Les options ne valent que pour ce fichier. Lève TimeoutError si rien n'est venu en DELAI_MAX_VIGNETTE_S.
    """
    commence = False

    def concerne_ce_fichier(evenement) -> bool:
        # La fin du fichier précédent peut n'arriver que maintenant : tout ce qui précède notre début n'est pas à nous.
        nonlocal commence
        if evenement.event_id.value == mpv.MpvEventID.START_FILE:
            commence = True
            return False
        return commence

    # L'écoute commence avant l'ouverture : sur un fichier vide ou absent, mpv a fini avant qu'on ait le temps d'attendre.
    with sonde.prepare_and_wait_for_event("start_file", "end_file", *evenements, cond=concerne_ce_fichier, timeout=DELAI_MAX_VIGNETTE_S):
        sonde.loadfile(chemin, **(options or {}))


def sonder(
    file: queue.Queue, dossier_vignettes: Path, extensions_audio: set[str], *,
    au_debut: Callable[[], None], sur_morceau: Callable[[str, dict], None],
    sur_tournage: Callable[[str, float], None], sur_fin: Callable[[str, str, float, str], None],
    sur_abandon: Callable[[str], None] = lambda _chemin: None,
) -> None:
    """Ouvre un à un les fichiers de la file, jusqu'à y lire None.

    Pour chacun : au_debut(), puis sur_morceau(chemin, étiquettes) ou sur_tournage(chemin, date) selon le cas, et
    toujours sur_fin(chemin, vignette, durée, constat) en dernier ; la vignette est vide et la durée nulle si rien
    n'a pu être lu, et le constat dit alors pourquoi. Écrit les vignettes dans dossier_vignettes.
    Une erreur imprévue (disque plein, image tenue par l'antivirus) remplace sur_fin(...) par sur_abandon(chemin) : le
    fichier n'est pas en cause, il reste à sonder, et la file continue.
    """
    dossier_sortie = dossier_vignettes / DOSSIER_EN_COURS
    dossier_sortie.mkdir(exist_ok=True)
    # « vo=image » écrit l'image décodée dans un fichier : pas besoin d'embarquer ffmpeg.
    sonde = mpv.MPV(
        vo="image", vo_image_format="jpg", vo_image_outdir=str(dossier_sortie), vo_image_jpeg_quality=85,
        ao="null", aid="no", sid="no", frames=1, start="10%", hwdec="no",
        vf=f"scale={LARGEUR_VIGNETTE}:-2", network_timeout=10,
    )
    couper_ytdl(sonde)
    try:
        _sonder_la_file(sonde, file, dossier_vignettes, extensions_audio, au_debut=au_debut, sur_morceau=sur_morceau,
                        sur_tournage=sur_tournage, sur_fin=sur_fin, sur_abandon=sur_abandon)
    finally:
        # Dans le fil de fond, jamais dans celui de l'interface : si mpv attend encore un disque, l'appli n'attend pas.
        sonde.terminate()


def _sonder_la_file(
    sonde: mpv.MPV, file: queue.Queue, dossier_vignettes: Path, extensions_audio: set[str], *,
    au_debut: Callable[[], None], sur_morceau: Callable[[str, dict], None],
    sur_tournage: Callable[[str, float], None], sur_fin: Callable[[str, str, float, str], None],
    sur_abandon: Callable[[str], None],
) -> None:
    """La boucle de sonder(), une fois mpv ouvert ; sonder() le referme quoi qu'il arrive."""
    dossier_sortie = dossier_vignettes / DOSSIER_EN_COURS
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

    def oublier_les_images() -> None:
        """Vide le dossier d'attente : l'image du fichier manqué ne doit pas devenir la vignette du suivant."""
        for image in dossier_sortie.glob("*.jpg"):
            try:
                image.unlink(missing_ok=True)
            except OSError as erreur:
                journal.warning("Image en attente non effacée : %s", erreur)

    def sonder_un_fichier(chemin: str) -> None:
        durees["valeur"] = 0.0
        metadonnees["valeur"] = {}
        pistes["valeur"] = []
        vignette = ""
        if Path(chemin).suffix.lower() in extensions_audio:
            try:
                ouvrir_et_attendre(sonde, chemin, "playback_restart", options=OPTIONS_MORCEAU)
                # Lues directement : mpv n'annonce pas toujours une valeur égale à celle du morceau d'avant.
                durees["valeur"] = sonde.duration or durees["valeur"]
                metadonnees["valeur"] = sonde.metadata or metadonnees["valeur"]
                pistes["valeur"] = sonde.track_list or pistes["valeur"]
                # La pochette n'est écrite en entier, et l'annonce du morceau finie, qu'une fois mpv revenu au repos.
                sonde.command("stop")
                sonde.wait_for_property("idle_active", timeout=DELAI_MAX_VIGNETTE_S)
            except Exception:  # noqa: BLE001  (disque absent, délai dépassé : le morceau garde ce qui a pu être lu)
                sonde.command("stop")
            vignette = garder_image(chemin)
            sur_morceau(chemin, morceaux.lire_etiquettes(metadonnees["valeur"]))
            sur_fin(chemin, vignette, durees["valeur"], constater(chemin, True, vignette))
            return
        # Image prise à 10 % du film ; certains conteneurs (TS, M2TS) ne savent pas s'y
        # rendre sans durée connue : on retente alors depuis le début.
        for depart in ("10%", "0"):
            sonde["start"] = depart
            try:
                ouvrir_et_attendre(sonde, chemin)
            except Exception:  # noqa: BLE001  (fichier abîmé, disque absent, délai dépassé : le média reste sans vignette)
                sonde.command("stop")
            vignette = garder_image(chemin)
            if vignette:
                break
        tournage = date_dans_metadonnees(metadonnees["valeur"])
        if tournage:
            sur_tournage(chemin, tournage)
        sur_fin(chemin, vignette, durees["valeur"], constater(chemin, False, vignette))

    while (chemin := file.get()) is not None:
        au_debut()
        try:
            sonder_un_fichier(chemin)
        except Exception:  # noqa: BLE001  (disque plein, antivirus : un seul fichier ne doit pas arrêter tous les suivants)
            journal.exception("Fichier non sondé, il sera repris au prochain lancement")
            oublier_les_images()
            sur_abandon(chemin)
