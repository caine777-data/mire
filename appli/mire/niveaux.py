"""
Niveau du son par bande, en direct : de quoi faire battre les sept barres de mire pendant une radio.

mpv ne sait donner que des mesures portées par le son qu'il joue. Le filtre fabriqué ici accole donc
au son écouté (stéréo) sept canaux, un par bande de fréquences, fait mesurer le tout par « astats »,
puis ne garde que les deux premiers canaux : le son sort inchangé, les mesures restent attachées aux
trames et mpv les publie dans la propriété « af-metadata/niveaux ».

Logique pure (aucune dépendance) : le lecteur pose le filtre et transmet les mesures, voir lecteur.py.
Prouvé par essai le 2026-12-13 avec la libmpv LGPL (mpv 0.42, FFmpeg 9.0).
"""

ETIQUETTE = "niveaux"

# Sept bandes, des graves aux aigus : une par barre de mire, de gauche à droite.
BANDES_HZ = ((40, 120), (120, 250), (250, 500), (500, 1000), (1000, 2500), (2500, 6000), (6000, 14000))

# Le son écouté occupe les deux premiers canaux : les bandes commencent au troisième (astats compte à partir de 1).
CANAUX_ECOUTES = 2

# Échelle des barres : en dessous du plancher la barre est à zéro, au plafond elle est pleine.
# Une radio ou un disque du commerce tient ses bandes entre ces deux niveaux (relevé sur les essais).
PLANCHER_DB = -60.0
PLAFOND_DB = -12.0


def _graphe() -> str:
    nombre = len(BANDES_HZ)
    graphe = "aformat=channel_layouts=stereo,asplit=2[ecoute][mesure];"
    graphe += f"[mesure]pan=mono|c0=0.5*c0+0.5*c1,asplit={nombre}" + "".join(f"[b{rang}]" for rang in range(nombre)) + ";"
    for rang, (bas, haut) in enumerate(BANDES_HZ):
        graphe += f"[b{rang}]highpass=f={bas},lowpass=f={haut}[e{rang}];"
    graphe += "".join(f"[e{rang}]" for rang in range(nombre)) + f"amerge=inputs={nombre}[bandes];"
    # reset=1 : une mesure par trame de son, et non une moyenne depuis le début de l'écoute.
    graphe += "[ecoute][bandes]amerge=inputs=2,astats=metadata=1:reset=1:measure_perchannel=RMS_level:measure_overall=none,"
    graphe += "pan=stereo|c0=c0|c1=c1"
    return graphe


# Ce que le lecteur donne à la commande « af add » de mpv.
FILTRE = f"@{ETIQUETTE}:lavfi=[{_graphe()}]"


def hauteurs(mesures: dict | None) -> list[float]:
    """Les mesures de mpv ramenées à sept hauteurs entre 0 et 1, des graves aux aigus.

    Rend sept zéros si la mesure manque (filtre pas encore posé, silence : astats écrit alors « -inf »).
    """
    resultat = []
    for rang in range(len(BANDES_HZ)):
        brut = (mesures or {}).get(f"lavfi.astats.{CANAUX_ECOUTES + 1 + rang}.RMS_level")
        try:
            decibels = float(brut)
        except (TypeError, ValueError):
            decibels = PLANCHER_DB
        # float("-inf") passe la conversion : la borne basse le ramène au plancher.
        part = (max(decibels, PLANCHER_DB) - PLANCHER_DB) / (PLAFOND_DB - PLANCHER_DB)
        resultat.append(min(1.0, part))
    return resultat
