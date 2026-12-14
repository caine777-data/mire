"""
Date de tournage d'une vidéo personnelle, par ordre de confiance décroissant.

D'abord les métadonnées lues dans le fichier, puis le nom du fichier, enfin la date du fichier
(la moins sûre : une copie ou un transfert la remet à zéro). Ce module ne fait que du calcul, sans
disque, sans Qt ni mpv, pour être testé seul (essais/test_dates.py). Toute date avant ANNEE_MIN
ou au-delà de demain est refusée : c'est une horloge d'appareil déréglée.
"""

import re
from datetime import datetime, timedelta, timezone

ANNEE_MIN = 1990                    # avant, horloge d'appareil jamais réglée : 1904, 1970, 1980
SECONDES_PAR_JOUR = 24 * 3600
MARGE_FUTUR = SECONDES_PAR_JOUR     # un jour tolérable dans le futur (fuseaux, horloge légèrement avancée)
HEURE_PAR_DEFAUT = 12               # une date sans heure est placée à midi local : un décalage horaire ne change pas le jour

ORIGINE_INTERNE = "interne"
ORIGINE_NOM = "nom"
ORIGINE_FICHIER = "fichier"

# Clés de métadonnées, de la plus fiable à la moins fiable. La première porte le fuseau du lieu de tournage,
# la deuxième est en UTC, les suivantes sont saisies par des outils et souvent approximatives.
_CLES_DATE = ("com.apple.quicktime.creationdate", "creation_time", "date_recorded", "date")

_SECONDES_PAR_HEURE = 3600
_SECONDES_PAR_MINUTE = 60

# Date ISO 8601 : heure, fractions et fuseau facultatifs ; « T » ou espace ; fuseau « Z », « +02:00 » ou « +0200 ».
_ISO = re.compile(
    r"^\s*(\d{4})-(\d{2})-(\d{2})"
    r"(?:[T ](\d{2}):(\d{2})(?::(\d{2})(?:[.,]\d+)?)?\s*(Z|[+-]\d{2}(?::?\d{2})?)?)?\s*$",
    re.I,
)

# Formes de date dans un nom de fichier. Les chiffres voisins sont exclus : « 1234202312259999 » n'est pas une date.
_NOM_COMPACT = re.compile(r"(?<!\d)(\d{4})(\d{2})(\d{2})(?!\d)(?:[_-](\d{2})(\d{2})(\d{2}))?")   # 20231225_143012, PXL_..._143012345
_NOM_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)(?:[ _T](\d{2})[.:-](\d{2})[.:-](\d{2})(?!\d))?")
_NOM_FRANCAIS = re.compile(r"(?<!\d)(\d{2})[-.](\d{2})[-.](\d{4})(?!\d)")                          # jour-mois-année


def _maintenant(maintenant: float | None) -> float:
    """Heure de référence : celle fournie (essais) ou l'horloge réelle."""
    return datetime.now().timestamp() if maintenant is None else maintenant


def _horodatage(annee: int, mois: int, jour: int, heure: int, minute: int, seconde: int,
                fuseau: timezone | None, maintenant: float) -> float:
    """Horodatage Unix d'une date, ou 0.0 si elle est impossible, trop ancienne ou dans le futur."""
    if annee < ANNEE_MIN:
        return 0.0
    try:
        # Sans fuseau, datetime lit la date en heure locale de la machine, ce qui est voulu.
        valeur = datetime(annee, mois, jour, heure, minute, seconde, tzinfo=fuseau).timestamp()
    except (ValueError, OverflowError, OSError):
        return 0.0
    return valeur if valeur <= maintenant + MARGE_FUTUR else 0.0


def _lire_fuseau(texte: str | None) -> timezone | None:
    """Fuseau d'une date ISO : None si absent (heure locale), UTC pour « Z », sinon le décalage écrit."""
    if not texte:
        return None
    if texte.upper() == "Z":
        return timezone.utc
    signe = -1 if texte[0] == "-" else 1
    chiffres = texte[1:].replace(":", "")
    heures = int(chiffres[:2])
    minutes = int(chiffres[2:4] or 0)
    return timezone(signe * timedelta(seconds=heures * _SECONDES_PAR_HEURE + minutes * _SECONDES_PAR_MINUTE))


def _lire_iso(valeur: str, maintenant: float) -> float:
    """Horodatage d'une valeur ISO 8601, ou 0.0 si elle est illisible ou refusée."""
    trouve = _ISO.match(valeur)
    if not trouve:
        return 0.0
    annee, mois, jour, heure, minute, seconde, fuseau = trouve.groups()
    if heure is None:
        # Date seule : midi local, sans fuseau.
        return _horodatage(int(annee), int(mois), int(jour), HEURE_PAR_DEFAUT, 0, 0, None, maintenant)
    try:
        zone = _lire_fuseau(fuseau)
    except ValueError:      # décalage hors limites (ex. +99:00)
        return 0.0
    return _horodatage(int(annee), int(mois), int(jour), int(heure), int(minute), int(seconde or 0), zone, maintenant)


def date_dans_metadonnees(metadonnees: dict, maintenant: float | None = None) -> float:
    """Date de tournage lue dans les métadonnées libmpv, ou 0.0 si aucune clé ne donne une date plausible."""
    reference = _maintenant(maintenant)
    # libmpv rend des clés de casse variable (« creation_time », « Creation_Time »).
    par_cle = {str(cle).lower(): valeur for cle, valeur in metadonnees.items()}
    for cle in _CLES_DATE:
        valeur = par_cle.get(cle)
        if valeur is None:
            continue
        horodatage = _lire_iso(str(valeur), reference)
        if horodatage:
            return horodatage       # une clé illisible ou refusée laisse la suivante tenter sa chance
    return 0.0


def _date_du_nom(trouve: re.Match, ordre_francais: bool, maintenant: float) -> float:
    """Horodatage d'un motif trouvé dans un nom. Une heure absurde (« 996677 ») se rabat sur midi plutôt que d'ôter la date."""
    groupes = trouve.groups()
    if ordre_francais:
        jour, mois, annee = groupes
        return _horodatage(int(annee), int(mois), int(jour), HEURE_PAR_DEFAUT, 0, 0, None, maintenant)
    annee, mois, jour, heure, minute, seconde = groupes
    if heure is not None:
        valeur = _horodatage(int(annee), int(mois), int(jour), int(heure), int(minute), int(seconde), None, maintenant)
        if valeur:
            return valeur
    return _horodatage(int(annee), int(mois), int(jour), HEURE_PAR_DEFAUT, 0, 0, None, maintenant)


def date_dans_nom(nom: str, maintenant: float | None = None) -> float:
    """Date de tournage devinée d'après un nom de fichier (heure locale), ou 0.0 si le nom n'en contient pas."""
    reference = _maintenant(maintenant)
    for motif, ordre_francais in ((_NOM_COMPACT, False), (_NOM_ISO, False), (_NOM_FRANCAIS, True)):
        for trouve in motif.finditer(nom):
            horodatage = _date_du_nom(trouve, ordre_francais, reference)
            if horodatage:
                return horodatage
    return 0.0


def date_de_tournage(metadonnees: dict, nom: str, date_fichier: float, maintenant: float | None = None) -> tuple[float, str]:
    """Première source qui répond, avec son origine ; la date du fichier en dernier recours, (0.0, "") si elle manque aussi."""
    horodatage = date_dans_metadonnees(metadonnees, maintenant)
    if horodatage:
        return horodatage, ORIGINE_INTERNE
    horodatage = date_dans_nom(nom, maintenant)
    if horodatage:
        return horodatage, ORIGINE_NOM
    if date_fichier:
        return date_fichier, ORIGINE_FICHIER
    return 0.0, ""


# Mots que les appareils mettent dans leurs noms de fichiers : « VID 20231225 143012 », « IMG 1234 »,
# « WhatsApp Video 2023-12-25 at 14 30 12 », « WIN 20231225 14 30 12 Pro »… Un nom fait seulement de ces
# mots et de chiffres ne dit rien à personne.
MOTS_D_APPAREIL = frozenset({"vid", "img", "mov", "pxl", "dsc", "dscn", "dscf", "mvi", "gopr", "video", "whatsapp", "at", "clip", "win", "pro", "trim"})
NOMS_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def nom_d_appareil(titre: str) -> bool:
    """Vrai si ce titre est un nom donné par l'appareil (caméra, téléphone) et non par une personne."""
    mots = re.findall(r"[^\W_]+", titre.lower())
    return bool(mots) and all(mot in MOTS_D_APPAREIL or any(c.isdigit() for c in mot) for mot in mots)


def titre_date(horodatage: float, origine: str) -> str:
    """La date de tournage écrite pour être lue : « 25 décembre 2023, 14 h 30 ».

    Sans l'heure quand la date vient seulement du fichier : une copie ou une retouche a pu la changer,
    le jour reste en général le bon, l'heure beaucoup moins.
    """
    quand = datetime.fromtimestamp(horodatage)
    jour = f"{'1er' if quand.day == 1 else quand.day} {NOMS_MOIS[quand.month - 1]} {quand.year}"
    return jour if origine == ORIGINE_FICHIER else f"{jour}, {quand.hour} h {quand.minute:02d}"


def jour_local(horodatage: float) -> str:
    """Jour « AAAA-MM-JJ » en heure locale, ou "" pour 0 : sert à regrouper les clips d'un même jour."""
    if not horodatage:
        return ""
    return datetime.fromtimestamp(horodatage).date().isoformat()
