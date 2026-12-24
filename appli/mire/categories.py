"""
Catégories personnelles et ordre de la colonne de gauche.

Une catégorie est un rayon que l'utilisateur crée (« Documentaires », « Concerts ») : on lui donne des
dossiers comme au rayon Films, et ses titres reçoivent des fiches en ligne de la même façon. Ce module
ne connaît que la base SQLite : il se teste sans Qt (voir essais/test_categories.py).
"""

import sqlite3

from mire.langue import en_chaque_langue, tr

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (nom TEXT PRIMARY KEY, encre INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS rail (cle TEXT PRIMARY KEY, rang INTEGER NOT NULL);
"""

RAYON_D_ACCUEIL = "Films"           # où retournent les titres d'une catégorie retirée, et le modèle d'une catégorie
# Les entrées fixes de la colonne, dans leur ordre d'origine (mêmes clés que Jetons.qml).
CLES_FIXES = ("accueil", "Films", "Séries", "Vidéos perso", "Musique", "playlists", "recherche")
# Une nouvelle catégorie se glisse avant celle-ci : après les rayons de fichiers, avant Playlists et Recherche.
CLE_APRES_CATEGORIES = "playlists"
# Clés que l'interface emploie pour d'autres pages : une catégorie ne peut pas les porter.
NOMS_RESERVES = ("chaines", "chaînes", "reglages", "réglages")
# La mire n'a que sept encres, toutes prises : une catégorie reprend celle d'un rayon (rang dans Jetons.rayons),
# jamais le gris de l'accueil. Le rail la distingue par une pastille cernée au lieu d'être pleine.
ENCRES_REPRISES = (1, 2, 3, 4, 5, 6)
# Noms des sept encres, au rang de Jetons.rayons : la liste fermée que la page du téléphone sait dessiner.
NOMS_ENCRES = ("gris", "jaune", "cyan", "vert", "magenta", "rouge", "bleu")
RAYONS_DE_FICHIERS = ("Films", "Séries", "Vidéos perso", "Musique")     # les rayons fixes qui contiennent des fichiers
LONGUEUR_MAX = 24                   # au-delà, le nom ne tient plus dans la colonne


class ErreurCategorie(ValueError):
    """Nom refusé ; le message est écrit pour être montré tel quel."""


def nom_affiche(cle: str) -> str:
    """Le nom d'un rayon à l'écran, comme Jetons.nomDuRayon ; une catégorie personnelle garde celui qu'on lui a donné.

    Contexte « Jetons » : la même traduction sert à la colonne de gauche et aux phrases de Python.
    """
    return {"Films": tr("Jetons", "Films"), "Séries": tr("Jetons", "Séries"), "Vidéos perso": tr("Jetons", "Vidéos perso"),
            "Musique": tr("Jetons", "Musique")}.get(cle, cle)


def _nom_propre(nom: str) -> str:
    return " ".join(str(nom).split())


def _controler(base: sqlite3.Connection, nom: str, sauf: str = "") -> None:
    """Lève ErreurCategorie si ce nom ne peut pas servir. « sauf » : la catégorie qu'on renomme."""
    if not nom:
        raise ErreurCategorie(tr("categories", "Donnez un nom à la catégorie."))
    if len(nom) > LONGUEUR_MAX:
        raise ErreurCategorie(tr("categories", "Ce nom est trop long : {} caractères au plus.").format(LONGUEUR_MAX))
    # Dans toutes les langues livrées : « Movies » créée en français deviendrait un second « Movies » une fois Mire en anglais.
    reserves = {dit for contexte in ("Jetons", "Rail") for nom_fixe in (*CLES_FIXES, *NOMS_RESERVES)
                for dit in en_chaque_langue(contexte, nom_fixe[:1].upper() + nom_fixe[1:])}
    pris = {n.casefold() for n in reserves} | {c["nom"].casefold() for c in liste(base)}
    pris.discard(sauf.casefold())
    if nom.casefold() in pris:
        raise ErreurCategorie(tr("categories", "« {} » existe déjà.").format(nom))


def liste(base: sqlite3.Connection) -> list[dict]:
    """Les catégories, dans l'ordre de leur création : nom et rang de l'encre reprise."""
    return [{"nom": c[0], "encre": c[1]} for c in base.execute("SELECT nom, encre FROM categories ORDER BY rowid")]


def noms(base: sqlite3.Connection) -> list[str]:
    return [c["nom"] for c in liste(base)]


def creer(base: sqlite3.Connection, nom: str) -> str:
    """Crée une catégorie et rend son nom tel qu'il est rangé. Lève ErreurCategorie si le nom ne convient pas."""
    nom = _nom_propre(nom)
    _controler(base, nom)
    # L'encre la moins reprise jusqu'ici : deux catégories voisines ont le moins de chances de se ressembler.
    prises = [c["encre"] for c in liste(base)]
    encre = min(ENCRES_REPRISES, key=lambda rang: (prises.count(rang), ENCRES_REPRISES.index(rang)))
    base.execute("INSERT INTO categories VALUES (?, ?)", (nom, encre))
    base.commit()
    return nom


def renommer(base: sqlite3.Connection, ancien: str, nouveau: str) -> str:
    """Renomme une catégorie partout où son nom sert de clé. Rend le nouveau nom."""
    nouveau = _nom_propre(nouveau)
    if ancien not in noms(base):
        raise ErreurCategorie(tr("categories", "« {} » n'est pas une catégorie.").format(ancien))
    _controler(base, nouveau, sauf=ancien)
    base.execute("UPDATE categories SET nom = ? WHERE nom = ?", (nouveau, ancien))
    base.execute("UPDATE dossiers SET rayon = ? WHERE rayon = ?", (nouveau, ancien))
    base.execute("UPDATE medias SET rayon = ? WHERE rayon = ?", (nouveau, ancien))
    base.execute("UPDATE rail SET cle = ? WHERE cle = ?", (nouveau, ancien))
    base.commit()
    return nouveau


def retirer(base: sqlite3.Connection, nom: str) -> None:
    """Retire une catégorie. Ses dossiers et ses titres rejoignent le rayon Films : rien n'est oublié."""
    if nom not in noms(base):
        return
    base.execute("UPDATE dossiers SET rayon = ? WHERE rayon = ?", (RAYON_D_ACCUEIL, nom))
    base.execute("UPDATE medias SET rayon = ? WHERE rayon = ?", (RAYON_D_ACCUEIL, nom))
    base.execute("DELETE FROM categories WHERE nom = ?", (nom,))
    base.execute("DELETE FROM rail WHERE cle = ?", (nom,))
    base.commit()


def ordre(base: sqlite3.Connection) -> list[str]:
    """Les clés de la colonne de gauche, dans l'ordre voulu par l'utilisateur.

    Une entrée absente de l'ordre rangé (catégorie neuve, rayon ajouté par une version plus récente)
    prend sa place d'origine : une catégorie juste avant Playlists, une entrée fixe à la fin.
    """
    valides = [*CLES_FIXES[:CLES_FIXES.index(CLE_APRES_CATEGORIES)], *noms(base), *CLES_FIXES[CLES_FIXES.index(CLE_APRES_CATEGORIES):]]
    ranges = [c[0] for c in base.execute("SELECT cle FROM rail ORDER BY rang") if c[0] in valides]
    if not ranges:
        return valides
    for cle in valides:
        if cle in ranges:
            continue
        if cle in CLES_FIXES or CLE_APRES_CATEGORIES not in ranges:
            ranges.append(cle)
        else:
            ranges.insert(ranges.index(CLE_APRES_CATEGORIES), cle)
    return ranges


def rayons_de_fichiers(base: sqlite3.Connection) -> list[str]:
    """Les rayons qui contiennent des fichiers, catégories comprises, dans l'ordre de la colonne de gauche."""
    admis = {*RAYONS_DE_FICHIERS, *noms(base)}
    return [cle for cle in ordre(base) if cle in admis]


def encres(base: sqlite3.Connection) -> dict[str, str]:
    """Le nom de l'encre de chaque rayon de fichiers ; une catégorie porte celle qu'elle a reprise."""
    fixes = {nom: NOMS_ENCRES[CLES_FIXES.index(nom)] for nom in RAYONS_DE_FICHIERS}
    return fixes | {c["nom"]: NOMS_ENCRES[c["encre"]] for c in liste(base)}


def ranger(base: sqlite3.Connection, cles: list[str]) -> None:
    """Garde l'ordre de la colonne tel que l'utilisateur vient de le poser."""
    base.execute("DELETE FROM rail")
    base.executemany("INSERT OR REPLACE INTO rail VALUES (?, ?)", [(cle, rang) for rang, cle in enumerate(cles)])
    base.commit()
