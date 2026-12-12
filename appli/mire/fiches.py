"""
Fiches en ligne : jaquette, résumé et genres des films et des séries, demandés à TMDB.

Contient la lecture de la clé, les requêtes, le choix du bon résultat parmi ceux que rend
la recherche, et la classe `Fiches` qui travaille en fond et range ce qu'elle trouve.

Vie privée : seuls partent le titre et l'année des films et des séries. Rien n'est jamais
envoyé pour les vidéos perso ni pour la musique. Le réglage « fiches_en_ligne » coupe tout.

Conditions de TMDB à respecter (lues le 2026-12-12) : usage non commercial, mention et logo
dans « À propos », rien gardé plus de six mois sans le redemander (d'où RAFRAICHIR_APRES_S).

Limites : pas encore de jaquette pour les séries (leurs épisodes gardent l'image tirée de la
vidéo) ; pas encore de bouton « Ce n'est pas le bon film ».
"""

import json
import os
import queue
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from .bibliotheque import RAYON_SERIES, Bibliotheque
from .maj import _contexte_tls
from .reglages import Reglages

ADRESSE_API = "https://api.themoviedb.org/3"
ADRESSE_IMAGES = "https://image.tmdb.org/t/p/w500"     # taille donnée en exemple par la documentation
LANGUE = "fr-FR"
DELAI_S = 10
VARIABLE_CLE = "MIRE_CLE_TMDB"
FICHIER_CLE = "cle_tmdb.txt"            # à côté de ce module, hors dépôt ; posé par le build à partir d'un secret
CLE_REGLAGE = "fiches_en_ligne"
RAYON_FILMS = "Films"
# TMDB interdit de garder ses données plus de six mois : on redemande au bout de cinq.
RAFRAICHIR_APRES_S = 150 * 24 * 3600
ECART_ANNEE = 1                         # une sortie en décembre est souvent datée de l'année suivante ailleurs
CODE_TROP_DE_DEMANDES = 429

# États d'une fiche dans la base (colonne fiche_etat).
A_CHERCHER, TROUVEE, INTROUVABLE = 0, 1, 2


class ErreurReseau(Exception):
    """TMDB n'a pas répondu, ou a refusé : on s'arrête pour cette session, sans rien marquer."""


def lire_cle() -> str:
    """La clé de l'éditeur (« API Read Access Token ») : variable d'environnement, sinon fichier voisin. "" si absente."""
    cle = os.environ.get(VARIABLE_CLE, "").strip()
    if cle:
        return cle
    fichier = Path(__file__).parent / FICHIER_CLE
    try:
        return fichier.read_text(encoding="utf-8-sig").strip()      # « -sig » : tolère la marque que PowerShell pose parfois en tête
    except OSError:
        return ""


def normaliser(titre: str) -> str:
    """Titre réduit à ses lettres et chiffres, sans accents ni majuscules, pour comparer deux écritures."""
    sans_accents = "".join(c for c in unicodedata.normalize("NFD", titre) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sans_accents.casefold()).split())


def choisir(resultats: list[dict], titre: str, annee: int, est_une_serie: bool = False) -> dict | None:
    """Le résultat de la recherche qui correspond au fichier, ou None s'il n'y en a pas d'assez sûr.

    Mieux vaut une carte sans jaquette qu'une mauvaise jaquette : on ne retient un résultat que si
    son titre (français ou d'origine) est celui du fichier, ou si l'année connue du fichier concorde
    avec le premier résultat. Entre plusieurs titres identiques, l'année départage, puis l'ordre de TMDB.
    """
    cle_titre, cle_origine, cle_date = ("name", "original_name", "first_air_date") if est_une_serie else ("title", "original_title", "release_date")
    cherche = normaliser(titre)

    def annee_de(resultat: dict) -> int:
        debut = (resultat.get(cle_date) or "")[:4]
        return int(debut) if debut.isdigit() else 0

    def annee_concorde(resultat: dict) -> bool:
        return bool(annee) and annee_de(resultat) > 0 and abs(annee_de(resultat) - annee) <= ECART_ANNEE

    meme_titre = [r for r in resultats if cherche in (normaliser(r.get(cle_titre) or ""), normaliser(r.get(cle_origine) or ""))]
    if meme_titre:
        return next((r for r in meme_titre if annee_concorde(r)), meme_titre[0])
    if resultats and annee_concorde(resultats[0]):
        return resultats[0]
    return None


def demander(chemin: str, parametres: dict, cle: str) -> dict:
    """Une requête à l'API. Lève ErreurReseau si elle n'aboutit pas."""
    adresse = f"{ADRESSE_API}{chemin}?{urllib.parse.urlencode(parametres)}"
    requete = urllib.request.Request(adresse, headers={"Authorization": f"Bearer {cle}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(requete, timeout=DELAI_S, context=_contexte_tls()) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as erreur:
        raise ErreurReseau(str(erreur)) from erreur


def telecharger_image(chemin_image: str, destination: Path) -> bool:
    """Enregistre une jaquette. Renvoie False si elle n'a pas pu être lue : la fiche reste sans image."""
    try:
        with urllib.request.urlopen(ADRESSE_IMAGES + chemin_image, timeout=DELAI_S, context=_contexte_tls()) as reponse:
            destination.write_bytes(reponse.read())
        return True
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def chercher(titre: str, annee: int, est_une_serie: bool, cle: str, appel=demander) -> dict | None:
    """Cherche un film ou une série et rend le résultat retenu (None si rien de sûr).

    « appel » est la fonction qui parle à TMDB : les essais la remplacent par des réponses écrites d'avance.
    """
    parametres = {"query": titre, "language": LANGUE, "include_adult": "false"}
    if annee:
        parametres["first_air_date_year" if est_une_serie else "year"] = annee
    resultats = appel("/search/tv" if est_une_serie else "/search/movie", parametres, cle).get("results", [])
    if not resultats and annee:
        # L'année tirée du nom du fichier est parfois fausse : on retente sans elle.
        del parametres["first_air_date_year" if est_une_serie else "year"]
        resultats = appel("/search/tv" if est_une_serie else "/search/movie", parametres, cle).get("results", [])
    return choisir(resultats, titre, annee, est_une_serie)


class Fiches(QObject):
    """Cherche en fond les fiches manquantes et les range dans la bibliothèque."""

    change = Signal()
    _trouvee = Signal(str, dict)        # cible (chemin du film, ou « serie:Nom »), fiche

    def __init__(self, bibliotheque: Bibliotheque, reglages: Reglages, dossier_donnees: Path, parent=None) -> None:
        super().__init__(parent)
        self._bibliotheque = bibliotheque
        self._reglages = reglages
        self._cle = lire_cle()
        self._dossier_affiches = dossier_donnees / "affiches"
        self._dossier_affiches.mkdir(parents=True, exist_ok=True)
        self._file: queue.Queue[tuple[str, str, int, bool]] = queue.Queue()
        self._en_file: set[str] = set()
        self._genres: dict[bool, dict[int, str]] = {}      # noms des genres, films (False) et séries (True)
        self._message = ""
        self._trouvee.connect(self._ranger)
        bibliotheque.parcoursFini.connect(self.relancer)
        reglages.change.connect(self.relancer)
        threading.Thread(target=self._travailler, daemon=True).start()
        self.relancer()

    @property
    def disponible(self) -> bool:
        """Vrai si cette version de Mire a une clé et que l'utilisateur n'a pas coupé la recherche."""
        return bool(self._cle) and bool(self._reglages.valeur(CLE_REGLAGE))

    @Slot(result=bool)
    def aUneCle(self) -> bool:
        return bool(self._cle)

    @property
    def message(self) -> str:
        return self._message

    @Slot()
    def relancer(self, *_) -> None:
        """Met en file ce qui n'a pas de fiche, ou une fiche trop ancienne. Films et séries seulement."""
        if not self.disponible:
            return
        limite = time.time() - RAFRAICHIR_APRES_S
        for cible, titre, annee, est_une_serie in self._bibliotheque.sans_fiche(limite):
            if cible not in self._en_file:
                self._en_file.add(cible)
                self._file.put((cible, titre, annee, est_une_serie))

    def _noms_des_genres(self, est_une_serie: bool) -> dict[int, str]:
        if est_une_serie not in self._genres:
            reponse = demander("/genre/tv/list" if est_une_serie else "/genre/movie/list", {"language": "fr"}, self._cle)
            self._genres[est_une_serie] = {g["id"]: g["name"] for g in reponse.get("genres", [])}
        return self._genres[est_une_serie]

    def _travailler(self) -> None:
        """Fil de fond : une recherche après l'autre. Au premier échec du réseau, on s'arrête jusqu'au prochain lancement."""
        while True:
            cible, titre, annee, est_une_serie = self._file.get()
            if not self.disponible:
                self._en_file.discard(cible)
                continue
            try:
                resultat = chercher(titre, annee, est_une_serie, self._cle)
                fiche: dict = {"etat": INTROUVABLE}
                if resultat is not None:
                    noms = self._noms_des_genres(est_une_serie)
                    fiche = {"etat": TROUVEE, "identifiant": resultat["id"], "resume": resultat.get("overview") or "",
                             "genres": ", ".join(noms[g] for g in resultat.get("genre_ids", []) if g in noms), "affiche": ""}
                    image = resultat.get("poster_path")
                    if image and not est_une_serie:
                        destination = self._dossier_affiches / f"{resultat['id']}.jpg"
                        if telecharger_image(image, destination):
                            fiche["affiche"] = str(destination)
                self._trouvee.emit(cible, fiche)
            except ErreurReseau as erreur:
                # Pas d'écriture sur la sortie : une appli compilée n'en a pas. Le message reste lisible par les essais.
                self._message = f"Fiches en ligne : arrêt pour cette session ({erreur})"
                return

    @Slot(str, dict)
    def _ranger(self, cible: str, fiche: dict) -> None:
        self._en_file.discard(cible)
        self._bibliotheque.noter_fiche(cible, fiche)
        self.change.emit()
