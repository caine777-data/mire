"""
Essai des profils de la famille : reprises séparées, profil enfant restreint, code parental, synchronisation.

Lancement : python test_profils.py   (code de sortie 1 si un contrôle échoue)
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import profils, synchro  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

FILM, DESSIN_ANIME, EPISODE = "D:\\Films\\Alpha.mkv", "D:\\Jeunesse\\Beta.mkv", "S:\\Dallas\\E1.mkv"


def main() -> int:
    application = QCoreApplication.instance() or QCoreApplication(sys.argv)
    echecs: list[str] = []

    def controler(condition: bool, quoi: str) -> None:
        if not condition:
            echecs.append(quoi)

    with tempfile.TemporaryDirectory() as dossier:
        biblio = Bibliotheque(Path(dossier))
        base = biblio.base
        assert biblio.creerCategorie("Jeunesse") == ""
        for chemin, titre, rayon in ((FILM, "Alpha", "Films"), (DESSIN_ANIME, "Beta", "Jeunesse"), (EPISODE, "E1", "Séries")):
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde) "
                         "VALUES (?, ?, '', ?, 'video', 6000, 1, 1)", (chemin, titre, rayon))
        base.commit()

        def position(chemin: str) -> float:
            return base.execute("SELECT position FROM medias WHERE chemin = ?", (chemin,)).fetchone()[0]

        def visibles() -> set[str]:
            return {ligne["titre"] for ligne in base.execute("SELECT titre FROM presents")}

        # Sans profil, rien ne change : l'historique du poste est celui de tout le monde.
        biblio.noterPosition(FILM, 1200.0, 6000.0)
        controler(biblio.profils() == [] and biblio.profilActif() == {}, "aucun profil au départ")

        # Le premier profil hérite de l'historique ; le deuxième part de zéro.
        controler(biblio.creerProfil("  Cédric ") == "", "création du premier profil")
        controler(biblio.creerProfil("cédric") != "", "un prénom déjà pris est refusé")
        controler(biblio.creerProfil("Léa") == "", "création du deuxième profil")
        cedric, lea = (p["id"] for p in biblio.profils())
        controler(biblio.profilActif().get("nom") == "Cédric", "le premier profil créé est actif")
        controler(position(FILM) == 1200.0, "le premier profil garde l'historique du poste")

        # Une playlist commune de deux titres, dont un seul dans les rayons que verra l'enfant.
        playlist = biblio.creerPlaylist("Dimanche")
        for chemin in (FILM, DESSIN_ANIME):
            biblio.ajouterAPlaylist(playlist, chemin)

        def compte_annonce() -> int:
            """Le nombre de titres écrit à côté de la playlist."""
            role = next(cle for cle, nom in biblio.modele_playlists.ROLES.items() if nom == b"nombre")
            return biblio.modele_playlists.data(biblio.modele_playlists.index(0, 0), role)

        # Chacun ses reprises et sa file.
        file_de_cedric = {"a_suivre": [FILM], "soiree": True}
        controler(biblio.choisirProfil(lea, file_de_cedric) == {}, "le nouveau profil n'a pas de file")
        controler(position(FILM) == 0.0, "le deuxième profil ne voit pas la reprise du premier")
        biblio.noterPosition(EPISODE, 300.0, 6000.0)
        controler(biblio.choisirProfil(cedric, {}) == file_de_cedric, "le premier profil retrouve sa file")
        controler(position(FILM) == 1200.0 and position(EPISODE) == 0.0, "le premier profil retrouve ses reprises, pas celles de l'autre")
        biblio.choisirProfil(lea, {})
        controler(position(EPISODE) == 300.0 and position(FILM) == 0.0, "le deuxième profil retrouve les siennes")

        # Profil enfant : seuls les rayons cochés existent pour lui, y compris à la recherche.
        # Les morceaux gardés en mémoire (Bibliotheque._morceaux) : une écriture les périme, un profil enfant aussi.
        controler(biblio._morceaux() == [], "aucun morceau au départ")
        base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde) "
                     "VALUES ('M:\\Album\\01.mp3', 'Morceau', '', 'Musique', 'audio', 200, 1, 3)")
        controler(len(biblio._morceaux()) == 1, "un morceau écrit en base se voit dans la liste gardée en mémoire")
        liste = biblio._morceaux()
        biblio.noterPosition("M:\\Album\\01.mp3", 42.0, 200.0)
        controler(biblio._morceaux() is liste and liste[0]["position"] == 42.0,
                  "une position notée est reportée dans la liste en mémoire, sans la relire")
        controler(biblio.reglerProfil(lea, "Léa", True, ["Jeunesse"]) == "", "passage en profil enfant")
        controler(visibles() == {"Beta"}, f"un enfant ne voit que ses rayons (vu : {sorted(visibles())})")
        controler(biblio._morceaux() == [], "un enfant sans le rayon Musique n'a plus de morceaux en mémoire")
        base.execute("DELETE FROM medias WHERE genre = 'audio'")
        base.commit()
        # Deux lettres au moins (recherche.LETTRES_MIN) : « be » trouve son titre, « al » et « e1 » visent des rayons cachés.
        biblio.chercher("be")
        controler(biblio.modele_rayon.rowCount() == 1, "la recherche d'un enfant trouve ses titres")
        for texte in ("al", "e1"):
            biblio.chercher(texte)
            controler(biblio.modele_rayon.rowCount() == 0, f"la recherche d'un enfant ne sort pas de ses rayons (« {texte} »)")
        controler(compte_annonce() == 1, f"une playlist n'annonce à un enfant que ce qu'il peut y lire (vu : {compte_annonce()})")
        # Réécrire la playlist sous ce profil (ici : en retirer le seul titre qu'il voit) ne touche pas aux titres cachés.
        biblio.ajouterAPlaylist(playlist, EPISODE)
        biblio.ouvrirPlaylist(playlist)
        biblio.retirerElement(0)
        restent = [ligne[0] for ligne in base.execute("SELECT chemin FROM elements WHERE playlist = ? ORDER BY rang", (playlist,))]
        controler(len(biblio.cheminsPlaylist()) == 0 and len(restent) == 2 and EPISODE in restent,
                  f"un titre retiré par un enfant n'emporte pas ceux qu'il ne voit pas (restent : {restent})")
        biblio.ajouterAPlaylist(playlist, DESSIN_ANIME if DESSIN_ANIME not in restent else FILM)
        base.execute("DELETE FROM elements WHERE playlist = ? AND chemin = ?", (playlist, EPISODE))
        base.commit()
        biblio.choisirProfil(cedric, {})
        controler(visibles() == {"Alpha", "Beta", "E1"}, "un adulte voit tout")
        controler(compte_annonce() == 2, "un adulte voit la playlist entière")

        # Un fichier déplacé emmène les reprises des profils au repos.
        profils.suivre_deplacement(base, EPISODE, "S:\\Dallas\\S01E01.mkv")
        base.execute("UPDATE medias SET chemin = 'S:\\Dallas\\S01E01.mkv' WHERE chemin = ?", (EPISODE,))
        base.commit()
        biblio.choisirProfil(lea, {})
        controler(position("S:\\Dallas\\S01E01.mkv") == 300.0, "la reprise suit le fichier déplacé")
        biblio.choisirProfil(cedric, {})

        # Code parental.
        controler(biblio.codeParentalJuste("0000"), "sans code, rien n'est gardé")
        controler(biblio.poserCodeParental("12a4") != "", "un code qui n'est pas de quatre chiffres est refusé")
        controler(biblio.poserCodeParental("4821") == "" and biblio.aUnCodeParental(), "pose du code")
        controler(biblio.codeParentalJuste("4821") and not biblio.codeParentalJuste("4822"), "seul le bon code passe")
        controler("4821" not in str(base.execute("SELECT * FROM code_parental").fetchone()[:]), "le code n'est pas gardé en clair")
        # Frein : au troisième code faux le pavé se ferme, même au bon code ; il rouvre après l'attente, qui double ensuite.
        instant = [0.0]
        garde = profils.GardeDuCode(horloge=lambda: instant[0])
        for _ in range(profils.CODES_FAUX_TOLERES):
            garde.noter(False)
        controler(garde.attente() == profils.PREMIERE_ATTENTE_S, "trois codes faux ferment le pavé")
        instant[0] += profils.PREMIERE_ATTENTE_S
        controler(garde.attente() == 0, "le pavé rouvre après l'attente")
        for _ in range(profils.CODES_FAUX_TOLERES):
            garde.noter(False)
        controler(garde.attente() == 2 * profils.PREMIERE_ATTENTE_S, "l'attente double à la salve suivante")
        biblio.codeParentalJuste("0001"), biblio.codeParentalJuste("0002")     # avec celui d'au-dessus : trois codes faux
        controler(biblio.attenteCodeParental() > 0 and not biblio.codeParentalJuste("4821"), "pavé fermé : le bon code est refusé aussi")
        biblio._garde_code = profils.GardeDuCode()
        # Permission de lire : un titre hors des rayons du profil enfant est connu, mais pas permis.
        controler(biblio.permis(FILM) and biblio.infos(FILM) != {}, "profil adulte : le film est permis")
        biblio.choisirProfil(lea, {})
        controler(not biblio.permis(FILM) and biblio.infos(FILM) != {} and biblio.permis(DESSIN_ANIME), "profil enfant : le film est connu mais pas permis")
        biblio.choisirProfil(cedric, {})
        controler(biblio.poserCodeParental("") == "" and not biblio.aUnCodeParental(), "retrait du code")

        # Synchronisation : les positions d'un autre poste ne sont retenues que pour le profil du même prénom.
        etat = synchro.exporter(base)
        controler(etat["profil"] == "cédric", "l'état déposé porte le prénom du profil actif")
        biblio.choisirProfil(lea, {})
        avant = position(FILM)
        synchro.integrer(base, dict(etat, positions={cle: [999.0, 6000.0, 0, 9e12] for cle in etat["positions"]} or {"x": [1, 1, 0, 1]}))
        controler(position(FILM) == avant, "les positions d'un autre prénom ne sont pas reprises")

        # Retrait : le profil actif ne part que s'il est le dernier, et laisse alors son état à tout le monde.
        controler(biblio.retirerProfil(lea) != "", "le profil en cours ne se retire pas tant qu'il en reste d'autres")
        controler(biblio.retirerProfil(cedric) == "", "retrait d'un profil au repos")
        controler(biblio.retirerProfil(lea) == "" and biblio.profils() == [], "retrait du dernier profil")
        controler(visibles() == {"Alpha", "Beta", "E1"}, "sans profil, tout redevient visible")
        controler(base.execute("SELECT COUNT(*) FROM suivis").fetchone()[0] == 0, "les reprises des profils retirés sont effacées")
        base.close()
    del application

    for echec in echecs:
        print("ECHEC", echec)
    print("tout est conforme" if not echecs else f"{len(echecs)} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
