"""
Essai : ce que les fiches en ligne demandent à TMDB, et comment elles le rangent (audit 0.75.1, I6).

Un faux TMDB tourne sur ce poste et compte les demandes : rien ne part sur Internet, la vraie clé ne sert pas.
Contrôle : une recherche et un seul appel par film (réalisateur et saga compris), un seul pour un film à qui
il manque les deux, des jaquettes rangées d'un bloc ou pas du tout, redemandées si elles ne sont pas arrivées, une
réponse mal formée qui n'arrête pas les suivantes, et un compte juste après une panne.

Lancement : python test_fiches_appels.py   (code de sortie 1 si un contrôle échoue)
"""
import http.server
import json
import os
import sys
import tempfile
import threading
import time
from collections import Counter
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ["MIRE_CLE_TMDB"] = "cle-factice"

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import fiches  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

ATTENTE_MAX_S = 10
JAQUETTE = b"\xff\xd8" + b"jaquette" * 500
FILMS = {348: ("Alien", "Ridley Scott", {"id": 8091, "name": "Alien - Saga"}, "/entiere.jpg"),
         2: ("Deux", "Agnès V.", None, "/coupee.jpg"), 3: ("Trois", "Jean R.", None, "/enorme.jpg"),
         5: ("Bancal", "Lou M.", None, "/entiere.jpg"), 6: ("Suivant", "Ana P.", None, "/entiere.jpg")}

echecs: list[str] = []
demandes: Counter = Counter()
images_revenues = threading.Event()     # levé : la liaison avec le serveur d'images ne tombe plus


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


class FauxTmdb(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        chemin, _, parametres = self.path.partition("?")
        if chemin.endswith(".jpg"):
            self.envoyer_image(chemin)
            return
        demandes["recherche" if chemin.startswith("/search") else "genres" if chemin.startswith("/genre") else chemin] += 1
        if chemin == "/search/movie" and "query=Bancal" in parametres:
            corps = {"results": [{"title": "Bancal", "original_title": "Bancal"}]}      # un résultat sans numéro
        elif chemin.startswith("/search"):
            corps = {"results": [{"id": n, "title": t, "original_title": t, "release_date": "1979-05-25", "genre_ids": [27], "poster_path": image}
                                 for n, (t, _r, _s, image) in FILMS.items() if f"query={t}" in parametres]}
        elif chemin.startswith("/genre"):
            corps = {"genres": [{"id": 27, "name": "Horreur"}]}
        else:
            numero = int(chemin.split("/")[2])
            if numero not in FILMS:         # numéro retiré par TMDB
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            titre, realisateur, saga, image = FILMS[numero]
            equipe = {"crew": [{"job": "Director", "name": realisateur}]}
            corps = equipe if chemin.endswith("/credits") else {"id": numero, "title": titre, "release_date": "1979-05-25", "belongs_to_collection": saga,
                                                                "genres": [{"id": 27, "name": "Horreur"}], "poster_path": image}
            if "append_to_response=credits" in parametres:
                corps["credits"] = equipe
        texte = json.dumps(corps).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(texte)))
        self.end_headers()
        self.wfile.write(texte)

    def envoyer_image(self, chemin: str) -> None:
        image = b"x" * (fiches.IMAGE_MAX_OCTETS + 10) if chemin == "/enorme.jpg" else JAQUETTE
        self.send_response(200)
        self.send_header("Content-Length", str(len(image)))
        self.end_headers()
        # « coupée » : la liaison tombe au milieu de la jaquette.
        self.wfile.write(image[:len(image) // 2] if chemin == "/coupee.jpg" and not images_revenues.is_set() else image)

    def log_message(self, *_arguments) -> None:
        pass


def main() -> None:
    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FauxTmdb)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    fiches.ADRESSE_API = fiches.ADRESSE_IMAGES = f"http://127.0.0.1:{serveur.server_address[1]}"
    appli = QCoreApplication(sys.argv)
    donnees = Path(tempfile.mkdtemp(prefix="mire_appels_"))
    biblio = Bibliotheque(donnees)

    def ajouter(titre: str) -> None:
        biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, affiche, vignette) "
                            "VALUES (?, ?, '', 'Films', 'video', 0, '', 0, '')", (f"f/{titre}.mkv", titre))

    def ligne(titre: str):
        return biblio.base.execute("SELECT * FROM medias WHERE chemin = ?", (f"f/{titre}.mkv",)).fetchone()

    def attendre(condition) -> bool:
        fin = time.monotonic() + ATTENTE_MAX_S
        while not condition() and time.monotonic() < fin:
            appli.processEvents()
            time.sleep(0.01)
        return condition()

    print("Nombre d'appels")
    ajouter("Alien")
    service = fiches.Fiches(biblio, Reglages(donnees / "reglages.json", lambda _chemin: "Films"), donnees)
    attendre(lambda: ligne("Alien")["fiche_etat"] == fiches.TROUVEE)
    controler(f"un film trouvé : une recherche et sa fiche, sans redemander le nom des genres ({dict(demandes)})",
              demandes == {"recherche": 1, "/movie/348": 1})
    alien = ligne("Alien")
    controler("il a pourtant son réalisateur, sa saga et sa sortie",
              (alien["realisateur"], alien["saga_id"], alien["saga"], alien["sortie"]) == ("Ridley Scott", 8091, "Alien - Saga", "1979-05-25"))
    affiche = donnees / "affiches" / "348.jpg"
    controler("sa jaquette est entière", affiche.exists() and affiche.read_bytes() == JAQUETTE)

    demandes.clear()
    biblio.base.execute("UPDATE medias SET realisateur = NULL, saga_id = NULL")
    service.relancer()
    attendre(lambda: ligne("Alien")["saga_id"] is not None and service.restant() == 0)
    controler(f"saga et réalisateur manquants : un seul appel pour les deux ({dict(demandes)})", demandes == {"/movie/348": 1})
    controler("les deux sont rangés", (ligne("Alien")["realisateur"], ligne("Alien")["saga_id"]) == ("Ridley Scott", 8091))

    demandes.clear()
    service.retenir("f/Alien.mkv", 348)
    attendre(lambda: ligne("Alien")["fiche_etat"] == fiches.CHOISIE)
    controler(f"fiche choisie à la main : un seul appel ({dict(demandes)})", demandes == {"/movie/348": 1})

    print("Jaquettes")
    ajouter("Deux")
    ajouter("Trois")
    service.relancer()
    attendre(lambda: ligne("Deux")["fiche_etat"] == ligne("Trois")["fiche_etat"] == fiches.TROUVEE)
    controler("jaquette coupée en route ou démesurée : la fiche est gardée, sans image",
              [(ligne(t)["fiche_etat"], ligne(t)["vignette"]) for t in ("Deux", "Trois")] == [(fiches.TROUVEE, "")] * 2)
    controler("et rien d'incomplet ne reste sur le disque", [f.name for f in (donnees / "affiches").iterdir()] == ["348.jpg"])
    images_revenues.set()
    demandes.clear()
    service.relancer()
    attendre(lambda: service.restant() == 0)
    controler("la jaquette qui n'était pas arrivée est redemandée, et rangée", ligne("Deux")["vignette"] == str(donnees / "affiches" / "2.jpg"))
    controler(f"par le numéro du film, sans le rechercher ; celle qui est démesurée n'est pas redemandée ({dict(demandes)})", demandes == {"/movie/2": 1})

    print("Réponse mal formée")
    ajouter("Bancal")
    ajouter("Suivant")
    service.relancer()
    attendre(lambda: ligne("Suivant")["fiche_etat"] == fiches.TROUVEE and service.restant() == 0)
    controler("la fiche suivante arrive quand même", ligne("Suivant")["fiche_etat"] == fiches.TROUVEE)
    controler("la mal formée ne compte plus, et reste à chercher", (service.restant(), ligne("Bancal")["fiche_etat"]) == (0, fiches.A_CHERCHER))
    demandes.clear()
    service.relancer()
    attendre(lambda: service.restant() == 0 and demandes["recherche"] > 0)
    controler("« Relancer » la redemande", demandes["recherche"] > 0 and service.restant() == 0)
    biblio.base.execute("DELETE FROM medias WHERE titre = 'Bancal'")

    print("Fiches retirées par TMDB")
    demandes.clear()
    ajouter("Choisi")
    ajouter("SansSaga")
    ajouter("SansRealisateur")
    biblio.base.execute("UPDATE medias SET fiche_etat = ?, fiche_id = 901, fiche_le = 0, titre_fiche = 'Mon choix', resume = 'Gardé', realisateur = 'X', saga_id = 0 "
                        "WHERE titre = 'Choisi'", (fiches.CHOISIE,))
    connue = (fiches.TROUVEE, time.time())
    biblio.base.execute("UPDATE medias SET fiche_etat = ?, fiche_le = ?, fiche_id = 902, titre_fiche = 'S', realisateur = 'Y' WHERE titre = 'SansSaga'", connue)
    biblio.base.execute("UPDATE medias SET fiche_etat = ?, fiche_le = ?, fiche_id = 903, titre_fiche = 'R', saga_id = 0 WHERE titre = 'SansRealisateur'", connue)
    ajouter("Alien 2")
    biblio.base.execute("UPDATE medias SET titre = 'Alien' WHERE titre = 'Alien 2'")      # celui-ci existe : il attend derrière les disparus
    service.relancer()
    attendre(lambda: service.restant() == 0)
    controler("le film suivant a bien sa fiche", biblio.base.execute("SELECT fiche_etat FROM medias WHERE chemin = 'f/Alien 2.mkv'").fetchone()[0] == fiches.TROUVEE)
    controler("aucune panne n'est annoncée", service.etat() == "")
    choisi = ligne("Choisi")
    controler("la fiche choisie à la main reste telle quelle", (choisi["fiche_etat"], choisi["fiche_id"], choisi["titre_fiche"], choisi["resume"]) == (fiches.CHOISIE, 901, "Mon choix", "Gardé"))
    demandes.clear()
    service.relancer()
    time.sleep(0.2)
    attendre(lambda: service.restant() == 0)
    controler(f"et rien n'est redemandé au lancement suivant ({dict(demandes)})", not demandes)

    print("Panne et relance")
    entree, panne, reprise = threading.Event(), threading.Event(), threading.Event()

    def chercher_en_panne(*_arguments, **_options):
        fiches.chercher = chercher_lent
        entree.set()
        panne.wait(ATTENTE_MAX_S)
        raise fiches.ErreurReseau("panne d'essai")

    def chercher_lent(*_arguments, **_options):
        reprise.wait(ATTENTE_MAX_S)

    echecs_emis = []
    service._echec.connect(lambda *_arguments: echecs_emis.append(True))
    fiches.chercher = chercher_en_panne
    ajouter("Quatre")
    service.relancer()
    entree.wait(ATTENTE_MAX_S)
    panne.set()
    time.sleep(0.3)             # le fil de fond a vidé sa file ; son message de panne attend, l'interface ne l'a pas lu
    service.relancer()          # une relance tombe juste là (fin d'un parcours de dossier)
    attendre(lambda: bool(echecs_emis))
    controler("une relance tombée pendant une panne reste comptée", service.restant() == 1)
    reprise.set()
    attendre(lambda: service.restant() == 0)
    controler("puis elle va au bout", ligne("Quatre")["fiche_etat"] == fiches.INTROUVABLE and service._file.empty())

    print("\nAppels à TMDB : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.stdout.flush()
    # Sortie directe : le fil de fond des fiches attend encore une demande (voir lancer.py).
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
