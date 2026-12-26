"""
Fiches en ligne : jaquette, résumé et genres des films et des séries, demandés à TMDB.

Contient la lecture de la clé, les requêtes, le choix du bon résultat parmi ceux que rend
la recherche, et la classe `Fiches` qui travaille en fond et range ce qu'elle trouve.

Vie privée : seuls partent le titre et l'année des films et des séries. Rien n'est jamais
envoyé pour les vidéos perso ni pour la musique. Le réglage « fiches_en_ligne » coupe tout.

Conditions de TMDB à respecter (lues le 2026-12-12) : usage non commercial, mention et logo
dans « À propos », rien gardé plus de six mois sans le redemander (d'où RAFRAICHIR_APRES_S).

Quand la recherche se trompe, la page d'un titre propose les autres résultats (`proposer`), en
retient un (`retenir`) ou renonce à toute fiche (`refuser`).

Une série reçoit une seule fiche, répétée sur ses épisodes ; chaque épisode garde sa propre image.

Un film reçoit aussi son réalisateur, dont vit la chaîne Cycle, et sa saga : une seule demande de plus pour les deux.
"""

import difflib
import http.client
import json
import logging
import os
import queue
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from . import genres as noms_de_genres, langue as langue_de_mire
from .langue import LANGUE_D_ORIGINE, tr
from .noms import normaliser  # noqa: F401  (déplacée dans noms.py : sagas.py s'en sert sans dépendre d'ici)
from .bibliotheque import FICHE_A_CHERCHER, FICHE_CHOISIE, FICHE_INTROUVABLE, FICHE_REFUSEE, FICHE_TROUVEE, PREFIXE_SERIE, Bibliotheque
from .cadence import Cadence
from .reseau_tls import contexte_tls
from .reglages import Reglages

journal = logging.getLogger(__name__)

ADRESSE_API = "https://api.themoviedb.org/3"
ADRESSE_IMAGES = "https://image.tmdb.org/t/p/w500"     # taille donnée en exemple par la documentation
# La langue et le pays demandés à TMDB, pour chaque langue de Mire. Le pays choisit entre deux traductions, et la jaquette.
CODES_TMDB = {"fr": "fr-FR", "en": "en-US", "de": "de-DE", "es": "es-ES"}
# Un titre que la langue des fiches ne fait pas reconnaître est recherché dans celles-ci : ce sont celles des noms de fichiers.
LANGUES_DES_FICHIERS = ("fr", "en")
DELAI_S = 10
IMAGE_MAX_OCTETS = 10 * 1024 * 1024      # une jaquette « w500 » pèse environ 100 Ko : au-delà, ce n'en est pas une
VARIABLE_CLE = "MIRE_CLE_TMDB"
FICHIER_CLE = "cle_tmdb.txt"            # à côté de ce module, hors dépôt ; posé par le build à partir d'un secret
# Clé saisie par l'utilisateur quand TMDB refuse celle de Mire (décision de Cédric, 2026-12-18) : dans le dossier de
# données, à part de reglages.json, qui part dans les sauvegardes et la synchronisation. Jamais affichée ni journalisée.
FICHIER_CLE_PERSO = "cle_tmdb_perso.txt"
# Un « API Read Access Token » de TMDB est un jeton JWT : des lettres, des chiffres, « - », « _ » et des points.
FORME_CLE = re.compile(r"[A-Za-z0-9._-]{20,1000}")
CODE_INTROUVABLE = 404                  # l'identifiant demandé n'existe pas (ou plus)
CODES_CLE_REFUSEE = (401,)              # TMDB répond 401 à une clé inconnue, révoquée ou mal recopiée
CODES_SANS_IMAGE = (404, 410)           # cette jaquette n'existe pas (ou plus) : inutile de la redemander
CLE_REGLAGE = "fiches_en_ligne"
CLE_LANGUE = "langue_fiches"
RAYON_FILMS = "Films"
# TMDB interdit de garder ses données plus de six mois : on redemande au bout de cinq.
RAFRAICHIR_APRES_S = 150 * 24 * 3600
# Une rafale de fiches ne fait relire les pages qu'au plus deux fois par seconde (voir cadence.py).
INTERVALLE_ANNONCE_MS = 500
ECART_ANNEE = 1                         # une sortie en décembre est souvent datée de l'année suivante ailleurs
CODE_TROP_DE_DEMANDES = 429
# Titre sans année qui n'est pas exactement celui de TMDB (« Un poisson nommé vanda », « Les blues brothers ») :
# on accepte un résultat très ressemblant, parmi les premiers seulement, et jamais sur un titre court.
SIMILITUDE_MIN = 0.85
LONGUEUR_MIN_APPROCHE = 8
RESULTATS_APPROCHES = 3
# Quand le titre lu ne donne rien, on réessaie avec ce qu'il devient une fois retiré ce que TMDB n'écrit pas.
SUITE_NUMERO_UN = re.compile(r" (?:1|I)$")                    # « Hellboy 1 » : le premier d'une suite ne porte pas de numéro
ETIQUETTE_TRONQUEE = re.compile(r" True$")              # « Le Chat Potte True » : reste de « TRUEFRENCH »
NUMERO_EN_TETE = re.compile(r"^\d{1,3} (?=\D)")         # « 23 Munich » : numéro de rangement (« 12 Angry Men » est trouvé avant)
MOTS_COLLES = re.compile(r"(?<=[a-z])(?=[A-Z][a-z])")   # « TheExorcist »
SEPARATEUR_DE_TITRES = " - "                            # « Miami Vice - Deux Flics à Miami » : deux langues, ou collection et film
ARTICLE_EN_TETE = re.compile(r"^(?:the|a|an|le|la|les|l|un|une) (?=.)")      # sur un titre normalisé
DEUX_ETAGES = re.compile(r" ?: | - ")                   # « X-Files : Aux frontières du réel »
VOTES_MIN = 100                                         # en dessous, TMDB n'a pas assez d'avis pour dire qui est la plus connue
NETTEMENT_PLUS_CONNUE = 5                               # fois plus de votes que la suivante de même début
PARTIE_MIN = 4                                          # lettres : en dessous, un bout de titre trouve n'importe quoi

# Sans réponse pour un titre trop bavard (« Kiss Kiss Bang Bang Shane Black »), on redemande en retirant les derniers mots.
MOTS_RETIRES_MAX = 3
MOTS_GARDES_MIN = 1
MOTS_FIN_ILLISIBLES = 2                 # « Ph x » pour « Phénix » : un mot aux accents cassés en fait deux
MOTS_DEBUT_MIN = 4                      # mots : en dessous, « commence par » rapproche des films sans rapport
PROPOSITIONS_MAX = 8                    # au-delà, la liste ne tient plus sur une page et le bon film n'y est presque jamais
RESUME_COURT = 160                      # caractères du résumé montrés dans une proposition
# Dans la file de recherche, cette cible demande seulement le réalisateur d'un film qui a déjà sa fiche.
PREFIXE_REALISATEUR = "realisateur:"
# Et celle-ci, sa saga et sa date de sortie (les fiches rangées avant que Mire ne garde les sagas).
PREFIXE_COLLECTION = "collection:"
METIER_REALISATEUR = "Director"         # valeur du champ « job » dans l'équipe d'un film (vérifiée le 2026-12-13)

# États d'une fiche dans la base (colonne fiche_etat), définis avec la base.
A_CHERCHER, TROUVEE, INTROUVABLE, CHOISIE, REFUSEE = FICHE_A_CHERCHER, FICHE_TROUVEE, FICHE_INTROUVABLE, FICHE_CHOISIE, FICHE_REFUSEE


class ErreurReseau(Exception):
    """TMDB n'a pas répondu, ou a refusé : on s'arrête pour cette session, sans rien marquer."""


class ErreurIntrouvable(ErreurReseau):
    """TMDB répond, mais ne connaît pas cet identifiant."""


class ErreurImage(Exception):
    """La jaquette existe mais n'est pas arrivée jusqu'au disque : elle est à redemander."""


class ErreurCleRefusee(ErreurReseau):
    """TMDB a répondu, mais refuse la clé : réessayer n'y changera rien, il faut une autre clé."""


def _lire_fichier_cle(fichier: Path) -> str:
    try:
        return fichier.read_text(encoding="utf-8-sig").strip()      # « -sig » : tolère la marque que PowerShell pose parfois en tête
    except OSError:
        return ""


def lire_cle(dossier_donnees: Path | None = None) -> str:
    """La clé à employer (« API Read Access Token ») : variable d'environnement (essais), sinon celle que l'utilisateur
    a saisie, sinon celle de l'éditeur, posée à côté de ce module par le build. "" si aucune."""
    cle = os.environ.get(VARIABLE_CLE, "").strip()
    if cle:
        return cle
    if dossier_donnees is not None:
        cle = _lire_fichier_cle(dossier_donnees / FICHIER_CLE_PERSO)
        if cle:
            return cle
    return _lire_fichier_cle(Path(__file__).parent / FICHIER_CLE)


def code_tmdb(langue: str) -> str:
    """La langue telle que TMDB la nomme ; une langue qu'il ne connaîtrait pas lui est donnée telle quelle."""
    return CODES_TMDB.get(langue, langue)


def _proche(cherche: str, trouve: str) -> bool:
    """Vrai si deux titres normalisés se ressemblent assez pour être le même film. Les nombres doivent être les mêmes :
    « Rocky 2 » et « Rocky 3 » se ressemblent beaucoup et ne sont pas le même film."""
    if len(cherche) < LONGUEUR_MIN_APPROCHE or re.findall(r"\d+", cherche) != re.findall(r"\d+", trouve):
        return False
    return difflib.SequenceMatcher(None, cherche, trouve).ratio() >= SIMILITUDE_MIN


def choisir(resultats: list[dict], titre: str, annee: int, est_une_serie: bool = False, strict: bool = False) -> dict | None:
    """Le résultat de la recherche qui correspond au fichier, ou None s'il n'y en a pas d'assez sûr.

    Mieux vaut une carte sans jaquette qu'une mauvaise jaquette : on ne retient un résultat que si
    son titre (français ou d'origine) est celui du fichier, ou si l'année connue du fichier concorde
    avec le premier résultat, ou, sans année, si un des premiers titres lui ressemble de très près (_proche). Entre plusieurs titres identiques, l'année départage, puis l'ordre de TMDB.
    """
    cle_titre, cle_origine, cle_date = ("name", "original_name", "first_air_date") if est_une_serie else ("title", "original_title", "release_date")
    cherche = normaliser(titre)

    def annee_de(resultat: dict) -> int:
        debut = (resultat.get(cle_date) or "")[:4]
        return int(debut) if debut.isdigit() else 0

    def annee_concorde(resultat: dict) -> bool:
        return bool(annee) and annee_de(resultat) > 0 and abs(annee_de(resultat) - annee) <= ECART_ANNEE

    def est_ce_titre(resultat: dict) -> bool:
        """Même titre, aux espaces près (« Fullmetal jacket »), ou partie d'un titre à deux étages
        (« Les Deux Tours » pour « Le Seigneur des anneaux : Les Deux Tours »)."""
        for ecrit in (resultat.get(cle_titre) or "", resultat.get(cle_origine) or ""):
            if cherche.replace(" ", "") == normaliser(ecrit).replace(" ", ""):
                return True
            if len(cherche) >= LONGUEUR_MIN_APPROCHE and cherche in (normaliser(partie) for partie in re.split(r" ?: | - ", ecrit)[1:]):
                return True
        return False

    meme_titre = [r for r in resultats if est_ce_titre(r)]
    if meme_titre:
        return next((r for r in meme_titre if annee_concorde(r)), meme_titre[0])
    if strict:
        # Titre réécrit par une variante (« Anime » tiré de « Cobra - Anime - Edition ») : seul le même titre compte.
        return None
    if resultats and annee_concorde(resultats[0]):
        return resultats[0]
    if not annee:
        for r in resultats[:RESULTATS_APPROCHES]:
            if _proche(cherche, normaliser(r.get(cle_titre) or "")) or _proche(cherche, normaliser(r.get(cle_origine) or "")):
                return r
    return None


def demander(chemin: str, parametres: dict, cle: str) -> dict:
    """Une requête à l'API. Lève ErreurReseau si elle n'aboutit pas."""
    adresse = f"{ADRESSE_API}{chemin}?{urllib.parse.urlencode(parametres)}"
    requete = urllib.request.Request(adresse, headers={"Authorization": f"Bearer {cle}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(requete, timeout=DELAI_S, context=contexte_tls()) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except urllib.error.HTTPError as erreur:
        # Le détail ne reprend que le code : l'adresse et les en-têtes, où est la clé, n'en sortent pas.
        if erreur.code in CODES_CLE_REFUSEE:
            raise ErreurCleRefusee(f"HTTP {erreur.code}") from erreur
        if erreur.code == CODE_INTROUVABLE:
            raise ErreurIntrouvable(f"HTTP {erreur.code}") from erreur
        raise ErreurReseau(f"HTTP {erreur.code}") from erreur
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ValueError, OSError) as erreur:
        raise ErreurReseau(str(erreur)) from erreur


def telecharger_image(chemin_image: str, destination: Path) -> bool:
    """Enregistre une jaquette. Renvoie False s'il n'y a rien à attendre de cette adresse : la fiche reste sans image.

    Lève ErreurImage si elle n'est pas arrivée (coupure, serveur en panne, disque plein) : elle est alors à redemander.
    """
    # Un nom par fil : une recherche à la main télécharge parfois la même jaquette que le fil de fond.
    provisoire = destination.with_suffix(f".{threading.get_ident()}.tmp")
    try:
        with urllib.request.urlopen(ADRESSE_IMAGES + chemin_image, timeout=DELAI_S, context=contexte_tls()) as reponse:
            image = reponse.read(IMAGE_MAX_OCTETS + 1)
            annonce = reponse.headers.get("Content-Length") or ""
        # Lue par « read(n) », une réponse coupée en route ne lève rien : seule la taille annoncée la trahit.
        if len(image) > IMAGE_MAX_OCTETS:
            return False
        if not image or (annonce.isdigit() and int(annonce) != len(image)):
            raise ErreurImage("jaquette coupée en route")
        provisoire.write_bytes(image)
        os.replace(provisoire, destination)     # d'un bloc : une coupure ne laisse pas une jaquette à moitié écrite
        return True
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as erreur:
        provisoire.unlink(missing_ok=True)
        if isinstance(erreur, urllib.error.HTTPError) and erreur.code in CODES_SANS_IMAGE:
            return False
        raise ErreurImage(str(erreur)) from erreur


def variantes(titre: str) -> list[str]:
    """Les autres écritures à essayer quand un titre ne donne rien, de la plus probable à la moins probable."""
    autres = [SUITE_NUMERO_UN.sub("", titre), ETIQUETTE_TRONQUEE.sub("", titre), NUMERO_EN_TETE.sub("", titre)]
    autres += [partie.strip() for partie in titre.split(SEPARATEUR_DE_TITRES) if len(normaliser(partie)) >= PARTIE_MIN]
    if " " not in titre:
        autres.append(MOTS_COLLES.sub(" ", titre))
    return list(dict.fromkeys(a for a in autres if a and a != titre))       # sans doublon, dans l'ordre


def chercher_partout(titre: str, annee: int, est_une_serie: bool, cle: str, langue: str) -> dict | None:
    """Cherche dans la langue des fiches, puis dans celles des noms de fichiers ; rend la fiche dans la langue demandée.

    TMDB rend les titres dans la langue de la demande, et c'est ce titre qu'on compare à celui du fichier : en anglais seul,
    « Les Dents de la mer » ne ressemble plus à « Jaws ».
    """
    for essayee in dict.fromkeys((langue, *LANGUES_DES_FICHIERS)):
        retenu = chercher(titre, annee, est_une_serie, cle, langue=essayee)
        if retenu is not None:
            return retenu if essayee == langue else details(retenu["id"], est_une_serie, cle, langue=langue)
    return None


def chercher(titre: str, annee: int, est_une_serie: bool, cle: str, appel=demander, replis: bool = True, langue: str = LANGUE_D_ORIGINE) -> dict | None:
    """Cherche un film ou une série et rend le résultat retenu (None si rien de sûr).

    Sans résultat sûr, les variantes du titre sont essayées à leur tour (une demande de plus chacune), sauf si replis est faux.

    « appel » est la fonction qui parle à TMDB : les essais la remplacent par des réponses écrites d'avance.
    """
    parametres = {"query": titre, "language": code_tmdb(langue), "include_adult": "false"}
    if annee:
        parametres["first_air_date_year" if est_une_serie else "year"] = annee
    resultats = appel("/search/tv" if est_une_serie else "/search/movie", parametres, cle).get("results", [])
    if not resultats and annee:
        # L'année tirée du nom du fichier est parfois fausse : on retente sans elle.
        del parametres["first_air_date_year" if est_une_serie else "year"]
        resultats = appel("/search/tv" if est_une_serie else "/search/movie", parametres, cle).get("results", [])
    retenu = choisir(resultats, titre, annee, est_une_serie, strict=not replis)
    if retenu is None and replis:
        for autre in variantes(titre):
            retenu = chercher(autre, annee, est_une_serie, cle, appel, replis=False, langue=langue)
            # La variante n'est plus tout à fait le titre lu : si l'on connaît l'année, elle doit concorder
            # (« Tortue ninja » 1990 n'est pas le « Tortue Ninja » de 2025).
            if retenu is not None and (not annee or _annee_concorde(retenu, annee, est_une_serie)):
                return retenu
        # Les résultats du titre entier, en tout dernier : cette règle ne peut que trouver une série jusque-là introuvable.
        return _chercher_raccourci(titre, annee, est_une_serie, cle, appel, langue) or (choisir_serie_abregee(resultats, titre) if est_une_serie else None)
    return retenu


def choisir_serie_abregee(resultats: list[dict], titre: str) -> dict | None:
    """La série que l'on nomme en raccourci : sans son article (« X-Files » pour « The X-Files »), ou par le premier étage de
    son titre (« Ninjago » pour « Ninjago: Masters of Spinjitzu »).

    Un premier étage est souvent partagé par des séries dérivées : on n'en retient une que si elle est bien plus connue que
    les autres. Séries seulement : « Le Seigneur des anneaux » seul ne dit pas de quel film il s'agit.
    """
    def ecritures(resultat: dict) -> list[str]:
        return [resultat.get("name") or "", resultat.get("original_name") or ""]

    def votes(resultat: dict) -> int:
        return resultat.get("vote_count") or 0

    cherche = {normaliser(titre), ARTICLE_EN_TETE.sub("", normaliser(titre))}
    for r in resultats:
        if any(cherche & {normaliser(e), ARTICLE_EN_TETE.sub("", normaliser(e))} for e in ecritures(r)):
            return r
    # Le titre d'origine seulement : en français, « Marvel : Les Agents du S.H.I.E.L.D. » donnerait cette affiche à « Marvel ».
    abregees = [r for r in resultats if DEUX_ETAGES.search(origine := r.get("original_name") or "") and normaliser(DEUX_ETAGES.split(origine)[0]) in cherche]
    if not abregees:
        return None
    retenue = max(abregees, key=votes)
    # Toute série qui commence pareil est une rivale, même sans deux étages : « Fate/Zero » face à « Fate: The Winx Saga ».
    rivales = [votes(r) for r in resultats if r is not retenue and any(normaliser(e).startswith(tuple(c + " " for c in cherche)) for e in ecritures(r))]
    return retenue if votes(retenue) >= max(VOTES_MIN, NETTEMENT_PLUS_CONNUE * max(rivales, default=0)) else None


def _annee_concorde(resultat: dict, annee: int, est_une_serie: bool) -> bool:
    an = (resultat.get("first_air_date" if est_une_serie else "release_date") or "")[:4]
    return an.isdigit() and abs(int(an) - annee) <= ECART_ANNEE


def _chercher_raccourci(titre: str, annee: int, est_une_serie: bool, cle: str, appel, langue: str) -> dict | None:
    """Dernier recours pour un titre encombré (« Kiss Kiss Bang Bang Shane Black », « Conan 3 Kalidor La Légende Du Talisman ») :
    on redemande sans ses derniers mots, puis sans ses premiers. Comme la demande n'est plus le titre lu, on est plus exigeant :
    le titre trouvé doit être exactement la demande, et l'année concorder quand on la connaît. Sans année, un seul mot ne
    suffit pas. Un nombre n'est jamais retiré (« Hotel Transylvanie 3 » n'est pas « Hotel Transylvanie »). Avec l'année et un
    ou deux mots retirés à la fin, un titre qui commence par la demande est accepté (« Harry Potter Et L Ordre Du Ph x »)."""
    cle_titre, cle_origine = ("name", "original_name") if est_une_serie else ("title", "original_title")
    mots = titre.split()
    coupes = [(0, r) for r in range(1, MOTS_RETIRES_MAX + 1)] + [(r, 0) for r in range(1, MOTS_RETIRES_MAX + 1)]
    for debut, fin in coupes:
        gardes = mots[debut:len(mots) - fin]
        # Un nombre retiré à la fin est un numéro de suite : le film cherché n'est plus le même.
        if len(gardes) < (1 if annee else 2) or any(mot.isdigit() for mot in mots[len(mots) - fin:] if fin):
            continue
        demande = normaliser(" ".join(gardes))
        parametres = {"query": " ".join(gardes), "language": code_tmdb(langue), "include_adult": "false"}
        if annee:
            parametres["first_air_date_year" if est_une_serie else "year"] = annee
        for r in appel("/search/tv" if est_une_serie else "/search/movie", parametres, cle).get("results", [])[:RESULTATS_APPROCHES]:
            ecrits = [normaliser(r.get(cle_titre) or ""), normaliser(r.get(cle_origine) or "")]
            debut_de_titre = bool(annee) and debut == 0 and fin <= MOTS_FIN_ILLISIBLES and len(gardes) >= MOTS_DEBUT_MIN and any(e.startswith(demande + " ") for e in ecrits)
            if (demande in ecrits or debut_de_titre) and (not annee or _annee_concorde(r, annee, est_une_serie)):
                return r
    return None


def details(identifiant: int, est_une_serie: bool, cle: str, appel=demander, langue: str = LANGUE_D_ORIGINE) -> dict:
    """La fiche d'un film ou d'une série dont on connaît l'identifiant TMDB. Celle d'un film porte aussi son équipe."""
    if est_une_serie:
        return appel(f"/tv/{identifiant}", {"language": code_tmdb(langue)}, cle)
    # « append_to_response » joint l'équipe à la même réponse : un appel au lieu de deux par film.
    return appel(f"/movie/{identifiant}", {"language": code_tmdb(langue), "append_to_response": "credits"}, cle)


def saga_de(film: dict) -> dict:
    """La saga et la date de sortie lues dans la fiche complète d'un film (/movie/{id}) : saga_id, saga, sortie.

    « belongs_to_collection » y est absent ou nul pour un film seul : saga_id vaut alors 0, « demandé, pas de saga ».
    Une réponse de forme inattendue (collection qui n'est pas un objet, identifiant qui n'est pas un nombre) vaut
    « pas de saga » : elle ne doit pas arrêter le fil des fiches (audit 0.61, C6).
    """
    collection = film.get("belongs_to_collection")
    if not isinstance(collection, dict):
        collection = {}
    try:
        saga_id = int(collection.get("id") or 0)
    except (TypeError, ValueError):
        saga_id = 0
    nom = collection.get("name") if saga_id else ""
    sortie = film.get("release_date")
    return {"saga_id": saga_id, "saga": nom if isinstance(nom, str) else "", "sortie": sortie if isinstance(sortie, str) else ""}


def realisateurs_dans(credits: dict) -> str:
    """Le ou les réalisateurs lus dans l'équipe d'un film, séparés par « , » ("" s'il n'y en a pas)."""
    equipe = credits.get("crew") or []
    return ", ".join(dict.fromkeys(p["name"] for p in equipe if p.get("job") == METIER_REALISATEUR and p.get("name")))


def realisateur_de(identifiant: int, cle: str, appel=demander) -> str:
    """Les réalisateurs d'un film dont on n'a besoin de rien d'autre."""
    return realisateurs_dans(appel(f"/movie/{identifiant}/credits", {}, cle))


def message_arret() -> str:
    return tr("fiches", "TMDB ne répond pas. La recherche reprendra au prochain lancement, ou avec « Relancer ».")


# Textes provisoires, à revoir avec la maquette du champ de saisie de la clé.
def message_cle_refusee() -> str:
    return tr("fiches", "TMDB refuse la clé de Mire : la recherche des fiches est arrêtée.")


def message_cle_perso_refusee() -> str:
    return tr("fiches", "TMDB refuse la clé que vous avez saisie : la recherche des fiches est arrêtée.")


def message_forme_cle() -> str:
    return tr("fiches", "Ce texte n'a pas la forme d'une clé TMDB (« API Read Access Token »).")


def _message_d_echec(erreur: ErreurReseau) -> str:
    """Le message d'un échec d'une recherche à la main : clé refusée, ou réseau."""
    return message_cle_refusee() if isinstance(erreur, ErreurCleRefusee) else tr("fiches", "TMDB ne répond pas. Réessayez plus tard.")


class Fiches(QObject):
    """Cherche en fond les fiches manquantes et les range dans la bibliothèque."""

    change = Signal()
    avance = Signal()                   # le nombre de fiches restant à chercher, ou le message d'état, a changé
    _echec = Signal(str, bool)          # le fil de fond n'a pas pu joindre TMDB (détail technique, clé refusée ?)
    _trouvee = Signal(str, dict)        # cible (chemin du film, ou « serie:Nom »), fiche
    _realisateur_trouve = Signal(str, str)      # chemin du film, réalisateur
    _saga_trouvee = Signal(str, dict)           # chemin du film, sa saga (voir saga_de)
    _disparue = Signal(str, str)                # cible d'une fiche choisie que TMDB n'a plus, langue demandée
    _abandonnee = Signal(str)                   # cible d'une fiche qu'une erreur imprévue a empêché de ranger
    propositions = Signal(str, list, str)       # chemin du film, résultats à proposer, message s'il n'y en a pas

    def __init__(self, bibliotheque: Bibliotheque, reglages: Reglages, dossier_donnees: Path, parent=None) -> None:
        super().__init__(parent)
        self._bibliotheque = bibliotheque
        self._reglages = reglages
        self._dossier_donnees = dossier_donnees
        self._cle = lire_cle(dossier_donnees)
        self._cle_refusee = False
        self._langue = self._langue_voulue()        # lue aussi par le fil de fond
        self._dossier_affiches = dossier_donnees / "affiches"
        self._dossier_affiches.mkdir(parents=True, exist_ok=True)
        self._file: queue.Queue[tuple[str, str, int, bool, int]] = queue.Queue()
        self._en_file: set[str] = set()
        # La file et ce compte changent ensemble : sans verrou, une relance tombée pendant que le fil de fond vide
        # la file après une panne laissait des demandes en attente et un compte à zéro.
        self._verrou_file = threading.Lock()
        self._genres: dict[bool, dict[int, str]] = {}      # noms des genres, films (False) et séries (True)
        self._message: Callable[[], str] | None = None      # ce qui empêche la recherche d'avancer (voir etat)
        self._detail_echec = ""
        self._annonce = Cadence(self.change.emit, INTERVALLE_ANNONCE_MS, self)
        self._trouvee.connect(self._ranger)
        self._realisateur_trouve.connect(self._ranger_realisateur)
        self._saga_trouvee.connect(self._ranger_saga)
        self._disparue.connect(self._garder_la_fiche)
        self._abandonnee.connect(self._abandonner)
        self._echec.connect(self._noter_echec)
        bibliotheque.parcoursFini.connect(self.relancer)
        # Seul l'interrupteur des fiches en ligne relance la recherche : s'abonner à tous les réglages
        # balayait la bibliothèque à chaque écriture.
        reglages.regle.connect(lambda cle: self.relancer() if cle in (CLE_REGLAGE, "") else None)
        reglages.regle.connect(lambda cle: self.suivre_la_langue() if cle in (CLE_LANGUE, "") else None)
        threading.Thread(target=self._travailler, daemon=True).start()
        self.relancer()

    def _langue_voulue(self) -> str:
        voulue = langue_de_mire.resolue(self._reglages.valeur(CLE_LANGUE))
        return voulue if voulue in langue_de_mire.LANGUES else langue_de_mire.courante()

    def suivre_la_langue(self) -> None:
        """La langue des fiches a pu changer, par son réglage ou avec celle de Mire : redemande celles qui sont dans une autre.

        Chacune reste affichée jusqu'à l'arrivée de la nouvelle. La base retient la langue de chaque fiche : interrompue,
        la reprise se termine au lancement suivant.
        """
        self.avance.emit()                  # le message d'état est à relire dans la langue de Mire
        voulue = self._langue_voulue()
        if voulue == self._langue:
            return
        self._langue = voulue
        # Ce qui attendait était demandé pour l'ancienne langue : revenu à la première, on redemanderait tout pour rien.
        self._vider_la_file()
        self.relancer()

    @property
    def disponible(self) -> bool:
        """Vrai si cette version de Mire a une clé et que l'utilisateur n'a pas coupé la recherche."""
        return bool(self._cle) and bool(self._reglages.valeur(CLE_REGLAGE))

    @Slot(result=bool)
    def aUneCle(self) -> bool:
        return bool(self._cle)

    @Slot(result=bool)
    def cleRefusee(self) -> bool:
        """Vrai si TMDB a refusé la clé employée (et non « pas de réseau ») : il faut une autre clé."""
        return self._cle_refusee

    @Slot(result=bool)
    def aUneClePerso(self) -> bool:
        """Vrai si l'utilisateur a saisi sa propre clé. La clé elle-même ne sort jamais de ce module."""
        return bool(_lire_fichier_cle(self._dossier_donnees / FICHIER_CLE_PERSO))

    @Slot(str, result=str)
    def poserClePerso(self, texte: str) -> str:
        """Garde la clé saisie et relance la recherche avec elle. Rend "" si elle est gardée, sinon pourquoi pas.

        Seule la forme est vérifiée ici ; c'est TMDB qui dira à la première requête si elle est acceptée.
        """
        cle = "".join(texte.split())         # un copier-coller emporte souvent un retour à la ligne
        if not FORME_CLE.fullmatch(cle):
            return message_forme_cle()
        fichier = self._dossier_donnees / FICHIER_CLE_PERSO
        provisoire = fichier.with_suffix(".tmp")
        provisoire.write_text(cle, encoding="utf-8")
        os.replace(provisoire, fichier)     # d'un bloc : une coupure ne laisse pas une clé à moitié écrite
        self._changer_de_cle()
        return ""

    @Slot()
    def oublierClePerso(self) -> None:
        """Efface la clé saisie : Mire reprend la sienne."""
        (self._dossier_donnees / FICHIER_CLE_PERSO).unlink(missing_ok=True)
        self._changer_de_cle()

    def _changer_de_cle(self) -> None:
        self._cle = lire_cle(self._dossier_donnees)
        self._cle_refusee = False
        self.relancer()

    @Slot(result=bool)
    def actives(self) -> bool:
        """Vrai si la page d'un titre peut proposer une autre fiche (clé présente, recherche non coupée)."""
        return self.disponible

    @Slot(result=str)
    def etat(self) -> str:
        """Ce qui empêche la recherche d'avancer, en clair ("" si tout va bien)."""
        # Écrit à la lecture, et non quand la panne arrive : Mire a pu changer de langue depuis.
        return self._message() if self._message else ""

    @Slot(result=int)
    def restant(self) -> int:
        """Nombre de fiches encore à chercher."""
        return len(self._en_file) if self.disponible else 0

    @Slot()
    def relancer(self, *_) -> None:
        """Met en file ce qui n'a pas de fiche, ou une fiche trop ancienne. Films et séries seulement.

        Appelée au lancement, après chaque parcours, quand un réglage change, et par le bouton « Relancer ».
        """
        self._message = None
        self._cle_refusee = False           # « Relancer » réessaie : si la clé est toujours refusée, TMDB le redira
        if self.disponible:
            limite = time.time() - RAFRAICHIR_APRES_S
            demandes = self._bibliotheque.sans_fiche(limite, self._langue)
            # Après les fiches, les films rangés avant que Mire ne garde leur saga ou leur réalisateur : un appel chacun.
            # La demande de saga rapporte aussi le réalisateur : un film à qui il manque les deux n'est demandé qu'une fois.
            sans_saga = self._bibliotheque.sans_saga()
            avec_saga = {chemin for chemin, _identifiant in sans_saga}
            complements = [(PREFIXE_REALISATEUR, chemin, identifiant) for chemin, identifiant in self._bibliotheque.sans_realisateur()
                           if chemin not in avec_saga]
            complements += [(PREFIXE_COLLECTION, chemin, identifiant) for chemin, identifiant in sans_saga]
            with self._verrou_file:
                for demande in demandes:
                    self._mettre_en_file(demande)
                for prefixe, chemin, identifiant in complements:
                    if chemin not in self._en_file:
                        self._mettre_en_file((prefixe + chemin, "", 0, False, identifiant, False))
        self.avance.emit()

    def _mettre_en_file(self, demande: tuple[str, str, int, bool, int, bool]) -> None:
        """Ajoute une demande, sauf si elle attend déjà. À appeler en tenant _verrou_file."""
        if demande[0] not in self._en_file:
            self._en_file.add(demande[0])
            self._file.put(demande)

    def _sortir_de_la_file(self, cible: str) -> None:
        with self._verrou_file:
            self._en_file.discard(cible)

    def _vider_la_file(self) -> None:
        with self._verrou_file:
            while True:
                try:
                    self._file.get_nowait()
                except queue.Empty:
                    break
            self._en_file.clear()

    @Slot(str, bool)
    def _noter_echec(self, detail: str, cle_refusee: bool) -> None:
        """TMDB injoignable ou clé refusée : la file a été vidée par le fil de fond, on le dit et on attend une relance."""
        self._detail_echec = detail         # gardé pour les essais et le débogage ; l'utilisateur lit le message
        self._cle_refusee = cle_refusee
        if not cle_refusee:
            self._message = message_arret
        else:
            self._message = message_cle_perso_refusee if self.aUneClePerso() else message_cle_refusee
        self.avance.emit()

    def _noms_des_genres(self, est_une_serie: bool) -> dict[int, str]:
        """La liste des genres de TMDB : demandée seulement pour un genre que genres.py ne connaît pas."""
        if est_une_serie not in self._genres:
            reponse = demander("/genre/tv/list" if est_une_serie else "/genre/movie/list", {"language": "fr"}, self._cle)
            self._genres[est_une_serie] = {g["id"]: g["name"] for g in reponse.get("genres", [])}
        return self._genres[est_une_serie]

    def _fiche_de(self, resultat: dict, est_une_serie: bool, etat: int, langue: str) -> dict:
        """Met un résultat de TMDB sous la forme que range la bibliothèque, et télécharge sa jaquette.

        Les genres se rangent d'après leur numéro (voir genres.py) : leur nom changerait avec la langue des fiches.
        """
        genres = noms_de_genres.a_ranger(resultat, lambda: self._noms_des_genres(est_une_serie))
        fiche = {"etat": etat, "identifiant": resultat["id"], "resume": resultat.get("overview") or "", "genres": ", ".join(genres),
                 "langue": resultat.get("original_language") or "", "affiche": "", "fiche_langue": langue}
        if est_une_serie:
            # L'année de première diffusion : c'est elle qui permet de filtrer les séries par décennie.
            annee = (resultat.get("first_air_date") or "")[:4]
            fiche["annee"] = int(annee) if annee.isdigit() else 0
        else:
            # Saga et réalisateur ne sont donnés que par la fiche complète : un résultat de recherche ne les porte pas.
            complete = resultat if "credits" in resultat else self._fiche_complete(resultat["id"], langue)
            fiche["realisateur"] = self._realisateur_lu(complete, resultat["id"])
            fiche.update(saga_de(complete))
            # Le titre de la fiche remplace à l'affichage celui tiré du nom du fichier (casse, accents, ponctuation).
            fiche["titre"] = resultat.get("title") or ""
        image = resultat.get("poster_path")
        if image:
            # Films et séries ont chacun leur numérotation chez TMDB : le préfixe évite qu'une jaquette en écrase une autre.
            # La langue aussi : sous le même nom, l'écran garderait en mémoire l'image de l'ancienne langue jusqu'au lancement suivant.
            suffixe = "" if langue == LANGUE_D_ORIGINE else f"_{langue}"
            destination = self._dossier_affiches / f"{'tv_' if est_une_serie else ''}{resultat['id']}{suffixe}.jpg"
            try:
                if telecharger_image(image, destination):
                    fiche["affiche"] = str(destination)
            except ErreurImage as erreur:
                # Le reste de la fiche vaut quand même : elle se range, et se redemandera pour sa jaquette (voir noter_fiche).
                journal.warning("Jaquette non reçue, à redemander : %s", erreur)
                fiche["image_manquee"] = True
        return fiche

    def _fiche_complete(self, identifiant: int, langue: str) -> dict:
        """La fiche complète d'un film trouvé par la recherche ; sans équipe ni saga si TMDB l'a retirée entre-temps."""
        try:
            return details(identifiant, False, self._cle, langue=langue)
        except ErreurIntrouvable:
            return {"credits": {}}

    def _realisateur_lu(self, complete: dict, identifiant: int) -> str:
        """Le réalisateur joint à la fiche complète ; redemandé à part si TMDB ne l'y a pas joint."""
        credits = complete.get("credits")
        return realisateurs_dans(credits) if isinstance(credits, dict) else realisateur_de(identifiant, self._cle)

    def _par_identifiant(self, identifiant: int, est_une_serie: bool, langue: str) -> dict | None:
        """La fiche que désigne le dossier, ou None s'il n'en désigne pas ou se trompe : le titre est alors cherché."""
        if not identifiant:
            return None
        try:
            return details(identifiant, est_une_serie, self._cle, langue=langue)
        except ErreurIntrouvable:
            # Surtout pas une panne du réseau : elle viderait la file, et ce dossier bloquerait toutes les autres fiches.
            return None

    def _travailler(self) -> None:
        """Fil de fond : une recherche après l'autre. Au premier échec du réseau, il abandonne la file et attend une relance."""
        while True:
            cible, titre, annee, est_une_serie, identifiant, choisie = self._file.get()
            langue = self._langue       # la même du début à la fin de cette fiche, même si le réglage change pendant ce temps
            if not self.disponible:
                self._sortir_de_la_file(cible)
                continue
            try:
                if cible.startswith(PREFIXE_REALISATEUR):
                    self._realisateur_trouve.emit(cible[len(PREFIXE_REALISATEUR):], realisateur_de(identifiant, self._cle))
                    continue
                if cible.startswith(PREFIXE_COLLECTION):
                    chemin, complete = cible[len(PREFIXE_COLLECTION):], details(identifiant, False, self._cle, langue=langue)
                    self._realisateur_trouve.emit(chemin, self._realisateur_lu(complete, identifiant))
                    self._saga_trouvee.emit(chemin, saga_de(complete))
                    continue
                if choisie:
                    # Fiche choisie à la main : on la redemande telle quelle, sans refaire de recherche.
                    fiche = self._fiche_de(details(identifiant, est_une_serie, self._cle, langue=langue), est_une_serie, CHOISIE, langue)
                else:
                    resultat = self._par_identifiant(identifiant, est_une_serie, langue) or chercher_partout(titre, annee, est_une_serie, self._cle, langue)
                    fiche = {"etat": INTROUVABLE, "fiche_langue": langue} if resultat is None else self._fiche_de(resultat, est_une_serie, TROUVEE, langue)
                self._trouvee.emit(cible, fiche)
            except ErreurIntrouvable:
                # Avant ErreurReseau, dont elle hérite : un seul numéro retiré par TMDB vidait la file, à chaque lancement.
                self._conclure_sans_reponse(cible, langue)
            except ErreurReseau as erreur:
                # Inutile d'essayer les suivantes sans réseau : on vide la file, rien n'est marqué, tout se redemandera.
                self._vider_la_file()
                self._echec.emit(str(erreur), isinstance(erreur, ErreurCleRefusee))
            except Exception:  # noqa: BLE001  (réponse inattendue, disque : une seule fiche ne doit pas arrêter toutes les suivantes)
                journal.exception("Fiche abandonnée, elle sera redemandée à la prochaine relance")
                self._abandonnee.emit(cible)

    def _conclure_sans_reponse(self, cible: str, langue: str) -> None:
        """TMDB a retiré ou fusionné ce numéro : on note la question comme posée, pour ne plus la refaire à chaque lancement."""
        if cible.startswith(PREFIXE_REALISATEUR):
            self._realisateur_trouve.emit(cible[len(PREFIXE_REALISATEUR):], "")
        elif cible.startswith(PREFIXE_COLLECTION):
            self._saga_trouvee.emit(cible[len(PREFIXE_COLLECTION):], saga_de({}))
        else:
            # Seule une fiche choisie à la main arrive ici (les autres numéros retombent sur la recherche du titre). On ne
            # cherche pas à sa place : ce serait défaire le choix de l'utilisateur, peut-être pour un autre film.
            self._disparue.emit(cible, langue)

    @Slot(str)
    def _abandonner(self, cible: str) -> None:
        """Rien n'est marqué dans la base : la fiche reste à chercher, sans compter parmi celles qui restent à venir."""
        self._sortir_de_la_file(cible)
        self.avance.emit()

    @Slot(str, str)
    def _garder_la_fiche(self, cible: str, langue: str) -> None:
        self._sortir_de_la_file(cible)
        self._bibliotheque.garder_la_fiche(cible, langue)
        self.avance.emit()

    @Slot(str, dict)
    def _ranger(self, cible: str, fiche: dict) -> None:
        self._sortir_de_la_file(cible)
        self._bibliotheque.noter_fiche(cible, fiche)
        # « change » fait relire aux pages le compte des titres sans fiche (30 ms à 90 000 titres) : regroupé en rafale.
        self._annonce.demander()
        self.avance.emit()
        if fiche.get("fiche_langue", self._langue) != self._langue:
            self.relancer()         # partie avant le changement de langue : elle est déjà à redire

    @Slot(str, str)
    def _ranger_realisateur(self, chemin: str, realisateur: str) -> None:
        self._sortir_de_la_file(PREFIXE_REALISATEUR + chemin)
        self._bibliotheque.noter_realisateur(chemin, realisateur)
        self.avance.emit()

    @Slot(str, dict)
    def _ranger_saga(self, chemin: str, saga: dict) -> None:
        self._sortir_de_la_file(PREFIXE_COLLECTION + chemin)
        self._bibliotheque.noter_saga(chemin, saga)
        self.avance.emit()

    # --- Demandes faites à la main, depuis le panneau « Corriger » ou la page « Sans fiche » ---
    # Chacune part dans son propre fil : elles doivent répondre même si le fil de fond s'est arrêté.
    # La cible est le chemin d'un film, ou « serie:Nom » pour une série entière.

    @Slot(str, str)
    def proposer(self, chemin: str, titre: str) -> None:
        """Cherche les films (ou les séries) qui portent ce titre et les annonce par le signal « propositions »."""
        est_une_serie = chemin.startswith(PREFIXE_SERIE)
        cle_titre, cle_date = ("name", "first_air_date") if est_une_serie else ("title", "release_date")
        if not self.disponible or not titre.strip():
            self.propositions.emit(chemin, [], "")
            return

        def chercher_tout() -> None:
            mots = titre.split()
            try:
                # Le titre entier, puis sans ses derniers mots, puis sans ses premiers (« equipe-scooby doo monster of mexico »).
                coupes = [(0, r) for r in range(MOTS_RETIRES_MAX + 1)] + [(r, 0) for r in range(1, MOTS_RETIRES_MAX + 1)]
                for debut, fin in coupes:
                    if len(mots) - debut - fin < MOTS_GARDES_MIN:
                        continue
                    demande = " ".join(mots[debut:len(mots) - fin])
                    resultats = demander("/search/tv" if est_une_serie else "/search/movie",
                                         {"query": demande, "language": code_tmdb(self._langue), "include_adult": "false"}, self._cle).get("results", [])
                    if resultats:
                        break
            except ErreurReseau as erreur:
                self.propositions.emit(chemin, [], _message_d_echec(erreur))
                return
            liste = [{"identifiant": r["id"], "titre": r.get(cle_titre) or "", "annee": (r.get(cle_date) or "")[:4],
                      "resume": (r.get("overview") or "")[:RESUME_COURT]} for r in resultats[:PROPOSITIONS_MAX]]
            self.propositions.emit(chemin, liste, "" if liste else tr("fiches", "Aucune série ne porte ce titre sur TMDB.") if est_une_serie
                                   else tr("fiches", "Aucun film ne porte ce titre sur TMDB."))

        threading.Thread(target=chercher_tout, daemon=True).start()

    @Slot(str, int)
    def retenir(self, chemin: str, identifiant: int) -> None:
        """Remplace la fiche du film (ou de la série) par celle que l'utilisateur a désignée."""
        est_une_serie = chemin.startswith(PREFIXE_SERIE)

        langue = self._langue

        def remplacer() -> None:
            try:
                complete = details(identifiant, est_une_serie, self._cle, langue=langue)
                self._trouvee.emit(chemin, self._fiche_de(complete, est_une_serie, CHOISIE, langue))
            except ErreurReseau as erreur:
                self.propositions.emit(chemin, [], _message_d_echec(erreur))

        threading.Thread(target=remplacer, daemon=True).start()

    @Slot(str)
    def refuser(self, chemin: str) -> None:
        """Retire la fiche du film (ou de la série) et n'en cherche plus : l'image tirée de la vidéo revient."""
        self._ranger(chemin, {"etat": REFUSEE})