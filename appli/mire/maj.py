"""
Mise à jour et blocage à distance, sur le modèle de PodAdmin.

L'appli lit deux petits fichiers sur un dépôt GitHub public :
  - version.json : {"version", "url", "notes", "version_minimale", "obligatoire"}
  - etat.json    : {"bloque": true | false}
Elle n'envoie rien : ni identifiant, ni liste de fichiers.

Principes repris de PodAdmin :
  - jamais bloquant par accident : réseau coupé, fichier absent ou illisible ne changent rien ;
  - une mise à jour ordinaire s'annonce par un bandeau ; elle ne devient bloquante que si la
    publication l'a déclarée obligatoire ET que la version installée est sous le seuil ;
  - le blocage ne change que sur une réponse du serveur, et il est retenu sur le poste :
    couper le réseau ne le lève pas. Ce n'est pas une protection forte.
"""

import json
import os
import ssl
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

DEPOT_PUBLIC = "caine777-data/mire-releases"
ADRESSE_VERSION = f"https://raw.githubusercontent.com/{DEPOT_PUBLIC}/main/version.json"
ADRESSE_ETAT = f"https://raw.githubusercontent.com/{DEPOT_PUBLIC}/main/etat.json"
ADRESSE_TELECHARGEMENT = f"https://github.com/{DEPOT_PUBLIC}/releases/latest"
DELAI_S = 5
PERIODE_MS = 60 * 60 * 1000     # une appli laissée ouverte relit l'état toutes les heures
FICHIER_ETAT = "etat_distant.json"
# Essais d'écran seulement : montre un état sans passer par le réseau. Ne sait que montrer, jamais débloquer.
VARIABLE_ESSAI = "MIRE_ESSAI_ETAT"      # bloque | maj | obligatoire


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


def _contexte_tls() -> ssl.SSLContext:
    # Dans une appli Mac compilée, les certificats du système sont souvent introuvables : la requête
    # échouerait sans rien dire (constaté sur PodAdmin). certifi embarque les siens.
    try:
        import certifi
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def telecharger_json(adresse: str, delai: float = DELAI_S) -> dict | None:
    """Lit un fichier JSON distant. Renvoie None dès que quelque chose manque : la vérification est un confort."""
    if not adresse:
        return None
    requete = urllib.request.Request(adresse, headers={"User-Agent": "Mire", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(requete, timeout=delai, context=_contexte_tls()) as reponse:
            donnees = json.loads(reponse.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, ValueError) as erreur:
        print(f"Vérification impossible ({adresse.rsplit('/', 1)[-1]}) : {erreur}", file=sys.stderr)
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
        # Obligatoire seulement sous le seuil : un simple retard ne doit jamais bloquer.
        "obligatoire": sous_le_seuil and infos.get("obligatoire") is True,
    }


class Veille(QObject):
    """Lit l'état publié au démarrage puis toutes les heures, sans jamais faire attendre l'interface."""

    change = Signal()
    _recu = Signal(object, object)      # contenu de version.json et de etat.json (None si illisible)

    def __init__(self, version: str, dossier_donnees: Path, parent=None) -> None:
        super().__init__(parent)
        self._version = version
        self._fichier = dossier_donnees / FICHIER_ETAT
        self._bloquee = self._blocage_retenu()
        self._mise_a_jour: dict = {}
        self._recu.connect(self._appliquer)
        essai = os.environ.get(VARIABLE_ESSAI, "")
        if essai:
            self._bloquee = self._bloquee or essai == "bloque"
            if essai in ("maj", "obligatoire"):
                self._mise_a_jour = {"version": "9.9.9", "notes": "Version d'essai.", "obligatoire": essai == "obligatoire"}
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

    @Property("QVariantMap", notify=change)
    def miseAJour(self) -> dict:
        return self._mise_a_jour

    @Slot()
    def verifier(self) -> None:
        def lire() -> None:
            self._recu.emit(telecharger_json(ADRESSE_VERSION), telecharger_json(ADRESSE_ETAT))

        threading.Thread(target=lire, daemon=True).start()

    @Slot(object, object)
    def _appliquer(self, infos, etat) -> None:
        bloque = etat_blocage(etat)
        if bloque is not None and bloque != self._bloquee:
            self._bloquee = bloque
            try:
                self._fichier.write_text(json.dumps({"bloque": bloque}), encoding="utf-8")
            except OSError as erreur:
                print(f"État du blocage non retenu sur le poste : {erreur}", file=sys.stderr)
        if infos is not None:      # sans réponse, une mise à jour déjà annoncée reste annoncée
            self._mise_a_jour = etat_mise_a_jour(self._version, infos) or {}
        self.change.emit()

    @Slot()
    def telecharger(self) -> None:
        """Ouvre la page de téléchargement dans le navigateur. L'adresse est fixe : elle ne vient pas du fichier lu."""
        QDesktopServices.openUrl(QUrl(ADRESSE_TELECHARGEMENT))
