"""
Essai : le lecteur ne bloque jamais le fil d'interface sur mpv, son volume ne recule pas, ses ombrages ne s'entassent pas.

Les fonctions bloquantes de libmpv sont remplacées par des versions qui notent tout appel venu du fil d'interface,
puis on rejoue ouverture, son, pause, saut, vitesse, pistes et arrêt sur un film fabriqué par mpv (deux pistes son,
aucun fichier requis). Un appel bloquant attend le cœur de mpv : il a déjà figé Mire (audit 0.75.1, I1 et C4).

Lancement : python test_fil_interface.py   (code de sortie 1 si un contrôle échoue)
"""
import logging
import os
import sys
import tempfile
import threading
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import mpv  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from mire import lecteur as module_lecteur  # noqa: E402
from mire.lecteur import OMBRAGES_GARDES, LecteurMpv  # noqa: E402

TITRE = "av://lavfi:sine=frequency=440:duration=30[out0];sine=frequency=300:duration=30[out1]"
BLOQUANTES = ("_mpv_get_property", "_mpv_set_property", "_mpv_set_property_string", "_mpv_command", "_mpv_command_node", "_mpv_command_string")
PERIODE_MS = 50
REPIT_MS = 700      # le temps que mpv réponde aux commandes envoyées et que Qt remette ses signaux
CRANS = 12

echecs: list[str] = []


def controler(condition: bool, message: str) -> None:
    if not condition:
        echecs.append(message)


def surveiller(appels: list[str]) -> None:
    """Note les appels bloquants du fil d'interface. À poser une fois le lecteur construit : sa construction en fait."""
    def entourer(nom: str, fonction):
        def appel(*arguments):
            if threading.current_thread() is threading.main_thread():
                appels.append(f"{nom} depuis {sys._getframe(2).f_code.co_name}")
            return fonction(*arguments)
        return appel

    for nom in BLOQUANTES:
        if hasattr(mpv, nom):
            setattr(mpv, nom, entourer(nom, getattr(mpv, nom)))


def essayer_les_ombrages(lecteur: LecteurMpv) -> None:
    """Promène un curseur « Affiner » : seuls les derniers fichiers restent, et celui en service est toujours là."""
    for contraste in range(1, 41):
        lecteur.appliquer({"image": "naturelle", "affiner": {"contraste": contraste}})
        en_service = Path(lecteur._options_posees["glsl-shaders"])
        controler(en_service.exists(), f"L'ombrage en service a été effacé (contraste {contraste})")
    restants = list(module_lecteur.DOSSIER_OMBRAGES.glob("*.glsl"))
    controler(len(restants) == OMBRAGES_GARDES, f"{len(restants)} ombrages gardés au lieu de {OMBRAGES_GARDES}")


def essayer_un_dossier_temporaire_plein(lecteur: LecteurMpv) -> None:
    """L'ombrage ne s'écrit pas : l'image reste telle quelle, mais les autres réglages du titre s'appliquent."""
    normal = module_lecteur.DOSSIER_OMBRAGES
    un_fichier = normal / "un fichier"
    un_fichier.write_text("x", encoding="utf-8")
    module_lecteur.DOSSIER_OMBRAGES = un_fichier / "ombrages"
    try:
        lecteur.appliquer({"image": "naturelle", "affiner": {"contraste": 33}, "decalage_son_ms": 250})
    except OSError as erreur:
        controler(False, f"Ombrage refusé par le disque : {type(erreur).__name__} remonte")
    controler(lecteur._options_posees["audio-delay"] == 0.25, "Ombrage refusé par le disque : le décalage du son n'est pas appliqué")
    controler(lecteur._options_posees["glsl-shaders"] == "", "Ombrage refusé par le disque : mpv en reçoit quand même un")
    module_lecteur.DOSSIER_OMBRAGES = normal
    lecteur.appliquer({})


def main() -> None:
    appli = QGuiApplication(sys.argv)
    lecteur = LecteurMpv()
    lecteur.mpv["vid"] = "no"
    lecteur.mpv["ao"] = "null"
    lecteur.contexte_rendu = object()     # sans surface de rendu, « ouvrir » attendrait une fenêtre
    lecteur.garderTrace(False)
    annonces, volumes, refus, appels = [], [], [], []
    lecteur.pisteChoisie.connect(lambda genre, langue: annonces.append((genre, langue)))
    lecteur.sonChanged.connect(lambda: volumes.append(lecteur.volume))
    garde = logging.Handler()
    garde.emit = lambda ligne: refus.append(ligne.getMessage())
    module_lecteur.journal.addHandler(garde)
    module_lecteur.DOSSIER_OMBRAGES = Path(tempfile.mkdtemp(prefix="essai_ombrages_"))
    surveiller(appels)

    def ouvrir() -> None:
        lecteur.reglerVolume(20)
        lecteur.ouvrir(TITRE, 0)
        attendre_le_titre()

    def attendre_le_titre() -> None:
        if not (lecteur._charge and lecteur.duree > 0 and lecteur.position > 0):
            QTimer.singleShot(PERIODE_MS, attendre_le_titre)
            return
        controler(len(lecteur.pistesSon) == 2, f"Pistes son vues : {lecteur.pistesSon}")
        volumes.clear()
        for _cran in range(CRANS):
            lecteur.changerVolume(5)
        lecteur.basculerMuet()
        controler((lecteur.volume, lecteur.muet) == (80, True), f"Son annoncé aussitôt : {lecteur.volume}, coupé {lecteur.muet}")
        lecteur.pisteSonSuivante()
        lecteur.reglerVitesse(1.5)
        lecteur.basculerPause()
        lecteur.allerA(12)      # appel surveillé seulement : mpv ne sait pas sauter dans un son fabriqué (voir test_lecteur.py)
        essayer_les_ombrages(lecteur)
        essayer_un_dossier_temporaire_plein(lecteur)
        QTimer.singleShot(REPIT_MS, apres_les_gestes)

    def apres_les_gestes() -> None:
        etat = {nom: lu_par_mpv(nom) for nom in ("volume", "mute", "speed", "pause", "aid")}
        controler(etat["volume"] == 80 and etat["mute"] is True, f"mpv n'a pas le son demandé : {etat}")
        controler((lecteur.volume, lecteur.muet) == (80, True), f"Le son retenu a changé seul : {lecteur.volume}, coupé {lecteur.muet}")
        controler(volumes == sorted(volumes), f"Le volume a reculé pendant les crans : {volumes}")
        controler(etat["speed"] == 1.5 and etat["pause"] is True and lecteur.enPause, f"Vitesse ou pause non suivie : {etat}")
        controler(etat["aid"] == 2 and annonces == [("son", "#2")], f"Piste suivante : {etat['aid']}, annonces {annonces}")
        controler(lecteur._poses_de_son == 0, f"{lecteur._poses_de_son} pose(s) de son sans réponse")
        # Un changement venu de mpv lui-même est suivi.
        lecteur.mpv.command_async("set", "volume", "35")
        lecteur.basculerPause()
        lecteur.basculerPause()
        # Une commande refusée va au journal, une seule fois, et la suite répond encore.
        lecteur._poser("option-qui-n-existe-pas", 1)
        lecteur._poser("option-qui-n-existe-pas", 2)
        lecteur.arreter()
        QTimer.singleShot(REPIT_MS, conclure)

    def lu_par_mpv(nom: str):
        # Lecture de contrôle, faite dans un fil à part pour ne pas compter parmi les appels surveillés.
        resultat = []
        fil = threading.Thread(target=lambda: resultat.append(getattr(lecteur.mpv, nom.replace("-", "_"))))
        fil.start()
        fil.join(5)
        return resultat[0] if resultat else None

    def conclure() -> None:
        controler(lecteur.volume == 35, f"Un volume changé par mpv n'est pas suivi : {lecteur.volume}")
        controler(lu_par_mpv("pause") is True, "Deux bascules de pause rapprochées ne se sont pas annulées")
        controler(len(refus) == 2 and "Ombrage" in refus[0] and "option-qui-n-existe-pas" in refus[1], f"Refus au journal : {refus}")
        controler(not appels, "Appels bloquants du fil d'interface : " + ", ".join(sorted(set(appels))))
        appli.quit()

    QTimer.singleShot(0, ouvrir)
    QTimer.singleShot(20000, lambda: (echecs.append("Essai trop long"), appli.quit()))
    appli.exec()
    for echec in echecs:
        print("ÉCHEC ", echec)
    print("Fil d'interface : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.stdout.flush()
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
