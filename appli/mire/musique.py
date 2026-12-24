"""
Musique : la liste des morceaux gardée en mémoire, ses stations maison, ses albums et la lignée d'un morceau.

Les règles pures sont dans albums.py, stations.py, guide.py et lignee.py ; ce module les applique à la base.
La liste des morceaux est lue une fois, relue en fond après le lancement, et partagée par tous les gestes musicaux.
La bibliothèque est passée en paramètre.
"""

import functools
import logging
import sqlite3
import threading
import time
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer, QUrl

from mire import albums, guide, lignee, stations
from mire.constantes import COLONNES, RAYON_MUSIQUE, SEPARATEUR_NOMS
from mire.langue import tr

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

journal = logging.getLogger(__name__)

# Colonnes des morceaux gardés en mémoire (voir _morceaux) : celles des cartes, des albums, des stations et de la lignée.
COLONNES_MORCEAUX = (*COLONNES, "artiste", "album", "annee", "piste", "genres", "lectures", "lu_le")
# Liste des morceaux relue en fond après le lancement (décision de Cédric, 2026-12-18) : quelques secondes après la
# première image, pour ne pas disputer le verrou de Python au rendu ni à la composition des chaînes ; de nouveau si
# la base a bougé pendant la lecture, au plus trois fois.
DELAI_PRECHARGEMENT_MS = 3000
ESSAIS_PRECHARGEMENT = 3


def lire_morceaux(base: sqlite3.Connection) -> list[dict]:
    """Tous les morceaux visibles (vue « presents »), au format que gardent stations, fond du Guide, lignée et albums.

    Sert au fil d'interface (Bibliotheque._morceaux) comme au fil de préchargement, chacun par sa connexion :
    la même requête des deux côtés, donc la même liste.
    """
    # « +genre » écarte l'index medias_album_norm : pour lire tous les morceaux, il ferait sauter d'une ligne à l'autre
    # du fichier au lieu de le lire d'un trait, et changerait leur ordre.
    curseur = base.execute(f"SELECT {', '.join(COLONNES_MORCEAUX)} FROM presents WHERE +genre = 'audio'")
    curseur.row_factory = None
    return [dict(zip(COLONNES_MORCEAUX, ligne)) for ligne in curseur]


@functools.lru_cache(maxsize=4096)
def _genres_de(texte: str) -> tuple[str, ...]:
    """Les genres d'un morceau, tels que lignee.py les lit. Gardés en mémoire : la lignée découpe ceux de tout le
    rayon à chaque fournée, et une discothèque n'a que quelques centaines de textes de genres différents."""
    return tuple(genre for genre in texte.split(SEPARATEUR_NOMS) if genre)


def _morceau_de_lignee(ligne) -> dict:
    """Un morceau tel que lignee.py le lit, à partir d'une ligne de la base ou de la liste des morceaux."""
    return {"chemin": ligne["chemin"], "artiste": ligne["artiste"], "annee": ligne["annee"], "genres": _genres_de(ligne["genres"])}


def fournee_de_lignee(biblio: "Bibliotheque", chemin: str, deja: list[str]) -> tuple[dict | None, list[tuple[str, str]]]:
    """L'origine telle que lignee.py la lit (None si ce n'est pas un morceau visible) et la fournée qui suit « deja ».

    Les candidats sont les morceaux du même rayon : la lignée ne sort pas de ce qu'un profil enfant a le droit
    d'entendre, et ne mêle pas la musique à un rayon de livres lus ou de comptines.
    """
    ligne = biblio._base.execute("SELECT chemin, artiste, genres, annee, rayon FROM presents WHERE chemin = ? AND genre = 'audio'",
                               (chemin,)).fetchone()
    if ligne is None:
        return None, []
    origine = _morceau_de_lignee(ligne)
    if not lignee.peut_partir(origine):
        return origine, []
    # Seuls les morceaux qui partagent l'artiste ou un genre peuvent tomber dans un cercle (lignee.cles) : on ne
    # passe qu'eux à lignee.composer, dans leur ordre d'origine, ce qui garde la même fournée pour le même tirage.
    morceaux_, par_cle = candidats_de_lignee(biblio, ligne["rayon"])
    artiste, genres = lignee.cles(origine)
    rangs = set(par_cle.get(("artiste", artiste), ())) if artiste else set()
    for genre in genres:
        rangs.update(par_cle.get(("genre", genre), ()))
    candidats = [morceaux_[rang] for rang in sorted(rangs) if morceaux_[rang]["chemin"] != chemin]
    return origine, lignee.composer(origine, candidats, set(deja), biblio._hasard)


def candidats_de_lignee(biblio: "Bibliotheque", rayon: str) -> tuple[list[dict], dict[tuple[str, str], list[int]]]:
    """Les morceaux du rayon tels que lignee.py les lit, et leurs rangs par clé d'artiste et de genre.

    Gardés tant que la liste des morceaux est la même (_morceaux) : relire et comparer les 80 000 morceaux à
    chaque fournée et à chaque refus coûtait 0,2 s au clic (audit de rapidité 0.65, I4). La liste rendue par
    _morceaux est remplacée, jamais vidée, quand la base change : son identité suffit à dater ce calcul. On garde
    la liste elle-même et non son id() : une liste libérée peut laisser son adresse à la suivante.
    """
    source = morceaux_en_memoire(biblio)
    if biblio._cache_lignee is None or biblio._cache_lignee[0] is not source:
        biblio._cache_lignee = (source, {})
    par_rayon = biblio._cache_lignee[1]
    if rayon not in par_rayon:
        morceaux_ = [_morceau_de_lignee(autre) for autre in source if autre["rayon"] == rayon]
        par_cle: dict[tuple[str, str], list[int]] = {}
        for rang, morceau in enumerate(morceaux_):
            artiste, genres = lignee.cles(morceau)
            if artiste:
                par_cle.setdefault(("artiste", artiste), []).append(rang)
            for genre in genres:
                par_cle.setdefault(("genre", genre), []).append(rang)
        par_rayon[rayon] = (morceaux_, par_cle)
    return par_rayon[rayon]


def suite_de_lignee(biblio: "Bibliotheque", chemin: str, deja: list) -> list[dict]:
    """La fournée suivante de la lignée de ce morceau : des lignes {chemin, raison}. Vide : la lignée est épuisée.

    « deja » porte les chemins que cette lignée a déjà donnés : aucun morceau n'y passe deux fois.
    """
    _, fournee = fournee_de_lignee(biblio, chemin, [str(c) for c in deja])
    return [{"chemin": proche, "raison": raison} for proche, raison in fournee]


def refus_de_lignee(biblio: "Bibliotheque", chemin: str) -> str:
    """"" si une lignée peut partir de ce morceau ; sinon la raison, à montrer telle quelle à la place du bouton."""
    origine, fournee = fournee_de_lignee(biblio, chemin, [])
    if origine is None or fournee:
        return ""
    return lignee.refus(origine)


def morceaux_du_rayon(biblio: "Bibliotheque", dossier: str = "") -> list[dict]:
    """Les morceaux du rayon Musique que les filtres laissent passer, avec ce qu'il faut pour en faire des albums.

    Avec « dossier » (un album, tel que albums.dossier_de l'écrit) : ceux de ce dossier seulement. La base les
    retrouve par l'index medias_album_norm (les chemins rangés mêlent « / » et « \\ », l'index les unifie) : 0,1 ms,
    que la liste en mémoire soit à jour ou non.
    """
    conditions, valeurs = biblio._conditions_filtres()
    if not dossier and not conditions:
        return [m for m in morceaux_en_memoire(biblio) if m["rayon"] == RAYON_MUSIQUE]
    if dossier:
        conditions += " AND replace(chemin, '/', '\\') BETWEEN ? AND ?"
        valeurs = (*valeurs, *albums.sous_le_dossier(dossier))
    morceaux_ = [dict(m) for m in biblio._base.execute(
        f"SELECT {', '.join(COLONNES)}, artiste, album, annee, piste FROM presents "
        f"WHERE rayon = ? AND genre = 'audio'{conditions}", (RAYON_MUSIQUE, *valeurs))]
    # Les sous-dossiers passent la comparaison : seuls les morceaux du dossier lui-même font l'album.
    return [m for m in morceaux_ if albums.dossier_de(m["chemin"]) == dossier] if dossier else morceaux_


def pistes_ou_albums(biblio: "Bibliotheque") -> list[dict]:
    """La grille du rayon Musique : les albums, ou les pistes de l'album ouvert dans l'ordre du disque.
    Les stations n'y sont plus : elles ont leur rangée au-dessus (voir stationsMusique)."""
    if not biblio._album_ouvert:
        return albums.regrouper(morceaux_du_rayon(biblio)) if biblio._conditions_filtres()[0] else albums_en_memoire(biblio)
    return sorted(morceaux_du_rayon(biblio, biblio._album_ouvert), key=albums.ordre_des_pistes)


def albums_en_memoire(biblio: "Bibliotheque") -> list[dict]:
    """Les albums du rayon Musique, sans filtre, gardés tant que la liste des morceaux est la même.

    La grille du poste et la page du téléphone les lisent : les refaire à chaque visite coûtait 0,3 s à 80 000
    morceaux, et le téléphone relisait en plus toute la base (audit expert 0.75.1, I3). Même règle que
    candidats_de_lignee : l'identité de la liste date le calcul. Les cartes sont partagées : ne pas les modifier.
    """
    source = morceaux_en_memoire(biblio)
    if biblio._cache_albums is None or biblio._cache_albums[0] is not source:
        biblio._cache_albums = (source, albums.regrouper([m for m in source if m["rayon"] == RAYON_MUSIQUE]))
    return list(biblio._cache_albums[1])


def montrer_album(biblio: "Bibliotheque", carte: str) -> None:
    """Ouvre un album (carte « album:<dossier> ») : ses pistes, dans l'ordre du disque."""
    biblio._rayon_affiche, biblio._recherche, biblio._saga_ouverte = RAYON_MUSIQUE, "", 0
    biblio._album_ouvert = carte.removeprefix(albums.PREFIXE)
    biblio._recharger_grille()


def fiche_album(biblio: "Bibliotheque", carte: str) -> dict:
    """Ce que l'en-tête d'un album affiche : nom, artiste, année, nombre de morceaux, durée, pochette."""
    dossier = carte.removeprefix(albums.PREFIXE)
    trouves = albums.regrouper(morceaux_du_rayon(biblio, dossier))
    if not trouves:
        return {}
    album = trouves[0]
    return {"nom": album["titre"], "artiste": album["sous_titre"], "annee": album["annee"], "nombre": album["nombre"],
            "duree": album["duree"], "vignette": QUrl.fromLocalFile(album["vignette"]).toString() if album["vignette"] else ""}


def stations_musique(biblio: "Bibliotheque") -> list[dict]:
    """Les stations maison, pour leur rangée en tête du rayon Musique : chemin de carte, nom, ligne."""
    return [{"chemin": s["chemin"], "titre": s["titre"], "ligne": s["morceaux"]}
            for s in stations_maison(biblio)]


def suivre_les_ecritures(biblio: "Bibliotheque") -> None:
    """Fait compter par SQLite toute écriture qui touche un morceau, dans biblio._version_audio.

    « total_changes » comptait aussi les films, les fiches et le journal des lectures : une rafale de fiches faisait
    relire 80 000 morceaux au geste musical suivant (audit expert 0.75.1, I3). Des déclencheurs plutôt qu'un
    compteur avancé à la main : une vingtaine d'endroits écrivent dans « medias », un seul oubli laisserait une
    liste périmée à l'écran. Déclencheurs TEMPORAIRES : propres à cette connexion, rien n'entre dans le fichier de
    la base, donc ni numéro de révision, ni gêne pour une Mire plus ancienne.
    """
    def noter() -> None:
        biblio._version_audio += 1

    # Dès qu'un déclencheur existe, SQLite tient un journal temporaire par ordre d'écriture ; sur disque, il décuplait
    # le temps d'ajout des morceaux (50 à 480 ms pour 10 000). À poser avant les déclencheurs : ce réglage vide le temporaire.
    biblio._base.execute("PRAGMA temp_store = MEMORY")
    biblio._base.create_function("mire_audio_change", 0, noter)
    for geste, condition in (("INSERT", "NEW.genre = 'audio'"), ("DELETE", "OLD.genre = 'audio'"),
                             ("UPDATE", "OLD.genre = 'audio' OR NEW.genre = 'audio'")):
        biblio._base.execute(f"CREATE TEMP TRIGGER IF NOT EXISTS mire_audio_{geste.lower()} AFTER {geste} ON main.medias "
                             f"WHEN {condition} BEGIN SELECT mire_audio_change(); END")


def morceaux_en_memoire(biblio: "Bibliotheque") -> list[dict]:
    """Tous les morceaux visibles (vue « presents »), gardés en mémoire tant qu'aucun morceau n'a changé.

    Stations, fond du Guide, lignée et albums du rayon Musique les lisent : relire 80 000 morceaux coûtait 0,4 s
    à chacun (audit de rapidité 0.65, I4). Toute écriture sur un morceau (sonde, parcours, marquage) fait avancer
    « _version_audio » (suivre_les_ecritures) et rend la liste périmée, relue à la demande suivante ; une fiche de
    film ou le journal des lectures n'y touchent pas. Exception : la position notée pendant une écoute, reportée
    sur place (_suivre_note_en_memoire). Les stations, qui gardent leur calcul tant que la liste est la même et que l'heure n'a pas tourné, voient donc un morceau écouté au plus une heure après. Une
    restauration (Connection.backup) et un changement de profil (vue refaite) changent ce que la vue montre sans
    passer par ces déclencheurs : ils oublient la liste eux-mêmes. Les lignes rendues sont partagées : ne pas les modifier.
    """
    if not morceaux_a_jour(biblio):
        biblio._cache_morceaux = (biblio._version_audio, lire_morceaux(biblio._base))
    return biblio._cache_morceaux[1]


def morceaux_a_jour(biblio: "Bibliotheque") -> bool:
    return biblio._cache_morceaux is not None and biblio._cache_morceaux[0] == biblio._version_audio


def precharger_apres(biblio: "Bibliotheque", fenetre) -> None:
    """Relit la liste des morceaux en fond, peu après la première image de la fenêtre.

    Sans cela, le premier geste musical (rayon Musique, station, Guide, lignée) relisait 80 000 morceaux sur le fil
    d'interface : 0,9 s de gel (audit de rapidité 0.65, I4, décision de Cédric du 2026-12-18). Après une écriture
    sur un morceau (sonde, parcours), la liste redevient périmée et le geste suivant la relit comme avant.
    """
    # Mise en file : frameSwapped est émis par le fil de rendu, la bibliothèque ne se touche que depuis le fil d'interface.
    fenetre.frameSwapped.connect(biblio._image_vue_pour_morceaux, Qt.ConnectionType.QueuedConnection)


def image_vue(biblio: "Bibliotheque") -> None:
    fenetre = biblio.sender()
    if fenetre is not None:
        # Une seule fois : ne pas faire passer du Python à chaque image (voir AGENTS.md, 0.18.1).
        fenetre.frameSwapped.disconnect(biblio._image_vue_pour_morceaux)
    if biblio._essais_prechargement == 0 and not biblio._lecture_morceaux_en_cours:
        QTimer.singleShot(DELAI_PRECHARGEMENT_MS, biblio._precharger_morceaux)


def precharger(biblio: "Bibliotheque") -> None:
    """Lance la lecture des morceaux dans un fil à part, par sa propre connexion en lecture seule."""
    if biblio._ferme or biblio._lecture_morceaux_en_cours or morceaux_a_jour(biblio):
        return
    biblio._essais_prechargement += 1
    # L'autre connexion ne voit que ce qui est validé : on valide d'abord, et le jalon dit l'état lu.
    biblio._valider()
    fichier = biblio._base.execute("PRAGMA database_list").fetchone()[2]
    biblio._lecture_morceaux_en_cours = True
    threading.Thread(target=biblio._lire_morceaux_en_fond, args=(fichier, biblio._version_audio, biblio._epoque_morceaux),
                     name="préchargement des morceaux", daemon=True).start()


def lire_en_fond(biblio: "Bibliotheque", fichier: str, jalon: int, epoque: int) -> None:
    """Dans le fil à part : rend la liste, ou None si la base n'a pas pu être lue (le geste la relira alors)."""
    try:
        # Le chemin tel quel, puis la lecture seule : même précaution que chaines._composer_en_fond.
        base = sqlite3.connect(fichier, timeout=10)
        try:
            base.execute("PRAGMA query_only = ON")
            morceaux = lire_morceaux(base)
        finally:
            base.close()
    except sqlite3.Error:
        journal.exception("Préchargement des morceaux impossible")
        morceaux = None
    biblio._morceaux_lus.emit((jalon, epoque, morceaux))


def recevoir(biblio: "Bibliotheque", resultat: tuple) -> None:
    """Retient la liste lue en fond si rien n'a changé depuis le jalon ; sinon réessaie plus tard, ou y renonce."""
    jalon, epoque, morceaux = resultat
    biblio._lecture_morceaux_en_cours = False
    if morceaux is None or biblio._ferme:
        return
    if jalon == biblio._version_audio and epoque == biblio._epoque_morceaux:
        if not morceaux_a_jour(biblio):
            biblio._cache_morceaux = (jalon, morceaux)
    elif biblio._essais_prechargement < ESSAIS_PRECHARGEMENT:
        QTimer.singleShot(DELAI_PRECHARGEMENT_MS, biblio._precharger_morceaux)


def suivre_note_en_memoire(biblio: "Bibliotheque", chemin: str) -> None:
    """Reporte dans le cache des morceaux la position que noterPosition vient d'écrire, sans relire les autres.

    La position est notée toutes les cinq secondes pendant une écoute : sans ce report, chaque note videra le
    cache et la lignée, demandée au changement de morceau, relirait toujours les 80 000 morceaux (0,9 s mesurée).
    Une note ne change qu'une ligne. Celle d'un film ne périme rien : il n'y a alors rien à reporter.
    """
    if morceaux_a_jour(biblio):
        return
    cle, morceaux = biblio._cache_morceaux
    ligne = biblio._base.execute("SELECT duree, position, vu, lu_le, lectures FROM medias WHERE chemin = ?", (chemin,)).fetchone()
    for morceau in morceaux:
        if morceau["chemin"] == chemin:
            if ligne is not None:
                # Une carte d'album porte la durée et le « vu » de ses morceaux : elle ne vaut plus s'ils changent.
                if (morceau["duree"], morceau["vu"]) != (ligne["duree"], ligne["vu"]):
                    biblio._cache_albums = None
                morceau.update(dict(ligne))
            break
    biblio._cache_morceaux = (biblio._version_audio, morceaux)


def oublier(biblio: "Bibliotheque") -> None:
    biblio._cache_morceaux = None
    biblio._epoque_morceaux += 1      # une liste lue en fond avant cet oubli ne vaut plus (voir _recevoir_morceaux)


def stations_maison(biblio: "Bibliotheque") -> list[dict]:
    """Une carte par station qui a de quoi jouer, en tête du rayon Musique."""
    return [{"chemin": stations.PREFIXE + s["cle"], "titre": s["nom"], "sous_titre": tr("musique", "Station · %n morceau(x)", "", s["nombre"]), "morceaux": tr("musique", "%n morceau(x)", "", s["nombre"]),
             "rayon": RAYON_MUSIQUE, "genre": "station", "duree": 0.0, "position": 0.0, "vu": False, "vignette": ""}
            for s in stations.composer(morceaux_en_memoire(biblio), time.time())]


def chemins_station(biblio: "Bibliotheque", carte: str) -> list[str]:
    """Les morceaux de la station dont on a ouvert la carte, dans un ordre tiré au sort à chaque ouverture."""
    return stations.chemins_de(carte.removeprefix(stations.PREFIXE), morceaux_en_memoire(biblio), time.time())


def fond_du_guide(biblio: "Bibliotheque") -> list[dict]:
    """Les morceaux du fond sonore du Guide (station « Détente »), mêlés : chemin, titre, artiste.

    Liste vide sans musique rangée, ou si la station n'a pas assez de morceaux : le Guide reste alors muet.
    """
    chemins = guide.chemins_du_fond(morceaux_en_memoire(biblio), time.time())
    if not chemins:
        return []
    marques = ",".join("?" * len(chemins))
    noms = {e["chemin"]: (e["titre"], e["artiste"] or "")
            for e in biblio._base.execute(f"SELECT chemin, titre, artiste FROM presents WHERE chemin IN ({marques})", chemins)}
    return [{"chemin": c, "titre": noms[c][0], "artiste": noms[c][1]} for c in chemins if c in noms]
