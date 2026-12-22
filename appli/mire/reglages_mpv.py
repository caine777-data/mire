"""
Traduction des réglages de Mire en options de mpv.

Fonctions pures (des dictionnaires en entrée, des dictionnaires ou du texte en
sortie) : on peut les vérifier sans lecteur ni fichier. Le lecteur se contente
d'écrire l'ombrage rendu et de poser les options.

Le regard d'image (contraste, couleur, grain…) est appliqué par un ombrage et
non par les options d'image de mpv : c'est ce qui permet de ne l'appliquer
qu'à la moitié gauche pendant la comparaison avec l'image d'origine.
"""

# Un « regard » est un ensemble de corrections d'image nommé, plus parlant que cinq curseurs.
# Unités des curseurs « Affiner » : -100 à 100 (contraste, couleur, luminosité), 0 à 100 (netteté, grain).
REGARDS = {
    "naturelle": {},
    "cinema": {"contraste": 6, "couleur": -6, "luminosite": -2, "grain": 55},
    "vive": {"contraste": 6, "couleur": 18},
    # Vieux film (caméscope, VHS, DVD) : aplats lissés, un peu de netteté.
    "vieux": {"deband": True, "nettete": 40, "couleur": 6},
    "animation": {"deband": True, "contraste": 4, "couleur": 10},
}
CURSEURS = ("luminosite", "contraste", "couleur", "nettete", "grain")
FORMATS = {
    "original": {"panscan": 0.0, "keepaspect": "yes"},
    "remplir": {"panscan": 1.0, "keepaspect": "yes"},   # rogne pour couvrir l'écran
    "etirer": {"panscan": 0.0, "keepaspect": "no"},      # déforme pour couvrir l'écran
}
# Filtres audio de ffmpeg, enchaînés dans cet ordre.
FILTRES_DIALOGUES = {
    "normal": [],
    "voix": ["equalizer=f=2200:width_type=o:width=2:g=5"],
    # Mode nuit : rapproche les passages faibles et forts.
    "nuit": ["dynaudnorm=f=250:g=15:p=0.7"],
    # Soirée : les deux à la fois, voix relevées puis écarts resserrés. Posé par le bouton « Soirée », pas par le volet.
    "soiree": ["equalizer=f=2200:width_type=o:width=2:g=5", "dynaudnorm=f=250:g=15:p=0.7"],
}
MODES_QUI_EGALISENT = ("nuit", "soiree")    # ils resserrent déjà le volume : inutile d'empiler « volume égal » par-dessus
FILTRES_EGALISEUR = {
    "neutre": [],
    "graves": ["bass=g=6"],
    "voix": ["equalizer=f=2500:width_type=o:width=2:g=4"],
    "classique": ["bass=g=2", "treble=g=3"],
}
# Égalisation douce (fenêtre longue, gain plafonné). « loudnorm » a été écarté : il retient trois secondes
# de son avant de répondre, ce qui fige la lecture à chaque saut (constaté sur le banc).
FILTRE_VOLUME_EGAL = "dynaudnorm=f=500:g=31:p=0.85:m=5"
TAILLES_SOUS_TITRES = {"petite": 40, "moyenne": 55, "grande": 70, "tres_grande": 88}
STYLES_SOUS_TITRES = {
    "blanc": {"sub-color": "#FFFFFF", "sub-border-size": 3, "sub-back-color": "#00000000"},
    "jaune": {"sub-color": "#E4CF1C", "sub-border-size": 3, "sub-back-color": "#00000000"},
    "bandeau": {"sub-color": "#FFFFFF", "sub-border-size": 0, "sub-back-color": "#D0000000"},
}
LANGUES = {"fr": "fr,fre,fra,french", "en": "en,eng,english", "fichier": ""}

_OMBRAGE = """//!HOOK OUTPUT
//!BIND HOOKED
//!DESC Mire : regard d'image

// Écrit par Mire (reglages_mpv.py) : ne pas modifier, le fichier est refait à chaque réglage.
// Appliqué après la mise à l'échelle, pour que le grain garde la même finesse à toute définition.
vec4 hook() {{
    vec4 couleur = HOOKED_tex(HOOKED_pos);
{moitie}    couleur.rgb = (couleur.rgb - 0.5) * {contraste:.4f} + 0.5 + {luminosite:.4f};
    float gris = dot(couleur.rgb, vec3(0.2126, 0.7152, 0.0722));
    couleur.rgb = mix(vec3(gris), couleur.rgb, {saturation:.4f});
    float bruit = fract(sin(dot(HOOKED_pos + vec2(random, random * 0.37), vec2(12.9898, 78.233))) * 43758.5453);
    couleur.rgb += (bruit - 0.5) * {grain:.4f};
    return couleur;
}}
"""
# Comparaison : un filet blanc au milieu, la moitié droite laissée telle que dans le fichier.
_MOITIE = """    if (abs(HOOKED_pos.x - 0.5) < HOOKED_pt.x) return vec4(0.965, 0.965, 0.941, 1.0);
    if (HOOKED_pos.x > 0.5) return couleur;
"""


def regard_effectif(reglages: dict) -> dict:
    """Additionne le regard choisi et les curseurs « Affiner »."""
    regard = REGARDS.get(reglages.get("image"), {})
    affiner = reglages.get("affiner") or {}
    effectif = {nom: regard.get(nom, 0) + affiner.get(nom, 0) for nom in CURSEURS}
    effectif["deband"] = bool(regard.get("deband"))
    return effectif


def a_besoin_d_ombrage(regard: dict) -> bool:
    return any(regard[nom] for nom in ("luminosite", "contraste", "couleur", "grain"))


def texte_ombrage(regard: dict, moitie: bool = False) -> str:
    """Texte de l'ombrage mpv qui applique ce regard, à toute l'image ou à sa moitié gauche."""
    return _OMBRAGE.format(
        moitie=_MOITIE if moitie else "",
        contraste=1 + regard["contraste"] / 100,
        luminosite=regard["luminosite"] / 200,
        saturation=max(0.0, 1 + regard["couleur"] / 100),
        grain=max(0, regard["grain"]) / 1000,
    )


def couper_ytdl(lecteur) -> None:
    """Interdit à mpv de passer une adresse à youtube-dl : Mire ne lit que des fichiers et des flux directs.

    L'option n'existe que dans une libmpv compilée avec les scripts Lua (c'est un script qui appelle
    youtube-dl). La compilation LGPL de Mire n'en a pas : il n'y a alors rien à couper.
    """
    try:
        lecteur["ytdl"] = False
    except AttributeError:
        pass


def options_mpv(reglages: dict, ombrage: str = "", en_direct: bool = False) -> dict:
    """Rend les options mpv à poser pour ces réglages. ombrage : chemin du fichier d'ombrage, ou vide. en_direct : une radio."""
    regard = regard_effectif(reglages)
    options = {
        "glsl-shaders": ombrage,
        # Netteté et lissage des aplats restent des options de mpv : ils valent pour toute l'image, comparaison comprise.
        "sharpen": min(1.0, max(0, regard["nettete"]) / 100),
        "deband": "yes" if regard["deband"] else "no",
        "hwdec": "no" if reglages.get("decodage") == "processeur" else "auto-safe",
        "deinterlace": "auto" if reglages.get("desentrelacer") == "seule" else "no",
        "alang": LANGUES.get(reglages.get("langue_son"), ""),
        "slang": LANGUES.get(reglages.get("st_langue"), ""),
        "sub-font-size": TAILLES_SOUS_TITRES.get(reglages.get("st_taille"), TAILLES_SOUS_TITRES["moyenne"]),
        # Dans la bande noire : mpv place les sous-titres sous l'image quand il y a de la place.
        "sub-use-margins": "yes" if reglages.get("st_position") == "bande" else "no",
        "audio-delay": reglages.get("decalage_son_ms", 0) / 1000,
        "sub-delay": reglages.get("decalage_st_ms", 0) / 1000,
    }
    options.update(FORMATS.get(reglages.get("format"), FORMATS["original"]))
    options.update(STYLES_SOUS_TITRES.get(reglages.get("st_style"), STYLES_SOUS_TITRES["blanc"]))

    filtres = FILTRES_DIALOGUES.get(reglages.get("dialogues"), []) + FILTRES_EGALISEUR.get(reglages.get("egaliseur"), [])
    # Le mode nuit égalise déjà le volume : inutile d'empiler deux traitements.
    # Jamais sur une radio : ce filtre écoute près de huit secondes d'avance avant de rendre le son. Un fichier les donne
    # aussitôt, un direct les fait attendre : Fun Radio et NRJ restaient muettes 12 s (mesuré le 2026-12-22, 1 s sans lui).
    # Une station tient déjà son volume égal à l'antenne. Le mode nuit reste : il n'écoute que deux secondes d'avance.
    if reglages.get("volume_egal") and not en_direct and reglages.get("dialogues") not in MODES_QUI_EGALISENT:
        filtres = filtres + [FILTRE_VOLUME_EGAL]
    options["af"] = "lavfi=[" + ",".join(filtres) + "]" if filtres else ""
    return options
