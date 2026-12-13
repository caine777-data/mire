"""
Télécommande sur téléphone : un petit serveur HTTP sur le réseau local, sans compte ni service tiers.

Mire affiche une adresse, un QR code et un code à six chiffres. Le téléphone ouvre la page
(telephone/page.html), donne le code une fois et reçoit un jeton qu'il garde ; ensuite chaque
commande porte ce jeton. Les flèches deviennent de vraies touches déposées dans la fenêtre : la
navigation au clavier du mode canapé sert telle quelle. Le serveur tourne dans son propre fil et
ne parle à l'interface que par signaux. Éteint par défaut (réglage « telecommande »).
"""

import hashlib
import hmac
import json
import secrets
import socket
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import segno
from PySide6.QtCore import Property, QCoreApplication, QEvent, QObject, Qt, Signal, Slot
from PySide6.QtGui import QKeyEvent

PORTS = range(8765, 8775)           # le premier libre : un autre logiciel peut tenir le port habituel
LONGUEUR_CODE = 6
ESSAIS_MAX = 5                      # codes faux tolérés avant d'en changer : un million de codes ne se devine pas en cinq essais
TAILLE_MAX_REQUETE = 1024           # octets ; une commande tient en quelques dizaines
ADRESSE_DE_SONDAGE = ("192.0.2.1", 9)   # adresse réservée à la documentation : sert à savoir par quelle carte on sort, rien n'est envoyé
POLICES = ("Unbounded.ttf", "SchibstedGrotesk.ttf")
ECHELLE_QR = 8                      # pixels par module ; l'interface réduit ensuite l'image à sa place
MARGE_QR = 2

# Actions du téléphone qui sont de simples touches. « Menu » passe par la lettre M, que la fenêtre connaît déjà.
TOUCHES = {
    "haut": Qt.Key.Key_Up, "bas": Qt.Key.Key_Down, "gauche": Qt.Key.Key_Left, "droite": Qt.Key.Key_Right,
    "ok": Qt.Key.Key_Return, "retour": Qt.Key.Key_Backspace, "menu": Qt.Key.Key_M,
}
# Les autres sont rendues à l'interface, qui sait ce qui se joue (voir Principal.qml).
AUTRES_ACTIONS = frozenset({"accueil", "lecture", "reculer", "avancer", "son_moins", "son_plus", "muet", "piste_son", "sous_titres", "generique"})

ETAT_VIDE = {"titre": "", "sousTitre": "", "enLecture": False, "enPause": False, "position": 0, "duree": 0,
             "dansGenerique": False, "muet": False, "volume": 100, "pisteSon": "", "sousTitres": ""}


def adresse_locale() -> str:
    """L'adresse de ce poste sur le réseau local, ou « "" » s'il n'est relié à rien."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as prise:
            # « Se connecter » en UDP n'envoie rien : le système choisit seulement la carte qui sortirait.
            prise.connect(ADRESSE_DE_SONDAGE)
            return prise.getsockname()[0]
    except OSError:
        return ""


def empreinte(jeton: str) -> str:
    """Ce qu'on garde d'un jeton : son empreinte. Le fichier des appareils, lu par un tiers, ne donne pas la main."""
    return hashlib.sha256(jeton.encode()).hexdigest()


class _Requete(BaseHTTPRequestHandler):
    """Une requête du téléphone. Tout ce qui n'est pas la page, une police ou l'API est refusé."""

    server_version = "Mire"
    sys_version = ""

    def log_message(self, *_arguments) -> None:
        # Pas de journal sur la sortie standard : il porterait les adresses des téléphones de la maison.
        return

    # --- Réponses ---

    def _repondre(self, statut: HTTPStatus, corps: bytes = b"", nature: str = "application/json; charset=utf-8", en_cache: bool = False) -> None:
        self.send_response(statut)
        self.send_header("Content-Type", nature)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "public, max-age=86400" if en_cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        # Le code d'appairage peut être dans l'adresse (QR code) : il ne doit pas fuir vers un autre site.
        self.send_header("Referrer-Policy", "no-referrer")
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

    def _autorise(self) -> bool:
        entete = self.headers.get("Authorization", "")
        return entete.startswith("Bearer ") and self.server.telecommande.reconnait(entete[len("Bearer "):])

    # --- Routes ---

    def do_GET(self) -> None:  # noqa: N802  (nom imposé par http.server)
        chemin = self.path.split("?", 1)[0]
        dossier: Path = self.server.dossier
        if chemin == "/":
            self._repondre(HTTPStatus.OK, (dossier / "telephone" / "page.html").read_bytes(), "text/html; charset=utf-8")
        elif chemin.startswith("/polices/") and chemin[len("/polices/"):] in POLICES:
            # Liste fermée de noms : aucun chemin venu du réseau ne sert à ouvrir un fichier.
            self._repondre(HTTPStatus.OK, (dossier / "polices" / chemin[len("/polices/"):]).read_bytes(), "font/ttf", en_cache=True)
        elif chemin == "/api/etat":
            if self._autorise():
                self._json(HTTPStatus.OK, self.server.telecommande.etat())
            else:
                self._json(HTTPStatus.UNAUTHORIZED, {"erreur": "jeton"})
        else:
            self._repondre(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:  # noqa: N802
        telecommande: Telecommande = self.server.telecommande
        donnees = self._corps()
        if donnees is None:
            self._repondre(HTTPStatus.BAD_REQUEST)
        elif self.path == "/api/relier":
            jeton, trop_d_essais = telecommande.relier(str(donnees.get("code", "")))
            if jeton:
                self._json(HTTPStatus.OK, {"jeton": jeton})
            else:
                self._json(HTTPStatus.TOO_MANY_REQUESTS if trop_d_essais else HTTPStatus.FORBIDDEN, {"erreur": "code"})
        elif self.path == "/api/commande":
            if not self._autorise():
                self._json(HTTPStatus.UNAUTHORIZED, {"erreur": "jeton"})
            elif telecommande.recevoir(str(donnees.get("action", ""))):
                self._repondre(HTTPStatus.NO_CONTENT)
            else:
                self._repondre(HTTPStatus.BAD_REQUEST)
        else:
            self._repondre(HTTPStatus.NOT_FOUND)


class Telecommande(QObject):
    """Le serveur de la télécommande et ce que la page Réglages en montre."""

    change = Signal()               # actif, adresse, code ou nombre d'appareils ont changé
    commande = Signal(str)          # une action du téléphone, émise sur le fil d'interface juste avant d'agir
    _recue = Signal(str)            # la même, telle qu'elle arrive du fil du serveur

    def __init__(self, dossier_donnees: Path, dossier_appli: Path, reglages, parent=None) -> None:
        super().__init__(parent)
        self._fichier = dossier_donnees / "telecommande.json"
        self._dossier_appli = dossier_appli
        self._reglages = reglages
        self.fenetre = None         # posée par le lanceur : où déposer les touches
        self._serveur: ThreadingHTTPServer | None = None
        self._verrou = threading.Lock()     # code, essais et appareils sont lus par le fil du serveur
        self._code = ""
        self._essais = 0
        self._appareils: list[str] = self._lire_appareils()
        self._etat = dict(ETAT_VIDE)
        self._adresse = ""
        self._erreur = ""
        self._recue.connect(self._executer)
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
        self._fichier.write_text(json.dumps({"appareils": self._appareils}, indent=1), encoding="utf-8")

    def reconnait(self, jeton: str) -> bool:
        """Fil du serveur : vrai si ce jeton est celui d'un appareil relié."""
        marque = empreinte(jeton)
        with self._verrou:
            # Comparaison à temps constant : le temps de réponse ne doit rien apprendre sur les empreintes.
            return any(hmac.compare_digest(marque, connue) for connue in self._appareils)

    def relier(self, code: str) -> tuple[str, bool]:
        """Fil du serveur : rend (jeton, faux) si le code est le bon, sinon ("", trop d'essais).

        Le code change après chaque appairage réussi et après ESSAIS_MAX erreurs : il ne sert qu'une fois.
        """
        with self._verrou:
            juste = bool(self._code) and hmac.compare_digest(code, self._code)
            if juste:
                jeton = secrets.token_urlsafe(32)
                self._appareils.append(empreinte(jeton))
                self._ecrire_appareils()
            else:
                self._essais += 1
            trop = not juste and self._essais >= ESSAIS_MAX
            if juste or trop:
                self._nouveau_code()
        self.change.emit()
        return (jeton, False) if juste else ("", trop)

    def _nouveau_code(self) -> None:
        self._code = "".join(secrets.choice("0123456789") for _ in range(LONGUEUR_CODE))
        self._essais = 0

    # --- Commandes ---

    def recevoir(self, action: str) -> bool:
        """Fil du serveur : passe l'action au fil d'interface ; faux si elle n'existe pas."""
        if action not in TOUCHES and action not in AUTRES_ACTIONS:
            return False
        self._recue.emit(action)
        return True

    @Slot(str)
    def _executer(self, action: str) -> None:
        # L'interface est prévenue d'abord : elle passe en mode canapé si besoin, avant que la touche n'arrive.
        self.commande.emit(action)
        if action in TOUCHES and self.fenetre is not None:
            for nature in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                QCoreApplication.postEvent(self.fenetre, QKeyEvent(nature, TOUCHES[action], Qt.KeyboardModifier.NoModifier))

    def etat(self) -> dict:
        """Fil du serveur : ce qui se joue, tel que l'interface l'a publié en dernier."""
        return self._etat

    @Slot("QVariantMap")
    def publier(self, etat: dict) -> None:
        # Un dictionnaire neuf à chaque fois : le fil du serveur lit l'ancien ou le nouveau, jamais un mélange.
        self._etat = {**ETAT_VIDE, **{cle: valeur for cle, valeur in etat.items() if cle in ETAT_VIDE}}

    # --- Marche et arrêt ---

    def _demarrer(self) -> None:
        self._erreur = ""
        self._adresse = ""
        hote = adresse_locale()
        if not hote:
            self._erreur = "Ce poste n'est relié à aucun réseau."
            return
        for port in PORTS:
            try:
                serveur = ThreadingHTTPServer((hote, port), _Requete)
            except OSError:
                continue
            serveur.daemon_threads = True
            serveur.telecommande = self
            serveur.dossier = self._dossier_appli
            self._serveur = serveur
            self._adresse = f"http://{hote}:{port}"
            with self._verrou:
                self._nouveau_code()
            threading.Thread(target=serveur.serve_forever, name="Telecommande", daemon=True).start()
            return
        self._erreur = "Aucun port libre pour la télécommande."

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
    erreur = Property(str, lambda self: self._erreur, notify=change)
    appareils = Property(int, lambda self: len(self._appareils), notify=change)
    qr = Property(str, _get_qr, notify=change)
