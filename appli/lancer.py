"""
Mire, prototype : point d'entrée.

Prépare libmpv et OpenGL, relie le lecteur à la bibliothèque, charge l'interface
QML et ferme le tout dans l'ordre. Lancement : python lancer.py [fichier ...]   (voir mire/ouvrir_fichier.py)

Variables d'essai (facultatives) :
  MIRE_CAPTURE=chemin.png  enregistre une capture de la fenêtre après quelques secondes
  MIRE_QUITTER=1           quitte après la capture
  MIRE_VUE=Films           ouvre directement un rayon (« fin » : la mire de fin des programmes ; « guide » : le Guide, chaîne 0)
  MIRE_DEPART=3            ouvre la mire de réglage à cette étape (1 à 5), même avec une bibliothèque garnie
  MIRE_VISITE=3            ouvre la visite guidée à cette étape (1 à 7)
  MIRE_LIRE=1              lance le premier titre du rayon ouvert
  MIRE_DOSSIER=chemin      ajoute ce dossier au rayon de MIRE_VUE (ou Films)
  MIRE_HEURE=21:07         fige l'horloge des chaînes ; MIRE_JOUR=2026-12-14 fige leur date
  MIRE_CHAINE=1            lance cette chaîne en cours de route
  MIRE_SAGA=8091           ouvre la page de cette saga (identifiant TMDB de la collection) dans le rayon affiché
  MIRE_A_VERIFIER=1        avec MIRE_VUE=reglages : ouvre la page « Fichiers à vérifier »
  MIRE_CLE_REFUSEE=1       fait comme si TMDB avait refusé la clé (section « Vie privée » des réglages), sans rien demander à TMDB
  MIRE_LIGNEE=1            avec MIRE_LIRE=1 (et MIRE_RANG=n, le titre à lire dans le rayon) : lance la lignée du morceau
  MIRE_FICHE=1             ouvre la page d'un film du rayon affiché (2 : avec le panneau « Corriger » et sa recherche de fiche) ; MIRE_RANG=3 choisit lequel
  MIRE_LANGUE=fr           impose la langue de l'interface (voir mire/langue.py), quel que soit le réglage
  MIRE_REGION=en_US        fait comme si le système était dans cette langue et cette région (langue du premier lancement, heures sur 12 h)
  MIRE_OUVERTURE=aucune    saute l'animation d'ouverture (ou « reduite » : logo fixe, « complete »)
  MIRE_DECOUVRIR=1         montre le message « Découvrir Mire » (tu sur des données d'essai, sinon)
  MIRE_PLANTER=1           fait tomber Mire dès l'ouverture du journal, pour constater plantage.log
  MIRE_ESSAI=1             appli compilée seulement : sans elle, les variables d'essai y sont ignorées
"""

import faulthandler
import hashlib
import locale
import logging
import os
import sqlite3
import subprocess
import sys
import threading
import time

DEBUT = time.perf_counter()
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

DOSSIER = Path(__file__).parent
# Appli compilée (PyInstaller) : la bibliothèque de mpv est rangée avec les autres, dans le dossier de l'appli.
# Depuis les sources, elle reste dans le dossier du banc d'essai (elle n'est pas dans le dépôt : 118 Mo).
EST_COMPILEE = getattr(sys, "frozen", False)


# Dans l'appli compilée, les leviers d'essai MIRE_* n'ont pas cours : un utilisateur qui en aurait un dans son
# environnement (copié d'un tuto, laissé par un essai) ouvrirait Mire sur une vue d'essai, sur un autre dossier de
# données, ou la ferait quitter seule (audit 0.61, C5). Restent permis les diagnostics, qui ne changent rien à
# l'usage, et la clé TMDB. MIRE_ESSAI=1 les rend tous : la compilation ouvre l'appli qu'elle vient de fabriquer
# avec MIRE_CAPTURE et MIRE_QUITTER, et n'aurait sans cela aucun moyen de l'essayer.
LEVIERS_PERMIS_COMPILEE = {"MIRE_CHRONO", "MIRE_TRACE_FIGE", "MIRE_CLE_TMDB"}


def ecarter_leviers_d_essai() -> None:
    """Retire de l'environnement les variables MIRE_* d'essai quand Mire tourne compilée. Sans effet depuis les sources ni avec MIRE_ESSAI=1."""
    if not EST_COMPILEE or os.environ.get("MIRE_ESSAI") == "1":
        return
    for nom in [n for n in os.environ if n.upper().startswith("MIRE_") and n.upper() not in LEVIERS_PERMIS_COMPILEE]:
        del os.environ[nom]


def entier_d_environnement(nom: str) -> int:
    """La variable `nom` lue comme un entier ; 0 si elle est absente ou n'est pas un nombre (un levier mal tapé
    ne doit pas empêcher Mire de démarrer)."""
    try:
        return int(os.environ.get(nom) or 0)
    except ValueError:
        return 0


# Tout de suite, au chargement du module : le dossier des données (MIRE_DONNEES) est lu plus bas, à l'import.
ecarter_leviers_d_essai()
# MIRE_LIBMPV : pour essayer depuis les sources une autre bibliothèque (la compilation LGPL de la CI).
DOSSIER_LIBMPV = Path(sys._MEIPASS) if EST_COMPILEE else Path(os.environ.get("MIRE_LIBMPV") or DOSSIER.parent / "banc_qml" / "libmpv")
# python-mpv cherche libmpv au moment de l'import : dans le PATH sous Windows (libmpv-2.dll), par les
# chemins de bibliothèques du système ailleurs. Mac compilé : libmpv.dylib est dans l'appli, on l'y envoie.
# Linux : libmpv est celle du système (paquet libmpv2), Mire ne l'embarque pas.
os.environ["PATH"] = str(DOSSIER_LIBMPV) + os.pathsep + os.environ["PATH"]
if EST_COMPILEE and sys.platform == "darwin":
    os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = str(DOSSIER_LIBMPV) + os.pathsep + os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "")

from mire import pilote_graphique  # noqa: E402  (avant Qt : le pilote se charge pendant son import)

pilote_graphique.precharger()

from PySide6.QtCore import Q_ARG, QCoreApplication, QLockFile, QMetaObject, Qt, QTimer, QUrl  # noqa: E402  (après la modification du PATH)
from PySide6.QtGui import QGuiApplication, QIcon, QSurfaceFormat  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine, QQmlContext, qmlRegisterType  # noqa: E402
from PySide6.QtQuick import QQuickWindow, QSGRendererInterface  # noqa: E402

# Seulement ce qu'il faut pour montrer la fenêtre : les services s'importent dans relier_services, pendant l'ouverture.
from mire import allumage as mise_en_route  # noqa: E402
from mire import choix_langue, journal, langue, ouvrir_fichier  # noqa: E402
from mire.fichiers import dossier_inscriptible, message_dossier_refuse  # noqa: E402
from mire.lecteur import LecteurMpv  # noqa: E402
from mire.reglages import Reglages  # noqa: E402
from mire.version import VERSION  # noqa: E402


def dossier_donnees() -> Path:
    """Où Mire range sa base, ses réglages et ses vignettes.

    Depuis les sources : à côté du code. Appli installée : dans le dossier de données de
    l'utilisateur, car le dossier d'installation est remplacé à chaque mise à jour.
    MIRE_DONNEES : dossier à part, pour les essais (la vraie bibliothèque n'est pas touchée).
    """
    if os.environ.get("MIRE_DONNEES"):
        return Path(os.environ["MIRE_DONNEES"])
    if not EST_COMPILEE:
        return DOSSIER / "donnees"
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "Mire"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Mire"
    return Path.home() / ".local" / "share" / "Mire"


DOSSIER_DONNEES = dossier_donnees()

# Temps laissé à Qt et à mpv pour se défaire proprement à la fermeture ; au-delà, on quitte quand même.
DELAI_FERMETURE_MS = 2000
# Une sortie son bloquée (HDMI éteint, casque perdu) retient l'arrêt de mpv sur le fil d'interface, et le délai ci-dessus avec
# lui. Celui-ci court dans un fil à part ; plus long, il ne sert que si l'autre n'a pas pu.
DELAI_ARRET_FORCE_S = 3

# La dernière version d'OpenGL que macOS sait fournir.
OPENGL_MAC = (4, 1)

# Windows : numéro du réglage « Afficher les animations » (SPI_GETCLIENTAREAANIMATION).
# Ailleurs, le même réglage se lit par une commande du système : elle, et ce qu'elle répond quand les animations sont réduites.
ANIMATIONS_MAC = (["defaults", "read", "com.apple.universalaccess", "reduceMotion"], "1")
ANIMATIONS_LINUX = (["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"], "false")
REPONSE_DU_SYSTEME_S = 1
ALERTE_MAC = 'on run {message}\ndisplay alert "Mire" message message as critical\nend run'
REGLAGE_ANIMATIONS_WINDOWS = 0x1042
# Une seule Mire par dossier de données : deux qui écrivent la même base et les mêmes réglages se marchent dessus.
NOM_VERROU = "mire.verrou"
# Nom du canal local par lequel une seconde Mire réveille la première et lui remet ses fichiers ; propre au dossier de
# données, pour qu'une Mire d'essai sur un autre dossier ne réveille pas celle de l'utilisateur.
CANAL_REVEIL = "mire-" + hashlib.sha1(str(DOSSIER_DONNEES).encode()).hexdigest()[:12]
BOITE_ERREUR = 0x10       # MB_ICONERROR : la boîte de message de Windows, avec l'icône d'erreur


def mouvement_reduit() -> bool:
    """Vrai si l'utilisateur a demandé moins d'animations dans les réglages de son système."""
    if sys.platform != "win32":
        commande, reduites = ANIMATIONS_MAC if sys.platform == "darwin" else ANIMATIONS_LINUX
        try:
            return subprocess.run(commande, capture_output=True, text=True, timeout=REPONSE_DU_SYSTEME_S).stdout.strip() == reduites
        except (OSError, subprocess.SubprocessError):
            return False        # commande absente : comme une lecture refusée sous Windows
    import ctypes
    from ctypes import wintypes

    animations = wintypes.BOOL(True)
    lu = ctypes.windll.user32.SystemParametersInfoW(REGLAGE_ANIMATIONS_WINDOWS, 0, ctypes.byref(animations), 0)
    # Lecture refusée : on garde l'animation, c'est le comportement normal.
    return bool(lu) and not animations.value


def horloge_des_chaines() -> datetime:
    """L'heure que suivent les chaînes : l'heure réelle, sauf si MIRE_JOUR ou MIRE_HEURE la figent pour un essai."""
    maintenant = datetime.now()
    if os.environ.get("MIRE_JOUR"):
        maintenant = datetime.combine(datetime.strptime(os.environ["MIRE_JOUR"], "%Y-%m-%d").date(), maintenant.time())
    if os.environ.get("MIRE_HEURE"):
        maintenant = datetime.combine(maintenant.date(), datetime.strptime(os.environ["MIRE_HEURE"], "%H:%M").time())
    return maintenant


def mode_ouverture(choisie: str) -> str:
    """Quelle ouverture jouer : "complete", "reduite" (logo fixe) ou "aucune".

    MIRE_OUVERTURE l'impose pour les essais. Sinon c'est le réglage « Animation d'ouverture »,
    sauf que le système a le dernier mot : s'il demande moins d'animations, la complète devient le logo fixe.
    """
    impose = os.environ.get("MIRE_OUVERTURE", "")
    if impose:
        return impose
    if choisie == "complete" and mouvement_reduit():
        return "reduite"
    return choisie


def reglages_du_lancement() -> Reglages:
    """Les réglages lus avant que les services existent : la langue et l'animation décident de ce qui se montre en premier."""
    return Reglages(DOSSIER_DONNEES / "reglages.json", lambda _chemin: "")


# Le temps que l'accueil réapparaisse après le film, avant ce qui a été remis à plus tard (voir Bibliotheque.finir_le_lancement).
DELAI_FIN_DE_LANCEMENT_MS = 1500
PERIODE_BATTEMENT_MS = 50
SEUIL_FIGE_MS = 250       # au-delà, un geste de l'utilisateur reste sans réponse visible


def chrono(etape: str) -> None:
    """Diagnostic : avec MIRE_CHRONO=1, écrit dans la console le temps écoulé depuis le lancement à chaque étape."""
    if os.environ.get("MIRE_CHRONO") == "1" and sys.stderr is not None:
        print(f"chrono {etape} : {(time.perf_counter() - DEBUT) * 1000:.0f} ms", file=sys.stderr, flush=True)


def prevenir_et_quitter(message: str) -> None:
    """Dit pourquoi Mire ne peut pas s'ouvrir, puis quitte. L'interface n'existe pas encore à ce stade."""
    logging.getLogger(__name__).error(message)
    if sys.platform == "win32":
        # Boîte du système : l'appli installée n'a pas de console où lire le message.
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "Mire", BOITE_ERREUR)
    else:
        # Le message passe en argument, jamais dans le texte d'une commande : il peut porter des guillemets.
        boites = [["osascript", "-e", ALERTE_MAC, message]] if sys.platform == "darwin" else [
            ["zenity", "--error", "--no-markup", "--title=Mire", f"--text={message}"], ["kdialog", "--title", "Mire", "--error", message]]
        for boite in boites:
            try:
                subprocess.run(boite, capture_output=True)
                break
            except OSError:
                continue        # celle-là n'est pas installée ; sans aucune, il reste le journal
    journal.fermer()
    sys.exit(1)


def refuser_le_dossier(application: QCoreApplication) -> None:
    """Dit que le dossier de données ne s'écrit pas, puis quitte. La langue n'est pas encore chargée à ce stade."""
    try:
        code = choix_langue.au_lancement(reglages_du_lancement(), deja_installee=True)
    except OSError:
        code = langue.LANGUE_D_ORIGINE      # les réglages ne se lisent même pas
    langue.charger(application, code, choix_langue.region_du_poste())
    prevenir_et_quitter(message_dossier_refuse(DOSSIER_DONNEES))


def main() -> int:
    # Avant tout le reste : ce qui échoue au démarrage est ce qu'on a le plus besoin de lire (voir mire/journal.py).
    dossier_journal = journal.installer(DOSSIER_DONNEES / "journal", VERSION)
    chrono("modules chargés")
    if os.environ.get("MIRE_PLANTER") == "1":
        # Une vraie violation d'accès, que Python ne rattrape pas : seul moyen de voir si plantage.log se remplit
        # dans l'appli compilée. Avant toute fenêtre : le contrôle marche aussi sur une machine sans OpenGL.
        faulthandler._sigsegv()
    # mpv ne sait dessiner dans la scène que par OpenGL : on impose ce moteur
    # à Qt Quick, qui prendrait Direct3D par défaut sous Windows.
    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_UseDesktopOpenGL)
    # Diagnostic : MIRE_TRACE_FIGE=<secondes> écrit dans la console ce que fait chaque fil au bout de ce délai,
    # pour savoir où l'appli s'est figée. Sans effet sur une appli qui s'est fermée avant.
    delai_trace = entier_d_environnement("MIRE_TRACE_FIGE")
    if delai_trace and sys.stderr is not None:
        faulthandler.dump_traceback_later(delai_trace, file=sys.stderr)
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
    if sys.platform == "darwin":
        # macOS ne donne un OpenGL moderne (celui que mpv attend) que si on demande le profil « core » ;
        # sans cela il sert la version 2.1. NON ESSAYÉ sur un vrai Mac à ce jour.
        forme = QSurfaceFormat()
        forme.setVersion(*OPENGL_MAC)
        forme.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        QSurfaceFormat.setDefaultFormat(forme)
    application = ouvrir_fichier.creer_application(sys.argv)
    # Sous macOS et Linux, Qt règle le programme sur la langue du système ; mpv refuse alors de démarrer
    # (il lit ses nombres avec un point, pas une virgule). On lui rend l'écriture « C » des nombres.
    locale.setlocale(locale.LC_NUMERIC, "C")
    application.setApplicationName("Mire")
    application.setWindowIcon(QIcon(str(DOSSIER / "mire" / "icone" / "mire.png")))
    qmlRegisterType(LecteurMpv, "Mire", 1, 0, "LecteurMpv")
    qmlRegisterType(mise_en_route.Amorce, "Mire", 1, 0, "Amorce")

    try:
        DOSSIER_DONNEES.mkdir(parents=True, exist_ok=True)
    except OSError:
        refuser_le_dossier(application)
    verrou = QLockFile(str(DOSSIER_DONNEES / NOM_VERROU))
    verrou.setStaleLockTime(0)        # jamais périmé par l'âge : Qt reconnaît seul le verrou d'un programme mort
    demande = ouvrir_fichier.lire_arguments(sys.argv[1:])
    place_prise = not verrou.tryLock(0)
    if place_prise and not dossier_inscriptible(DOSSIER_DONNEES):
        refuser_le_dossier(application)     # aucune autre Mire à attendre : c'est le verrou qui n'a pas pu s'écrire
    # Mire est déjà ouverte : elle se montre et lit ces fichiers. Si elle se fermait, celle-ci prend sa place et continue.
    if place_prise and not ouvrir_fichier.remettre_ou_remplacer(CANAL_REVEIL, demande.chemins, lambda: verrou.tryLock(0)):
        journal.fermer()
        sys.exit(0)
    # Avant tout écran, et avant la bibliothèque : ses vues SQL écrivent des textes affichés.
    premiers_reglages = reglages_du_lancement()
    code_langue = choix_langue.au_lancement(premiers_reglages, deja_installee=(DOSSIER_DONNEES / "mire.sqlite").is_file())
    code_langue = langue.charger(application, code_langue, choix_langue.region_du_poste())
    # Tout de suite, avant la bibliothèque : une seconde Mire peut apporter un fichier pendant que celle-ci se charge.
    ouvreur = ouvrir_fichier.Ouvreur(demande)
    ouvreur.ecouter(CANAL_REVEIL)
    application.ouvreur = ouvreur       # lu sur Mac seulement (ouvrir_fichier.ApplicationMac)

    # L'ouverture joue pendant que les services puis l'interface se construisent : c'est l'allumage qui appelle
    # relier_services, une fois la fenêtre à l'écran (voir mire/allumage.py).
    moteur = QQmlApplicationEngine()
    services = SimpleNamespace()

    def preparer() -> None:
        # Appelée depuis Qt, qu'une exception ne traverse pas : on quitte d'ici, sans achever une interface sans services.
        try:
            en_canape = str(premiers_reglages.valeur("canape")) == "oui"
            services.__dict__.update(relier_ou_secourir(moteur, allumage.fenetre, dossier_journal, ouvreur, en_canape))
            langues = choix_langue.ChoixLangue(application, services.reglages, moteur, code_langue)
            langues.a_redire += [services.bibliotheque.changer_de_langue, services.fiches.suivre_la_langue, services.telecommande.change.emit]
            moteur.rootContext().setContextProperty("langues", langues)
            services.langues = langues       # le QML ne le garde pas en vie
        except SystemExit as sortie:
            os._exit(sortie.code)
        except Exception:
            sys.excepthook(*sys.exc_info())
            journal.fermer()
            os._exit(1)

    dossier_qml = DOSSIER / "mire" / "qml"
    # Venu d'un double-clic sur un fichier, on attend le film, pas l'animation : son nom se montre en attendant.
    ouverture = mode_ouverture("fichier" if ouvreur.aOuvrir() else str(premiers_reglages.valeur("ouverture")))
    allumage = mise_en_route.Allumage(moteur, QUrl.fromLocalFile(str(dossier_qml / "Ouverture.qml")),
                                      ouverture, preparer, chrono, ouvreur.premier_nom())
    allumage.charger(QUrl.fromLocalFile(str(dossier_qml / "Principal.qml")))
    chrono("interface chargée")
    if not moteur.rootObjects():
        print("L'interface (Principal.qml) n'a pas pu être chargée.", file=sys.stderr)
        return 1
    return animer(application, verrou, allumage, services, ouvreur)


def relier_ou_secourir(moteur: QQmlApplicationEngine, fenetre: QQuickWindow, dossier_journal: Path, ouvreur: ouvrir_fichier.Ouvreur,
                       en_canape: bool) -> dict:
    """relier_services ; si la bibliothèque est abîmée, demande quoi faire et recommence. « a_dire » : le message à montrer ensuite."""
    a_dire = ""
    while True:
        try:
            return {**relier_services(moteur.rootContext(), dossier_journal, ouvreur), "a_dire": a_dire}
        except sqlite3.DatabaseError as erreur:
            # Importé ici : presque aucun lancement n'en a besoin.
            from mire import secours
            if not secours.est_abimee(erreur):
                raise
            logging.getLogger(__name__).error("Bibliothèque abîmée : %s", erreur)
        # Hors du « except » : l'erreur y garde ouverte la base qu'il faut déplacer.
        # relier_services n'est pas allé jusqu'à le donner au QML, et la mire de service le lit.
        moteur.rootContext().setContextProperty("application", {"version": VERSION, "mouvementReduit": mouvement_reduit()})
        try:
            a_dire = secours.proposer(moteur, fenetre, DOSSIER / "mire" / "qml", DOSSIER_DONNEES, en_canape)
        except OSError:
            logging.getLogger(__name__).exception("Remise en état impossible")
            prevenir_et_quitter(secours.message_echec())
        if a_dire is None:
            journal.fermer()
            sys.exit(0)


def relier_services(contexte: QQmlContext, dossier_journal: Path, ouvreur: ouvrir_fichier.Ouvreur) -> dict:
    """Crée la bibliothèque et les services, les relie entre eux et les donne au QML. Les rend par leur nom."""
    # Importés ici et non en tête : 0,2 s de moins avant que l'ouverture ne se montre.
    from mire.bibliotheque import BaseTropRecente, Bibliotheque
    from mire.chaines import Chaines
    from mire.fiches import Fiches
    from mire.maj import Veille
    from mire.partage import Partage
    from mire.radios import Radios
    from mire.reseau import Reseau
    from mire.seances import Seances
    from mire.synchro import Synchro
    from mire.telecommande import Telecommande, chaines_pour_telephone, resultats_pour_telephone, suite_pour_telephone

    try:
        bibliotheque = Bibliotheque(DOSSIER_DONNEES, sondes_retenues=True, fichier_d_abord=ouvreur.aOuvrir())
    except BaseTropRecente as refus:
        prevenir_et_quitter(str(refus))
    ouvreur.bibliotheque = bibliotheque
    bibliotheque.aujourdhui = lambda: horloge_des_chaines().date()
    reglages = Reglages(DOSSIER_DONNEES / "reglages.json", lambda chemin: bibliotheque.infos(chemin).get("rayon", ""))
    bibliotheque.tri_de = lambda rayon: reglages.valeur(f"tri@{rayon}")
    reseau = Reseau()
    synchro = Synchro(bibliotheque, reglages, DOSSIER_DONNEES)
    veille = Veille(VERSION, DOSSIER_DONNEES)
    chaines = Chaines(bibliotheque, horloge_des_chaines)
    fiches = Fiches(bibliotheque, reglages, DOSSIER_DONNEES)
    if os.environ.get("MIRE_CLE_REFUSEE") == "1":
        # Montre l'état « clé refusée » sans faire refuser une vraie clé par TMDB.
        fiches._noter_echec("essai", True)
    radios = Radios(bibliotheque)
    telecommande = Telecommande(DOSSIER_DONNEES, DOSSIER / "mire", reglages)
    telecommande.fournisseurs = {"chaines": lambda _texte: {"chaines": chaines_pour_telephone(chaines)},
                                 "recherche": lambda texte: {"resultats": resultats_pour_telephone(bibliotheque, texte)},
                                 "suite": lambda _texte: {"suite": suite_pour_telephone(bibliotheque, telecommande.suite())}}
    partage = Partage(bibliotheque.base, bibliotheque.noterPosition, lambda: reglages.valeur("partage") == "oui",
                      bibliotheque.albums_en_memoire)
    for signal in (bibliotheque.profilsChanged, bibliotheque.restauree):
        signal.connect(partage.oublier)
    telecommande.fournisseurs.update(partage.fournisseurs())

    def suivre_seuil_vu(cle: str = "") -> None:
        # Clé vide : tout a pu changer (lancement, restauration). Les autres réglages ne concernent pas ces trois services.
        if cle not in ("", "part_vu", "generiques_auto", "antenne_jeunesse", "rendez_vous", "accueil_sans_vus"):
            return
        bibliotheque.part_vu = float(reglages.valeur("part_vu"))
        bibliotheque.regler_accueil_sans_vus(reglages.valeur("accueil_sans_vus") == "oui")
        bibliotheque.ecoute_active = reglages.valeur("generiques_auto") == "oui"
        chaines.regler_jeunesse(str(reglages.valeur("antenne_jeunesse")))
        chaines.regler_rendez_vous(str(reglages.valeur("rendez_vous")))

    reglages.regle.connect(suivre_seuil_vu)
    bibliotheque.restauree.connect(reglages.relire)
    bibliotheque.fichiersDeplaces.connect(reglages.suivre_deplacements)
    suivre_seuil_vu()

    contexte.setContextProperty("bibliotheque", bibliotheque)
    contexte.setContextProperty("reglages", reglages)
    contexte.setContextProperty("reseau", reseau)
    contexte.setContextProperty("synchro", synchro)
    contexte.setContextProperty("veille", veille)
    contexte.setContextProperty("chaines", chaines)
    contexte.setContextProperty("fiches", fiches)
    contexte.setContextProperty("radios", radios)
    # Journal des lectures (voir seances.py) : invisible, il prépare le bilan de l'année.
    seances = Seances(bibliotheque)
    seances.hors_bibliotheque = ouvreur.est_hors_bibliotheque
    contexte.setContextProperty("seances", seances)
    contexte.setContextProperty("telecommande", telecommande)
    contexte.setContextProperty("ouvreur", ouvreur)
    contexte.setContextProperty("application", {"version": VERSION, "dossierDonnees": str(DOSSIER_DONNEES), "dossierJournal": QUrl.fromLocalFile(str(dossier_journal)).toString(), "mouvementReduit": mouvement_reduit()})
    for nom in ("rayon", "reprendre", "recents", "films", "series", "perso", "elements", "playlists"):
        contexte.setContextProperty("modele" + nom.capitalize(), getattr(bibliotheque, "modele_" + nom))
    contexte.setContextProperty("essai", {
        "capture": os.environ.get("MIRE_CAPTURE", ""),
        "quitter": os.environ.get("MIRE_QUITTER", "") == "1",
        "vue": os.environ.get("MIRE_VUE", ""),
        "lire": os.environ.get("MIRE_LIRE", "") == "1",
        "section": os.environ.get("MIRE_SECTION", ""),
        "depart": entier_d_environnement("MIRE_DEPART"),
        "visite": entier_d_environnement("MIRE_VISITE"),
        "volet": os.environ.get("MIRE_VOLET", "") == "1",
        "chaine": entier_d_environnement("MIRE_CHAINE"),
        "fiche": entier_d_environnement("MIRE_FICHE"),
        "rang": entier_d_environnement("MIRE_RANG"),
        "saga": entier_d_environnement("MIRE_SAGA"),
        "aVerifier": os.environ.get("MIRE_A_VERIFIER") == "1",
        "lignee": os.environ.get("MIRE_LIGNEE") == "1",
        # Sur des données d'essai, le message « Découvrir Mire » prendrait le focus au milieu d'un autre essai : sur demande.
        "decouvrir": "MIRE_DONNEES" not in os.environ or os.environ.get("MIRE_DECOUVRIR") == "1",
        "delaiCapture": entier_d_environnement("MIRE_DELAI_CAPTURE"),
    })
    chrono("bibliothèque et services prêts")
    # Tous, même ceux qu'« animer » n'emploie pas : le QML ne les garde pas en vie.
    return {"bibliotheque": bibliotheque, "reglages": reglages, "reseau": reseau, "synchro": synchro, "veille": veille,
            "chaines": chaines, "fiches": fiches, "radios": radios, "telecommande": telecommande, "partage": partage, "seances": seances}


def arreter_de_force() -> None:
    """Dernier recours, depuis un fil à part : le fil d'interface ne répond plus. Ce qui compte est déjà enregistré."""
    logging.getLogger(__name__).warning("Fermeture : mpv ne rend pas la main, arrêt forcé.")
    journal.fermer()
    os._exit(0)


def animer(application: QGuiApplication, verrou: QLockFile, allumage: mise_en_route.Allumage, services: SimpleNamespace,
           ouvreur: ouvrir_fichier.Ouvreur) -> int:
    """Branche la fenêtre construite sur les services, fait vivre l'appli, puis ferme le tout dans l'ordre."""
    bibliotheque, reglages, synchro, veille = services.bibliotheque, services.reglages, services.synchro, services.veille
    chaines, telecommande, seances = services.chaines, services.telecommande, services.seances
    fenetre = allumage.fenetre
    # La première image de l'interface, et non de la fenêtre : celle-ci est déjà à l'écran pour l'ouverture.
    premiere_image = allumage.interface_construite()
    if not allumage.retenue_longue:      # sinon les chaînes se composent tout de suite : l'accueil se découvre garni
        chaines.attendre_premiere_image(premiere_image)
    bibliotheque.precharger_morceaux_apres(premiere_image)
    premiere_image.frameSwapped.connect(bibliotheque.laisser_sonder)
    premiere_image.frameSwapped.connect(lambda: chrono("première image de l'interface"))
    if allumage.ouverture is not None:
        allumage.ouverture.terminee.connect(lambda: chrono("ouverture terminée"))
    # La fenêtre est devenue active avant que le QML l'écoute (onActiveChanged de Principal.qml) : on rattrape ce passage.
    if allumage.ouverture is not None and fenetre.isActive():
        bibliotheque.actualiser()
    telecommande.fenetre = fenetre
    # Diagnostic (MIRE_CHRONO=1) : un battement toutes les 50 ms ; s'il arrive en retard, l'interface était figée.
    if os.environ.get("MIRE_CHRONO") == "1":
        dernier = {"t": time.perf_counter()}

        def battre() -> None:
            ecart_ms = (time.perf_counter() - dernier["t"]) * 1000
            dernier["t"] = time.perf_counter()
            if ecart_ms > SEUIL_FIGE_MS:
                chrono(f"interface figée {ecart_ms:.0f} ms, jusqu'à")

        battement = QTimer(fenetre, interval=PERIODE_BATTEMENT_MS)
        battement.timeout.connect(battre)
        battement.start()
    # Mise à jour en un clic : l'installeur est lancé, Mire se ferme par le chemin habituel (mpv arrêté proprement).
    veille.pretAFermer.connect(fenetre.close)
    lecteur = fenetre.findChild(LecteurMpv, "lecteur")
    lecteur.a_enregistrer.connect(bibliotheque.noterPosition)
    lecteur.coupe.connect(bibliotheque.noterCoupure)
    seances.suivre(lecteur)
    application.aboutToQuit.connect(seances.clore)
    from mire.essais_gestes import programmer_gestes
    programmer_gestes(fenetre, os.environ.get("MIRE_GESTES", ""), telecommande)
    if os.environ.get("MIRE_DOSSIER"):
        bibliotheque.ajouterDossier(QUrl.fromLocalFile(os.environ["MIRE_DOSSIER"]), os.environ.get("MIRE_VUE", "Films"))

    def signaler_affichage() -> None:
        # mpv cale sa cadence sur les affichages réels de l'écran.
        if lecteur.contexte_rendu is not None:
            lecteur.contexte_rendu.report_swap()

    # Connexion directe : ce signal est émis par le fil de rendu, où mpv attend d'être prévenu.
    # Elle n'existe que pendant une lecture : hors lecture, mpv n'attend rien, et c'est un appel Python de moins
    # par image sur le fil de rendu.
    suivi_affichage = {"branche": False}

    def suivre_lecture() -> None:
        en_lecture = bool(lecteur.chemin)
        if en_lecture and not suivi_affichage["branche"]:
            fenetre.frameSwapped.connect(signaler_affichage, Qt.ConnectionType.DirectConnection)
        elif not en_lecture and suivi_affichage["branche"]:
            fenetre.frameSwapped.disconnect(signaler_affichage)
        suivi_affichage["branche"] = en_lecture

    lecteur.cheminChanged.connect(suivre_lecture)
    suivre_lecture()

    # Fermeture : la fenêtre se cache, Qt défait sa scène et prévient depuis le fil de rendu, où le lecteur
    # rend le contexte de dessin de mpv ; mpv est ensuite arrêté et l'appli quitte (voir lecteur.py).
    # Le délai est un garde-fou : si Qt ne prévient pas, on quitte quand même, sans toucher à mpv.
    application.setQuitOnLastWindowClosed(False)
    fenetre.sceneGraphInvalidated.connect(lecteur.liberer_rendu, Qt.ConnectionType.DirectConnection)
    lecteur.ferme.connect(application.quit)

    arret_force = threading.Timer(DELAI_ARRET_FORCE_S, arreter_de_force)
    arret_force.daemon = True

    def surveiller_fermeture() -> None:
        if not fenetre.isVisible():
            ouvreur.fermer()
            QTimer.singleShot(DELAI_FERMETURE_MS, application.quit)
            if arret_force.is_alive():
                return
            try:
                # Avant que mpv ne s'arrête, et non après : un arrêt forcé ne perd alors ni réglage ni position.
                reglages.vider()
                bibliotheque._valider()
            finally:
                arret_force.start()

    fenetre.visibleChanged.connect(surveiller_fermeture)

    if ouvreur.aOuvrir():
        def finir_le_lancement() -> None:
            # Un demi-instant de calcul : jamais pendant un film, dont il ferait sauter des images.
            if not fenetre.property("videoOuverte"):
                bibliotheque.finir_le_lancement()

        attente = QTimer(fenetre, singleShot=True, interval=DELAI_FIN_DE_LANCEMENT_MS)
        attente.timeout.connect(finir_le_lancement)
        fenetre.videoOuverteChanged.connect(attente.start)
        attente.start()     # un morceau de musique ou un fichier refusé n'ouvre pas la vidéo

    if services.a_dire:
        # Une fois l'interface découverte : le message ne reste que quelques secondes.
        decouverte = premiere_image.frameSwapped if allumage.ouverture is None else allumage.ouverture.terminee
        decouverte.connect(lambda: QMetaObject.invokeMethod(fenetre, "dire", Q_ARG("QVariant", services.a_dire)))
    ouvreur.fenetre_prete(fenetre)
    code = application.exec()
    arret_force.cancel()      # mpv a rendu la main : la suite (synchronisation comprise) prend le temps qu'il lui faut
    # La position de reprise a été notée à la fermeture de la fenêtre (onClosing).
    reglages.vider()      # le volume s'écrit avec un temps de retard : ne pas perdre le dernier
    telecommande.fermer()
    synchro.fermer()      # dépose l'état final pour les autres postes, avant de fermer la base
    bibliotheque.fermer()
    # La place n'est rendue qu'ici : une Mire lancée sur un fichier l'attend peut-être, et ouvrirait la même base.
    verrou.unlock()
    if not lecteur.arrete_proprement:
        print("Fermeture : mpv n'a pas pu être arrêté proprement (délai dépassé).", file=sys.stderr)
    # Sortie immédiate, même après un arrêt propre de mpv : tout est enregistré, et laisser Python défaire
    # Qt objet par objet n'apporte rien à l'utilisateur (ordre de destruction fragile entre QML et Python).
    # Appli compilée sans console : les deux sorties n'existent pas.
    for sortie in (sys.stdout, sys.stderr):
        if sortie is not None:
            sortie.flush()
    journal.fermer()      # os._exit ne viderait pas les écritures en attente
    os._exit(code)

if __name__ == "__main__":
    sys.exit(main())
