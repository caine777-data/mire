"""
Essai : les textes de Mire (Texte.qml, Titre.qml) écrivent leur contenu tel quel, sans l'interpréter en HTML.

Un titre, un artiste ou un nom de radio viennent de fichiers ou d'annuaires que Mire ne maîtrise pas.
Un Text QML laissé en AutoText interprète « <img src="http://…"> » et va chercher l'image : la simple
présence d'un morceau piégé dans la bibliothèque ferait partir une requête vers un tiers. L'essai pose
un tel texte dans les deux composants et écoute un petit serveur local : il ne doit recevoir aucune requête.

Lancement : python test_texte_brut.py   (code de sortie 1 si un contrôle échoue)
"""
import http.server
import os
import sys
import tempfile
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ICI = Path(__file__).parent
DOSSIER_QML = ICI.parent / "appli" / "mire" / "qml"
ATTENTE_MS = 2500     # le temps laissé à Qt pour aller chercher l'image, s'il le faisait

from PySide6.QtCore import QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402

requetes: list[str] = []


class Ecoute(http.server.BaseHTTPRequestHandler):
    """Note chaque requête reçue et répond 404 : seul le fait d'avoir été appelé compte."""

    def do_GET(self):  # noqa: N802 (nom imposé par http.server)
        requetes.append(self.path)
        self.send_response(404)
        self.end_headers()

    def log_message(self, *args):
        pass


def main() -> int:
    serveur = http.server.HTTPServer(("127.0.0.1", 0), Ecoute)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    piege = f'Artiste <img src=\\"http://127.0.0.1:{serveur.server_port}/pisteur.png\\"> <b>gras</b>'

    application = QGuiApplication(sys.argv)
    with tempfile.TemporaryDirectory() as dossier:
        page = Path(dossier) / "essai.qml"
        page.write_text(
            "import QtQuick\n"
            f'import "{DOSSIER_QML.as_uri()}"\n'
            "Window { visible: true; width: 600; height: 200\n"
            f'  Texte {{ objectName: "texte"; text: "{piege}" }}\n'
            f'  Titre {{ objectName: "titre"; y: 60; text: "{piege}" }}\n'
            "}\n",
            encoding="utf-8",
        )
        moteur = QQmlApplicationEngine()
        moteur.load(QUrl.fromLocalFile(str(page)))
        if not moteur.rootObjects():
            print("  ÉCHEC chargement de la page d'essai")
            return 1
        QTimer.singleShot(ATTENTE_MS, application.quit)
        application.exec()

    aucune = not requetes
    print(("  ok   " if aucune else "  ÉCHEC ") + f"aucune requête partie ({requetes})")
    serveur.shutdown()
    return 0 if aucune else 1


if __name__ == "__main__":
    code = main()
    # Sortie directe, comme les autres essais Qt : l'arrêt ordinaire de Python détruit les objets Qt dans le désordre.
    os._exit(code)
