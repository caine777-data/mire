"""
Réseau local : trouver les postes qui partagent des fichiers (NAS, autre
ordinateur), lister leurs partages, dire si une source répond, et réveiller
un poste endormi.

Tout ce qui interroge le réseau tourne en fil de fond : un poste éteint met
plusieurs secondes à ne pas répondre et l'interface ne doit pas se figer.

Recherche des postes : on frappe à la porte du partage de fichiers (port 445)
de chaque adresse du réseau local. C'est plus fiable que l'annonce de Windows
(« net view » sans nom), souvent vide sur les versions récentes, et la même
méthode vaut sur Mac.
"""

import os
import re
import socket
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal, Slot

PORT_PARTAGE = 445            # SMB, le partage de fichiers de Windows, des NAS et de Samba
DELAI_PORTE_S = 0.4           # sur un réseau local, une porte ouverte répond en quelques millisecondes
DELAI_COMMANDE_S = 12
PORT_REVEIL = 9               # port habituel du « paquet magique » Wake-on-LAN
EN_PARALLELE = 64
# Lignes « nom   Disque   remarque » de net view (le mot change avec la langue de Windows), ou de smbutil sur Mac.
_PARTAGE = re.compile(r"^(.+?)\s{2,}(?:Disque|Disk)\b", re.M)
_MAC = re.compile(r"(?:[0-9a-f]{1,2}[:-]){5}[0-9a-f]{1,2}", re.I)
_CHEMIN_RESEAU = re.compile(r"^(?://|\\\\)([^/\\]+)")


def _commande(*arguments: str) -> str:
    """Sortie d'une commande du système, ou chaîne vide si elle échoue ou tarde trop."""
    try:
        resultat = subprocess.run(
            arguments, capture_output=True, timeout=DELAI_COMMANDE_S,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
    except (subprocess.TimeoutExpired, OSError):
        return ""
    if resultat.returncode != 0:
        return ""
    # La console de Windows répond dans sa page de codes historique, pas en UTF-8.
    return resultat.stdout.decode("oem" if sys.platform == "win32" else "utf-8", errors="replace")


def adresse_locale() -> str:
    """Adresse de ce poste sur le réseau local, ou chaîne vide hors réseau."""
    # Une « connexion » UDP n'envoie rien : elle fait seulement choisir au système la carte réseau utilisée.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as prise:
        try:
            prise.connect(("192.0.2.1", 9))
            return prise.getsockname()[0]
        except OSError:
            return ""


def _porte_ouverte(adresse: str) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as prise:
        prise.settimeout(DELAI_PORTE_S)
        return prise.connect_ex((adresse, PORT_PARTAGE)) == 0


def _nom_du_poste(adresse: str) -> str:
    try:
        return socket.gethostbyaddr(adresse)[0].split(".")[0]
    except OSError:
        return ""


def postes_qui_partagent() -> list[dict]:
    """Postes du réseau local (les 254 adresses voisines) dont le partage de fichiers répond."""
    locale = adresse_locale()
    if not locale or locale.startswith("127."):
        return []
    base = locale.rsplit(".", 1)[0]
    voisines = [f"{base}.{n}" for n in range(1, 255) if f"{base}.{n}" != locale]
    with ThreadPoolExecutor(EN_PARALLELE) as groupe:
        ouvertes = [a for a, ouverte in zip(voisines, groupe.map(_porte_ouverte, voisines)) if ouverte]
        noms = list(groupe.map(_nom_du_poste, ouvertes))
    return [{"adresse": a, "nom": n} for a, n in zip(ouvertes, noms)]


def partages_de(poste: str) -> list[str]:
    if sys.platform == "win32":
        sortie = _commande("net", "view", "\\\\" + poste)
    else:
        # TODO: non essayé sur un vrai Mac. « -g » : en invité ; un NAS qui exige un compte ne répondra pas ici.
        sortie = _commande("smbutil", "view", "-g", "//" + poste)
    return [p.strip() for p in _PARTAGE.findall(sortie)]


def hote_de(chemin: str) -> str:
    """Nom ou adresse du poste d'un chemin réseau (« //nas/video »), chaîne vide pour un disque local."""
    trouve = _CHEMIN_RESEAU.match(chemin)
    return trouve.group(1) if trouve else ""


def adresse_materielle(hote: str) -> str:
    """Adresse matérielle (MAC) d'un poste qui vient de répondre, lue dans la table du système. Vide si inconnue."""
    try:
        adresse = socket.gethostbyname(hote)
    except OSError:
        return ""
    for ligne in _commande("arp", "-a").splitlines():
        # L'adresse doit être un mot entier de la ligne : « 192.168.1.2 » ne doit pas reconnaître « 192.168.1.20 ».
        if re.search(rf"(?<![\d.]){re.escape(adresse)}(?![\d.])", ligne) and (mac := _MAC.search(ligne)):
            return ":".join(octet.zfill(2) for octet in re.split("[:-]", mac.group(0).lower()))
    return ""


def paquet_de_reveil(mac: str) -> bytes:
    """Paquet magique Wake-on-LAN : six octets à 255, puis l'adresse matérielle répétée seize fois."""
    octets = bytes.fromhex(mac.replace(":", "").replace("-", ""))
    if len(octets) != 6:
        raise ValueError(f"Adresse matérielle invalide : {mac}")
    return b"\xff" * 6 + octets * 16


def reveiller(mac: str) -> None:
    paquet = paquet_de_reveil(mac)
    locale = adresse_locale()
    # Diffusion générale, et diffusion du réseau local : certaines box ne relaient que la seconde.
    cibles = {"255.255.255.255"} | ({locale.rsplit(".", 1)[0] + ".255"} if locale else set())
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as prise:
        prise.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for cible in cibles:
            prise.sendto(paquet, (cible, PORT_REVEIL))


class Reseau(QObject):
    """Exposé à QML sous le nom « reseau »."""

    postesTrouves = Signal(list)                 # [{adresse, nom}]
    partagesTrouves = Signal(str, list)          # poste, noms de ses partages de fichiers
    etatsTrouves = Signal("QVariantMap")         # chemin d'une source -> {joignable, hote, mac}

    @staticmethod
    def _en_fond(travail) -> None:
        threading.Thread(target=travail, daemon=True).start()

    @Slot()
    def chercherPostes(self) -> None:
        self._en_fond(lambda: self.postesTrouves.emit(postes_qui_partagent()))

    @Slot(str)
    def chercherPartages(self, poste: str) -> None:
        poste = poste.strip().strip("\\/")
        if poste:
            self._en_fond(lambda: self.partagesTrouves.emit(poste, partages_de(poste)))

    @Slot(list)
    def verifierSources(self, chemins: list) -> None:
        """Dit pour chaque source si elle répond ; pour un poste du réseau qui répond, relève son adresse matérielle."""
        def verifier() -> None:
            etats = {}
            for chemin in chemins:
                hote = hote_de(chemin)
                joignable = os.path.isdir(chemin)
                etats[chemin] = {"joignable": joignable, "hote": hote, "mac": adresse_materielle(hote) if hote and joignable else ""}
            self.etatsTrouves.emit(etats)
        self._en_fond(verifier)

    @Slot(str, result=bool)
    def reveiller(self, mac: str) -> bool:
        try:
            reveiller(mac)
        except (OSError, ValueError):
            return False
        return True
