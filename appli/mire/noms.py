"""
Analyse des noms de fichiers : retrouver le titre, l'année, la saison et l'épisode.

Les fichiers portent souvent bien plus que leur titre (« 1080p », « x265 »,
« MULTi », nom d'équipe…). C'est la première cause d'erreur des médiathèques :
un mauvais titre donne une mauvaise jaquette. Ce module ne fait que du texte,
sans réseau ni disque, pour pouvoir être testé sur une longue liste de cas
(essais/test_noms.py).
"""

import re
from dataclasses import dataclass
from datetime import date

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
    "french", "truefrench", "vff", "vfq", "vfi", "vf", "vf2", "vostfr", "vost", "vo", "multi", "subfrench",
    "english", "eng", "fra", "fre", "dual", "dubbed", "subbed",
    # éditions et étiquettes de diffusion
    "extended", "unrated", "remastered", "proper", "repack", "internal", "limited", "imax", "uncut", "complete",
    "integrale", "intégrale", "hdlite", "tvriphd", "multilangues",
}
# Langues en deux lettres : des étiquettes seulement en majuscules (« en » est aussi un mot de titre).
_ETIQUETTES_MAJUSCULES = {"FR", "EN", "VL"}
_AUTOUR_ANNEE = "()-–"      # « (1994) », « -1971 »
_SERIE = [
    re.compile(r"\bs(\d{1,2})[ .x_-]*e(\d{1,3})\b", re.I),                 # S01E02, s1 e2
    re.compile(r"\b(\d{1,2})x(\d{2,3})\b"),                                 # 1x02
    re.compile(r"\bsaison[ ._-]*(\d{1,2})[ ._-]*[ée]pisode[ ._-]*(\d{1,3})\b", re.I),
    re.compile(r"\bseason[ ._-]*(\d{1,2})[ ._-]*episode[ ._-]*(\d{1,3})\b", re.I),
]
_EPISODE_SEUL = re.compile(r"\b(?:[ée]pisode|episode|ep|e)[ ._-]*(\d{1,3})\b", re.I)
_DOSSIER_SAISON = re.compile(r"^(?:saison|season|s)[ ._-]*(\d{1,2})$", re.I)
_ENTRE_CROCHETS = re.compile(r"\[[^\]]*\]|\{[^}]*\}")
_ANNEE = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")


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
    texte = re.sub(r"\b([hH])\.(26[45])\b", r"\1\2", texte)                 # H.264 reste un seul mot
    texte = re.sub(r"(?<=\d)\.(?=(?:19|20)\d{2}\b)", " ", texte)            # « 2049.2017 », « 13.1995 »
    texte = re.sub(r"(?<=\d{4})\.(?=\d{3,4}[pi]\b)", " ", texte)            # « 2019.1080p »
    texte = re.sub(r"(?<!\d)((?:19|20)\d{2})\.?(?=[257]\.[01](?!\d))", r"\1 ", texte)   # « 19995.1 », « 1983.5.1 » : son collé à l'année
    texte = re.sub(r"\.(?!\d)|(?<!\d)\.|_", " ", texte)                     # tout point qui n'est pas entre deux chiffres
    texte = re.sub(r"\)(?=\w)", ") ", re.sub(r"(?<=\w)\(", " (", texte))     # « (1993)Light », « 1997()Light »
    texte = re.sub(r"(?<!\d)((?:19|20)\d{2})-(?=[A-Za-z])", r"\1 ", texte)  # « 1992-EQUIPE »
    texte = re.sub(r"(?<![\dA-Za-z])((?:19|20)\d{2})(?=[A-Za-z])", r"\1 ", texte)   # « 1981L », « 2022WEB » : étiquette collée à l'année
    return texte.split()


def _est_parasite(mot: str) -> bool:
    if mot.strip("()-,") in _ETIQUETTES_MAJUSCULES:
        return True
    nu = mot.lower().strip("()-,")
    # « WEB-DL », « DDP5.1 », « H.264-EQUIPE » : on regarde aussi le début du mot.
    return nu in _PARASITES or re.split(r"[-.]", nu)[0] in _PARASITES or re.fullmatch(r"(?:dd|ddp|aac|dts|ac3)\+?\d\.\d", nu) is not None


def _titre_propre(mots: list[str]) -> str:
    titre = " ".join(mots).strip(" -–.,")
    return re.sub(r"\s+", " ", titre.replace("(", " ").replace(")", " ")).strip(" -–")


def _couper_aux_parasites(mots: list[str]) -> list[str]:
    for rang, mot in enumerate(mots):
        if _est_parasite(mot):
            return mots[:rang]
    return mots


def _separer_annee(mots: list[str]) -> tuple[list[str], int | None]:
    """Retire l'année de sortie. Un nombre en tête de titre (« 1917 », « 2001 ») reste dans le titre."""
    candidats = [
        rang for rang, mot in enumerate(mots)
        if (m := _ANNEE.fullmatch(mot.strip(_AUTOUR_ANNEE))) and ANNEE_MIN <= int(m.group(1)) <= ANNEE_MAX
    ]
    # « (1988) Mon voisin Totoro » : entre parenthèses en tête, c'est bien l'année, pas un titre comme « 1917 ».
    if 0 in candidats and len(mots) > 1 and mots[0].startswith("(") and mots[0].endswith(")"):
        return mots[1:], int(mots[0].strip(_AUTOUR_ANNEE))
    candidats = [rang for rang in candidats if rang > 0]
    if not candidats:
        return mots, None
    rang = candidats[-1]
    return mots[:rang], int(mots[rang].strip(_AUTOUR_ANNEE))


def analyser(nom_fichier: str, dossiers: tuple[str, ...] = ()) -> Identite:
    """Comprend un nom de fichier (sans extension).

    dossiers : noms des dossiers parents, du plus proche au plus lointain. Ils servent
    quand le fichier ne dit pas tout (« S01E02.mkv » dans « Ma série/Saison 1 »).
    """
    texte = _ENTRE_CROCHETS.sub(" ", nom_fichier)
    saison_dossier = next((int(m.group(1)) for d in dossiers[:1] if (m := _DOSSIER_SAISON.match(d.strip()))), None)
    # Le dossier qui nomme la série : le premier qui n'est pas un dossier « Saison N ».
    dossier_titre = next((d for d in dossiers if not _DOSSIER_SAISON.match(d.strip())), "")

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

    mots_titre, annee = _separer_annee(_couper_aux_parasites(_mots(avant)))
    titre = _titre_propre(mots_titre)

    if episode is None:
        return Identite(titre or _titre_propre(_couper_aux_parasites(_mots(dossier_titre))) or nom_fichier, annee)

    if not titre:
        # Le fichier ne porte que « S01E02 » : la série est nommée par son dossier.
        mots_dossier, annee_dossier = _separer_annee(_couper_aux_parasites(_mots(_ENTRE_CROCHETS.sub(" ", dossier_titre))))
        titre, annee = _titre_propre(mots_dossier), annee or annee_dossier
    titre_episode = _titre_propre(_separer_annee(_couper_aux_parasites(_mots(apres)))[0])
    return Identite(titre or nom_fichier, annee, saison, episode, titre_episode)
