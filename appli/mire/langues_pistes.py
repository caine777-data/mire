"""
Les langues du son et des sous-titres : comment les fichiers les notent, comment on les dit, et ce que les réglages en font.

Les réglages « langue_son » et « st_langue » valent « mire » (celle de l'interface), une langue de Mire, ou, pour le son,
« fichier » (la piste que le fichier donne d'office).
"""

from mire import langue
from mire.langue import tr

DU_FICHIER = "fichier"
# Codes rencontrés dans les fichiers (ISO 639-1 et 639-2), ramenés à celui que nom() sait dire.
CODES = {
    "fr": "fr", "fre": "fr", "fra": "fr", "en": "en", "eng": "en", "de": "de", "ger": "de", "deu": "de", "es": "es", "spa": "es",
    "it": "it", "ita": "it", "pt": "pt", "por": "pt", "ja": "ja", "jpn": "ja", "nl": "nl", "dut": "nl", "nld": "nl",
    "ru": "ru", "rus": "ru", "zh": "zh", "chi": "zh", "zho": "zh", "ko": "ko", "kor": "ko", "ar": "ar", "ara": "ar",
}
# Ce que mpv cherche parmi les pistes, dans l'ordre (options « alang » et « slang »).
POUR_MPV = {"fr": "fr,fre,fra,french", "en": "en,eng,english", "de": "de,ger,deu,german", "es": "es,spa,spanish", DU_FICHIER: ""}


def nom(code: str) -> str:
    """Le nom d'une langue de CODES, comme on le dit dans une phrase."""
    return {"fr": tr("lecteur", "français"), "en": tr("lecteur", "anglais"), "de": tr("lecteur", "allemand"), "es": tr("lecteur", "espagnol"),
            "it": tr("lecteur", "italien"), "pt": tr("lecteur", "portugais"), "ja": tr("lecteur", "japonais"), "nl": tr("lecteur", "néerlandais"),
            "ru": tr("lecteur", "russe"), "zh": tr("lecteur", "chinois"), "ko": tr("lecteur", "coréen"), "ar": tr("lecteur", "arabe")}[CODES[code]]


def pour_mpv(reglage: object) -> str:
    """Les codes à donner à mpv pour ce réglage ; vide : la piste que le fichier donne d'office."""
    return POUR_MPV.get(langue.resolue(reglage), "")


def du_spectateur(reglage_du_son: object) -> str:
    """La langue qui se passe de sous-titres : celle voulue pour le son ou, s'il est laissé au fichier, celle de l'interface."""
    voulue = langue.resolue(reglage_du_son)
    return voulue if voulue in langue.LANGUES else langue.courante()


def est_en(piste: str, code: str) -> bool:
    """Vrai si la langue qu'annonce une piste (« fre », « fr-CA », « french ») est celle-ci."""
    lue = piste.lower().replace("_", "-").split("-")[0]
    return lue in POUR_MPV.get(code, code).split(",")
