"""
Mise à jour et blocage à distance, sur le modèle de PodAdmin.

L'appli lit deux petits fichiers sur un dépôt GitHub public :
  - version.json : {"version", "url", "notes", "notes_langues", "version_minimale", "obligatoire"}
    « notes » reste en français : les Mire d'avant la 0.93.0 ne lisent qu'elle. « notes_langues » : {"en": "..."}, facultatif.
  - etat.json    : {"bloque": true | false}
Elle n'envoie rien : ni identifiant, ni liste de fichiers.

Principes repris de PodAdmin :
  - jamais bloquant par accident : réseau coupé, fichier absent ou illisible ne changent rien ;
  - une mise à jour ordinaire s'annonce par un bandeau ; elle ne devient bloquante que si la
    publication l'a déclarée obligatoire ET que la version installée est sous le seuil ;
  - le blocage ne change que sur une réponse du serveur, et il est retenu sur le poste :
    couper le réseau ne le lève pas. Ce n'est pas une protection forte.

Installation en un clic (Windows, appli installée) : Mire télécharge l'installeur de la version annoncée,
compare son empreinte SHA-256 à celle de version.json, le lance en silence puis se ferme ; l'installeur
remplace les fichiers et relance Mire. Ailleurs (Mac, Linux, lancement depuis les sources), le bouton
ouvre la page de téléchargement : les builds n'y sont pas signés, le système refuserait une installation
automatique.
"""

import hashlib
import http.client
import json
import logging
import os
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from mire import langue
from mire.fichiers import remplacer_texte
from mire.langue import tr
from mire.reseau_tls import contexte_tls

journal = logging.getLogger(__name__)

DEPOT_PUBLIC = "caine777-data/mire-releases"
ADRESSE_VERSION = f"https://raw.githubusercontent.com/{DEPOT_PUBLIC}/main/version.json"
ADRESSE_ETAT = f"https://raw.githubusercontent.com/{DEPOT_PUBLIC}/main/etat.json"
ADRESSE_TELECHARGEMENT = f"https://github.com/{DEPOT_PUBLIC}/releases/latest"
DELAI_S = 5
JSON_MAX_OCTETS = 1024 * 1024               # version.json et etat.json pèsent quelques kilo-octets : au-delà, ce n'est pas eux
# --- Installation en un clic ---
NOM_INSTALLEUR = "Mire-Windows-Setup.exe"
DOSSIER_INSTALLEUR = "maj"                  # sous le dossier des données : toujours inscriptible, vidé à chaque essai
# L'adresse de l'installeur se construit ici, avec le seul numéro de version lu : un fichier publié ne peut pas
# envoyer l'appli chercher un programme ailleurs que dans les Releases du dépôt.
FORME_VERSION = re.compile(r"\d+(\.\d+){1,3}")
FORME_EMPREINTE = re.compile(r"[0-9a-f]{64}")
TAILLE_MAX_OCTETS = 600 * 1024 * 1024       # un installeur pèse environ 70 Mo ; au-delà, ce n'en est pas un
TAILLE_BLOC_OCTETS = 256 * 1024
DELAI_TELECHARGEMENT_S = 30                 # sans réponse du serveur pendant ce temps, on abandonne
# Inno Setup : sans assistant ni question, mais avec sa fenêtre d'avancement (l'utilisateur voit qu'il se passe quelque chose).
OPTIONS_INSTALLEUR = ("/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART")
ETAT_REPOS, ETAT_TELECHARGEMENT, ETAT_LANCEMENT, ETAT_ERREUR = "", "telechargement", "lancement", "erreur"
PERIODE_MS = 60 * 60 * 1000     # une appli laissée ouverte relit l'état toutes les heures
FICHIER_ETAT = "etat_distant.json"
# Essais d'écran seulement : montre un état sans passer par le réseau. Ne sait que montrer, jamais débloquer.
VARIABLE_ESSAI = "MIRE_ESSAI_ETAT"      # bloque | maj | obligatoire | installable


def comparer_versions(a: str, b: str) -> int:
    """Compare deux numéros de version : -1, 0 ou 1. Comparer les textes donnerait « 1.10.0 » < « 1.9.0 »."""

    def morceaux(version: str) -> list[int]:
        nombres = []
        for bloc in str(version or "0").strip().split("."):
            chiffres = ""
            for caractere in bloc:
                if not caractere.isdigit():
                    break       # « 2-beta » compte pour 2
                chiffres += caractere
            nombres.append(int(chiffres) if chiffres else 0)
        return nombres

    ma, mb = morceaux(a), morceaux(b)
    taille = max(len(ma), len(mb))
    ma += [0] * (taille - len(ma))      # « 1.2 » vaut « 1.2.0 »
    mb += [0] * (taille - len(mb))
    return (ma > mb) - (ma < mb)


def telecharger_json(adresse: str, delai: float = DELAI_S) -> dict | None:
    """Lit un fichier JSON distant. Renvoie None dès que quelque chose manque : la vérification est un confort."""
    if not adresse:
        return None
    requete = urllib.request.Request(adresse, headers={"User-Agent": "Mire", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(requete, timeout=delai, context=contexte_tls()) as reponse:
            # Un octet de plus que la borne suffit à savoir qu'elle est dépassée, sans rien lire au-delà.
            brut = reponse.read(JSON_MAX_OCTETS + 1)
        if len(brut) > JSON_MAX_OCTETS:
            raise ValueError(f"réponse de plus de {JSON_MAX_OCTETS} octets")
        donnees = json.loads(brut.decode("utf-8", "replace"))
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as erreur:
        journal.warning("Vérification impossible (%s) : %s", adresse.rsplit("/", 1)[-1], erreur)
        return None
    return donnees if isinstance(donnees, dict) else None


def etat_blocage(donnees: dict | None) -> bool | None:
    """True (bloqué), False (autorisé), None si le fichier ne dit rien d'exploitable.

    Seul un booléen explicite compte : un champ absent ou un texte ne doit ni bloquer ni débloquer.
    """
    bloque = (donnees or {}).get("bloque")
    return bloque if isinstance(bloque, bool) else None


def etat_mise_a_jour(version_installee: str, infos: dict | None) -> dict | None:
    """None si l'appli est à jour (ou si rien n'a pu être lu), sinon la version à proposer."""
    if not infos or not infos.get("version"):
        return None
    derniere = str(infos["version"]).strip()
    if comparer_versions(version_installee, derniere) >= 0:
        return None
    minimale = str(infos.get("version_minimale") or "").strip()
    sous_le_seuil = bool(minimale) and comparer_versions(version_installee, minimale) < 0
    return {
        "version": derniere,
        "notes": str(infos.get("notes") or ""),
        "notes_langues": infos.get("notes_langues"),
        # Obligatoire seulement sous le seuil : un simple retard ne doit jamais bloquer.
        "obligatoire": sous_le_seuil and infos.get("obligatoire") is True,
        # Empreinte de l'installeur Windows : sans elle (ou mal formée), pas d'installation en un clic.
        "sha256": empreinte_publiee(infos),
    }


def notes_dites(annonce: dict) -> str:
    """La phrase de l'annonce dans la langue de Mire. Sans traduction publiée, une phrase toute faite plutôt que du français."""
    if langue.courante() == langue.LANGUE_D_ORIGINE:
        return annonce["notes"]
    traduites = annonce.get("notes_langues")
    dite = traduites.get(langue.courante()) if isinstance(traduites, dict) else None
    return dite if dite and isinstance(dite, str) else tr("maj", "Une nouvelle version est disponible.")


def empreinte_publiee(infos: dict) -> str:
    empreinte = str(infos.get("sha256") or "").strip().lower()
    return empreinte if FORME_EMPREINTE.fullmatch(empreinte) else ""


def adresse_installeur(version: str) -> str:
    """Adresse de l'installeur d'une version dans les Releases du dépôt public, ou "" si le numéro est mal formé."""
    if not FORME_VERSION.fullmatch(version):
        return ""
    return f"https://github.com/{DEPOT_PUBLIC}/releases/download/v{version}/{NOM_INSTALLEUR}"


# Systèmes dont une version est publiée sur le dépôt public : Windows (installeur) et Mac (.dmg). Ailleurs (Linux),
# annoncer une version enverrait vers une page sans fichier pour ce système (décision de Cédric, 2026-12-18).
SYSTEMES_PUBLIES = ("win32", "darwin")


def versions_annoncees(systeme: str = sys.platform) -> bool:
    """Vrai si ce système reçoit l'annonce des nouvelles versions. Le blocage à distance, lui, vaut partout."""
    return systeme in SYSTEMES_PUBLIES


def installation_possible() -> bool:
    """Vrai pour l'appli Windows installée : c'est le seul cas où un installeur peut la remplacer."""
    return sys.platform == "win32" and getattr(sys, "frozen", False)


class ErreurInstallation(Exception):
    """Le téléchargement ou le contrôle de l'installeur a échoué ; le message est fait pour l'utilisateur."""


def telecharger_installeur(adresse: str, empreinte: str, destination: Path, avancer=lambda part: None) -> Path:
    """Télécharge l'installeur dans « destination » et le rend seulement si son empreinte SHA-256 est la bonne.

    avancer(part) reçoit l'avancement de 0 à 1 quand le serveur annonce la taille. Le fichier est écrit sous
    un nom provisoire : un téléchargement interrompu ne laisse jamais un installeur d'apparence complète.
    Lève ErreurInstallation dans tous les cas d'échec (réseau, disque, taille, empreinte).
    """
    provisoire = destination.with_suffix(".partiel")
    calcul = hashlib.sha256()
    requete = urllib.request.Request(adresse, headers={"User-Agent": "Mire"})
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(requete, timeout=DELAI_TELECHARGEMENT_S, context=contexte_tls()) as reponse, open(provisoire, "wb") as fichier:
            attendu = int(reponse.headers.get("Content-Length") or 0)
            recu = 0
            while bloc := reponse.read(TAILLE_BLOC_OCTETS):
                recu += len(bloc)
                if recu > TAILLE_MAX_OCTETS:
                    raise ErreurInstallation(tr("maj", "Le fichier reçu est trop gros pour être l'installeur de Mire."))
                calcul.update(bloc)
                fichier.write(bloc)
                if attendu:
                    avancer(min(1.0, recu / attendu))
        # Lue par blocs, une réponse coupée en route ne lève rien. À dire avant l'empreinte, qui accuserait le fichier publié.
        if recu < attendu:
            raise http.client.IncompleteRead(b"", attendu - recu)
        if calcul.hexdigest() != empreinte:
            raise ErreurInstallation(tr("maj", "Le fichier téléchargé n'est pas celui qui a été publié. Rien n'a été installé."))
        provisoire.replace(destination)
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as erreur:
        provisoire.unlink(missing_ok=True)
        journal.warning("Téléchargement de la mise à jour impossible : %s", erreur)
        raise ErreurInstallation(tr("maj", "Le téléchargement n'a pas abouti. Vérifiez la connexion, puis réessayez.")) from erreur
    except ErreurInstallation:
        provisoire.unlink(missing_ok=True)
        raise
    return destination


def lancer_installeur(chemin: Path) -> None:
    """Lance l'installeur détaché de Mire, qui peut alors se fermer sans l'emporter. Lève OSError s'il ne démarre pas."""
    detache = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    # Sans effet pour une appli compilée en dossier, comme Mire aujourd'hui ; indispensable si elle passait en un seul
    # fichier : l'appli relancée par l'installeur hériterait sinon du dossier temporaire de celle qui se ferme.
    environnement = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen([str(chemin), *OPTIONS_INSTALLEUR], creationflags=detache, close_fds=True, env=environnement)


class Veille(QObject):
    """Lit l'état publié au démarrage puis toutes les heures, sans jamais faire attendre l'interface."""

    change = Signal()
    installationChange = Signal()
    pretAFermer = Signal()              # l'installeur est lancé : la fenêtre doit se fermer pour lui laisser la place
    _recu = Signal(object, object)      # contenu de version.json et de etat.json (None si illisible)
    _avance = Signal(float)             # depuis le fil de téléchargement
    _telecharge = Signal(object)        # Path de l'installeur contrôlé, ou ErreurInstallation

    def __init__(self, version: str, dossier_donnees: Path, parent=None) -> None:
        super().__init__(parent)
        self._version = version
        self._fichier = dossier_donnees / FICHIER_ETAT
        self._bloquee = self._blocage_retenu()
        self._mise_a_jour: dict = {}
        self._dossier_installeur = dossier_donnees / DOSSIER_INSTALLEUR
        self._etat_installation = ETAT_REPOS
        self._avancement = 0.0
        self._erreur_installation = ""
        self._essai_installable = False
        self._annonce = versions_annoncees()
        self._recu.connect(self._appliquer)
        self._avance.connect(self._noter_avancement)
        self._telecharge.connect(self._finir_telechargement)
        essai = os.environ.get(VARIABLE_ESSAI, "")
        if essai:
            self._bloquee = self._bloquee or essai == "bloque"
            if essai in ("maj", "obligatoire", "installable"):
                # « installable » montre le bouton « Mettre à jour » ; la version 9.9.9 n'existe pas, un clic montre donc l'échec.
                self._essai_installable = essai == "installable"
                self._mise_a_jour = {"version": "9.9.9", "notes": "Version d'essai.", "notes_langues": {"en": "Test version."}, "obligatoire": essai == "obligatoire",
                                     "sha256": "0" * 64 if self._essai_installable else ""}
            return
        self._minuterie = QTimer(self, interval=PERIODE_MS)
        self._minuterie.timeout.connect(self.verifier)
        self._minuterie.start()
        QTimer.singleShot(0, self.verifier)

    def _blocage_retenu(self) -> bool:
        try:
            return json.loads(self._fichier.read_text(encoding="utf-8")).get("bloque") is True
        except (OSError, ValueError, AttributeError):
            return False

    @Property(bool, notify=change)
    def bloquee(self) -> bool:
        return self._bloquee

    @Property(bool, constant=True)
    def annonceLesVersions(self) -> bool:
        """Vrai si ce poste lit version.json (Windows, Mac). La note « Vie privée » ne doit pas l'affirmer sous Linux."""
        return self._annonce

    @Property("QVariantMap", notify=change)
    def miseAJour(self) -> dict:
        # La phrase est choisie à la lecture : Mire peut changer de langue après avoir reçu l'annonce.
        return {**self._mise_a_jour, "notes": notes_dites(self._mise_a_jour)} if self._mise_a_jour else {}

    @Slot()
    def verifier(self) -> None:
        def lire() -> None:
            # Sans annonce pour ce système, version.json n'est même pas demandé : seul etat.json compte.
            infos = telecharger_json(ADRESSE_VERSION) if self._annonce else None
            self._recu.emit(infos, telecharger_json(ADRESSE_ETAT))

        threading.Thread(target=lire, daemon=True).start()

    @Slot(object, object)
    def _appliquer(self, infos, etat) -> None:
        bloque = etat_blocage(etat)
        if bloque is not None and bloque != self._bloquee:
            self._bloquee = bloque
            try:
                remplacer_texte(self._fichier, json.dumps({"bloque": bloque}))
            except OSError as erreur:
                journal.warning("État du blocage non retenu sur le poste : %s", erreur)
        if infos is not None and self._annonce:     # sans réponse, une mise à jour déjà annoncée reste annoncée
            self._mise_a_jour = etat_mise_a_jour(self._version, infos) or {}
        self.change.emit()

    @Slot()
    def telecharger(self) -> None:
        """Ouvre la page de téléchargement dans le navigateur. L'adresse est fixe : elle ne vient pas du fichier lu."""
        QDesktopServices.openUrl(QUrl(ADRESSE_TELECHARGEMENT))

    # --- Installation en un clic ---

    @Property(bool, notify=change)
    def installable(self) -> bool:
        """La mise à jour annoncée peut s'installer d'ici : appli Windows installée, empreinte et numéro publiés lisibles."""
        possible = installation_possible() or self._essai_installable
        return bool(possible and self._mise_a_jour.get("sha256") and adresse_installeur(self._mise_a_jour.get("version", "")))

    @Property(str, notify=installationChange)
    def etatInstallation(self) -> str:
        return self._etat_installation

    @Property(float, notify=installationChange)
    def avancement(self) -> float:
        return self._avancement

    @Property(str, notify=installationChange)
    def erreurInstallation(self) -> str:
        return self._erreur_installation

    @Slot()
    def installer(self) -> None:
        """Télécharge l'installeur annoncé, le contrôle, le lance et demande la fermeture de Mire."""
        if not self.installable or self._etat_installation in (ETAT_TELECHARGEMENT, ETAT_LANCEMENT):
            return
        adresse = adresse_installeur(self._mise_a_jour["version"])
        empreinte = self._mise_a_jour["sha256"]
        destination = self._dossier_installeur / NOM_INSTALLEUR
        self._etat_installation, self._avancement, self._erreur_installation = ETAT_TELECHARGEMENT, 0.0, ""
        self.installationChange.emit()

        def travailler() -> None:
            try:
                self._telecharge.emit(telecharger_installeur(adresse, empreinte, destination, self._avance.emit))
            except ErreurInstallation as erreur:
                self._telecharge.emit(erreur)

        threading.Thread(target=travailler, daemon=True).start()

    @Slot(float)
    def _noter_avancement(self, part: float) -> None:
        self._avancement = part
        self.installationChange.emit()

    @Slot(object)
    def _finir_telechargement(self, resultat) -> None:
        if isinstance(resultat, ErreurInstallation):
            self._etat_installation, self._erreur_installation = ETAT_ERREUR, str(resultat)
            self.installationChange.emit()
            return
        try:
            lancer_installeur(resultat)
        except OSError as erreur:
            journal.warning("L'installeur n'a pas démarré : %s", erreur)
            self._etat_installation, self._erreur_installation = ETAT_ERREUR, tr("maj", "L'installeur n'a pas pu démarrer. Utilisez la page de téléchargement.")
            self.installationChange.emit()
            return
        self._etat_installation = ETAT_LANCEMENT
        self.installationChange.emit()
        self.pretAFermer.emit()
