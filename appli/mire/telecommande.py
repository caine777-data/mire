"""
Télécommande sur téléphone : un petit serveur HTTP sur le réseau local, sans compte ni service tiers.

Mire affiche une adresse, un QR code et un code à six chiffres. Le téléphone ouvre la page
(telephone/page.html), donne le code une fois et reçoit un jeton qu'il garde ; ensuite chaque
commande porte ce jeton. Les flèches deviennent de vraies touches déposées dans la fenêtre : la
navigation au clavier du mode canapé sert telle quelle. Le serveur tourne dans son propre fil et
ne parle à l'interface que par signaux. Éteint par défaut (réglage « telecommande »).

Le même serveur partage la bibliothèque (réglage « partage », voir partage.py) : listes des
rayons, et les fichiers eux-mêmes, lus tels quels par le navigateur du téléphone (/media/<clé>,
avec reprise à un endroit quelconque du fichier). Un navigateur ne sait pas joindre un jeton à
une balise vidéo : la page échange donc son jeton contre un témoin (cookie), qui autorise ces lectures.
"""

import base64
import hashlib
import hmac
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import socket
import sys
import threading
import time
import urllib.parse
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import segno
from PySide6.QtCore import Property, QCoreApplication, QEvent, QObject, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QKeyEvent

from mire import categories, langue, telephone_textes, temps
from mire.langue import tr

PORTS = range(8765, 8775)           # le premier libre : un autre logiciel peut tenir le port habituel
LONGUEUR_CODE = 6
ESSAIS_MAX = 5                      # codes faux tolérés avant d'en changer : un million de codes ne se devine pas en cinq essais
# Changer de code ne suffit pas : sans frein, un poste du réseau essaie plus de mille codes par seconde et tombe
# juste en quelques minutes. Après chaque salve de codes faux, l'appairage se ferme donc pour tout le monde, et le
# délai double à chaque salve suivante. À ce régime, un attaquant n'a plus que quelques dizaines d'essais par jour.
VERROU_PREMIER_DELAI_S = 30
VERROU_DELAI_MAX_S = 3600
HOTES_LOCAUX = ("localhost",)       # en plus des adresses IP, pour le mode serveur (voir hote_permis)
# Pendant l'envoi d'un film, le téléphone en pause cesse de lire sans avoir raccroché : on patiente bien plus longtemps.
DELAI_ENVOI_S = 3600
DELAI_SOCKET_S = 30                 # secondes sans un octet reçu avant de couper la connexion d'un client
# Chaque connexion occupe un fil. Un navigateur en ouvre six au plus : de quoi servir une quinzaine d'appareils à la fois,
# sans qu'un client fou ou malveillant n'épuise la mémoire du poste (ou du NAS, en mode serveur).
CONNEXIONS_MAX = 96
REFUS_COMPLET = b"HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
TAILLE_MAX_REQUETE = 1024          # octets ; une commande tient en quelques dizaines
ADRESSE_DE_SONDAGE = ("192.0.2.1", 9)   # adresse réservée à la documentation : sert à savoir par quelle carte on sort, rien n'est envoyé
PERIODE_ADRESSE_MS = 30_000         # Wi-Fi arrivé après Mire, adresse changée après une veille : l'adresse montrée suit
# L'arrêt du serveur attend la fin d'un tour d'écoute, sur le fil d'interface : au demi-seconde d'usine, Mire se figeait.
TOUR_D_ECOUTE_S = 0.05
POLICES = ("Unbounded.ttf", "SchibstedGrotesk.ttf")
ECHELLE_QR = 8                      # pixels par module ; l'interface réduit ensuite l'image à sa place
MARGE_QR = 2

# Actions du téléphone qui sont de simples touches. « Menu » passe par la lettre M, que la fenêtre connaît déjà.
TOUCHES = {
    "haut": Qt.Key.Key_Up, "bas": Qt.Key.Key_Down, "gauche": Qt.Key.Key_Left, "droite": Qt.Key.Key_Right,
    "ok": Qt.Key.Key_Return, "retour": Qt.Key.Key_Backspace, "menu": Qt.Key.Key_M,
}
# Les autres sont rendues à l'interface, qui sait ce qui se joue (voir Principal.qml).
AUTRES_ACTIONS = frozenset({"accueil", "lecture", "reculer", "avancer", "son_moins", "son_plus", "muet", "piste_son", "sous_titres", "generique",
                            "soiree", "fin_programmes",
                            # Celles-ci portent une valeur : un numéro de chaîne, un titre, un rang dans la file « À suivre »,
                            # un instant du titre en cours (en secondes).
                            "chaine", "lire", "suite", "suite_monter", "suite_retirer", "aller_a"})
# Un instant en secondes, jamais négatif. Refusé ici, « nan » ou « 1e999 » n'atteint pas mpv ; la fin du titre, elle, est
# bornée par lecteur.allerDuTelephone, seul à connaître la durée au moment du saut.
INSTANT = re.compile(r"[0-9]{1,6}(?:\.[0-9]{1,3})?")
DELAI_REPONSE_S = 3                 # temps laissé au fil d'interface pour fournir une liste ; au-delà le téléphone reçoit une liste vide
TAILLE_MAX_VALEUR = 600             # caractères ; un chemin de fichier tient largement

# --- Partage des fichiers ---
NOM_TEMOIN = "mire_jeton"
DUREE_TEMOIN_S = 365 * 24 * 3600    # comme le jeton gardé par la page : on ne redonne pas le code chaque semaine
TAILLE_MORCEAU = 256 * 1024         # octets envoyés d'un coup : assez pour un film en 4K, sans charger le fichier en mémoire
# En-tête Host : un nom ou une adresse IPv4, ou une adresse IPv6 entre crochets (ses « : » ne séparent pas le port), puis le port.
HOTE = re.compile(r"(?:\[(?P<ipv6>[^\[\]]+)\]|(?P<nom>[^:\[\]]+))(?::\d+)?")
SCRIPT_DE_LA_PAGE = re.compile(rb"<script>(.*?)</script>", re.DOTALL)
PLAGE = re.compile(r"bytes=(\d*)-(\d*)$")
NATURE_PAR_DEFAUT = "application/octet-stream"
# Questions posées au fil d'interface par le serveur lui-même : la page ne peut pas les poser par /api/liste.
QUESTIONS_INTERNES = frozenset({"fichier", "image"})

ETAT_VIDE = {"titre": "", "sousTitre": "", "enLecture": False, "enPause": False, "position": 0, "duree": 0,
             "dansGenerique": False, "muet": False, "volume": 100, "pisteSon": "", "sousTitres": "", "chaine": 0,
             "soiree": False, "aSuivre": 0, "finProgrammes": 0}


def message_sans_reseau() -> str:
    return tr("telecommande", "Ce poste n'est relié à aucun réseau.")


def message_sans_port() -> str:
    return tr("telecommande", "Aucun port libre pour la télécommande.")


def adresse_locale() -> str:
    """L'adresse de ce poste sur le réseau local, ou « "" » s'il n'est relié à rien."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as prise:
            # « Se connecter » en UDP n'envoie rien : le système choisit seulement la carte qui sortirait.
            prise.connect(ADRESSE_DE_SONDAGE)
            return prise.getsockname()[0]
    except OSError:
        return ""


def adresse_du_poste(adresse: str) -> bool:
    """Vrai si l'une des cartes du poste porte encore cette adresse, même quand une autre sert à sortir (réseau privé allumé)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as prise:
            prise.bind((adresse, 0))        # rien n'est envoyé ; le système refuse une adresse qui n'est pas la sienne
            return True
    except OSError:
        return False


def empreinte(jeton: str) -> str:
    """Ce qu'on garde d'un jeton : son empreinte. Le fichier des appareils, lu par un tiers, ne donne pas la main."""
    return hashlib.sha256(jeton.encode()).hexdigest()


# --- Listes montrées au téléphone (dressées sur le fil d'interface) ---

FENETRE_CHAINES_MIN = 360           # assez loin pour connaître le programme suivant, même pendant un long film
RESULTATS_MAX = 30
LONGUEUR_MIN_RECHERCHE = 2
MINUTES_PAR_HEURE = 60
SECONDES_PAR_MINUTE = 60
HEURES_PAR_JOUR = 24


def _un_titre_du_rayon(rayon: str) -> str:
    """Un résultat est un titre, pas un rayon : « Film », et non « Films »."""
    return {"Films": tr("telecommande", "Film"), "Séries": tr("telecommande", "Série"),
            "Vidéos perso": tr("telecommande", "Vidéo perso")}.get(rayon) or categories.nom_affiche(rayon)


def _heure_dite(minute: float) -> str:
    return temps.heure_dite(int(minute) % (HEURES_PAR_JOUR * MINUTES_PAR_HEURE), minutes_toujours=True)


def _duree_dite(secondes: float) -> str:
    return temps.duree_dite(max(1, round(secondes / SECONDES_PAR_MINUTE)))


def chaines_pour_telephone(chaines) -> list[dict]:
    """Chaque chaîne du jour : ce qui passe, où on en est (en %), ce qui vient ensuite."""
    maintenant = chaines.minute()
    lignes = []
    for chaine in chaines.antenne(maintenant, FENETRE_CHAINES_MIN):
        programmes = chaine["programmes"]
        en_cours = programmes[0] if programmes and programmes[0]["debut"] <= maintenant else None
        suivant = programmes[1] if en_cours and len(programmes) > 1 else None
        duree = (en_cours["fin"] - en_cours["debut"]) if en_cours else 0
        lignes.append({
            "numero": chaine["numero"], "nom": chaine["nom"], "titre": en_cours["titre"] if en_cours else "",
            "part": round(100 * (maintenant - en_cours["debut"]) / duree) if duree > 0 else 0,
            "ensuite": tr("telecommande", "{titre}, {heure}").format(titre=suivant["titre"], heure=_heure_dite(suivant["debut"])) if suivant else "",
            # Une chaîne sans programme à cette heure se dit en relâche, avec sa raison quand elle en donne une.
            "relache": "" if en_cours else (chaine["relache"] or tr("telecommande", "Pas d'émission à cette heure.")),
        })
    return lignes


def resultats_pour_telephone(bibliotheque, texte: str) -> list[dict]:
    """Les titres trouvés. L'identifiant rendu au téléphone est le chemin du fichier : il le renvoie tel quel pour lire."""
    if len(texte.strip()) < LONGUEUR_MIN_RECHERCHE:
        return []
    encres = categories.encres(bibliotheque.base)
    return [_ligne(titre, encres) for titre in bibliotheque.trouver(texte, RESULTATS_MAX)]


def suite_pour_telephone(bibliotheque, chemins: list[str]) -> list[dict]:
    """La file « À suivre », dans l'ordre de passage."""
    encres = categories.encres(bibliotheque.base)
    return [_ligne(titre, encres) for titre in bibliotheque.decrire_chemins(chemins)]


def _ligne(titre: dict, encres: dict[str, str]) -> dict:
    """Un titre tel que la page le montre dans une liste. « encres » : celle de chaque rayon, catégories comprises."""
    precisions = [_un_titre_du_rayon(titre["rayon"]), titre["sous_titre"]] + ([_duree_dite(titre["duree"])] if titre["duree"] else [])
    return {"id": titre["chemin"], "titre": titre["titre"], "precision": " · ".join(p for p in precisions if p),
            "encre": encres.get(titre["rayon"], "gris")}


def regle_de_contenu(page: bytes = b"") -> str:
    """L'en-tête Content-Security-Policy : rien ne vient d'ailleurs, et aucun autre site ne peut encadrer la page.

    Le script de la page est dans la page : on l'autorise par son empreinte, pas par « unsafe-inline », pour qu'un script
    glissé dans un nom de fichier ne s'exécute jamais. Les styles restent libres : les jauges posent leur largeur ainsi.
    """
    # Le navigateur calcule l'empreinte après avoir ramené les fins de ligne à « \n » : git peut les avoir changées sous Windows.
    scripts = SCRIPT_DE_LA_PAGE.findall(page.replace(b"\r\n", b"\n"))
    empreintes = " ".join(f"'sha256-{base64.b64encode(hashlib.sha256(s).digest()).decode()}'" for s in scripts)
    return (f"default-src 'self'; script-src {empreintes or "'none'"}; style-src 'self' 'unsafe-inline'; object-src 'none'; "
            "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class _Requete(BaseHTTPRequestHandler):
    """Une requête du téléphone. Tout ce qui n'est pas la page, une police ou l'API est refusé."""

    server_version = "Mire"
    sys_version = ""
    # Délai de lecture de la socket (attribut lu par StreamRequestHandler) : sans lui, un client qui ouvre une connexion
    # et se tait garde un fil du serveur pour toujours.
    timeout = DELAI_SOCKET_S

    def log_message(self, *_arguments) -> None:
        # Pas de journal sur la sortie standard : il porterait les adresses des téléphones de la maison.
        return

    # --- Réponses ---

    def _entetes_de_garde(self, page: bytes = b"") -> None:
        """Les en-têtes de protection, les mêmes pour toute réponse ; « page » : le HTML servi, dont le script est autorisé."""
        self.send_header("X-Content-Type-Options", "nosniff")
        # Le code d'appairage peut être dans l'adresse (QR code) : il ne doit pas fuir vers un autre site.
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", regle_de_contenu(page))
        # Doublon de « frame-ancestors » pour les vieux navigateurs : une page tierce pourrait faire appuyer sur nos touches à l'insu de l'utilisateur.
        self.send_header("X-Frame-Options", "DENY")

    def _repondre(self, statut: HTTPStatus, corps: bytes = b"", nature: str = "application/json; charset=utf-8", en_cache: bool = False,
                  entetes: dict | None = None) -> None:
        self.send_response(statut)
        for nom, valeur in (entetes or {}).items():
            self.send_header(nom, valeur)
        self.send_header("Content-Type", nature)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "public, max-age=86400" if en_cache else "no-store")
        self._entetes_de_garde(corps if nature.startswith("text/html") else b"")
        self.end_headers()
        self.wfile.write(corps)

    def _json(self, statut: HTTPStatus, donnees: dict) -> None:
        self._repondre(statut, json.dumps(donnees, ensure_ascii=False).encode())

    def _corps(self) -> dict | None:
        """Le corps JSON de la requête, ou None s'il est absent, trop gros ou illisible."""
        try:
            taille = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if not 0 < taille <= TAILLE_MAX_REQUETE:
            return None
        try:
            donnees = json.loads(self.rfile.read(taille))
        except (ValueError, UnicodeDecodeError):
            return None
        return donnees if isinstance(donnees, dict) else None

    def _jeton_presente(self) -> str:
        entete = self.headers.get("Authorization", "")
        return entete[len("Bearer "):] if entete.startswith("Bearer ") else ""

    def _autorise(self) -> bool:
        jeton = self._jeton_presente()
        return bool(jeton) and self.server.telecommande.reconnait(jeton)

    def _autorise_par_temoin(self) -> bool:
        """Pour les fichiers et les images, demandés par une balise de la page : le jeton arrive dans un témoin."""
        try:
            temoin = SimpleCookie(self.headers.get("Cookie", "")).get(NOM_TEMOIN)
        except CookieError:
            return False
        return temoin is not None and self.server.telecommande.reconnait(temoin.value)

    # --- Fichiers partagés ---

    def _plage(self, taille: int) -> tuple[int, int] | None:
        """La partie du fichier demandée (premier et dernier octet) ; tout le fichier sans en-tête Range ;
        None si l'en-tête est illisible ou si la partie est hors du fichier (l'appelant répond alors 416)."""
        entete = self.headers.get("Range")
        if entete is None:
            return 0, taille - 1
        demande = PLAGE.match(entete.strip())
        # Un Range qu'on ne comprend pas ne doit pas valoir « tout le fichier » en 206 : le navigateur croirait avoir la partie demandée.
        if not demande or demande.groups() == ("", ""):
            return None
        debut, fin = demande.groups()
        if debut == "":
            # « bytes=-500 » : les 500 derniers octets. « bytes=-0 » n'en demande aucun : insatisfiable.
            return (max(0, taille - int(fin)), taille - 1) if int(fin) > 0 else None
        premier, dernier = int(debut), min(int(fin), taille - 1) if fin else taille - 1
        return (premier, dernier) if premier <= dernier else None

    def _servir_fichier(self, chemin: str, en_cache: bool = False) -> None:
        """Envoie un fichier, en entier ou la partie demandée : c'est ce qui permet au lecteur du navigateur d'avancer dans un film."""
        try:
            fichier = open(chemin, "rb")  # noqa: SIM115  (fermé dans le finally : le with engloberait toute la fonction)
        except OSError:
            self._repondre(HTTPStatus.NOT_FOUND)
            return
        try:
            # La taille du fichier ouvert, pas celle du chemin : il a pu être remplacé entre les deux.
            taille = os.fstat(fichier.fileno()).st_size
            plage = self._plage(taille)
            if plage is None or taille == 0:
                self._repondre(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, entetes={"Content-Range": f"bytes */{taille}"})
                return
            premier, dernier = plage
            partiel = "Range" in self.headers
            self.send_response(HTTPStatus.PARTIAL_CONTENT if partiel else HTTPStatus.OK)
            self.send_header("Content-Type", mimetypes.guess_type(chemin)[0] or NATURE_PAR_DEFAUT)
            self.send_header("Content-Length", str(dernier - premier + 1))
            self.send_header("Accept-Ranges", "bytes")
            if partiel:
                self.send_header("Content-Range", f"bytes {premier}-{dernier}/{taille}")
            self.send_header("Cache-Control", "private, max-age=86400" if en_cache else "no-store")
            self._entetes_de_garde()
            self.end_headers()
            self.connection.settimeout(DELAI_ENVOI_S)
            fichier.seek(premier)
            reste = dernier - premier + 1
            while reste > 0:
                morceau = fichier.read(min(TAILLE_MORCEAU, reste))
                if not morceau:
                    break
                self.wfile.write(morceau)
                reste -= len(morceau)
        except (ConnectionError, TimeoutError):
            # Le lecteur du navigateur coupe la connexion à chaque saut dans le film : ce n'est pas une panne.
            return
        finally:
            fichier.close()

    def _servir_partage(self, quoi: str, cle: str) -> None:
        """Un fichier (« fichier ») ou une image (« image ») de la bibliothèque, retrouvé par sa clé sur le fil d'interface."""
        if not self._autorise_par_temoin():
            self._repondre(HTTPStatus.UNAUTHORIZED)
            return
        reponse = self.server.telecommande.demander(quoi, cle) or {}
        if not reponse.get("chemin"):
            self._repondre(HTTPStatus.NOT_FOUND)
            return
        self._servir_fichier(reponse["chemin"], en_cache=quoi == "image")

    # --- Routes ---

    def _hote_refuse(self) -> bool:
        """Répond 421 et rend vrai si la requête vise un autre nom que le nôtre (voir Telecommande.hote_permis)."""
        if self.server.telecommande.hote_permis(self.headers.get("Host", "")):
            return False
        self._repondre(HTTPStatus.MISDIRECTED_REQUEST)
        return True

    def _vient_d_un_autre_site(self) -> bool:
        """Vrai si le navigateur dit que la requête part d'une page qui n'est pas la nôtre (en-tête Origin)."""
        origine = self.headers.get("Origin")
        return origine is not None and urllib.parse.urlsplit(origine).netloc != self.headers.get("Host", "")

    def do_GET(self) -> None:  # noqa: N802  (nom imposé par http.server)
        if self._hote_refuse():
            return
        chemin = self.path.split("?", 1)[0]
        dossier: Path = self.server.dossier
        if chemin == "/":
            self._repondre(HTTPStatus.OK, telephone_textes.page(dossier), "text/html; charset=utf-8")
        elif chemin.startswith("/polices/") and chemin[len("/polices/"):] in POLICES:
            # Liste fermée de noms : aucun chemin venu du réseau ne sert à ouvrir un fichier.
            self._repondre(HTTPStatus.OK, (dossier / "polices" / chemin[len("/polices/"):]).read_bytes(), "font/ttf", en_cache=True)
        elif chemin == "/api/etat":
            if self._autorise():
                self._json(HTTPStatus.OK, self.server.telecommande.etat())
            else:
                self._json(HTTPStatus.UNAUTHORIZED, {"erreur": "jeton"})
        elif chemin.startswith("/media/"):
            self._servir_partage("fichier", chemin[len("/media/"):])
        elif chemin.startswith("/vignette/"):
            self._servir_partage("image", chemin[len("/vignette/"):])
        else:
            self._repondre(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        if self._hote_refuse():
            return
        telecommande: Telecommande = self.server.telecommande
        donnees = self._corps()
        if donnees is None:
            self._repondre(HTTPStatus.BAD_REQUEST)
        elif self.path == "/api/relier" and self._vient_d_un_autre_site():
            # Sans user un essai : une page étrangère fermerait sinon l'appairage à tous, sans même lire nos réponses.
            self._json(HTTPStatus.FORBIDDEN, {"erreur": "origine"})
        elif self.path == "/api/relier":
            jeton, trop_d_essais = telecommande.relier(str(donnees.get("code", "")))
            if jeton:
                self._json(HTTPStatus.OK, {"jeton": jeton})
            else:
                self._json(HTTPStatus.TOO_MANY_REQUESTS if trop_d_essais else HTTPStatus.FORBIDDEN, {"erreur": "code"})
        elif self.path == "/api/temoin":
            # La page échange son jeton contre un témoin, seul moyen d'autoriser ses balises vidéo, audio et image.
            # HttpOnly : un script ne peut pas le lire. SameSite=Strict : aucun autre site ne peut le faire envoyer.
            if self._autorise():
                temoin = f"{NOM_TEMOIN}={self._jeton_presente()}; Max-Age={DUREE_TEMOIN_S}; Path=/; HttpOnly; SameSite=Strict"
                self._repondre(HTTPStatus.NO_CONTENT, entetes={"Set-Cookie": temoin})
            else:
                self._json(HTTPStatus.UNAUTHORIZED, {"erreur": "jeton"})
        elif self.path == "/api/commande":
            if not self._autorise():
                self._json(HTTPStatus.UNAUTHORIZED, {"erreur": "jeton"})
            elif telecommande.recevoir(str(donnees.get("action", "")), str(donnees.get("valeur", ""))):
                self._repondre(HTTPStatus.NO_CONTENT)
            else:
                self._repondre(HTTPStatus.BAD_REQUEST)
        elif self.path == "/api/liste":
            if not self._autorise():
                self._json(HTTPStatus.UNAUTHORIZED, {"erreur": "jeton"})
            else:
                quoi = str(donnees.get("quoi", ""))
                liste = None if quoi in QUESTIONS_INTERNES else telecommande.demander(quoi, str(donnees.get("texte", "")))
                if liste is None:
                    self._repondre(HTTPStatus.BAD_REQUEST)
                else:
                    self._json(HTTPStatus.OK, liste)
        else:
            self._repondre(HTTPStatus.NOT_FOUND)


class _Serveur(ThreadingHTTPServer):
    """Le serveur HTTP, sans partage de port sous Windows.

    http.server demande à réutiliser l'adresse. Sous Linux, cela permet de relancer le serveur aussitôt.
    Sous Windows, cela laisse deux programmes écouter le même port : « le premier port libre » ne voulait
    plus rien dire, et les requêtes partaient chez l'autre (constaté avec deux Mire sur le même poste).
    """

    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True
    connexions_max = CONNEXIONS_MAX

    def __init__(self, *arguments, **options) -> None:
        self._places = threading.BoundedSemaphore(self.connexions_max)
        super().__init__(*arguments, **options)

    def process_request(self, request, client_address) -> None:
        """Fil d'écoute : un fil par connexion, jusqu'au plafond ; au-delà, refus immédiat (le navigateur réessaiera)."""
        if not self._places.acquire(blocking=False):
            try:
                request.sendall(REFUS_COMPLET)
            except OSError:
                pass                # le client est déjà parti : il n'y a plus personne à prévenir
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            # Le fil n'a pas pu démarrer : c'est lui qui aurait rendu la place.
            self._places.release()
            raise

    def process_request_thread(self, request, client_address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._places.release()


class Telecommande(QObject):
    """Le serveur de la télécommande et ce que la page Réglages en montre."""

    change = Signal()               # actif, adresse, code ou nombre d'appareils ont changé
    commande = Signal(str, str)     # une action du téléphone et sa valeur, émises sur le fil d'interface juste avant d'agir
    _recue = Signal(str, str)       # les mêmes, telles qu'elles arrivent du fil du serveur
    _question = Signal(object)      # une liste demandée par le téléphone : le fil d'interface la remplit

    def __init__(self, dossier_donnees: Path, dossier_appli: Path, reglages, parent=None, hote: str = "") -> None:
        super().__init__(parent)
        # Adresse d'écoute imposée (mode serveur dans un conteneur : « 0.0.0.0 ») ; vide : celle de ce poste sur le réseau local.
        self._hote_impose = hote
        self._fichier = dossier_donnees / "telecommande.json"
        self._dossier_appli = dossier_appli
        self._reglages = reglages
        self.fenetre = None         # posée par le lanceur : où déposer les touches
        self._serveur: ThreadingHTTPServer | None = None
        self._verrou = threading.Lock()     # code, essais et appareils sont lus par le fil du serveur
        self._code = ""
        self._essais = 0
        # Verrou d'appairage : jusqu'à quand il est fermé, et le délai de la prochaine fermeture.
        self._verrou_jusqu_a = 0.0
        self._verrou_delai_s = VERROU_PREMIER_DELAI_S
        self.horloge = time.monotonic     # remplaçable par les essais, pour ne pas attendre pour de vrai
        self._appareils: list[str] = self._lire_appareils()
        self._etat = dict(ETAT_VIDE)
        self._suite: list[str] = []     # la file « À suivre », telle que l'interface l'a publiée en dernier
        self._adresse = ""
        self._hote = ""             # l'adresse de ce poste sur laquelle le serveur écoute
        self._erreur = None
        self._recue.connect(self._executer)
        self._question.connect(self._repondre_liste)
        # Qui sait dresser chaque liste (« chaines », « recherche ») : posé par le lanceur, appelé sur le fil d'interface.
        self.fournisseurs: dict = {}
        if not hote:
            suivi = QTimer(self, interval=PERIODE_ADRESSE_MS)
            suivi.timeout.connect(self.verifierAdresse)
            suivi.start()
        if reglages.valeur("telecommande") == "oui":
            self._demarrer()

    # --- Appareils reliés ---

    def _lire_appareils(self) -> list[str]:
        try:
            appareils = json.loads(self._fichier.read_text(encoding="utf-8")).get("appareils", [])
        except (OSError, ValueError, AttributeError):
            return []
        return [a for a in appareils if isinstance(a, str)]

    def _ecrire_appareils(self) -> None:
        # Fichier provisoire puis remplacement d'un seul geste : un arrêt en cours d'écriture ne laisse jamais
        # un fichier tronqué, qui ferait oublier tous les appareils reliés.
        provisoire = self._fichier.with_suffix(".tmp")
        provisoire.write_text(json.dumps({"appareils": self._appareils}, indent=1), encoding="utf-8")
        os.replace(provisoire, self._fichier)

    def reconnait(self, jeton: str) -> bool:
        """Fil du serveur : vrai si ce jeton est celui d'un appareil relié."""
        marque = empreinte(jeton)
        with self._verrou:
            # Comparaison à temps constant : le temps de réponse ne doit rien apprendre sur les empreintes.
            return any(hmac.compare_digest(marque, connue) for connue in self._appareils)

    def relier(self, code: str) -> tuple[str, bool]:
        """Fil du serveur : rend (jeton, faux) si le code est le bon, sinon ("", trop d'essais).

        Le code change après chaque appairage réussi et après ESSAIS_MAX erreurs : il ne sert qu'une fois.
        Après une salve d'erreurs, l'appairage est fermé à tous pour un délai qui double à chaque salve
        (voir VERROU_PREMIER_DELAI_S) : pendant ce temps, même le bon code est refusé, sans être examiné.
        """
        with self._verrou:
            if self.horloge() < self._verrou_jusqu_a:
                return "", True
            # En octets : sur un texte accentué, la comparaison lève une erreur au lieu de répondre non.
            juste = bool(self._code) and hmac.compare_digest(code.encode("utf-8", "replace"), self._code.encode())
            if juste:
                jeton = secrets.token_urlsafe(32)
                self._appareils.append(empreinte(jeton))
                self._ecrire_appareils()
                self._verrou_delai_s = VERROU_PREMIER_DELAI_S
            else:
                self._essais += 1
            trop = not juste and self._essais >= ESSAIS_MAX
            if trop:
                self._verrou_jusqu_a = self.horloge() + self._verrou_delai_s
                self._verrou_delai_s = min(2 * self._verrou_delai_s, VERROU_DELAI_MAX_S)
            if juste or trop:
                self._nouveau_code()
        self.change.emit()
        return (jeton, False) if juste else ("", trop)

    def hote_permis(self, entete: str) -> bool:
        """Fil du serveur : vrai si l'en-tête Host de la requête désigne bien ce serveur.

        Sans ce contrôle, une page web ouverte sur un poste du réseau pourrait faire passer nos adresses
        pour les siennes (« DNS rebinding ») et parler à Mire depuis le navigateur d'un tiers : la requête
        porte alors le nom de domaine de l'attaquant. En mode serveur l'adresse d'écoute est « partout »,
        on ne connaît pas la nôtre : on accepte toute adresse IP écrite en chiffres, jamais un nom.
        """
        if not self._hote_impose:
            return entete == self._adresse.removeprefix("http://")
        lu = HOTE.fullmatch(entete)
        if lu is None:
            return False
        nom = lu["ipv6"] or lu["nom"]
        if nom in HOTES_LOCAUX:
            return True
        try:
            ipaddress.ip_address(nom)
        except ValueError:
            return False
        return True

    def _nouveau_code(self) -> None:
        self._code = "".join(secrets.choice("0123456789") for _ in range(LONGUEUR_CODE))
        self._essais = 0

    # --- Commandes ---

    def recevoir(self, action: str, valeur: str = "") -> bool:
        """Fil du serveur : passe l'action au fil d'interface ; faux si elle n'existe pas ou si sa valeur est illisible."""
        if (action not in TOUCHES and action not in AUTRES_ACTIONS) or len(valeur) > TAILLE_MAX_VALEUR:
            return False
        if action == "aller_a" and not INSTANT.fullmatch(valeur):
            return False
        self._recue.emit(action, valeur)
        return True

    def demander(self, quoi: str, texte: str) -> dict | None:
        """Fil du serveur : une liste dressée par le fil d'interface, seul à pouvoir lire la base. None si elle n'existe pas.

        Le fil du serveur attend ; le fil d'interface, lui, n'attend jamais le serveur : aucun des deux ne peut bloquer l'autre.
        """
        if quoi not in self.fournisseurs:
            return None
        question = {"quoi": quoi, "texte": texte[:TAILLE_MAX_VALEUR], "reponse": {}, "prete": threading.Event()}
        self._question.emit(question)
        question["prete"].wait(DELAI_REPONSE_S)
        return question["reponse"]

    @Slot(object)
    def _repondre_liste(self, question: dict) -> None:
        try:
            question["reponse"] = self.fournisseurs[question["quoi"]](question["texte"])
        finally:
            # Même si le fournisseur échoue, le téléphone n'attend pas pour rien.
            question["prete"].set()

    @Slot(str, str)
    def _executer(self, action: str, valeur: str) -> None:
        # L'interface est prévenue d'abord : elle passe en mode canapé si besoin, avant que la touche n'arrive.
        self.commande.emit(action, valeur)
        if action in TOUCHES and self.fenetre is not None:
            for nature in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QCoreApplication.postEvent(self.fenetre, QKeyEvent(nature, TOUCHES[action], Qt.KeyboardModifier.NoModifier))

    def etat(self) -> dict:
        """Fil du serveur : ce qui se joue, tel que l'interface l'a publié en dernier."""
        # La langue avec le reste : une page restée ouverte voit ainsi que Mire en a changé, et se redemande.
        return {**self._etat, "langue": langue.courante()}

    @Slot("QVariantMap")
    def publier(self, etat: dict) -> None:
        # Un dictionnaire neuf à chaque fois : le fil du serveur lit l'ancien ou le nouveau, jamais un mélange.
        self._etat = {**ETAT_VIDE, **{cle: valeur for cle, valeur in etat.items() if cle in ETAT_VIDE}}

    @Slot("QVariantList")
    def publierSuite(self, chemins: list) -> None:
        self._suite = [str(c) for c in chemins]

    def suite(self) -> list[str]:
        """Fil d'interface : les chemins de la file « À suivre »."""
        return self._suite

    # --- Marche et arrêt ---

    def _demarrer(self) -> None:
        self._erreur = None
        self._adresse = ""
        hote = self._hote_impose or adresse_locale()
        if not hote:
            self._erreur = message_sans_reseau
            return
        for port in PORTS:
            try:
                serveur = _Serveur((hote, port), _Requete)
            except OSError:
                continue
            serveur.telecommande = self
            serveur.dossier = self._dossier_appli
            self._serveur = serveur
            self._hote = hote
            self._adresse = f"http://{hote}:{port}"
            with self._verrou:
                self._nouveau_code()
            threading.Thread(target=serveur.serve_forever, args=(TOUR_D_ECOUTE_S,), name="Telecommande", daemon=True).start()
            return
        self._erreur = message_sans_port

    def _arreter(self) -> None:
        if self._serveur is not None:
            self._serveur.shutdown()
            self._serveur.server_close()
            self._serveur = None
        self._adresse = ""
        with self._verrou:
            self._code = ""

    def fermer(self) -> None:
        """À la fermeture de Mire."""
        self._arreter()

    @Slot(bool)
    def activer(self, oui: bool) -> None:
        self._reglages.regler("telecommande", "oui" if oui else "non")
        self._arreter()
        if oui:
            self._demarrer()
        self.change.emit()

    @Slot()
    def verifierAdresse(self) -> None:
        """Suit l'adresse du poste : démarre le serveur quand le réseau arrive, le déplace quand son adresse n'est plus la nôtre.

        Les téléphones reliés gardent leur jeton. Tant que l'adresse montrée est encore celle d'une carte du poste, rien ne
        bouge : la changer perdrait un téléphone qui marche. Sans réseau non plus, elle reviendra peut-être telle quelle.
        """
        if self._hote_impose or self._reglages.valeur("telecommande") != "oui":
            return
        trouvee = adresse_locale()
        if not trouvee or (self._serveur is not None and (trouvee == self._hote or adresse_du_poste(self._hote))):
            return
        avant = (self._adresse, self._erreur)
        self._arreter()
        self._demarrer()
        if (self._adresse, self._erreur) != avant:
            self.change.emit()

    @Slot()
    def changerCode(self) -> None:
        with self._verrou:
            if self._code:
                self._nouveau_code()
        self.change.emit()

    @Slot()
    def oublierAppareils(self) -> None:
        """Tous les téléphones reliés devront redonner le code."""
        with self._verrou:
            self._appareils = []
            self._ecrire_appareils()
        self.change.emit()

    # --- Ce que la page Réglages affiche ---

    def _get_qr(self) -> str:
        if not self._adresse:
            return ""
        # Le code est dans l'adresse : scanner suffit à relier le téléphone, sans rien taper.
        return segno.make(f"{self._adresse}/?code={self._code}", error="m").png_data_uri(scale=ECHELLE_QR, border=MARGE_QR)

    actif = Property(bool, lambda self: self._serveur is not None, notify=change)
    adresse = Property(str, lambda self: self._adresse, notify=change)
    code = Property(str, lambda self: self._code, notify=change)
    # Écrite à la lecture : Mire a pu changer de langue depuis (lancer.py redit « change » à ce moment-là).
    erreur = Property(str, lambda self: self._erreur() if self._erreur else "", notify=change)
    appareils = Property(int, lambda self: len(self._appareils), notify=change)
    qr = Property(str, _get_qr, notify=change)
