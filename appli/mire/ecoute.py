"""
Écoute : fait sortir par mpv l'empreinte sonore du début d'un épisode (voir generiques.py).

mpv suffit, sans ffmpeg à embarquer : une lecture sans image ni attente, dont la sortie « pcm » écrit
dans un fichier temporaire l'enveloppe des bandes de fréquences au lieu du son. Quelques secondes par
épisode, y compris sur un NAS. À appeler depuis un fil de fond.
"""

from pathlib import Path

import mpv

from mire import generiques
from mire.reglages_mpv import couper_ytdl

DELAI_MAX_S = 120       # un NAS qui se réveille ou un fichier abîmé ne doit pas bloquer la file


def empreinte_sonore(chemin: str, dossier_temporaire: Path) -> bytes:
    """Rend l'empreinte du début de ce fichier, vide s'il n'a pas pu être écouté."""
    sortie = dossier_temporaire / "enveloppe.wav"
    sortie.unlink(missing_ok=True)
    ecouteur = mpv.MPV(
        vid="no", sid="no", ao="pcm", ao_pcm_file=str(sortie), af=generiques.graphe_enveloppe(),
        # Un canal par bande : sans cela mpv ramènerait le tout à de la stéréo.
        audio_channels="7.1", end=str(generiques.DUREE_ANALYSEE_S),
        audio_file_auto="no", sub_auto="no", network_timeout=10,
    )
    couper_ytdl(ecouteur)
    try:
        ecouteur.play(chemin)
        ecouteur.wait_for_playback(timeout=DELAI_MAX_S)
    except Exception:  # noqa: BLE001  (fichier abîmé, disque absent, délai dépassé : l'épisode reste sans empreinte)
        return b""
    finally:
        ecouteur.terminate()
    try:
        return generiques.empreinte_du_son(sortie) if sortie.exists() else b""
    except (OSError, EOFError, ValueError):     # fichier tronqué ou sans en-tête lisible
        return b""
    finally:
        sortie.unlink(missing_ok=True)