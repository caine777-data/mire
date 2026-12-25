"""
Rangement à la main : ce que l'utilisateur dit d'un titre quand Mire se trompe ou ne sait pas.

- `decrire` et `corriger` servent le panneau « Corriger » : ce que c'est (film, épisode, bonus), dans quelle famille, et
  si tout le dossier est pareil ;
- `a_ranger` compose la page « À ranger » : les vidéos des dossiers de séries que rien ne rattache à une série, réunies
  par réponse probable, pour répondre une fois et non fichier par fichier ;
- `annuler` défait la dernière correction.

Un choix est gardé dans la colonne « forme » du titre, et dans la table `regles_dossiers` quand il vaut pour un dossier :
ce qui y arrive ensuite le reçoit (`appliquer_regles`). Chacun porte la date du geste : les autres postes le reprennent
(voir rangement_partage.py). La bibliothèque est passée en paramètre : pas d'import circulaire.
"""

import re
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path, PureWindowsPath
from statistics import median
from typing import TYPE_CHECKING

from PySide6.QtCore import QUrl

from mire import bonus, categories, episodes, familles, fiches_base, profils, vus
from mire.constantes import (
    A_FICHES_DE_FILM, FICHE_A_CHERCHER, FICHE_CHOISIE, FICHE_INTROUVABLE, FICHE_REFUSEE, FIN_DE_PREFIXE, PREFIXE_SERIE,
    RAYON_FILMS, RAYON_PERSO, RAYON_SERIES, SOUS_DOSSIER)
from mire.langue import tr
from mire.noms import Identite, normaliser, titre_depuis_fichier, titre_et_annee
from mire.series import nombre_d_episodes, nombre_de_saisons

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

SCHEMA = """
-- Ce que l'utilisateur a dit d'un dossier entier. « dossier » finit par sa barre : « Films 2 » n'est pas dans « Films ».
CREATE TABLE IF NOT EXISTS regles_dossiers (
    dossier TEXT PRIMARY KEY, famille TEXT NOT NULL DEFAULT '', forme TEXT NOT NULL DEFAULT '', cible TEXT NOT NULL DEFAULT '',
    modifie REAL NOT NULL DEFAULT 0);
"""
# Une règle retirée reste, vide et datée : sans cette trace, la synchronisation la ferait revenir d'un autre poste.
COLONNES_REGLES = {"modifie": "REAL NOT NULL DEFAULT 0"}
FILM, EPISODE, BONUS, SERIE = "film", "episode", "bonus", "serie"
# Vidéos d'un dossier de séries que rien ne rattache à une série : ni numéro, ni voisins, ni réponse de l'utilisateur.
SANS_PLACE = f"rayon = '{RAYON_SERIES}' AND serie = '' AND genre = 'video' AND forme = ''"
DUREE_D_UN_FILM_S = 3600
ECART_DE_DUREE = 0.35       # à moins de 35 % de la durée habituelle des épisodes, une vidéo en est peut-être un
PART_D_UNE_SEULE_SERIE = 0.9     # un épisode égaré n'empêche pas de reconnaître le dossier d'une série
VIDEOS_MONTREES = 3         # images montrées par groupe
NOMS_MONTRES = 3            # noms de dossiers écrits en tête d'un groupe
CIBLES_MAX = 5
HORS_SAISON = 0
# Tout ce qu'une correction peut changer d'une ligne : c'est ce qu'« Annuler » rend. Ni la position ni « vu », qui ont pu avancer.
COLONNES_RENDUES = (
    "rayon", "titre", "sous_titre", "annee", "serie", "saison", "episode", "vignette", "affiche", "affiche_serie", "fiche_etat", "fiche_id", "fiche_le",
    "fiche_langue", "resume", "genres", "langue", "titre_fiche", "realisateur", "saga_id", "saga", "sortie", "bonus_de", "version_de", "versions", "version_choisie",
    "forme", "famille_choisie", "forme_le", "famille_le", "fiche_choisie_le")


# --- Dossiers ---

def _dossier_de(chemin: str) -> str:
    """Le dossier d'un fichier, barre finale comprise, écrit comme dans la base (les chemins y mêlent « / » et « \\ »)."""
    return chemin[:max(chemin.rfind("/"), chemin.rfind("\\")) + 1]


def _au_dessus(dossier: str) -> str:
    return _dossier_de(dossier[:-1])


def _nom(dossier: str) -> str:
    return PureWindowsPath(dossier).name or dossier


def _nom_lisible(dossier: str) -> str:
    """Le nom d'un dossier sans ses marques : « Goldorak (1975) {tmdb-46252} » se lit « Goldorak (1975) »."""
    return re.sub(r"\s*(?:\{[^}]*\}|\[[^\]]*\])", "", _nom(dossier)).strip() or _nom(dossier)


def _normal(chemin: str) -> str:
    return chemin.replace("/", "\\").rstrip("\\").casefold() + "\\"


def _bornes(dossier: str) -> tuple[str, str]:
    return dossier, dossier + FIN_DE_PREFIXE


def _sources(biblio: "Bibliotheque") -> list[str]:
    return [_normal(d["chemin"]) for d in biblio._base.execute("SELECT chemin FROM dossiers")]


def _titres_dans(biblio: "Bibliotheque", dossier: str) -> int:
    """Combien de films et de séries sous ce dossier ; une série compte pour un."""
    return biblio._base.execute(
        "SELECT COUNT(DISTINCT CASE WHEN serie != '' THEN 'serie:' || lower(serie) ELSE chemin END) FROM presents "
        f"WHERE {SOUS_DOSSIER} AND rayon IN (?, ?)", (*_bornes(dossier), RAYON_FILMS, RAYON_SERIES)).fetchone()[0]


def _dossier_d_ensemble(biblio: "Bibliotheque", chemins: list[str]) -> str:
    """Le dossier dont on peut dire « tout y est pareil » : celui qui contient ce titre et d'autres.

    Un film ou une série a souvent son propre dossier : on remonte d'un cran, sans sortir des dossiers donnés à Mire.
    Vide si les fichiers sont dispersés dans plusieurs dossiers donnés.
    """
    dossiers = [_dossier_de(c) for c in chemins]
    commun = dossiers[0] if dossiers else ""
    while commun and not all(d.startswith(commun) for d in dossiers):
        commun = _au_dessus(commun)
    sources = _sources(biblio)

    def permis(dossier: str) -> bool:
        return bool(dossier) and any(_normal(dossier).startswith(source) for source in sources)

    if not permis(commun):
        return ""
    if _titres_dans(biblio, commun) <= 1 and permis(_au_dessus(commun)):
        commun = _au_dessus(commun)
    return commun


def _regles(biblio: "Bibliotheque") -> dict[str, sqlite3.Row]:
    """Les règles par dossier, sans tenir compte des barres ni de la casse."""
    return {_normal(r["dossier"]): r for r in biblio._base.execute("SELECT * FROM regles_dossiers")}


def _regle_de(biblio: "Bibliotheque", chemin: str) -> sqlite3.Row | None:
    """La règle de famille qui vaut pour ce fichier : celle du dossier le plus proche."""
    regles, dossier = _regles(biblio), _dossier_de(chemin)
    while dossier:
        if (regle := regles.get(_normal(dossier))) and regle["famille"]:
            return regle
        dossier = _au_dessus(dossier)
    return None


def _recaler_regles(biblio: "Bibliotheque") -> None:
    """Réécrit le dossier d'une règle comme la base écrit aujourd'hui les chemins qu'il contient.

    Remplacer un dossier donné par celui qui le contient change les barres de ses chemins (« nas/Films » devient
    « nas\\Films ») : la règle ne trouvait plus aucun de ses titres. On ne cherche que pour celles-là, la recherche
    lit toute la base.
    """
    for dossier in [r["dossier"] for r in biblio._base.execute("SELECT dossier FROM regles_dossiers WHERE famille != '' OR forme != ''")]:
        if biblio._base.execute(f"SELECT 1 FROM presents WHERE {SOUS_DOSSIER} LIMIT 1", _bornes(dossier)).fetchone():
            continue
        # « _ » vaut n'importe quel caractère : barres, accents (LIKE ignore la casse des seules lettres sans accent) et jokers.
        motif = re.sub(r"[^A-Za-z0-9 .:()-]", "_", dossier) + "%"
        for (chemin,) in biblio._base.execute("SELECT chemin FROM presents WHERE chemin LIKE ?", (motif,)):
            if _normal(chemin[:len(dossier)]) == _normal(dossier):
                biblio._base.execute("UPDATE OR REPLACE regles_dossiers SET dossier = ? WHERE dossier = ?", (chemin[:len(dossier)], dossier))
                break


def appliquer_regles(biblio: "Bibliotheque") -> None:
    """Donne aux titres arrivés depuis ce que l'utilisateur a dit de leur dossier. Ne valide pas la base."""
    _recaler_regles(biblio)
    regles = biblio._base.execute("SELECT * FROM regles_dossiers ORDER BY length(dossier)").fetchall()
    # Du plus large au plus précis : la règle d'un sous-dossier l'emporte sur celle du dossier qui le contient.
    for r in regles:
        if r["famille"]:
            biblio._base.execute(f"UPDATE medias SET famille_dossier = ? WHERE {SOUS_DOSSIER} AND rayon IN (?, ?) AND famille_dossier != ?",
                                 (r["famille"], *_bornes(r["dossier"]), RAYON_FILMS, RAYON_SERIES, r["famille"]))
        if r["forme"]:
            nouveaux = [v["chemin"] for v in biblio._base.execute(
                f"SELECT chemin FROM medias WHERE {SOUS_DOSSIER} AND {SANS_PLACE} AND bonus_de = ''", _bornes(r["dossier"]))
                if _dossier_de(v["chemin"]) == r["dossier"]]
            if nouveaux and _cible_existe(biblio, r["forme"], r["cible"]):
                _changer_de_forme(biblio, nouveaux, r["forme"], r["cible"])


def _noter_regle(biblio: "Bibliotheque", dossier: str, date: float = 0, **champs: str) -> None:
    """Change la règle d'un dossier. date : celle du geste s'il vient d'un autre poste, sinon maintenant."""
    if connue := _regles(biblio).get(_normal(dossier)):
        biblio._base.execute("UPDATE regles_dossiers SET dossier = ? WHERE dossier = ?", (dossier, connue["dossier"]))
    biblio._base.execute("INSERT OR IGNORE INTO regles_dossiers (dossier) VALUES (?)", (dossier,))
    for champ, valeur in {**champs, "modifie": date or time.time()}.items():
        biblio._base.execute(f"UPDATE regles_dossiers SET {champ} = ? WHERE dossier = ?", (valeur, dossier))


def _refaire_familles_des_dossiers(biblio: "Bibliotheque") -> None:
    """Après le retrait d'une règle : chaque titre reprend celle qui reste, ou aucune."""
    biblio._base.execute("UPDATE medias SET famille_dossier = '' WHERE famille_dossier != ''")
    appliquer_regles(biblio)


# --- Changer ce qu'est un fichier ---

SANS_FICHE_DE_TITRE = (
    f"fiche_etat = {FICHE_A_CHERCHER}, fiche_id = 0, fiche_le = 0, resume = '', genres = '', langue = '', titre_fiche = '', realisateur = NULL, "
    "saga_id = NULL, saga = '', sortie = '', version_de = '', versions = 0, version_choisie = 0, affiche_serie = '', famille_choisie = ''")


def _rendre_son_image(biblio: "Bibliotheque", chemin: str) -> None:
    """L'image venue d'une fiche ou du dossier d'une série s'en va ; celle tirée de la vidéo, ou posée à son nom, reste."""
    ligne = biblio._base.execute("SELECT vignette, affiche FROM medias WHERE chemin = ?", (chemin,)).fetchone()
    if ligne["affiche"] and Path(ligne["vignette"]).stem.casefold().startswith(Path(chemin).stem.casefold()):
        return
    image = fiches_base.image_tiree(biblio, chemin)
    biblio._base.execute("UPDATE medias SET vignette = ?, affiche = 0, sonde = CASE WHEN ? = '' THEN 0 ELSE sonde END WHERE chemin = ?",
                         (image, image, chemin))
    if not image:
        biblio._file_sondes.put(chemin)


def titre_de_film(chemin: str) -> tuple[str, str, int]:
    """Titre, sous-titre et année d'un fichier dont on sait que c'est un film, quoi que son nom laisse croire."""
    fichier = Path(chemin)
    titre, annee = titre_et_annee(fichier.stem)
    return titre or titre_depuis_fichier(fichier), str(annee) if annee else fichier.parent.name, annee or 0


def _en_film(biblio: "Bibliotheque", chemin: str) -> None:
    titre, sous_titre, annee = titre_de_film(chemin)
    # Un titre d'une catégorie personnelle y reste ; celui d'un dossier de séries passe au rayon Films.
    biblio._base.execute(f"UPDATE medias SET rayon = CASE WHEN rayon = ? THEN ? ELSE rayon END, titre = ?, sous_titre = ?, annee = ?, serie = '', saison = 0, "
                         f"episode = 0, bonus_de = '', forme = ?, {SANS_FICHE_DE_TITRE} WHERE chemin = ?",
                         (RAYON_SERIES, RAYON_FILMS, titre, sous_titre, annee, FILM, chemin))


def _en_bonus(biblio: "Bibliotheque", chemin: str, cible: str) -> None:
    ligne = biblio._base.execute("SELECT titre, serie FROM medias WHERE chemin = ?", (chemin,)).fetchone()
    titre = titre_de_film(chemin)[0] if ligne["serie"] else ligne["titre"]      # « S01E04 » ne dirait plus rien
    biblio._base.execute(f"UPDATE medias SET titre = ?, serie = '', saison = 0, episode = 0, bonus_de = ?, forme = ?, {SANS_FICHE_DE_TITRE} WHERE chemin = ?",
                         (titre, cible, BONUS, chemin))


def _prendre_la_fiche(biblio: "Bibliotheque", chemin: str, serie: str) -> None:
    """Tous les épisodes d'une série portent la même fiche : celui qui la rejoint la reçoit, refus et famille choisie compris."""
    champs = ("fiche_etat", "fiche_id", "fiche_le", "fiche_langue", "resume", "genres", "langue", "affiche_serie", "annee", "famille_choisie", "famille_le", "fiche_choisie_le")
    modele = biblio._base.execute(f"SELECT {', '.join(champs)} FROM medias WHERE rayon = ? AND serie = ? COLLATE NOCASE AND chemin != ? AND fiche_etat != {FICHE_A_CHERCHER} LIMIT 1",
                                  (RAYON_SERIES, serie, chemin)).fetchone()
    if modele is not None:
        biblio._base.execute(f"UPDATE medias SET {', '.join(f'{c} = ?' for c in champs)} WHERE chemin = ?", (*modele, chemin))


def _en_episodes(biblio: "Bibliotheque", chemins: list[str], serie: str, saison: int | None, numero: int | None) -> None:
    """Numéros donnés, sinon ceux des noms de fichiers ; ceux qui n'en ont pas suivent l'ordre du dossier, hors saison."""
    racines = [d["chemin"] for d in biblio._base.execute("SELECT chemin FROM dossiers")]
    lus = episodes.episodes_reconnus([(c, RAYON_SERIES) for c in chemins], racines)
    connue = biblio._base.execute("SELECT 1 FROM medias WHERE rayon = ? AND serie = ? COLLATE NOCASE", (RAYON_SERIES, serie)).fetchone()
    sans_numero = HORS_SAISON if connue else episodes.SAISON_UNIQUE
    suivant = 1 + biblio._base.execute("SELECT COALESCE(MAX(episode), 0) FROM medias WHERE rayon = ? AND serie = ? COLLATE NOCASE AND saison = ?",
                                       (RAYON_SERIES, serie, sans_numero)).fetchone()[0]
    # « 2 » avant « 10 » : l'ordre des nombres, pas celui des lettres.
    for chemin in sorted(chemins, key=lambda c: [int(m) if m.isdigit() else m for m in re.split(r"(\d+)", c.casefold())]):
        lu = lus.get(chemin)
        if saison is not None and numero is not None:
            place = saison, numero
        elif lu:
            place = lu.saison, lu.episode
        else:
            place, suivant = (sans_numero, suivant), suivant + 1
        nom = lu.titre_episode if lu else titre_de_film(chemin)[0]
        episodes.poser(biblio, chemin, Identite(serie, None, *place, nom if nom.casefold() != serie.casefold() else ""))
        biblio._base.execute("UPDATE medias SET bonus_de = '', forme = ?, affiche_serie = '', langue = '', famille_choisie = '' WHERE chemin = ?", (EPISODE, chemin))
        _prendre_la_fiche(biblio, chemin, serie)


def _changer_de_forme(biblio: "Bibliotheque", chemins: list[str], forme: str, cible: str, saison: int | None = None, numero: int | None = None) -> None:
    if forme == EPISODE:
        _en_episodes(biblio, chemins, cible.removeprefix(PREFIXE_SERIE), saison, numero)
    for chemin in chemins:
        if forme == FILM:
            _en_film(biblio, chemin)
        elif forme == BONUS:
            _en_bonus(biblio, chemin, cible)
        _rendre_son_image(biblio, chemin)


def _cible_existe(biblio: "Bibliotheque", forme: str, cible: str) -> bool:
    if forme != BONUS:
        return forme == FILM or bool(cible.removeprefix(PREFIXE_SERIE).strip())
    if cible.startswith(PREFIXE_SERIE):
        return biblio._base.execute("SELECT 1 FROM medias WHERE rayon = ? AND serie = ? COLLATE NOCASE", (RAYON_SERIES, cible[len(PREFIXE_SERIE):])).fetchone() is not None
    return biblio._base.execute("SELECT 1 FROM medias WHERE chemin = ?", (cible,)).fetchone() is not None


def liberer_bonus(biblio: "Bibliotheque") -> None:
    """Un bonus dont le film ou la série a quitté la bibliothèque redevient un titre ordinaire : caché, il serait perdu."""
    for b in biblio._base.execute("SELECT chemin, bonus_de FROM medias WHERE bonus_de != '' AND forme = ?", (BONUS,)).fetchall():
        if not _cible_existe(biblio, BONUS, b["bonus_de"]):
            biblio._base.execute("UPDATE medias SET bonus_de = '', forme = '' WHERE chemin = ?", (b["chemin"],))


def suivre_serie(biblio: "Bibliotheque", ancienne: str, nouvelle: str) -> None:
    """La série a changé de nom (voir Bibliotheque._reunir_series) : ses bonus et les épisodes rangés à la main la suivent.

    Ces épisodes ne suivent que si plus aucun autre ne porte l'ancien nom : une série dont une partie seulement est
    renommée existe toujours, et c'est elle que l'utilisateur avait désignée.
    """
    if biblio._base.execute("SELECT 1 FROM medias WHERE rayon = ? AND serie = ? AND forme = ''", (RAYON_SERIES, ancienne)).fetchone():
        return
    for e in biblio._base.execute("SELECT chemin FROM medias WHERE rayon = ? AND serie = ?", (RAYON_SERIES, ancienne)).fetchall():
        biblio._base.execute("UPDATE medias SET serie = ?, sous_titre = ? WHERE chemin = ?", (nouvelle, nouvelle, e["chemin"]))
        _prendre_la_fiche(biblio, e["chemin"], nouvelle)
    biblio._base.execute("UPDATE medias SET bonus_de = ? WHERE bonus_de != '' AND bonus_de = ?", (PREFIXE_SERIE + nouvelle, PREFIXE_SERIE + ancienne))


def garder_le_choix(avant: sqlite3.Row, fiche: dict) -> dict:
    """Le fichier a changé de nom ou de place : ce que l'utilisateur a dit de lui l'emporte sur son nouveau nom (voir suivi_fichiers)."""
    if not avant["forme"] or fiche["genre"] != "video" or fiche["rayon"] == RAYON_PERSO:
        return {}
    gardes = {champ: avant[champ] for champ in ("rayon", "serie", "saison", "episode")}
    if avant["forme"] == FILM:
        titre, sous_titre, annee = titre_de_film(fiche["chemin"])
        return gardes | {"titre": titre, "sous_titre": sous_titre, "annee": annee}
    return gardes | {champ: avant[champ] for champ in ("titre", "sous_titre", "annee")}


def reporter(biblio: "Bibliotheque", ancienne: dict, nouveau: str) -> None:
    """Le même fichier a été rangé comme nouveau avant que l'ancien soit constaté manquant : le choix passe de l'un à l'autre."""
    champs = ["famille_choisie", "famille_le"] if ancienne["famille_choisie"] else []
    if ancienne["forme"]:
        champs += ["forme", "forme_le", "rayon", "titre", "sous_titre", "annee", "serie", "saison", "episode", "bonus_de"]
    if champs:
        biblio._base.execute(f"UPDATE medias SET {', '.join(f'{c} = ?' for c in champs)} WHERE chemin = ?", (*(ancienne[c] for c in champs), nouveau))


# --- Le panneau « Corriger » ---

def _image(chemin: str) -> str:
    return QUrl.fromLocalFile(chemin).toString() if chemin else ""


def _choix_de_familles(rayon: str) -> list[dict]:
    return [{"v": f, "t": familles.nom_de(f, rayon)} for f in familles.DU_RAYON[rayon]]


def _nom_de_cible(biblio: "Bibliotheque", cible: str) -> str:
    if cible.startswith(PREFIXE_SERIE):
        return cible[len(PREFIXE_SERIE):]
    ligne = biblio._base.execute("SELECT titre FROM lisibles WHERE chemin = ?", (cible,)).fetchone() if cible else None
    return ligne["titre"] if ligne else ""


def decrire(biblio: "Bibliotheque", cible: str) -> dict:
    """Ce que le panneau montre d'un film, d'un épisode, d'un bonus ou d'une série ; vide si ce n'est rien de cela."""
    est_une_serie = cible.startswith(PREFIXE_SERIE)
    famille_auto = "famille_choisie = '' AND famille_dossier = ''"
    if est_une_serie:
        nom = cible[len(PREFIXE_SERIE):]
        ligne = biblio._base.execute(
            f"SELECT serie AS titre, rayon, MAX(annee) AS annee, MAX(fiche_etat) AS etat, MAX(fiche_id) AS fiche_id, {familles.FAMILLE_D_UNE_SERIE} AS famille, "
            f"{familles.SERIE_SELON_MIRE} AS selon_mire, MAX(famille_dossier) AS du_dossier, MIN({famille_auto}) AS auto, MAX(famille_choisie) AS choisie, COUNT(*) AS nombre, COUNT(DISTINCT saison) AS saisons "
            "FROM presents WHERE rayon = ? AND serie = ? COLLATE NOCASE GROUP BY serie COLLATE NOCASE", (RAYON_SERIES, nom)).fetchone()
    else:
        ligne = biblio._base.execute(
            f"SELECT *, fiche_etat AS etat, {familles.FAMILLE_D_UN_FILM} AS famille, {familles.FILM_SELON_MIRE} AS selon_mire, famille_dossier AS du_dossier, {famille_auto} AS auto, "
            "famille_choisie AS choisie "
            "FROM lisibles WHERE chemin = ? AND genre = 'video'", (cible,)).fetchone()
    # Une vidéo perso n'est ni un film ni un épisode : son rayon, choisi par l'utilisateur, le dit déjà.
    if ligne is None or ligne["rayon"] == RAYON_PERSO:
        return {}
    if est_une_serie:
        forme, rayon, image = SERIE, RAYON_SERIES, biblio._image_de_serie(ligne["titre"])
        detail = f"{nombre_de_saisons(ligne['saisons'])} · {nombre_d_episodes(ligne['nombre'])}"
    else:
        forme = BONUS if ligne["bonus_de"] else EPISODE if ligne["serie"] else FILM if ligne["rayon"] != RAYON_SERIES else ""
        rayon, image, detail = ligne["rayon"], ligne["vignette"], ligne["serie"] or ligne["sous_titre"]
    rendu = {"cible": cible, "chemins": [], "titre": ligne["titre"], "detail": detail, "image": _image(image), "forme": forme, "rayon": rayon,
             "annee": ligne["annee"] or 0, "ficheEtat": ligne["etat"] or FICHE_A_CHERCHER, "rattache": "", "saison": 1, "episode": 1,
             "famille": "", "familleAuto": True, "familleDeMire": "", "familles": [], "dossier": "", "dossierNom": "", "dossierNombre": 0, "dossierChoisi": False}
    if forme == EPISODE:
        rendu |= {"rattache": ligne["serie"], "saison": ligne["saison"], "episode": ligne["episode"]}
    elif forme == BONUS:
        rendu["rattache"] = _nom_de_cible(biblio, ligne["bonus_de"])
    if forme in (FILM, SERIE) and rayon in familles.DU_RAYON:
        chemins = _fichiers_de(biblio, cible)
        regle = None if ligne["choisie"] or ligne["auto"] else _regle_de(biblio, chemins[0])
        dossier = regle["dossier"] if regle else _dossier_d_ensemble(biblio, chemins)
        rendu |= {"famille": ligne["famille"], "familleAuto": bool(ligne["auto"]),
                  # Où le titre retourne si l'on retire le choix affiché : à la règle de son dossier quand il en suivait une.
                  "familleDeMire": ligne["du_dossier"] if ligne["choisie"] and ligne["du_dossier"] else ligne["selon_mire"], "familles": _choix_de_familles(rayon), "dossier": dossier,
                  "dossierNom": _nom_lisible(dossier) if dossier else "", "dossierNombre": _titres_dans(biblio, dossier) if dossier else 0,
                  "dossierChoisi": regle is not None}
    return rendu


def decrire_groupe(biblio: "Bibliotheque", chemins: list[str]) -> dict:
    """La même chose pour un groupe de la page « À ranger »."""
    groupe = next((g for g in a_ranger(biblio) if g["chemins"] == chemins), None)
    if groupe is None:
        return {}
    return {"cible": chemins[0], "chemins": chemins, "titre": groupe["nom"], "detail": groupe["detail"], "image": groupe["videos"][0]["vignette"], "large": True,
            "forme": "", "rayon": RAYON_SERIES, "annee": 0, "ficheEtat": FICHE_A_CHERCHER, "rattache": groupe["voisine"], "saison": 1, "episode": 1,
            "famille": "", "familleAuto": True, "familleDeMire": "", "familles": [], "dossier": "", "dossierNom": "", "dossierNombre": 0, "dossierChoisi": False}


def cibles(biblio: "Bibliotheque", texte: str, series_seulement: bool) -> list[dict]:
    """À quoi rattacher un épisode ou un bonus : [{ cible, titre, detail, estUneSerie }], les séries d'abord."""
    texte = texte.strip()
    if not texte:
        return []
    trouves = [{"cible": PREFIXE_SERIE + s["serie"], "titre": s["serie"], "detail": tr("rangement", "Série"), "estUneSerie": True} for s in biblio._base.execute(
        "SELECT serie FROM presents WHERE rayon = ? AND serie LIKE ? GROUP BY serie COLLATE NOCASE ORDER BY serie LIKE ? DESC, length(serie) LIMIT ?",
        (RAYON_SERIES, f"%{texte}%", f"{texte}%", CIBLES_MAX))]
    if not series_seulement:
        trouves += [{"cible": f["chemin"], "titre": f["titre"], "detail": tr("rangement", "Film, {}").format(f["annee"]) if f["annee"] else tr("rangement", "Film"), "estUneSerie": False} for f in biblio._base.execute(
            f"SELECT chemin, titre, annee FROM presents WHERE {A_FICHES_DE_FILM} AND genre = 'video' AND titre LIKE ? ORDER BY titre LIKE ? DESC, length(titre) LIMIT ?",
            (f"%{texte}%", f"{texte}%", CIBLES_MAX))]
    return trouves[:CIBLES_MAX]


def _fichiers_de(biblio: "Bibliotheque", cible: str) -> list[str]:
    """Les fichiers que désigne une carte, ceux qui manquent pour l'instant compris ; toutes les versions d'un film."""
    if cible.startswith(PREFIXE_SERIE):
        return [e["chemin"] for e in biblio._base.execute("SELECT chemin FROM medias WHERE rayon = ? AND serie = ? COLLATE NOCASE ORDER BY saison, episode",
                                                         (RAYON_SERIES, cible[len(PREFIXE_SERIE):]))]
    return list(vus.versions_comprises(biblio._base, [cible]))


def lignes_de(cible: str) -> tuple[str, tuple]:
    """La condition qui désigne en base un titre, ou tous les épisodes d'une série, et ses valeurs."""
    if cible.startswith(PREFIXE_SERIE):
        return "rayon = ? AND serie = ? COLLATE NOCASE", (RAYON_SERIES, cible[len(PREFIXE_SERIE):])
    return "chemin = ?", (cible,)


def fiche_dite(titre: sqlite3.Row) -> int:
    """Ce que l'utilisateur a dit de la fiche : l'identifiant choisi, -1 s'il n'en veut pas, 0 s'il laisse Mire décider."""
    return titre["fiche_id"] if titre["fiche_etat"] == FICHE_CHOISIE else -1 if titre["fiche_etat"] == FICHE_REFUSEE else 0


def _dater_les_gestes(biblio: "Bibliotheque", avant: dict) -> None:
    """Date ce que la correction (ou son annulation) vient de changer, et cela seulement : le reste a pu être dit ailleurs depuis."""
    maintenant = time.time()
    for chemin, *valeurs in avant["lignes"]:
        a = dict(zip(COLONNES_RENDUES, valeurs))
        b = biblio._base.execute(f"SELECT {', '.join(COLONNES_RENDUES)} FROM medias WHERE chemin = ?", (chemin,)).fetchone()
        if b is None:
            continue
        place = ("forme", "bonus_de", "serie", "saison", "episode")
        # Le nom d'une série qui change seul n'est pas un geste sur chacun de ses épisodes ; « bonus_de » peut venir du dossier.
        deplace = (a["forme"] or b["forme"]) and any(a[c] != b[c] for c in place)
        dates = {"forme_le": deplace}
        if not (deplace and b["forme"] in (EPISODE, BONUS)):     # un épisode qui rejoint une série en a reçu la famille, la fiche et leurs dates
            dates |= {"famille_le": a["famille_choisie"] != b["famille_choisie"], "fiche_choisie_le": fiche_dite(a) != fiche_dite(b)}
        for colonne in (c for c, change in dates.items() if change):
            biblio._base.execute(f"UPDATE medias SET {colonne} = ? WHERE chemin = ?", (maintenant, chemin))


def corriger(biblio: "Bibliotheque", cible: str, demande: dict) -> str:
    """Applique ce que le panneau demande et rend la cible à montrer ensuite, vide si rien n'était possible.

    demande : forme ; rattache (« serie:Nom » ou chemin d'un film), saison et episode ; famille (vide : Mire décide) et
    toutLeDossier ; fiche (identifiant TMDB retenu, -1 : aucune fiche) ; chemins, pour un groupe de la page « À ranger ».
    """
    groupe = [c for c in demande.get("chemins") or [] if biblio._base.execute("SELECT 1 FROM medias WHERE chemin = ?", (c,)).fetchone()]
    chemins = groupe or _fichiers_de(biblio, cible)
    actuel = {} if groupe else decrire(biblio, cible)
    forme, rattache = demande.get("forme") or "", demande.get("rattache") or ""
    if not chemins or not (groupe or actuel) or not forme:
        return ""
    if forme == EPISODE:
        nom = rattache.removeprefix(PREFIXE_SERIE).strip()
        connue = biblio._base.execute("SELECT serie FROM medias WHERE rayon = ? AND serie = ? COLLATE NOCASE LIMIT 1", (RAYON_SERIES, nom)).fetchone()
        rattache = PREFIXE_SERIE + (connue["serie"] if connue else nom)
    if forme in (EPISODE, BONUS) and (not _cible_existe(biblio, forme, rattache) or rattache == cible):
        return ""
    attaches = [b["chemin"] for b in biblio._base.execute("SELECT chemin FROM medias WHERE bonus_de != '' AND bonus_de = ?", (cible,))]
    # Une seule action s'annule à la fois : la dernière. Un marquage « vu » d'avant ne s'annule plus.
    biblio._avant_marquage, biblio._avant_rangement = [], _photographier(biblio, chemins + attaches)
    seul = not groupe and not cible.startswith(PREFIXE_SERIE)
    change = forme != actuel.get("forme") or forme in (EPISODE, BONUS)
    if change:
        # Un film qui change de nature ne concerne que son fichier : ses autres versions restent des films.
        concernes = [cible] if seul else chemins
        numeros = (int(demande.get("saison", 1)), int(demande.get("episode", 1))) if seul and forme == EPISODE else (None, None)
        _changer_de_forme(biblio, concernes, forme, rattache, *numeros)
        _noter_regles_de_forme(biblio, concernes, forme, rattache, groupe != [])
        if attaches and forme in (EPISODE, BONUS):
            # Ses propres bonus passent à ce qu'il rejoint : attachés à un titre qui n'a plus de page, ils seraient perdus.
            biblio._base.executemany("UPDATE medias SET bonus_de = ?, forme = ? WHERE chemin = ?", [(rattache, BONUS, a) for a in attaches])
    nouvelle = rattache if forme in (EPISODE, BONUS) else cible if not (change and cible.startswith(PREFIXE_SERIE)) else ""
    if forme in (FILM, SERIE) and not groupe and nouvelle:
        _poser_famille(biblio, nouvelle, chemins, actuel, demande)
        _poser_fiche(biblio, nouvelle, int(demande.get("fiche", 0)))
    _dater_les_gestes(biblio, biblio._avant_rangement)
    biblio._dit_du_marquage = _phrase(biblio, chemins if groupe or not seul else [cible], actuel, forme, rattache, nouvelle)
    _conclure(biblio)
    return nouvelle or chemins[0]


def _noter_regles_de_forme(biblio: "Bibliotheque", chemins: list[str], forme: str, cible: str, groupe: bool) -> None:
    """Une réponse donnée pour un groupe vaut pour ce qui arrivera dans ses dossiers ; une réponse isolée n'en fait pas une règle."""
    for dossier in {_dossier_de(c) for c in chemins}:
        if not groupe:
            # Ce fichier contredit peut-être la règle de son dossier : on ne l'applique plus aux suivants.
            regle = _regles(biblio).get(_normal(dossier))
            if regle and regle["forme"] not in ("", forme):
                _noter_regle(biblio, dossier, forme="", cible="")
            continue
        restent = biblio._base.execute(f"SELECT chemin FROM medias WHERE {SOUS_DOSSIER} AND {SANS_PLACE} AND bonus_de = ''", _bornes(dossier)).fetchall()
        if not any(_dossier_de(r["chemin"]) == dossier for r in restent):
            _noter_regle(biblio, dossier, forme=forme, cible=cible)


def _poser_famille(biblio: "Bibliotheque", cible: str, chemins: list[str], actuel: dict, demande: dict) -> None:
    famille = demande.get("famille") or ""
    rayon = biblio._base.execute("SELECT rayon FROM medias WHERE chemin = ?", (chemins[0],)).fetchone()["rayon"]
    if famille and famille not in familles.DU_RAYON.get(rayon, ()):
        return
    dossier = actuel.get("dossier", "")
    if not famille and actuel.get("dossierChoisi"):
        _noter_regle(biblio, dossier, famille="")
        _refaire_familles_des_dossiers(biblio)
    elif famille and dossier and demande.get("toutLeDossier"):
        _noter_regle(biblio, dossier, famille=famille)
        # Un choix fait plus tôt pour un titre de ce dossier reste ; celui-ci suit la règle qu'on vient de poser.
        famille = ""
    biblio._base.executemany("UPDATE medias SET famille_choisie = ? WHERE chemin = ?", [(famille, c) for c in chemins])


def _poser_fiche(biblio: "Bibliotheque", cible: str, identifiant: int) -> None:
    """Note tout de suite le choix : si le réseau manque, la fiche retenue sera demandée plus tard, pas cherchée de nouveau."""
    if identifiant < 0:
        fiches_base.noter_fiche(biblio, cible, {"etat": FICHE_REFUSEE})
    elif identifiant:
        ou, qui = lignes_de(cible)
        biblio._base.execute(f"UPDATE medias SET fiche_etat = {FICHE_CHOISIE}, fiche_id = ?, fiche_le = 0 WHERE {ou}", (identifiant, *qui))


def _phrase(biblio: "Bibliotheque", chemins: list[str], actuel: dict, forme: str, rattache: str, cible: str) -> str:
    """Ce que l'écran dit du rangement qui vient d'être fait. Des phrases entières : leur ordre change d'une langue à l'autre."""
    nombre = len(chemins)
    en_nombre = nombre > 1 and not (actuel and cible)
    titre = "" if en_nombre else actuel.get("titre") or _nom_de_cible(biblio, chemins[0])
    if forme == BONUS:
        phrase = (tr("rangement", "%n vidéo(s) rangée(s) : bonus de {serie}", "", nombre) if en_nombre
                  else tr("rangement", "« {titre} » est rangé : bonus de {serie}"))
        return phrase.format(titre=titre, serie=_nom_de_cible(biblio, rattache))
    if forme == EPISODE:
        phrase = (tr("rangement", "%n vidéo(s) rangée(s) : épisodes de {serie}", "", nombre) if en_nombre
                  else tr("rangement", "« {titre} » est rangé : épisodes de {serie}") if nombre > 1
                  else tr("rangement", "« {titre} » est rangé : épisode de {serie}"))
        return phrase.format(titre=titre, serie=_nom_de_cible(biblio, rattache))
    rayon, famille = RAYON_FILMS, ""
    if cible and actuel:
        nouveau = decrire(biblio, cible)
        rayon, famille = nouveau.get("rayon", RAYON_FILMS), nouveau.get("famille", "")
    ou = categories.nom_affiche(rayon) + (f", {familles.nom_de(famille, rayon)}" if famille in familles.NOMMEES else "")
    phrase = tr("rangement", "%n vidéo(s) rangée(s) dans {rayon}", "", nombre) if en_nombre else tr("rangement", "« {titre} » est rangé dans {rayon}")
    return phrase.format(titre=titre, rayon=ou)


def _photographier(biblio: "Bibliotheque", chemins: list[str]) -> dict:
    lire = f"SELECT chemin, {', '.join(COLONNES_RENDUES)} FROM medias WHERE chemin = ?"
    lignes = [biblio._base.execute(lire, (c,)).fetchone() for c in dict.fromkeys(chemins)]
    # Un fichier retiré entre l'ouverture du panneau et « Valider » n'a plus rien à rendre.
    return {"lignes": [tuple(ligne) for ligne in lignes if ligne is not None],
            "regles": [tuple(r) for r in biblio._base.execute("SELECT dossier, famille, forme, cible, modifie FROM regles_dossiers")]}


def annuler(biblio: "Bibliotheque") -> None:
    """Rend aux titres de la dernière correction, et aux règles des dossiers, l'état d'avant."""
    avant, biblio._avant_rangement, biblio._dit_du_marquage = biblio._avant_rangement, None, ""
    corrige = _photographier(biblio, [ligne[0] for ligne in avant["lignes"]])
    biblio._base.executemany(f"UPDATE medias SET {', '.join(f'{c} = ?' for c in COLONNES_RENDUES)} WHERE chemin = ?",
                             [(*valeurs, chemin) for chemin, *valeurs in avant["lignes"]])
    _dater_les_gestes(biblio, corrige)
    d_avant = {regle[0]: regle for regle in avant["regles"]}
    for regle in corrige["regles"]:
        if regle != d_avant.get(regle[0]):
            _, famille, forme, sa_cible, _ = d_avant.get(regle[0], ("",) * 5)
            _noter_regle(biblio, regle[0], famille=famille, forme=forme, cible=sa_cible)
    _refaire_familles_des_dossiers(biblio)
    _conclure(biblio)


def _conclure(biblio: "Bibliotheque") -> None:
    appliquer_regles(biblio)
    biblio._rattacher_bonus()
    biblio._reunir_versions()
    biblio._base.commit()
    biblio._recharger()
    biblio._charger_playlists()
    biblio.marquageChanged.emit()
    # Comme après un parcours : les chaînes se recomposent, et ce qui n'a plus de fiche en reçoit une.
    biblio.parcoursFini.emit("", 0)


def conclure_des_corrections_recues(biblio: "Bibliotheque") -> None:
    """Après la synchronisation. La dernière correction faite ici ne s'annule plus : l'état d'avant effacerait ce qui arrive."""
    if biblio._avant_rangement:
        biblio.oublierMarquage()
    episodes.ranger(biblio)
    biblio._reunir_series()
    _conclure(biblio)


# --- La page « À ranger » ---

def compter_a_ranger(biblio: "Bibliotheque", rayon: str) -> int:
    """Le nombre de l'onglet « À ranger » : vidéos sans place et titres sans fiche. Rien pour un profil enfant, qui ne range pas."""
    if rayon not in familles.DU_RAYON or profils.rayons_permis(biblio._base) is not None:
        return 0
    quoi = "COUNT(DISTINCT serie COLLATE NOCASE)" if rayon == RAYON_SERIES else "COUNT(*)"
    sans_fiche = biblio._base.execute(f"SELECT {quoi} FROM presents WHERE rayon = ? AND fiche_etat = {FICHE_INTROUVABLE}"
                                      + (" AND serie != ''" if rayon == RAYON_SERIES else ""), (rayon,)).fetchone()[0]
    return sans_fiche + (biblio._base.execute(f"SELECT COUNT(*) FROM presents WHERE {SANS_PLACE}").fetchone()[0] if rayon == RAYON_SERIES else 0)


def _series_par_dossier(biblio: "Bibliotheque") -> tuple[dict[str, Counter], dict[str, float]]:
    """Le nombre d'épisodes de chaque série dans chaque dossier, à toute profondeur, et la durée habituelle de ses épisodes."""
    directs: dict[str, Counter] = defaultdict(Counter)
    durees: dict[str, list[float]] = defaultdict(list)
    for e in biblio._base.execute("SELECT chemin, serie, duree FROM presents WHERE rayon = ? AND serie != ''", (RAYON_SERIES,)):
        directs[_dossier_de(e["chemin"])][e["serie"]] += 1
        if e["duree"] > 0:
            durees[e["serie"]].append(e["duree"])
    contenu: dict[str, Counter] = defaultdict(Counter)
    for dossier, series in directs.items():
        while dossier:
            contenu[_normal(dossier)] += series
            dossier = _au_dessus(dossier)
    return contenu, {serie: median(d) for serie, d in durees.items()}


def _voisine(chemin: str, contenu: dict[str, Counter], sources: list[str], noms: dict[str, str]) -> str:
    """La série à côté de laquelle cette vidéo est rangée ; vide s'il n'y en a pas, ou s'il y en a plusieurs.

    En remontant depuis son dossier : le premier qui contient des épisodes, s'ils sont presque tous de la même série, ou le
    premier qui porte le nom d'une série connue (« Kaamelott Intégrale », dont les épisodes sont peut-être sur un autre
    disque). noms : { nom normalisé: série }.
    """
    dossier = _normal(_dossier_de(chemin))
    while any(dossier.startswith(source) for source in sources):
        if series := contenu.get(dossier):
            serie, nombre = series.most_common(1)[0]
            return serie if nombre >= PART_D_UNE_SEULE_SERIE * series.total() else ""
        mots = normaliser(titre_et_annee(_nom(dossier))[0]).split()
        for combien in range(len(mots), 0, -1):
            if serie := noms.get(" ".join(mots[:combien])):
                return serie
        dossier = _normal(dossier[:-1].rpartition("\\")[0])
    return ""


def _proposition(video: sqlite3.Row, voisine: str, duree_habituelle: float) -> tuple[str, str]:
    """Ce que cette vidéo est sans doute (film, bonus, ou vide) et pourquoi, à dire tel quel."""
    dossier = _nom(_dossier_de(video["chemin"]))
    if voisine and dossier.casefold() in bonus.DOSSIERS_DE_BONUS:
        return BONUS, tr("rangement", "Le dossier s'appelle « {} »").format(dossier)
    if video["duree"] >= DUREE_D_UN_FILM_S and abs(video["duree"] - duree_habituelle) > ECART_DE_DUREE * duree_habituelle:
        return FILM, tr("rangement", "Plus d'une heure")
    if voisine and duree_habituelle and abs(video["duree"] - duree_habituelle) <= ECART_DE_DUREE * duree_habituelle:
        return "", tr("rangement", "Même durée que les épisodes de {}").format(voisine)
    if voisine and 0 < video["duree"] < duree_habituelle:
        return BONUS, _raison_courtes()
    return "", ""


def _raison_courtes() -> str:
    """Au pluriel, car un groupe en réunit d'ordinaire plusieurs ; _groupe l'accorde quand la vidéo est seule."""
    return tr("rangement", "Vidéos courtes, rangées à côté d'une série")


def a_ranger(biblio: "Bibliotheque") -> list[dict]:
    """Les vidéos sans place, réunies par réponse probable, les groupes les plus fournis d'abord.

    Sans réponse probable, un groupe par dossier. [{ nom, detail, chemins, proposition, cible, bouton, raison, voisine, videos }]
    """
    lignes = biblio._base.execute(f"SELECT chemin, titre, duree, vignette FROM presents WHERE {SANS_PLACE} ORDER BY chemin").fetchall()
    if not lignes:
        return []
    contenu, habituelles = _series_par_dossier(biblio)
    sources, noms = _sources(biblio), {normaliser(serie): serie for serie in habituelles}
    groupes: dict[tuple, list[sqlite3.Row]] = defaultdict(list)
    for video in lignes:
        voisine = _voisine(video["chemin"], contenu, sources, noms)
        proposition, raison = _proposition(video, voisine, habituelles.get(voisine, 0.0))
        groupes[proposition, raison, voisine, "" if proposition == BONUS else _dossier_de(video["chemin"])].append(video)
    return sorted((_groupe(*cle[:3], videos) for cle, videos in groupes.items()), key=lambda g: (-len(g["chemins"]), g["nom"].casefold()))


def _bouton(proposition: str, un: bool, voisine: str) -> str:
    """Le bouton qui accepte la proposition ; "" quand Mire n'en a pas."""
    if proposition == FILM:
        return tr("rangement", "Un film") if un else tr("rangement", "Des films")
    if proposition == BONUS:
        return (tr("rangement", "Un bonus de {}") if un else tr("rangement", "Des bonus de {}")).format(voisine)
    return ""


def _groupe(proposition: str, raison: str, voisine: str, videos: list[sqlite3.Row]) -> dict:
    dossiers = list(dict.fromkeys(_dossier_de(v["chemin"]) for v in videos))
    noms = list(dict.fromkeys(_nom_lisible(d) for d in dossiers))
    # Un dossier « Bonus » ou « Saison 3 » ne dit rien seul : celui qui le contient le situe, ou la série reconnue à côté.
    au_dessus = {_au_dessus(d) for d in dossiers}
    parent = voisine or (_nom_lisible(au_dessus.pop()) if len(au_dessus) == 1 else "")
    ou = ""
    if PureWindowsPath(parent).name:
        ou = (tr("rangement", "Dans les dossiers de {}") if voisine else tr("rangement", "Dans le dossier {}")).format(parent) + " · "
    un = len(videos) == 1
    return {"nom": ", ".join(noms[:NOMS_MONTRES]) + ("…" if len(noms) > NOMS_MONTRES else ""),
            "detail": ou + tr("rangement", "%n vidéo(s)", "", len(videos)),
            "chemins": [v["chemin"] for v in videos], "proposition": proposition, "voisine": voisine,
            "raison": tr("rangement", "Vidéo courte, rangée à côté d'une série") if un and raison == _raison_courtes() else raison,
            "cible": PREFIXE_SERIE + voisine if proposition == BONUS else "",
            "bouton": _bouton(proposition, un, voisine),
            "videos": [{"chemin": v["chemin"], "nom": Path(v["chemin"]).name, "vignette": _image(v["vignette"])} for v in videos[:VIDEOS_MONTREES]]}
