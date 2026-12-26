"""
Essai de la bibliothèque sur une arborescence fabriquée : noms chargés d'étiquettes,
épisodes à regrouper, affiche posée dans un dossier.

Lancement : python test_bibliotheque.py   (code de sortie 1 si un contrôle échoue)
Une courte vidéo fabriquée tient lieu de film (voir petite_video.py).
"""

import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
import os  # noqa: E402

os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QTimer, QUrl  # noqa: E402

from mire import seances  # noqa: E402
from mire.bibliotheque import RAYON_PERSO, REVISION_COURANTE, BaseTropRecente, Bibliotheque  # noqa: E402
from mire.constantes import FICHE_CHOISIE, FICHE_TROUVEE  # noqa: E402
from petite_video import petite_video  # noqa: E402

ECHANTILLON = petite_video(Path(tempfile.mkdtemp(prefix="mire_video_")) / "essai.mkv")
FICHIERS = [
    "Films/Blade.Runner.2049.2017.MULTi.2160p.UHD.BluRay.x265-EQUIPE.mkv",
    "Films/Alien (1979) [1080p] [BluRay].mkv",
    "Films/Kaamelott.S01E03.FRENCH.DVDRip.XviD.mkv",          # un épisode égaré chez les films
    "Séries/Engrenages/Saison 1/S01E01.mkv",
    "Séries/Engrenages/Saison 1/S01E02.mkv",
    "Séries/Engrenages/Saison 2/S02E01.mkv",
]
ATTENTE_MAX_MS = 60000


def controler_revisions(dossier: Path, echecs: list[str]) -> None:
    """Les reprises de données suivent le numéro de révision de la base, et une base trop récente est refusée."""
    fichier = dossier / "mire.sqlite"

    def revision() -> int:
        base = sqlite3.connect(fichier)
        try:
            return base.execute("PRAGMA user_version").fetchone()[0]
        finally:
            base.close()

    Bibliotheque(dossier).fermer()
    if revision() != REVISION_COURANTE:
        echecs.append(f"Une base neuve devrait être à la révision {REVISION_COURANTE}, pas {revision()}")
    # Une base d'avant la datation, ou dont la datation a été coupée : une vidéo perso sans date, révision 1.
    base = sqlite3.connect(fichier)
    base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, date_fichier, sonde) "
                 "VALUES ('P:\\MVI_0001.MP4', 'MVI 0001', '', ?, 'video', 1, 1700000000, 1)", (RAYON_PERSO,))
    base.execute("PRAGMA user_version = 1")
    base.commit()
    base.close()
    Bibliotheque(dossier).fermer()
    base = sqlite3.connect(fichier)
    tournage = base.execute("SELECT tournage FROM medias WHERE chemin = 'P:\\MVI_0001.MP4'").fetchone()[0]
    if not tournage or revision() != REVISION_COURANTE:
        echecs.append(f"La vidéo perso sans date n'a pas été reprise (tournage {tournage}, révision {revision()})")
    # Une base écrite par une Mire à venir : refusée sans y toucher.
    base.execute(f"PRAGMA user_version = {REVISION_COURANTE + 1}")
    base.commit()
    base.close()
    try:
        Bibliotheque(dossier).fermer()
        echecs.append("Une base plus récente que cette version a été ouverte")
    except BaseTropRecente:
        if revision() != REVISION_COURANTE + 1:
            echecs.append("Le refus d'une base trop récente l'a modifiée")


def controler_restaurations(dossier: Path, echecs: list[str]) -> None:
    """Une sauvegarde d'une version plus ancienne, à qui il manque des tables, est remise au schéma du jour ;
    une sauvegarde d'une version plus récente est refusée sans rien écraser (audit 0.61, I1)."""
    biblio = Bibliotheque(dossier / "donnees")
    biblio._base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute) "
                         "VALUES ('F:\\temoin.mkv', 'Témoin', '', 'Films', 'video', 1)")
    biblio._base.commit()
    # Chaque cas : les tables retirées de la sauvegarde, et la version de Mire qui les a fait arriver.
    cas = {"sans_seances": ("seances",), "sans_etiquettes": ("etiquettes",),
           "sans_profils": ("profils", "suivis", "code_parental")}
    for nom, tables in cas.items():
        source = dossier / nom
        source.mkdir()
        # Une écriture de fond attend sa validation différée (aucune boucle d'événements ici) : la copie l'attendrait.
        biblio._base.commit()
        copie = sqlite3.connect(source / "mire.sqlite")
        biblio._base.backup(copie)
        for table in tables:
            copie.execute(f"DROP TABLE {table}")
        copie.execute("PRAGMA user_version = 2")     # révision d'une Mire 0.44.6 à 0.61.2
        copie.commit()
        copie.close()
        message = biblio.restaurer(QUrl.fromLocalFile(str(source)))
        if message != "Sauvegarde restaurée.":
            echecs.append(f"Restauration {nom} : {message}")
            continue
        try:
            seances.ouvrir(biblio._base, "F:\\temoin.mkv", 1.0, "")
            biblio.etiquettesPerso()
            biblio.profils()
        except sqlite3.Error as erreur:
            echecs.append(f"Restauration {nom} : table manquante après coup ({erreur})")
        revision = biblio._base.execute("PRAGMA user_version").fetchone()[0]
        if revision != REVISION_COURANTE:
            echecs.append(f"Restauration {nom} : révision {revision} au lieu de {REVISION_COURANTE}")
    # Sauvegarde d'une Mire à venir : refusée, la base en cours garde son contenu.
    source = dossier / "plus_recente"
    source.mkdir()
    biblio._base.commit()
    copie = sqlite3.connect(source / "mire.sqlite")
    biblio._base.backup(copie)
    copie.execute("DELETE FROM medias")
    copie.execute(f"PRAGMA user_version = {REVISION_COURANTE + 1}")
    copie.commit()
    copie.close()
    message = biblio.restaurer(QUrl.fromLocalFile(str(source)))
    restants = biblio._base.execute("SELECT COUNT(*) FROM medias").fetchone()[0]
    if "plus récente" not in message or restants != 1:
        echecs.append(f"Sauvegarde plus récente : « {message} », {restants} titre(s) en base")
    biblio.fermer()


def controler_images_restaurees(dossier: Path, echecs: list[str]) -> None:
    """Une sauvegarde venue d'un autre poste : les images absentes d'ici se refont, avec leur fiche ; les autres restent."""
    biblio = Bibliotheque(dossier / "images")
    ici = dossier / "ici.jpg"
    ici.write_bytes(b"image")
    ailleurs = "C:/Users/Alice/AppData/Local/Mire/affiches/{}.jpg"
    # titre, rayon, série, état de la fiche, vignette, affiche de la série, affiche posée près de la vidéo
    lignes = [("absente", "Films", "", FICHE_TROUVEE, ailleurs.format(1), "", 0), ("presente", "Films", "", FICHE_TROUVEE, str(ici), "", 0),
              ("choisie", "Films", "", FICHE_CHOISIE, ailleurs.format(2), "", 0), ("sans_fiche", "Films", "", 0, ailleurs.format(3), "", 0),
              ("posee", "Films", "", FICHE_TROUVEE, "Z:/film/poster.jpg", "", 1), ("episode", "Séries", "Une série", FICHE_TROUVEE, str(ici), ailleurs.format("tv_9"), 0)]
    for rang, (titre, rayon, serie, etat, vignette, affiche_serie, affiche) in enumerate(lignes, 1):
        biblio._base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, fiche_etat, fiche_id, fiche_le, titre_fiche, vignette, affiche_serie, affiche, sonde) "
                             "VALUES (?, ?, '', ?, 'video', 1, ?, ?, ?, 4e9, 'T', ?, ?, ?, 1)", (f"F:\\{titre}.mkv", titre, rayon, serie, etat, rang if etat else 0, vignette, affiche_serie, affiche))
    biblio._base.commit()
    source = dossier / "autre_poste"
    source.mkdir()
    copie = sqlite3.connect(source / "mire.sqlite")
    biblio._base.backup(copie)
    copie.close()
    biblio.restaurer(QUrl.fromLocalFile(str(source)))
    obtenu = {titre: (bool(vignette), bool(serie), date > 0) for titre, vignette, serie, date in biblio._base.execute("SELECT titre, vignette, affiche_serie, fiche_le FROM medias")}
    # titre : a une vignette, a une affiche de série, fiche gardée pour des mois
    attendu = {"absente": (False, False, False), "presente": (True, False, True), "choisie": (False, False, False), "sans_fiche": (False, False, True),
               "posee": (True, False, True), "episode": (True, False, False)}
    if obtenu != attendu:
        echecs.append(f"Images restaurées : {obtenu} au lieu de {attendu}")
    # Redemandées par leur numéro : une recherche par le titre pourrait rendre un autre film.
    demandes = {(cible, identifiant) for cible, _titre, _annee, _serie, identifiant, _choisie in biblio.sans_fiche(0.0 + 1)}
    if demandes != {("F:\\absente.mkv", 1), ("F:\\choisie.mkv", 3), ("F:\\sans_fiche.mkv", 0), ("serie:Une série", 6)}:
        echecs.append(f"Fiches redemandées après restauration : {demandes}")
    biblio.fermer()


def main() -> int:
    appli = QCoreApplication(sys.argv)
    racine = Path(tempfile.mkdtemp(prefix="mire_essai_"))
    for relatif in FICHIERS:
        (racine / relatif).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ECHANTILLON, racine / relatif)
    affiche = racine / "Séries" / "Engrenages" / "poster.jpg"
    affiche.write_bytes(b"\xff\xd8\xff\xd9")   # il suffit que le fichier existe : on ne l'ouvre pas ici

    (racine / "donnees_essai").mkdir()
    biblio = Bibliotheque(racine / "donnees_essai")
    recus = []
    biblio.parcoursFini.connect(lambda dossier, nombre: recus.append(nombre))
    biblio.ajouterDossier(QUrl.fromLocalFile(str(racine / "Films")), "Films")
    biblio.ajouterDossier(QUrl.fromLocalFile(str(racine / "Séries")), "Séries")

    echecs = []

    def controler() -> None:
        # Les deux parcours, lancés ensemble, se concluent ensemble : un seul « parcoursFini » (voir _conclure_parcours).
        if not recus or biblio._parcours_en_cours or biblio._parcours_a_conclure:
            return
        minuterie.stop()
        if len(recus) != 1:
            echecs.append(f"deux sources parcourues ensemble, {len(recus)} annonces de fin au lieu d'une")
        biblio.montrerRayon("Films")
        films = sorted(l["titre"] for l in biblio.modele_rayon._lignes)
        if films != ["Alien", "Blade Runner 2049"]:
            echecs.append(f"Films : {films}")
        biblio.montrerRayon("Séries")
        series = {l["titre"]: l for l in biblio.modele_rayon._lignes}
        if sorted(series) != ["Engrenages", "Kaamelott"]:
            echecs.append(f"Séries : {sorted(series)}")
        elif series["Engrenages"]["sousTitre"] != "2 saisons · 3 épisodes" or "poster.jpg" not in series["Engrenages"]["vignette"]:
            echecs.append(f"Carte Engrenages : {series['Engrenages']}")
        biblio.montrerSerie("Engrenages")
        episodes = [l["titre"] for l in biblio.modele_rayon._lignes]
        # Sans titre d'épisode dans le nom du fichier, la saison et l'épisode en toutes lettres (audit designer 0.61, I5).
        if episodes != ["Saison 1 · Épisode 1", "Saison 1 · Épisode 2", "Saison 2 · Épisode 1"]:
            echecs.append(f"Épisodes : {episodes}")
        sources = biblio.dossiers()
        if [s["nombre"] for s in sources] != [3, 3]:
            echecs.append(f"Sources : {sources}")
        # Playlist, export en fichier, sauvegarde, puis restauration après une perte.
        chemins_episodes = biblio.cheminsRayon()
        identifiant = biblio.creerPlaylist("Soir calme")
        for chemin in chemins_episodes[:2]:
            biblio.ajouterAPlaylist(identifiant, chemin)
        depot = racine / "depot"
        depot.mkdir()
        biblio.exporterPlaylists(QUrl.fromLocalFile(str(depot)))
        liste = depot / "Soir calme.m3u8"
        if not liste.is_file() or len(liste.read_text(encoding="utf-8").splitlines()) != 3:
            echecs.append("Export de la playlist en .m3u8")
        message = biblio.sauvegarder(QUrl.fromLocalFile(str(depot)))
        if not (depot / "Sauvegarde Mire" / "mire.sqlite").is_file():
            echecs.append(f"Sauvegarde : {message}")
        biblio._base.execute("DELETE FROM elements")
        biblio._base.execute("DELETE FROM playlists")
        biblio._base.commit()
        # Un fichier qui n'est pas une base de Mire est refusé avant tout écrasement.
        intrus = racine / "intrus"
        intrus.mkdir()
        (intrus / "mire.sqlite").write_bytes(b"ceci n'est pas une base")
        avant = biblio._base.execute("SELECT COUNT(*) FROM medias").fetchone()[0]
        message = biblio.restaurer(QUrl.fromLocalFile(str(intrus)))
        if "Rien n'a été changé" not in message or biblio._base.execute("SELECT COUNT(*) FROM medias").fetchone()[0] != avant:
            echecs.append(f"Restauration d'un fichier étranger : {message}")
        biblio.restaurer(QUrl.fromLocalFile(str(depot)))
        # La base d'avant restauration (playlists effacées) est gardée et proposée en tête de liste.
        proposees = biblio.sauvegardesAuto()
        if not proposees or "avant" not in proposees[0]["jour"]:
            echecs.append(f"Base d'avant restauration non proposée : {proposees[:1]}")
        biblio.ouvrirPlaylist(identifiant)
        if biblio.cheminsPlaylist() != chemins_episodes[:2]:
            echecs.append(f"Restauration : playlist relue {biblio.cheminsPlaylist()}")
        message = biblio.importerPlaylist(QUrl.fromLocalFile(str(liste)))
        if "2 titres sur 2" not in message:
            echecs.append(f"Import de la liste : {message}")
        # Le chemin est rendu tel que la bibliothèque l'a rangé, comme le fera la page Réglages.
        biblio.retirerDossier(next(s["chemin"] for s in sources if s["rayon"] == "Films"))
        if len(biblio.dossiers()) != 1:
            echecs.append("Le retrait d'une source n'a pas été pris en compte")
        appli.quit()

    minuterie = QTimer()
    minuterie.timeout.connect(controler)
    minuterie.start(200)
    QTimer.singleShot(ATTENTE_MAX_MS, lambda: (echecs.append("Parcours trop long"), appli.quit()))
    appli.exec()
    controler_revisions(racine / "donnees_revisions", echecs)
    controler_restaurations(racine / "restaurations", echecs)
    (racine / "images_restaurees").mkdir()
    controler_images_restaurees(racine / "images_restaurees", echecs)

    for echec in echecs:
        print("ÉCHEC ", echec)
    print("Bibliothèque : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.stdout.flush()
    biblio.fermer()
    # Sortie directe : le fil des vignettes peut encore tenir un lecteur mpv ouvert.
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
