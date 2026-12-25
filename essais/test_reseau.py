"""
Essais de reseau.py, sans réseau ni Mac : partages montés sur un Mac, et recherche des dossiers partagés.

La sortie de « mount » est fournie en texte, les appareils sont inventés : on vérifie ce que Mire en comprend.
Le montage lui-même (osascript) ne peut s'essayer que sur un vrai Mac.

Lancement : python test_reseau.py   (code de sortie 1 si un cas échoue)
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire import reseau  # noqa: E402
from mire.reseau import montages_smb, ouvrir_partage, partage_de_la_source, point_de_montage  # noqa: E402

# Forme des lignes de « mount » sur macOS : un disque local, un partage ouvert avec un compte, un autre
# en invité annoncé par Bonjour, un troisième dont le nom contient une espace.
SORTIE_MOUNT = """\
/dev/disk3s1s1 on / (apfs, sealed, local, read-only, journaled)
//cedric@nas-salon/video on /Volumes/video (smbfs, nodev, nosuid, mounted by cedric)
//guest:@raspberrypi._smb._tcp.local/Films on /Volumes/Films (smbfs, nodev, nosuid, mounted by cedric)
//pi@192.168.1.50/Mes%20series on /Volumes/Mes series (smbfs, nodev, nosuid, mounted by cedric)
"""


# Ce que Windows répond d'un poste : des nombres, les mêmes dans toutes les langues. Deux dossiers, un dossier caché,
# une imprimante, et les deux partages d'administration que tout poste annonce.
PARTAGES_WINDOWS = [("Films", 0), ("Vidéos perso", 0), ("Caché$", 0), ("Imprimante", 1), ("C$", 0x80000000), ("IPC$", 0x80000003)]
# « smbutil view », sur Mac.
SMBUTIL = """\
Share                                           Type    Comments
-------------------------------
Films                                           Disk
Mes series                                      Disk    Bureau
IPC$                                            Pipe

3 shares listed
"""


def reponse_de_windows(code: int, partages: list[tuple[str, int]]) -> tuple[list[str], bool]:
    reseau._partages_windows = lambda poste: (code, partages)
    return sous_le_systeme("win32")


def reponse_du_mac(reussie: bool, sortie: str, erreur: str) -> tuple[list[str], bool]:
    reseau._executer = lambda *arguments, **options: (reussie, sortie, erreur)
    return sous_le_systeme("darwin")


def sous_le_systeme(systeme: str) -> tuple[list[str], bool]:
    vrai, sys.platform = sys.platform, systeme
    try:
        return reseau.lire_partages("NAS")
    finally:
        sys.platform = vrai


def cas_de_la_recherche() -> list[tuple]:
    """Appareils inventés : un ouvert, un fermé, un connu de la box sous un nom que le partage ignore, un muet."""
    vrais = {nom: getattr(reseau, nom) for nom in ("_executer", "_partages_windows", "adresses_qui_partagent", "_nom_du_poste", "lire_partages", "DELAI_DOSSIERS_S")}
    lancees = []
    try:
        cas = [
            ("Windows : dossiers seuls, ni caché, ni imprimante, ni administration", reponse_de_windows(0, PARTAGES_WINDOWS), (["Films", "Vidéos perso"], False)),
            ("accès refusé : un mot de passe est demandé", reponse_de_windows(5, []), ([], True)),
            ("invité refusé", reponse_de_windows(1272, []), ([], True)),
            ("appareil introuvable : pas un refus", reponse_de_windows(53, []), ([], False)),
            ("Mac : dossiers seuls", reponse_du_mac(True, SMBUTIL, ""), (["Films", "Mes series"], False)),
            ("Mac : un mot de passe est demandé", reponse_du_mac(False, "", "smbutil: server rejected the connection: Authentication error"), ([], True)),
        ]
        if sys.platform == "win32":
            # Le vrai appel de Windows, sur ce poste-ci : il répond ou refuse selon ses réglages, mais il répond.
            code, partages = vrais["_partages_windows"]("localhost")
            cas.append(("le vrai appel répond", isinstance(code, int) and all(isinstance(nom, str) and isinstance(genre, int) for nom, genre in partages), True))
            cas.append(("un appareil qui n'existe pas donne une erreur", vrais["_partages_windows"]("poste-inexistant.invalid")[0] != 0, True))
        reseau._executer = lambda *arguments, **options: lancees.append(arguments) or (False, "", "")
        noms = {"192.0.2.1": "OUVERT", "192.0.2.2": "FERME", "192.0.2.3": "nom-de-la-box", "192.0.2.4": "MUET", "192.0.2.5": "x & calc"}
        reponses = {"OUVERT": (["Films", "Séries"], False), "FERME": ([], True), "192.0.2.3": (["Vidéos"], False)}

        def lire(poste: str) -> tuple[list[str], bool]:
            lancees.append(poste)
            if poste == "MUET":
                time.sleep(1.5)
            return reponses.get(poste, ([], False))

        reseau.adresses_qui_partagent = lambda: list(noms)
        reseau._nom_du_poste = noms.get
        reseau.lire_partages = lire
        reseau.DELAI_DOSSIERS_S = 0.5
        depart = time.monotonic()
        dossiers, fermes = reseau.dossiers_partages()
        duree = time.monotonic() - depart
        return cas + [
            ("dossiers de tous les appareils, le bon nom gardé", [(d["poste"], d["partage"]) for d in dossiers],
             [("OUVERT", "Films"), ("OUVERT", "Séries"), ("192.0.2.3", "Vidéos")]),
            ("appareil fermé rendu à part", fermes, ["FERME"]),
            ("un appareil muet ne retient pas les autres", duree < 1.2, True),
            ("un nom douteux n'est jamais passé à une commande", "x & calc" in lancees, False),
            ("ni ouvert dans l'Explorateur", reseau.ouvrir_poste("x & calc") or reseau.ouvrir_poste("/e,C:"), False),
        ]
    finally:
        for nom, vrai in vrais.items():
            setattr(reseau, nom, vrai)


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
        ("poste d'une source montée, pour le réveiller", [reseau.poste_du_partage(m["adresse"]) for m in montages],
         ["nas-salon", "raspberrypi._smb._tcp.local", "192.168.1.50"]),
        ("source dans un partage", partage_de_la_source(montages, "/Volumes/Films/Aventure"), "smb://guest@raspberrypi._smb._tcp.local/Films"),
        ("source à la racine du partage", partage_de_la_source(montages, "/Volumes/video"), "smb://cedric@nas-salon/video"),
        ("dossier voisin de même début", partage_de_la_source(montages, "/Volumes/video2/x"), ""),
        ("disque local", partage_de_la_source(montages, "/Users/cedric/Movies"), ""),
    ]
    cas += cas_de_la_recherche()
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
