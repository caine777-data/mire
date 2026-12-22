"""
Pilote graphique : le faire charger dès la première ligne du lancement, à côté des imports.

À part d'allumage.py parce qu'il doit partir avant que Qt soit importé : ne rien importer de Qt ici.
"""

import struct
import sys
import threading

# La structure PIXELFORMATDESCRIPTOR de Windows.
TAILLE_FORMAT = 40
FENETRE_OPENGL_DOUBLE = 0x1 | 0x4 | 0x20      # PFD_DOUBLEBUFFER | PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL
BITS_COULEUR = 32


def precharger() -> None:
    """Windows : charge le pilote de la carte graphique dans un fil à part, pendant que le reste s'importe.

    La création de la première fenêtre le chargeait sur le fil d'interface (0,1 s mesurée). Demander un format de
    pixels suffit à le faire charger ; rien n'est choisi ni gardé. Un échec est sans suite : Qt le chargera lui-même.
    """
    if sys.platform != "win32":
        return

    def charger() -> None:
        import ctypes
        from ctypes import wintypes

        ctypes.WinDLL("opengl32")       # avant gdi32.ChoosePixelFormat, qui ne sait que lui demander
        user32, gdi32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        user32.GetDC.argtypes, user32.GetDC.restype = [wintypes.HWND], wintypes.HDC
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        gdi32.ChoosePixelFormat.argtypes = [wintypes.HDC, ctypes.c_void_p]
        # PIXELFORMATDESCRIPTOR : taille, version, drapeaux (fenêtre, OpenGL, double tampon), type, bits de couleur.
        format_voulu = ctypes.create_string_buffer(struct.pack("<HHIBB", TAILLE_FORMAT, 1, FENETRE_OPENGL_DOUBLE, 0, BITS_COULEUR), TAILLE_FORMAT)
        ecran = user32.GetDC(None)
        if ecran:
            gdi32.ChoosePixelFormat(ecran, format_voulu)
            user32.ReleaseDC(None, ecran)

    threading.Thread(target=charger, name="préchargement du pilote graphique", daemon=True).start()
