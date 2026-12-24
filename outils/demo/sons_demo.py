"""
Musiques et ambiances de la vidéo de démonstration, fabriquées sur ce poste avec Stable Audio Open 1.0 par ComfyUI (port 8188).

Gratuit. Une piste déjà faite n'est pas refaite : effacer le fichier pour en changer.
Lancement : python outils/demo/sons_demo.py <dossier de sortie>
"""

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

SERVEUR = "http://127.0.0.1:8188"
REFUS = "vocals, singing, speech, low quality, distorted, silence, fade out"
# nom : (demande, durée en secondes, graine)
PISTES = {
    "musique_generique": ("Upbeat 1970s television theme, funky disco groove, slap bass, wah guitar, bright brass stabs, tight drums, catchy hook, energetic, 118 BPM, high quality", 34, 11),
    # Deuxième passe : la première version a été jugée mauvaise, l'idée du générique funk gardée. Consignes plus courtes, un seul style chacune.
    "funk_cuivres": ("Format: Band | Genre: Funk | Subgenre: 1970s TV show theme | Instruments: tight drum kit, electric bass, clavinet, horn section playing short riffs | Moods: confident, playful | BPM: 112", 34, 31),
    "funk_wah": ("Instrumental funk groove, wah wah guitar riff, round electric bass line, crisp breakbeat drums, vintage analog recording, 108 BPM", 34, 32),
    "funk_orgue": ("Instrumental soul jazz funk, Hammond organ melody, walking electric bass, congas, dry drums, 1970s library music, 110 BPM", 34, 33),
    "funk_detective": ("1970s detective series opening theme, instrumental, driving hi-hat, bass guitar ostinato, wah guitar, bold trumpet and trombone melody, 116 BPM", 34, 34),
    "funk_disco": ("Instrumental disco funk, octave bass, muted rhythm guitar, string stabs, four on the floor kick, studio recording, 116 BPM", 34, 35),
    "funk_basse": ("Solo slap bass and drums funk groove, tight pocket, dry studio sound, instrumental, 110 BPM", 34, 36),
    "musique_electro": ("Catchy modern electro pop instrumental for a tech commercial, punchy kick, plucky synth hook, warm analog bass, claps, playful, 120 BPM, high quality", 34, 12),
    "musique_chic": ("French touch filtered house loop, funky bass guitar, disco strings, filtered chords, four on the floor drums, feel good, 122 BPM, high quality", 34, 13),
    "train": ("Interior of an old train running on rails, rhythmic wheel clacks, low rumble, field recording", 8, 21),
    "vent": ("Cold arctic wind blowing over snow at night, field recording", 8, 22),
    "foret": ("Autumn forest, leaves rustling, soft footsteps on wooden bridge, few birds, field recording", 8, 23),
    "jardin": ("Family lunch outdoors in a garden, distant laughter, cutlery on plates, birds singing in summer, field recording", 10, 24),
}


def graphe(demande: str, secondes: int, graine: int, nom: str) -> dict:
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "stable-audio-open-1.0.safetensors"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "t5-base.safetensors", "type": "stable_audio"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": demande}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": REFUS}},
        "5": {"class_type": "ConditioningStableAudio", "inputs": {"positive": ["3", 0], "negative": ["4", 0], "seconds_start": 0, "seconds_total": secondes}},
        "6": {"class_type": "EmptyLatentAudio", "inputs": {"seconds": secondes, "batch_size": 1}},
        "7": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["5", 0], "negative": ["5", 1], "latent_image": ["6", 0], "seed": graine, "steps": 120, "cfg": 7,
                                                   "sampler_name": "dpmpp_3m_sde_gpu", "scheduler": "exponential", "denoise": 1}},
        "8": {"class_type": "VAEDecodeAudio", "inputs": {"samples": ["7", 0], "vae": ["1", 2]}},
        "9": {"class_type": "SaveAudio", "inputs": {"audio": ["8", 0], "filename_prefix": f"mire_demo/{nom}"}},
    }


def demander(chemin: str, corps: dict | None = None) -> dict:
    donnees = json.dumps(corps).encode() if corps is not None else None
    requete = urllib.request.Request(SERVEUR + chemin, data=donnees, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(requete, timeout=30) as reponse:
            return json.load(reponse)
    except urllib.error.HTTPError as erreur:
        raise SystemExit(erreur.read().decode()[:800]) from erreur


def main() -> int:
    sortie = Path(sys.argv[1])
    sortie.mkdir(parents=True, exist_ok=True)
    attendues = {nom: demander("/prompt", {"prompt": graphe(*piste, nom)})["prompt_id"] for nom, piste in PISTES.items() if not (sortie / f"{nom}.flac").exists()}
    for nom, numero in attendues.items():
        while not (histoire := demander(f"/history/{numero}")):
            time.sleep(1)
        sorties = histoire[numero]["outputs"]
        if "9" not in sorties:
            raise SystemExit(f"{nom} : {histoire[numero]['status']}")
        fichier = sorties["9"]["audio"][0]
        with urllib.request.urlopen(f"{SERVEUR}/view?" + urllib.parse.urlencode({"filename": fichier["filename"], "subfolder": fichier["subfolder"], "type": fichier["type"]}), timeout=30) as flux:
            (sortie / f"{nom}.flac").write_bytes(flux.read())
        print(nom, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
