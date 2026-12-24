"""
Sert la vraie page de télécommande avec un état inventé, pour la photographier sans lancer Mire ni ouvrir de port au réseau.

Rien n'est appairé : la page reçoit d'avance un faux jeton, et le serveur n'écoute que ce poste (127.0.0.1).
Lancement : python outils/demo/telephone_demo.py [port] [titre sous-titre]      puis ouvrir http://127.0.0.1:<port>/
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PAGE = Path(__file__).resolve().parents[2] / "appli" / "mire" / "telephone" / "page.html"
ETAT = {"titre": "Été 1995", "sousTitre": "Souvenirs, 3 clips", "enLecture": True, "enPause": False, "position": 312, "duree": 1020, "dansGenerique": False, "muet": False,
        "volume": 80, "pisteSon": "", "sousTitres": "", "chaine": 5, "soiree": False, "aSuivre": 0, "finProgrammes": 0}


class Requete(BaseHTTPRequestHandler):
    def _repondre(self, corps: bytes, nature: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", nature)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def do_GET(self) -> None:
        if self.path == "/":
            page = PAGE.read_text(encoding="utf-8").replace("<script>", "<script>localStorage.setItem('mire.jeton', 'demo');</script><script>", 1)
            self._repondre(page.encode(), "text/html; charset=utf-8")
        else:
            self._repondre(json.dumps(ETAT).encode(), "application/json")

    def do_POST(self) -> None:
        self._repondre(b"[]", "application/json")

    def log_message(self, *_) -> None:
        pass


if __name__ == "__main__":
    if len(sys.argv) > 3:
        ETAT.update(titre=sys.argv[2], sousTitre=sys.argv[3])
    HTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8792), Requete).serve_forever()
