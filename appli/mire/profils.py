"""
Profils de la famille : à chacun ses reprises de lecture, ses « vus » et sa file.

La bibliothèque, les playlists et les réglages restent communs. Tant qu'aucun profil n'est créé, rien
ne change. Un profil « enfant » ne voit que les rayons cochés, et en sortir demande le code.

Principe : la table des titres (medias) porte toujours l'état du profil actif dans ses colonnes
position, vu et lu_le. Changer de profil range cet état dans « suivis » et y reprend celui du nouveau
profil. Tout le reste de Mire (rayons, accueil, chaînes, synchronisation) lit donc ces colonnes sans
rien savoir des profils. La restriction d'un profil enfant passe par la vue « presents » (voir
schema.refaire_vues), pour la même raison.

Ce module ne connaît que la base SQLite : il se teste sans Qt (voir essais/test_profils.py).
"""

import hashlib
import json
import math
import secrets
import sqlite3
import time

from mire import vus
from mire.langue import tr

SCHEMA = """
CREATE TABLE IF NOT EXISTS profils (
    id INTEGER PRIMARY KEY, nom TEXT NOT NULL, enfant INTEGER NOT NULL DEFAULT 0,
    rayons TEXT NOT NULL DEFAULT '[]', seance TEXT NOT NULL DEFAULT '{}', actif INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS suivis (
    profil INTEGER NOT NULL, chemin TEXT NOT NULL, position REAL NOT NULL, vu INTEGER NOT NULL, lu_le REAL NOT NULL,
    PRIMARY KEY (profil, chemin));
CREATE TABLE IF NOT EXISTS code_parental (sel TEXT NOT NULL, empreinte TEXT NOT NULL);
"""

LONGUEUR_MAX = 16                   # au-delà, le prénom ne tient plus dans la colonne
PROFILS_MAX = 6                     # une famille : l'écran « Qui regarde ? » tient sur une rangée
CHIFFRES_DU_CODE = 4
# Quatre chiffres, c'est dix mille codes : sans frein, un enfant patient les essaie tous, à commencer par les dates
# d'anniversaire. Après quelques codes faux le pavé se ferme, et de plus en plus longtemps.
CODES_FAUX_TOLERES = 3
PREMIERE_ATTENTE_S = 30
ATTENTE_MAX_S = 3600
# Un titre a un état à ranger dès qu'une de ces trois colonnes n'est plus à zéro.
A_UN_ETAT = "position > 0 OR vu > 0 OR lu_le > 0"


class ErreurProfil(ValueError):
    """Demande refusée ; le message est écrit pour être montré tel quel."""


def creer_tables(base: sqlite3.Connection) -> None:
    base.executescript(SCHEMA)


def _nom_propre(nom: str) -> str:
    return " ".join(str(nom).split())


def _controler_nom(base: sqlite3.Connection, nom: str, sauf: int = 0) -> None:
    if not nom:
        raise ErreurProfil(tr("profils", "Donnez un prénom à ce profil."))
    if len(nom) > LONGUEUR_MAX:
        raise ErreurProfil(tr("profils", "Ce prénom est trop long ({} caractères au plus).").format(LONGUEUR_MAX))
    if base.execute("SELECT 1 FROM profils WHERE nom = ? COLLATE NOCASE AND id != ?", (nom, sauf)).fetchone():
        raise ErreurProfil(tr("profils", "Un profil porte déjà ce prénom."))


def liste(base: sqlite3.Connection) -> list[dict]:
    """Les profils, dans l'ordre de leur création : [{ id, nom, enfant, rayons, actif }]."""
    return [{"id": p["id"], "nom": p["nom"], "enfant": bool(p["enfant"]), "rayons": json.loads(p["rayons"]), "actif": bool(p["actif"])}
            for p in base.execute("SELECT id, nom, enfant, rayons, actif FROM profils ORDER BY id")]


def actif(base: sqlite3.Connection) -> dict | None:
    """Le profil dont la table des titres porte l'état ; None tant qu'aucun profil n'existe."""
    return next((p for p in liste(base) if p["actif"]), None)


def rayons_permis(base: sqlite3.Connection) -> list[str] | None:
    """Les rayons que le profil actif a le droit de voir ; None : tous (pas de profil, ou profil d'adulte)."""
    profil = actif(base)
    return profil["rayons"] if profil and profil["enfant"] else None


def creer(base: sqlite3.Connection, nom: str) -> int:
    """Crée un profil et rend son identifiant.

    Le premier profil créé devient actif sans rien déplacer : il hérite de l'historique du poste,
    qui était jusque-là celui de tout le monde. Les suivants partent de zéro.
    """
    nom = _nom_propre(nom)
    _controler_nom(base, nom)
    nombre = base.execute("SELECT COUNT(*) FROM profils").fetchone()[0]
    if nombre >= PROFILS_MAX:
        raise ErreurProfil(tr("profils", "Mire garde {} profils au plus.").format(PROFILS_MAX))
    identifiant = base.execute("INSERT INTO profils (nom, actif) VALUES (?, ?)", (nom, int(nombre == 0))).lastrowid
    if nombre == 0:
        vus.changer_de_profil(base, vus.SANS_PROFIL, identifiant)
    base.commit()
    return identifiant


def regler(base: sqlite3.Connection, identifiant: int, nom: str, enfant: bool, rayons: list[str]) -> None:
    """Change le prénom d'un profil, son statut d'enfant et les rayons qu'il voit."""
    nom = _nom_propre(nom)
    _controler_nom(base, nom, sauf=identifiant)
    base.execute("UPDATE profils SET nom = ?, enfant = ?, rayons = ? WHERE id = ?",
                 (nom, int(enfant), json.dumps(sorted(set(rayons)), ensure_ascii=False), identifiant))
    base.commit()


def retirer(base: sqlite3.Connection, identifiant: int) -> None:
    """Efface un profil et ses reprises.

    Le profil actif ne se retire que s'il est le dernier : son état reste alors dans la table des
    titres et redevient celui de tout le monde. Sinon il faudrait décider à sa place qui prend la suite.
    """
    profil = next((p for p in liste(base) if p["id"] == identifiant), None)
    if profil is None:
        return
    if profil["actif"] and base.execute("SELECT COUNT(*) FROM profils").fetchone()[0] > 1:
        raise ErreurProfil(tr("profils", "Ce profil est en cours d'utilisation : changez de profil avant de le retirer."))
    if profil["actif"]:
        vus.changer_de_profil(base, identifiant, vus.SANS_PROFIL)
    base.execute("DELETE FROM dates_vu WHERE profil = ?", (identifiant,))
    base.execute("DELETE FROM suivis WHERE profil = ?", (identifiant,))
    base.execute("DELETE FROM profils WHERE id = ?", (identifiant,))
    base.commit()


def basculer(base: sqlite3.Connection, identifiant: int, seance_en_cours: dict) -> dict:
    """Passe au profil donné et rend la file (« séance ») qu'il avait laissée.

    L'état du profil quitté part dans « suivis », celui du nouveau revient dans la table des titres.
    Tout se fait dans une seule transaction : une coupure au milieu ne mélange pas deux profils.
    """
    ancien = actif(base)
    nouveau = base.execute("SELECT id, seance FROM profils WHERE id = ?", (identifiant,)).fetchone()
    if nouveau is None:
        raise ErreurProfil(tr("profils", "Ce profil n'existe plus."))
    if ancien is not None and ancien["id"] == identifiant:
        return seance_en_cours
    with base:
        if ancien is not None:
            base.execute("DELETE FROM suivis WHERE profil = ?", (ancien["id"],))
            base.execute(f"INSERT INTO suivis SELECT ?, chemin, position, vu, lu_le FROM medias WHERE {A_UN_ETAT}", (ancien["id"],))
            base.execute("UPDATE profils SET seance = ? WHERE id = ?", (json.dumps(seance_en_cours, ensure_ascii=False), ancien["id"]))
        base.execute(f"UPDATE medias SET position = 0, vu = 0, lu_le = 0 WHERE {A_UN_ETAT}")
        base.execute(
            "UPDATE medias SET (position, vu, lu_le) = (SELECT position, vu, lu_le FROM suivis "
            "WHERE profil = ? AND suivis.chemin = medias.chemin) WHERE chemin IN (SELECT chemin FROM suivis WHERE profil = ?)",
            (identifiant, identifiant))
        base.execute("UPDATE profils SET actif = (id = ?)", (identifiant,))
    return json.loads(nouveau["seance"])


def suivre_deplacement(base: sqlite3.Connection, ancien_chemin: str, nouveau_chemin: str) -> None:
    """Un fichier a changé de place : les reprises des profils au repos le suivent. Ne valide pas : l'appelant le fait.

    Leurs files se traduisent à part, une fois pour tous les fichiers du parcours (voir suivre_files).
    """
    # Un fichier copié ailleurs avant d'être effacé a pu être lu là-bas par un profil au repos : pour ce profil, la lecture
    # la plus récente l'emporte, et ce qui venait de l'ancien fichier s'efface.
    for ligne in base.execute(
            "SELECT copie.profil FROM suivis AS copie LEFT JOIN suivis AS avant ON avant.profil = copie.profil AND avant.chemin = ? "
            "WHERE copie.profil IN (SELECT id FROM profils WHERE actif = 0) AND copie.chemin = ? AND copie.lu_le > COALESCE(avant.lu_le, 0)",
            (ancien_chemin, nouveau_chemin)).fetchall():
        for table in ("suivis", "dates_vu"):
            base.execute(f"DELETE FROM {table} WHERE profil = ? AND chemin = ?", (ligne["profil"], ancien_chemin))
    # Le profil est nommé pour que la clé (profil, chemin) serve (voir vus.TOUS_LES_PROFILS).
    base.execute("UPDATE OR REPLACE suivis SET chemin = ? WHERE profil IN (SELECT id FROM profils) AND chemin = ?", (nouveau_chemin, ancien_chemin))
    vus.suivre_deplacement(base, ancien_chemin, nouveau_chemin)


def suivre_files(base: sqlite3.Connection, deplaces: dict[str, str]) -> None:
    """Les files des profils au repos suivent les fichiers déplacés : { ancien chemin: nouveau }. Ne valide pas.

    Tous les fichiers d'un parcours en un appel : la file est un texte JSON, la relire et la réécrire pour chacun figeait
    l'interface 5 s à 3 000 fichiers.
    """
    if not deplaces:
        return
    for profil in base.execute("SELECT id, seance FROM profils WHERE seance != '{}'").fetchall():
        seance = json.loads(profil["seance"])
        file = seance.get("a_suivre", [])
        if any(chemin in deplaces for chemin in file):
            seance["a_suivre"] = [deplaces.get(chemin, chemin) for chemin in file]
            base.execute("UPDATE profils SET seance = ? WHERE id = ?", (json.dumps(seance, ensure_ascii=False), profil["id"]))


def oublier_titre(base: sqlite3.Connection, chemin: str) -> None:
    """Le titre sort de la bibliothèque : sa reprise et sa date de « vu » s'effacent pour chaque profil. Ne valide pas."""
    base.execute("DELETE FROM suivis WHERE profil IN (SELECT id FROM profils) AND chemin = ?", (chemin,))
    vus.oublier_titre(base, chemin)


# --- Code parental : il garde la sortie d'un profil enfant et la page des profils ---

def _empreinte(code: str, sel: str) -> str:
    return hashlib.sha256((sel + code).encode()).hexdigest()


def code_valable(code: str) -> bool:
    return len(code) == CHIFFRES_DU_CODE and code.isdigit()


def a_un_code(base: sqlite3.Connection) -> bool:
    return base.execute("SELECT 1 FROM code_parental").fetchone() is not None


def poser_code(base: sqlite3.Connection, code: str) -> None:
    """Enregistre le code, ou l'efface si on donne une chaîne vide.

    Seule son empreinte est gardée. Quatre chiffres n'arrêtent que des enfants : quelqu'un qui ouvre la
    base retrouverait le code par essais, ce n'est pas un secret au sens fort.
    """
    if code and not code_valable(code):
        raise ErreurProfil(tr("profils", "Le code fait {} chiffres.").format(CHIFFRES_DU_CODE))
    base.execute("DELETE FROM code_parental")
    if code:
        sel = secrets.token_hex(8)
        base.execute("INSERT INTO code_parental VALUES (?, ?)", (sel, _empreinte(code, sel)))
    base.commit()


class GardeDuCode:
    """Le frein du code parental : compte les codes faux et dit combien de temps attendre avant le prochain essai.

    Tenu en mémoire : relancer Mire le remet à zéro, mais relancer coûte plus de temps qu'attendre.
    """

    def __init__(self, horloge=time.monotonic) -> None:
        self._horloge = horloge
        self._faux = 0
        self._ferme_jusqu_a = 0.0
        self._attente_s = PREMIERE_ATTENTE_S

    def attente(self) -> int:
        """Secondes à attendre avant le prochain essai ; 0 si le pavé est ouvert."""
        reste = self._ferme_jusqu_a - self._horloge()
        return math.ceil(reste) if reste > 0 else 0

    def noter(self, juste: bool) -> None:
        """À appeler après chaque code examiné. Un code juste remet le frein à zéro."""
        if juste:
            self._faux, self._attente_s = 0, PREMIERE_ATTENTE_S
            return
        self._faux += 1
        if self._faux >= CODES_FAUX_TOLERES:
            self._faux = 0
            self._ferme_jusqu_a = self._horloge() + self._attente_s
            self._attente_s = min(2 * self._attente_s, ATTENTE_MAX_S)


def code_juste(base: sqlite3.Connection, code: str) -> bool:
    """Vrai si le code est le bon, ou s'il n'y en a pas : sans code, rien n'est gardé."""
    ligne = base.execute("SELECT sel, empreinte FROM code_parental").fetchone()
    return ligne is None or secrets.compare_digest(_empreinte(code, ligne["sel"]), ligne["empreinte"])
