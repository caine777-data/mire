"""
Banc d'essai vidéo : mpv dessiné dans la scène Qt Quick, interface par-dessus.

Vérifie le point risqué de la piste PySide6 + QML : le rendu de chaque image
vidéo passe par une fonction Python appelée dans le fil de rendu de Qt.
Mesure la cadence de l'interface, le temps passé dans ce rendu et les images
perdues par mpv, puis enregistre une capture réduite comme preuve visuelle.

Dépendances : PySide6-Essentials, python-mpv, libmpv-2.dll (dossier libmpv).
Windows seulement en l'état : la recherche des fonctions OpenGL passe par WGL.
"""

import ctypes
import json
import os
import statistics
import sys
import time
from pathlib import Path

DOSSIER = Path(__file__).parent
# python-mpv cherche libmpv-2.dll dans le PATH au moment de l'import.
os.environ["PATH"] = str(DOSSIER / "libmpv") + os.pathsep + os.environ["PATH"]

import mpv  # noqa: E402  (doit suivre la modification du PATH)
from PySide6.QtCore import QCoreApplication, QObject, Qt, QUrl, Signal, Slot  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtOpenGL import QOpenGLFramebufferObject  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterType  # noqa: E402
from PySide6.QtQuick import QQuickFramebufferObject, QQuickWindow, QSGRendererInterface  # noqa: E402

FICHIER_VIDEO = DOSSIER / "essai_4k60.mp4"
FICHIER_RESULTATS = DOSSIER / "resultats_video.json"
FICHIER_CAPTURE = DOSSIER / "capture_video.png"
DOSSIER_JAQUETTES = DOSSIER / "jaquettes"

LARGEUR_CAPTURE = 800
SEUIL_SACCADE = 1.5


def jalon(nom: str) -> None:
    """Trace de diagnostic : écrit tout de suite le passage par une étape."""
    print(f"[jalon] {nom}", file=sys.stderr, flush=True)


# --- Accès aux fonctions OpenGL (Windows) ---

_opengl32 = ctypes.WinDLL("opengl32")
_opengl32.wglGetProcAddress.restype = ctypes.c_void_p
_opengl32.wglGetProcAddress.argtypes = [ctypes.c_char_p]
_kernel32 = ctypes.WinDLL("kernel32")
_kernel32.GetProcAddress.restype = ctypes.c_void_p
_kernel32.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]

# wglGetProcAddress renvoie ces valeurs au lieu d'une adresse en cas d'échec.
_ADRESSES_INVALIDES = (None, 0, 1, 2, 3, 0xFFFFFFFFFFFFFFFF)


def _adresse_fonction_gl(_contexte, nom: bytes) -> int:
    """Donne à mpv l'adresse d'une fonction OpenGL du contexte courant."""
    adresse = _opengl32.wglGetProcAddress(nom)
    if adresse in _ADRESSES_INVALIDES:
        # Les fonctions d'OpenGL 1.1 ne sont exportées que par opengl32.dll.
        adresse = _kernel32.GetProcAddress(_opengl32._handle, nom)
    return adresse or 0


# --- Élément QML qui affiche la vidéo ---

class RenduMpv(QQuickFramebufferObject.Renderer):
    """Dessine l'image mpv dans le tampon de l'élément. Vit dans le fil de rendu."""

    def __init__(self, lecteur: "LecteurMpv") -> None:
        super().__init__()
        self._lecteur = lecteur
        self._contexte: mpv.MpvRenderContext | None = None
        # Référence gardée : ctypes libérerait sinon la fonction de rappel.
        self._rappel_gl = mpv.MpvGlGetProcAddressFn(_adresse_fonction_gl)

    def createFramebufferObject(self, taille) -> QOpenGLFramebufferObject:
        jalon("createFramebufferObject")
        if self._contexte is None:
            self._contexte = mpv.MpvRenderContext(
                self._lecteur.mpv,
                "opengl",
                opengl_init_params={"get_proc_address": self._rappel_gl},
            )
            self._contexte.update_cb = self._lecteur.image_prete.emit
            self._lecteur.contexte_rendu = self._contexte
            self._lecteur.surface_prete.emit()
        return super().createFramebufferObject(taille)

    def render(self) -> None:
        if not self._lecteur.durees_rendu_ns:
            jalon("premier render")
        debut = time.perf_counter_ns()
        tampon = self.framebufferObject()
        self._contexte.render(
            flip_y=False,
            # Par défaut mpv fait patienter render() jusqu'à l'heure d'affichage
            # de l'image (jusqu'à 14 ms mesurés), ce qui gèle toute l'interface :
            # c'est Qt qui cadence l'affichage ici, pas mpv.
            block_for_target_time=False,
            opengl_fbo={"w": tampon.width(), "h": tampon.height(), "fbo": tampon.handle()},
        )
        self._lecteur.durees_rendu_ns.append(time.perf_counter_ns() - debut)


class LecteurMpv(QQuickFramebufferObject):
    """Élément QML « LecteurMpv » : une vidéo mpv posée dans la scène."""

    # mpv prévient depuis son propre fil : le signal ramène la demande
    # de redessin dans le fil d'interface, seul autorisé à appeler update().
    image_prete = Signal()
    # Émis par le fil de rendu quand mpv a sa surface de dessin. Ouvrir un
    # fichier avant cet instant fait abandonner la piste vidéo à mpv (image noire).
    surface_prete = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.mpv = mpv.MPV(vo="libmpv", hwdec="auto-safe", loop_file="inf")
        self.contexte_rendu: mpv.MpvRenderContext | None = None
        self.durees_rendu_ns: list[int] = []
        # Le tampon de Qt a l'axe vertical inversé par rapport à l'écran.
        self.setMirrorVertically(True)
        self.image_prete.connect(self.update)
        self._chemin_en_attente: str | None = None
        self.surface_prete.connect(self._lire_en_attente)

    def createRenderer(self) -> RenduMpv:
        jalon("createRenderer")
        return RenduMpv(self)

    @Slot(str)
    def lire(self, chemin: str) -> None:
        if self.contexte_rendu is None:
            self._chemin_en_attente = chemin
            return
        self.mpv.play(chemin)

    @Slot()
    def _lire_en_attente(self) -> None:
        if self._chemin_en_attente is not None:
            self.mpv.play(self._chemin_en_attente)
            self._chemin_en_attente = None


# --- Mesure ---

class Banc(QObject):
    """Rassemble les mesures en fin de scénario et ferme l'application."""

    def __init__(self) -> None:
        super().__init__()
        self.fenetre: QQuickWindow | None = None
        self.lecteur: LecteurMpv | None = None

    # Piège relevé ici : ne jamais appeler depuis Python une fonction Qt qui
    # attend le fil de rendu (grabWindow par exemple). Python garde son verrou
    # pendant l'attente, le fil de rendu en a besoin pour dessiner la vidéo,
    # et les deux se bloquent. La capture se fait donc côté QML, sans attente.

    @Slot("QVariantList")
    def terminer(self, intervalles_ms: list) -> None:
        intervalles = [float(i) for i in intervalles_ms]
        periode_ms = 1000 / self.fenetre.screen().refreshRate()
        durees_rendu_ms = [d / 1e6 for d in self.lecteur.durees_rendu_ns]
        lecteur = self.lecteur.mpv
        resultats = {
            "frequence_ecran_hz": round(self.fenetre.screen().refreshRate(), 1),
            "interface": {
                "images": len(intervalles),
                "images_par_seconde": round(1000 / statistics.mean(intervalles), 1),
                "intervalle_p99_ms": round(sorted(intervalles)[int(len(intervalles) * 0.99)], 2),
                "pire_intervalle_ms": round(max(intervalles), 1),
                "saccades": sum(1 for i in intervalles if i > SEUIL_SACCADE * periode_ms),
            },
            "rendu_python": {
                "appels": len(durees_rendu_ms),
                "duree_moyenne_ms": round(statistics.mean(durees_rendu_ms), 2),
                "duree_max_ms": round(max(durees_rendu_ms), 2),
            },
            "mpv": {
                "definition": f"{lecteur.width}x{lecteur.height}",
                "decodage_materiel": lecteur.hwdec_current,
                "cadence_estimee": round(lecteur.estimated_vf_fps or 0, 1),
                "images_perdues_affichage": lecteur.frame_drop_count,
                "images_perdues_decodeur": lecteur.decoder_frame_drop_count,
            },
        }
        FICHIER_RESULTATS.write_text(json.dumps(resultats, indent=2, ensure_ascii=False), "utf-8")
        print(json.dumps(resultats, indent=2, ensure_ascii=False), flush=True)
        # Sortie immédiate, sans démontage : arrêter mpv avant d'avoir libéré
        # son contexte de rendu (dans le fil de rendu) fait planter le processus.
        # La vraie appli devra faire ce démontage dans l'ordre ; le banc n'en a pas besoin.
        os._exit(0)


# --- Point d'entrée ---

def main() -> int:
    # Diagnostic de blocage : si BANC_PILES vaut un nombre de secondes, Python
    # écrit à cette échéance la pile de chaque fil, ce qui montre qui attend qui.
    if os.environ.get("BANC_PILES"):
        import faulthandler

        faulthandler.dump_traceback_later(float(os.environ["BANC_PILES"]), exit=True)

    # mpv ne sait dessiner dans la scène que par OpenGL : on impose ce moteur
    # à Qt Quick, qui prendrait Direct3D par défaut sous Windows.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_UseDesktopOpenGL)
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
    application = QGuiApplication(sys.argv)
    qmlRegisterType(LecteurMpv, "Banc", 1, 0, "LecteurMpv")

    banc = Banc()
    moteur = QQmlApplicationEngine()
    contexte = moteur.rootContext()
    contexte.setContextProperty("banc", banc)
    contexte.setContextProperty("cheminVideo", str(FICHIER_VIDEO))
    contexte.setContextProperty("cheminCapture", str(FICHIER_CAPTURE))
    contexte.setContextProperty("largeurCapture", LARGEUR_CAPTURE)
    contexte.setContextProperty("dossierJaquettes", QUrl.fromLocalFile(str(DOSSIER_JAQUETTES)).toString())
    moteur.load(QUrl.fromLocalFile(str(DOSSIER / "BancVideo.qml")))
    if not moteur.rootObjects():
        print("Le fichier BancVideo.qml n'a pas pu être chargé.", file=sys.stderr)
        return 1

    banc.fenetre = moteur.rootObjects()[0]
    banc.lecteur = banc.fenetre.findChild(LecteurMpv, "lecteur")

    def signaler_affichage() -> None:
        # mpv cale sa cadence sur les affichages réels de l'écran.
        if banc.lecteur.contexte_rendu is not None:
            banc.lecteur.contexte_rendu.report_swap()

    banc.fenetre.frameSwapped.connect(signaler_affichage, Qt.ConnectionType.DirectConnection)
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
