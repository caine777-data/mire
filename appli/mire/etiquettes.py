"""
Étiquettes libres : des mots posés à la main sur des vidéos (une personne, un lieu, une occasion).

Tout est dans la base de Mire, rien n'est écrit à côté des fichiers ni sur le NAS. Une étiquette
retirée n'est pas effacée mais marquée « retirée », avec sa date : c'est ce qui permet à la
synchronisation de savoir, entre deux postes, lequel des deux a eu le dernier mot.
Ce module ne connaît que la base : ni Qt, ni interface.
"""

import sqlite3
import unicodedata

LONGUEUR_MAX = 40       # caractères ; au-delà ce n'est plus une étiquette mais une phrase
TOLERANCE_S = 1         # deux dates à moins d'une seconde sont tenues pour le même geste (comme dans synchro.py)
SANS_ETIQUETTE = "\x00sans"     # filtre « sans étiquette » : une valeur qu'aucune saisie ne peut produire

SCHEMA = """
CREATE TABLE IF NOT EXISTS etiquettes (
    chemin TEXT NOT NULL, nom TEXT NOT NULL COLLATE NOCASE, modifie REAL NOT NULL,
    retiree INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (chemin, nom));
"""

# Une étiquette compte si elle est posée (non retirée) sur un fichier encore présent.
_POSEES = "etiquettes e JOIN presents p ON p.chemin = e.chemin WHERE e.retiree = 0"


def normaliser(nom: str) -> str:
    """Le nom tel qu'on le garde : espaces resserrés, longueur bornée. Vide si rien d'utilisable."""
    return " ".join(nom.split())[:LONGUEUR_MAX].strip()


def _rang(nom: str) -> str:
    """Clé de tri alphabétique : sans casse ni accents, pour que « à revoir » ne finisse pas après « zoo » (SQLite ne sait trier que l'ASCII)."""
    return "".join(c for c in unicodedata.normalize("NFD", nom.casefold()) if not unicodedata.combining(c))


def _ecrire(base: sqlite3.Connection, chemins: list[str], nom: str, retiree: int, maintenant: float) -> None:
    nom = normaliser(nom)
    if not nom:
        return
    # « famille » et « Famille » sont la même étiquette (COLLATE NOCASE) : on garde l'écriture déjà connue.
    connue = base.execute("SELECT nom FROM etiquettes WHERE nom = ? LIMIT 1", (nom,)).fetchone()
    nom = connue["nom"] if connue else nom
    base.executemany(
        "INSERT INTO etiquettes (chemin, nom, modifie, retiree) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (chemin, nom) DO UPDATE SET modifie = excluded.modifie, retiree = excluded.retiree",
        [(chemin, nom, maintenant, retiree) for chemin in chemins])
    base.commit()


def poser(base: sqlite3.Connection, chemins: list[str], nom: str, maintenant: float) -> None:
    """Pose l'étiquette sur chacune de ces vidéos."""
    _ecrire(base, chemins, nom, 0, maintenant)


def retirer(base: sqlite3.Connection, chemins: list[str], nom: str, maintenant: float) -> None:
    """Retire l'étiquette de chacune de ces vidéos (elle reste connue comme retirée, pour la synchronisation)."""
    _ecrire(base, chemins, nom, 1, maintenant)


def connues(base: sqlite3.Connection, rayon: str = "") -> list[dict]:
    """Les étiquettes en usage, les plus portées d'abord : [{"nom", "nombre"}]. Limitées à un rayon s'il est donné."""
    lignes = base.execute(
        f"SELECT e.nom AS nom, COUNT(*) AS nombre FROM {_POSEES} AND (? = '' OR p.rayon = ?) "
        "GROUP BY e.nom", (rayon, rayon))
    return sorted((dict(ligne) for ligne in lignes), key=lambda e: (-e["nombre"], _rang(e["nom"])))


def par_chemin(base: sqlite3.Connection) -> dict[str, list[str]]:
    """Pour chaque vidéo étiquetée, ses étiquettes par ordre alphabétique."""
    resultat: dict[str, list[str]] = {}
    for ligne in base.execute(f"SELECT e.chemin AS chemin, e.nom AS nom FROM {_POSEES}"):
        resultat.setdefault(ligne["chemin"], []).append(ligne["nom"])
    return {chemin: sorted(noms, key=_rang) for chemin, noms in resultat.items()}


def pour_selection(base: sqlite3.Connection, chemins: list[str], rayon: str = "") -> list[dict]:
    """Ce que montre le volet d'étiquetage pour ces vidéos : chaque étiquette connue et combien d'entre elles la portent.

    Rend [{"nom", "portee"}] où portee vaut "toutes", "partie" ou "aucune". Celles que la sélection
    porte viennent d'abord : ce sont elles qu'on vient voir ou retirer.
    """
    choisis = set(chemins)
    portees: dict[str, int] = {}
    for chemin, noms in par_chemin(base).items():
        if chemin in choisis:
            for nom in noms:
                portees[nom] = portees.get(nom, 0) + 1
    # Une étiquette portée par la sélection figure même si elle vient d'un autre rayon.
    noms = list(dict.fromkeys(list(portees) + [e["nom"] for e in connues(base, rayon)]))

    def portee(nom: str) -> str:
        nombre = portees.get(nom, 0)
        return "toutes" if nombre == len(choisis) and nombre else "partie" if nombre else "aucune"

    lignes = [{"nom": nom, "portee": portee(nom)} for nom in noms]
    return sorted(lignes, key=lambda e: ("toutes", "partie", "aucune").index(e["portee"]))


def garder(videos: list[dict], etiquettes: dict[str, list[str]], filtre: str) -> list[dict]:
    """Les vidéos qui passent le filtre : toutes (""), celles sans étiquette, ou celles qui portent ce nom."""
    if not filtre:
        return videos
    if filtre == SANS_ETIQUETTE:
        return [v for v in videos if not etiquettes.get(v["chemin"])]
    cherche = filtre.casefold()
    return [v for v in videos if any(nom.casefold() == cherche for nom in etiquettes.get(v["chemin"], []))]


def suivre_deplacement(base: sqlite3.Connection, ancien_chemin: str, nouveau_chemin: str) -> None:
    """Un fichier a changé de place : ses étiquettes le suivent, retirées comprises et dates gardées. Ne valide pas.

    Sans les retirées ou sans leur date, un poste qui porte encore l'étiquette la ferait revenir. Si le nouveau
    chemin a déjà la même étiquette, le geste le plus récent l'emporte, comme entre deux postes (voir integrer).
    """
    base.execute(
        "INSERT INTO etiquettes (chemin, nom, modifie, retiree) SELECT ?, nom, modifie, retiree FROM etiquettes WHERE chemin = ? "
        "ON CONFLICT (chemin, nom) DO UPDATE SET modifie = excluded.modifie, retiree = excluded.retiree WHERE excluded.modifie > modifie",
        (nouveau_chemin, ancien_chemin))
    base.execute("DELETE FROM etiquettes WHERE chemin = ?", (ancien_chemin,))


# --- Synchronisation entre postes (appelée par synchro.py, qui fournit les clés portables) ---

def exporter(base: sqlite3.Connection, cle_de) -> list[list]:
    """Toutes les étiquettes de ce poste, retirées comprises : [clé portable, nom, date, retirée]."""
    lignes = []
    for e in base.execute("SELECT chemin, nom, modifie, retiree FROM etiquettes"):
        cle = cle_de(e["chemin"])
        if cle:
            lignes.append([cle, e["nom"], e["modifie"], e["retiree"]])
    return lignes


def integrer(base: sqlite3.Connection, lignes: list, chemin_de) -> int:
    """Retient d'un autre poste les étiquettes posées ou retirées plus récemment qu'ici. Renvoie le nombre de changements."""
    changements = 0
    for ligne in lignes:
        try:
            cle, nom, modifie, retiree = ligne
            nom, modifie, retiree = normaliser(str(nom)), float(modifie), 1 if retiree else 0
        except (TypeError, ValueError):
            continue    # fichier d'un autre poste abîmé ou d'une autre version : on passe la ligne, pas toute la synchronisation
        chemin = chemin_de(cle)
        if not chemin or not nom:
            continue
        locale = base.execute("SELECT modifie FROM etiquettes WHERE chemin = ? AND nom = ?", (chemin, nom)).fetchone()
        if locale is not None and modifie <= locale["modifie"] + TOLERANCE_S:
            continue
        base.execute(
            "INSERT INTO etiquettes (chemin, nom, modifie, retiree) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (chemin, nom) DO UPDATE SET modifie = excluded.modifie, retiree = excluded.retiree",
            (chemin, nom, modifie, retiree))
        changements += 1
    return changements
