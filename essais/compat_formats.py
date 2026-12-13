"""
Banc de compatibilité : libmpv lit-il l'image ET le son de chaque format ?

Fabrique avec ffmpeg un court échantillon par couple conteneur / codecs, puis
le fait lire par libmpv sans fenêtre et vérifie que des images sont décodées
et que le son avance. Le reproche fait aux lecteurs du commerce est précis
(fichier refusé, ou image sans le son) : ce banc mesure exactement cela.

ffmpeg ne sert qu'ici, à fabriquer les échantillons : l'appli ne l'embarque pas.
Lancement : python compat_formats.py   (résultat dans compat_resultats.md)
Pour éprouver une autre libmpv (la compilation LGPL de la CI, par exemple) : MIRE_LIBMPV=<dossier de la DLL>
et MIRE_COMPAT_SORTIE=<fichier de résultats>, pour ne pas écraser le relevé de référence.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

DOSSIER = Path(__file__).parent
DOSSIER_LIBMPV = Path(os.environ.get("MIRE_LIBMPV") or DOSSIER.parent / "banc_qml" / "libmpv")
DOSSIER_ECHANTILLONS = DOSSIER / "echantillons"
FICHIER_RESULTATS = Path(os.environ.get("MIRE_COMPAT_SORTIE") or DOSSIER / "compat_resultats.md")

# python-mpv cherche libmpv-2.dll dans le PATH au moment de l'import.
os.environ["PATH"] = str(DOSSIER_LIBMPV) + os.pathsep + os.environ["PATH"]
import mpv  # noqa: E402  (doit suivre la modification du PATH)

DUREE_ECHANTILLON_S = 4
DELAI_MAX_LECTURE_S = 20
IMAGES_MINIMUM = 10       # en dessous, on considère que l'image n'est pas lue
SON_MINIMUM_S = 1.0       # le son doit avoir avancé d'au moins une seconde

SON_51 = ["-ac", "6"]
STRICT = ["-strict", "-2"]  # encodeurs marqués expérimentaux dans ffmpeg (DTS, TrueHD)

# (nom lisible, extension, options vidéo ffmpeg ou None, options audio ffmpeg ou None)
CAS = [
    # --- Vidéo courante ---
    ("H.264 + AAC (MP4)", "mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p"], ["-c:a", "aac"]),
    ("H.264 + AC-3 5.1 (MKV)", "mkv", ["-c:v", "libx264", "-pix_fmt", "yuv420p"], ["-c:a", "ac3", *SON_51]),
    ("H.264 10 bits + AAC (MKV)", "mkv", ["-c:v", "libx264", "-pix_fmt", "yuv420p10le"], ["-c:a", "aac"]),
    ("H.264 4:4:4 + FLAC (MKV)", "mkv", ["-c:v", "libx264", "-pix_fmt", "yuv444p"], ["-c:a", "flac"]),
    ("HEVC + E-AC-3 5.1 (MKV)", "mkv", ["-c:v", "libx265", "-pix_fmt", "yuv420p"], ["-c:a", "eac3", *SON_51]),
    ("HEVC 10 bits + DTS 5.1 (MKV)", "mkv", ["-c:v", "libx265", "-pix_fmt", "yuv420p10le"], ["-c:a", "dca", *SON_51, *STRICT]),
    ("HEVC + TrueHD 5.1 (MKV)", "mkv", ["-c:v", "libx265", "-pix_fmt", "yuv420p"], ["-c:a", "truehd", *SON_51, *STRICT]),
    ("HEVC + AAC (MP4)", "mp4", ["-c:v", "libx265", "-pix_fmt", "yuv420p", "-tag:v", "hvc1"], ["-c:a", "aac"]),
    ("AV1 + Opus (MKV)", "mkv", ["-c:v", "libsvtav1", "-pix_fmt", "yuv420p"], ["-c:a", "libopus"]),
    ("AV1 + Opus (WebM)", "webm", ["-c:v", "libsvtav1", "-pix_fmt", "yuv420p"], ["-c:a", "libopus"]),
    ("VP9 + Opus (WebM)", "webm", ["-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p"], ["-c:a", "libopus"]),
    ("VP8 + Vorbis (WebM)", "webm", ["-c:v", "libvpx", "-pix_fmt", "yuv420p"], ["-c:a", "libvorbis"]),
    # --- Disques et télévision ---
    ("MPEG-2 + AC-3 (TS)", "ts", ["-c:v", "mpeg2video"], ["-c:a", "ac3"]),
    ("MPEG-2 + MP2 (MPG, type DVD)", "mpg", ["-c:v", "mpeg2video"], ["-c:a", "mp2"]),
    ("MPEG-2 + PCM (VOB)", "vob", ["-c:v", "mpeg2video"], ["-c:a", "pcm_s16be", "-ar", "48000"]),
    ("H.264 + DTS 5.1 (M2TS, type Blu-ray)", "m2ts", ["-c:v", "libx264", "-pix_fmt", "yuv420p"], ["-c:a", "dca", *SON_51, *STRICT]),
    ("H.264 + TrueHD 5.1 (MKV, type Blu-ray)", "mkv", ["-c:v", "libx264", "-pix_fmt", "yuv420p"], ["-c:a", "truehd", *SON_51, *STRICT]),
    ("H.264 entrelacé + AC-3 (TS, type TNT)", "ts", ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-flags", "+ilme+ildct"], ["-c:a", "ac3"]),
    # --- Anciens fichiers ---
    ("Xvid + MP3 (AVI)", "avi", ["-c:v", "libxvid"], ["-c:a", "libmp3lame"]),
    ("DivX 3 + MP3 (AVI)", "avi", ["-c:v", "msmpeg4"], ["-c:a", "libmp3lame"]),
    ("MPEG-4 + AC-3 (AVI)", "avi", ["-c:v", "mpeg4"], ["-c:a", "ac3"]),
    ("WMV + WMA (WMV)", "wmv", ["-c:v", "wmv2"], ["-c:a", "wmav2"]),
    ("FLV + MP3 (FLV)", "flv", ["-c:v", "flv", "-ar", "44100"], ["-c:a", "libmp3lame", "-ar", "44100"]),
    ("H.263 + AAC (3GP, vieux téléphone)", "3gp", ["-c:v", "h263", "-s", "352x288"], ["-c:a", "aac"]),
    ("Theora + Vorbis (OGV)", "ogv", ["-c:v", "libtheora"], ["-c:a", "libvorbis"]),
    ("MJPEG + PCM (AVI, appareil photo)", "avi", ["-c:v", "mjpeg", "-pix_fmt", "yuvj420p"], ["-c:a", "pcm_s16le"]),
    ("MJPEG + PCM (MOV, appareil photo)", "mov", ["-c:v", "mjpeg", "-pix_fmt", "yuvj420p"], ["-c:a", "pcm_s16le"]),
    # --- Caméras et montage ---
    ("H.264 + PCM (MOV, caméra)", "mov", ["-c:v", "libx264", "-pix_fmt", "yuv420p"], ["-c:a", "pcm_s16le"]),
    ("ProRes + PCM (MOV)", "mov", ["-c:v", "prores_ks", "-pix_fmt", "yuv422p10le"], ["-c:a", "pcm_s24le"]),
    ("DNxHD + PCM (MOV)", "mov", ["-c:v", "dnxhd", "-s", "1920x1080", "-r", "25", "-b:v", "120M", "-pix_fmt", "yuv422p"], ["-c:a", "pcm_s16le"]),
    ("H.264 + ALAC (MOV)", "mov", ["-c:v", "libx264", "-pix_fmt", "yuv420p"], ["-c:a", "alac"]),
    # --- Vidéo sans son (ne doit pas être signalée comme une panne) ---
    ("H.264 sans piste son (MP4)", "mp4", ["-c:v", "libx264", "-pix_fmt", "yuv420p"], None),
    # --- Musique ---
    ("MP3", "mp3", None, ["-c:a", "libmp3lame"]),
    ("AAC (M4A)", "m4a", None, ["-c:a", "aac"]),
    ("ALAC (M4A)", "m4a", None, ["-c:a", "alac"]),
    ("FLAC", "flac", None, ["-c:a", "flac"]),
    ("FLAC 24 bits 96 kHz", "flac", None, ["-c:a", "flac", "-sample_fmt", "s32", "-ar", "96000"]),
    ("Vorbis (OGG)", "ogg", None, ["-c:a", "libvorbis"]),
    ("Opus", "opus", None, ["-c:a", "libopus"]),
    ("WAV", "wav", None, ["-c:a", "pcm_s16le"]),
    ("AIFF", "aiff", None, ["-c:a", "pcm_s16be"]),
    ("WMA", "wma", None, ["-c:a", "wmav2"]),
    ("AC-3 5.1 brut", "ac3", None, ["-c:a", "ac3", *SON_51]),
    ("DTS 5.1 brut", "dts", None, ["-c:a", "dca", *SON_51, *STRICT]),
    ("MP2", "mp2", None, ["-c:a", "mp2"]),
    ("Matroska audio (MKA, Opus)", "mka", None, ["-c:a", "libopus"]),
]


def chemin_echantillon(indice: int, extension: str) -> Path:
    return DOSSIER_ECHANTILLONS / f"cas_{indice:02d}.{extension}"


def fabriquer(indice: int, extension: str, video: list | None, audio: list | None) -> str | None:
    """Fabrique l'échantillon s'il manque. Renvoie un message si ffmpeg échoue."""
    sortie = chemin_echantillon(indice, extension)
    if sortie.exists() and sortie.stat().st_size > 0:
        return None
    commande = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    if video is not None:
        commande += ["-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=25:duration={DUREE_ECHANTILLON_S}"]
    if audio is not None:
        commande += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={DUREE_ECHANTILLON_S}"]
    commande += (video or []) + (audio or []) + [str(sortie)]
    resultat = subprocess.run(commande, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if resultat.returncode != 0:
        sortie.unlink(missing_ok=True)
        lignes = resultat.stderr.strip().splitlines()
        return lignes[-1] if lignes else "ffmpeg a échoué"
    return None


def lire(chemin: Path) -> dict:
    """Fait lire le fichier par libmpv, sans fenêtre ni carte son, et relève ce qui a été décodé."""
    # Sorties nulles : on mesure le décodage, pas l'affichage. Vitesse x4 pour raccourcir le banc.
    lecteur = mpv.MPV(vo="null", ao="null", speed=4, hwdec="no")
    releve = {"images": 0, "son_s": 0.0, "codec_video": None, "codec_son": None, "canaux": None}
    try:
        lecteur.play(str(chemin))
        echeance = time.monotonic() + DELAI_MAX_LECTURE_S
        while time.monotonic() < echeance:
            time.sleep(0.05)
            releve["images"] = max(releve["images"], lecteur.estimated_frame_number or 0)
            releve["son_s"] = max(releve["son_s"], lecteur.audio_pts or 0.0)
            releve["codec_video"] = lecteur.video_format or releve["codec_video"]
            releve["codec_son"] = lecteur.audio_codec_name or releve["codec_son"]
            parametres = lecteur.audio_params
            if parametres:
                releve["canaux"] = parametres.get("channel-count")
            if lecteur.idle_active or lecteur.eof_reached:
                break
    finally:
        lecteur.terminate()
    return releve


def verdict(video_attendue: bool, son_attendu: bool, releve: dict) -> str:
    image_ok = releve["images"] >= IMAGES_MINIMUM
    son_ok = releve["son_s"] >= SON_MINIMUM_S
    if video_attendue and not image_ok and son_attendu and not son_ok:
        return "ÉCHEC : rien n'est lu"
    if video_attendue and not image_ok:
        return "ÉCHEC : pas d'image"
    if son_attendu and not son_ok:
        return "ÉCHEC : pas de son"
    return "OK"


def main() -> int:
    DOSSIER_ECHANTILLONS.mkdir(exist_ok=True)
    lignes = ["| Format | Verdict | Image lue | Son lu |", "|---|---|---|---|"]
    echecs, non_fabriques = 0, 0
    for indice, (nom, extension, video, audio) in enumerate(CAS):
        erreur = fabriquer(indice, extension, video, audio)
        if erreur:
            non_fabriques += 1
            lignes.append(f"| {nom} | non testé (échantillon non fabriqué : {erreur[:60]}) | | |")
            continue
        releve = lire(chemin_echantillon(indice, extension))
        resultat = verdict(video is not None, audio is not None, releve)
        echecs += resultat != "OK"
        image = f"{releve['codec_video']}, {releve['images']} images" if video else "sans objet"
        son = f"{releve['codec_son']}, {releve['canaux']} canaux, {releve['son_s']:.1f} s" if audio else "sans objet"
        lignes.append(f"| {nom} | {resultat} | {image} | {son} |")
        print(f"{resultat:<24} {nom}", flush=True)
    testes = len(CAS) - non_fabriques
    bilan = f"{testes - echecs} formats lus sur {testes} testés ; {non_fabriques} non testés."
    FICHIER_RESULTATS.write_text(f"# Compatibilité des formats avec libmpv\n\n{bilan}\n\n" + "\n".join(lignes) + "\n", "utf-8")
    print(bilan)
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
