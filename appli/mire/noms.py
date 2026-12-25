"""
Analyse des noms de fichiers : retrouver le titre, l'année, la saison et l'épisode.

Les fichiers portent souvent bien plus que leur titre (« 1080p », « x265 »,
« MULTi », nom d'équipe…). C'est la première cause d'erreur des médiathèques :
un mauvais titre donne une mauvaise jaquette. Ce module ne fait que du texte,
sans réseau ni disque, pour pouvoir être testé sur une longue liste de cas
(essais/test_noms.py). Beaucoup de règles viennent de noms relevés sur de
vraies bibliothèques : chacune porte son exemple en commentaire.
"""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path, PureWindowsPath

from mire.albums import dossier_de
from mire.langue import tr

ANNEE_MIN = 1900
ANNEE_MAX = date.today().year + 1

# Mots qui ne font jamais partie d'un titre. Le titre s'arrête au premier d'entre eux.
_PARASITES = {
    # définition et source
    "480p", "576p", "720p", "1080p", "1080i", "2160p", "4320p", "4k", "8k", "uhd", "hd", "sd", "fhd",
    "bluray", "blu-ray", "bdrip", "brrip", "bdremux", "remux", "bdmv", "web", "webdl", "web-dl", "webrip", "hdtv",
    "pdtv", "dvdrip", "dvd", "dvdscr", "hdrip", "hdlight", "4klight", "mhd", "cam", "ts", "tvrip", "vhsrip",
    # codecs image et son
    "x264", "x265", "h264", "h265", "h.264", "h.265", "hevc", "avc", "xvid", "divx", "av1", "vp9", "10bit", "8bit",
    "hdr", "hdr10", "hdr10+", "dv", "dovi", "sdr", "ac3", "eac3", "ddp", "dd", "dd5", "ddp5", "dts", "dts-hd",
    "dtshd", "truehd", "atmos", "aac", "flac", "mp3", "opus", "5.1", "7.1", "2.0", "6ch", "2ch",
    # langues et versions
    "truefrench", "vff", "vfq", "vfi", "vf", "vf2", "vostfr", "vost", "vo", "multi", "subfrench",
    "eng", "fra", "fre", "dubbed", "subbed", "vfilight",
    # éditions et étiquettes de diffusion
    "unrated", "remastered", "repack", "imax", "uncut", "revisited", "redux",
    "integrale", "intégrale", "hdlite", "tvriphd", "multilangues",
}
# Mots qui sont tantôt une étiquette, tantôt un mot de titre (« The English Patient », « The French Connection »,
# « Blade Runner Ultimate 1982 »). Ils ne coupent le titre qu'écrits en capitales, ou suivis d'une autre étiquette,
# ou, pour les mentions d'édition, suivis de l'année ou de rien.
_LANGUES_AMBIGUES = {"english", "french", "dual", "limited", "complete", "internal", "proper", "extended"}
_EDITIONS_AMBIGUES = {"cut", "ultimate", "light"}
# Langues en deux lettres : des étiquettes seulement en majuscules (« en » est aussi un mot de titre).
_ETIQUETTES_MAJUSCULES = {"FR", "EN", "VL", "BR", "DC"}        # « DC » : director's cut, sauf en tête (« DC Showcase »)
_AUTOUR_ANNEE = "()-–"      # « (1994) », « -1971 »
_AN = r"(?:19|20)\d{2}"     # une année, à encadrer selon le cas
# Mot posé à la place d'une mention d'édition ou d'une étiquette collée : c'est un parasite, le titre s'arrête là.
_BORNE = "multi"
# « Dark Star Version cinéma », « Kingdom Of Heaven Director s Cut » : la mention d'édition n'est pas dans le titre.
_EDITIONS = re.compile(r"\b(?:version[ ._](?:cin[ée]ma|longue|courte|int[ée]grale|restaur[ée]e)|original[ ._]version"
                       r"|director[ ._']*s?[ ._]*cut|final[ ._]cut)\b", re.I)
_PARTIE = re.compile(r"[ ._](?:partie|part)[ ._]+\d(?![A-Za-z\d])", re.I)               # « Autant en emporte le vent Partie 1 1939 »
# « TheExorcistMULTi », « WarrenLight » : étiquette collée à la fin d'un mot du titre.
_ETIQUETTE_COLLEE = re.compile(r"(?<=[a-z])(?:MULTi|MULTI|Light|LiGHT|TRUEFRENCH|FRENCH|VOSTFR)\b")
# Les mots qui disent la saison et l'épisode, en français, en anglais, en allemand et en espagnol. Tous sont compris quelle que soit
# la langue de Mire : c'est le fichier qui est nommé ainsi. episodes.py s'en sert aussi.
MOT_SAISON = r"(?:saison|season|staffel|temporada)"
MOT_EPISODE = r"(?:[ée]pisode|folge|episodio|cap[íi]tulo)"
_SERIE = [
    # S01E02, s1 e2 ; collé à la suite aussi (« S01E01WEB », « S06E01Episode 01 », « S09E19E20 », relevés sur de vrais fichiers).
    re.compile(r"\bs(\d{1,2})[ .x_-]*e(\d{1,3})(?!\d)", re.I),
    re.compile(r"\b(\d{1,2})x(\d{2,3})\b", re.I),                           # 1x02, 8X03
    re.compile(rf"\b{MOT_SAISON}[ ._-]*(\d{{1,2}})[ ._-]*{MOT_EPISODE}[ ._-]*(\d{{1,3}})\b", re.I),
]
_EPISODE_REPETE = re.compile(rf"^[ ._-]*(?:{MOT_EPISODE}|ep|e)[ ._-]*\d{{1,3}}(?!\d)[ ._-]*", re.I)     # « S06E01Episode 01 - Le Cercle Arctique », « S09E19E20 »
_SAISON_ABREGEE_EN_FIN = re.compile(r"[ ._-]+s(\d{1,2})$", re.I)                        # dossier « Man.Vs.Wild.S06 »
_EPISODE_SEUL = re.compile(rf"\b(?:{MOT_EPISODE}|ep|e)[ ._-]*(\d{{1,3}})\b", re.I)
_DOSSIER_SAISON = re.compile(rf"^(?:{MOT_SAISON}|s)[ ._-]*(\d{{1,2}})$", re.I)
# « Code Quantum Saison 02 » : un dossier de saison qui répète le nom de la série. Le « s » seul n'est pas
# accepté ici : derrière un nom, il finirait de vrais titres (« Apollo S13 »).
_SAISON_EN_FIN = re.compile(rf"[ ._-]+{MOT_SAISON}[ ._-]*(\d{{1,2}})$", re.I)


def titre_depuis_fichier(chemin: Path) -> str:
    """Nom lisible pour une vidéo personnelle ou un morceau : le nom du fichier, sans y chercher un film."""
    return " ".join(chemin.stem.replace(".", " ").replace("_", " ").split())


def sans_saison(nom: str) -> str:
    """Le nom d'une série sans la saison qui le termine : « Code Quantum Saison 02 » donne « Code Quantum »."""
    return _SAISON_EN_FIN.sub("", nom.strip()) or nom
_ENTRE_CROCHETS = re.compile(r"\[[^\]]*\]|\{[^}]*\}")
_ANNEE = re.compile(rf"(?<!\d)({_AN})(?!\d)")
# Ce qui entoure le titre sans en faire partie, retiré avant tout découpage.
_ENREGISTREMENT_TELE = re.compile(r"_[^_]+_\d{4}(?:_\d{2}){4}$")            # « Titre_Arte_2019_03_02_21_41 »
_NUMERO_DE_COLLECTION = re.compile(r"^.{0,20}?\bN°\s*\d+\s*[-.]?\s*")        # « Marvel -N°16 Spider-Man Homecoming »
_EMPREINTE = re.compile(r"[ _.-]?\b[0-9a-f]{16,}\b")                        # « titre_041c0589ac40b024… »
# Parenthèse qui suit le titre et n'est pas une année : « (Roberto Begnini) », « (couleur) », « (VFF - VO) », « () ».
_SIGNES_PERDUS = re.compile(r"[\[\]{}#^~]")      # « 2016{#^@#]@~#@&&& » : restes de crochets jamais refermés
_PARENTHESE = re.compile(rf"(?<=\S)\s*\((?!{_AN}\))[^()]*\)")
_NUMERO_COLLE_EN_TETE = re.compile(r"^\s*\d{1,2}-?(?=[A-Z][a-z])")          # « 1The Hobbit », « 3-War for the Planet »
_NUMERO_DE_RANGEMENT = re.compile(r"^\s*0\d{1,3}[ .-]+(?=\D)")              # « 03 Avengers », « 0102.Excalibur », « 0075-Barry Lyndon »
# Nom de fichier qui ne dit rien du film : c'est alors le dossier qui le nomme.
_ILLISIBLE = re.compile(r"^(?:film|movie|video|sample|(?:vts|title|cd|part|disc|dvd)[ _]?\d+.*)?$", re.I)
MOT_COMMUN_MIN = 3          # lettres : en dessous, deux noms qui partagent un mot ne se ressemblent pas pour autant


def normaliser(titre: str) -> str:
    """Titre réduit à ses lettres et chiffres, sans accents ni majuscules, pour comparer deux écritures."""
    # « & » vaut « et » : TMDB écrit « Astérix & Obélix », les fichiers « Asterix et Obelix ».
    sans_accents = "".join(c for c in unicodedata.normalize("NFD", titre.replace("&", " et ")) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", sans_accents.casefold()).split())


@dataclass
class Identite:
    """Ce qu'on a compris d'un nom de fichier."""

    titre: str
    annee: int | None = None
    saison: int | None = None
    episode: int | None = None
    titre_episode: str = ""

    @property
    def est_un_episode(self) -> bool:
        return self.episode is not None


def _mots(texte: str) -> list[str]:
    """Découpe en mots. Points et tirets bas séparent, sauf dans « 5.1 », « H.264 », « DTS-HD »."""
    texte = _EDITIONS.sub(f" {_BORNE} ", _ETIQUETTE_COLLEE.sub(f" {_BORNE} ", texte.replace("@", " ")))
    texte = re.sub(r"\b([hH])\.(26[45])\b", r"\1\2", texte)                 # H.264 reste un seul mot
    texte = re.sub(rf"(?<=\d)\.(?={_AN}(?!\d))", " ", texte)                # « 2049.2017 », « 13.1995 », « 2.1987VFI »
    texte = re.sub(rf"(?<!\d)({_AN})-{_AN}(?!\d)", r"\1 ", texte)           # « 1982-2007 » : sortie, puis remontage
    texte = re.sub(r"(?<=\d{4})\.(?=\d{3,4}[pi]\b)", " ", texte)            # « 2019.1080p »
    texte = re.sub(rf"(?<!\d)({_AN})\.?(?=[257]\.[01](?!\d))", r"\1 ", texte)   # « 19995.1 », « 1983.5.1 » : son collé à l'année
    texte = re.sub(rf"(?<!\d)({_AN})(?=(?:480|576|720|1080|2160)[pi]?(?!\d))", r"\1 ", texte)   # « 19871080Light »
    texte = re.sub(rf"(?<!\d)({_AN})\.(?=\d[A-Za-z])", r"\1 ", texte)       # « 1996.4KR »
    texte = re.sub(r"\.(?!\d)|(?<!\d)\.|_", " ", texte)                     # tout point qui n'est pas entre deux chiffres
    texte = re.sub(r"\)(?=\w)", ") ", re.sub(r"(?<=\w)\(", " (", texte))     # « (1993)Light »
    texte = re.sub(rf"(?<=[A-Za-z])-(?={_AN}(?!\d))", " ", texte)           # « Munich-2006 »
    texte = re.sub(rf"(?<=[a-z])(?={_AN}(?!\d))", " ", texte)               # « Excalibur1981 »
    texte = re.sub(rf"(?<!\d)({_AN})-(?=[A-Za-z])", r"\1 ", texte)          # « 1992-EQUIPE »
    texte = re.sub(rf"(?<![\dA-Za-z])({_AN})(?=[A-Za-z])", r"\1 ", texte)   # « 1981L », « 2022WEB » : étiquette collée à l'année
    return texte.split()


def _est_parasite(mot: str) -> bool:
    if mot.strip("()-,") in _ETIQUETTES_MAJUSCULES:
        return True
    nu = mot.lower().strip("()-,")
    # « WEB-DL », « DDP5.1 », « H.264-EQUIPE » : on regarde le début du mot ; « True-DVDrip » : et sa fin.
    morceaux = re.split(r"[-.]", nu)
    return (nu in _PARASITES or morceaux[0] in _PARASITES or morceaux[-1] in _PARASITES
            or re.fullmatch(r"(?:dd|ddp|aac|dts|ac3)\+?\d\.\d", nu) is not None)


def _titre_propre(mots: list[str]) -> str:
    titre = " ".join(mots).strip(" -–.,")
    return re.sub(r"\s+", " ", titre.replace("(", " ").replace(")", " ")).strip(" -–")


def _coupe_ici(mots: list[str], rang: int) -> bool:
    """Vrai si le titre s'arrête à ce mot."""
    mot = mots[rang]
    nu = mot.lower().strip("()-,")
    suivant = mots[rang + 1] if rang + 1 < len(mots) else None
    if nu in _LANGUES_AMBIGUES or nu in _EDITIONS_AMBIGUES:
        if mot.isupper() and len(mots) > 1:
            return True
        if rang == 0:
            return False                        # « French Connection II », « Light of My Life »
        if suivant is not None and _est_parasite(suivant):
            return True
        return nu in _EDITIONS_AMBIGUES and (suivant is None or _est_une_annee(suivant))
    if mot.strip("()-,") == "DC" and rang == 0:
        return False
    # « Love Story -Kriss », « 1996 -Plop- » : un mot précédé d'un tiret, en fin de nom, est une signature d'équipe.
    if rang > 0 and len(mot) > 2 and mot.startswith("-") and not _est_une_annee(mot) and all(m.strip("-") == "" for m in mots[rang + 1:]):
        return True
    return _est_parasite(mot)


def _couper_aux_parasites(mots: list[str]) -> list[str]:
    for rang in range(len(mots)):
        if _coupe_ici(mots, rang):
            return mots[:rang]
    return mots


def _est_une_annee(mot: str) -> bool:
    return (m := _ANNEE.fullmatch(mot.strip(_AUTOUR_ANNEE))) is not None and ANNEE_MIN <= int(m.group(1)) <= ANNEE_MAX


def _separer_annee(mots: list[str]) -> tuple[list[str], int | None]:
    """Retire l'année de sortie. Un nombre en tête de titre (« 1917 », « 2001 ») reste dans le titre."""
    candidats = [rang for rang, mot in enumerate(mots) if _est_une_annee(mot)]
    # « (1988) Mon voisin Totoro » : entre parenthèses en tête, c'est bien l'année, pas un titre comme « 1917 ».
    if 0 in candidats and len(mots) > 1 and mots[0].startswith("(") and mots[0].endswith(")"):
        return mots[1:], int(mots[0].strip(_AUTOUR_ANNEE))
    candidats = [rang for rang in candidats if rang > 0]
    if not candidats:
        return mots, None
    # « Blade Runner 2049 2017 » : de deux années qui se suivent, la seconde est la sortie. « Jumeaux 1988 JuJu 2015 » :
    # séparées par un mot, la première est la sortie et la suite n'est plus le titre.
    rang = candidats[0]
    while rang + 1 in candidats:
        rang += 1
    if mots[rang - 1] in ("-", "–") and candidats[-1] != rang:
        rang = candidats[-1]
    # « James Bond 007 - 1964 - Goldfinger » : l'année entre deux tirets sépare la collection du film.
    suite = [mot for mot in mots[rang + 2:] if mot.strip("-–")]
    if mots[rang - 1] in ("-", "–") and mots[rang + 1:rang + 2] in (["-"], ["–"]) and suite:
        return suite, int(mots[rang])
    return mots[:rang], int(mots[rang].strip(_AUTOUR_ANNEE))


def _titre_et_annee(texte: str) -> tuple[str, int | None, bool]:
    """Titre et année d'un bout de nom, et s'il portait des étiquettes (« 1080p », « MULTi »…)."""
    mots = _mots(texte)
    gardes = _couper_aux_parasites(mots)
    mots_titre, annee = _separer_annee(gardes)
    if annee is None:
        # « Le Grand Bleu VL 1988 » : l'année vient parfois après la première étiquette.
        annee = next((int(mot.strip(_AUTOUR_ANNEE)) for mot in mots[len(gardes):] if _est_une_annee(mot)), None)
    return _titre_propre(mots_titre), annee, len(gardes) < len(mots)


def _nettoyer(nom: str) -> str:
    """Retire ce qui entoure le titre : crochets, empreinte, numéro de collection ou de rangement, parenthèses bavardes."""
    texte = _ENREGISTREMENT_TELE.sub("", _ENTRE_CROCHETS.sub(" ", nom))
    texte = _PARTIE.sub(" ", _SIGNES_PERDUS.sub(" ", texte)).replace("_", " ")
    if " " not in texte.strip():
        texte = texte.replace("+", " ")         # « Quant+Harry+Rencontre+Sally » : des « + » à la place des espaces
    texte = _NUMERO_DE_COLLECTION.sub("", _EMPREINTE.sub("", texte))
    texte = _NUMERO_DE_RANGEMENT.sub("", _NUMERO_COLLE_EN_TETE.sub("", texte))
    return _PARENTHESE.sub(" ", texte)


# --- Briques offertes à episodes.py, qui lit les épisodes numérotés sans saison ---

def sans_marques(nom: str) -> str:
    """Le nom sans ses crochets (« [EngSub] ») ni ses « _ » ; les numéros en tête restent, au contraire de _nettoyer."""
    return _SIGNES_PERDUS.sub(" ", _ENTRE_CROCHETS.sub(" ", nom)).replace("_", " ")


def titre_et_annee(texte: str) -> tuple[str, int | None]:
    return _titre_et_annee(_nettoyer(texte))[:2]


def est_un_dossier_de_saison(nom: str) -> int | None:
    """Le numéro d'un dossier « Saison 2 » ou « S02 », None pour tout autre dossier."""
    return int(m.group(1)) if (m := _DOSSIER_SAISON.match(nom.strip())) else None


def saison_en_fin(nom: str) -> int | None:
    """La saison qui finit un nom (« Code Quantum Saison 02 »), ou None."""
    return int(m.group(1)) if (m := _SAISON_EN_FIN.search(nom.strip())) else None


def _mots_communs(titre: str, autre: str) -> bool:
    def mots(texte: str) -> set[str]:
        return {mot for mot in re.findall(r"\w+", texte.lower()) if len(mot) >= MOT_COMMUN_MIN}
    return bool(mots(titre) & mots(autre))


def analyser(nom_fichier: str, dossiers: tuple[str, ...] = ()) -> Identite:
    """Comprend un nom de fichier (sans extension).

    dossiers : noms des dossiers parents, du plus proche au plus lointain. Ils servent
    quand le fichier ne dit pas tout (« S01E02.mkv » dans « Ma série/Saison 1 », ou un
    film mal nommé dans un dossier qui porte son titre).
    """
    texte = _nettoyer(nom_fichier)
    saison_dossier = next((int(m.group(1)) for d in dossiers[:1]
                           if (m := _DOSSIER_SAISON.match(d.strip()) or _SAISON_EN_FIN.search(d.strip()))), None)
    # Le dossier qui nomme la série : le premier qui n'est pas un dossier « Saison N ». S'il finit lui-même par
    # la saison (« Code Quantum Saison 02 »), on ne garde que le nom : chaque saison ferait sinon une série à part.
    dossier_titre = sans_saison(next((d for d in dossiers if not _DOSSIER_SAISON.match(d.strip())), ""))

    saison = episode = None
    avant, apres = texte, ""
    for motif in _SERIE:
        if m := motif.search(texte):
            saison, episode = int(m.group(1)), int(m.group(2))
            avant, apres = texte[:m.start()], texte[m.end():]
            break
    else:
        # « Episode 12 » sans saison : seulement si le dossier parle d'une saison, pour ne pas
        # prendre « E.T. » ou un titre contenant « ep » pour un épisode.
        if saison_dossier is not None and (m := _EPISODE_SEUL.search(texte)):
            saison, episode = saison_dossier, int(m.group(1))
            avant, apres = texte[:m.start()], texte[m.end():]

    titre, annee, _ = _titre_et_annee(avant)
    titre_dossier, annee_dossier, dossier_etiquete = _titre_et_annee(_nettoyer(dossier_titre))

    if episode is None:
        if _ILLISIBLE.match(titre) and titre_dossier:
            return Identite(titre_dossier, annee_dossier)
        # Dossier de diffusion (« Le.Film.2023.FRENCH.720p-EQUIPE ») autour d'un fichier au nom sans rapport : le dossier dit vrai.
        # On exige l'année et une étiquette : « Films 2023 » ou « Action » ne nomment pas le film qu'ils rangent.
        if annee is None and dossier_etiquete and annee_dossier and titre_dossier and not _mots_communs(titre, titre_dossier):
            return Identite(titre_dossier, annee_dossier)
        if annee is None and titre_dossier.lower() == titre.lower():
            annee = annee_dossier
        return Identite(titre or nom_fichier, annee)

    if not titre:
        # Le fichier ne porte que « S01E02 » : la série est nommée par son dossier.
        titre, annee = titre_dossier, annee or annee_dossier
        # « Man.Vs.Wild.S06.FRENCH » : ce « S06 » est la saison du fichier. Laissé dans le nom, chaque saison ferait une série à part.
        if (m := _SAISON_ABREGEE_EN_FIN.search(titre)) and int(m.group(1)) == saison:
            titre = titre[:m.start()]
    titre_episode = _titre_et_annee(_EPISODE_REPETE.sub("", apres))[0]
    return Identite(titre or nom_fichier, annee, saison, episode, titre_episode)


# --- Une même série écrite de deux façons ---

# Mots qui ne distinguent pas une série d'une autre : « La caverne de la rose d or » et « La Caverne La Rose D or » sont la même.
MOTS_VIDES = frozenset({"de", "du", "des", "la", "le", "les", "l", "d", "un", "une", "et", "the", "of", "a", "an", "and"})


def cle_de_serie(nom: str) -> frozenset[str]:
    """Les mots qui comptent dans un nom de série, sans casse ni accents ni mots vides."""
    sans_accents = unicodedata.normalize("NFD", nom.lower()).encode("ascii", "ignore").decode()
    return frozenset(re.findall(r"[a-z0-9]+", sans_accents)) - MOTS_VIDES


@lru_cache(maxsize=4096)
def _cle_sans_saison(serie: str) -> frozenset[str]:
    """cle_de_serie(sans_saison(serie)), gardée en mémoire : une série compte des dizaines d'épisodes du même nom."""
    return cle_de_serie(sans_saison(serie))


# « Andromeda (2000) {tmdb-2985} », « [tvdbid=79168] » : la convention de Plex, de Jellyfin et des outils de rangement.
_IDENTIFIANT = re.compile(r"[\[{](tmdb|tvdb|imdb)(?:id)?[-=](?:tt)?(\d+)[\]}]", re.I)

# « X-files.1993.S01.x265 », « Man.Vs.Wild.S01.FRENCH.DVDRiP » : la saison au milieu des étiquettes. Trop large pour nommer une
# série (« Apollo S13 »), suffisant pour savoir qu'il faut regarder le dossier du dessus.
_SAISON_DANS_LE_NOM = re.compile(rf"(?<![^\W_])(?:{MOT_SAISON}|s)[ ._-]*\d{{1,2}}(?![^\W_])", re.I)


@lru_cache(maxsize=4096)
def _serie_du_dossier(dossier: str) -> tuple[str, str, int] | None:
    chemin = PureWindowsPath(dossier)
    if not _IDENTIFIANT.search(chemin.name):
        # Un cran plus haut seulement au-dessus d'une saison : un autre sous-dossier peut ranger une série dérivée.
        if not _SAISON_DANS_LE_NOM.search(chemin.name):
            return None
        chemin = chemin.parent
    m = _IDENTIFIANT.search(chemin.name)
    titre = titre_et_annee(chemin.name)[0] if m else ""
    return (str(chemin).lower(), titre, int(m.group(2)) if m.group(1).lower() == "tmdb" else 0) if titre else None


def serie_du_dossier(chemin: str) -> tuple[str, str, int] | None:
    """La série que nomme le dossier d'un épisode, s'il porte un identifiant : (dossier, titre, identifiant TMDB ou 0).

    Ce dossier a été identifié, par l'utilisateur ou par un outil : il est plus sûr que le nom du fichier, qui n'est
    parfois qu'un sigle d'équipe (« bong.a_s01e01 » dans « Andromeda (2000) {tmdb-2985} »).
    """
    return _serie_du_dossier(dossier_de(chemin))      # gardé en mémoire par dossier : passage refait à chaque lancement


def series_a_reunir(episodes: list[tuple[str, str]], fiches: frozenset[tuple[str, int]] = frozenset()) -> dict[str, str]:
    """Pour des épisodes (chemin, série), dit lesquels doivent changer de nom de série : chemin -> nom retenu.

    Deux noms sont réunis s'ils ont les mêmes mots qui comptent ET si leurs fichiers ont le même dossier
    deux crans au-dessus (le dossier de la série, par-dessus ceux des saisons) : la ressemblance des noms
    seule ne suffit pas. Le nom retenu est celui que portent le plus d'épisodes.

    Un nom qui finit par sa saison (« Code Quantum Saison 02 », rangé ainsi par une version qui prenait le
    dossier de saison pour le nom de la série) la perd : les saisons se retrouvent sous un seul nom.

    Sous un dossier identifié (voir serie_du_dossier), tout est une seule série, même sans un mot en commun.
    fiches : les couples (série, identifiant TMDB) déjà reconnus ; l'identifiant 0 dit que l'utilisateur a tranché
    lui-même pour ce nom. Un nom reconnu est gardé (« La quatrième dimension » dans « The Twilight Zone (1959) »),
    sinon celui du dossier s'impose.
    """
    changements = {}
    identifies: dict[tuple[str, str, int], dict[str, list[str]]] = {}
    groupes: dict[tuple[frozenset[str], str], dict[str, list[str]]] = {}
    for chemin, serie in episodes:
        if dossier := serie_du_dossier(chemin):
            identifies.setdefault(dossier, {}).setdefault(serie, []).append(chemin)
            continue
        cle = _cle_sans_saison(serie)
        if cle:
            # Découpe de chaîne plutôt que Path(chemin).parent.parent : ce passage a lieu à chaque lancement, et
            # pathlib en faisait l'essentiel (audit de rapidité 0.65, I5). Les deux barres sont lues comme Windows
            # les lit ; sur Mac et Linux la clé change d'écriture mais regroupe les mêmes dossiers.
            groupes.setdefault((cle, dossier_de(dossier_de(chemin)).lower()), {}).setdefault(serie, []).append(chemin)
    for (_dossier, titre, identifiant), noms in identifies.items():
        reconnus = [nom for nom in noms if (nom, 0) in fiches or (identifiant and (nom, identifiant) in fiches)]
        retenu = min(reconnus, key=lambda nom: (-len(noms[nom]), nom)) if reconnus else titre
        for nom, chemins in noms.items():
            if nom != retenu:
                changements.update(dict.fromkeys(chemins, retenu))
    for noms in groupes.values():
        # Un nom sans saison passe devant, même porté par moins d'épisodes. À égalité, le premier par ordre
        # alphabétique : le choix ne dépend pas de l'ordre de lecture des dossiers.
        retenu = sans_saison(min(noms, key=lambda nom: (sans_saison(nom) != nom, -len(noms[nom]), nom)))
        for nom, chemins in noms.items():
            if nom != retenu:
                changements.update(dict.fromkeys(chemins, retenu))
    return changements


# --- Versions d'un même film : ce que le nom du fichier dit de son montage et de sa définition ---

REALISATEUR, FINAL, ULTIME, LONGUE, COURTE = "realisateur", "final", "ultime", "longue", "courte"
CINEMA, INTEGRALE, RESTAUREE, ORIGINE, NON_CENSUREE = "cinema", "integrale", "restauree", "origine", "non_censuree"

# (motif, montage ; voir _nom_du_montage). « DC » ne compte qu'en majuscules et après un séparateur : en tête, c'est un titre (« DC Showcase »).
# Les mots anglais seuls (« extended », « theatrical »...) ne comptent qu'après un séparateur, pour la même raison.
_MONTAGES = tuple((re.compile(motif, drapeaux), montage) for motif, drapeaux, montage in (
    (r"director[ ._']*s?[ ._]*cut", re.I, REALISATEUR),
    (r"(?<=[ ._(\[-])DC(?![A-Za-z\d])", 0, REALISATEUR),
    (r"final[ ._]cut", re.I, FINAL),
    (r"ultimate[ ._](?:cut|edition)", re.I, ULTIME),
    (r"version[ ._]longue|(?<=[ ._(\[-])extended(?![A-Za-z])", re.I, LONGUE),
    (r"version[ ._]courte", re.I, COURTE),
    (r"version[ ._]cin[ée]ma|(?<=[ ._(\[-])theatrical(?![A-Za-z])", re.I, CINEMA),
    (r"version[ ._]int[ée]grale", re.I, INTEGRALE),
    (r"version[ ._]restaur[ée]e|(?<=[ ._(\[-])remaster(?:ed|is[ée]e?)?(?![A-Za-z])", re.I, RESTAUREE),
    (r"original[ ._]version", re.I, ORIGINE),
    (r"(?<=[ ._(\[-])unrated(?![A-Za-z])", re.I, NON_CENSUREE),
))
# (motif, nom affiché, hauteur en lignes) de la plus fine à la plus grossière : la première trouvée l'emporte.
_DEFINITIONS = tuple((re.compile(rf"(?<![A-Za-z\d])(?:{motif})(?![A-Za-z\d])", re.I), nom, hauteur) for motif, nom, hauteur in (
    (r"2160[pi]?|4k|uhd", "4K", 2160),
    (r"1080[pi]", "1080p", 1080),
    (r"720p", "720p", 720),
    (r"576[pi]|480[pi]|dvdrip", "SD", 576),
))
# « CD1 », « Disc 2 » : comme « Partie 1 », le film est en plusieurs fichiers, ce ne sont pas des versions.
_DISQUE = re.compile(r"(?<![A-Za-z\d])(?:cd|dis[ck]|dvd)[ ._-]?\d(?!\d)", re.I)


def _nom_du_montage(montage: str) -> str:
    return {REALISATEUR: tr("noms", "Director's Cut"), FINAL: tr("noms", "Final Cut"), ULTIME: tr("noms", "Ultimate Cut"),
            LONGUE: tr("noms", "Version longue"), COURTE: tr("noms", "Version courte"), CINEMA: tr("noms", "Version cinéma"),
            INTEGRALE: tr("noms", "Version intégrale"), RESTAUREE: tr("noms", "Version restaurée"), ORIGINE: tr("noms", "Version d'origine"),
            NON_CENSUREE: tr("noms", "Version non censurée")}[montage]


def edition_de(nom_fichier: str) -> str:
    """Le montage annoncé par le nom du fichier (« Director's Cut », « Version longue »), ou "" s'il n'en dit rien."""
    for motif, montage in _MONTAGES:
        if motif.search(nom_fichier):
            return _nom_du_montage(montage)
    return ""


def definition_de(nom_fichier: str) -> tuple[str, int]:
    """La définition annoncée par le nom du fichier : (« 4K », 2160), ou ("", 0) s'il n'en dit rien."""
    for motif, nom, hauteur in _DEFINITIONS:
        if motif.search(nom_fichier):
            return nom, hauteur
    return "", 0


def est_une_partie(nom_fichier: str) -> bool:
    """Vrai pour un morceau de film (« Partie 1 », « CD2 ») : deux parties ne sont pas deux versions."""
    return bool(_PARTIE.search(nom_fichier) or _DISQUE.search(nom_fichier))
