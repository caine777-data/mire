"""
Essai : la page d'une série (saisons, épisode à voir), le repère d'un épisode hors de sa page, « vu » pour une saison
entière, et les playlists cochées depuis le cartouche d'un titre.

Lancement : python test_series.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import series  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

SERIE = "Brigade des canaux"
DUREE_S = 3000.0
echecs = 0


def controler(quoi: str, vrai: bool) -> None:
    global echecs
    print(f"  {'ok    ' if vrai else 'ÉCHEC '} {quoi}")
    echecs += not vrai


def episode(saison: int, numero: int, vu: int = 0, position: float = 0.0, lu_le: float = 0.0) -> dict:
    return {"saison": saison, "episode": numero, "vu": vu, "position": position, "lu_le": lu_le}


def essais_des_regles() -> None:
    def trouve(*episodes: dict) -> tuple:
        suivant, geste = series.a_voir(episodes)
        return suivant["saison"], suivant["episode"], geste

    controler("une série vide n'a rien à voir", series.a_voir([]) is None)
    controler("rien de vu : on commence, et pas par un épisode hors saison", trouve(episode(0, 1), episode(1, 1), episode(1, 2)) == (1, 1, series.COMMENCER))
    controler("dernier épisode commencé : on le reprend", trouve(episode(1, 1, 1, lu_le=5), episode(1, 2, position=600, lu_le=9)) == (1, 2, series.REPRENDRE))
    controler("dernier épisode fini : le suivant, d'une saison à l'autre",
              trouve(episode(1, 1), episode(1, 2, 1, lu_le=9), episode(2, 1)) == (2, 1, series.SUIVRE))
    controler("le suivant déjà marqué vu est sauté", trouve(episode(1, 1, 1, lu_le=9), episode(1, 2, 1), episode(1, 3)) == (1, 3, series.SUIVRE))
    controler("fin atteinte, un épisode sauté reste : on y va", trouve(episode(1, 1), episode(1, 2, 1, lu_le=9)) == (1, 1, series.SUIVRE))
    controler("tout est vu : on revoit depuis le début", trouve(episode(1, 1, 1, lu_le=3), episode(1, 2, 1, lu_le=9)) == (1, 1, series.REVOIR))
    controler("un vrai début ne compte qu'au-delà de trente secondes", trouve(episode(1, 1, position=10, lu_le=9)) == (1, 1, series.COMMENCER))
    controler("un épisode à peine essayé se repropose, au lieu du suivant",
              trouve(episode(1, 1, position=12, lu_le=9), episode(1, 2)) == (1, 1, series.COMMENCER)
              and trouve(episode(1, 1, 1, lu_le=5), episode(1, 2, position=12, lu_le=9), episode(1, 3)) == (1, 2, series.SUIVRE))
    noms = [(s["nom"], s["nombre"], s["vus"]) for s in series.saisons([episode(0, 1), episode(2, 1), episode(1, 1, 1), episode(1, 2)])]
    controler("saisons comptées, hors saison à la fin", noms == [("Saison 1", 2, 1), ("Saison 2", 1, 0), ("Hors saison", 1, 0)])


def essais_de_la_base(dossier: Path) -> None:
    b = Bibliotheque(dossier)
    b.base.execute("INSERT INTO dossiers VALUES ('X:\\Séries', 'Séries')")
    for saison, numero, titre in ((1, 1, "Crue"), (1, 2, "S01E02"), (2, 1, "Crue"), (2, 2, "Vannes")):
        b.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, serie, saison, episode) "
                       "VALUES (?, ?, ?, 'Séries', 'video', ?, 1, ?, ?, ?)",
                       (f"X:\\Séries\\s{saison}e{numero}.mkv", titre, SERIE, DUREE_S, SERIE, saison, numero))
    b.base.commit()
    b.relire_tout()

    page = b.pageSerie(SERIE.upper())
    controler("la page liste les épisodes, quelle que soit la casse du nom", [e["repere"] for e in page["episodes"]] == ["S1 É1", "S1 É2", "S2 É1", "S2 É2"])
    controler("elle dit par où commencer", (page["suivant"]["repere"], page["suivant"]["geste"]) == ("S1 É1", series.COMMENCER))
    controler("une série inconnue rend une page vide", b.pageSerie("Personne") == {})

    b.chercher("Crue")
    lignes = b.modele_rayon._lignes
    controler("hors de sa page, un épisode porte sa série et son repère",
              sorted((e["serie"], e["repere"]) for e in lignes) == [(SERIE, "S1 É1"), (SERIE, "S2 É1")])
    b.montrerRayon("Séries")
    controler("la carte d'une série n'a pas de repère", [(e["serie"], e["repere"]) for e in b.modele_rayon._lignes] == [("", "")])

    saison1 = f"saison:1:{SERIE}"
    b.marquerVu(saison1, True)
    controler("une saison se marque seule", (b.etatVu(saison1), b.etatVu(f"saison:2:{SERIE}")) == ({"nombre": 2, "vus": 2}, {"nombre": 2, "vus": 0}))
    controler("et le dit en épisodes", b.marquageDit() == "2 épisodes marqués comme vus")
    controler("la suite passe à la saison 2", b.pageSerie(SERIE)["suivant"]["repere"] == "S2 É1")
    b.annulerMarquage()
    controler("le geste s'annule", b.etatVu(saison1)["vus"] == 0)

    crue = "X:\\Séries\\s1e1.mkv"
    soir, route = b.creerPlaylist("Dimanche soir"), b.creerPlaylist("Route des vacances")
    b.creerPlaylistParRegles("Courts")
    b.ajouterAPlaylist(soir, crue)
    b.ajouterAPlaylist(soir, crue)
    b.ajouterAPlaylist(route, "X:\\Séries\\s2e2.mkv")
    coches = {p["nom"]: (p["dedans"], p["nombre"]) for p in b.playlistsDe(crue)}
    controler("playlists manuelles seules, cochées où le titre est", coches == {"Dimanche soir": (True, 2), "Route des vacances": (False, 1)})
    b.retirerDePlaylist(soir, crue)
    controler("décocher retire toutes ses places", {p["nom"]: p["nombre"] for p in b.playlistsDe(crue)} == {"Dimanche soir": 0, "Route des vacances": 1})

    # Déplacer à la télécommande : la ligne bouge à l'écran, la base attend qu'on la pose.
    un, deux, trois = crue, "X:\\Séries\\s1e2.mkv", "X:\\Séries\\s2e2.mkv"
    for titre in (un, deux, trois):
        b.ajouterAPlaylist(soir, titre)
    en_base = lambda: [l[0] for l in b.base.execute("SELECT chemin FROM elements WHERE playlist = ? ORDER BY rang", (soir,))]  # noqa: E731
    b.ouvrirPlaylist(soir)
    b.glisserElement(0, 1)
    b.glisserElement(1, 2)
    controler("descendre de deux places ne change que l'écran", (b.cheminsPlaylist(), en_base()) == ([deux, trois, un], [un, deux, trois]))
    b.annulerGlissement()
    controler("annuler rend l'ordre d'avant", b.cheminsPlaylist() == [un, deux, trois])
    b.glisserElement(2, 1)
    b.glisserElement(0, -1)
    b.glisserElement(2, 3)
    b.poserElements()
    controler("poser écrit l'ordre ; au bout de la liste, rien ne bouge", b.cheminsPlaylist() == en_base() == [un, trois, deux])
    controler("infos dit le repère et l'état", (b.infos(crue)["repere"], b.infos(crue)["vu"]) == ("S1 É1", False))


def main() -> int:
    appli = QCoreApplication(sys.argv)
    essais_des_regles()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        essais_de_la_base(Path(dossier))
        appli.processEvents()
        print(f"  {echecs} échec(s)")
        sys.stdout.flush()
        # Sortie directe, comme l'appli : les fils de fond tournent encore.
        os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
