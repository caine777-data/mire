"""
Essai : un fichier renommé ou déplacé emmène TOUT ce qui le désigne par son chemin, et l'oubli n'en laisse rien de nuisible.

Contrôle les deux chemins de suivi_fichiers.suivre_fichiers (la ligne déplacée, et le report sur un titre déjà
rangé comme nouveau), l'oubli après trente jours, et ce que la synchronisation en fait ensuite entre deux postes ;
puis les réglages par titre et la file de la dernière séance, qui sont dans reglages.json et non dans la base.
Les relevés de dossier sont fabriqués : aucun fichier n'est ouvert, et l'on voit la base telle que suivre_fichiers
la laisse, avant que la fin du parcours ne recalcule bonus et versions.
Les étiquettes lues dans un vrai morceau renommé sont essayées dans test_deplacement_appli.py.
Lancement : python test_deplacement.py   (code de sortie 1 si un contrôle échoue)
"""

import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import etiquettes, fiches_base, morceaux, profils, seances, synchro  # noqa: E402
from mire.bibliotheque import OUBLI_APRES_S, Bibliotheque  # noqa: E402
from mire.constantes import FICHE_CHOISIE, FICHE_INTROUVABLE, FICHE_REFUSEE, FICHE_TROUVEE  # noqa: E402
from mire.reglages import Reglages  # noqa: E402
from mire.suivi_fichiers import suivre_fichiers  # noqa: E402

SEP = os.sep        # « F:\\Films\\Alien » n'est qu'un seul nom de fichier sous Linux, où ces essais sont aussi joués
FILMS, AILLEURS = f"F:{SEP}Films", f"G:{SEP}Ailleurs"
ANCIEN = FILMS + f"{SEP}Alien (1979).mkv"
RENOMME = FILMS + f"{SEP}Alien, le huitieme passager (1979).mkv"
DEPLACE = AILLEURS + f"{SEP}Alien (1979).mkv"
BONUS = FILMS + f"{SEP}Alien (1979)-trailer.mkv"
VERSION = FILMS + f"{SEP}Alien (1979) 4K.mkv"
TEMOIN = FILMS + f"{SEP}Brazil (1985).mkv"
TAILLES = {ANCIEN: 1001, BONUS: 1002, VERSION: 1003, TEMOIN: 1004}
DATE_FICHIER = 1_600_000_000.0
SONDE_FAITE = 3             # un titre déjà sondé : rien ne part dans la file des sondes
JOUR_S = 86400
MAINTENANT = time.time()
VU_LE, LU_LE = MAINTENANT - 5 * JOUR_S, MAINTENANT - 6 * JOUR_S
POSE_LE, RETIRE_LE = MAINTENANT - 4 * JOUR_S, MAINTENANT - 3 * JOUR_S
echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def ranger(base, chemin: str, taille: int) -> None:
    base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde, taille, date_fichier) "
                 "VALUES (?, ?, '', 'Films', 'video', 6000, 1, ?, ?, ?)", (chemin, Path(chemin).stem, SONDE_FAITE, taille, DATE_FICHIER))


def fiche(chemin: str, taille: int) -> dict:
    return {"chemin": chemin, "titre": Path(chemin).stem, "sous_titre": "", "rayon": "Films", "genre": "video", "annee": 1979, "serie": "",
            "saison": 0, "episode": 0, "vignette": "", "taille": taille, "date_fichier": DATE_FICHIER}


def poste(nom: str) -> Bibliotheque:
    """Un poste où Alien a tout ce qui peut désigner un titre par son chemin ; Brazil sert de témoin."""
    biblio = Bibliotheque(Path(tempfile.mkdtemp(prefix="mire_deplacement_")) / nom)
    base = biblio.base
    base.executemany("INSERT INTO dossiers VALUES (?, 'Films')", [(FILMS,), (AILLEURS,)])
    for chemin, taille in TAILLES.items():
        ranger(base, chemin, taille)
    base.execute("UPDATE medias SET bonus_de = ? WHERE chemin = ?", (ANCIEN, BONUS))
    base.execute("UPDATE medias SET version_de = ? WHERE chemin = ?", (ANCIEN, VERSION))
    base.execute("UPDATE medias SET versions = 2, vu = 1, lu_le = ? WHERE chemin = ?", (LU_LE, ANCIEN))
    actif, au_repos = profils.creer(base, "Cédric"), profils.creer(base, "Léa")
    base.execute("INSERT INTO suivis VALUES (?, ?, 300, 0, ?)", (au_repos, ANCIEN, LU_LE))
    base.executemany("INSERT INTO dates_vu VALUES (?, ?, ?)", [(actif, ANCIEN, VU_LE), (au_repos, ANCIEN, LU_LE)])
    base.execute("UPDATE profils SET seance = ? WHERE id = ?", (json.dumps({"a_suivre": [TEMOIN, ANCIEN], "soiree": True}), au_repos))
    etiquettes.poser(base, [ANCIEN, TEMOIN], "Culte", POSE_LE)
    etiquettes.poser(base, [ANCIEN], "Prêté", POSE_LE)
    etiquettes.retirer(base, [ANCIEN], "Prêté", RETIRE_LE)
    base.execute("INSERT INTO playlists (id, nom, cle, modifie) VALUES (1, 'Soirée', 'cle-soiree', ?)", (LU_LE,))
    base.execute("INSERT INTO elements VALUES (1, 0, ?)", (ANCIEN,))
    base.execute("INSERT INTO ecoutes (chemin, debut, fin, origine) VALUES (?, 10, 40, 'manuel')", (ANCIEN,))
    base.execute("INSERT INTO extraits (chemin, debut, fin, cree) VALUES (?, 60, 90, 1)", (ANCIEN,))
    seances.ouvrir(base, ANCIEN, LU_LE, "")
    base.execute("INSERT INTO regles_dossiers (dossier, forme, cible) VALUES (?, 'bonus', ?)", (f"{FILMS}Bonus/", ANCIEN))
    base.commit()
    return biblio


def releve(*retires: str) -> dict[str, tuple[int, float]]:
    return {chemin: (taille, DATE_FICHIER) for chemin, taille in TAILLES.items() if chemin not in retires}


def etiquettes_de(base, chemin: str) -> dict[str, tuple[float, int]]:
    return {e["nom"]: (e["modifie"], e["retiree"]) for e in base.execute("SELECT nom, modifie, retiree FROM etiquettes WHERE chemin = ?", (chemin,))}


def tout_a_suivi(biblio: Bibliotheque, nouveau: str, cas: str) -> None:
    """Chaque table et chaque colonne qui porte un chemin de titre : le nouveau partout, l'ancien nulle part."""
    base = biblio.base
    for table, colonne, attendu in (("medias", "chemin", 1), ("medias", "bonus_de", 1), ("medias", "version_de", 1), ("elements", "chemin", 1),
                                    ("ecoutes", "chemin", 1), ("extraits", "chemin", 1), ("etiquettes", "chemin", 2), ("suivis", "chemin", 1),
                                    ("dates_vu", "chemin", 2), ("seances", "chemin", 1), ("regles_dossiers", "cible", 1)):
        def compte(chemin: str) -> int:
            return base.execute(f"SELECT COUNT(*) FROM {table} WHERE {colonne} = ?", (chemin,)).fetchone()[0]
        controler(f"{cas} : {table}.{colonne} suit", compte(nouveau) == attendu and compte(ANCIEN) == 0)
    controler(f"{cas} : l'étiquette retirée reste retirée, dates gardées",
              etiquettes_de(base, nouveau) == {"Culte": (POSE_LE, 0), "Prêté": (RETIRE_LE, 1)})
    controler(f"{cas} : l'étiquette du voisin ne bouge pas", etiquettes_de(base, TEMOIN) == {"Culte": (POSE_LE, 0)})
    file_au_repos = json.loads(base.execute("SELECT seance FROM profils WHERE nom = 'Léa'").fetchone()[0])
    controler(f"{cas} : la file du profil au repos suit", file_au_repos == {"a_suivre": [TEMOIN, nouveau], "soiree": True})


def renommer(biblio: Bibliotheque) -> None:
    vus = releve(ANCIEN) | {RENOMME: (TAILLES[ANCIEN], DATE_FICHIER)}
    suivre_fichiers(biblio, FILMS, [fiche(RENOMME, TAILLES[ANCIEN])], vus, True)
    biblio.base.commit()


def essai_renomme() -> None:
    biblio = poste("renomme")
    renommer(biblio)
    tout_a_suivi(biblio, RENOMME, "renommé")
    biblio.fermer()


def essai_reporte() -> None:
    biblio = poste("reporte")
    ranger(biblio.base, DEPLACE, TAILLES[ANCIEN])
    suivre_fichiers(biblio, FILMS, [], releve(ANCIEN), True)
    tout_a_suivi(biblio, DEPLACE, "reporté")
    biblio.fermer()


def essai_etiquettes_en_conflit() -> None:
    """Le nouveau chemin porte déjà les mêmes étiquettes : le geste le plus récent l'emporte, comme à la synchronisation."""
    biblio = poste("conflit")
    ranger(biblio.base, DEPLACE, TAILLES[ANCIEN])
    etiquettes.retirer(biblio.base, [DEPLACE], "culte", RETIRE_LE)                  # plus récent que la pose sur l'ancien, autre casse
    etiquettes.poser(biblio.base, [DEPLACE], "Prêté", POSE_LE - JOUR_S)             # plus ancien que le retrait sur l'ancien
    etiquettes.poser(biblio.base, [DEPLACE], "À revoir", POSE_LE)
    suivre_fichiers(biblio, FILMS, [], releve(ANCIEN), True)
    controler("conflit : chaque étiquette garde son dernier geste", etiquettes_de(biblio.base, DEPLACE)
              == {"Culte": (RETIRE_LE, 1), "Prêté": (RETIRE_LE, 1), "À revoir": (POSE_LE, 0)})
    biblio.fermer()


def essai_synchro() -> None:
    """Le NAS est commun : l'autre poste a encore l'étiquette posée, sous l'ancien nom puis sous le nouveau."""
    ici, autre = poste("ici"), poste("autre")
    autre.base.execute("UPDATE etiquettes SET retiree = 0, modifie = ? WHERE nom = 'Prêté'", (POSE_LE,))
    autre.base.commit()
    renommer(ici)
    synchro.integrer(ici.base, synchro.exporter(autre.base))
    controler("synchro : l'état d'un poste qui n'a pas vu le renommage ne ressuscite rien", etiquettes_de(ici.base, RENOMME).get("Prêté") == (RETIRE_LE, 1)
              and not etiquettes_de(ici.base, ANCIEN))
    renommer(autre)
    synchro.integrer(ici.base, synchro.exporter(autre.base))
    controler("synchro : ni une fois qu'il l'a vu", etiquettes_de(ici.base, RENOMME).get("Prêté") == (RETIRE_LE, 1))
    synchro.integrer(autre.base, synchro.exporter(ici.base))
    controler("synchro : l'autre poste apprend le retrait", etiquettes_de(autre.base, RENOMME).get("Prêté") == (RETIRE_LE, 1))
    ici.fermer()
    autre.fermer()


def essai_oubli() -> None:
    ici, autre = poste("oubli"), poste("oubli_autre")
    base = ici.base
    autre.base.execute("UPDATE etiquettes SET retiree = 0, modifie = ? WHERE nom = 'Prêté'", (POSE_LE,))
    autre.base.commit()
    base.execute("UPDATE medias SET absent_depuis = ? WHERE chemin = ?", (time.time() - OUBLI_APRES_S - JOUR_S, ANCIEN))
    suivre_fichiers(ici, FILMS, [], releve(ANCIEN), True)
    base.commit()
    for table in ("medias", "elements", "ecoutes", "extraits", "suivis", "dates_vu"):
        controler(f"oubli : plus rien dans {table}", base.execute(f"SELECT COUNT(*) FROM {table} WHERE chemin = ?", (ANCIEN,)).fetchone()[0] == 0)
    controler("oubli : le journal des lectures reste", base.execute("SELECT COUNT(*) FROM seances WHERE chemin = ?", (ANCIEN,)).fetchone()[0] == 1)
    synchro.integrer(autre.base, synchro.exporter(base))
    controler("oubli : un poste éteint tout ce temps apprend encore le retrait de l'étiquette", etiquettes_de(autre.base, ANCIEN).get("Prêté") == (RETIRE_LE, 1))
    # Le fichier est remis (sauvegarde) : rangé comme neuf ici, toujours vu sur l'autre poste, à la même date.
    ranger(base, ANCIEN, TAILLES[ANCIEN])
    base.commit()
    synchro.integrer(autre.base, synchro.exporter(base))
    synchro.integrer(base, synchro.exporter(autre.base))
    etats = [b.execute("SELECT vu FROM medias WHERE chemin = ?", (ANCIEN,)).fetchone()[0] for b in (base, autre.base)]
    controler("oubli : revenu, le titre reprend son « vu » de l'autre poste", etats == [1, 1])
    ici.fermer()
    autre.fermer()


def ligne_de(base, chemin: str) -> dict:
    return dict(base.execute("SELECT * FROM medias WHERE chemin = ?", (chemin,)).fetchone())


def reporter(preparer, rayon: str = "Films") -> dict:
    """Un titre déplacé vers une source déjà parcourue ; preparer(base) règle l'ancienne ligne et la nouvelle. Rend la nouvelle."""
    biblio = poste("report")
    ranger(biblio.base, DEPLACE, TAILLES[ANCIEN])
    biblio.base.execute("UPDATE medias SET rayon = ? WHERE chemin = ?", (rayon, DEPLACE))
    preparer(biblio.base)
    suivre_fichiers(biblio, FILMS, [], releve(ANCIEN), True)
    ligne = ligne_de(biblio.base, DEPLACE)
    biblio.fermer()
    return ligne


def poser_fiche(base, chemin: str, etat: int, identifiant: int, titre: str) -> None:
    base.execute("UPDATE medias SET fiche_etat = ?, fiche_id = ?, titre_fiche = ?, resume = 'Résumé', genres = 'Horreur', realisateur = 'R. Scott', "
                 "saga_id = 8091, saga = 'Alien', sortie = '1979-05-25', vignette = ? WHERE chemin = ?", (etat, identifiant, titre, f"affiches/{identifiant}.jpg", chemin))


def essai_choix_reportes() -> None:
    """Ce que l'utilisateur a décidé d'un titre passe sur sa nouvelle ligne ; ce que Mire a trouvé seule, non."""
    ligne = reporter(lambda base: base.execute(
        "UPDATE medias SET lectures = 7, version_choisie = 1, version_a_part = 1, constats_ignores = 'coupe@1001' WHERE chemin = ?", (ANCIEN,)))
    controler("report : nombre de lectures", ligne["lectures"] == 7)
    controler("report : version choisie, version à part", (ligne["version_choisie"], ligne["version_a_part"]) == (1, 1))
    controler("report : constats ignorés", ligne["constats_ignores"] == "coupe@1001")

    def choisie(base) -> None:
        poser_fiche(base, ANCIEN, FICHE_CHOISIE, 348, "Alien, le 8e passager")
        poser_fiche(base, DEPLACE, FICHE_TROUVEE, 999, "Un autre film")
    for rayon in ("Films", "Jeunesse"):
        ligne = reporter(choisie, rayon)
        controler(f"report : la fiche choisie à la main l'emporte sur celle trouvée seule (rayon {rayon})",
                  (ligne["fiche_etat"], ligne["fiche_id"], ligne["titre_fiche"], ligne["resume"], ligne["genres"], ligne["realisateur"], ligne["saga_id"],
                   ligne["saga"], ligne["sortie"], ligne["vignette"])
                  == (FICHE_CHOISIE, 348, "Alien, le 8e passager", "Résumé", "Horreur", "R. Scott", 8091, "Alien", "1979-05-25", "affiches/348.jpg"))
    ligne = reporter(choisie, "Vidéos perso")
    controler("report : une vidéo perso ne reçoit pas de fiche de film", ligne["fiche_etat"] != FICHE_CHOISIE)

    def refusee(base) -> None:
        base.execute("UPDATE medias SET fiche_etat = ? WHERE chemin = ?", (FICHE_REFUSEE, ANCIEN))
        poser_fiche(base, DEPLACE, FICHE_TROUVEE, 999, "La fiche refusée")
    ligne = reporter(refusee)
    controler("report : une fiche refusée le reste, sans rien de celle que Mire a retrouvée",
              (ligne["fiche_etat"], ligne["fiche_id"], ligne["titre_fiche"], ligne["vignette"]) == (FICHE_REFUSEE, 0, "", ""))

    def trouvee(base) -> None:
        poser_fiche(base, ANCIEN, FICHE_TROUVEE, 999, "Trouvée seule")
        poser_fiche(base, DEPLACE, FICHE_CHOISIE, 348, "Choisie")
    ligne = reporter(trouvee)
    controler("report : une fiche trouvée seule n'écrase pas un choix", (ligne["fiche_etat"], ligne["fiche_id"]) == (FICHE_CHOISIE, 348))

    def introuvable(base) -> None:
        base.execute("UPDATE medias SET fiche_etat = ? WHERE chemin = ?", (FICHE_INTROUVABLE, ANCIEN))
        poser_fiche(base, DEPLACE, FICHE_TROUVEE, 348, "Trouvée")
    controler("report : ni une recherche sans résultat", reporter(introuvable)["fiche_etat"] == FICHE_TROUVEE)

    def serie(nom_nouveau: str):
        def preparer(base) -> None:
            base.execute("UPDATE medias SET rayon = 'Séries', serie = 'Dallas', affiche_serie = 'affiches/tv_1.jpg' WHERE chemin = ?", (ANCIEN,))
            base.execute("UPDATE medias SET fiche_etat = ?, fiche_id = 1, fiche_le = 1 WHERE chemin = ?", (FICHE_CHOISIE, ANCIEN))
            base.execute("UPDATE medias SET serie = ? WHERE chemin = ?", (nom_nouveau, DEPLACE))
        return preparer
    ligne = reporter(serie("Dallas"), "Séries")
    controler("report : un épisode garde la fiche choisie de sa série", (ligne["fiche_etat"], ligne["fiche_id"], ligne["affiche_serie"]) == (FICHE_CHOISIE, 1, "affiches/tv_1.jpg"))
    controler("report : rangé dans une autre série, il ne lui impose pas la sienne", reporter(serie("Dynastie"), "Séries")["fiche_etat"] == 0)


def essai_reglages() -> None:
    """Mille fichiers d'un coup : chaque réglage suit, la file aussi, et reglages.json n'est écrit qu'une fois."""
    nombre = 1000
    biblio = poste("reglages")
    dossier = Path(tempfile.mkdtemp(prefix="mire_deplacement_"))
    reglages = Reglages(dossier / "reglages.json", lambda chemin: "Films")
    biblio.fichiersDeplaces.connect(reglages.suivre_deplacements)       # la ligne que lancer.py et serveur.py portent
    reglages.reglerDecalageSousTitres(ANCIEN, 250)
    reglages.reglerTitre(ANCIEN, "image", "vif")
    reglages.reglerDecalageSonTitre(TEMOIN, 80)
    reglages.noterSeance([TEMOIN, ANCIEN], True)
    anciens = [f"{FILMS}{SEP}Lot {n}.mkv" for n in range(nombre)]
    for rang, chemin in enumerate(anciens):
        ranger(biblio.base, chemin, 5000 + rang)
    biblio.base.commit()
    ecritures: list[int] = []
    ecrire = reglages._ecrire
    reglages._ecrire = lambda: (ecritures.append(1), ecrire())
    nouveaux = {chemin: chemin.replace("Lot", "Serie") for chemin in anciens}
    fiches = [fiche(nouveau, 5000 + rang) for rang, nouveau in enumerate(nouveaux.values())] + [fiche(RENOMME, TAILLES[ANCIEN])]
    vus = releve(ANCIEN) | {f["chemin"]: (f["taille"], DATE_FICHIER) for f in fiches}
    biblio._ranger_fichiers(FILMS, "Films", fiches, True, {"vus": vus, "complet": True})
    controler("réglages : une seule écriture pour mille fichiers déplacés", len(ecritures) == 1)
    relus = Reglages(dossier / "reglages.json", lambda chemin: "Films")
    controler("réglages : ceux du titre suivent", relus.decalageSousTitres(RENOMME) == 250 and relus.pour(RENOMME, "image")["valeur"] == "vif")
    controler("réglages : plus rien sous l'ancien nom", relus.decalageSousTitres(ANCIEN) == 0 and relus.particuliers()["titres"] == 2)
    controler("réglages : ceux du voisin restent", relus.decalageSonTitre(TEMOIN) == 80)
    controler("réglages : la file de la dernière séance suit", relus.seance() == {"a_suivre": [TEMOIN, RENOMME], "soiree": True})
    ecritures.clear()
    biblio._ranger_fichiers(FILMS, "Films", [], True, {"vus": vus, "complet": True})
    reglages.suivre_deplacements({f"X:{SEP}inconnu.mkv": f"X:{SEP}autre.mkv"})
    controler("réglages : rien à changer, rien n'est écrit", ecritures == [])
    reglages.reglerDecalageSousTitres(DEPLACE, 100)
    reglages.reglerTitre(DEPLACE, "format", "16:9")
    reglages.suivre_deplacements({RENOMME: DEPLACE})
    controler("réglages : le titre déplacé garde les siens, ceux déjà posés ailleurs les complètent",
              reglages.decalageSousTitres(DEPLACE) == 250 and reglages.pour(DEPLACE, "format")["valeur"] == "16:9")
    biblio.fermer()


def essai_source_remise() -> None:
    """Une source retirée puis remise : le poste reprend de l'autre ses « vus », et n'oublie pas ce qu'il a remis à voir."""
    ici, autre = poste("source"), poste("source_autre")
    actif = profils.actif(ici.base)["id"]
    ici.base.execute("INSERT INTO dates_vu VALUES (?, ?, ?)", (actif, TEMOIN, VU_LE))        # Brazil, remis à voir ici
    autre.base.execute("UPDATE medias SET vu = 1, lu_le = ? WHERE chemin = ?", (LU_LE, TEMOIN))
    autre.base.execute("INSERT INTO dates_vu VALUES (?, ?, ?)", (actif, TEMOIN, LU_LE))
    etat_autre = synchro.exporter(autre.base)
    ici.retirerDossier(FILMS)
    controler("source retirée : la reprise du profil au repos attend son retour",
              ici.base.execute("SELECT COUNT(*) FROM suivis WHERE chemin = ?", (ANCIEN,)).fetchone()[0] == 1)
    controler("source retirée : les étiquettes aussi", len(etiquettes_de(ici.base, ANCIEN)) == 2)
    ici.base.execute("INSERT INTO dossiers VALUES (?, 'Films')", (FILMS,))
    for chemin, taille in TAILLES.items():
        ranger(ici.base, chemin, taille)
    ici.base.commit()
    synchro.integrer(ici.base, etat_autre)
    controler("source remise : le « vu » revient de l'autre poste", ligne_de(ici.base, ANCIEN)["vu"] == 1)
    controler("source remise : un titre remis à voir le reste", ligne_de(ici.base, TEMOIN)["vu"] == 0)
    ici.fermer()
    autre.fermer()


MUSIQUE = f"M:{SEP}Musique"


def ranger_morceau(base, chemin: str, taille: int, titre: str, sous_titre: str, artiste: str = "", album: str = "", annee: int = 0) -> None:
    ranger(base, chemin, taille)
    base.execute("UPDATE medias SET rayon = 'Musique', genre = 'audio', titre = ?, sous_titre = ?, artiste = ?, album = ?, annee = ? WHERE chemin = ?",
                 (titre, sous_titre, artiste, album, annee, chemin))


def fiche_de_morceau(chemin: str, taille: int) -> dict:
    """Ce que le parcours tire du seul nom d'un morceau (voir bibliotheque.decrire)."""
    return fiche(chemin, taille) | {"rayon": "Musique", "genre": "audio", "annee": 0, "sous_titre": Path(chemin).parent.name}


def essai_morceaux() -> None:
    """Un dossier de musique renommé : ce qui vient des étiquettes reste, ce qui venait du nom suit le nouveau nom."""
    biblio = poste("morceaux")
    base = biblio.base
    vieux, neuf = MUSIQUE + f"{SEP}Vieux", MUSIQUE + f"{SEP}Neuf"
    ranger_morceau(base, vieux + f"{SEP}piste 04.mp3", 2004, "Golden Years", "Bowie · Station to Station", "Bowie", "Station to Station", 1976)
    ranger_morceau(base, vieux + f"{SEP}maquette.mp3", 2005, "maquette", "Vieux")
    ranger_morceau(base, vieux + f"{SEP}concert.mp3", 2006, "concert", "Bowie", "Bowie", "", 1978)      # un artiste, pas de titre
    base.commit()
    nouveaux = {neuf + f"{SEP}piste 04.mp3": 2004, neuf + f"{SEP}maquette finale.mp3": 2005, neuf + f"{SEP}concert de Berlin.mp3": 2006}
    suivre_fichiers(biblio, MUSIQUE, [fiche_de_morceau(c, t) for c, t in nouveaux.items()], {c: (t, DATE_FICHIER) for c, t in nouveaux.items()}, True)

    def montre(nom: str) -> tuple:
        ligne = ligne_de(base, f"{neuf}{SEP}{nom}")
        return ligne["titre"], ligne["sous_titre"], ligne["annee"]
    controler("morceau étiqueté : titre, artiste, album et année restent", montre("piste 04.mp3") == ("Golden Years", "Bowie · Station to Station", 1976))
    controler("morceau sans étiquettes : le nouveau nom gagne", montre("maquette finale.mp3") == ("maquette finale", "Neuf", 0))
    controler("morceau sans titre étiqueté : titre du nouveau nom, artiste et année gardés", montre("concert de Berlin.mp3") == ("concert de Berlin", "Bowie", 1978))
    attendus = {biblio._file_sondes.get_nowait() for _ in range(biblio._file_sondes.qsize())} | {
        ligne["chemin"] for ligne in base.execute("SELECT chemin FROM medias WHERE genre = 'audio' AND sonde = 0")}
    controler("les trois repassent à la sonde", attendus >= set(nouveaux))
    # Le NAS s'endort avant que la sonde ne les relise : elle ne rapporte rien.
    biblio._noter_morceau(neuf + f"{SEP}piste 04.mp3", morceaux.lire_etiquettes({}))
    ligne = ligne_de(base, neuf + f"{SEP}piste 04.mp3")
    controler("fichier hors d'atteinte : artiste, album et année ne s'effacent pas",
              (ligne["artiste"], ligne["album"], ligne["annee"], ligne["sous_titre"]) == ("Bowie", "Station to Station", 1976, "Bowie · Station to Station"))
    biblio.fermer()


def essai_annee_de_serie() -> None:
    """L'année d'une série vient de sa fiche : elle reste si l'épisode reste dans la série, sinon elle part."""
    ancien, serie = FILMS + f"{SEP}Dallas{SEP}Saison 1{SEP}Dallas S01E01.mkv", {"rayon": "Séries", "titre": "S01E01", "annee": 0, "saison": 1, "episode": 1}
    for nom, etat, attendue in (("Dallas", FICHE_TROUVEE, 1978), ("Dallas", FICHE_INTROUVABLE, 0), ("Dynastie", FICHE_TROUVEE, 0)):
        biblio = poste("annee")
        ranger(biblio.base, ancien, 3001)
        biblio.base.execute("UPDATE medias SET rayon = 'Séries', serie = 'Dallas', titre = 'S01E01', annee = 1978, fiche_etat = ? WHERE chemin = ?", (etat, ancien))
        nouveau = f"{FILMS}{SEP}{nom}{SEP}S1{SEP}{nom} S01E01.mkv"
        suivre_fichiers(biblio, FILMS, [fiche(nouveau, 3001) | serie | {"serie": nom}], releve() | {nouveau: (3001, DATE_FICHIER)}, True)
        controler(f"épisode renommé vers « {nom} », fiche à l'état {etat} : année {attendue}", ligne_de(biblio.base, nouveau)["annee"] == attendue)
        biblio.fermer()


def essai_files_des_profils() -> None:
    """Mille fichiers renommés : la file d'un profil au repos est réécrite une fois, et validée avec les lignes déplacées."""
    biblio = poste("files")
    base = biblio.base
    lots = [f"{FILMS}{SEP}Lot {n}.mkv" for n in range(1000)]
    for rang, chemin in enumerate(lots):
        ranger(base, chemin, 5000 + rang)
    base.execute("UPDATE profils SET seance = ? WHERE nom = 'Léa'", (json.dumps({"a_suivre": [TEMOIN, *lots], "soiree": True}),))
    base.commit()
    nouveaux = [chemin.replace("Lot", "Serie") for chemin in lots]
    ecritures: list[str] = []
    base.set_trace_callback(lambda ordre: ecritures.append(ordre) if ordre.startswith("UPDATE profils SET seance") else None)
    fiches = [fiche(chemin, 5000 + rang) for rang, chemin in enumerate(nouveaux)]
    suivre_fichiers(biblio, FILMS, fiches, releve() | {f["chemin"]: (f["taille"], DATE_FICHIER) for f in fiches}, True)
    base.set_trace_callback(None)
    controler("profil au repos : sa file suit mille fichiers, dans l'ordre",
              json.loads(base.execute("SELECT seance FROM profils WHERE nom = 'Léa'").fetchone()[0]) == {"a_suivre": [TEMOIN, *nouveaux], "soiree": True})
    controler(f"... en une seule écriture ({len(ecritures)})", len(ecritures) == 1)
    biblio.fermer()

    # Ranger une fiche choisie à la main peut valider la base en plein parcours : la file doit y être déjà.
    biblio = poste("coupure")
    base = biblio.base
    lots = [f"{FILMS}{SEP}Lot {n}.mkv" for n in range(60)]
    for rang, chemin in enumerate(lots):
        ranger(base, chemin, 5000 + rang)
        ranger(base, chemin.replace(FILMS, AILLEURS), 5000 + rang)
        base.execute("UPDATE medias SET fiche_etat = ? WHERE chemin = ?", (FICHE_REFUSEE, chemin))
    ranger(base, FILMS + f"{SEP}Reste.mkv", 1)
    base.executemany("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde) VALUES (?, 'x', '', 'Films', 'video', 1, 3)",
                     [(f"{FILMS}{SEP}Autre {n}.mkv",) for n in range(200)])        # sous la moitié de la source : pas de retrait massif
    base.execute("UPDATE profils SET seance = ? WHERE nom = 'Léa'", (json.dumps({"a_suivre": lots}),))
    base.commit()
    vus_en_place = releve() | {f"{FILMS}{SEP}Autre {n}.mkv": (0, 0.0) for n in range(200)}
    fichier = biblio._dossier_donnees / "mire.sqlite"
    melanges: list[bool] = []

    def valider_et_regarder() -> None:
        valider()
        autre = sqlite3.connect(fichier)        # ne voit que ce qui est validé, comme Mire après une coupure
        en_base = {ligne[0] for ligne in autre.execute("SELECT chemin FROM medias")}
        file = json.loads(autre.execute("SELECT seance FROM profils WHERE nom = 'Léa'").fetchone()[0])["a_suivre"]
        melanges.append(not set(file) <= en_base)
        autre.close()
    valider, biblio._valider = biblio._valider, valider_et_regarder
    suivre_fichiers(biblio, FILMS, [], vus_en_place, True)
    controler("validation en plein parcours : lignes et files ensemble, jamais l'une sans l'autre", melanges != [] and not any(melanges))
    biblio._valider = valider
    biblio.fermer()


def essai_copie_puis_effacement() -> None:
    """Un film copié ailleurs, réuni à l'original comme version, puis l'original effacé : l'historique suit la copie."""
    def copier(vu: int, *, reunir: bool = True) -> Bibliotheque:
        biblio = poste("copie")
        biblio.base.execute("DELETE FROM medias WHERE chemin IN (?, ?)", (BONUS, VERSION))
        poser_fiche(biblio.base, ANCIEN, FICHE_TROUVEE, 348, "Alien")
        biblio.base.execute("UPDATE medias SET vu = ? WHERE chemin = ?", (vu, ANCIEN))
        ranger(biblio.base, DEPLACE, TAILLES[ANCIEN])
        if reunir:
            fiches_base.noter_fiche(biblio, DEPLACE, {"etat": FICHE_TROUVEE, "identifiant": 348, "titre": "Alien"})
        biblio.base.commit()
        return biblio

    def effacer(biblio: Bibliotheque) -> bool:
        """Efface l'original ; vrai si l'historique a suivi."""
        suivre_fichiers(biblio, FILMS, [], {TEMOIN: (TAILLES[TEMOIN], DATE_FICHIER)}, True)
        return biblio.base.execute("SELECT 1 FROM medias WHERE chemin = ?", (ANCIEN,)).fetchone() is None
    biblio = copier(1)
    controler("copie : réunie à un film vu, elle est vue sans avoir été lue", (ligne_de(biblio.base, DEPLACE)["vu"], ligne_de(biblio.base, DEPLACE)["lu_le"]) == (1, 0))
    controler("copie vue par son original seulement : l'historique suit", effacer(biblio) and ligne_de(biblio.base, DEPLACE)["lu_le"] == LU_LE)
    controler("... étiquettes et playlist aussi", len(etiquettes_de(biblio.base, DEPLACE)) == 2
              and biblio.base.execute("SELECT chemin FROM elements").fetchone()[0] == DEPLACE)
    biblio.fermer()

    biblio = copier(1)
    biblio.base.execute("UPDATE medias SET position = 900, lu_le = ? WHERE chemin = ?", (MAINTENANT, DEPLACE))
    controler("copie vraiment lue : sa lecture reste", not effacer(biblio) and ligne_de(biblio.base, DEPLACE)["position"] == 900)
    biblio.fermer()

    biblio = copier(0, reunir=False)
    biblio.base.execute("UPDATE medias SET vu = 1 WHERE chemin = ?", (DEPLACE,))
    controler("titre marqué vu à la main, sans lien avec l'ancien : rien n'y est reporté", not effacer(biblio))
    biblio.fermer()

    # Léa, au repos, a lu la copie depuis : sa reprise y est plus récente que celle de l'original.
    biblio = copier(0)
    lea = biblio.base.execute("SELECT id FROM profils WHERE nom = 'Léa'").fetchone()[0]
    biblio.base.execute("INSERT INTO suivis VALUES (?, ?, 1200, 0, ?)", (lea, DEPLACE, MAINTENANT))
    biblio.base.execute("INSERT INTO dates_vu VALUES (?, ?, ?)", (lea, DEPLACE, MAINTENANT))
    effacer(biblio)
    controler("profil au repos qui a lu la copie : sa reprise reste, une seule ligne",
              [tuple(s) for s in biblio.base.execute("SELECT chemin, position FROM suivis WHERE profil = ?", (lea,))] == [(DEPLACE, 1200)])
    controler("... avec sa date de « vu »", [tuple(d) for d in biblio.base.execute("SELECT chemin, date FROM dates_vu WHERE profil = ?", (lea,))] == [(DEPLACE, MAINTENANT)])
    biblio.fermer()


def essai_copies_disparues() -> None:
    """Deux copies identiques partent ensemble : l'historique ne va pas de l'une à l'autre, il attend leur retour."""
    biblio = poste("copies")
    copie = FILMS + f"{SEP}Double{SEP}Alien (1979).mkv"
    ranger(biblio.base, copie, TAILLES[ANCIEN])
    biblio.base.commit()
    annonces: list[dict] = []
    biblio.fichiersDeplaces.connect(annonces.append)
    biblio._ranger_fichiers(FILMS, "Films", [], True, {"vus": releve(ANCIEN), "complet": True})
    controler("copies disparues : rien n'est annoncé comme déplacé", annonces == [])
    biblio._ranger_fichiers(FILMS, "Films", [], True, {"vus": releve() | {copie: (TAILLES[ANCIEN], DATE_FICHIER)}, "complet": True})
    lectures = {ligne["chemin"]: ligne["lu_le"] for ligne in biblio.base.execute("SELECT chemin, lu_le FROM medias")}
    controler("copies revenues : chacune a gardé son état",
              (lectures.get(ANCIEN), lectures.get(copie)) == (LU_LE, 0) and len(etiquettes_de(biblio.base, ANCIEN)) == 2)
    # L'une des deux seulement est effacée : l'autre reçoit l'historique, comme avant.
    biblio._ranger_fichiers(FILMS, "Films", [], True, {"vus": releve(ANCIEN) | {copie: (TAILLES[ANCIEN], DATE_FICHIER)}, "complet": True})
    controler("une seule copie effacée : l'historique passe à celle qui reste", annonces == [{ANCIEN: copie}] and ligne_de(biblio.base, copie)["lu_le"] == LU_LE)
    biblio.fermer()


def essai_index() -> None:
    """Les deux recherches faites pour chaque fichier déplacé ou disparu ne relisent pas toute une table."""
    biblio = poste("index")
    ordres: list[str] = []
    biblio.base.set_trace_callback(ordres.append)
    ranger(biblio.base, DEPLACE, TAILLES[ANCIEN])
    suivre_fichiers(biblio, FILMS, [], releve(ANCIEN), True)
    biblio.base.set_trace_callback(None)
    for nom, debut in (("fichier de même empreinte", ("SELECT chemin", "CAST(date_fichier")), ("séances d'un fichier", ("UPDATE seances", "SET chemin"))):
        ordre = next(o for o in ordres if all(morceau in o for morceau in debut))
        plan = " ; ".join(ligne["detail"] for ligne in biblio.base.execute("EXPLAIN QUERY PLAN " + ordre))
        controler(f"index pris : {nom} ({plan})", "SEARCH" in plan and "SCAN" not in plan)
    biblio.fermer()


def main() -> int:
    appli = QCoreApplication(sys.argv)  # noqa: F841  (la bibliothèque a des minuteries)
    for essai in (essai_renomme, essai_reporte, essai_etiquettes_en_conflit, essai_synchro, essai_oubli,
                  essai_choix_reportes, essai_reglages, essai_source_remise, essai_morceaux, essai_annee_de_serie,
                  essai_files_des_profils, essai_copie_puis_effacement, essai_copies_disparues, essai_index):
        try:
            essai()
        except AttributeError as manque:        # une fonction pas encore écrite est un échec, pas un arrêt des essais suivants
            controler(f"{essai.__name__} : {manque}", False)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
