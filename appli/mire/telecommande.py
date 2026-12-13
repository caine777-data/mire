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
AUTRES_ACTIONS = frozenset({"accueil", "lecture", "reculer", "avancer", "son_moins", "son_plus", "muet", "piste_son", "sous_titres", "generique",
                            "soiree",
                            # Celles-ci portent une valeur : un numéro de chaîne, un titre, un rang dans la file « À suivre ».
                            "chaine", "lire", "suite", "suite_monter", "suite_retirer"})
DELAI_REPONSE_S = 3                 # temps laissé au fil d'interface pour fournir une liste ; au-delà le téléphone reçoit une liste vide
TAILLE_MAX_VALEUR = 600             # caractères ; un chemin de fichier tient largement

ETAT_VIDE = {"titre": "", "sousTitre": "", "enLecture": False, "enPause": False, "position": 0, "duree": 0,
             "dansGenerique": False, "muet": False, "volume": 100, "pisteSon": "", "sousTitres": "", "chaine": 0,
             "soiree": False, "aSuivre": 0}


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


# --- Listes montrées au téléphone (dressées sur le fil d'interface) ---

FENETRE_CHAINES_MIN = 360           # assez loin pour connaître le programme suivant, même pendant un long film
RESULTATS_MAX = 30
LONGUEUR_MIN_RECHERCHE = 2
ENCRES_RAYONS = {"Films": "jaune", "Séries": "cyan", "Vidéos perso": "vert", "Musique": "magenta"}
UN_TITRE_DU_RAYON = {"Films": "Film", "Séries": "Série", "Vidéos perso": "Vidéo perso"}    # un résultat est un titre, pas un rayon
MINUTES_PAR_HEURE = 60
HEURES_PAR_JOUR = 24


def _heure_dite(minute: float) -> str:
    return f"{int(minute // MINUTES_PAR_HEURE) % HEURES_PAR_JOUR} h {int(minute % MINUTES_PAR_HEURE):02d}"


def _duree_dite(secondes: float) -> str:
    minutes = round(secondes / MINUTES_PAR_HEURE)
    if minutes < MINUTES_PAR_HEURE:
        return f"{max(1, minutes)} min"
    return f"{minutes // MINUTES_PAR_HEURE} h {minutes % MINUTES_PAR_HEURE:02d}"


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
            "ensuite": f"{suivant['titre']}, {_heure_dite(suivant['debut'])}" if suivant else "",
            # Une chaîne sans programme à cette heure se dit en relâche, avec sa raison quand elle en donne une.
            "relache": "" if en_cours else (chaine["relache"] or "Pas d'émission à cette heure."),
        })
    return lignes


def resultats_pour_telephone(bibliotheque, texte: str) -> list[dict]:
    """Les titres trouvés. L'identifiant rendu au téléphone est le chemin du fichier : il le renvoie tel quel pour lire."""
    if len(texte.strip()) < LONGUEUR_MIN_RECHERCHE:
        return []
    return [_ligne(titre) for titre in bibliotheque.trouver(texte, RESULTATS_MAX)]


def suite_pour_telephone(bibliotheque, chemins: list[str]) -> list[dict]:
    """La file « À suivre », dans l'ordre de passage."""
    return [_ligne(titre) for titre in bibliotheque.decrire_chemins(chemins)]


def _ligne(titre: dict) -> dict:
    """Un titre tel que la page le montre dans une liste."""
    precisions = [UN_TITRE_DU_RAYON.get(titre["rayon"], titre["rayon"]), titre["sous_titre"]] + ([_duree_dite(titre["duree"])] if titre["duree"] else [])
    return {"id": titre["chemin"], "titre": titre["titre"], "precision": " · ".join(p for p in precisions if p),
            "encre": ENCRES_RAYONS.get(titre["rayon"], "gris")}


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
            elif telecommande.recevoir(str(donnees.get("action", "")), str(donnees.get("valeur", ""))):
                self._repondre(HTTPStatus.NO_CONTENT)
            else:
                self._repondre(HTTPStatus.BAD_REQUEST)
        elif self.path == "/api/liste":
            if not self._autorise():
                self._json(HTTPStatus.UNAUTHORIZED, {"erreur": "jeton"})
            else:
                liste = telecommande.demander(str(donnees.get("quoi", "")), str(donnees.get("texte", "")))
                if liste is None:
                    self._repondre(HTTPStatus.BAD_REQUEST)
                else:
                    self._json(HTTPStatus.OK, liste)
        else:
            self._repondre(HTTPStatus.NOT_FOUND)


class Telecommande(QObject):
    """Le serveur de la télécommande et ce que la page Réglages en montre."""

    change = Signal()               # actif, adresse, code ou nombre d'appareils ont changé
    commande = Signal(str, str)     # une action du téléphone et sa valeur, émises sur le fil d'interface juste avant d'agir
    _recue = Signal(str, str)       # les mêmes, telles qu'elles arrivent du fil du serveur
    _question = Signal(object)      # une liste demandée par le téléphone : le fil d'interface la remplit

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
        self._suite: list[str] = []     # la file « À suivre », telle que l'interface l'a publiée en dernier
        self._adresse = ""
        self._erreur = ""
        self._recue.connect(self._executer)
        self._question.connect(self._repondre_liste)
        # Qui sait dresser chaque liste (« chaines », « recherche ») : posé par le lanceur, appelé sur le fil d'interface.
        self.fournisseurs: dict = {}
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

    def recevoir(self, action: str, valeur: str = "") -> bool:
        """Fil du serveur : passe l'action au fil d'interface ; faux si elle n'existe pas."""
        if (action not in TOUCHES and action not in AUTRES_ACTIONS) or len(valeur) > TAILLE_MAX_VALEUR:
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
        return self._etat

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
