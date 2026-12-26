"""
Essais de la sonde (appli/mire/sonde.py) sur de vrais fichiers audio fabriqués ici, sans ffmpeg : combien de fois
chaque morceau est ouvert, en combien de temps, ce qui en est tiré, la fermeture de mpv à la fin de la file, et une
image que le disque refuse de ranger.

Lancement : python test_sonde.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import queue
import shutil
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

import mpv  # noqa: E402
from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402

from mire import constats, sonde  # noqa: E402
from mire.constantes import EXTENSIONS_AUDIO  # noqa: E402

# Une trame MP3 de silence : MPEG 1 couche 3, 128 kb/s, 44,1 kHz, stéréo ; 417 octets pour 1152 échantillons.
TRAME_MP3 = b"\xff\xfb\x90\x00" + bytes(413)
DUREE_TRAME_S = 1152 / 44100
NB_TRAMES, NB_TRAMES_COURT = 400, 4
ECART_DUREE_S = 0.1
# Très au-dessus de ce que demande un fichier (quelques centièmes), très en dessous des 20 s d'une attente pour rien.
DELAI_RAISONNABLE_S = 3.0
OCTETS_SANS_SENS = bytes(range(256)) * 16
SANS, SANS_BIS, AVEC, COURT = "sans pochette.mp3", "sans pochette, bis.mp3", "avec pochette.mp3", "très court.mp3"
VIDE, ABIME, ABSENT = "vide.mp3", "abîmé.mp3", "absent.mp3"
# Les bons morceaux entourent les mauvais : rien d'un fichier ne doit déteindre sur le suivant. Les deux premiers ont la
# même durée, que mpv n'annonce alors pas toujours une seconde fois.
ORDRE = (SANS, SANS_BIS, VIDE, AVEC, ABIME, COURT, ABSENT, AVEC, SANS)
echecs: list[str] = []


class MpvEspionne(mpv.MPV):
    """Le vrai mpv, qui note en plus ses ouvertures de fichier et sa fermeture."""

    instances: list["MpvEspionne"] = []

    def __init__(self, *args, **options) -> None:
        super().__init__(*args, **options)
        # Une affectation ordinaire serait prise pour un réglage de mpv.
        object.__setattr__(self, "ouvertures", [])
        object.__setattr__(self, "fermee", False)
        object.__setattr__(self, "ytdl_a_la_fin", None)
        self.register_event_callback(self._noter)
        self.instances.append(self)

    def _noter(self, evenement) -> None:
        if evenement.event_id.value == mpv.MpvEventID.START_FILE:
            self.ouvertures.append(time.monotonic())

    def terminate(self) -> None:
        if not self.fermee:
            object.__setattr__(self, "ytdl_a_la_fin", lire_ytdl(self))
            object.__setattr__(self, "fermee", True)
            super().terminate()


def lire_ytdl(lecteur: mpv.MPV) -> bool:
    """L'option « ytdl » de ce mpv ; faux si sa compilation ne l'a pas (celle de l'appli livrée)."""
    try:
        return bool(lecteur["ytdl"])
    except AttributeError:
        return False


def controler(nom: str, vrai: bool) -> None:
    print(("  ok   " if vrai else "  ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def etiquettes_id3(titre: str, image: bytes = b"") -> bytes:
    """Un en-tête ID3v2.3 : le titre et, si elle est donnée, la pochette rangée dans le morceau."""
    def cadre(nom: bytes, contenu: bytes) -> bytes:
        return nom + len(contenu).to_bytes(4, "big") + bytes(2) + contenu

    corps = cadre(b"TIT2", b"\x00" + titre.encode("latin-1"))
    if image:
        # Encodage latin-1, type MIME, 3 = « pochette avant », description vide, puis l'image.
        corps += cadre(b"APIC", b"\x00image/jpeg\x00\x03\x00" + image)
    # La taille d'ID3v2 s'écrit sur quatre octets de sept bits utiles.
    taille = bytes((len(corps) >> decalage) & 0x7F for decalage in (21, 14, 7, 0))
    return b"ID3\x03\x00\x00" + taille + corps


def image_jpeg() -> bytes:
    image = QImage(200, 200, QImage.Format.Format_RGB32)
    image.fill(0x336699)
    octets = QByteArray()
    tampon = QBuffer(octets)
    tampon.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(tampon, "JPG")
    return bytes(octets)


def fabriquer(dossier: Path) -> None:
    son = TRAME_MP3 * NB_TRAMES
    (dossier / SANS).write_bytes(etiquettes_id3("Sans") + son)
    (dossier / SANS_BIS).write_bytes(etiquettes_id3("Bis") + son)
    (dossier / AVEC).write_bytes(etiquettes_id3("Avec", image_jpeg()) + son)
    (dossier / COURT).write_bytes(etiquettes_id3("Court") + TRAME_MP3 * NB_TRAMES_COURT)
    (dossier / VIDE).write_bytes(b"")
    (dossier / ABIME).write_bytes(OCTETS_SANS_SENS)


def sonder(dossier: Path) -> list[dict]:
    """Passe les fichiers d'ORDRE à la vraie sonde ; rend, pour chacun, ce qu'elle en a dit et ce que cela a coûté."""
    file: queue.Queue = queue.Queue()
    for nom in ORDRE:
        file.put(str(dossier / nom))
    file.put(None)
    vignettes = dossier / "vignettes"
    vignettes.mkdir()
    lus: list[dict] = []

    def au_debut() -> None:
        lus.append({"debut": time.monotonic(), "titre": ""})

    def sur_fin(chemin: str, vignette: str, duree: float, constat: str) -> None:
        # L'image est relue sur-le-champ : un morceau repassé plus loin l'écrasera.
        entiere = bool(vignette) and not QImage(vignette).isNull()
        lus[-1] |= {"nom": Path(chemin).name, "image": entiere, "duree": duree, "constat": constat, "temps": time.monotonic() - lus[-1]["debut"]}

    sonde.sonder(file, vignettes, EXTENSIONS_AUDIO, au_debut=au_debut, sur_morceau=lambda _chemin, e: lus[-1].update(titre=e.get("titre", "")),
                 sur_tournage=lambda *_: None, sur_fin=sur_fin)
    return lus


def controler_refus(dossier: Path) -> None:
    """Disque plein ou antivirus : la première pochette ne peut pas être rangée. Les morceaux suivants le sont quand même."""
    file: queue.Queue = queue.Queue()
    for nom in (AVEC, SANS, "autre.mp3"):
        file.put(str(dossier / nom))
    file.put(None)
    shutil.copy(dossier / AVEC, dossier / "autre.mp3")
    vignettes = dossier / "vignettes du refus"
    vignettes.mkdir()
    lus: list[tuple[str, bool]] = []
    abandons: list[str] = []
    deplacer, refus = shutil.move, [OSError(28, "Plus de place sur le disque")]

    def deplacer_ou_refuser(source, destination):
        if refus:
            raise refus.pop()
        return deplacer(source, destination)

    shutil.move = deplacer_ou_refuser
    try:
        sonde.sonder(file, vignettes, EXTENSIONS_AUDIO, au_debut=lambda: None, sur_morceau=lambda *_: None, sur_tournage=lambda *_: None,
                     sur_fin=lambda chemin, vignette, _duree, _constat: lus.append((Path(chemin).name, bool(vignette))),
                     sur_abandon=lambda chemin: abandons.append(Path(chemin).name))
    except OSError as erreur:
        print(f"         la sonde s'est arrêtée : {erreur}")
    finally:
        shutil.move = deplacer
    controler(f"une image refusée par le disque n'arrête pas les suivantes ({lus})", lus == [(SANS, False), ("autre.mp3", True)])
    controler("le fichier manqué est rendu à part, pour être repris au lancement suivant", abandons == [AVEC])


def main() -> int:
    dossier = Path(tempfile.mkdtemp(prefix="mire_sonde_"))
    vrai_mpv, mpv.MPV = mpv.MPV, MpvEspionne
    try:
        fabriquer(dossier)
        lus = sonder(dossier)
        espion = MpvEspionne.instances[0]
        controler("un résultat par fichier, dans l'ordre", tuple(lu["nom"] for lu in lus) == ORDRE)
        controler("aucun fichier ne fait attendre, même vide, abîmé ou absent : "
                  + ", ".join(f"{lu['nom']} {lu['temps']:.2f} s" for lu in lus), all(lu["temps"] < DELAI_RAISONNABLE_S for lu in lus))
        controler(f"chaque morceau est ouvert une seule fois ({len(espion.ouvertures)} ouvertures pour {len(ORDRE)} fichiers)",
                  len(espion.ouvertures) == len(ORDRE))

        entiers = [lu for lu in lus if lu["nom"] in (SANS, SANS_BIS, AVEC)]
        controler("la durée est lue, même égale à celle du morceau d'avant",
                  all(abs(lu["duree"] - NB_TRAMES * DUREE_TRAME_S) < ECART_DUREE_S for lu in entiers))
        controler("un morceau de quelques centièmes de seconde a sa durée",
                  all(0 < lu["duree"] < 1 for lu in lus if lu["nom"] == COURT))
        controler("la pochette est tirée, entière, et de ce seul morceau", all(lu["image"] == (lu["nom"] == AVEC) for lu in lus))
        controler("les étiquettes sont lues", [lu["titre"] for lu in entiers] == ["Sans", "Bis", "Avec", "Avec", "Sans"])
        controler("les bons morceaux n'ont pas de constat", all(lu["constat"] == "" for lu in lus if lu["nom"] in (SANS, SANS_BIS, AVEC, COURT)))
        constat = {lu["nom"]: lu["constat"] for lu in lus}
        controler("vide, abîmé, absent : trois constats distincts",
                  (constat[VIDE], constat[ABIME], constat[ABSENT]) == (constats.VIDE, constats.ILLISIBLE, constats.INCONNU))
        controler("rien d'un bon morceau ne passe à un mauvais", all(lu["duree"] == 0 and not lu["titre"] for lu in lus if lu["nom"] in (VIDE, ABIME, ABSENT)))

        controler("mpv est fermé à la fin de la file", espion.fermee)
        espion.terminate()      # sans effet si la sonde l'a fait ; sinon lit « ytdl » pour le contrôle suivant
        controler("la sonde n'appelle pas youtube-dl", espion.ytdl_a_la_fin is False)
        controler_refus(dossier)
    finally:
        mpv.MPV = vrai_mpv
        shutil.rmtree(dossier, ignore_errors=True)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
