"""
Playlists par règles : une phrase choisit les titres, et la playlist se met à jour seule.

« Dans les vidéos perso, tout ce qui est non vu, dure moins de 30 min et porte l'étiquette cours,
les derniers ajoutés d'abord. » Chaque partie variable de la phrase est un critère ; un titre entre
dans la playlist s'il les satisfait tous, et le dernier critère (« ordre ») dit comment les ranger.
Ce module ne connaît ni la base ni Qt : il reçoit des titres, rend ceux qui passent, et sait dire la
phrase. La bibliothèque l'appelle à chaque ouverture de la playlist, ce qui suffit à la tenir à jour.
"""

import json
import random
from datetime import date

JOUR_S = 24 * 3600
MINUTE_S = 60
SEPARATEUR_LISTE = ", "     # entre deux genres dans la base (écrit ainsi par fiches.py)

# Valeur spéciale du critère « etiquette » ; toute autre valeur est le nom d'une étiquette.
SANS_ETIQUETTE = "\x00sans"

# Critères à choix fixes : (code gardé en base, mots affichés), dans l'ordre du menu.
# Le premier choix de chaque critère est « peu importe » : une règle neuve prend tout.
CHOIX: dict[str, list[tuple[str, str]]] = {
    "rayon": [("", "toute la bibliothèque"), ("Films", "les films"), ("Séries", "les séries"),
              ("Vidéos perso", "les vidéos perso"), ("Musique", "la musique")],
    "vu": [("", "vu ou non"), ("non_vu", "non vu"), ("commence", "commencé"), ("vu", "déjà vu")],
    "annee": [("", "de n'importe quelle année"), ("avant_1970", "d'avant 1970"), ("1970", "des années 70"), ("1980", "des années 80"),
              ("1990", "des années 90"), ("2000", "des années 2000"), ("2010", "des années 2010"), ("2020", "de 2020 ou après")],
    "duree": [("", "n'importe quelle durée"), ("moins_10", "moins de 10 min"), ("moins_30", "moins de 30 min"),
              ("moins_90", "moins de 1 h 30"), ("plus_90", "plus de 1 h 30")],
    "ajoute": [("", "n'importe quand"), ("30_jours", "depuis moins de 30 jours"), ("un_an", "depuis moins d'un an")],
    "ordre": [("", "les derniers ajoutés d'abord"), ("titre", "par ordre alphabétique"), ("annee", "les plus anciens d'abord"),
              ("duree", "les plus courts d'abord"), ("hasard", "au hasard, un tirage par jour")],
}
# Critères dont les choix viennent de la bibliothèque : (mots pour « peu importe », mots devant un nom).
LIBRES: dict[str, tuple[str, str]] = {
    "genre": ("n'importe quel genre", "le genre "),
    "serie": ("n'importe quelle série", "la série "),
    "etiquette": ("n'importe quelle étiquette", "l'étiquette "),
}
# Les mots fixes de la phrase, devant chaque partie variable, dans l'ordre où elle se lit.
PHRASE = (("rayon", "Dans"), ("vu", "tout ce qui est"), ("genre", "a"), ("serie", "vient de"), ("annee", "date"),
          ("duree", "dure"), ("ajoute", "a été ajouté"), ("etiquette", "et porte"), ("ordre", "en rangeant"))

_DUREES_MAX_S = {"moins_10": 10 * MINUTE_S, "moins_30": 30 * MINUTE_S, "moins_90": 90 * MINUTE_S}
_DUREE_LONGUE_S = 90 * MINUTE_S
_ANCIENNETES_MAX_S = {"30_jours": 30 * JOUR_S, "un_an": 365 * JOUR_S}
_PREMIERE_DECENNIE, _DERNIERE_DECENNIE, _DECENNIE = 1970, 2020, 10


def lire(texte: str) -> dict[str, str]:
    """La règle gardée en base (JSON), remise d'aplomb : critères connus seulement, choix inconnus ramenés à « peu importe »."""
    try:
        brute = json.loads(texte)
    except ValueError:
        brute = {}
    if not isinstance(brute, dict):
        brute = {}
    regle = {critere: (brute.get(critere) if brute.get(critere) in dict(choix) else "") for critere, choix in CHOIX.items()}
    for critere in LIBRES:
        regle[critere] = brute.get(critere) if isinstance(brute.get(critere), str) else ""
    return regle


def ecrire(regle: dict[str, str]) -> str:
    """La règle telle qu'on la garde en base. Jamais vide : c'est ce qui distingue une playlist par règles d'une manuelle."""
    return json.dumps(regle, ensure_ascii=False, sort_keys=True)


def listes_de(medias: list[dict], etiquettes: list[str]) -> dict[str, list[str]]:
    """Les choix que la bibliothèque offre aux critères libres : ses genres, ses séries, ses étiquettes."""
    genres = {genre for m in medias for genre in (m.get("genres") or "").split(SEPARATEUR_LISTE) if genre}
    series = {m["serie"] for m in medias if m.get("serie")}
    return {"genre": sorted(genres, key=str.casefold), "serie": sorted(series, key=str.casefold), "etiquette": list(etiquettes)}


def choix(critere: str, regle: dict[str, str], listes: dict[str, list[str]]) -> list[tuple[str, str]]:
    """Les choix d'un critère, pour son menu : [(code, mots)]. Liste vide si le critère n'existe pas."""
    if critere in CHOIX:
        return CHOIX[critere]
    if critere not in LIBRES:
        return []
    peu_importe, devant = LIBRES[critere]
    noms = list(listes.get(critere, []))
    actuel = regle.get(critere, "")
    # Le nom de la règle reste proposé même si la bibliothèque ne le connaît plus : sinon la phrase mentirait.
    if actuel and actuel != SANS_ETIQUETTE and actuel not in noms:
        noms.append(actuel)
    fin = [(SANS_ETIQUETTE, "aucune étiquette")] if critere == "etiquette" else []
    return [("", peu_importe)] + [(nom, devant + nom) for nom in noms] + fin


def phrase(regle: dict[str, str], listes: dict[str, list[str]]) -> list[dict]:
    """La phrase, morceau par morceau : [{"avant": mots fixes, "critere", "mots": partie variable}]."""
    return [{"avant": avant, "critere": critere, "mots": dict(choix(critere, regle, listes)).get(regle[critere], "")}
            for critere, avant in PHRASE]


def regler(regle: dict[str, str], critere: str, code: str, listes: dict[str, list[str]]) -> dict[str, str]:
    """La règle après le choix d'un code pour un critère ; inchangée si ce choix n'existe pas."""
    if code not in dict(choix(critere, regle, listes)):
        return regle
    return {**regle, critere: code}


def _de_la_periode(annee: int, periode: str) -> bool:
    if annee <= 0:
        return False    # année inconnue : on ne peut rien affirmer
    if periode == "avant_1970":
        return annee < _PREMIERE_DECENNIE
    debut = int(periode)
    return annee >= debut and (debut == _DERNIERE_DECENNIE or annee < debut + _DECENNIE)


def _passe(media: dict, regle: dict[str, str], portees: list[str], maintenant: float) -> bool:
    if regle["rayon"] and media["rayon"] != regle["rayon"]:
        return False
    vu, commence = bool(media["vu"]), media["position"] > 0 and not media["vu"]
    if (regle["vu"] == "non_vu" and vu) or (regle["vu"] == "vu" and not vu) or (regle["vu"] == "commence" and not commence):
        return False
    if regle["genre"] and regle["genre"] not in (media.get("genres") or "").split(SEPARATEUR_LISTE):
        return False
    if regle["serie"] and (media.get("serie") or "").casefold() != regle["serie"].casefold():
        return False
    if regle["annee"] and not _de_la_periode(media.get("annee") or 0, regle["annee"]):
        return False
    if regle["duree"]:
        # Une durée pas encore mesurée ne permet de rien affirmer : le titre attendra d'être sondé.
        if media["duree"] <= 0:
            return False
        if regle["duree"] == "plus_90" and media["duree"] < _DUREE_LONGUE_S:
            return False
        if regle["duree"] in _DUREES_MAX_S and media["duree"] >= _DUREES_MAX_S[regle["duree"]]:
            return False
    if regle["ajoute"] and maintenant - media["ajoute"] > _ANCIENNETES_MAX_S[regle["ajoute"]]:
        return False
    if regle["etiquette"] == SANS_ETIQUETTE:
        return not portees
    if regle["etiquette"]:
        return any(nom.casefold() == regle["etiquette"].casefold() for nom in portees)
    return True


def _ranger(retenus: list[dict], ordre: str, maintenant: float) -> list[dict]:
    par_titre = sorted(retenus, key=lambda m: m["titre"].casefold())
    if ordre == "titre":
        return par_titre
    if ordre == "annee":
        # Les titres sans année connue vont à la fin plutôt qu'en tête.
        return sorted(par_titre, key=lambda m: (not (m.get("annee") or 0), m.get("annee") or 0, m.get("saison") or 0, m.get("episode") or 0))
    if ordre == "duree":
        return sorted(par_titre, key=lambda m: m["duree"])
    if ordre == "hasard":
        # Le même tirage toute la journée : la playlist ne change pas d'ordre à chaque fois qu'on l'ouvre.
        random.Random(date.fromtimestamp(maintenant).toordinal()).shuffle(par_titre)
        return par_titre
    return sorted(par_titre, key=lambda m: -m["ajoute"])


def choisir(medias: list[dict], regle: dict[str, str], etiquettes: dict[str, list[str]], maintenant: float) -> list[dict]:
    """Les titres qui satisfont toute la règle, rangés comme elle le demande (à égalité, par titre)."""
    retenus = [m for m in medias if _passe(m, regle, etiquettes.get(m["chemin"], []), maintenant)]
    return _ranger(retenus, regle["ordre"], maintenant)
