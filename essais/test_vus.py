"""
Essai : marquer un titre comme vu, le remettre à voir, l'annuler ; renommer et supprimer une playlist ; et les mêmes
gestes entre deux postes synchronisés, y compris avec un poste d'une version qui ne les connaît pas.

Lancement : python test_vus.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import profils  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.synchro import exporter, integrer  # noqa: E402

TITRES = (("Alien.mkv", "Films", 1), ("Aliens.mkv", "Films", 1), ("Brazil.mkv", "Films", 0), ("Brazil 4K.mkv", "Films", 0),
          ("Dallas S01E01.mkv", "Séries", 0), ("Dallas S01E02.mkv", "Séries", 0))
DUREE_S = 6000.0
JOUR_S = 86400

echecs = 0


def controler(quoi: str, vrai: bool) -> None:
    global echecs
    print(f"  {'ok    ' if vrai else 'ÉCHEC '} {quoi}")
    echecs += not vrai


def poste(racine: Path, nom: str) -> Bibliotheque:
    """Un poste sans fichiers réels : ses titres sont rangés directement dans la base, sous un chemin qui lui est propre."""
    biblio = Bibliotheque(racine / nom)
    for rayon in ("Films", "Séries"):
        biblio.base.execute("INSERT INTO dossiers VALUES (?, ?)", (f"{nom}:\\{rayon}", rayon))
    for rang, (fichier, rayon, saga) in enumerate(TITRES):
        serie = "Dallas" if rayon == "Séries" else ""
        biblio.base.execute(
            "INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, serie, saison, episode, saga_id, saga, fiche_etat, fiche_id) "
            "VALUES (?, ?, '', ?, 'video', ?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (chemin(nom, fichier), Path(fichier).stem, rayon, DUREE_S, rang + 1, serie, int(bool(serie)), rang if serie else 0,
             saga, "Alien" if saga else "", 100 + rang))
    biblio.base.execute("UPDATE medias SET version_de = ? WHERE chemin = ?", (chemin(nom, "Brazil.mkv"), chemin(nom, "Brazil 4K.mkv")))
    biblio.base.commit()
    biblio.relire_tout()
    return biblio


def chemin(nom: str, fichier: str) -> str:
    rayon = next(r for f, r, _ in TITRES if f == fichier)
    return f"{nom}:\\{rayon}\\{fichier}"


def etat(biblio: Bibliotheque, nom: str, fichier: str) -> tuple:
    return tuple(biblio.base.execute("SELECT vu, position, lu_le > 0 FROM medias WHERE chemin = ?", (chemin(nom, fichier),)).fetchone())


def reculer(biblio: Bibliotheque, duree_s: float) -> None:
    """Vieillit tout ce que ce poste a daté : les gestes suivants sont nettement plus récents, sans attendre."""
    biblio.base.execute("UPDATE medias SET lu_le = lu_le - ? WHERE lu_le > 0", (duree_s,))
    biblio.base.execute("UPDATE dates_vu SET date = date - ?", (duree_s,))
    biblio.base.execute("UPDATE playlists SET modifie = modifie - ?", (duree_s,))
    biblio.base.execute("UPDATE playlists_retirees SET date = date - ?", (duree_s,))
    biblio.base.commit()


def essais_du_geste(racine: Path) -> None:
    b = poste(racine, "G")
    alien, brazil = chemin("G", "Alien.mkv"), chemin("G", "Brazil.mkv")
    b.noterPosition(alien, 1200.0, DUREE_S)
    avant = tuple(b.base.execute("SELECT position, vu, lu_le FROM medias WHERE chemin = ?", (alien,)).fetchone())
    b.marquerVu(alien, True)
    controler("marqué vu : la position s'efface, la date de lecture reste", etat(b, "G", "Alien.mkv") == (1, 0.0, 1))
    controler("... et le geste se dit", b.marquageDit() == "« Alien » est marqué comme vu")
    b.annulerMarquage()
    controler("annuler rend la position et la date exactes", tuple(b.base.execute("SELECT position, vu, lu_le FROM medias WHERE chemin = ?", (alien,)).fetchone()) == avant)
    controler("... et ne se propose plus", b.marquageDit() == "")
    b.marquerVu(brazil, True)
    controler("un titre jamais ouvert, marqué vu, n'a pas de date de lecture", etat(b, "G", "Brazil.mkv") == (1, 0.0, 0))
    controler("... ni de place dans « À suivre »", brazil not in b.modele_reprendre.chemins())
    controler("toutes les versions du film suivent", etat(b, "G", "Brazil 4K.mkv")[0] == 1)
    b.noterPosition(alien, DUREE_S, DUREE_S)
    b.marquerVu(alien, False)
    controler("remis à voir : comme jamais ouvert", etat(b, "G", "Alien.mkv") == (0, 0.0, 0))
    b.marquerVu("serie:Dallas", True)
    controler("une série entière", b.etatVu("serie:Dallas") == {"nombre": 2, "vus": 2} and b.marquageDit() == "2 épisodes marqués comme vus")
    b.marquerVu("saga:1", True)
    controler("une saga entière", b.etatVu("saga:1") == {"nombre": 2, "vus": 2} and b.marquageDit() == "2 films marqués comme vus")
    b.oublierMarquage()
    b.marquerVu("saga:1", True)
    controler("rien à changer : rien n'est annoncé", b.marquageDit() == "")
    b.marquerVu("station:detente", True)
    controler("une carte qui n'est pas un titre est ignorée", b.marquageDit() == "")
    b.fermer()


def essais_des_profils(racine: Path) -> None:
    b = poste(racine, "P")
    b.marquerVu(chemin("P", "Alien.mkv"), True)
    lire = lambda: {tuple(ligne) for ligne in b.base.execute("SELECT profil, chemin FROM dates_vu")}  # noqa: E731
    premier = profils.creer(b.base, "Cléa")
    controler("le premier profil hérite des dates du poste", lire() == {(premier, chemin("P", "Alien.mkv"))})
    second = profils.creer(b.base, "Milo")
    profils.basculer(b.base, second, {})
    b.marquerVu(chemin("P", "Brazil.mkv"), True)
    profils.basculer(b.base, premier, {})
    controler("chacun garde ses « vu »", etat(b, "P", "Alien.mkv")[0] == 1 and etat(b, "P", "Brazil.mkv")[0] == 0)
    profils.retirer(b.base, second)
    profils.retirer(b.base, premier)
    controler("le dernier profil retiré rend ses dates au poste", lire() == {(0, chemin("P", "Alien.mkv"))})
    b.fermer()


def essais_de_synchronisation(racine: Path) -> None:
    a, b = poste(racine, "A"), poste(racine, "B")
    for biblio, nom in ((a, "A"), (b, "B")):
        biblio.noterPosition(chemin(nom, "Alien.mkv"), DUREE_S, DUREE_S)
        biblio.noterPosition(chemin(nom, "Aliens.mkv"), 900.0, DUREE_S)
        reculer(biblio, 3 * JOUR_S)

    a.marquerVu(chemin("A", "Alien.mkv"), False)
    integrer(a.base, exporter(b.base))
    controler("l'ancien « vu » de l'autre poste ne revient pas", etat(a, "A", "Alien.mkv") == (0, 0.0, 0))
    integrer(b.base, exporter(a.base))
    controler("« à voir » passe à l'autre poste", etat(b, "B", "Alien.mkv") == (0, 0.0, 0))

    a.marquerVu(chemin("A", "Aliens.mkv"), True)
    integrer(b.base, exporter(a.base))
    controler("« vu » passe à l'autre poste, et y efface la position", etat(b, "B", "Aliens.mkv")[:2] == (1, 0.0))

    # B rouvre un film vu, sans savoir que A l'a remis à voir entre-temps.
    b.marquerVu(chemin("B", "Brazil.mkv"), True)
    integrer(a.base, exporter(b.base))
    reculer(a, JOUR_S)
    reculer(b, JOUR_S)
    a.marquerVu(chemin("A", "Brazil.mkv"), False)
    time.sleep(0.01)
    b.noterPosition(chemin("B", "Brazil.mkv"), 700.0, DUREE_S)
    integrer(a.base, exporter(b.base))
    controler("rouvrir un film vu ailleurs ne le remarque pas vu ici, mais sa position suit", etat(a, "A", "Brazil.mkv") == (0, 700.0, 1))
    integrer(b.base, exporter(a.base))
    controler("... et l'autre poste apprend « à voir » sans perdre sa position", etat(b, "B", "Brazil.mkv") == (0, 700.0, 1))

    # Un épisode vu jusqu'au bout ailleurs : « vu », et sa date de lecture, dont dépend l'épisode suivant.
    b.noterPosition(chemin("B", "Dallas S01E01.mkv"), DUREE_S, DUREE_S)
    integrer(a.base, exporter(b.base))
    controler("un épisode fini ailleurs est vu ici, avec sa date de lecture", etat(a, "A", "Dallas S01E01.mkv") == (1, 0.0, 1))

    # Un poste d'avant la 0.66 : ni « vus » ni « playlists_retirees ».
    ancien = exporter(b.base)
    del ancien["vus"], ancien["playlists_retirees"]
    a.marquerVu(chemin("A", "Dallas S01E01.mkv"), False)
    integrer(a.base, ancien)
    controler("une version plus ancienne ne fait pas revenir un « vu » corrigé", etat(a, "A", "Dallas S01E01.mkv")[0] == 0)
    b.noterPosition(chemin("B", "Dallas S01E02.mkv"), DUREE_S, DUREE_S)
    ancien = exporter(b.base)
    del ancien["vus"], ancien["playlists_retirees"]
    integrer(a.base, ancien)
    controler("... mais ses « vu » nouveaux arrivent", etat(a, "A", "Dallas S01E02.mkv")[0] == 1)
    controler("une entrée mal formée est refusée seule", integrer(a.base, exporter(b.base) | {"vus": {"films/alien.mkv": [1, time.time() + 9 * JOUR_S], "x": "?"}}) == 0
              and etat(a, "A", "Alien.mkv")[0] == 0)

    # --- Playlists ---
    soir = a.creerPlaylist("Soir")
    a.ajouterAPlaylist(soir, chemin("A", "Alien.mkv"))
    a.creerPlaylist("Été")
    controler("un nom déjà pris est refusé, accents et majuscules compris", a.renommerPlaylist(soir, " ÉTÉ ") != "" and a.renommerPlaylist(soir, "  ") != "")
    noms = lambda biblio: [p["nom"] for p in biblio.base.execute("SELECT nom FROM playlists ORDER BY id")]  # noqa: E731
    controler("renommer", a.renommerPlaylist(soir, "Dimanche  soir") == "" and noms(a) == ["Dimanche soir", "Été"])
    integrer(b.base, exporter(a.base))
    vieil_etat = exporter(b.base)
    reculer(a, 60)
    reculer(b, 60)
    a.supprimerPlaylist(soir)
    controler("supprimer, sans toucher aux titres", noms(a) == ["Été"] and not a.base.execute("SELECT 1 FROM elements").fetchone()
              and etat(a, "A", "Alien.mkv") is not None)
    for playlist in vieil_etat["playlists"]:
        playlist["modifie"] -= 60
    integrer(a.base, vieil_etat)
    controler("la playlist supprimée ne revient pas de l'autre poste", noms(a) == ["Été"])
    integrer(b.base, exporter(a.base))
    controler("... et disparaît de l'autre poste", noms(b) == ["Été"])
    controler("... qui le retient pour un troisième", len(exporter(b.base)["playlists_retirees"]) == 1)
    a.fermer()
    b.fermer()


def main() -> int:
    appli = QCoreApplication(sys.argv)  # noqa: F841  (les minuteries de la bibliothèque en ont besoin)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        essais_du_geste(Path(dossier))
        essais_des_profils(Path(dossier))
        essais_de_synchronisation(Path(dossier))
    print("Tout passe." if not echecs else f"{echecs} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
