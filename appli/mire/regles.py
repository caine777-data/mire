"""
Playlists par règles : une phrase choisit les titres, et la playlist se met à jour seule.

« Dans les vidéos perso, tout ce qui est non vu, dure moins de 30 min, a été ajouté n'importe quand
et porte l'étiquette cours. » Chaque partie variable de la phrase est un critère ; un titre entre dans
la playlist s'il les satisfait tous. Ce module ne connaît ni la base ni Qt : il reçoit des titres,
rend ceux qui passent, et sait dire la phrase. La bibliothèque l'appelle à chaque ouverture de la
playlist, ce qui suffit à la tenir à jour.
"""

import json

JOUR_S = 24 * 3600
MINUTE_S = 60

# Valeurs spéciales du critère « etiquette » ; toute autre valeur est le nom d'une étiquette.
SANS_ETIQUETTE = "\x00sans"

# Pour chaque critère, ses choix dans l'ordre où un appui les fait défiler : (code gardé en base, mots affichés).
# Le premier choix de chaque critère est « peu importe » : une règle neuve prend tout.
CHOIX: dict[str, list[tuple[str, str]]] = {
    "rayon": [("", "toute la bibliothèque"), ("Films", "les films"), ("Séries", "les séries"),
              ("Vidéos perso", "les vidéos perso"), ("Musique", "la musique")],
    "vu": [("", "vu ou non"), ("non_vu", "non vu"), ("commence", "commencé"), ("vu", "déjà vu")],
    "duree": [("", "n'importe quelle durée"), ("moins_10", "moins de 10 min"), ("moins_30", "moins de 30 min"),
              ("moins_90", "moins de 1 h 30"), ("plus_90", "plus de 1 h 30")],
    "ajoute": [("", "n'importe quand"), ("30_jours", "depuis moins de 30 jours"), ("un_an", "depuis moins d'un an")],
}
# Les mots fixes de la phrase, devant chaque partie variable, dans l'ordre où elle se lit.
PHRASE = (("rayon", "Dans"), ("vu", ", tout ce qui est"), ("duree", ", dure"), ("ajoute", ", a été ajouté"), ("etiquette", "et porte"))

_DUREES_MAX_S = {"moins_10": 10 * MINUTE_S, "moins_30": 30 * MINUTE_S, "moins_90": 90 * MINUTE_S}
_DUREE_LONGUE_S = 90 * MINUTE_S
_ANCIENNETES_MAX_S = {"30_jours": 30 * JOUR_S, "un_an": 365 * JOUR_S}


def lire(texte: str) -> dict[str, str]:
    """La règle gardée en base (JSON), remise d'aplomb : critères connus seulement, choix inconnus ramenés à « peu importe »."""
    try:
        brute = json.loads(texte)
    except ValueError:
        brute = {}
    if not isinstance(brute, dict):
        brute = {}
    regle = {critere: (brute.get(critere) if brute.get(critere) in dict(choix) else "") for critere, choix in CHOIX.items()}
    regle["etiquette"] = brute.get("etiquette") if isinstance(brute.get("etiquette"), str) else ""
    return regle


def ecrire(regle: dict[str, str]) -> str:
    """La règle telle qu'on la garde en base. Jamais vide : c'est ce qui distingue une playlist par règles d'une manuelle."""
    return json.dumps(regle, ensure_ascii=False, sort_keys=True)


def _choix_etiquette(etiquettes: list[str], actuelle: str) -> list[tuple[str, str]]:
    # L'étiquette de la règle reste proposée même si plus aucune vidéo ne la porte : sinon la phrase mentirait.
    noms = list(etiquettes) + ([actuelle] if actuelle and actuelle != SANS_ETIQUETTE and actuelle not in etiquettes else [])
    return [("", "n'importe quelle étiquette")] + [(nom, "l'étiquette " + nom) for nom in noms] + [(SANS_ETIQUETTE, "aucune étiquette")]


def _choix(critere: str, regle: dict[str, str], etiquettes: list[str]) -> list[tuple[str, str]]:
    return _choix_etiquette(etiquettes, regle["etiquette"]) if critere == "etiquette" else CHOIX[critere]


def phrase(regle: dict[str, str], etiquettes: list[str]) -> list[dict]:
    """La phrase, morceau par morceau : [{"avant": mots fixes, "critere", "mots": partie variable}]."""
    return [{"avant": avant, "critere": critere, "mots": dict(_choix(critere, regle, etiquettes)).get(regle[critere], "")}
            for critere, avant in PHRASE]


def suivante(regle: dict[str, str], critere: str, etiquettes: list[str]) -> dict[str, str]:
    """La règle après un appui sur une partie de la phrase : ce critère passe à son choix suivant, et revient au premier après le dernier."""
    if critere not in regle:
        return regle
    codes = [code for code, _ in _choix(critere, regle, etiquettes)]
    rang = codes.index(regle[critere]) if regle[critere] in codes else -1
    return {**regle, critere: codes[(rang + 1) % len(codes)]}


def _passe(media: dict, regle: dict[str, str], portees: list[str], maintenant: float) -> bool:
    if regle["rayon"] and media["rayon"] != regle["rayon"]:
        return False
    vu, commence = bool(media["vu"]), media["position"] > 0 and not media["vu"]
    if (regle["vu"] == "non_vu" and vu) or (regle["vu"] == "vu" and not vu) or (regle["vu"] == "commence" and not commence):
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


def choisir(medias: list[dict], regle: dict[str, str], etiquettes: dict[str, list[str]], maintenant: float) -> list[dict]:
    """Les titres qui satisfont toute la règle, les derniers ajoutés d'abord (à date égale, par titre)."""
    retenus = [m for m in medias if _passe(m, regle, etiquettes.get(m["chemin"], []), maintenant)]
    return sorted(retenus, key=lambda m: (-m["ajoute"], m["titre"].casefold()))
