"""
Essai de la synchronisation face à un fichier de poste abîmé ou mal daté (audit expert 0.75.1, I2).

Un « mire-*.json » fabriqué est déposé dans un dossier, lu par lire_etats puis intégré à une base vide de fichiers :
- une playlist ou une étiquette datée dans le futur est ignorée, sinon elle l'emporterait pour toujours ;
- une entrée mal formée n'emporte pas les bonnes qui l'accompagnent ;
- une playlist d'ici qu'une date folle avait verrouillée redevient modifiable par les autres postes.

Lancement : python test_synchro_invalide.py
"""

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.synchro import integrer, lire_etats  # noqa: E402

DIX_ANS_S = 10 * 365 * 24 * 3600
FILM = "F:/Films/Alien.mkv"
CLE_FILM = "films/alien.mkv"

echecs: list[str] = []


def verifier(vrai: bool, nom: str) -> None:
    print(("ok    " if vrai else "ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def recevoir(biblio: Bibliotheque, partage: Path, **contenu) -> int:
    """Dépose l'état d'un autre poste dans le dossier partagé et l'intègre, par le même chemin que l'appli."""
    (partage / "mire-salon.json").write_text(json.dumps({"format": 1, "nom": "salon", "profil": "", **contenu}), encoding="utf-8")
    return sum(integrer(biblio.base, etat) for etat in lire_etats(partage, "bureau"))


def playlists(biblio: Bibliotheque) -> dict[str, str]:
    return {ligne["cle"]: ligne["nom"] for ligne in biblio.base.execute("SELECT cle, nom FROM playlists")}


def playlist(cle: str, nom: str, modifie, **autres) -> dict:
    return {"cle": cle, "nom": nom, "modifie": modifie, "titres": [CLE_FILM], "regle": "", **autres}


def main() -> None:
    application = QCoreApplication(sys.argv)  # noqa: F841
    racine = Path(tempfile.mkdtemp(prefix="mire_synchro_invalide_"))
    partage = racine / "partage"
    partage.mkdir()
    biblio = Bibliotheque(racine / "donnees")
    base = biblio.base
    base.execute("INSERT INTO dossiers VALUES ('F:/Films', 'Films')")
    base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute) VALUES (?, 'Alien', '', 'Films', 'video', 1)", (FILM,))
    base.commit()
    maintenant = time.time()

    # 1. Une horloge en avance de dix ans n'impose pas sa playlist.
    recevoir(biblio, partage, playlists=[playlist("p1", "Soir", maintenant - 100)])
    verifier(playlists(biblio) == {"p1": "Soir"}, "une playlist bien formée est reprise")
    recevoir(biblio, partage, playlists=[playlist("p1", "Du futur", maintenant + DIX_ANS_S), playlist("p2", "Du futur", maintenant + DIX_ANS_S)])
    verifier(playlists(biblio) == {"p1": "Soir"}, f"une playlist datée dans le futur est ignorée : {playlists(biblio)}")
    recevoir(biblio, partage, playlists=[playlist("p1", "Renommée", maintenant)])
    verifier(playlists(biblio).get("p1") == "Renommée", f"un vrai changement, plus tard, passe toujours : {playlists(biblio)}")

    # 2. Des entrées abîmées à côté d'une bonne playlist et d'une bonne position.
    abimees = [playlist("a", "x", "hier"), playlist("b", "x", True), playlist("c", 12, maintenant), playlist("", "x", maintenant),
               {"cle": "d", "nom": "x"}, "texte", None, playlist("e", "x", maintenant, titres="abc"),
               playlist("f", "x", maintenant, titres=[["liste"]])]
    recevoir(biblio, partage, playlists=[*abimees, playlist("bonne", "Bonne", maintenant)], positions={CLE_FILM: [600.0, 5400.0, 0, maintenant]})
    verifier(playlists(biblio) == {"p1": "Renommée", "bonne": "Bonne"}, f"seule la bonne playlist est reprise : {playlists(biblio)}")
    verifier(base.execute("SELECT position FROM medias").fetchone()[0] == 600.0, "la position du même fichier est reprise")

    # 3. Une rubrique entière d'un autre type que prévu ne fait pas perdre les autres.
    for rubrique, valeur in (("playlists", {"a": 1}), ("playlists_retirees", ["p1"]), ("vus", [1]), ("etiquettes", 3), ("positions", "x")):
        nom = f"Avec {rubrique}"
        contenu = {"playlists": [playlist("r" + rubrique, nom, maintenant)], rubrique: valeur}
        if rubrique == "playlists":
            contenu["positions"] = {CLE_FILM: [700.0, 5400.0, 0, maintenant + 60]}
        recevoir(biblio, partage, **contenu)
        reprise = base.execute("SELECT position FROM medias").fetchone()[0] == 700.0 if rubrique == "playlists" else nom in playlists(biblio).values()
        verifier(reprise, f"rubrique « {rubrique} » abîmée : le reste est repris")

    # 4. Étiquettes : même règle de date.
    recevoir(biblio, partage, etiquettes=[[CLE_FILM, "futur", maintenant + DIX_ANS_S, 0], [["cle"], "x", maintenant, 0], [CLE_FILM, "famille", maintenant, 0]])
    noms = [ligne[0] for ligne in base.execute("SELECT nom FROM etiquettes")]
    verifier(noms == ["famille"], f"étiquette du futur ou mal formée ignorée, la bonne reprise : {noms}")

    # 5. Une base qu'une version d'avant a laissée verrouillée par une date folle.
    base.execute("UPDATE playlists SET modifie = ? WHERE cle = 'p1'", (maintenant + DIX_ANS_S,))
    recevoir(biblio, partage, playlists=[playlist("p1", "Déverrouillée", maintenant + 5)])
    verifier(playlists(biblio).get("p1") == "Déverrouillée", "une playlist verrouillée par une date folle se laisse reprendre")
    base.execute("UPDATE playlists SET modifie = ? WHERE cle = 'p1'", (maintenant + DIX_ANS_S,))
    recevoir(biblio, partage, playlists_retirees={"p1": maintenant + 10})
    verifier("p1" not in playlists(biblio), "et se laisse supprimer")

    print("\n" + ("Tout est conforme." if not echecs else f"{len(echecs)} écart(s)."))
    sys.stdout.flush()
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
