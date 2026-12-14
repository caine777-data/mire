"""
Partage de la bibliothèque sur le réseau local : ce que le serveur montre à un téléphone ou une tablette.

Première brique du serveur léger. Ce module dresse les listes (rayons, titres, séries, fiche d'un
titre) à partir de la base, et retrouve le fichier d'un titre par sa clé. Il ne connaît ni HTTP
ni l'interface : le serveur (telecommande.py) l'appelle sur le fil qui possède la base.

Un titre est désigné sur le réseau par sa clé, l'empreinte SHA-1 de son chemin : c'est déjà le
nom de sa vignette, elle ne change pas tant que le fichier ne bouge pas, et aucun chemin venu du
réseau ne sert jamais à ouvrir un fichier.
"""

import hashlib
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path

from mire import categories

ENCRE_PAR_DEFAUT = "gris"
RAYON_SERIES = "Séries"
GENRE_RADIO = "radio"           # un flux en ligne : rien à servir depuis ce poste
LIGNES_MAX = 3000               # au-delà, un téléphone peine à afficher la liste ; le filtre de la page fait le reste
SEUIL_REPRISE_S = 30            # en dessous, on repart du début (même seuil que la bibliothèque)
LONGUEUR_CLE = 40               # une empreinte SHA-1 en hexadécimal
RELEVE_DELAI_MIN_S = 5          # entre deux relevés provoqués par des clés inconnues (voir Partage.chemin_de)
SEPARATEUR_POSITION = "|"

COLONNES = "chemin, titre, sous_titre, rayon, genre, duree, position, vu, vignette, annee, serie, saison, episode"


def cle_de(chemin: str) -> str:
    """La clé d'un titre : l'empreinte de son chemin."""
    return hashlib.sha1(chemin.encode()).hexdigest()


def _minutes_dites(secondes: float) -> str:
    minutes = round(secondes / 60)
    if minutes < 60:
        return f"{max(1, minutes)} min"
    return f"{minutes // 60} h {minutes % 60:02d}"


def _ligne(e: sqlite3.Row, encres: dict[str, str]) -> dict:
    """Un titre tel que la page le montre dans une liste. « encres » : celle de chaque rayon (categories.encres)."""
    if e["serie"]:
        precision = f"Saison {e['saison']} · épisode {e['episode']}" if e["episode"] else e["sous_titre"]
    else:
        # Le sous-titre d'un film est souvent son année : on ne la dit pas deux fois.
        annee = str(e["annee"]) if e["annee"] and e["genre"] == "video" and str(e["annee"]) not in e["sous_titre"] else ""
        precision = " · ".join(p for p in (annee, e["sous_titre"]) if p)
    if e["duree"]:
        precision = " · ".join(p for p in (precision, _minutes_dites(e["duree"])) if p)
    commence = e["duree"] > 0 and e["position"] > SEUIL_REPRISE_S
    return {
        "id": e["chemin"], "cle": cle_de(e["chemin"]), "titre": e["titre"], "precision": precision,
        "encre": encres.get(e["rayon"], ENCRE_PAR_DEFAUT), "genre": "audio" if e["genre"] == "audio" else "video",
        "image": bool(e["vignette"]), "part": round(100 * e["position"] / e["duree"]) if commence else 0, "vu": bool(e["vu"]),
    }


def rayons(base: sqlite3.Connection) -> list[dict]:
    """Les rayons qui ont au moins un titre présent, avec leur nombre de titres."""
    comptes = dict(base.execute("SELECT rayon, COUNT(*) FROM presents WHERE genre != ? GROUP BY rayon", (GENRE_RADIO,)).fetchall())
    # Les catégories personnelles y sont, à leur place dans la colonne et avec l'encre qu'elles ont reprise.
    encres = categories.encres(base)
    return [{"nom": nom, "encre": encres[nom], "nombre": comptes[nom]} for nom in categories.rayons_de_fichiers(base) if comptes.get(nom)]


def titres_du_rayon(base: sqlite3.Connection, rayon: str) -> list[dict]:
    """Les titres d'un rayon, dans l'ordre alphabétique (la musique : par artiste, album et piste)."""
    ordre = "artiste COLLATE NOCASE, album COLLATE NOCASE, piste, titre COLLATE NOCASE" if rayon == "Musique" else "titre COLLATE NOCASE"
    lignes = base.execute(f"SELECT {COLONNES} FROM presents WHERE rayon = ? AND genre != ? ORDER BY {ordre} LIMIT ?",
                          (rayon, GENRE_RADIO, LIGNES_MAX))
    encres = categories.encres(base)
    return [_ligne(e, encres) for e in lignes]


def series(base: sqlite3.Connection) -> list[dict]:
    """Les séries du rayon Séries : nom, nombre d'épisodes, et la clé d'un épisode pour l'image."""
    lignes = base.execute(
        "SELECT serie, COUNT(*) AS nombre, MIN(chemin) AS chemin FROM presents WHERE rayon = ? AND serie != '' "
        "GROUP BY serie ORDER BY serie COLLATE NOCASE", (RAYON_SERIES,))
    return [{"nom": e["serie"], "nombre": e["nombre"], "cle": cle_de(e["chemin"])} for e in lignes]


def episodes(base: sqlite3.Connection, serie: str) -> list[dict]:
    """Les épisodes d'une série, saison par saison."""
    lignes = base.execute(f"SELECT {COLONNES} FROM presents WHERE rayon = ? AND serie = ? ORDER BY saison, episode, titre COLLATE NOCASE LIMIT ?",
                          (RAYON_SERIES, serie, LIGNES_MAX))
    encres = categories.encres(base)
    return [_ligne(e, encres) for e in lignes]


class Partage:
    """Les réponses faites au réseau. S'utilise sur le fil qui possède la base, sauf mention contraire."""

    def __init__(self, base: sqlite3.Connection, noter_position: Callable[[str, float, float], None], ouvert: Callable[[], bool]) -> None:
        self._base = base
        self._noter_position = noter_position       # la bibliothèque : (chemin, position, durée)
        self._ouvert = ouvert                       # le réglage « partage », relu à chaque demande
        self._chemins: dict[str, str] = {}          # clé -> chemin, redressé quand une clé manque
        self._releve_le: float | None = None        # instant du dernier relevé ; None : aucun relevé valable
        self.horloge = time.monotonic               # remplaçable par les essais, pour ne pas attendre pour de vrai

    def oublier(self) -> None:
        """Vide le relevé des clés. À appeler quand ce qu'on a le droit de voir change (autre profil, base restaurée) :
        sans cela, une adresse retenue sous un profil adulte servirait encore le fichier au profil enfant."""
        self._chemins = {}
        self._releve_le = None      # le prochain accès relit aussitôt, sans attendre la fin du délai

    def chemin_de(self, cle: str) -> str:
        """Le chemin du titre qui porte cette clé ; vide si elle est inconnue ou si le fichier a disparu."""
        if len(cle) != LONGUEUR_CLE:
            return ""
        if cle not in self._chemins and self._releve_perime():
            # Clé inconnue : la bibliothèque a pu changer depuis le dernier relevé. On le refait, mais pas à chaque demande :
            # une page qui insiste sur une clé fausse (ou un titre disparu) relirait sinon toute la bibliothèque à chaque fois.
            # Rien n'avertit ce service d'un ajout dans la bibliothèque ; un délai court garde donc les nouveaux titres visibles.
            self._chemins = {cle_de(e["chemin"]): e["chemin"] for e in self._base.execute("SELECT chemin FROM presents WHERE genre != ?", (GENRE_RADIO,))}
            self._releve_le = self.horloge()
        return self._chemins.get(cle, "")

    def _releve_perime(self) -> bool:
        return self._releve_le is None or self.horloge() - self._releve_le >= RELEVE_DELAI_MIN_S

    def titre(self, cle: str) -> dict:
        """La fiche d'un titre : sa ligne, plus résumé, année, durée et point de reprise. Vide s'il n'existe plus."""
        chemin = self.chemin_de(cle)
        e = self._base.execute("SELECT * FROM presents WHERE chemin = ?", (chemin,)).fetchone() if chemin else None
        if e is None:
            return {}
        fiche = _ligne(e, categories.encres(self._base))
        fiche.update({"resume": e["resume"] or "", "annee": e["annee"], "duree": e["duree"],
                      "reprise": e["position"] if e["position"] > SEUIL_REPRISE_S and not e["vu"] else 0})
        return fiche

    def image_de(self, cle: str) -> str:
        """Le chemin de l'image d'un titre (affiche ou vignette) ; vide s'il n'en a pas."""
        chemin = self.chemin_de(cle)
        e = self._base.execute("SELECT vignette FROM presents WHERE chemin = ?", (chemin,)).fetchone() if chemin else None
        return e["vignette"] if e and e["vignette"] and Path(e["vignette"]).is_file() else ""

    def noter(self, texte: str) -> bool:
        """Range la position envoyée par la page (« clé|position|durée »). Faux si le message est mal formé."""
        morceaux = texte.split(SEPARATEUR_POSITION)
        if len(morceaux) != 3:
            return False
        try:
            position, duree = float(morceaux[1]), float(morceaux[2])
        except ValueError:
            return False
        chemin = self.chemin_de(morceaux[0])
        # NaN et infini passent float() : un lecteur de navigateur en rend avant de connaître la durée.
        if not chemin or not (0 <= position <= duree < float("inf")):
            return False
        self._noter_position(chemin, position, duree)
        return True

    def _fiche(self, cle: str) -> dict:
        fiche = self.titre(cle)
        return {"titre": fiche} if fiche else {}

    def fournisseurs(self) -> dict:
        """Ce que le serveur peut demander, sous la forme qu'il attend (texte reçu -> réponse).

        Partage éteint : rien ne sort. Seule la liste des rayons répond, vide et marquée « ferme »,
        pour que la page puisse dire pourquoi.
        """
        ouverts = {
            "rayons": lambda _texte: {"rayons": rayons(self._base)},
            "rayon": lambda texte: {"series": series(self._base)} if texte == RAYON_SERIES else {"titres": titres_du_rayon(self._base, texte)},
            "serie": lambda texte: {"titres": episodes(self._base, texte)},
            "titre": self._fiche,
            "position": lambda texte: {"notee": self.noter(texte)},
            # Ces deux-là ne servent qu'au serveur lui-même, pour /media et /vignette.
            "fichier": lambda cle: {"chemin": self.chemin_de(cle)},
            "image": lambda cle: {"chemin": self.image_de(cle)},
        }
        fermes = {"rayons": {"rayons": [], "ferme": True}}

        def garder(quoi: str, fournisseur: Callable[[str], dict]) -> Callable[[str], dict]:
            return lambda texte: fournisseur(texte) if self._ouvert() else fermes.get(quoi, {})

        return {quoi: garder(quoi, fournisseur) for quoi, fournisseur in ouverts.items()}
