"""
Essais des radios (radios.py, sans réseau : un petit serveur local tient lieu d'annuaire) et, sur une bibliothèque vide, des radios rangées et des extraits.

Lancement : python test_radios_extraits.py   (code de sortie 1 si un contrôle échoue)
"""

import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import radios  # noqa: E402
from mire.bibliotheque import GENRE_RADIO, RAYON_MUSIQUE, Bibliotheque  # noqa: E402

FLUX = "http://exemple.invalid/flux.aac"
REPONSE_ESSAI_OCTETS = 3 * 1024 * 1024     # bien au-dessus de la borne de radios.py
echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def essais_de_l_annuaire() -> None:
    controler("une adresse du web est reconnue", radios.est_une_adresse("  https://exemple.invalid/a.mp3 "))
    controler("un nom de station n'est pas une adresse", not radios.est_une_adresse("fip jazz"))
    controler("un fichier local n'est pas un flux", not radios.est_une_adresse("file:///C:/a.mp3") and not radios.est_une_adresse("C:\\a.mp3"))
    controler("« http:// » seul n'est pas une adresse", not radios.est_une_adresse("https://"))
    controler("un collage sur deux lignes n'est pas une adresse",
              not any(radios.est_une_adresse(f"http://exemple.invalid/a{blanc}b") for blanc in ("\n", "\r", "\r\n", "\t")))
    controler("le retour à la ligne qui suit une adresse copiée ne gêne pas", radios.est_une_adresse(FLUX + "\r\n"))

    reponse = [
        {"name": "  Radio   Une ", "url_resolved": FLUX, "country": "France", "codec": "AAC", "bitrate": 192},
        {"name": "Radio Une (doublon)", "url_resolved": FLUX},
        {"name": "", "url_resolved": "http://exemple.invalid/sans_nom"},
        {"name": "Sans adresse"},
        {"name": "Adresse locale", "url": "file:///etc/passwd"},
        {"name": "Par l'adresse simple", "url": "http://exemple.invalid/b", "codec": "UNKNOWN", "bitrate": 0},
        "pas un dictionnaire",
    ]
    stations = radios.stations_lues(reponse)
    controler("doublons, stations sans nom ou sans adresse du web : passés", [s["nom"] for s in stations] == ["Radio Une", "Par l'adresse simple"])
    controler("la précision réunit pays, codec et débit", stations[0]["precision"] == "France · AAC · 192 kb/s")
    controler("un codec inconnu et un débit nul ne s'affichent pas", stations[1]["precision"] == "")
    controler("à défaut d'adresse résolue, l'adresse simple sert", stations[1]["adresse"] == "http://exemple.invalid/b")
    controler("une réponse vide donne une liste vide", radios.stations_lues([]) == [])
    # Étiquettes telles que l'annuaire les rend (relevé du 2026-12-15) : les mots du tuyau sont passés.
    controler("le genre est la première étiquette qui parle de contenu", radios.genre_lu("hls,m3u8,musique,public radio", "France") == "Musique")
    controler("sans étiquette utile, le pays", radios.genre_lu("aac, 128", "France") == "France" and radios.genre_lu("", "") == "")
    controler("le genre accompagne chaque station", [s["genre"] for s in radios.stations_lues(
        [{"name": "A", "url": "http://exemple.invalid/a", "tags": "aac,jazz", "country": "France"}])] == ["Jazz"])


def essais_de_la_recherche() -> None:
    """La vraie fonction `chercher`, face à un serveur local qui répond comme l'annuaire, puis beaucoup trop."""
    station = {"name": "Radio Une", "url": FLUX}
    reponses = {"juste": json.dumps([station]).encode(),
                # Du JSON valide : seule la taille doit le faire refuser.
                "enorme": json.dumps([station | {"tags": "x" * (REPONSE_ESSAI_OCTETS)}]).encode()}

    class Annuaire(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            corps = reponses["enorme" if "name=enorme" in self.path else "juste"]
            self.send_response(200)
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            try:
                self.wfile.write(corps)
            except ConnectionError:
                pass        # attendu : Mire raccroche dès que la borne est dépassée

        def log_message(self, *_args) -> None:
            pass

    serveur = HTTPServer(("127.0.0.1", 0), Annuaire)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    adresse_vraie = radios.ADRESSE_ANNUAIRE
    radios.ADRESSE_ANNUAIRE = f"http://127.0.0.1:{serveur.server_port}/recherche"
    try:
        controler("une réponse ordinaire de l'annuaire est lue", [s["nom"] for s in radios.chercher("une")] == ["Radio Une"])
        try:
            radios.chercher("enorme")
            refusee = False
        except radios.ErreurAnnuaire:
            refusee = True
        controler("une réponse démesurée est refusée", refusee)
    finally:
        radios.ADRESSE_ANNUAIRE = adresse_vraie
        serveur.shutdown()
        serveur.server_close()


def essais_du_profil_enfant(biblio: Bibliotheque, service: radios.Radios) -> None:
    """Un profil enfant n'a pas la page Chaînes : un panneau resté ouvert, ou tout autre chemin, ne lui donne pas les radios."""
    for nom in ("Adulte", "Enfant"):
        biblio.creerProfil(nom)
    adulte, enfant = (p["id"] for p in biblio.profils())
    biblio.reglerProfil(enfant, "Enfant", True, ["Films"])

    def rangees() -> set[str]:
        return {ligne["chemin"] for ligne in biblio.base.execute("SELECT chemin FROM medias WHERE genre = ?", (GENRE_RADIO,))}

    biblio.choisirProfil(enfant, {})
    controler("profil enfant : une radio n'est pas ajoutée", not service.ajouter("Radio Trois", FLUX + "3") and rangees() == {FLUX})
    service.retirer(FLUX)
    controler("profil enfant : une radio n'est pas retirée", rangees() == {FLUX})
    controler("profil enfant : créer une playlist reste permis", biblio.creerPlaylist("Du soir") > 0)
    biblio.choisirProfil(adulte, {})
    controler("de retour chez l'adulte, l'ajout marche", service.ajouter("Radio Trois", FLUX + "3") and rangees() == {FLUX, FLUX + "3"})
    service.retirer(FLUX + "3")


def essais_de_la_bibliotheque(biblio: Bibliotheque) -> None:
    service = radios.Radios(biblio)
    controler("une adresse qui n'est pas du web est refusée", not service.ajouter("Piège", "file:///C:/a.mp3"))
    controler("la radio est rangée", service.ajouter("  Radio   Une ", FLUX))
    controler("la même adresse n'est pas rangée deux fois", not service.ajouter("Autre nom", FLUX))
    ligne = biblio.base.execute("SELECT * FROM medias WHERE chemin = ?", (FLUX,)).fetchone()
    controler("au rayon Musique, sous son nom resserré, sans passage par la sonde",
              (ligne["rayon"], ligne["genre"], ligne["titre"], ligne["sonde"] > 0) == (RAYON_MUSIQUE, GENRE_RADIO, "Radio Une", True))
    controler("l'interface la lit comme une radio", biblio.infos(FLUX)["genre"] == GENRE_RADIO)
    biblio.noterPosition(FLUX, 500.0, 510.0)
    ligne = biblio.base.execute("SELECT position, vu FROM medias WHERE chemin = ?", (FLUX,)).fetchone()
    controler("un flux ne garde ni point de reprise ni marque « vu »", (ligne["position"], ligne["vu"]) == (0, 0))
    controler("les règles des playlists ne voient pas les radios", biblio.medias_pour_regles()[0] == [])
    controler("la recherche la trouve", [r["chemin"] for r in biblio.trouver("radio une", 5)] == [FLUX])
    # Les radios ont leur rangée dans la page Chaînes : la grille du rayon Musique ne les montre pas.
    service.ajouter("Radio Deux", FLUX + "2", "  Jazz ")
    controler("la rangée des radios, par nom, avec le genre donné", biblio.radiosRangees() == [
        {"chemin": FLUX + "2", "titre": "Radio Deux", "genre": "Jazz"}, {"chemin": FLUX, "titre": "Radio Une", "genre": ""}])
    biblio.montrerRayon(RAYON_MUSIQUE)
    controler("la grille du rayon Musique ne montre pas les radios", biblio.cheminsRayon() == [])
    service.retirer(FLUX + "2")
    controler("une radio retirée quitte la rangée", [r["chemin"] for r in biblio.radiosRangees()] == [FLUX])
    essais_du_profil_enfant(biblio, service)

    controler("un extrait à l'envers est refusé", not biblio.noterExtrait(FLUX, 30.0, 10.0))
    controler("un extrait trop court est refusé", not biblio.noterExtrait(FLUX, 30.0, 30.4))
    controler("un extrait est noté", biblio.noterExtrait(FLUX, 30.0, 95.5) and biblio.noterExtrait(FLUX, 5.0, 12.0))
    notes = biblio.extraits()
    controler("les extraits sortent dans l'ordre où ils ont été notés, avec le titre", [(e["debut"], e["fin"], e["titre"]) for e in notes]
              == [(30.0, 95.5, "Radio Une"), (5.0, 12.0, "Radio Une")])
    biblio.retirerExtrait(notes[0]["identifiant"])
    controler("un extrait retiré disparaît, l'autre reste", [e["debut"] for e in biblio.extraits()] == [5.0])

    # Compte des lectures (ce que lisent les stations maison) : un morceau fictif suffit, aucun fichier n'est ouvert.
    biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde) VALUES ('m.mp3', 'M', '', ?, 'audio', 1, 3)", (RAYON_MUSIQUE,))
    for position in (60.0, 199.0, 199.5, 200.0):
        biblio.noterPosition("m.mp3", position, 200.0)
    lectures = lambda: biblio.base.execute("SELECT lectures FROM medias WHERE chemin = 'm.mp3'").fetchone()[0]  # noqa: E731
    controler("une écoute menée au bout compte une fois, malgré plusieurs notes à la fin", lectures() == 1)
    biblio.noterPosition("m.mp3", 80.0, 200.0)
    biblio.noterPosition("m.mp3", 199.0, 200.0)
    controler("une seconde écoute compte à son tour", lectures() == 2)
    controler("une carte de station n'entre pas dans une playlist", biblio.ajouterAPlaylist(biblio.creerPlaylist("P"), "station:jamais") is None
              and biblio.base.execute("SELECT COUNT(*) FROM elements").fetchone()[0] == 0)

    service.retirer(FLUX)
    controler("la radio retirée n'est plus dans la base", biblio.infos(FLUX) == {})
    controler("ses extraits ne sont plus montrés", biblio.extraits() == [])


def main() -> int:
    appli = QCoreApplication(sys.argv)  # noqa: F841  (la bibliothèque a besoin d'une application Qt)
    racine = Path(tempfile.mkdtemp(prefix="mire_radios_"))
    (racine / "donnees").mkdir()
    essais_de_l_annuaire()
    essais_de_la_recherche()
    biblio = Bibliotheque(racine / "donnees")
    essais_de_la_bibliotheque(biblio)
    biblio.fermer()
    shutil.rmtree(racine, ignore_errors=True)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
