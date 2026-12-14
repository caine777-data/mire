"""
Radios en ligne : reconnaître une adresse de flux, chercher une station par son nom.

La recherche interroge l'annuaire libre Radio Browser (https://www.radio-browser.info, gratuit, sans clé) :
seul le texte tapé par l'utilisateur part sur le réseau, rien de sa bibliothèque. Une radio ajoutée est
rangée par bibliotheque.py comme un titre du rayon Musique dont le « chemin » est l'adresse du flux ;
mpv lit ces flux directement.

Contenu : `est_une_adresse`, `stations_lues` (tri de la réponse de l'annuaire, sans réseau, donc testable),
`chercher` (l'appel réseau) et `Radios`, l'objet offert à l'interface.
"""

import json
import threading
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QObject, Signal, Slot

from mire.reseau_tls import contexte_tls
from mire.version import VERSION

# Le nom « all » répartit les demandes entre les serveurs de l'annuaire (format de la réponse vérifié le 2026-12-13).
ADRESSE_ANNUAIRE = "https://all.api.radio-browser.info/json/stations/search"
# L'annuaire demande aux logiciels de se nommer ; rien ici n'identifie l'utilisateur.
AGENT = "Mire/" + VERSION
DELAI_S = 10
RESULTATS_MAX = 20
# Un flux se lit par le web, et par rien d'autre : mpv ouvrirait aussi un fichier local ou un périphérique.
DEBUTS_D_ADRESSE = ("http://", "https://")
CODEC_INCONNU = "UNKNOWN"
NOM_MAX = 80                 # caractères : certains noms de l'annuaire sont des slogans entiers
MESSAGE_SANS_RESEAU = "L'annuaire des radios ne répond pas. Réessayez plus tard, ou collez l'adresse du flux."


class ErreurAnnuaire(Exception):
    """L'annuaire n'a pas répondu, ou sa réponse est illisible."""


def est_une_adresse(texte: str) -> bool:
    """Vrai si le texte est l'adresse d'un flux (et non un nom de station à chercher)."""
    texte = texte.strip().lower()
    return texte.startswith(DEBUTS_D_ADRESSE) and len(texte) > len("https://") and " " not in texte


def stations_lues(reponse: list) -> list[dict]:
    """Ce qu'on garde de la réponse de l'annuaire : nom, adresse du flux, précision (pays, qualité).

    Une station sans nom ou sans adresse lisible par le web est passée, comme un doublon d'adresse
    (l'annuaire est rempli par ses utilisateurs : la même radio y figure souvent plusieurs fois).
    """
    stations: list[dict] = []
    vues: set[str] = set()
    for brute in reponse:
        if not isinstance(brute, dict):
            continue
        nom = " ".join(str(brute.get("name") or "").split())[:NOM_MAX]
        adresse = str(brute.get("url_resolved") or brute.get("url") or "").strip()
        if not nom or not est_une_adresse(adresse) or adresse in vues:
            continue
        vues.add(adresse)
        debit = brute.get("bitrate") or 0
        codec = str(brute.get("codec") or "")
        # « UNKNOWN » est ce que l'annuaire écrit quand il n'a pas su lire le flux : ce n'est pas une information.
        precision = [str(brute.get("country") or ""), "" if codec.upper() == CODEC_INCONNU else codec, f"{debit} kb/s" if debit else ""]
        stations.append({"nom": nom, "adresse": adresse, "precision": " · ".join(p for p in precision if p)})
    return stations


def chercher(texte: str) -> list[dict]:
    """Les stations de l'annuaire dont le nom contient ce texte, les plus écoutées d'abord. Lève ErreurAnnuaire."""
    demande = urllib.parse.urlencode({"name": texte.strip(), "limit": RESULTATS_MAX, "hidebroken": "true",
                                      "order": "clickcount", "reverse": "true"})
    requete = urllib.request.Request(ADRESSE_ANNUAIRE + "?" + demande, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(requete, timeout=DELAI_S, context=contexte_tls()) as reponse:
            return stations_lues(json.loads(reponse.read().decode("utf-8")))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as erreur:
        raise ErreurAnnuaire(str(erreur)) from erreur


class Radios(QObject):
    """Ce que l'interface peut demander : chercher une station, l'ajouter au rayon Musique, la retirer."""

    resultats = Signal(str, list, str)      # texte cherché, stations trouvées, message si l'annuaire n'a pas répondu

    def __init__(self, bibliotheque, parent=None) -> None:
        super().__init__(parent)
        self._bibliotheque = bibliotheque

    @Slot(str, result=bool)
    def estUneAdresse(self, texte: str) -> bool:
        return est_une_adresse(texte)

    @Slot(str)
    def chercher(self, texte: str) -> None:
        """Interroge l'annuaire en fil de fond ; la réponse arrive par le signal `resultats`."""
        if not texte.strip():
            self.resultats.emit(texte, [], "")
            return
        threading.Thread(target=self._chercher_en_fond, args=(texte,), daemon=True).start()

    def _chercher_en_fond(self, texte: str) -> None:
        try:
            self.resultats.emit(texte, chercher(texte), "")
        except ErreurAnnuaire:
            self.resultats.emit(texte, [], MESSAGE_SANS_RESEAU)

    @Slot(str, str, result=bool)
    def ajouter(self, nom: str, adresse: str) -> bool:
        """Range la radio au rayon Musique ; faux si l'adresse n'est pas celle d'un flux du web."""
        if not est_une_adresse(adresse):
            return False
        return self._bibliotheque.ajouter_radio(nom, adresse.strip())

    @Slot(str)
    def retirer(self, adresse: str) -> None:
        self._bibliotheque.retirer_radio(adresse)
