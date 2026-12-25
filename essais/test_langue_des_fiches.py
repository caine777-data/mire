"""
Essai : la langue des fiches de TMDB, et ce qui se passe quand elle change.

Un faux TMDB bilingue tourne sur ce poste et note les demandes : rien ne part sur Internet, la vraie clé ne sert pas.
Contrôle : une fiche connue se redemande par son numéro, jamais par son titre ; ce que l'utilisateur a choisi ou refusé
reste ; un titre écrit dans l'autre langue est reconnu ; un changement interrompu ou repris se termine dans la bonne langue.

Lancement : python test_langue_des_fiches.py   (code de sortie 1 si un contrôle échoue)
"""
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
os.environ["MIRE_CLE_TMDB"] = "cle-factice"

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import fiches, langue  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

ATTENTE_MAX_S = 10
JAQUETTE = b"\xff\xd8" + b"jaquette" * 50
# Numéro : (titre français, titre anglais, titre d'origine). Le 5 et le 6 existent en film ; le 70 est une série.
FILMS = {578: ("Les Dents de la mer", "Jaws", "Jaws"), 5: ("Le Voyage de Chihiro", "Spirited Away", "千と千尋の神隠し"),
         6: ("La Haine", "Hate", "La Haine"), 7: ("Le Bon Choix", "The Right Pick", "The Right Pick")}
SERIES = {70: ("Les Revenants", "The Returned", "Les Revenants")}

echecs: list[str] = []
demandes: list[tuple[str, str]] = []       # (chemin, langue)
en_panne = threading.Event()
feu = threading.Event()                     # éteint, le faux TMDB retient ses réponses
feu.set()


def controler(nom: str, obtenu, attendu) -> None:
    print(("  ok     " if obtenu == attendu else "  ÉCHEC  ") + nom + ("" if obtenu == attendu else f" : {obtenu!r} au lieu de {attendu!r}"))
    if obtenu != attendu:
        echecs.append(nom)


class FauxTmdb(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        chemin, _, suite = self.path.partition("?")
        if chemin.endswith(".jpg"):
            self.envoyer(JAQUETTE)
            return
        parametres = dict(urllib.parse.parse_qsl(suite))
        demandes.append((chemin, parametres.get("language", "")))
        feu.wait(ATTENTE_MAX_S)
        if en_panne.is_set():
            self.send_error(503)
            return
        rang = 1 if parametres.get("language", "").startswith("en") else 0
        if chemin.startswith("/search"):
            # Comme le vrai : la demande est comparée à toutes les traductions, mais le titre rendu est dans la langue demandée.
            serie = chemin.endswith("/tv")
            trouves = [n for n, titres in (SERIES if serie else FILMS).items() if parametres["query"] in titres]
            self.envoyer_json({"results": [self.fiche(n, rang, serie) for n in trouves]})
            return
        _vide, genre, numero = chemin.split("/")[:3]
        connus = SERIES if genre == "tv" else FILMS
        if int(numero) not in connus:
            self.send_error(404)
            return
        self.envoyer_json(self.fiche(int(numero), rang, genre == "tv") | ({} if genre == "tv" else {"credits": {"crew": []}}))

    @staticmethod
    def fiche(numero: int, rang: int, serie: bool) -> dict:
        titres = (SERIES if serie else FILMS)[numero]
        noms = {"name": titres[rang], "original_name": titres[2]} if serie else {"title": titres[rang], "original_title": titres[2]}
        return noms | {"id": numero, "overview": ("Résumé", "Summary")[rang] + f" {numero}", "genres": [{"id": 18, "name": ("Drame", "Drama")[rang]}],
                       "poster_path": f"/{numero}_{rang}.jpg"}

    def envoyer_json(self, corps: dict) -> None:
        self.envoyer(json.dumps(corps).encode())

    def envoyer(self, corps: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *_arguments) -> None:
        pass


class Poste:
    """Une Mire sans écran : sa base, ses réglages, ses fiches."""

    def __init__(self, application: QCoreApplication, dossier: Path) -> None:
        self.application, self.dossier = application, dossier
        self.biblio = Bibliotheque(dossier)
        self.reglages = Reglages(dossier / "reglages.json", lambda _chemin: "Films")
        self.service: fiches.Fiches | None = None

    def film(self, titre: str) -> None:
        self.biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, affiche, vignette) "
                                 "VALUES (?, ?, '', 'Films', 'video', 0, '', 0, '')", (f"f/{titre}.mkv", titre))

    def episode(self, serie: str, numero: int) -> None:
        self.biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, saison, episode, affiche, vignette) "
                                 "VALUES (?, ?, ?, 'Séries', 'video', 0, ?, 1, ?, 0, '')", (f"s/{serie}/S01E0{numero}.mkv", f"S01E0{numero}", serie, serie, numero))

    def ouvrir(self) -> None:
        self.service = fiches.Fiches(self.biblio, self.reglages, self.dossier)
        self.finir()

    def finir(self) -> None:
        self.attendre(lambda: self.service.restant() == 0)

    def attendre(self, condition) -> None:
        fin = time.monotonic() + ATTENTE_MAX_S
        while not condition() and time.monotonic() < fin:
            self.application.processEvents()
            time.sleep(0.005)
        self.application.processEvents()

    def ligne(self, chemin: str) -> dict:
        return dict(self.biblio.base.execute("SELECT * FROM medias WHERE chemin = ?", (chemin,)).fetchone())

    def dit(self, titre: str) -> tuple[str, str, str]:
        ligne = self.ligne(f"f/{titre}.mkv")
        return ligne["titre_fiche"], ligne["resume"], ligne["fiche_langue"]


def essai_du_changement(poste: Poste) -> None:
    print("En français, puis en anglais")
    for titre in ("Les Dents de la mer", "La Haine", "Inconnu au bataillon", "Le Bon Choix"):
        poste.film(titre)
    for numero in (1, 2):
        poste.episode("Les Revenants", numero)
    poste.ouvrir()
    poste.service.refuser("f/La Haine.mkv")
    poste.service.retenir("f/Le Bon Choix.mkv", 7)
    poste.attendre(lambda: poste.ligne("f/Le Bon Choix.mkv")["fiche_etat"] == fiches.CHOISIE)
    controler("une Mire en français a ses fiches en français", poste.dit("Les Dents de la mer"), ("Les Dents de la mer", "Résumé 578", "fr"))
    controler("un titre inconnu est cherché dans les deux langues", {langue_lue for chemin, langue_lue in demandes if chemin.startswith("/search/movie")}, {"fr-FR", "en-US"})

    demandes.clear()
    poste.service.relancer()
    controler("rien à redemander tant que la langue ne change pas", poste.service.restant(), 0)
    feu.clear()
    poste.reglages.regler("langue_fiches", "en")
    controler("au changement, l'ancienne fiche reste affichée", poste.dit("Les Dents de la mer")[0], "Les Dents de la mer")
    feu.set()
    poste.finir()
    controler("puis la nouvelle la remplace", poste.dit("Les Dents de la mer"), ("Jaws", "Summary 578", "en"))
    par_numero = sorted(d for d in demandes if not d[0].startswith("/search"))
    controler("chaque fiche connue est redemandée une fois, par son numéro", par_numero, [("/movie/578", "en-US"), ("/movie/7", "en-US"), ("/tv/70", "en-US")])
    controler("aucune recherche par le titre, pas même pour le film introuvable", [d for d in demandes if d[0].startswith("/search")], [])
    controler("tous les épisodes suivent", [(poste.ligne(f"s/Les Revenants/S01E0{n}.mkv")["resume"], poste.ligne(f"s/Les Revenants/S01E0{n}.mkv")["fiche_langue"])
                                            for n in (1, 2)], [("Summary 70", "en")] * 2)
    choisie = poste.ligne("f/Le Bon Choix.mkv")
    controler("la fiche choisie à la main reste choisie", (choisie["fiche_etat"], choisie["fiche_id"], choisie["titre_fiche"]), (fiches.CHOISIE, 7, "The Right Pick"))
    controler("la fiche refusée le reste", poste.ligne("f/La Haine.mkv")["fiche_etat"], fiches.REFUSEE)
    controler("les genres rangés ne changent pas de langue", poste.ligne("f/Les Dents de la mer.mkv")["genres"], "Drame")
    controler("la jaquette a son propre fichier", Path(poste.ligne("f/Les Dents de la mer.mkv")["vignette"]).name, "578_en.jpg")

    print("Ce que la langue des fiches n'écoute pas")
    demandes.clear()
    langue.charger(poste.application, "en")
    poste.service.suivre_la_langue()
    controler("réglée à part, elle ne suit pas Mire", (poste.service.restant(), demandes), (0, []))
    langue.charger(poste.application, "fr")
    poste.reglages.regler("fiches_en_ligne", False)
    poste.reglages.regler("langue_fiches", "fr")
    controler("fiches en ligne coupées : rien n'est demandé", (poste.service.restant(), demandes), (0, []))
    poste.reglages.regler("langue_fiches", "en")
    poste.reglages.regler("fiches_en_ligne", True)
    poste.finir()


def essai_des_interruptions(poste: Poste) -> None:
    print("Changements interrompus")
    demandes.clear()
    en_panne.set()
    poste.reglages.regler("langue_fiches", "mire")
    poste.attendre(lambda: poste.service.etat() != "")
    controler("en panne de réseau, les fiches d'avant restent", poste.dit("Les Dents de la mer"), ("Jaws", "Summary 578", "en"))
    en_panne.clear()
    demandes.clear()
    poste.ouvrir()          # le lancement suivant
    controler("le lancement suivant finit le travail, dans la langue de Mire", poste.dit("Les Dents de la mer"), ("Les Dents de la mer", "Résumé 578", "fr"))
    controler("... et retrouve la jaquette française", Path(poste.ligne("f/Les Dents de la mer.mkv")["vignette"]).name, "578.jpg")

    feu.clear()
    demandes.clear()
    langue.charger(poste.application, "en")
    poste.service.suivre_la_langue()
    poste.attendre(lambda: bool(demandes))      # une demande est partie en anglais, et attend sa réponse
    langue.charger(poste.application, "fr")
    poste.service.suivre_la_langue()
    feu.set()
    poste.finir()
    poste.attendre(lambda: not poste.biblio.base.execute(f"SELECT 1 FROM medias WHERE fiche_langue != 'fr' AND fiche_etat IN ({fiches.TROUVEE}, {fiches.CHOISIE})").fetchone() and poste.service.restant() == 0)
    langues = {ligne["fiche_langue"] for ligne in poste.biblio.base.execute("SELECT fiche_langue FROM medias WHERE fiche_etat IN (?, ?)", (fiches.TROUVEE, fiches.CHOISIE))}
    controler("anglais puis français aussitôt : tout finit en français", langues, {"fr"})


def essai_des_titres(poste: Poste) -> None:
    print("Mire en anglais, fichiers en français")
    langue.charger(poste.application, "en")
    demandes.clear()
    poste.film("Les Dents de la mer")
    poste.film("Spirited Away")
    poste.episode("The Returned", 1)
    poste.ouvrir()
    controler("un nom français est reconnu, sa fiche est en anglais", poste.dit("Les Dents de la mer"), ("Jaws", "Summary 578", "en"))
    controler("un nom anglais l'est du premier coup", poste.dit("Spirited Away"), ("Spirited Away", "Summary 5", "en"))
    controler("une série aussi", poste.ligne("s/The Returned/S01E01.mkv")["resume"], "Summary 70")
    langue.charger(poste.application, "fr")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FauxTmdb)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    fiches.ADRESSE_API = fiches.ADRESSE_IMAGES = f"http://127.0.0.1:{serveur.server_address[1]}"
    application = QCoreApplication(sys.argv)
    langue.charger(application, "fr")
    controler("chaque langue livrée a son code TMDB", set(langue.LANGUES) - set(fiches.CODES_TMDB), set())
    poste = Poste(application, Path(tempfile.mkdtemp(prefix="mire_fiches_")))
    essai_du_changement(poste)
    essai_des_interruptions(poste)
    essai_des_titres(Poste(application, Path(tempfile.mkdtemp(prefix="mire_fiches_"))))
    print("\nLangue des fiches : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.stdout.flush()
    # Sortie directe : les fils de fond des fiches attendent encore une demande (voir lancer.py).
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
