"""
Fabrique une courte vidéo pour les essais qui ont besoin d'un vrai fichier : une image unie qui change, et un son.

Écrite octet par octet, sans ffmpeg ni encodeur de mpv : la libmpv livrée avec Mire et les machines de GitHub n'en ont pas forcément.
C'est un AVI sans compression, le conteneur le plus simple que mpv sache lire et parcourir. Il porte l'extension qu'on lui donne :
mpv reconnaît le contenu, Mire l'extension.
"""

import math
import struct
from pathlib import Path

LARGEUR, HAUTEUR = 64, 36
IMAGES_PAR_S = 5
ECHANTILLONS_PAR_S = 8000       # un sifflement suffit ; en mono, seize bits
NOTE_HZ = 440
AMPLITUDE = 6000
IMAGE_CLE = 0x10                # AVIIF_KEYFRAME : chaque image se lit seule, mpv peut sauter partout
AVEC_INDEX = 0x10               # AVIF_HASINDEX
OCTETS_PAR_IMAGE = LARGEUR * HAUTEUR * 3


def _bloc(nom: bytes, contenu: bytes) -> bytes:
    """Un bloc RIFF : nom, taille, contenu, complété à une longueur paire."""
    return nom + struct.pack("<I", len(contenu)) + contenu + b"\0" * (len(contenu) % 2)


def _liste(nom: bytes, *blocs: bytes) -> bytes:
    return _bloc(b"LIST", nom + b"".join(blocs))


def _entetes(nombre: int) -> bytes:
    """Les en-têtes de l'AVI : le fichier, puis la piste d'image, puis celle de son."""
    son_par_s = ECHANTILLONS_PAR_S * 2
    fichier = struct.pack("<14I", 1_000_000 // IMAGES_PAR_S, 0, 0, AVEC_INDEX, nombre, 0, 2, OCTETS_PAR_IMAGE, LARGEUR, HAUTEUR, 0, 0, 0, 0)
    piste_image = struct.pack("<4s4sIHHIIIIIIII4H", b"vids", b"DIB ", 0, 0, 0, 0, 1, IMAGES_PAR_S, 0, nombre, OCTETS_PAR_IMAGE, 0, 0, 0, 0, LARGEUR, HAUTEUR)
    forme_image = struct.pack("<IiiHHIIiiII", 40, LARGEUR, HAUTEUR, 1, 24, 0, OCTETS_PAR_IMAGE, 0, 0, 0, 0)
    piste_son = struct.pack("<4s4sIHHIIIIIIII4H", b"auds", b"\0" * 4, 0, 0, 0, 0, 2, son_par_s, 0, nombre * ECHANTILLONS_PAR_S // IMAGES_PAR_S, son_par_s, 0, 2, 0, 0, 0, 0)
    forme_son = struct.pack("<HHIIHHH", 1, 1, ECHANTILLONS_PAR_S, son_par_s, 2, 16, 0)
    return _liste(b"hdrl", _bloc(b"avih", fichier), _liste(b"strl", _bloc(b"strh", piste_image), _bloc(b"strf", forme_image)),
                  _liste(b"strl", _bloc(b"strh", piste_son), _bloc(b"strf", forme_son)))


def petite_video(destination: Path, duree_s: int = 10) -> Path:
    """Écrit la vidéo à cet endroit et rend son chemin. Dix secondes pèsent environ 500 Ko."""
    nombre = duree_s * IMAGES_PAR_S
    par_image = ECHANTILLONS_PAR_S // IMAGES_PAR_S
    onde = [round(AMPLITUDE * math.sin(2 * math.pi * NOTE_HZ * n / ECHANTILLONS_PAR_S)) for n in range(par_image)]
    son = struct.pack(f"<{par_image}h", *onde)      # NOTE_HZ × 1/IMAGES_PAR_S est entier : chaque morceau s'enchaîne sans claquement
    blocs, index, place = [], [], 4                  # les places de l'index se comptent depuis le nom « movi »
    for rang in range(nombre):
        teinte = 40 + 200 * rang // nombre
        for nom, contenu in ((b"00db", bytes((teinte, 120, 255 - teinte)) * (LARGEUR * HAUTEUR)), (b"01wb", son)):
            blocs.append(_bloc(nom, contenu))
            index.append(struct.pack("<4sIII", nom, IMAGE_CLE, place, len(contenu)))
            place += len(blocs[-1])
    destination.write_bytes(_bloc(b"RIFF", b"AVI " + _entetes(nombre) + _liste(b"movi", *blocs) + _bloc(b"idx1", b"".join(index))))
    return destination
