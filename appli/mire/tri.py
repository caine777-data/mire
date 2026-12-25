"""
Ordre des cartes d'un rayon et lettres de la réglette (audit designer 0.65, I10).

Logique pure, sans base ni interface. Une carte est une ligne de la base (sqlite3.Row) ou un dictionnaire
(carte de série, de saga) : on n'y lit que titre, ajoute, annee, duree, et ce qui manque vaut 0.

Le tri par titre ignore les accents (« Écluse » à E, SQLite les rangeait après Z) et l'article de tête
(« Le Samouraï » à S), comme une vidéothèque ou un index de livre. Le titre affiché, lui, ne change pas.
"""
import re
import unicodedata

from mire import langue

# Ordres proposés dans la barre du rayon ; le premier est celui d'usine.
ORDRES = ("titre", "ajout", "annee", "duree")
ORDRE_PAR_DEFAUT = ORDRES[0]

# Articles de tête, en français et en anglais (les deux langues des noms de fichiers rencontrés), ignorés dans toutes les langues de Mire.
# « l' » et « d' » se collent au mot : on les retire avec l'apostrophe, droite ou typographique.
_ARTICLES = "le|la|les|un|une|des|the|a|an"
# Ceux-ci ne le sont que si Mire est dans cette langue : « Die Hard » irait sinon à H chez un Français.
_ARTICLES_DE_LA_LANGUE = {"de": "der|die|das|ein|eine", "es": "el|los|las|una"}
_ARTICLE = {code: re.compile(rf"^(?:(?:{_ARTICLES}{'|' + propres if propres else ''})\s+|l['’]\s*)", re.IGNORECASE)
            for code, propres in ({code: "" for code in langue.LANGUES} | _ARTICLES_DE_LA_LANGUE).items()}
# Ce qui précède la première lettre ou le premier chiffre : guillemets, tirets, points (« ...Et pour quelques dollars »).
_PONCTUATION_DE_TETE = re.compile(r"^[^\w]+")
LETTRE_AUTRE = "#"   # chiffres et signes : une seule case en tête de réglette


def sans_accents(texte: str) -> str:
    """« Écluse » devient « Ecluse » : la lettre de base sans ses signes (décomposition Unicode)."""
    decompose = unicodedata.normalize("NFKD", texte)
    return "".join(c for c in decompose if not unicodedata.combining(c))


def cle_titre(titre: str) -> str:
    """Clé de rangement d'un titre : sans accents, sans casse, sans article ni ponctuation de tête.

    Un titre réduit à son article (« Les ») garde l'article : il faut bien le ranger quelque part.
    """
    # L'article se repère AVANT de retirer les accents : « À bout de souffle » ne doit pas perdre son « À »
    # comme le « A » anglais de « A Star Is Born ».
    simple = _PONCTUATION_DE_TETE.sub("", (titre or "").casefold().strip())
    sans_article = _PONCTUATION_DE_TETE.sub("", _ARTICLE.get(langue.courante(), _ARTICLE[langue.LANGUE_D_ORIGINE]).sub("", simple, count=1))
    return sans_accents(sans_article or simple)


def lettre_de(titre: str) -> str:
    """Case de la réglette où tombe ce titre : « A » à « Z », ou « # » pour un chiffre ou un signe."""
    cle = cle_titre(titre)
    premiere = cle[:1].upper()
    return premiere if "A" <= premiere <= "Z" else LETTRE_AUTRE


def _champ(carte, nom: str):
    """Valeur d'une colonne, 0 si la carte ne la porte pas (carte de série ou de saga, ligne sans fiche)."""
    return (carte[nom] if nom in carte.keys() else 0) or 0


def trier(cartes: list, ordre: str) -> list:
    """Les cartes dans l'ordre demandé ; un ordre inconnu vaut le tri par titre.

    Ajout et année : les plus récents d'abord (on cherche ce qui vient d'arriver ou de sortir).
    Durée : les plus courts d'abord (« ce soir j'ai une heure »). Dans les trois cas, une valeur inconnue va
    en fin de rayon, et le titre départage : l'ordre reste stable d'un affichage à l'autre.
    """
    if ordre == "ajout":
        return sorted(cartes, key=lambda c: (-_champ(c, "ajoute"), cle_titre(c["titre"])))
    if ordre == "annee":
        return sorted(cartes, key=lambda c: (_champ(c, "annee") == 0, -_champ(c, "annee"), cle_titre(c["titre"])))
    if ordre == "duree":
        return sorted(cartes, key=lambda c: (_champ(c, "duree") <= 0, _champ(c, "duree"), cle_titre(c["titre"])))
    return sorted(cartes, key=lambda c: cle_titre(c["titre"]))


def premiers_rangs(cartes: list) -> list[dict]:
    """Pour la réglette : chaque lettre présente et le rang de sa première carte, dans l'ordre des cartes.

    Les cartes doivent être triées par titre ; sinon les lettres reviendraient en désordre et la réglette n'aurait
    plus de sens (l'interface ne la montre qu'avec ce tri).
    """
    vues: dict[str, int] = {}
    for rang, carte in enumerate(cartes):
        vues.setdefault(lettre_de(carte["titre"]), rang)
    return [{"lettre": lettre, "rang": rang} for lettre, rang in vues.items()]
