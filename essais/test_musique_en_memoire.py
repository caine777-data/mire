"""
Essai de la musique gardée en mémoire et de ses index (audit expert 0.75.1, I3).

Sur une petite base fabriquée par banc_fabriquer.py :
- une écriture sur un film ou dans le journal des lectures ne fait pas relire les morceaux, une écriture sur un
  morceau (ajout, changement, retrait) le fait, y compris après une restauration ;
- les albums gardés valent ceux qu'on relirait, sur le poste comme au téléphone ;
- SQLite prend bien les index medias_en_cours et medias_album_norm, et seulement là où on les attend.

Lancement : python test_musique_en_memoire.py
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import accueil, albums, partage, sauvegarde_base  # noqa: E402
from mire.bibliotheque import Bibliotheque, lire_morceaux  # noqa: E402

FACTEUR = 0.02      # environ 1 600 morceaux

echecs: list[str] = []


def verifier(vrai: bool, nom: str) -> None:
    print(("ok    " if vrai else "ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def relit(biblio: Bibliotheque, requete: str, valeurs: tuple = ()) -> bool:
    """Vrai si cette écriture fait relire la liste des morceaux ; la liste rendue doit toujours valoir la base."""
    avant = biblio._morceaux()
    biblio.base.execute(requete, valeurs)
    apres = biblio._morceaux()
    verifier(apres == lire_morceaux(biblio.base), "  la liste vaut la base")
    return apres is not avant


def plans(biblio: Bibliotheque, geste) -> str:
    """Le plan de toutes les lectures que fait ce geste."""
    requetes: list[str] = []
    biblio.base.set_trace_callback(requetes.append)
    geste()
    biblio.base.set_trace_callback(None)
    return " | ".join(ligne[3] for r in requetes if r.startswith("SELECT") for ligne in biblio.base.execute("EXPLAIN QUERY PLAN " + r))


def essayer_les_ecritures(biblio: Bibliotheque, film: str, morceau: str) -> None:
    verifier(not relit(biblio, "UPDATE medias SET fiche_le = 5, resume = 'x' WHERE chemin = ?", (film,)), "une fiche de film ne fait pas relire les morceaux")
    verifier(not relit(biblio, "INSERT INTO playlists (nom) VALUES ('x')"), "une écriture dans une autre table non plus")
    verifier(relit(biblio, "UPDATE medias SET artiste = 'Autre' WHERE chemin = ?", (morceau,)), "un morceau changé : liste relue")
    verifier(relit(biblio, "INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute) VALUES ('M:/Neuf/a.mp3', 'a', '', 'Musique', 'audio', 1)"),
             "un morceau ajouté : liste relue")
    verifier(relit(biblio, "DELETE FROM medias WHERE chemin = 'M:/Neuf/a.mp3'"), "un morceau retiré : liste relue")


def essayer_les_albums(biblio: Bibliotheque, morceau: str) -> None:
    attendus = albums.regrouper([m for m in lire_morceaux(biblio.base) if m["rayon"] == "Musique"])
    gardes = biblio.albums_en_memoire()
    verifier(len(gardes) > 10 and gardes == attendus, f"mêmes albums qu'en relisant la base ({len(gardes)})")
    verifier(biblio.albums_en_memoire()[0] is gardes[0], "la visite suivante ne les refait pas")

    service = partage.Partage(biblio.base, biblio.noterPosition, lambda: True, biblio.albums_en_memoire).fournisseurs()
    sans_memoire = partage.Partage(biblio.base, biblio.noterPosition, lambda: True).fournisseurs()
    verifier(service["rayon"]("Musique") == sans_memoire["rayon"]("Musique"), "le téléphone reçoit les mêmes albums qu'en lisant la base")

    # Tout l'album écouté jusqu'au bout : la note se reporte sans relecture, mais la carte doit passer à « vu ».
    dossier = albums.dossier_de(morceau)
    liste = biblio._morceaux()
    for piste in service["album"](dossier)["titres"]:
        biblio.noterPosition(piste["id"], 200.0, 200.0)
    verifier(biblio._morceaux() is liste, "les notes d'écoute ne font pas relire les morceaux")
    carte = next(c for c in biblio.albums_en_memoire() if c["chemin"] == albums.PREFIXE + dossier)
    verifier(carte["vu"] and carte["duree"] == 200.0 * carte["nombre"], "la carte de l'album suit le « vu » et la durée de ses morceaux")

    # Un dossier écrit avec l'autre barre, et un sous-dossier qui n'en fait pas partie.
    for chemin in ("M:/Mixte/a.mp3", "M:/Mixte\\b.mp3", "M:/Mixte/CD2/c.mp3"):
        biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute) VALUES (?, ?, '', 'Musique', 'audio', 1)",
                            (chemin, chemin[-5:]))
    titres = [p["titre"] for p in service["album"]("M:\\Mixte")["titres"]]
    verifier(titres == ["a.mp3", "b.mp3"], f"album aux barres mêlées, sans son sous-dossier : {titres}")
    biblio.montrerAlbum("album:M:\\Mixte")
    verifier(len(biblio.modele_rayon.chemins()) == 2, "même réponse sur le poste")


def essayer_les_plans(biblio: Bibliotheque, morceau: str) -> None:
    dossier = albums.dossier_de(morceau)
    verifier("medias_en_cours" in plans(biblio, lambda: accueil.a_reprendre(biblio)), "« Reprendre » lit medias_en_cours")
    verifier("medias_album_norm" in plans(biblio, lambda: biblio.ficheAlbum("album:" + dossier)), "un album lit medias_album_norm")
    verifier("medias_album_norm" in plans(biblio, lambda: partage.morceaux_de_l_album(biblio.base, dossier)), "au téléphone aussi")
    ailleurs = plans(biblio, lambda: (lire_morceaux(biblio.base), biblio.montrerRayon("Films"), biblio.montrerRayon("Séries"),
                                      biblio.frisePerso(""), biblio.chercher("film"), accueil.recents(biblio), biblio.fichiersAVerifier()))
    verifier("medias_album_norm" not in ailleurs and "medias_en_cours" not in ailleurs, "rayons, frise, recherche et lecture complète ne les prennent pas")


def main() -> None:
    application = QCoreApplication(sys.argv)  # noqa: F841
    dossier = Path(tempfile.mkdtemp(prefix="mire_musique_"))
    subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier), "--facteur", str(FACTEUR)], check=True, capture_output=True)
    biblio = Bibliotheque(dossier / "donnees")
    film = biblio.base.execute("SELECT chemin FROM presents WHERE rayon = 'Films' LIMIT 1").fetchone()["chemin"]
    morceau = biblio.base.execute("SELECT chemin FROM presents WHERE genre = 'audio' LIMIT 1").fetchone()["chemin"]

    essayer_les_plans(biblio, morceau)
    essayer_les_ecritures(biblio, film, morceau)
    essayer_les_albums(biblio, morceau)

    # La restauration remplace tout le fichier sous la connexion ouverte : les déclencheurs doivent y survivre.
    sauvegarde_base.sauvegarder(biblio, dossier)
    verifier(sauvegarde_base.restaurer(biblio, dossier) == "Sauvegarde restaurée.", "sauvegarde restaurée")
    print("après restauration :")
    essayer_les_ecritures(biblio, film, morceau)

    print("\n" + ("Tout est conforme." if not echecs else f"{len(echecs)} écart(s) : " + " ; ".join(echecs)))
    sys.stdout.flush()
    os._exit(1 if echecs else 0)     # comme l'appli : sans attendre les fils de fond


if __name__ == "__main__":
    main()
