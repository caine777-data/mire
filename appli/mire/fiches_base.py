"""
Fiches en ligne : ce que la bibliothèque range en base quand une fiche (ou une saga) arrive de TMDB.

La recherche elle-même, par le réseau, est dans fiches.py ; ce module dit ce qui attend une fiche et range
le résultat dans les cartes, puis demande la relecture de l'affichage. La bibliothèque est passée en paramètre.
"""

import hashlib
import time
from pathlib import Path
from typing import TYPE_CHECKING

from mire.constantes import (
    A_FICHES_DE_FILM, FICHE_A_CHERCHER, FICHE_CHOISIE, FICHE_INTROUVABLE, FICHE_REFUSEE, FICHE_TROUVEE, PREFIXE_SERIE, RAYON_SERIES)
from mire.familles import FAMILLE_D_UN_FILM
from mire.langue import LANGUE_D_ORIGINE
from mire.noms import serie_du_dossier
from mire.series import nombre_d_episodes

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

UN_JOUR_S = 24 * 3600
REESSAYER_APRES_S = 7 * UN_JOUR_S       # une série introuvable peut arriver chez TMDB, ou être mieux cherchée par la Mire d'après


def sans_fiche(biblio: "Bibliotheque", avant: float, langue: str = LANGUE_D_ORIGINE) -> list[tuple[str, str, int, bool, int, bool]]:
    """Ce qui attend une fiche, ou dont la fiche date d'avant l'instant donné, ou a été demandée dans une autre langue.

    Rend (cible, titre, année, est une série, identifiant, choisie à la main). L'identifiant vient d'un choix fait à la
    main, qui se redemande tel quel, d'une fiche à redire dans une autre langue, ou du dossier de la série
    (« Andromeda (2000) {tmdb-2985} ») ; 0 sinon, et le titre est cherché. Films et séries seulement ; une série ne donne qu'une recherche, sous la cible « serie:Nom ». Une fiche
    refusée n'est jamais redemandée.
    """
    # Un titre introuvable n'attend pas la nouvelle langue : il a déjà été cherché dans les deux. Le redemander coûterait des
    # milliers de recherches à chaque changement (791 films sur la base de Cédric, une dizaine de demandes chacun).
    attente = (f"(fiche_etat = {FICHE_A_CHERCHER} OR (fiche_etat IN ({FICHE_TROUVEE}, {FICHE_INTROUVABLE}, {FICHE_CHOISIE}) AND fiche_le < :avant) "
               f"OR (fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE}) AND fiche_langue != :langue))")
    # Une fiche rangée avant que Mire ne garde son titre est redemandée une fois, pour le recevoir.
    sans_titre = f"(fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE}) AND titre_fiche = '')"
    # Seule la langue a changé : le film est déjà reconnu, sa fiche se redemande par son numéro, sans risque de se tromper.
    # De même une fiche sans date : la restauration sur un autre poste l'efface pour retrouver la jaquette (sauvegarde_base.py),
    # et noter_fiche ne la pose pas quand la jaquette n'est pas arrivée.
    a_redire = f"CASE WHEN fiche_etat = {FICHE_TROUVEE} AND (fiche_langue != :langue OR fiche_le = 0) THEN fiche_id ELSE 0 END"
    films = biblio._base.execute(f"SELECT chemin, titre, annee, fiche_etat, {a_redire} AS a_redire, fiche_id FROM presents WHERE {A_FICHES_DE_FILM} AND ({attente} OR {sans_titre})",
                                 {"avant": avant, "langue": langue})
    cibles = [(f["chemin"], f["titre"], f["annee"], False, f["fiche_id"] if f["fiche_etat"] == FICHE_CHOISIE else f["a_redire"], f["fiche_etat"] == FICHE_CHOISIE)
              for f in films]
    # Tous les épisodes d'une série portent la même fiche : un seul suffit à la décrire.
    # Une série introuvable n'attend pas des mois : un essai par semaine, et par jour si son dossier donne l'identifiant.
    maintenant = time.time()
    attente = f"({attente} OR (fiche_etat = {FICHE_INTROUVABLE} AND fiche_le < {maintenant - REESSAYER_APRES_S:.0f}))"
    series = biblio._base.execute(f"SELECT serie, MIN(chemin) AS chemin, MAX({a_redire}) AS a_redire, "
                                f"MAX({attente}) AS attend FROM presents WHERE rayon = :rayon AND serie != '' AND ({attente} OR (fiche_etat = {FICHE_INTROUVABLE} "
                                "AND fiche_le < :hier)) GROUP BY serie", {"avant": avant, "langue": langue, "rayon": RAYON_SERIES, "hier": maintenant - UN_JOUR_S})
    # Un épisode arrivé depuis attend seul : ce que l'utilisateur a décidé pour la série se lit sur les autres. Sans cela,
    # la recherche par le titre remplaçait la fiche qu'il avait choisie, ou en rendait une à la série dont il l'avait retirée.
    decidees = {s["serie"]: s for s in biblio._base.execute(
        f"SELECT serie, MAX(fiche_etat) AS etat, MAX(fiche_id) AS identifiant FROM medias WHERE rayon = ? AND serie != '' "
        f"AND fiche_etat IN ({FICHE_CHOISIE}, {FICHE_REFUSEE}) GROUP BY serie", (RAYON_SERIES,))}
    for s in series:
        decidee = decidees.get(s["serie"])
        if decidee is not None and decidee["etat"] == FICHE_REFUSEE:
            continue
        choisie = decidee is not None
        dossier = None if choisie else serie_du_dossier(s["chemin"])
        identifiant = decidee["identifiant"] if choisie else s["a_redire"] or (dossier[2] if dossier else 0)
        if s["attend"] or identifiant:
            cibles.append((PREFIXE_SERIE + s["serie"], s["serie"], 0, True, identifiant, choisie))
    return cibles


def titres_sans_fiche(biblio: "Bibliotheque", rayon: str = "") -> list[dict]:
    """Les films et les séries que la recherche n'a pas reconnus, pour la page « Sans fiche » ; d'un seul rayon s'il est donné.

    « fichier » rappelle d'où vient le titre lu : c'est souvent le nom du fichier qui explique l'échec.
    """
    films = biblio._base.execute(f"SELECT chemin, titre, annee FROM presents WHERE {A_FICHES_DE_FILM} AND fiche_etat = ? AND (? = '' OR rayon = ?) "
                               "ORDER BY titre COLLATE NOCASE", (FICHE_INTROUVABLE, rayon, rayon))
    series = biblio._base.execute("SELECT serie, COUNT(*) AS episodes FROM presents WHERE rayon = ? AND serie != '' AND fiche_etat = ? "
                                "GROUP BY serie ORDER BY serie COLLATE NOCASE", (RAYON_SERIES, FICHE_INTROUVABLE)) if rayon in ("", RAYON_SERIES) else []
    liste = [{"cible": f["chemin"], "titre": f["titre"], "annee": f["annee"], "serie": False, "fichier": Path(f["chemin"]).name} for f in films]
    return liste + [{"cible": PREFIXE_SERIE + s["serie"], "titre": s["serie"], "annee": 0, "serie": True,
                     "fichier": nombre_d_episodes(s["episodes"])} for s in series]


def image_tiree(biblio: "Bibliotheque", chemin: str) -> str:
    """L'image que la sonde a tirée de la vidéo, si elle existe encore ("" sinon)."""
    image = biblio._dossier_vignettes / (hashlib.sha1(chemin.encode()).hexdigest() + ".jpg")
    return str(image) if image.exists() else ""


def noter_fiche(biblio: "Bibliotheque", cible: str, fiche: dict) -> None:
    """Range le résultat d'une recherche. La jaquette trouvée ne remplace jamais celle que l'utilisateur a posée."""
    etat = fiche["etat"]
    if etat in (FICHE_CHOISIE, FICHE_REFUSEE):
        # Un nouveau choix se date, pour les autres postes ; le rafraîchissement d'une fiche déjà choisie n'en est pas un.
        ou, qui = ("rayon = ? AND serie = ?", (RAYON_SERIES, cible[len(PREFIXE_SERIE):])) if cible.startswith(PREFIXE_SERIE) else ("chemin = ? AND rayon != ?", (cible, RAYON_SERIES))
        biblio._base.execute(f"UPDATE medias SET fiche_choisie_le = ? WHERE {ou} AND (fiche_etat != ? OR (fiche_etat = {FICHE_CHOISIE} AND fiche_id != ?))",
                             (time.time(), *qui, etat, fiche.get("identifiant", 0)))
    # Une fiche sans date se redemande par son numéro à la prochaine relance (voir sans_fiche) : c'est ce qu'il faut à celle
    # dont la jaquette n'est pas arrivée. Datée d'aujourd'hui, elle restait cinq mois sans image.
    datee_du = 0 if fiche.get("image_manquee") else time.time()
    valeurs = (etat, fiche.get("identifiant", 0), datee_du, fiche.get("resume", ""), fiche.get("genres", ""), fiche.get("langue", ""),
               fiche.get("fiche_langue", LANGUE_D_ORIGINE))
    if cible.startswith(PREFIXE_SERIE):
        affiche = fiche.get("affiche", "")
        # Sans nouvelle jaquette (téléchargement manqué), on garde celle qu'on avait. Sauf après un choix ou un refus
        # fait à la main : celle qu'on avait était alors celle de la mauvaise fiche.
        garder = 0 if etat in (FICHE_CHOISIE, FICHE_REFUSEE) else 1
        # L'année de la série est répétée sur ses épisodes, comme sa jaquette : les filtres du rayon s'y appuient.
        # Une fiche sans année laisse celle qu'on avait.
        annee = int(fiche.get("annee", 0))
        biblio._base.execute("UPDATE medias SET fiche_etat = ?, fiche_id = ?, fiche_le = ?, resume = ?, genres = ?, langue = ?, fiche_langue = ?, "
                           "affiche_serie = CASE WHEN ? = '' AND ? = 1 THEN affiche_serie ELSE ? END, "
                           "annee = CASE WHEN ? > 0 THEN ? ELSE annee END WHERE rayon = ? AND serie = ?",
                           (*valeurs, affiche, garder, affiche, annee, annee, RAYON_SERIES, cible[len(PREFIXE_SERIE):]))
        biblio._valider_bientot()
        biblio._relecture_fiches.demander()
        biblio.ficheNotee.emit()
        return
    lire_famille = f"SELECT {FAMILLE_D_UN_FILM} FROM medias WHERE chemin = ?"
    ligne = biblio._base.execute("SELECT affiche, vignette, titre, fiche_id, saga_id, rayon, fiche_etat FROM medias WHERE chemin = ?", (cible,)).fetchone()
    # Une demande partie avant que l'utilisateur ne range ce film parmi les épisodes, ou n'en choisisse la fiche, n'a plus d'objet.
    if ligne is None or ligne["rayon"] == RAYON_SERIES or (ligne["fiche_etat"] == FICHE_CHOISIE and etat in (FICHE_TROUVEE, FICHE_INTROUVABLE)):
        return
    famille = biblio._base.execute(lire_famille, (cible,)).fetchone()[0]
    image = ligne["vignette"]
    if not ligne["affiche"]:
        if fiche.get("affiche"):
            image = fiche["affiche"]
        elif etat in (FICHE_CHOISIE, FICHE_REFUSEE):
            # La jaquette en place était celle de la mauvaise fiche : on revient à l'image de la vidéo.
            image = image_tiree(biblio, cible)
    # Le titre de la fiche ne vaut que pour une fiche trouvée ou choisie : refusée ou introuvable, le nom du fichier reprend la main.
    # Une fiche sans titre garde celui du fichier : la colonne n'est jamais vide quand la fiche est là, ce qui
    # évite de la redemander à chaque lancement (voir sans_fiche).
    titre_fiche = (fiche.get("titre") or ligne["titre"]) if etat in (FICHE_TROUVEE, FICHE_CHOISIE) else ""
    # Saga : celle de la fiche. Une fiche trouvée qui n'en dit rien la laisse « pas encore demandée » (voir sans_saga) ;
    # sans fiche, le film n'est d'aucune saga.
    a_une_fiche = etat in (FICHE_TROUVEE, FICHE_CHOISIE)
    saga_id = fiche.get("saga_id") if a_une_fiche else 0
    biblio._base.execute("UPDATE medias SET fiche_etat = ?, fiche_id = ?, fiche_le = ?, resume = ?, genres = ?, langue = ?, fiche_langue = ?, vignette = ?, "
                       "realisateur = ?, titre_fiche = ?, saga_id = ?, saga = ?, sortie = ? WHERE chemin = ?",
                       (*valeurs, image, fiche.get("realisateur", ""), titre_fiche, saga_id,
                        fiche.get("saga", "") if a_une_fiche else "", fiche.get("sortie", "") if a_une_fiche else "", cible))
    # Cette fiche est peut-être celle d'un film déjà rangé (deux versions), ou ne l'est plus (fiche corrigée).
    # Un film qui n'avait pas de fiche (0) n'était la version d'aucun autre : chercher les « 0 » relisait toute la
    # musique et les vidéos perso, à chaque fiche d'une première recherche (27 ms à 92 000 titres).
    concernees = (ligne["fiche_id"], fiche.get("identifiant", 0)) if ligne["fiche_id"] else (fiche.get("identifiant", 0),)
    cartes_changees = any(concernees) and biblio._reunir_versions(concernees)
    biblio._valider_bientot()
    # Un film de saga peut faire apparaître sa carte : on relit sans chercher à le savoir. Le savoir
    # (sagas_montrees) lisait toute la table à chaque fiche ; la relecture, elle, est regroupée par la cadence.
    # L'ancienne saga compte aussi : une fiche refusée laissait sa carte de saga dans la grille.
    # Une fiche qui change la famille du film le fait changer d'onglet.
    if cartes_changees or saga_id or ligne["saga_id"] or biblio._base.execute(lire_famille, (cible,)).fetchone()[0] != famille:
        biblio._relecture_fiches.demander()
    else:
        biblio._rafraichir_media(cible)
    biblio.ficheNotee.emit()


def garder_la_fiche(biblio: "Bibliotheque", cible: str, langue: str) -> None:
    """TMDB n'a plus cette fiche choisie à la main : elle reste telle quelle, datée d'aujourd'hui, et ne se redemande plus avant des mois."""
    ou, qui = ("rayon = ? AND serie = ?", (RAYON_SERIES, cible[len(PREFIXE_SERIE):])) if cible.startswith(PREFIXE_SERIE) else ("chemin = ?", (cible,))
    # Sans titre de fiche, un film est redemandé à chaque lancement (voir sans_fiche) : celui du fichier en tient lieu.
    biblio._base.execute(f"UPDATE medias SET fiche_le = ?, fiche_langue = ?, titre_fiche = CASE WHEN titre_fiche = '' THEN titre ELSE titre_fiche END "
                         f"WHERE {ou} AND fiche_etat = {FICHE_CHOISIE}", (time.time(), langue, *qui))
    biblio._valider_bientot()


def sans_saga(biblio: "Bibliotheque") -> list[tuple[str, int]]:
    """Les films qui ont une fiche mais dont la saga n'a jamais été demandée : (chemin, identifiant TMDB).

    Ce sont les fiches rangées avant que Mire ne garde les sagas ; les nouvelles la reçoivent avec la fiche.
    """
    films = biblio._base.execute(f"SELECT chemin, fiche_id FROM presents WHERE {A_FICHES_DE_FILM} AND fiche_id > 0 "
                               f"AND fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE}) AND saga_id IS NULL")
    return [(f["chemin"], f["fiche_id"]) for f in films]


def noter_saga(biblio: "Bibliotheque", chemin: str, saga: dict) -> None:
    """Range la saga d'un film et sa date de sortie (voir fiches.saga_de) ; « saga_id » nul : il n'en a pas."""
    biblio._base.execute("UPDATE medias SET saga_id = ?, saga = ?, sortie = ? WHERE chemin = ?",
                       (saga.get("saga_id", 0), saga.get("saga", ""), saga.get("sortie", ""), chemin))
    biblio._valider_bientot()
    if saga.get("saga_id"):
        biblio._relecture_fiches.demander()
    biblio.ficheNotee.emit()
