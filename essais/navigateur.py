"""
Outil d'essai (pas un test_*.py) : pilote un navigateur sans fenêtre pour essayer la vraie page du téléphone.

Edge ou Chrome, déjà présent sur le poste et sur les machines de la CI, est commandé par son protocole d'outils
(« DevTools Protocol ») : une WebSocket locale, parlée ici avec la seule bibliothèque standard. Le navigateur imite un
téléphone (largeur, appuis du doigt) et garde son profil dans un dossier jetable.

Le serveur de Mire répond depuis le fil principal (boucle Qt) : pendant chaque attente, « entretemps » est appelée
pour que cette boucle tourne, sinon la page et l'essai s'attendraient l'un l'autre.
"""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

NOMS = ("msedge", "google-chrome", "chrome", "chromium")
CHEMINS_WINDOWS = (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe")
DEMARRAGE_MAX_S = 30
REPONSE_MAX_S = 20
PAS_S = 0.02                # attente la plus longue avant de rendre la main à la boucle Qt
LARGEUR, HAUTEUR = 390, 844
TEXTE, FERMETURE, PING = 1, 8, 9        # natures d'une trame WebSocket


def trouver() -> str:
    """Le chemin d'un navigateur utilisable, ou « "" »."""
    for nom in NOMS:
        if chemin := shutil.which(nom):
            return chemin
    for racine in filter(None, map(os.environ.get, ("ProgramFiles(x86)", "ProgramFiles"))):
        for fin in CHEMINS_WINDOWS:
            if (Path(racine) / fin).exists():
                return str(Path(racine) / fin)
    return ""


class Navigateur:
    """Un navigateur sans fenêtre sur une page vide. À employer avec « with »."""

    def __init__(self, entretemps) -> None:
        self._entretemps = entretemps
        self.evenements: list[dict] = []        # tout ce que le navigateur annonce (journal, requêtes) dans l'ordre
        self._numero = 0
        self._recu = b""
        self._prise: socket.socket | None = None
        self._profil = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self._processus = subprocess.Popen(
            [trouver(), "--headless=new", "--remote-debugging-port=0", f"--user-data-dir={self._profil.name}", "--no-first-run",
             "--disable-gpu", "--disable-extensions", "--disable-background-networking", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self._brancher()
        except BaseException:
            self.fermer()
            raise

    def __enter__(self) -> "Navigateur":
        return self

    def __exit__(self, *_exception) -> None:
        self.fermer()

    # --- Liaison ---

    def _brancher(self) -> None:
        # Le navigateur choisit un port libre et l'écrit dans ce fichier.
        fichier, fin = Path(self._profil.name) / "DevToolsActivePort", time.monotonic() + DEMARRAGE_MAX_S
        while not (fichier.exists() and fichier.read_text().count("\n")):
            if time.monotonic() > fin:
                raise TimeoutError("Le navigateur n'a pas démarré.")
            time.sleep(PAS_S)
        port = int(fichier.read_text().splitlines()[0])
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=REPONSE_MAX_S) as reponse:
            page = next(p for p in json.load(reponse) if p["type"] == "page")
        chemin = page["webSocketDebuggerUrl"].split(str(port), 1)[1]
        self._prise = socket.create_connection(("127.0.0.1", port), timeout=REPONSE_MAX_S)
        cle = base64.b64encode(os.urandom(16)).decode()
        self._prise.sendall((f"GET {chemin} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                             f"Sec-WebSocket-Key: {cle}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        while b"\r\n\r\n" not in self._recu:
            self._recu += self._prise.recv(4096)
        self._recu = self._recu.split(b"\r\n\r\n", 1)[1]
        self._prise.settimeout(PAS_S)
        for domaine in ("Page", "Runtime", "Log", "Network"):
            self.demander(domaine + ".enable")
        self.demander("Emulation.setDeviceMetricsOverride", width=LARGEUR, height=HAUTEUR, deviceScaleFactor=1, mobile=True)
        self.demander("Emulation.setTouchEmulationEnabled", enabled=True)

    def _ecrire(self, texte: str) -> None:
        # Une trame du client est toujours masquée (règle du protocole) ; un masque nul est permis et se relit mieux.
        corps = texte.encode()
        longueur = bytes([0x80 | len(corps)]) if len(corps) < 126 else (
            b"\xfe" + struct.pack(">H", len(corps)) if len(corps) < 65536 else b"\xff" + struct.pack(">Q", len(corps)))
        self._prise.settimeout(REPONSE_MAX_S)
        self._prise.sendall(bytes([0x80 | TEXTE]) + longueur + b"\0\0\0\0" + corps)
        self._prise.settimeout(PAS_S)

    def _trame(self) -> tuple[int, bool, bytes] | None:
        """Une trame complète déjà reçue (nature, dernière, corps), ou None s'il en manque un bout."""
        if len(self._recu) < 2:
            return None
        taille, debut = self._recu[1] & 0x7F, 2
        if taille >= 126:
            debut = 4 if taille == 126 else 10
            if len(self._recu) < debut:
                return None
            taille = int.from_bytes(self._recu[2:debut], "big")
        if len(self._recu) < debut + taille:
            return None
        nature, derniere, corps = self._recu[0] & 0x0F, bool(self._recu[0] & 0x80), self._recu[debut:debut + taille]
        self._recu = self._recu[debut + taille:]
        return nature, derniere, corps

    def _messages(self):
        """Les messages arrivés, en laissant tourner la boucle de l'appelant quand il n'y en a pas."""
        morceaux = b""
        while True:
            while (trame := self._trame()) is not None:
                nature, derniere, corps = trame
                if nature == FERMETURE:
                    raise ConnectionError("Le navigateur a fermé la liaison.")
                if nature == PING:
                    continue
                morceaux += corps
                if derniere:
                    yield json.loads(morceaux)
                    morceaux = b""
            self._entretemps()
            try:
                self._recu += self._prise.recv(1 << 20)
            except TimeoutError:
                if not morceaux:
                    yield None

    def demander(self, methode: str, **parametres) -> dict:
        self._numero += 1
        self._ecrire(json.dumps({"id": self._numero, "method": methode, "params": parametres}))
        fin = time.monotonic() + REPONSE_MAX_S
        for message in self._messages():
            if message and message.get("id") == self._numero:
                if "error" in message:
                    raise RuntimeError(f"{methode} : {message['error']}")
                return message["result"]
            if message:
                self.evenements.append(message)
            if time.monotonic() > fin:
                raise TimeoutError(methode)
        raise AssertionError("la liaison ne s'arrête que par une exception")

    # --- Gestes ---

    def ouvrir(self, adresse: str) -> None:
        self.demander("Page.navigate", url=adresse)
        self.attendre("document.readyState === 'complete' && location.href !== 'about:blank'")

    def evaluer(self, expression: str):
        """La valeur d'une expression JavaScript évaluée dans la page."""
        rendu = self.demander("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in rendu:
            raise RuntimeError(rendu["exceptionDetails"].get("exception", {}).get("description", "erreur dans la page"))
        return rendu["result"].get("value")

    def attendre(self, expression: str, delai_s: float = REPONSE_MAX_S) -> bool:
        """Vrai dès que l'expression l'est, faux si elle ne le devient pas dans le délai."""
        fin = time.monotonic() + delai_s
        while time.monotonic() < fin:
            if self.evaluer(expression):
                return True
            self.patienter(0.05)
        return False

    def patienter(self, secondes: float) -> None:
        fin = time.monotonic() + secondes
        while time.monotonic() < fin:
            self._entretemps()
            time.sleep(PAS_S / 2)

    def toucher(self, selecteur: str) -> None:
        """Un appui du doigt au milieu de l'élément : un vrai geste, pas un click() de script."""
        x, y = self.evaluer(f"(() => {{ const r = document.querySelector({json.dumps(selecteur)}).getBoundingClientRect();"
                            " return [r.x + r.width / 2, r.y + r.height / 2]; })()")
        self.demander("Input.dispatchTouchEvent", type="touchStart", touchPoints=[{"x": x, "y": y}])
        self.demander("Input.dispatchTouchEvent", type="touchEnd", touchPoints=[])

    def glisser(self, selecteur: str, parts: list[float], lever: str = "touchEnd") -> None:
        """Pose le doigt sur l'élément, le mène aux endroits donnés (parts de sa largeur), puis le lève.

        « lever » : "touchEnd" ; "touchCancel" quand le système reprend le geste ; "" pour laisser le doigt posé.
        """
        x, y, largeur, hauteur = self.evaluer(f"(() => {{ const r = document.querySelector({json.dumps(selecteur)}).getBoundingClientRect();"
                                              " return [r.x, r.y, r.width, r.height]; })()")
        for rang, part in enumerate(parts):
            self.demander("Input.dispatchTouchEvent", type="touchMove" if rang else "touchStart",
                          touchPoints=[{"x": x + part * largeur, "y": y + hauteur / 2}])
        self.patienter(0.1)         # le navigateur ne livre les mouvements à la page qu'à l'image suivante
        if lever:
            self.lever(lever)

    def lever(self, nature: str = "touchEnd") -> None:
        self.demander("Input.dispatchTouchEvent", type=nature, touchPoints=[])

    def photographier(self, fichier: Path) -> None:
        fichier.write_bytes(base64.b64decode(self.demander("Page.captureScreenshot", format="png")["data"]))

    def plaintes(self) -> list[str]:
        """Ce que le navigateur a reproché à la page : erreurs de script et refus de la règle de contenu (CSP)."""
        self.evaluer("0")       # ramasse ce qui est encore en route
        dites = [f"{e['params']['entry']['text']} {e['params']['entry'].get('url', '')}" for e in self.evenements if e.get("method") == "Log.entryAdded" and e["params"]["entry"]["level"] == "error"]
        return dites + [str(e["params"]["exceptionDetails"].get("exception", {}).get("description", e["params"]["exceptionDetails"]["text"])) for e in self.evenements if e.get("method") == "Runtime.exceptionThrown"]

    def fermer(self) -> None:
        if self._prise is not None:
            self._prise.close()
        self._processus.kill()
        self._processus.wait()
        self._profil.cleanup()
