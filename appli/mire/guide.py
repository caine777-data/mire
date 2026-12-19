"""
Le Guide, chaîne 0 : ce qui passe en ce moment sur chaque chaîne, puis la soirée qui défile.

Ce module ne calcule aucune grille : il met en forme celle de chaines.py (lignes de `Chaines.antenne`,
programmes en cours de `Chaines.enCeMoment`), pour que le Guide et la page Chaînes disent les mêmes horaires.
Il ne touche ni à la base, ni au lecteur, ni à Qt : chaines.py et bibliotheque.py lui passent leurs données,
ce qui le rend testable seul (essais/test_guide.py).

Contient :
  - l'anneau du zapping, où la chaîne 0 se place avant la première chaîne ;
  - la fenêtre de la soirée montrée par la grille, et ses rangées, où les titres trop courts se réunissent ;
  - les chaînes que le haut de l'écran présente, une à une ;
  - les morceaux du fond sonore, tirés de la station « Détente » (stations.py).
"""

import random

from . import stations
from .constantes import RAYON_MUSIQUE

NUMERO_GUIDE = 0
NOM_GUIDE = "Le Guide"

# La grille commence à la demi-heure qui précède, comme celle de la page Chaînes : le repère de l'heure
# reste près du bord gauche. Deux heures et demie couvrent une soirée sans rendre les blocs illisibles.
PAS_GRADUATION_MIN = 30
DUREE_SOIREE_MIN = 150
# En dessous, un bloc est trop étroit pour porter un titre : il n'y tient que deux ou trois lettres.
DUREE_LISIBLE_MIN = 6
# De combien la grille est lue avant la fenêtre : la durée d'une séance de souvenirs, au plus.
RECUL_SEANCE_MIN = 60

# Fond sonore : la station d'ambiance « Détente » (jazz, blues, classique, folk, reggae).
# Une station qui n'a pas assez de morceaux n'existe pas (stations.MORCEAUX_MIN) : le Guide est alors muet.
CLE_FOND = "ambiance:Détente"
# Au-delà, la liste du fond ne gagne rien (le Guide ne reste pas ouvert des heures) : chaque morceau de plus est
# une commande envoyée à mpv depuis le fil d'interface, et une variable de plus dans la requête de fondDuGuide,
# qui dépassait la limite de SQLite (32 766) vers 70 000 morceaux (audit 0.61, I3).
FOND_MORCEAUX_MAX = 40


def voisine(numeros: list[int], numero: int, pas: int) -> int:
    """La chaîne où mène un zapping (pas = 1 : Chaîne +, pas = -1 : Chaîne −), Guide compris.

    numeros : les chaînes à l'antenne, dans l'ordre. Le Guide se place avant la première : Chaîne − depuis la
    première y mène, Chaîne + depuis le Guide ouvre la première. Une chaîne absente de la liste (fermée entre-temps)
    mène à la première chaîne à l'antenne, comme le zapping d'avant le Guide.
    """
    anneau = [NUMERO_GUIDE] + [n for n in numeros if n != NUMERO_GUIDE]
    if numero not in anneau:
        return anneau[1] if len(anneau) > 1 else NUMERO_GUIDE
    return anneau[(anneau.index(numero) + pas) % len(anneau)]


def fenetre_soiree(maintenant_min: float) -> tuple[float, float]:
    """Début et durée de la fenêtre de la grille, en minutes depuis minuit."""
    debut = maintenant_min // PAS_GRADUATION_MIN * PAS_GRADUATION_MIN
    return debut, float(DUREE_SOIREE_MIN)


def regrouper(programmes: list[dict]) -> list[dict]:
    """Réunit en un seul bloc ce qui serait illisible à la largeur d'un bloc.

    Les clips d'une même séance (chaîne Souvenirs) se réunissent toujours, sous le nom de la séance. Ailleurs, seules
    les suites de titres très courts (DUREE_LISIBLE_MIN) le font ; un titre court isolé garde son bloc.
    Chaque bloc reçoit « nombre » ; un bloc réuni, les bornes du premier et du dernier titre.
    """
    groupes: list[list[dict]] = []
    for programme in programmes:
        precedent = groupes[-1][-1] if groupes else None
        if precedent is not None and _meme_bloc(precedent, programme):
            groupes[-1].append(programme)
        else:
            groupes.append([programme])
    return [_bloc(groupe) for groupe in groupes]


def _meme_bloc(precedent: dict, suivant: dict) -> bool:
    if precedent.get("seance") or suivant.get("seance"):
        # Le rang qui retombe marque un nouveau passage : une chaîne d'une seule séance la rejoue en boucle.
        return precedent.get("seance") == suivant.get("seance") and suivant["rangSeance"] > precedent["rangSeance"]
    # Une suite de titres courts se coupe à chaque graduation : un seul bloc pour toute la soirée ne dirait rien.
    meme_demi_heure = precedent["debut"] // PAS_GRADUATION_MIN == suivant["debut"] // PAS_GRADUATION_MIN
    return meme_demi_heure and all(p["fin"] - p["debut"] < DUREE_LISIBLE_MIN for p in (precedent, suivant))


def _bloc(groupe: list[dict]) -> dict:
    premier = groupe[0]
    bloc = {**premier, "fin": groupe[-1]["fin"], "nombre": len(groupe)}
    if premier.get("seance"):
        total = premier["totalSeance"]
        # Le compte est celui de la séance entière, pas des seuls clips encore visibles dans la fenêtre.
        bloc |= {"titre": premier["seance"], "detail": f"{total} clips" if total > 1 else "1 clip"}
    elif len(groupe) > 1:
        # Une playlist peut mêler des morceaux aux vidéos.
        quoi = "titres courts" if any(p["rayon"] == RAYON_MUSIQUE for p in groupe) else "vidéos courtes"
        bloc |= {"titre": f"{len(groupe)} {quoi}"}
    return bloc


def rangees(lignes: list[dict], maintenant_min: float, debut_min: float = 0.0) -> list[dict]:
    """Les rangées de la grille : une par chaîne qui a quelque chose à montrer dans la fenêtre.

    lignes : celles de `Chaines.antenne`. Une chaîne en relâche ou fermée sur toute la fenêtre n'a pas de rangée :
    le Guide dit ce qui passe, la page Chaînes dit le reste. Chaque programme reçoit « enCours », vrai pour celui
    qui est à l'antenne à cet instant, et « passe », vrai pour ceux qui sont finis.
    debut_min : début de la fenêtre montrée ; les blocs finis avant lui n'y paraissent pas.
    """
    retenues = []
    for ligne in lignes:
        if ligne.get("relache") or not ligne.get("programmes"):
            continue
        programmes = [{**p, "enCours": p["debut"] <= maintenant_min < p["fin"], "passe": p["fin"] <= maintenant_min}
                      for p in regrouper(ligne["programmes"]) if p["fin"] > debut_min]
        retenues.append({**ligne, "programmes": programmes})
    return retenues


def a_presenter(en_cours: list[dict], maintenant_min: float, lignes: list[dict] | None = None) -> list[dict]:
    """Les chaînes que le haut de l'écran présente tour à tour, dans l'ordre des numéros.

    en_cours : les entrées de `Chaines.enCeMoment` (une par chaîne à l'antenne). Chacune reçoit « part »,
    la part déjà passée du programme (0 à 1), et « reste », les minutes qu'il lui reste.
    lignes : les rangées de la grille, d'où vient la séance en cours de la chaîne Souvenirs.
    """
    blocs = {ligne["numero"]: p for ligne in lignes or [] for p in ligne["programmes"] if p["enCours"]}
    presentees = []
    for programme in sorted(en_cours, key=lambda p: p["numero"]):
        if programme["numero"] == NUMERO_GUIDE:
            continue
        bloc = blocs.get(programme["numero"])
        if programme.get("seance") and bloc:
            # La présentation dit la même chose que la grille : la séance, et où l'on en est dedans.
            programme = {**programme, "titre": bloc["titre"], "debut": bloc["debut"], "fin": bloc["fin"],
                         "precision": f"Clip {programme['rangSeance']} sur {programme['totalSeance']}"}
        duree = max(programme["fin"] - programme["debut"], 1e-6)
        part = min(1.0, max(0.0, (maintenant_min - programme["debut"]) / duree))
        presentees.append({**programme, "part": part, "reste": max(0.0, programme["fin"] - maintenant_min)})
    return presentees


def chemins_du_fond(morceaux: list[dict], maintenant: float, hasard: random.Random | None = None) -> list[str]:
    """Les morceaux du fond sonore, mêlés ; liste vide si la station « Détente » n'existe pas.

    morceaux : ceux que bibliotheque.py passe aux stations (chemin, genres, annee, vu, lectures, lu_le).
    `stations.chemins_de` rend les morceaux d'une station même trop maigre pour exister : sous le seuil d'une
    station (stations.MORCEAUX_MIN), rien, sans quoi le Guide jouerait deux morceaux en boucle. Le seuil est
    vérifié sur la même liste, sans composer toutes les stations (0,7 s de plus à 80 000 morceaux : audit 0.61).
    Coupée à FOND_MORCEAUX_MAX, après le mélange : chaque ouverture du Guide tire d'autres morceaux.
    """
    chemins = stations.chemins_de(CLE_FOND, morceaux, maintenant, hasard)
    if len(chemins) < stations.MORCEAUX_MIN:
        return []
    return chemins[:FOND_MORCEAUX_MAX]
