"""
Radios en ligne : reconnaître une adresse de flux, chercher une station par son nom.

La recherche interroge l'annuaire libre Radio Browser (https://www.radio-browser.info, gratuit, sans clé) :
seul le texte tapé par l'utilisateur part sur le réseau, rien de sa bibliothèque. Une radio ajoutée est
rangée par bibliotheque.py comme un titre dont le « chemin » est l'adresse du flux ; mpv lit ces flux
directement. Elles se montrent dans la page Chaînes, pas dans la grille du rayon Musique.

Contenu : `est_une_adresse`, `genre_lu`, `stations_lues` (tri de la réponse de l'annuaire, sans réseau, donc testable),
`chercher` (l'appel réseau) et `Radios`, l'objet offert à l'interface.
"""

import http.client
import json
import threading
import urllib.error
import urllib.parse
import urllib.request

from PySide6.QtCore import QObject, Signal, Slot

from mire.langue import tr
from mire.reseau_tls import contexte_tls
from mire.version import VERSION

# Le nom « all » répartit les demandes entre les serveurs de l'annuaire (format de la réponse vérifié le 2026-12-13).
ADRESSE_ANNUAIRE = "https://all.api.radio-browser.info/json/stations/search"
# L'annuaire demande aux logiciels de se nommer ; rien ici n'identifie l'utilisateur.
AGENT = "Mire/" + VERSION
DELAI_S = 10
RESULTATS_MAX = 20
REPONSE_MAX_OCTETS = 1024 * 1024     # vingt stations pèsent environ 25 Ko (mesuré le 2026-12-21) : au-delà, ce n'est pas l'annuaire
# Un flux se lit par le web, et par rien d'autre : mpv ouvrirait aussi un fichier local ou un périphérique.
DEBUTS_D_ADRESSE = ("http://", "https://")
CODEC_INCONNU = "UNKNOWN"
GENRE_MAX = 24               # caractères : la ligne tient sous le nom, dans une tuile
# Étiquettes de l'annuaire qui décrivent le tuyau et non la radio (relevé sur des réponses réelles, 2026-12-15).
ETIQUETTES_TECHNIQUES = frozenset({"hls", "m3u8", "aac", "aac+", "mp3", "ogg", "opus", "flac", "icecast", "shoutcast", "stream", "live", "radio", "hd"})
NOM_MAX = 80                 # caractères : certains noms de l'annuaire sont des slogans entiers


class ErreurAnnuaire(Exception):
    """L'annuaire n'a pas répondu, ou sa réponse est illisible."""


def est_une_adresse(texte: str) -> bool:
    """Vrai si le texte est l'adresse d'un flux (et non un nom de station à chercher)."""
    texte = texte.strip().lower()
    # Tout blanc est refusé, pas seulement l'espace : un collage sur deux lignes n'est pas une adresse.
    return texte.startswith(DEBUTS_D_ADRESSE) and len(texte) > len("https://") and not any(c.isspace() for c in texte)


def genre_lu(etiquettes: str, pays: str) -> str:
    """Une ligne pour dire ce qu'est la radio : sa première étiquette qui parle de contenu, à défaut son pays.

    L'annuaire donne les étiquettes en une chaîne séparée par des virgules, remplie par ses utilisateurs :
    « hls,m3u8,musique,public radio » ; les mots du tuyau et les débits (« 128 ») sont passés.
    """
    for etiquette in etiquettes.split(","):
        etiquette = " ".join(etiquette.split())
        if etiquette and etiquette.lower() not in ETIQUETTES_TECHNIQUES and not etiquette[0].isdigit() and len(etiquette) <= GENRE_MAX:
            return etiquette[0].upper() + etiquette[1:]
    return pays.strip()[:GENRE_MAX]


def stations_lues(reponse: list) -> list[dict]:
    """Ce qu'on garde de la réponse de l'annuaire : nom, adresse du flux, précision (pays, qualité), genre.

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
        precision = [str(brute.get("country") or ""), "" if codec.upper() == CODEC_INCONNU else codec, tr("radios", "{} kb/s").format(debit) if debit else ""]
        stations.append({"nom": nom, "adresse": adresse, "precision": " · ".join(p for p in precision if p),
                         "genre": genre_lu(str(brute.get("tags") or ""), str(brute.get("country") or ""))})
    return stations


def chercher(texte: str) -> list[dict]:
    """Les stations de l'annuaire dont le nom contient ce texte, les plus écoutées d'abord. Lève ErreurAnnuaire."""
    demande = urllib.parse.urlencode({"name": texte.strip(), "limit": RESULTATS_MAX, "hidebroken": "true",
                                      "order": "clickcount", "reverse": "true"})
    requete = urllib.request.Request(ADRESSE_ANNUAIRE + "?" + demande, headers={"User-Agent": AGENT})
    try:
        with urllib.request.urlopen(requete, timeout=DELAI_S, context=contexte_tls()) as reponse:
            # Un octet de plus que la borne suffit à savoir qu'elle est dépassée, sans rien lire au-delà.
            brut = reponse.read(REPONSE_MAX_OCTETS + 1)
        if len(brut) > REPONSE_MAX_OCTETS:
            raise ErreurAnnuaire(f"réponse de plus de {REPONSE_MAX_OCTETS} octets")
        return stations_lues(json.loads(brut.decode("utf-8")))
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as erreur:
        raise ErreurAnnuaire(str(erreur)) from erreur


class Radios(QObject):
    """Ce que l'interface peut demander : chercher une station, la ranger parmi les radios, la retirer."""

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
            self.resultats.emit(texte, [], tr("radios", "L'annuaire des radios ne répond pas. Réessayez plus tard, ou collez l'adresse du flux."))

    @Slot(str, str, str, result=bool)
    def ajouter(self, nom: str, adresse: str, genre: str = "") -> bool:
        """Range la radio ; faux si l'adresse n'est pas celle d'un flux du web, si elle est déjà rangée, ou sous un profil enfant.

        `genre` est la ligne montrée sous le nom ; vide pour une adresse collée à la main.
        """
        if self._profil_enfant() or not est_une_adresse(adresse):
            return False
        return self._bibliotheque.ajouter_radio(nom, adresse.strip(), genre)

    @Slot(str)
    def retirer(self, adresse: str) -> None:
        if not self._profil_enfant():
            self._bibliotheque.retirer_radio(adresse)

    def _profil_enfant(self) -> bool:
        """Un profil enfant n'a pas la page Chaînes : il ne change pas non plus les radios qui s'y rangent."""
        return bool(self._bibliotheque.profilActif().get("enfant"))
