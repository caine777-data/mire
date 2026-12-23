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

from mire import albums, categories, familles, sagas

ENCRE_PAR_DEFAUT = "gris"
RAYON_SERIES = "Séries"
RAYON_MUSIQUE = "Musique"
RAYONS_SANS_SAGA = ("Séries", "Vidéos perso", "Musique")    # tout autre rayon reçoit des fiches de film, donc des sagas
GENRE_RADIO = "radio"           # un flux en ligne : rien à servir depuis ce poste
LIGNES_MAX = 3000               # au-delà, un téléphone peine à afficher la liste ; le filtre de la page fait le reste
SEUIL_REPRISE_S = 30            # en dessous, on repart du début (même seuil que la bibliothèque)
LONGUEUR_CLE = 40               # une empreinte SHA-1 en hexadécimal
RELEVE_DELAI_MIN_S = 5          # entre deux relevés provoqués par des clés inconnues (voir Partage.chemin_de)
SEPARATEUR_POSITION = "|"
SEPARATEUR_FAMILLE = "\n"       # « rayon, saut de ligne, famille » : le nom d'une catégorie peut contenir tout le reste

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


def _nombre_dit(nombre: int, singulier: str, pluriel: str) -> str:
    return f"{nombre} {singulier if nombre == 1 else pluriel}"


def lire_albums(base: sqlite3.Connection) -> list[dict]:
    """Les cartes d'albums lues dans la base : le repli d'un service qui n'a pas la liste gardée par la bibliothèque."""
    return albums.regrouper([dict(e) for e in base.execute(
        "SELECT chemin, titre, artiste, album, annee, piste, vignette, duree, vu, rayon FROM presents WHERE rayon = ? AND +genre = 'audio'",
        (RAYON_MUSIQUE,))])


def lignes_d_albums(cartes: list[dict]) -> list[dict]:
    """La musique en albums, comme sur le poste (audit designer 0.65, I13) : un album par dossier.

    Une liste de 3 000 morceaux à plat ne se parcourt pas au pouce. L'image d'un album est celle du premier de ses
    morceaux qui en a une ; sans image, la page dessine une mini-mire à l'encre du rayon.
    """
    lignes = []
    for carte in cartes[:LIGNES_MAX]:
        image = carte["image_de"]
        precision = " · ".join(p for p in (carte["sous_titre"], _nombre_dit(carte["nombre"], "morceau", "morceaux")) if p)
        lignes.append({"album": carte["chemin"][len(albums.PREFIXE):], "titre": carte["titre"], "precision": precision,
                       "cle": cle_de(image) if image else "", "image": bool(image)})
    return lignes


def morceaux_de_l_album(base: sqlite3.Connection, dossier: str) -> list[dict]:
    """Les morceaux d'un album (un dossier), dans l'ordre de leurs pistes."""
    # Écrit comme l'index medias_album_norm (voir schema.INDEX) : sans lui, toute la table était parcourue.
    lignes = [e for e in base.execute(f"SELECT {COLONNES}, piste FROM presents WHERE rayon = ? AND genre = 'audio' "
                                      "AND replace(chemin, '/', '\\') BETWEEN ? AND ?", (RAYON_MUSIQUE, *albums.sous_le_dossier(dossier)))
              if albums.dossier_de(e["chemin"]) == dossier]
    lignes.sort(key=lambda e: albums.ordre_des_pistes(dict(e)))
    encres = categories.encres(base)
    return [_ligne(e, encres) for e in lignes[:LIGNES_MAX]]


def _titres_avec_sagas(base: sqlite3.Connection, rayon: str, famille: str) -> list[dict]:
    """Les titres d'un rayon de films, une saga possédée en deux films ou plus tenant en une seule ligne, comme sur le poste."""
    de_la_famille, valeurs = familles.condition(rayon, famille)
    lignes = base.execute(f"SELECT {COLONNES}, saga_id, saga, sortie FROM presents WHERE rayon = ? AND genre != ?{de_la_famille} ORDER BY titre COLLATE NOCASE",
                          (rayon, GENRE_RADIO, *valeurs)).fetchall()
    par_saga: dict[int, list[sqlite3.Row]] = {}
    for e in lignes:
        if e["saga_id"]:
            par_saga.setdefault(e["saga_id"], []).append(e)
    montrees = {saga_id: sorted(films, key=sagas.cle_de_sortie) for saga_id, films in par_saga.items() if len(films) >= sagas.FILMS_MIN}
    encres = categories.encres(base)
    sortie = [_ligne(e, encres) for e in lignes if e["saga_id"] not in montrees]
    for saga_id, films in montrees.items():
        premier = next((f for f in films if f["vignette"]), films[0])
        sortie.append({"saga": str(saga_id), "titre": sagas.nom_propre(films[0]["saga"]), "precision": f"Saga · {len(films)} films",
                       "cle": cle_de(premier["chemin"]), "image": bool(premier["vignette"]), "encre": encres.get(rayon, ENCRE_PAR_DEFAUT)})
    sortie.sort(key=lambda ligne: ligne["titre"].casefold())
    return sortie[:LIGNES_MAX]


def films_de_la_saga(base: sqlite3.Connection, saga: str) -> list[dict]:
    """Les films possédés d'une saga, dans l'ordre de leur sortie, chacun avec sa place (« Saga · 2 sur 4 »)."""
    if not saga.isdigit():
        return []
    films = sorted(base.execute(f"SELECT {COLONNES}, saga_id, sortie FROM presents WHERE saga_id = ? AND rayon NOT IN (?, ?, ?)",
                                (int(saga), *RAYONS_SANS_SAGA)).fetchall(), key=sagas.cle_de_sortie)
    encres = categories.encres(base)
    lignes = []
    for rang, e in enumerate(films, 1):
        ligne = _ligne(e, encres)
        ligne["precision"] = " · ".join(p for p in (f"{rang} sur {len(films)}", ligne["precision"]) if p)
        lignes.append(ligne)
    return lignes


def rayon_demande(base: sqlite3.Connection, texte: str, cartes_d_albums: Callable[[], list[dict]] | None = None) -> dict:
    """La réponse à la page : le contenu du rayon, avec ses onglets et celui qui est ouvert.

    « texte » : le rayon, puis la famille voulue. Famille vide, inconnue ou vidée depuis : le premier onglet, comme sur
    le poste. Sans séparateur, c'est une page ouverte avant cette version : elle reçoit tout le rayon et n'a pas d'onglets.
    """
    rayon, separateur, voulue = texte.partition(SEPARATEUR_FAMILLE)
    if not separateur:
        return contenu_du_rayon(base, rayon, cartes_d_albums)
    # Ni « À ranger » (on ne corrige pas du téléphone), ni les vidéos sans série : la page ne montre que des séries.
    onglets = familles.onglets(rayon, familles.compter(base, rayon), 0)
    cles = [o["cle"] for o in onglets]
    ouverte = voulue if voulue in cles else cles[0] if cles else ""
    return contenu_du_rayon(base, rayon, cartes_d_albums, ouverte) | {"familles": onglets, "famille": ouverte}


def contenu_du_rayon(base: sqlite3.Connection, rayon: str, cartes_d_albums: Callable[[], list[dict]] | None = None, famille: str = "") -> dict:
    """Ce que la page montre en ouvrant un rayon : des séries, des albums, ou des titres (sagas comprises).

    « famille » : n'en garder qu'une (voir familles.py) ; vide ou « tout » : le rayon entier.

    « cartes_d_albums » : les albums déjà faits par la bibliothèque, pour ne pas relire 80 000 morceaux pendant
    que le poste attend (1 s mesurée, audit expert 0.75.1, I3) ; sans elle, ils sont lus dans la base.
    """
    if rayon == RAYON_SERIES:
        return {"series": series(base, famille)}
    if rayon == RAYON_MUSIQUE:
        return {"albums": lignes_d_albums(cartes_d_albums() if cartes_d_albums else lire_albums(base))}
    if rayon in RAYONS_SANS_SAGA:
        return {"titres": titres_du_rayon(base, rayon)}
    return {"titres": _titres_avec_sagas(base, rayon, famille)}


def series(base: sqlite3.Connection, famille: str = "") -> list[dict]:
    """Les séries du rayon Séries : nom, nombre d'épisodes, et la clé d'un épisode pour l'image."""
    de_la_famille, valeurs = familles.condition(RAYON_SERIES, famille)
    lignes = base.execute(
        "SELECT serie, COUNT(*) AS nombre, MIN(chemin) AS chemin FROM presents WHERE rayon = ? AND serie != ''"
        f"{de_la_famille} GROUP BY serie ORDER BY serie COLLATE NOCASE", (RAYON_SERIES, *valeurs))
    return [{"nom": e["serie"], "nombre": e["nombre"], "cle": cle_de(e["chemin"])} for e in lignes]


def episodes(base: sqlite3.Connection, serie: str) -> list[dict]:
    """Les épisodes d'une série, saison par saison."""
    lignes = base.execute(f"SELECT {COLONNES} FROM presents WHERE rayon = ? AND serie = ? ORDER BY saison, episode, titre COLLATE NOCASE LIMIT ?",
                          (RAYON_SERIES, serie, LIGNES_MAX))
    encres = categories.encres(base)
    return [_ligne(e, encres) for e in lignes]


class Partage:
    """Les réponses faites au réseau. S'utilise sur le fil qui possède la base, sauf mention contraire."""

    def __init__(self, base: sqlite3.Connection, noter_position: Callable[[str, float, float], None], ouvert: Callable[[], bool],
                 cartes_d_albums: Callable[[], list[dict]] | None = None) -> None:
        self._base = base
        self._cartes_d_albums = cartes_d_albums     # la bibliothèque : ses albums gardés en mémoire (voir contenu_du_rayon)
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
            "rayon": lambda texte: rayon_demande(self._base, texte, self._cartes_d_albums),
            "serie": lambda texte: {"titres": episodes(self._base, texte)},
            "album": lambda texte: {"titres": morceaux_de_l_album(self._base, texte)},
            "saga": lambda texte: {"titres": films_de_la_saga(self._base, texte)},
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
