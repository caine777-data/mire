"""
Le Guide, chaîne 0 : ce qui passe en ce moment sur chaque chaîne, puis la soirée qui défile.

Ce module ne calcule aucune grille : il met en forme celle de chaines.py (lignes de `Chaines.antenne`,
programmes en cours de `Chaines.enCeMoment`), pour que le Guide et la page Chaînes disent les mêmes horaires.
Il ne touche ni à la base, ni au lecteur, ni à Qt : chaines.py et bibliotheque.py lui passent leurs données,
ce qui le rend testable seul (essais/test_guide.py).

Contient :
  - l'anneau du zapping, où la chaîne 0 se place avant la première chaîne ;
  - la fenêtre de la soirée montrée par la grille, et ses rangées, où les titres trop courts se réunissent ;
  - la même réunion pour la page Chaînes, réglée sur la largeur de ses blocs (`reunir_les_courts`) ;
  - les chaînes que le haut de l'écran présente, une à une ;
  - les morceaux du fond sonore, tirés de la station « Détente » (stations.py).
"""

import random

from . import stations
from .constantes import RAYON_ATTENTE, RAYON_MUSIQUE
from .langue import tr

NUMERO_GUIDE = 0

# La grille commence à la demi-heure qui précède, comme celle de la page Chaînes : le repère de l'heure
# reste près du bord gauche. Deux heures et demie couvrent une soirée sans rendre les blocs illisibles.
PAS_GRADUATION_MIN = 30
DUREE_SOIREE_MIN = 150
# En dessous, un bloc est trop étroit pour porter un titre : il n'y tient que deux ou trois lettres.
DUREE_LISIBLE_MIN = 6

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
    """Réunit en un seul bloc les suites de titres trop courts pour porter chacun le leur (DUREE_LISIBLE_MIN).

    Un titre court isolé garde son bloc. Chaque bloc reçoit « nombre », et les bornes de son premier et de son dernier
    titre ; une séance de souvenirs reçoit « detail », le nombre de ses clips.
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
    # Une suite de titres courts se coupe à chaque graduation : un seul bloc pour toute la soirée ne dirait rien.
    meme_demi_heure = precedent["debut"] // PAS_GRADUATION_MIN == suivant["debut"] // PAS_GRADUATION_MIN
    return meme_demi_heure and all(p["fin"] - p["debut"] < DUREE_LISIBLE_MIN for p in (precedent, suivant))


def _bloc(groupe: list[dict]) -> dict:
    premier = groupe[0]
    bloc = {**premier, "fin": groupe[-1]["fin"], "nombre": len(groupe)}
    if premier.get("clips", 0) > 1:
        bloc |= {"detail": tr("guide", "%n clip(s)", "", premier["clips"])}
    elif len(groupe) > 1:
        # Une playlist peut mêler des morceaux aux vidéos.
        meles = any(p["rayon"] == RAYON_MUSIQUE for p in groupe)
        bloc |= {"titre": tr("guide", "%n titre(s) court(s)", "", len(groupe)) if meles else tr("guide", "%n vidéo(s) courte(s)", "", len(groupe))}
    return bloc


def reunir_les_courts(programmes: list[dict], debut_min: float, fin_min: float, lisible_min: float) -> list[dict]:
    """Les blocs de la page Chaînes : un titre trop court pour porter son nom s'unit à ses voisins (« 6 vidéos »).

    debut_min et fin_min bornent la fenêtre montrée : un bloc à cheval sur son bord n'a que sa partie visible pour
    s'écrire. lisible_min : ce que dure le plus petit bloc où « 6 vidéos » se lit, à la largeur de la page.
    Un bloc qui n'y arrive pas prend le titre suivant ; s'il n'y en a plus à prendre, il rejoint le bloc d'avant.
    La règle du Guide (`regrouper`) ne suffit pas ici : ses blocs s'arrêtent à la demi-heure, et dans la fenêtre plus
    longue de cette page la moitié d'entre eux restaient illisibles.

    Chaque bloc reçoit « nombre » ; un bloc réuni reçoit aussi « titres », la liste de ce qu'il contient.
    """
    def visible(groupe: list[dict]) -> float:
        return min(fin_min, groupe[-1]["fin"]) - max(debut_min, groupe[0]["debut"])

    def rattacher_le_dernier() -> None:
        """Le dernier groupe ne grandira plus : resté trop étroit, il rejoint celui d'avant."""
        if len(groupes) > 1 and visible(groupes[-1]) < lisible_min and _s_unissent(groupes[-2] + groupes[-1], lisible_min):
            dernier = groupes.pop()
            groupes[-1].extend(dernier)

    groupes: list[list[dict]] = []
    for programme in programmes:
        if groupes and visible(groupes[-1]) < lisible_min and _s_unissent([*groupes[-1], programme], lisible_min):
            groupes[-1].append(programme)
            continue
        rattacher_le_dernier()
        groupes.append([programme])
    rattacher_le_dernier()
    return [_bloc_reuni(groupe) for groupe in groupes]


def _s_unissent(titres: list[dict], lisible_min: float) -> bool:
    """Ces titres voisins peuvent ne faire qu'un bloc : aucun ne tiendrait seul, et l'un d'eux au moins est court.

    Sans cette seconde condition, deux épisodes de 13 minutes, dont le nom se lit à moitié, perdraient tout à fait le leur.
    """
    return all(_unissable(p, lisible_min) for p in titres) and any(_duree(p) < DUREE_LISIBLE_MIN for p in titres)


def _unissable(programme: dict, lisible_min: float) -> bool:
    # Une séance de souvenirs réunit déjà des clips sous un nom ; l'attente du film du soir n'a aucun fichier à lire.
    return _duree(programme) < lisible_min and programme.get("clips", 0) <= 1 and programme["rayon"] != RAYON_ATTENTE


def _duree(programme: dict) -> float:
    # Un film coupé à minuit n'occupe que quelques minutes de la grille, mais « Depuis le début » le lirait en entier.
    return programme.get("dureeEntiere", programme["fin"] - programme["debut"])


def _bloc_reuni(groupe: list[dict]) -> dict:
    bloc = {**groupe[0], "fin": groupe[-1]["fin"], "nombre": len(groupe)}
    if len(groupe) > 1:
        bloc |= {"titre": titre_du_bloc([p["rayon"] for p in groupe]), "titres": [p["titre"] for p in groupe]}
    return bloc


def titre_du_bloc(rayons: list[str]) -> str:
    """« 6 vidéos », ou « 6 titres » si une playlist y mêle des morceaux. rayons : celui de chaque titre réuni."""
    return tr("guide", "%n titre(s)", "", len(rayons)) if RAYON_MUSIQUE in rayons else tr("guide", "%n vidéo(s)", "", len(rayons))


def rangees(lignes: list[dict], maintenant_min: float) -> list[dict]:
    """Les rangées de la grille : une par chaîne qui a quelque chose à montrer dans la fenêtre.

    lignes : celles de `Chaines.antenne`. Une chaîne en relâche ou fermée sur toute la fenêtre n'a pas de rangée :
    le Guide dit ce qui passe, la page Chaînes dit le reste. Chaque programme reçoit « enCours », vrai pour celui
    qui est à l'antenne à cet instant, et « passe », vrai pour ceux qui sont finis.
    """
    retenues = []
    for ligne in lignes:
        if ligne.get("relache") or not ligne.get("programmes"):
            continue
        programmes = [{**p, "enCours": p["debut"] <= maintenant_min < p["fin"], "passe": p["fin"] <= maintenant_min}
                      for p in regrouper(ligne["programmes"])]
        retenues.append({**ligne, "programmes": programmes})
    return retenues


def a_presenter(en_cours: list[dict], maintenant_min: float) -> list[dict]:
    """Les chaînes que le haut de l'écran présente tour à tour, dans l'ordre des numéros.

    en_cours : les entrées de `Chaines.enCeMoment` (une par chaîne à l'antenne). Chacune reçoit « part »,
    la part déjà passée du programme (0 à 1), et « reste », les minutes qu'il lui reste.
    Une séance de souvenirs dit à quel clip elle en est.
    """
    presentees = []
    for programme in sorted(en_cours, key=lambda p: p["numero"]):
        if programme["numero"] == NUMERO_GUIDE:
            continue
        if programme.get("clips", 0) > 1:
            programme = {**programme, "precision": tr("guide", "Clip {rang} sur {total}").format(rang=programme["rang"], total=programme["clips"])}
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
