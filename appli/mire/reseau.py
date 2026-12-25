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
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from urllib.parse import quote, unquote

from PySide6.QtCore import QObject, QUrl, Signal, Slot

from mire.langue import tr

PORT_PARTAGE = 445            # SMB, le partage de fichiers de Windows, des NAS et de Samba
DELAI_PORTE_S = 0.4           # sur un réseau local, une porte ouverte répond en quelques millisecondes
DELAI_COMMANDE_S = 12
DELAI_DOSSIERS_S = 20         # pour lire les dossiers de tous les appareils trouvés ; passé ce délai, on montre ce qui a répondu
DELAI_MONTAGE_S = 120         # le système peut demander un identifiant : on laisse le temps de le saisir
PORT_REVEIL = 9               # port habituel du « paquet magique » Wake-on-LAN
EN_PARALLELE = 64
# Lignes « nom   Disk   remarque » de smbutil, sur Mac. Windows répond par nombres (voir _partages_windows).
_PARTAGE_MAC = re.compile(r"^(.+?)\s{2,}Disk\b", re.M)
# Un nom d'appareil vient du réseau : on ne le passe à une commande que s'il a la forme d'un nom ou d'une adresse.
_NOM_SUR = re.compile(r"\w[\w.-]*")
# Réponses de Windows qu'un compte lèverait : accès refusé, mot de passe refusé, invité refusé par le poste,
# compte inconnu, compte sans droit d'ouvrir la session.
REFUS_WINDOWS = {5, 86, 1272, 1326, 1327}
PARTAGE_DE_FICHIERS = 0       # STYPE_DISKTREE ; les partages d'administration y ajoutent un bit, les imprimantes valent 1
NIVEAU_NOM_ET_TYPE = 1        # NetShareEnum : « SHARE_INFO_1 », le nom, le type et la remarque
SANS_LIMITE = 0xFFFFFFFF      # MAX_PREFERRED_LENGTH
_REFUS_MAC = re.compile(r"authentication error|permission denied", re.I)
_MAC = re.compile(r"(?:[0-9a-f]{1,2}[:-]){5}[0-9a-f]{1,2}", re.I)
_CHEMIN_RESEAU = re.compile(r"^(?://|\\\\)([^/\\]+)")
# Ligne de « mount » sur Mac : « //compte@poste/partage on /Volumes/partage (smbfs, …) ».
_MONTAGE_SMB = re.compile(r"^//(?:([^@/]*)@)?([^/]+)/(.+?) on (/.+?) \(smbfs\b", re.M)


def _executer(*arguments: str, delai_s: float = DELAI_COMMANDE_S) -> tuple[bool, str, str]:
    """Lance une commande du système : (réussie, sortie, message d'erreur). Tout est vide si elle manque ou tarde trop."""
    try:
        resultat = subprocess.run(
            arguments, capture_output=True, timeout=delai_s,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
    except (subprocess.TimeoutExpired, OSError):
        return False, "", ""
    # La console de Windows répond dans sa page de codes historique, pas en UTF-8.
    codage = "oem" if sys.platform == "win32" else "utf-8"
    return resultat.returncode == 0, resultat.stdout.decode(codage, errors="replace"), resultat.stderr.decode(codage, errors="replace")


def _commande(*arguments: str, delai_s: float = DELAI_COMMANDE_S) -> str:
    """Sortie d'une commande du système, ou chaîne vide si elle échoue ou tarde trop."""
    reussie, sortie, _ = _executer(*arguments, delai_s=delai_s)
    return sortie if reussie else ""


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


def adresses_qui_partagent() -> list[str]:
    """Adresses du réseau local (les 254 voisines) dont le partage de fichiers répond."""
    locale = adresse_locale()
    if not locale or locale.startswith("127."):
        return []
    base = locale.rsplit(".", 1)[0]
    voisines = [f"{base}.{n}" for n in range(1, 255) if f"{base}.{n}" != locale]
    with ThreadPoolExecutor(EN_PARALLELE) as groupe:
        return [a for a, ouverte in zip(voisines, groupe.map(_porte_ouverte, voisines)) if ouverte]


def postes_qui_partagent() -> list[dict]:
    """Postes du réseau local dont le partage de fichiers répond : [{adresse, nom}]."""
    ouvertes = adresses_qui_partagent()
    with ThreadPoolExecutor(EN_PARALLELE) as groupe:
        return [{"adresse": a, "nom": n} for a, n in zip(ouvertes, groupe.map(_nom_du_poste, ouvertes))]


def _partages_windows(poste: str) -> tuple[int, list[tuple[str, int]]]:
    """Ce que ce poste partage, demandé à Windows : (code d'erreur, 0 si tout va bien ; [(nom, type)]).

    Par l'appel du système et non par « net view » : sa réponse est écrite dans la langue de Windows (« Disque »,
    « Platte », « Disco »…), et Mire ne trouvait aucun partage sur un Windows allemand ou espagnol.
    """
    import ctypes
    from ctypes import wintypes

    class Partage(ctypes.Structure):
        _fields_ = [("nom", wintypes.LPWSTR), ("type", wintypes.DWORD), ("remarque", wintypes.LPWSTR)]

    netapi = ctypes.WinDLL("netapi32")
    liste, lus, total = ctypes.POINTER(Partage)(), wintypes.DWORD(), wintypes.DWORD()
    code = netapi.NetShareEnum(ctypes.c_wchar_p("\\\\" + poste), NIVEAU_NOM_ET_TYPE, ctypes.byref(liste), wintypes.DWORD(SANS_LIMITE),
                               ctypes.byref(lus), ctypes.byref(total), None)
    if not liste:
        return code, []
    try:
        return code, [(liste[n].nom, liste[n].type) for n in range(lus.value)] if code == 0 else []
    finally:
        netapi.NetApiBufferFree(liste)


def lire_partages(poste: str) -> tuple[list[str], bool]:
    """Dossiers partagés d'un poste, et s'il refuse de les montrer sans compte (à ne pas confondre avec « aucun »)."""
    if sys.platform == "win32":
        code, partages = _partages_windows(poste)
        # Un nom finissant par « $ » est caché : Windows ne le montre pas non plus.
        return [nom for nom, genre in partages if genre == PARTAGE_DE_FICHIERS and not nom.endswith("$")], code in REFUS_WINDOWS
    # TODO: non essayé sur un vrai Mac, le message de refus non plus. « -g » : en invité ; un NAS qui exige
    # un compte ne montre pas ses dossiers ici.
    reussie, sortie, erreur = _executer("smbutil", "view", "-g", "//" + poste)
    if not reussie:
        return [], _REFUS_MAC.search(erreur) is not None
    return [p.strip() for p in _PARTAGE_MAC.findall(sortie)], False


def partages_de(poste: str) -> list[str]:
    return lire_partages(poste)[0]


def _dossiers_du_poste(adresse: str) -> tuple[str, list[str], bool]:
    """Nom qui a servi à joindre l'appareil, ses dossiers partagés, et s'il demande un mot de passe."""
    # Le nom d'abord : il se lit mieux, et il survit à un changement d'adresse. Mais celui que donne la box n'est
    # pas toujours connu du partage de fichiers : sans réponse, on essaie l'adresse.
    cibles = [cible for cible in (_nom_du_poste(adresse), adresse) if _NOM_SUR.fullmatch(cible)]
    for cible in cibles:
        noms, refuse = lire_partages(cible)
        if noms or refuse:
            return cible, noms, refuse
    return adresse, [], False


def dossiers_partages() -> tuple[list[dict], list[str]]:
    """Tous les dossiers partagés du réseau local, [{poste, partage}], et les appareils qui demandent un mot de passe."""
    adresses = adresses_qui_partagent()
    groupe = ThreadPoolExecutor(EN_PARALLELE)
    try:
        lectures = [groupe.submit(_dossiers_du_poste, adresse) for adresse in adresses]
        finies, _ = wait(lectures, timeout=DELAI_DOSSIERS_S)
    finally:
        # Sans attendre : un appareil muet ne retient pas ce que les autres ont répondu.
        groupe.shutdown(wait=False, cancel_futures=True)
    reponses = [lecture.result() for lecture in lectures if lecture in finies]
    dossiers = [{"poste": poste, "partage": nom} for poste, noms, _ in reponses for nom in noms]
    return dossiers, [poste for poste, _, refuse in reponses if refuse]


def ouvrir_poste(poste: str) -> bool:
    """Ouvre cet appareil dans l'Explorateur ou le Finder : c'est là que le système demande son mot de passe et le garde."""
    if not _NOM_SUR.fullmatch(poste):
        return False
    if sys.platform == "win32":
        arguments = [str(Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "explorer.exe"), "\\\\" + poste]
    elif sys.platform == "darwin":
        arguments = ["open", "smb://" + poste]       # TODO: non essayé sur un vrai Mac
    else:
        return False
    try:
        subprocess.Popen(arguments)
    except OSError:
        return False
    return True


def montages_smb(sortie_mount: str) -> list[dict]:
    """Partages montés sur un Mac, lus dans la sortie de « mount » : [{point, adresse, partage}].

    L'adresse (« smb://compte@poste/partage ») sert à remonter le partage plus tard. Elle garde le nom du
    compte, que le trousseau du système utilise pour retrouver le mot de passe, jamais le mot de passe.
    """
    montages = []
    for compte, poste, partage, point in _MONTAGE_SMB.findall(sortie_mount):
        compte = compte.split(":")[0].split(";")[-1]      # « domaine;compte:motdepasse » : on ne garde que le compte
        adresse = "smb://" + (compte + "@" if compte else "") + poste + "/" + partage
        montages.append({"point": point, "adresse": adresse, "partage": unquote(partage)})
    return montages


def poste_du_partage(adresse: str) -> str:
    """Le poste d'une adresse de partage : « nas » dans « smb://compte@nas/video »."""
    return adresse.split("@")[-1].removeprefix("smb://").split("/")[0]


def point_de_montage(montages: list[dict], poste: str, partage: str) -> str:
    """Dossier où ce partage est monté, ou chaîne vide.

    Le système nomme parfois le poste autrement que l'utilisateur (« pi._smb._tcp.local » pour « pi », ou son
    adresse) : si le poste ne se reconnaît pas, un partage de ce nom monté une seule fois est pris pour le bon.
    """
    homonymes = [m for m in montages if m["partage"].lower() == partage.lower()]
    for montage in homonymes:
        hote = poste_du_partage(montage["adresse"]).lower()
        if hote == poste.lower() or hote.startswith(poste.lower() + "."):
            return montage["point"]
    return homonymes[0]["point"] if len(homonymes) == 1 else ""


def partage_de_la_source(montages: list[dict], chemin: str) -> str:
    """Adresse du partage monté qui contient ce dossier, ou chaîne vide pour un disque local."""
    for montage in montages:
        if chemin == montage["point"] or chemin.startswith(montage["point"] + "/"):
            return montage["adresse"]
    return ""


def monter(adresse: str) -> bool:
    """Demande à macOS de monter un partage (« smb://poste/partage »). Bloque jusqu'à la réponse du système.

    C'est le système qui demande l'identifiant s'il en faut un, et qui le range dans son trousseau.
    """
    # TODO: non essayé sur un vrai Mac. L'adresse passe en argument du script, jamais dans son texte :
    # un nom de partage avec des guillemets ne peut pas en changer le sens.
    sortie = _commande("osascript", "-e", "on run argv", "-e", "mount volume (item 1 of argv)", "-e", "end run",
                       adresse, delai_s=DELAI_MONTAGE_S)
    return sortie != ""


def ouvrir_partage(poste: str, partage: str) -> tuple[str, str]:
    """Adresse où ouvrir le sélecteur de dossier pour ce partage, et message à montrer si ce n'est pas possible."""
    if sys.platform == "win32":
        # Windows ouvre un partage par son adresse, sans montage.
        return "file://" + poste + "/" + quote(partage), ""
    if sys.platform != "darwin":
        # Sous Linux, le montage dépend du bureau (GNOME, KDE…) : on ne le tente pas.
        return "", tr("reseau", "Montez d'abord ce partage dans votre gestionnaire de fichiers, puis ajoutez-le avec « Choisir un dossier ».")
    point = point_de_montage(montages_smb(_commande("mount")), poste, partage)
    if not point:
        monter("smb://" + poste + "/" + quote(partage))
        point = point_de_montage(montages_smb(_commande("mount")), poste, partage)
    if point:
        return QUrl.fromLocalFile(point).toString(), ""
    return "", tr("reseau", "Ce partage n'a pas pu être monté. Montez-le dans le Finder (Aller > Se connecter au serveur), "
                            "puis ajoutez-le avec « Choisir un dossier ».")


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
    dossiersTrouves = Signal(list, list)         # [{poste, partage}], appareils qui demandent un mot de passe
    etatsTrouves = Signal("QVariantMap")         # chemin d'une source -> {joignable, hote, mac, partage}
    partagePret = Signal(str, str, str, str)     # poste, partage, adresse où ouvrir le sélecteur de dossier, ou message d'échec
    remontageFini = Signal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._recherches: set[tuple] = set()      # recherches en cours (voir _chercher)

    @staticmethod
    def _en_fond(travail) -> None:
        threading.Thread(target=travail, daemon=True).start()

    def _chercher(self, cle: tuple, recherche: Callable[[], object], annoncer: Callable[[object], None]) -> None:
        """Lance cette recherche en fond, sauf si la même court déjà : son résultat répondra aux deux demandes.

        Sans cela, chaque clic impatient ouvrait 64 fils de plus vers les 254 adresses voisines.
        """
        if cle in self._recherches:
            return
        self._recherches.add(cle)

        def chercher() -> None:
            try:
                trouves = recherche()
            finally:
                # Avant l'annonce : une nouvelle demande faite en recevant le résultat doit pouvoir partir.
                self._recherches.discard(cle)
            annoncer(trouves)
        self._en_fond(chercher)

    @Slot()
    def chercherPostes(self) -> None:
        self._chercher(("postes",), postes_qui_partagent, self.postesTrouves.emit)

    @Slot(str)
    def chercherPartages(self, poste: str) -> None:
        poste = poste.strip().strip("\\/")
        if poste:
            self._chercher(("partages", poste), lambda: partages_de(poste), lambda noms: self.partagesTrouves.emit(poste, noms))

    @Slot()
    def chercherDossiers(self) -> None:
        """Appareils puis dossiers, en une seule demande (mire de réglage). Répond par « dossiersTrouves »."""
        self._chercher(("dossiers",), dossiers_partages, lambda trouves: self.dossiersTrouves.emit(*trouves))

    @Slot(str, result=bool)
    def demanderMotDePasse(self, poste: str) -> bool:
        """Fait demander le mot de passe de cet appareil par le système. Mire ne le voit jamais."""
        return ouvrir_poste(poste)

    @Slot(list)
    def verifierSources(self, chemins: list) -> None:
        """Dit pour chaque source si elle répond ; pour un poste du réseau qui répond, relève son adresse matérielle."""
        def verifier() -> None:
            etats = {}
            # Sur Mac, une source réseau est un dossier de /Volumes : on relève de quel partage il vient
            # tant qu'il est monté, pour pouvoir le remonter le jour où il ne l'est plus.
            montages = montages_smb(_commande("mount")) if sys.platform == "darwin" else []
            for chemin in chemins:
                joignable = os.path.isdir(chemin)
                partage = partage_de_la_source(montages, chemin) if joignable else ""
                # Le chemin d'un partage monté sur Mac (/Volumes/video) ne dit pas le poste : son adresse, si.
                hote = hote_de(chemin) or poste_du_partage(partage)
                etats[chemin] = {"joignable": joignable, "hote": hote, "mac": adresse_materielle(hote) if hote and joignable else "", "partage": partage}
            self.etatsTrouves.emit(etats)
        self._en_fond(verifier)

    @Slot(str, str)
    def ouvrirPartage(self, poste: str, partage: str) -> None:
        """Prépare le choix d'un dossier dans ce partage : sur Mac, le monte d'abord.

        Plusieurs montages peuvent courir ensemble et finir dans le désordre : la réponse dit de quel partage elle parle.
        """
        self._en_fond(lambda: self.partagePret.emit(poste, partage, *ouvrir_partage(poste, partage)))

    @Slot(str)
    def remonter(self, adresse: str) -> None:
        """Remonte le partage d'une source hors ligne (Mac)."""
        self._en_fond(lambda: self.remontageFini.emit(monter(adresse)))

    @Slot(str, result=bool)
    def reveiller(self, mac: str) -> bool:
        try:
            reveiller(mac)
        except (OSError, ValueError):
            return False
        return True
