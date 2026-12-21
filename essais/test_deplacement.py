"""
Essai : un fichier renommé ou déplacé emmène TOUT ce qui le désigne par son chemin, et l'oubli n'en laisse rien de nuisible.

Contrôle les deux chemins de suivi_fichiers.suivre_fichiers (la ligne déplacée, et le report sur un titre déjà
rangé comme nouveau), l'oubli après trente jours, et ce que la synchronisation en fait ensuite entre deux postes ;
puis les réglages par titre et la file de la dernière séance, qui sont dans reglages.json et non dans la base.
Les relevés de dossier sont fabriqués : aucun fichier n'est ouvert, et l'on voit la base telle que suivre_fichiers
la laisse, avant que la fin du parcours ne recalcule bonus et versions.
Lancement : python test_deplacement.py   (code de sortie 1 si un contrôle échoue)
"""

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import etiquettes, profils, seances, synchro  # noqa: E402
from mire.bibliotheque import OUBLI_APRES_S, Bibliotheque  # noqa: E402
from mire.constantes import FICHE_CHOISIE, FICHE_INTROUVABLE, FICHE_REFUSEE, FICHE_TROUVEE  # noqa: E402
from mire.reglages import Reglages  # noqa: E402
from mire.suivi_fichiers import suivre_fichiers  # noqa: E402

FILMS, AILLEURS = "F:\\Films", "G:\\Ailleurs"
ANCIEN = FILMS + "\\Alien (1979).mkv"
RENOMME = FILMS + "\\Alien, le huitieme passager (1979).mkv"
DEPLACE = AILLEURS + "\\Alien (1979).mkv"
BONUS = FILMS + "\\Alien (1979)-trailer.mkv"
VERSION = FILMS + "\\Alien (1979) 4K.mkv"
TEMOIN = FILMS + "\\Brazil (1985).mkv"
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
                                    ("dates_vu", "chemin", 2), ("seances", "chemin", 1)):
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
    anciens = [f"{FILMS}\\Lot {n}.mkv" for n in range(nombre)]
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
    reglages.suivre_deplacements({"X:\\inconnu.mkv": "X:\\autre.mkv"})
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


def main() -> int:
    appli = QCoreApplication(sys.argv)  # noqa: F841  (la bibliothèque a des minuteries)
    for essai in (essai_renomme, essai_reporte, essai_etiquettes_en_conflit, essai_synchro, essai_oubli,
                  essai_choix_reportes, essai_reglages, essai_source_remise):
        try:
            essai()
        except AttributeError as manque:        # une fonction pas encore écrite est un échec, pas un arrêt des essais suivants
            controler(f"{essai.__name__} : {manque}", False)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
