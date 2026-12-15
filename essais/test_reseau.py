"""
Essais de la lecture des partages montés sur un Mac (reseau.py), sans réseau ni Mac.

La sortie de « mount » est fournie en texte : on vérifie ce que Mire en comprend.
Le montage lui-même (osascript) ne peut s'essayer que sur un vrai Mac.

Lancement : python test_reseau.py   (code de sortie 1 si un cas échoue)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire.reseau import montages_smb, ouvrir_partage, partage_de_la_source, point_de_montage  # noqa: E402

# Forme des lignes de « mount » sur macOS : un disque local, un partage ouvert avec un compte, un autre
# en invité annoncé par Bonjour, un troisième dont le nom contient une espace.
SORTIE_MOUNT = """\
/dev/disk3s1s1 on / (apfs, sealed, local, read-only, journaled)
//cedric@nas-salon/video on /Volumes/video (smbfs, nodev, nosuid, mounted by cedric)
//guest:@raspberrypi._smb._tcp.local/Films on /Volumes/Films (smbfs, nodev, nosuid, mounted by cedric)
//pi@192.168.1.50/Mes%20series on /Volumes/Mes series (smbfs, nodev, nosuid, mounted by cedric)
"""


def main() -> int:
    montages = montages_smb(SORTIE_MOUNT)
    cas = [
        ("trois partages lus, le disque local ignoré", [m["point"] for m in montages],
         ["/Volumes/video", "/Volumes/Films", "/Volumes/Mes series"]),
        ("l'adresse garde le compte", montages[0]["adresse"], "smb://cedric@nas-salon/video"),
        ("l'adresse ne garde rien après le compte", montages[1]["adresse"], "smb://guest@raspberrypi._smb._tcp.local/Films"),
        ("le nom du partage est décodé", montages[2]["partage"], "Mes series"),
        ("poste reconnu par son nom", point_de_montage(montages, "NAS-SALON", "video"), "/Volumes/video"),
        ("poste annoncé par Bonjour", point_de_montage(montages, "raspberrypi", "films"), "/Volumes/Films"),
        ("poste nommé autrement, partage unique", point_de_montage(montages, "pi.local", "Mes series"), "/Volumes/Mes series"),
        ("partage non monté", point_de_montage(montages, "nas-salon", "musique"), ""),
        ("source dans un partage", partage_de_la_source(montages, "/Volumes/Films/Aventure"), "smb://guest@raspberrypi._smb._tcp.local/Films"),
        ("source à la racine du partage", partage_de_la_source(montages, "/Volumes/video"), "smb://cedric@nas-salon/video"),
        ("dossier voisin de même début", partage_de_la_source(montages, "/Volumes/video2/x"), ""),
        ("disque local", partage_de_la_source(montages, "/Users/cedric/Movies"), ""),
    ]
    if sys.platform == "win32":
        # Sous Windows, rien à monter : le sélecteur s'ouvre sur l'adresse du partage.
        cas.append(("Windows : adresse du partage", ouvrir_partage("nas", "Mes series"), ("file://nas/Mes%20series", "")))
    echecs = 0
    for nom, obtenu, attendu in cas:
        if obtenu != attendu:
            echecs += 1
            print(f"ÉCHEC  {nom}\n   attendu {attendu!r}\n   obtenu  {obtenu!r}")
    print(f"{len(cas) - echecs} cas conformes sur {len(cas)}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
