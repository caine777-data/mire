"""
Suivi des fichiers d'une source : disparus, revenus, déplacés ou renommés.

Relève la taille et la date de chaque fichier (fil de fond), puis met la base d'accord avec ce relevé
sans perdre l'historique d'un titre qui a changé de place. La bibliothèque est passée en paramètre.
"""

import os
import sqlite3
import time
from pathlib import Path
from typing import TYPE_CHECKING

from mire import etiquettes, fiches_base, profils, rangement, sources
from mire.constantes import (
    A_FICHES_DE_FILM, EXTENSIONS_AUDIO, FICHE_A_CHERCHER, FICHE_CHOISIE, FICHE_INTROUVABLE, FICHE_REFUSEE, FICHE_TROUVEE, PREFIXE_SERIE,
    RAYON_SERIES)
from mire.noms import titre_depuis_fichier

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque

EXTENSIONS_VIDEO = {
    ".mkv", ".mp4", ".m4v", ".avi", ".mov", ".wmv", ".asf", ".flv", ".webm", ".ts", ".m2ts", ".mts",
    ".mpg", ".mpeg", ".vob", ".ogv", ".3gp", ".divx", ".rm", ".rmvb", ".mxf", ".f4v",
}
OUBLI_APRES_S = 30 * 24 * 3600   # un titre dont le fichier a disparu reste masqué 30 jours, puis il est oublié
PART_RETRAIT_MASSIF = 0.5        # au-delà de la moitié d'une source disparue d'un coup, on demande confirmation
RETRAIT_MASSIF_MIN = 10          # ... sauf pour une poignée de titres : vider un petit dossier est un geste ordinaire
MIS_DE_COTE = "mire:mis-de-cote:"   # début du chemin provisoire d'un titre pendant un échange de noms ; aucun fichier ne commence ainsi


def jonction_a_suivre(lien: str, source: str, suivies: set[str]) -> bool:
    """Vrai si une jonction de Windows (« mklink /J », ou disque monté dans un dossier) mène à des fichiers qu'on ne verrait pas sans elle.

    Une cible déjà suivie, un dossier de la source ou l'un de ses parents donneraient les mêmes fichiers une seconde fois, sans
    fin s'ils bouclent. « suivies » retient les cibles d'un même relevé.
    """
    cible, racine = (os.path.normcase(os.path.join(os.path.realpath(chemin), "")) for chemin in (lien, source))
    if cible in suivies or cible.startswith(racine) or racine.startswith(cible):
        return False
    suivies.add(cible)
    return True


def relever(dossier: str, a_part: frozenset[str] = frozenset()) -> tuple[dict[str, tuple[int, float]], bool]:
    """Fil de fond : taille et date de chaque fichier lisible sous un dossier, et si le relevé est complet.

    Un relevé incomplet (racine injoignable, sous-dossier illisible) ne permet de conclure à aucune
    disparition : c'est ce qui distingue un NAS éteint d'un fichier vraiment supprimé.
    « a_part » : les sous-dossiers donnés à Mire pour eux-mêmes (écrits par sources.normal). On n'y entre pas, leur propre
    parcours s'en charge ; sinon chaque fichier serait rangé deux fois, une par source.
    """
    vus: dict[str, tuple[int, float]] = {}
    complet = True
    a_voir = [dossier]
    jonctions: set[str] = set()     # celles où l'on est entré, et leurs cibles
    cibles: set[str] = set()
    while a_voir:
        courant = a_voir.pop()
        try:
            with os.scandir(courant) as entrees:
                for entree in entrees:
                    try:
                        if entree.is_dir():
                            # Comme os.walk : on n'entre pas dans un lien, qui peut mener hors du dossier ou boucler.
                            if entree.is_symlink() or sources.normal(entree.path) in a_part:
                                continue
                            if entree.is_junction():
                                if not jonction_a_suivre(entree.path, dossier, cibles):
                                    continue
                                jonctions.add(entree.path)
                            a_voir.append(entree.path)
                            continue
                        if Path(entree.name).suffix.lower() not in EXTENSIONS_VIDEO | EXTENSIONS_AUDIO:
                            continue
                        etat = entree.stat()
                    except OSError:
                        complet = False
                        continue
                    vus[entree.path] = (etat.st_size, etat.st_mtime)
        except PermissionError:
            # « Ma musique », « Mes vidéos »... : Windows place dans « Documents » des jonctions que personne n'a le droit de lire.
            # Rien n'y a jamais été vu, rien n'en a donc disparu : elles ne rendent pas le relevé incomplet.
            complet = complet and courant in jonctions
        except OSError:
            complet = False
    return vus, complet


def empreinte(taille: int, date_fichier: float) -> tuple[int, int]:
    """Ce qui reconnaît un même fichier sous un autre nom : sa taille et sa date, à la seconde (les disques n'ont pas tous la même finesse)."""
    return taille, int(date_fichier)


def suivre_fichiers(biblio: "Bibliotheque", dossier: str, fiches: list[dict], vus: dict[str, tuple[int, float]], complet: bool) -> tuple[bool, list[dict]]:
    """Met la base d'accord avec ce que le parcours d'une source vient de voir.

    Avant tout, les titres que la base connaît sous une autre écriture du même chemin (voir reprendre_les_memes).
    D'abord les noms échangés ou décalés entre fichiers connus (voir renommages_en_chaine), si le relevé est complet et le poste non synchronisé.
    Puis, dans l'ordre : les titres revenus reparaissent ; un nouveau fichier qui a la taille et la date d'un
    titre sans fichier en reprend la ligne (déplacé ou renommé : l'historique suit) ; les autres titres
    sans fichier sont masqués, puis oubliés après OUBLI_APRES_S. Rien n'est masqué ni oublié si le relevé
    est incomplet (NAS éteint), ni, sans confirmation, si plus de la moitié de la source manque d'un coup.
    Rend (quelque chose a changé à l'écran, fiches qui restent à ranger comme nouveaux titres).
    """
    maintenant = time.time()
    change, fiches = reprendre_les_memes(biblio, dossier, fiches, vus)

    def titres_de_la_source() -> dict[str, sqlite3.Row]:
        condition, valeurs = sources.titres_de(biblio._base, dossier)
        return {ligne["chemin"]: ligne for ligne in biblio._base.execute(
            f"SELECT chemin, taille, date_fichier, absent_depuis, position, vu, lu_le, ajoute FROM medias WHERE {condition}", valeurs)}
    lignes = titres_de_la_source()

    # 0. Noms échangés ou décalés. Avant tout le reste : l'étape 1 effacerait les empreintes qui permettent de les voir.
    # Pas sur un poste synchronisé : les états échangés désignent un titre par son nom. Un poste qui n'a pas encore vu
    # l'échange remettrait sur chaque film les étiquettes et les « vus » de l'autre (essayé : une position s'y perdait).
    if complet and not biblio.est_synchronisee() and (croises := renommages_en_chaine(biblio._base, lignes, vus, fiches)):
        deplacer_en_chaine(biblio, croises, vus, fiches)
        lignes = titres_de_la_source()
        change = True

    # 1. Fichiers vus : taille et date tenues à jour, et retour des titres masqués.
    for chemin, ligne in lignes.items():
        if chemin not in vus:
            continue
        taille, date_fichier = vus[chemin]
        if ligne["absent_depuis"] or ligne["taille"] != taille or ligne["date_fichier"] != date_fichier:
            biblio._base.execute("UPDATE medias SET taille = ?, date_fichier = ?, absent_depuis = 0 WHERE chemin = ?", (taille, date_fichier, chemin))
            change = change or bool(ligne["absent_depuis"])

    # 2. Déplacés et renommés. « Sans fichier » : les titres déjà masqués, de toute source (un fichier peut
    # changer de dossier), et ceux que ce relevé, s'il est complet, n'a pas revus.
    sans_fichier = [(ligne["chemin"], empreinte(ligne["taille"], ligne["date_fichier"])) for ligne in biblio._base.execute(
        # La taille se trie ici : « taille > 0 » dans la requête ferait prendre medias_par_empreinte, donc lire toute la table par lui.
        "SELECT chemin, taille, date_fichier FROM medias WHERE absent_depuis > 0") if ligne["taille"] > 0]
    if complet:
        sans_fichier += [(chemin, empreinte(ligne["taille"], ligne["date_fichier"])) for chemin, ligne in lignes.items()
                         if chemin not in vus and not ligne["absent_depuis"] and ligne["taille"] > 0]
    connus = {ligne["chemin"] for ligne in biblio._base.execute("SELECT chemin FROM medias")}
    nouvelles = [fiche for fiche in fiches if fiche["chemin"] not in connus]
    orphelins: dict[tuple[int, int], list[str]] = {}
    for chemin, marque in sans_fichier:
        orphelins.setdefault(marque, []).append(chemin)
    arrivees: dict[tuple[int, int], int] = {}
    for fiche in nouvelles:
        marque = empreinte(fiche.get("taille", 0), fiche.get("date_fichier", 0.0))
        arrivees[marque] = arrivees.get(marque, 0) + 1
    suivis: set[str] = set()
    restantes = []
    for fiche in nouvelles:
        marque = empreinte(fiche.get("taille", 0), fiche.get("date_fichier", 0.0))
        # Un seul candidat de chaque côté : deux copies de même taille et de même date ne se départagent pas.
        if marque[0] > 0 and len(orphelins.get(marque, [])) == 1 and arrivees[marque] == 1:
            faire_suivre(biblio, orphelins[marque][0], fiche)
            suivis.add(orphelins[marque][0])
            change = True
        else:
            restantes.append(fiche)

    if not complet:
        profils.suivre_files(biblio._base, biblio._deplaces)
        return change, restantes

    # 3. Disparus : masqués, sauf disparition massive non confirmée.
    disparus = [chemin for chemin, ligne in lignes.items() if chemin not in vus and not ligne["absent_depuis"] and chemin not in suivis]
    presents = sum(1 for ligne in lignes.values() if not ligne["absent_depuis"])
    # Rangé deux fois par une ancienne version : le double s'en va, son fichier est toujours là dans l'autre source.
    # Il ne compte donc pas comme une disparition à faire confirmer.
    a_part = tuple(sources.normal(s) for s in sources.dedans(biblio._base, dossier))
    vraiment_partis = [chemin for chemin in disparus if not sources.normal(chemin).startswith(a_part)] if a_part else disparus
    reports: list[tuple[dict, str]] = []     # ancienne ligne et nouveau chemin de chaque historique reporté
    massif = len(vraiment_partis) >= RETRAIT_MASSIF_MIN and len(vraiment_partis) > PART_RETRAIT_MASSIF * presents
    if massif and dossier not in biblio._retraits_confirmes:
        biblio._introuvables[dossier] = len(vraiment_partis)
    else:
        biblio._introuvables.pop(dossier, None)
        biblio._retraits_confirmes.discard(dossier)
        sans_leur_fichier = frozenset(disparus)
        for chemin in disparus:
            if report := reporter_historique(biblio, lignes[chemin], sans_leur_fichier):
                reports.append(report)
            else:
                biblio._base.execute("UPDATE medias SET absent_depuis = ? WHERE chemin = ?", (maintenant, chemin))
        change = change or bool(disparus)

    # 4. Oubli : les titres masqués depuis longtemps, que ce relevé complet n'a toujours pas revus.
    perimes = [chemin for chemin, ligne in lignes.items()
               if ligne["absent_depuis"] and chemin not in vus and chemin not in suivis and ligne["absent_depuis"] < maintenant - OUBLI_APRES_S]
    for chemin in perimes:
        oublier_titre(biblio._base, chemin)

    profils.suivre_files(biblio._base, biblio._deplaces)
    # En dernier : ranger une fiche peut valider la base (Bibliotheque._valider_bientot). Une coupure juste après laisserait
    # sinon des lignes déplacées et des files de profils encore à l'ancien chemin.
    for ancienne, nouveau in reports:
        reporter_fiche_manuelle(biblio, ancienne, nouveau)
    return change, restantes


def reprendre_les_memes(biblio: "Bibliotheque", dossier: str, fiches: list[dict], vus: dict[str, tuple[int, float]]) -> tuple[bool, list[dict]]:
    """Le même fichier, connu par une autre source qui contient ou contenait celle-ci : sa ligne la rejoint, historique compris.

    Donner « Films/Enfants » après « Films », ou retirer l'une des deux, change la source d'un titre et les barres de son
    chemin (« Films\\Enfants » ou « Films/Enfants ») sans que le fichier ait bougé. Rend (une ligne a changé, fiches restantes).
    """
    large = sources.autour(biblio._base, dossier)
    ou = large["chemin"] if large else dossier
    condition, valeurs = sources.titres_de(biblio._base, ou)
    # Un chemin que ce parcours vient de voir est déjà à sa place : seules les autres écritures se cherchent.
    connus = {sources.normal(ligne["chemin"]): ligne["chemin"] for ligne in biblio._base.execute(f"SELECT chemin FROM medias WHERE {condition}", valeurs)
              if ligne["chemin"] not in vus} if fiches else {}
    deja = {ligne["chemin"] for ligne in biblio._base.execute("SELECT chemin FROM medias")} if connus else set()
    restantes = []
    for fiche in fiches:
        ancien = connus.get(sources.normal(fiche["chemin"]))
        if ancien is None or fiche["chemin"] in deja:
            restantes.append(fiche)
        else:
            faire_suivre(biblio, ancien, fiche)
    return len(restantes) < len(fiches), restantes


def renommages_en_chaine(base: sqlite3.Connection, lignes: dict[str, sqlite3.Row], vus: dict[str, tuple[int, float]], fiches: list[dict]) -> dict[str, str]:
    """Les fichiers qui ont pris le nom d'un autre titre connu : { ancien chemin: nouveau }.

    Deux cas : un décalage (« E01 » devient « E02 », qui devient « E03 ») et un échange de noms. Sans cela, chaque titre
    garderait l'historique de son nom, donc celui du film d'un autre.
    Au moindre doute, rien. Un titre ne bouge que si son empreinte ne se retrouve qu'une fois, sur le disque comme en base,
    et si toute la suite s'explique : chaque nom repris a perdu son fichier, retrouvé ailleurs, et chaque nom quitté mais
    encore là en a reçu un autre qu'on connaît. Un film remplacé par une meilleure version garde ainsi son historique.
    """
    suivis = {chemin: ligne for chemin, ligne in lignes.items() if ligne["taille"] > 0 and not ligne["absent_depuis"]}
    changes = {chemin for chemin, ligne in suivis.items()
               if chemin in vus and (ligne["taille"], ligne["date_fichier"]) != vus[chemin]
               and empreinte(ligne["taille"], ligne["date_fichier"]) != empreinte(*vus[chemin])}
    if not changes:
        return {}
    quittes = changes | {chemin for chemin in suivis if chemin not in vus}
    marques = {chemin: empreinte(suivis[chemin]["taille"], suivis[chemin]["date_fichier"]) for chemin in quittes}
    cherchees = set(marques.values())
    porteurs: dict[tuple[int, int], list[str]] = {}
    for chemin, etat in vus.items():
        if empreinte(*etat) in cherchees:
            porteurs.setdefault(empreinte(*etat), []).append(chemin)
    en_base: dict[tuple[int, int], int] = {}
    for ligne in base.execute("SELECT taille, date_fichier FROM medias"):
        marque = empreinte(ligne["taille"], ligne["date_fichier"])
        en_base[marque] = en_base.get(marque, 0) + 1
    connus = {ligne["chemin"] for ligne in base.execute("SELECT chemin FROM medias")}
    libres = {fiche["chemin"] for fiche in fiches} - connus
    trouves = {}
    for chemin, marque in marques.items():
        ou = porteurs.get(marque, [])
        if len(ou) == 1 and en_base[marque] == 1 and (ou[0] in changes or ou[0] in libres):
            trouves[chemin] = ou[0]
    # Un maillon qui manque fait tomber ses voisins, de proche en proche : on recommence jusqu'à ce que tout se tienne.
    while True:
        repris = set(trouves.values())
        surs = {ancien: nouveau for ancien, nouveau in trouves.items()
                if (nouveau not in changes or nouveau in trouves) and (ancien not in changes or ancien in repris)}
        if len(surs) == len(trouves):
            break
        trouves = surs
    # Les renommages simples, d'un nom disparu vers un nom neuf, restent à l'étape 2.
    return {ancien: nouveau for ancien, nouveau in trouves.items() if ancien in changes or nouveau in changes}


def deplacer_en_chaine(biblio: "Bibliotheque", croises: dict[str, str], vus: dict[str, tuple[int, float]], fiches: list[dict]) -> None:
    """Applique les renommages de renommages_en_chaine, chaque titre n'arrivant que sur un nom déjà libéré. Ne valide pas."""
    decrites = {fiche["chemin"]: fiche for fiche in fiches}
    # Lues avant le premier déplacement : après, le nom porterait déjà un autre titre.
    arrivees = {nouveau: decrites.get(nouveau) or _fiche_du_nom(biblio._base, nouveau, *vus[nouveau]) for nouveau in croises.values()}
    vient_de = {nouveau: ancien for ancien, nouveau in croises.items()}
    restants = dict(croises)

    def remonter(ancien: str | None) -> None:
        """Déplace ce titre, puis celui qui prend le nom qu'il laisse, et ainsi de suite."""
        while ancien in restants:
            faire_suivre(biblio, ancien, arrivees[restants.pop(ancien)])
            ancien = vient_de.get(ancien)

    for ancien, nouveau in croises.items():
        if nouveau not in croises:          # le bout d'un décalage : ce nom-là est libre
            remonter(ancien)
    while restants:                         # restent les boucles, où aucun nom n'est libre : un titre se met de côté
        ancien, nouveau = restants.popitem()
        a_cote = MIS_DE_COTE + ancien
        biblio._base.execute("UPDATE medias SET chemin = ? WHERE chemin = ?", (a_cote, ancien))
        deplacer_references(biblio._base, ancien, a_cote)
        remonter(vient_de[ancien])
        faire_suivre(biblio, a_cote, arrivees[nouveau])
        biblio._deplaces[ancien] = biblio._deplaces.pop(a_cote)     # annoncé sous son vrai nom d'avant


def _fiche_du_nom(base: sqlite3.Connection, chemin: str, taille: int, date_fichier: float) -> dict:
    """Ce que dit le nom d'un titre déjà connu, comme bibliotheque.decrire, mais sans toucher au disque (fil d'interface)."""
    fiche = dict(base.execute("SELECT chemin, titre, sous_titre, rayon, genre, annee, serie, saison, episode, affiche, vignette "
                              "FROM medias WHERE chemin = ?", (chemin,)).fetchone())
    if fiche["genre"] == "audio":
        # Sa ligne porte peut-être le titre lu dans les étiquettes du fichier qui avait ce nom.
        fiche |= {"titre": titre_depuis_fichier(Path(chemin)), "sous_titre": Path(chemin).parent.name, "annee": 0}
    # Seule l'image posée près du fichier va avec le nom ; une image tirée de la vidéo suit la vidéo.
    return fiche | {"vignette": fiche["vignette"] if fiche["affiche"] else "", "taille": taille, "date_fichier": date_fichier}


def oublier_titre(base: sqlite3.Connection, chemin: str) -> None:
    """Efface un titre et ce qui le désigne, sauf ses étiquettes et ses séances. Ne valide pas.

    Les étiquettes restent : la synchronisation les envoie même sans titre, et un poste éteint depuis un mois n'a
    pas encore appris les dernières posées ou retirées. Sans elles, une étiquette retirée ici reviendrait de ce
    poste avec le fichier. Elles ne se voient nulle part tant que le titre n'est pas là.
    Les séances aussi : le journal des lectures raconte ce qui a été vu, fichier présent ou non.
    """
    for table in ("medias", "elements", "ecoutes", "extraits"):
        base.execute(f"DELETE FROM {table} WHERE chemin = ?", (chemin,))
    profils.oublier_titre(base, chemin)


def deplacer_references(base: sqlite3.Connection, ancien: str, nouveau: str) -> None:
    """Tout ce qui désigne un titre par son chemin passe de l'ancien au nouveau. Ne valide pas.

    Seul endroit où cette liste est tenue : une table ou une colonne qui porte un chemin de titre s'ajoute ici.
    La ligne du titre dans medias reste à l'appelant, qui la déplace ou la fusionne.
    """
    base.execute("UPDATE elements SET chemin = ? WHERE chemin = ?", (nouveau, ancien))
    base.execute("UPDATE OR REPLACE ecoutes SET chemin = ? WHERE chemin = ?", (nouveau, ancien))
    base.execute("UPDATE extraits SET chemin = ? WHERE chemin = ?", (nouveau, ancien))
    base.execute("UPDATE seances SET chemin = ? WHERE chemin = ?", (nouveau, ancien))
    # Recalculés à la fin du parcours (Bibliotheque._conclure_parcours), mais elle attend les autres sources : d'ici là,
    # bonus et versions pointeraient sur un film qui n'existe plus. La première condition fait prendre l'index partiel.
    base.execute("UPDATE medias SET bonus_de = ? WHERE bonus_de != '' AND bonus_de = ?", (nouveau, ancien))
    base.execute("UPDATE medias SET version_de = ? WHERE (version_de != '' OR versions > 0) AND version_de = ?", (nouveau, ancien))
    # « Tout ce dossier est un bonus de ce film » : sans cela, la règle perdait son film au premier renommage.
    base.execute("UPDATE regles_dossiers SET cible = ? WHERE cible != '' AND cible = ?", (nouveau, ancien))
    etiquettes.suivre_deplacement(base, ancien, nouveau)
    profils.suivre_deplacement(base, ancien, nouveau)


def faire_suivre(biblio: "Bibliotheque", ancien: str, fiche: dict) -> None:
    """Le fichier d'un titre a changé de place ou de nom : sa ligne prend le nouveau chemin et garde son historique.

    Titre, série et saison sont relus sur le nouveau nom. Une fiche en ligne trouvée toute seule est
    redemandée si le nom a changé (un renommage corrige souvent un nom mal reconnu) ; une fiche choisie
    ou refusée à la main reste. Ce que Mire tient d'ailleurs que du nom reste aussi (voir connu_sans_le_nom).
    """
    valeurs = {"date_fichier": 0.0, "taille": 0, **fiche, **connu_sans_le_nom(biblio._base, ancien, fiche), "ancien": ancien, "affiche": int(bool(fiche["vignette"]))}
    biblio._base.execute(
        "UPDATE medias SET chemin = :chemin, titre = :titre, sous_titre = :sous_titre, rayon = :rayon, genre = :genre, annee = :annee, "
        "serie = :serie, saison = :saison, episode = :episode, taille = :taille, date_fichier = :date_fichier, absent_depuis = 0, "
        f"fiche_etat = CASE WHEN fiche_etat IN ({FICHE_TROUVEE}, {FICHE_INTROUVABLE}) AND (titre != :titre OR serie != :serie) "
        f"THEN {FICHE_A_CHERCHER} ELSE fiche_etat END, "
        # La famille choisie pour un dossier ne vaut que dans ce dossier : la fin du parcours pose celle du nouveau.
        "famille_dossier = '', "
        # L'image posée près de l'ancien fichier n'a pas forcément suivi : sans image près du nouveau, on en retire une de la vidéo.
        # Un morceau repasse à la sonde : elle seule sait si son titre venait de ses étiquettes ou de l'ancien nom.
        "sonde = CASE WHEN genre = 'audio' OR (:vignette = '' AND affiche = 1) THEN 0 ELSE sonde END, "
        "vignette = CASE WHEN :vignette != '' THEN :vignette WHEN affiche = 1 THEN '' ELSE vignette END, "
        "affiche = :affiche WHERE chemin = :ancien", valeurs)
    deplacer_references(biblio._base, ancien, fiche["chemin"])
    biblio._deplaces[ancien] = fiche["chemin"]
    if biblio._base.execute("SELECT sonde FROM medias WHERE chemin = ?", (fiche["chemin"],)).fetchone()["sonde"] == 0:
        biblio._file_sondes.put(fiche["chemin"])


def connu_sans_le_nom(base: sqlite3.Connection, ancien: str, fiche: dict) -> dict:
    """Ce que Mire a lu dans les étiquettes d'un morceau ou dans la fiche d'une série : un nouveau nom n'y change rien.

    Rend les champs de « fiche » (tirée du nouveau nom) à remplacer par ceux que le titre a déjà.
    """
    avant = base.execute("SELECT genre, rayon, titre, sous_titre, annee, serie, saison, episode, fiche_etat, forme FROM medias WHERE chemin = ?", (ancien,)).fetchone()
    if gardes := rangement.garder_le_choix(avant, fiche):
        return gardes
    if avant["genre"] == fiche["genre"] == "audio":
        nom = Path(ancien)
        # Un titre égal au nom du fichier peut venir des deux : le nouveau nom gagne, et la sonde corrige s'il le faut.
        tires_du_nom = {"titre": titre_depuis_fichier(nom), "sous_titre": nom.parent.name}
        # L'année d'un morceau n'est jamais tirée de son nom.
        return {"annee": avant["annee"]} | {champ: avant[champ] for champ, tire in tires_du_nom.items() if avant[champ] != tire}
    # L'année de la fiche est répétée sur chaque épisode ; elle vaut tant qu'il reste dans la même série.
    if avant["serie"] and avant["serie"] == fiche["serie"] and avant["annee"] and avant["fiche_etat"] in (FICHE_TROUVEE, FICHE_CHOISIE):
        return {"annee": avant["annee"]}
    return {}


def reporter_historique(biblio: "Bibliotheque", ligne: sqlite3.Row, disparus: frozenset[str]) -> tuple[dict, str] | None:
    """Cas où le fichier déplacé a été rangé comme nouveau titre avant que l'ancien soit constaté manquant.

    Arrive quand il change de source : la source d'arrivée est parcourue la première. Si un seul titre
    présent, jamais lu, porte la même empreinte, il reçoit l'historique de l'ancien et tout ce qui le
    désignait (voir deplacer_references) ; l'ancien est effacé. « Jamais lu » : un « vu » reçu de l'ancien, dont le
    jumeau est une version, ne compte pas (voir versions.reunir_versions). « disparus » : les titres que ce parcours vient
    de constater manquants, l'historique n'irait que d'un absent à l'autre. Rend l'ancienne ligne et le nouveau chemin si
    le report a eu lieu : sa fiche reste à reporter (reporter_fiche_manuelle).
    """
    if ligne["taille"] <= 0:
        return None
    candidats = biblio._base.execute(
        # « taille > 0 » ne filtre rien de plus : il fait prendre l'index partiel medias_par_empreinte.
        "SELECT chemin, vu, version_de FROM medias WHERE taille > 0 AND taille = ? AND CAST(date_fichier AS INTEGER) = ? AND absent_depuis = 0 "
        "AND chemin != ? AND lu_le = 0 AND position = 0", (ligne["taille"], int(ligne["date_fichier"]), ligne["chemin"])).fetchall()
    if not candidats:
        return None
    ancienne = _ligne_entiere(biblio._base, ligne["chemin"])
    film = ancienne["version_de"] or ancienne["chemin"]
    jumeaux = [c["chemin"] for c in candidats
               if c["chemin"] not in disparus and (not c["vu"] or (c["version_de"] or c["chemin"]) == film)]
    if len(jumeaux) != 1:
        return None
    nouveau = jumeaux[0]
    biblio._base.execute(
        "UPDATE medias SET position = :position, vu = MAX(vu, :vu), lu_le = :lu_le, ajoute = :ajoute, lectures = lectures + :lectures, "
        "version_choisie = MAX(version_choisie, :version_choisie), version_a_part = MAX(version_a_part, :version_a_part), "
        # Valables tels quels : ils sont notés avec la taille du fichier, la même des deux côtés.
        "constats_ignores = CASE WHEN constats_ignores = '' THEN :constats_ignores ELSE constats_ignores END WHERE chemin = :nouveau",
        {**ancienne, "nouveau": nouveau})
    # Avant la suite : un film pris pour un épisode n'aurait pas sa fiche (reporter_fiche_manuelle).
    rangement.reporter(biblio, ancienne, nouveau)
    deplacer_references(biblio._base, ligne["chemin"], nouveau)
    biblio._base.execute("DELETE FROM medias WHERE chemin = ?", (ligne["chemin"],))
    biblio._deplaces[ligne["chemin"]] = nouveau
    return ancienne, nouveau


def _ligne_entiere(base: sqlite3.Connection, chemin: str) -> dict:
    return dict(base.execute(f"SELECT *, {A_FICHES_DE_FILM} AS recoit_fiche_de_film FROM medias WHERE chemin = ?", (chemin,)).fetchone())


def reporter_fiche_manuelle(biblio: "Bibliotheque", ancienne: dict, nouveau: str) -> None:
    """La fiche choisie ou refusée à la main passe de l'ancienne ligne à la neuve, sauf si celle-ci porte déjà un tel choix.

    Une fiche que Mire a trouvée seule ne se reporte pas : la recherche refaite sur le nouveau nom vaut mieux.
    À appeler une fois l'ancienne ligne effacée : ranger une fiche réunit les versions du film, et elle en ferait une de trop.
    """
    a_la_main = (FICHE_CHOISIE, FICHE_REFUSEE)
    if ancienne["fiche_etat"] not in a_la_main:
        return
    neuve = _ligne_entiere(biblio._base, nouveau)
    if neuve["fiche_etat"] in a_la_main:
        return
    fiche = {"etat": ancienne["fiche_etat"]}
    if ancienne["fiche_etat"] == FICHE_CHOISIE:
        fiche |= {"identifiant": ancienne["fiche_id"], "resume": ancienne["resume"], "genres": ancienne["genres"], "langue": ancienne["langue"],
                  "fiche_langue": ancienne["fiche_langue"]}
    if ancienne["recoit_fiche_de_film"] and neuve["recoit_fiche_de_film"]:
        if ancienne["fiche_etat"] == FICHE_CHOISIE:
            fiche |= {"titre": ancienne["titre_fiche"], "realisateur": ancienne["realisateur"], "saga_id": ancienne["saga_id"], "saga": ancienne["saga"],
                      # Une image posée près de l'ancien fichier (« affiche ») n'est pas la jaquette de la fiche.
                      "sortie": ancienne["sortie"], "affiche": "" if ancienne["affiche"] else ancienne["vignette"]}
        fiches_base.noter_fiche(biblio, neuve["chemin"], fiche)
    # La fiche d'une série vaut pour tous ses épisodes : sous un autre nom, un seul épisode déplacé imposerait
    # la sienne à une série qui n'a rien demandé.
    elif ancienne["rayon"] == neuve["rayon"] == RAYON_SERIES and ancienne["serie"] and ancienne["serie"] == neuve["serie"]:
        if ancienne["fiche_etat"] == FICHE_CHOISIE:
            fiche |= {"affiche": ancienne["affiche_serie"], "annee": ancienne["annee"]}
        fiches_base.noter_fiche(biblio, PREFIXE_SERIE + neuve["serie"], fiche)
