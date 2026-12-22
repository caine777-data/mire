"""
Essai : une radio se fait entendre tout de suite, même avec « Même volume d'un fichier à l'autre » (allumé d'origine).

Ce filtre écoute près de huit secondes d'avance : un direct, qui n'arrive qu'à la vitesse du son, restait muet d'autant.
Un petit serveur local tient lieu de radio : deux secondes d'avance, puis le rythme du direct. Le son n'est envoyé nulle part.
Lancement : python test_radio_sans_attente.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtGui import QGuiApplication  # noqa: E402

from mire.lecteur import LecteurMpv  # noqa: E402
from mire.reglages import DEFAUTS  # noqa: E402
from mire.reglages_mpv import FILTRE_VOLUME_EGAL  # noqa: E402

CADENCE, OCTETS_PAR_S = 44100, 44100 * 4        # stéréo, seize bits
AVANCE_S, PAS_S = 2, 0.1
ATTENTE_ADMISE_S = 5        # sans la correction : plus de sept secondes
echecs: list[str] = []


class Radio(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.end_headers()
        sans_fin = 0xFFFFFFFF       # un direct n'a pas de longueur
        try:
            self.wfile.write(struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", sans_fin, b"WAVE", b"fmt ", 16, 1, 2, CADENCE, OCTETS_PAR_S, 4, 16, b"data", sans_fin))
            self.wfile.write(bytes(OCTETS_PAR_S * AVANCE_S))
            while True:
                time.sleep(PAS_S)
                self.wfile.write(bytes(int(CADENCE * PAS_S) * 4))
        except OSError:
            pass        # l'essai est fini : le lecteur a raccroché

    def log_message(self, *_arguments) -> None:
        pass


def controler(nom: str, condition: bool, detail: object = "") -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom + (f"   {detail}" if detail != "" else ""))
    if not condition:
        echecs.append(nom)


def attendre(application, condition, delai_s: float) -> float:
    """Le temps mis par la condition à être vraie, ou le délai entier."""
    debut = time.monotonic()
    while not condition() and time.monotonic() - debut < delai_s:
        application.processEvents()
        time.sleep(0.02)
    return time.monotonic() - debut


def main() -> int:
    serveur = ThreadingHTTPServer(("127.0.0.1", 0), Radio)
    serveur.daemon_threads = True
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    application = QGuiApplication(sys.argv)
    lecteur = LecteurMpv()
    lecteur.mpv["ao"] = "null"
    lecteur.contexte_rendu = object()       # sans surface de rendu, « ouvrir » attendrait une fenêtre qui ne viendra pas

    controler("le volume égal est allumé d'origine", DEFAUTS["volume_egal"] is True)
    lecteur.appliquer(dict(DEFAUTS))
    lecteur.ouvrir(f"http://127.0.0.1:{serveur.server_port}/radio", 0.0)
    lecteur.mesurerNiveaux(True)            # comme dans Mire : les barres battent pendant une radio
    duree = attendre(application, lambda: bool(lecteur.mpv.audio_out_params), 12)
    controler("la radio se fait entendre tout de suite", duree < ATTENTE_ADMISE_S, f"{duree:.1f} s")
    lecteur.appliquer(dict(DEFAUTS))        # un réglage touché pendant l'écoute ne remet pas l'attente
    controler("le filtre reste écarté pendant la radio", FILTRE_VOLUME_EGAL not in lecteur._options_posees["af"])
    lecteur.ouvrir(str(ICI / "absent.mkv"), 0.0)
    controler("un fichier retrouve son volume égal", FILTRE_VOLUME_EGAL in lecteur._options_posees["af"])
    print(f"\n{len(echecs)} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)      # mpv et le serveur tournent encore : rien ne sert de les attendre
