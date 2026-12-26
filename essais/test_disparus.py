"""
Essai du suivi des fichiers disparus, revenus, déplacés ou renommés (suivi_fichiers.suivre_fichiers).

De petits fichiers de tailles différentes tiennent lieu de vidéos : rien ici ne les ouvre, seuls leur
chemin, leur taille et leur date comptent. Contrôle qu'un fichier supprimé est masqué puis oublié, qu'un
dossier injoignable ne fait rien disparaître, qu'un renommage garde l'historique, qu'une disparition
massive attend une confirmation, et (sous Windows) que les jonctions ne faussent pas le relevé.
Lancement : python test_disparus.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire.bibliotheque import OUBLI_APRES_S, REPOS_FICHIER_S, RETRAIT_MASSIF_MIN, Bibliotheque, relever  # noqa: E402

ATTENTE_MAX_S = 20
POSITION_S = 1234.0
DUREE_S = 6000.0
echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def controler_jonctions() -> None:
    """Les raccourcis de dossiers de Windows : ceux de « Documents » refusent l'accès, d'autres bouclent, d'autres sont voulus."""
    racine = Path(tempfile.mkdtemp(prefix="mire_jonctions_"))
    source, autre_disque = racine / "Documents", racine / "Autre disque"
    (source / "Vacances").mkdir(parents=True)
    autre_disque.mkdir()
    (source / "Vacances" / "plage.mp4").write_bytes(b"x")
    (autre_disque / "film.mkv").write_bytes(b"x")

    def joindre(lien: Path, cible: Path) -> Path:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(lien), str(cible)], check=True, capture_output=True)
        return lien

    def noms() -> list[str]:
        return sorted(Path(chemin).name for chemin in relever(str(source))[0])

    # « Ma musique » : Windows y refuse la lecture à tout le monde, sur la jonction et non sur sa cible.
    refusee = joindre(source / "Ma musique", autre_disque)
    subprocess.run(["icacls", str(refusee), "/deny", "*S-1-1-0:(RD)", "/L"], check=True, capture_output=True)
    vus, complet = relever(str(source))
    controler(f"une jonction refusée par Windows ne rend pas le relevé incomplet ({len(vus)} fichier)", complet and len(vus) == 1)

    # Une à la fois : suivies ensemble, des boucles se multiplieraient, et un défaut ferait durer l'essai des minutes.
    for quoi, lien, cible in (("la source", source / "Vacances" / "retour", source), ("un dossier de la source", source / "raccourci", source / "Vacances")):
        joindre(lien, cible)
        controler(f"une jonction vers {quoi} ne crée pas de doublon ({len(noms())} fichier)", noms() == ["plage.mp4"])
        lien.rmdir()

    # Un second disque monté dans un dossier est aussi une jonction : ses films restent dans Mire.
    joindre(source / "Disque 2", autre_disque)
    joindre(autre_disque / "boucle", autre_disque)
    controler(f"une jonction vers un autre disque est suivie, une fois ({noms()})", noms() == ["film.mkv", "plage.mp4"])
    autre_disque.rename(racine / "Débranché")
    controler("ce disque absent rend le relevé incomplet : ses films ne disparaissent pas", not relever(str(source))[1])
    shutil.rmtree(racine, ignore_errors=True)


def main() -> int:
    appli = QCoreApplication(sys.argv)
    racine = Path(tempfile.mkdtemp(prefix="mire_disparus_"))
    films, ailleurs = racine / "Films", racine / "Ailleurs"
    films.mkdir()
    ailleurs.mkdir()
    (racine / "donnees").mkdir()
    ancien = time.time() - 10 * REPOS_FICHIER_S - 3600
    poses = 0

    def poser(dossier: Path, nom: str) -> Path:
        # Chaque fichier a sa taille et sa date : c'est ce couple qui le fait reconnaître après un renommage.
        nonlocal poses
        poses += 1
        fichier = dossier / nom
        fichier.write_bytes(b"x" * (1000 + poses))
        os.utime(fichier, (ancien + poses, ancien + poses))     # une seconde d'écart : assez pour les distinguer, et tous restent « au repos »
        return fichier

    def attendre(condition) -> None:
        fin = time.time() + ATTENTE_MAX_S
        while not condition() and time.time() < fin:
            appli.processEvents()
            time.sleep(0.02)

    def actualiser() -> None:
        biblio._dernier_parcours = 0        # l'essai n'attend pas la pause entre deux parcours
        biblio.actualiser()
        attendre(lambda: not biblio._parcours_en_cours)

    def presents() -> list[str]:
        return [ligne["titre"] for ligne in biblio.base.execute("SELECT titre FROM presents ORDER BY titre")]

    def ligne(titre: str):
        return biblio.base.execute("SELECT * FROM medias WHERE titre = ?", (titre,)).fetchone()

    def chemin(fichier: Path) -> str:
        # Mire écrit les chemins à sa façon (barres du dossier tel que Qt le rend) : on les compare par leur fin.
        return next(l["chemin"] for l in biblio.base.execute("SELECT chemin FROM medias") if Path(l["chemin"]) == fichier)

    def source_de(dossier: Path) -> dict:
        return next(d for d in biblio.dossiers() if Path(d["chemin"]) == dossier)

    def nombre() -> int:
        return biblio.base.execute("SELECT COUNT(*) FROM medias").fetchone()[0]

    premier = poser(films, "Premier (1990).mkv")
    second = poser(films, "Second (1995).mkv")
    troisieme = poser(films, "Troisieme (2000).mkv")
    biblio = Bibliotheque(racine / "donnees")
    parcours = []
    biblio.parcoursFini.connect(lambda dossier, nombre_trouves: parcours.append(nombre_trouves))
    biblio.ajouterDossier(QUrl.fromLocalFile(str(films)), "Films")
    attendre(lambda: len(parcours) == 1)
    controler("les trois films sont rangés avec leur taille", presents() == ["Premier", "Second", "Troisieme"] and ligne("Premier")["taille"] == premier.stat().st_size)

    # --- Relevé d'un dossier ---
    controler("relevé complet d'un dossier qui répond", relever(str(films))[1] and len(relever(str(films))[0]) == 3)
    controler("relevé incomplet d'un dossier injoignable", relever(str(racine / "nulle part")) == ({}, False))

    # --- Disparu, puis revenu ---
    sauvegarde = racine / "troisieme.sauf"
    shutil.copy2(troisieme, sauvegarde)
    troisieme.unlink()
    actualiser()
    controler("un fichier supprimé est masqué, sa ligne reste en base", presents() == ["Premier", "Second"] and ligne("Troisieme")["absent_depuis"] > 0)
    controler("la source ne compte plus que les titres présents", biblio.dossiers()[0]["nombre"] == 2)
    shutil.copy2(sauvegarde, troisieme)
    actualiser()
    controler("le fichier revenu reparaît", presents() == ["Premier", "Second", "Troisieme"] and ligne("Troisieme")["absent_depuis"] == 0)

    # --- Dossier injoignable : rien ne disparaît ---
    films.rename(racine / "Films éteint")
    actualiser()
    controler("dossier injoignable (NAS éteint) : aucun titre masqué", presents() == ["Premier", "Second", "Troisieme"])
    (racine / "Films éteint").rename(films)

    # --- Renommé : l'historique suit ---
    biblio.noterPosition(chemin(second), POSITION_S, DUREE_S)
    playlist = biblio.creerPlaylist("Soirée")
    biblio.ajouterAPlaylist(playlist, chemin(second))
    renomme = films / "Deuxieme volet (1995).mkv"
    second.rename(renomme)
    actualiser()
    suivi = ligne("Deuxieme volet")
    controler("un fichier renommé garde sa ligne (pas de doublon)", nombre() == 3 and ligne("Second") is None and suivi is not None)
    controler("... sa position de lecture", suivi is not None and suivi["position"] == POSITION_S and Path(suivi["chemin"]) == renomme)
    controler("... et sa place dans la playlist", [e["chemin"] for e in biblio.base.execute("SELECT chemin FROM elements WHERE playlist = ?", (playlist,))] == [chemin(renomme)])

    # --- Déplacé vers une autre source, parcourue la première ---
    biblio.ajouterDossier(QUrl.fromLocalFile(str(ailleurs)), "Films")
    attendre(lambda: not biblio._parcours_en_cours)
    deplace = ailleurs / renomme.name
    shutil.move(renomme, deplace)
    biblio._lancer_parcours(source_de(ailleurs)["chemin"], "Films", leger=True)
    attendre(lambda: not biblio._parcours_en_cours)
    controler("arrivé dans l'autre source avant d'être constaté manquant : rangé comme nouveau", nombre() == 4)
    actualiser()
    suivi = biblio.base.execute("SELECT * FROM medias WHERE chemin = ?", (chemin(deplace),)).fetchone()
    controler("l'ancien titre lui cède son historique et s'efface", nombre() == 3 and suivi["position"] == POSITION_S)
    controler("... playlist comprise", [e["chemin"] for e in biblio.base.execute("SELECT chemin FROM elements WHERE playlist = ?", (playlist,))] == [chemin(deplace)])

    # --- Disparition massive : confirmation demandée ---
    lot = [poser(films, f"Lot {n:02d} (2010).mkv") for n in range(RETRAIT_MASSIF_MIN + 2)]
    actualiser()
    avant = len(presents())
    for fichier in lot[:RETRAIT_MASSIF_MIN + 1]:
        fichier.unlink()
    actualiser()
    source = source_de(films)
    controler("plus de la moitié d'une source disparaît : rien n'est masqué", len(presents()) == avant)
    controler("... et la source le signale", source["introuvables"] == RETRAIT_MASSIF_MIN + 1)
    biblio.confirmerRetrait(source["chemin"])
    attendre(lambda: not biblio._parcours_en_cours)
    source = source_de(films)
    controler("après confirmation, les titres sont masqués", len(presents()) == avant - (RETRAIT_MASSIF_MIN + 1) and source["introuvables"] == 0)

    # --- Oubli après trente jours ---
    lignes_avant = nombre()
    biblio.base.execute("UPDATE medias SET absent_depuis = ? WHERE titre = 'Lot 00'", (time.time() - OUBLI_APRES_S - 60,))
    biblio.base.commit()
    actualiser()
    controler("un titre masqué depuis plus de trente jours est oublié, les autres attendent", nombre() == lignes_avant - 1 and ligne("Lot 00") is None and ligne("Lot 01") is not None)

    biblio.fermer()
    shutil.rmtree(racine, ignore_errors=True)
    if sys.platform == "win32":
        controler_jonctions()
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
