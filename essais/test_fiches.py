"""
Essai des fiches en ligne, sans réseau : les réponses de TMDB sont écrites d'avance.

Contrôle le choix du bon résultat, la nouvelle tentative sans l'année, et le rangement
dans la base (la jaquette de l'utilisateur garde la priorité, les vidéos perso ne partent jamais).
Lancement : python test_fiches.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import fiches  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

ATTENTE_MAX_S = 15
ADRESSE_MUETTE = "http://127.0.0.1:9"       # port fermé de ce poste : la demande échoue sans sortir sur le réseau

echecs: list[str] = []

AMELIE = {"id": 194, "title": "Le Fabuleux Destin d'Amélie Poulain", "original_title": "Le Fabuleux Destin d'Amélie Poulain",
          "release_date": "2001-04-25", "overview": "Amélie, serveuse à Montmartre.", "poster_path": "/amelie.jpg", "genre_ids": [35, 10749]}
ALIEN_1979 = {"id": 348, "title": "Alien, le huitième passager", "original_title": "Alien", "release_date": "1979-05-25", "genre_ids": [27]}
ALIEN_AUTRE = {"id": 999, "title": "Alien", "original_title": "Alien", "release_date": "2011-01-01", "genre_ids": []}


def controler(nom: str, condition: bool) -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


def main() -> int:
    print("Comparaison des titres")
    controler("accents, majuscules et ponctuation ne comptent pas", fiches.normaliser("L'Été, à MINUIT !") == fiches.normaliser("l ete a minuit"))

    controler("« & » et « et » se valent", fiches.normaliser("Astérix & Obélix : Mission Cléopâtre") == fiches.normaliser("Asterix et Obelix Mission Cleopatre"))

    print("Choix du résultat")
    controler("même titre : retenu", fiches.choisir([AMELIE], "le fabuleux destin d'amelie poulain", 2001) == AMELIE)
    controler("titre d'origine reconnu, l'année départage deux homonymes", fiches.choisir([ALIEN_AUTRE, ALIEN_1979], "Alien", 1979) == ALIEN_1979)
    controler("homonymes sans année connue : l'ordre de TMDB", fiches.choisir([ALIEN_AUTRE, ALIEN_1979], "Alien", 0) == ALIEN_AUTRE)
    controler("autre titre mais même année en tête de liste : retenu", fiches.choisir([AMELIE], "Amélie", 2001) == AMELIE)
    controler("autre titre, année inconnue : rien (pas de mauvaise jaquette)", fiches.choisir([AMELIE], "Amélie", 0) is None)
    controler("autre titre, autre année : rien", fiches.choisir([AMELIE], "Amélie", 1995) is None)
    vanda = {"id": 623, "title": "Un poisson nommé Wanda", "original_title": "A Fish Called Wanda", "release_date": "1988-07-15"}
    controler("sans année, un titre presque identique est retenu", fiches.choisir([vanda], "Un poisson nommé vanda", 0) == vanda)
    rocky3 = {"id": 1, "title": "Rocky 3 : L'Œil du tigre", "original_title": "Rocky III", "release_date": "1982-05-28"}
    controler("mais jamais si les numéros diffèrent", fiches.choisir([dict(rocky3, title="L'arme fatale 3")], "L'arme fatale 2", 0) is None)
    controler("ni sur un titre court", fiches.choisir([dict(vanda, title="Aliens")], "Alien 9", 0) is None)
    controler("variantes : numéro de suite, étiquette tronquée, numéro en tête", fiches.variantes("Hellboy 1") == ["Hellboy"]
              and fiches.variantes("Le Chat Potte True") == ["Le Chat Potte"] and fiches.variantes("23 Munich") == ["Munich"])
    controler("variantes : deux titres, mots collés", fiches.variantes("Miami Vice - Deux Flics à Miami") == ["Miami Vice", "Deux Flics à Miami"]
              and fiches.variantes("TheExorcist") == ["The Exorcist"] and fiches.variantes("Alien") == [])
    munich = {"id": 612, "title": "Munich", "original_title": "Munich", "release_date": "2005-12-23"}
    appels_variantes = []
    def repondre_variantes(chemin, parametres, cle):
        appels_variantes.append(parametres["query"])
        return {"results": [munich] if parametres["query"] == "Munich" else []}
    controler("une variante n'est essayée qu'après l'échec du titre lu",
              fiches.chercher("23 Munich", 2006, False, "cle", repondre_variantes) == munich and appels_variantes[0] == "23 Munich")
    anneaux = {"id": 121, "title": "Le Seigneur des anneaux : Les Deux Tours", "original_title": "The Lord of the Rings: The Two Towers", "release_date": "2002-12-18"}
    controler("le second étage d'un titre suffit", fiches.choisir([anneaux], "Les Deux Tours", 0) == anneaux)
    jacket = {"id": 600, "title": "Full Metal Jacket", "original_title": "Full Metal Jacket", "release_date": "1987-06-26"}
    controler("même titre aux espaces près", fiches.choisir([jacket], "Fullmetal jacket", 0) == jacket)
    def repondre_raccourcis(chemin, parametres, cle):
        reponses = {"Kiss Kiss Bang Bang": [{"id": 5236, "title": "Kiss Kiss Bang Bang", "original_title": "Kiss Kiss Bang Bang", "release_date": "2005-09-05"}],
                    "Hotel Transylvanie": [{"id": 76492, "title": "Hôtel Transylvanie", "original_title": "Hotel Transylvania", "release_date": "2012-09-20"}],
                    "Tortue ninja": [{"id": 9, "title": "Tortue Ninja", "original_title": "Tortue Ninja", "release_date": "2025-01-01"}],
                    "Anime": [{"id": 8, "title": "Les Âmes noires", "original_title": "Anime nere", "release_date": "2014-09-18"}]}
        return {"results": reponses.get(parametres["query"], [])}
    controler("titre encombré : retrouvé sans ses derniers mots", (fiches.chercher("Kiss Kiss Bang Bang Shane Black", 2005, False, "cle", repondre_raccourcis) or {}).get("id") == 5236)
    controler("un numéro de suite n'est jamais retiré", fiches.chercher("Hotel Transylvanie 3", 0, False, "cle", repondre_raccourcis) is None)
    controler("une variante dont l'année ne concorde pas est refusée", fiches.chercher("Tortue ninja I", 1990, False, "cle", repondre_raccourcis) is None)
    controler("une variante ne se contente pas de l'année", fiches.chercher("Cobra - Anime - Edition", 2015, False, "cle", repondre_raccourcis) is None)
    controler("aucun résultat : rien", fiches.choisir([], "Inconnu", 2000) is None)
    serie = {"id": 7, "name": "Hautes Terres", "original_name": "Highlands", "first_air_date": "2020-01-01"}
    controler("série : comparée sur « name »", fiches.choisir([serie], "hautes terres", 0, est_une_serie=True) == serie)

    print("Série nommée en raccourci")

    def abregee(titre, *series):
        resultats = [{"id": rang, "name": nom, "original_name": origine, "vote_count": votes} for rang, (nom, origine, votes) in enumerate(series, 1)]
        return (fiches.chercher(titre, 0, True, "cle", lambda _c, p, _k: {"results": resultats if p["query"] == titre else []}) or {}).get("id")
    controler("sans son article", abregee("X-Files", ("Joseon X-Files", "Joseon", 5), ("X-Files : Aux frontières du réel", "The X-Files", 3842)) == 2)
    ninjago = ("LEGO Ninjago : Les maîtres du Spinjitzu", "Ninjago: Masters of Spinjitzu", 811)
    controler("premier étage du titre, quand elle domine", abregee("Ninjago", ("Ninjago: Decoded", "Ninjago: Decoded", 0), ninjago) == 2)
    controler("mais rien si une autre du même début est connue", abregee("Fate", ("Destin : La saga Winx", "Fate: The Winx Saga", 1603), ("Fate/Zero", "Fate/Zero", 411)) is None)
    controler("rien pour une marque", abregee("Marvel", ("Marvel : Les Agents du S.H.I.E.L.D.", "Marvel's Agents of S.H.I.E.L.D.", 3991)) is None)
    controler("ni pour une série presque inconnue", abregee("Lego", ("Lego : Essai", "Lego: Essai", 31)) is None)

    print("Recherche")
    demandes = []

    def appel(chemin, parametres, cle):
        demandes.append((chemin, dict(parametres)))
        return {"results": [] if "year" in parametres else [ALIEN_1979]}

    trouve = fiches.chercher("Alien", 1980, False, "cle", appel)
    controler("sans résultat avec l'année, on retente sans elle", [("year" in p) for _c, p in demandes] == [True, False] and trouve == ALIEN_1979)
    controler("la recherche part en français, vers /search/movie", demandes[0][0] == "/search/movie" and demandes[0][1]["language"] == "fr-FR")
    demandes.clear()
    fiches.chercher("Hautes Terres", 0, True, "cle", lambda c, p, k: demandes.append(c) or {"results": []})
    controler("une série part vers /search/tv", demandes == ["/search/tv"])

    print("Rangement dans la base")
    appli = QCoreApplication(sys.argv)
    donnees = Path(tempfile.mkdtemp(prefix="mire_fiches_"))
    biblio = Bibliotheque(donnees)
    for chemin, titre, rayon, serie_nom, affiche in (("f/Alien.mkv", "Alien", "Films", "", 0), ("f/Amelie.mkv", "Amélie", "Films", "", 1),
                                                      ("s/HT/S01E01.mkv", "S01E01", "Séries", "Hautes Terres", 0), ("s/HT/S01E02.mkv", "S01E02", "Séries", "Hautes Terres", 0),
                                                      ("p/Noel.mp4", "Noël", "Vidéos perso", "", 0), ("m/01.flac", "Piste", "Musique", "", 0)):
        biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, affiche, vignette) VALUES (?, ?, '', ?, 'video', 0, ?, ?, 'locale.jpg')",
                            (chemin, titre, rayon, serie_nom, affiche))
    attente = biblio.sans_fiche(time.time() - fiches.RAFRAICHIR_APRES_S)
    controler("à chercher : les deux films et une seule fois la série", sorted(c for c, *_ in attente) == ["f/Alien.mkv", "f/Amelie.mkv", "serie:Hautes Terres"])
    controler("jamais les vidéos perso ni la musique", not any("Noel" in c or "flac" in c for c, *_ in attente))
    fiche = {"etat": fiches.TROUVEE, "identifiant": 348, "resume": "Dans l'espace.", "genres": "Horreur", "affiche": "en_ligne.jpg"}
    biblio.noter_fiche("f/Alien.mkv", fiche)
    biblio.noter_fiche("f/Amelie.mkv", dict(fiche, identifiant=194))
    biblio.noter_fiche("serie:Hautes Terres", {"etat": fiches.TROUVEE, "identifiant": 7, "resume": "Des montagnes.", "genres": "Drame", "affiche": "serie.jpg"})

    def ligne(chemin):
        return biblio.base.execute("SELECT * FROM medias WHERE chemin = ?", (chemin,)).fetchone()

    controler("le film reçoit résumé, genres et jaquette en ligne", (ligne("f/Alien.mkv")["resume"], ligne("f/Alien.mkv")["genres"], ligne("f/Alien.mkv")["vignette"]) == ("Dans l'espace.", "Horreur", "en_ligne.jpg"))
    controler("la jaquette posée par l'utilisateur n'est pas remplacée", ligne("f/Amelie.mkv")["vignette"] == "locale.jpg" and ligne("f/Amelie.mkv")["fiche_id"] == 194)
    controler("les deux épisodes de la série reçoivent la fiche", all(ligne(c)["genres"] == "Drame" for c in ("s/HT/S01E01.mkv", "s/HT/S01E02.mkv")))
    carte = next(c for c in biblio._series() if c["titre"] == "Hautes Terres")
    controler("la carte de la série prend la jaquette en ligne, les épisodes gardent leur image", carte["vignette"] == "serie.jpg" and ligne("s/HT/S01E01.mkv")["vignette"] == "locale.jpg")
    controler("l'en-tête de la série reçoit résumé, genres et compte", (biblio.ficheSerie("Hautes Terres")["resume"], biblio.ficheSerie("Hautes Terres")["genres"], biblio.ficheSerie("Hautes Terres")["episodes"]) == ("Des montagnes.", "Drame", 2))
    controler("l'en-tête de la série dit qu'elle a une fiche (« Ce n'est pas la bonne série »)", biblio.ficheSerie("Hautes Terres")["ficheEtat"] == fiches.TROUVEE)
    controler("plus rien à chercher ensuite", biblio.sans_fiche(time.time() - fiches.RAFRAICHIR_APRES_S) == [])
    controler("six mois plus tard, tout est à redemander", len(biblio.sans_fiche(time.time() + 1)) == 3)

    print("Réalisateur (chaîne Cycle)")
    equipe = {"crew": [{"job": "Director", "name": "Lana W."}, {"job": "Producer", "name": "Joel S."}, {"job": "Director", "name": "Lilly W."}]}
    controler("les réalisateurs sont tirés de l'équipe, dans l'ordre", fiches.realisateur_de(603, "cle", lambda chemin, parametres, cle: equipe) == "Lana W., Lilly W.")
    controler("une équipe sans réalisateur donne un nom vide", fiches.realisateur_de(1, "cle", lambda chemin, parametres, cle: {"crew": []}) == "")
    controler("une fiche rangée avec la recherche n'a pas à redemander le réalisateur", biblio.sans_realisateur() == [])
    biblio.base.execute("UPDATE medias SET realisateur = NULL WHERE chemin = 'f/Alien.mkv'")
    ancienne = biblio.sans_realisateur()
    controler("une fiche d'avant la 0.13 le demande, par son identifiant", [chemin for chemin, _ in ancienne] == ["f/Alien.mkv"] and ancienne[0][1] > 0)
    biblio.noter_realisateur("f/Alien.mkv", "Ridley Scott")
    controler("une fois noté, il n'est plus demandé", ligne("f/Alien.mkv")["realisateur"] == "Ridley Scott" and biblio.sans_realisateur() == [])

    print("Dossier identifié")
    dossier = "s/Andromeda (2000) {tmdb-2985}"
    for chemin, nom in ((f"{dossier}/S1/bong.a_s01e01.avi", "BonG A"), (f"{dossier}/S2/Andromeda.S02E01.avi", "Andromeda")):
        biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, fiche_etat, fiche_le) VALUES (?, 'x', '', 'Séries', 'video', 0, ?, ?, ?)",
                            (chemin, nom, fiches.INTROUVABLE, time.time() - 2 * 24 * 3600))
    biblio._reunir_series()
    recent = time.time() - fiches.RAFRAICHIR_APRES_S
    controler("les saisons se réunissent, et la fiche se demande par l'identifiant sans attendre des mois",
              biblio.sans_fiche(recent) == [("serie:Andromeda", "Andromeda", 0, True, 2985, False)])
    biblio.noter_fiche("serie:Andromeda", {"etat": fiches.INTROUVABLE})
    controler("mais pas deux fois le même jour", biblio.sans_fiche(recent) == [])
    biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, fiche_etat, fiche_le) VALUES ('s/N/e.mkv', 'x', '', 'Séries', 'video', 0, 'Ninjago', ?, ?)",
                        (fiches.INTROUVABLE, time.time() - 6 * 24 * 3600))
    controler("sans identifiant, une série introuvable attend une semaine", biblio.sans_fiche(recent) == [])
    biblio.base.execute("UPDATE medias SET fiche_le = ? WHERE serie = 'Ninjago'", (time.time() - 8 * 24 * 3600,))
    controler("puis se redemande", [d[0] for d in biblio.sans_fiche(recent)] == ["serie:Ninjago"])
    biblio.base.execute("DELETE FROM medias WHERE serie = 'Ninjago'")
    service = fiches.Fiches.__new__(fiches.Fiches)
    service._cle = "cle"
    vrai_details, fiches.details = fiches.details, lambda identifiant, _serie, _cle, **_options: {"id": identifiant}
    controler("l'identifiant donne la fiche", service._par_identifiant(2985, True, "fr") == {"id": 2985})

    def inconnu(*_, **_options):
        raise fiches.ErreurIntrouvable("HTTP 404")
    fiches.details = inconnu
    controler("un identifiant faux laisse chercher le titre", service._par_identifiant(1, True, "fr") is None)
    fiches.details = vrai_details
    biblio.base.execute("DELETE FROM medias WHERE serie = 'Andromeda'")

    print("Fiche corrigée à la main")
    biblio.noter_fiche("f/Alien.mkv", {"etat": fiches.CHOISIE, "identifiant": 999, "resume": "Un autre.", "genres": "", "affiche": "autre.jpg"})
    controler("la fiche choisie remplace la jaquette", (ligne("f/Alien.mkv")["fiche_id"], ligne("f/Alien.mkv")["vignette"]) == (999, "autre.jpg"))
    redemande = [d for d in biblio.sans_fiche(time.time() + 1) if d[0] == "f/Alien.mkv"]
    controler("plus tard, elle se redemande par son identifiant, sans recherche", [d[4] for d in redemande] == [999])
    biblio.noter_fiche("f/Alien.mkv", {"etat": fiches.REFUSEE})
    controler("fiche refusée : plus de résumé ni de jaquette en ligne", (ligne("f/Alien.mkv")["resume"], ligne("f/Alien.mkv")["vignette"]) == ("", ""))
    controler("et plus jamais redemandée", not any(d[0] == "f/Alien.mkv" for d in biblio.sans_fiche(time.time() + 1)))
    biblio.noter_fiche("f/Amelie.mkv", {"etat": fiches.REFUSEE})
    controler("refuser ne touche pas la jaquette de l'utilisateur", ligne("f/Amelie.mkv")["vignette"] == "locale.jpg")
    controler("la page du titre reçoit résumé, genres et état", (biblio.fiche("s/HT/S01E01.mkv")["genres"], biblio.fiche("f/Alien.mkv")["ficheEtat"]) == ("Drame", fiches.REFUSEE))

    print("Coupure du réseau et relance")

    def attendre(condition) -> None:
        fin = time.time() + ATTENTE_MAX_S
        while not condition() and time.time() < fin:
            appli.processEvents()
            time.sleep(0.02)

    os.environ[fiches.VARIABLE_CLE] = "cle-d-essai"
    biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, affiche, vignette) VALUES ('f/Neuf.mkv', 'Neuf', '', 'Films', 'video', 0, '', 0, '')")
    fiches.ADRESSE_API = ADRESSE_MUETTE
    # Le compte retombe dès que le fil de fond constate la panne : on le retient le temps de lire le compte.
    feu = threading.Event()
    chercher_vraiment = fiches.chercher

    def chercher_au_feu_vert(*arguments, **options):
        feu.wait(ATTENTE_MAX_S)
        return chercher_vraiment(*arguments, **options)
    fiches.chercher = chercher_au_feu_vert
    service = fiches.Fiches(biblio, Reglages(donnees / "reglages.json", lambda chemin: "Films"), donnees)
    controler("au lancement, la fiche manquante est comptée", service.restant() == 1)
    feu.set()
    attendre(lambda: service.etat() != "")
    controler("sans réseau : un message clair, plus rien en attente", service.etat() == fiches.message_arret() and service.restant() == 0)
    controler("sans réseau : le film n'est pas marqué introuvable", ligne("f/Neuf.mkv")["fiche_etat"] == fiches.A_CHERCHER)
    fiches.chercher = lambda *arguments, **options: None        # le réseau revient ; TMDB ne connaît pas ce titre
    service.relancer()
    controler("« Relancer » efface le message et remet le film en file", service.etat() == "" and service.restant() == 1)
    attendre(lambda: service.restant() == 0)
    controler("après la relance, la recherche va au bout", ligne("f/Neuf.mkv")["fiche_etat"] == fiches.INTROUVABLE)

    print("Clé refusée par TMDB, clé de l'utilisateur")
    # Un vrai serveur local qui répond 401 : demander doit le dire « clé refusée », pas « pas de réseau ».
    import http.server

    class Refus(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(401)
            self.end_headers()

        def log_message(self, *arguments):
            pass

    serveur = http.server.HTTPServer(("127.0.0.1", 0), Refus)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    fiches.ADRESSE_API = f"http://127.0.0.1:{serveur.server_address[1]}"
    try:
        fiches.demander("/search/movie", {"query": "Alien"}, "une-cle-quelconque")
        refus = None
    except fiches.ErreurReseau as erreur:
        refus = erreur
    serveur.shutdown()
    controler("réponse 401 : clé refusée, et le détail ne reprend pas la clé",
              isinstance(refus, fiches.ErreurCleRefusee) and "cle" not in str(refus))
    fiches.ADRESSE_API = ADRESSE_MUETTE
    try:
        fiches.demander("/search/movie", {"query": "Alien"}, "une-cle-quelconque")
        muet = None
    except fiches.ErreurReseau as erreur:
        muet = erreur
    controler("serveur muet : pas de réseau, pas « clé refusée »", muet is not None and not isinstance(muet, fiches.ErreurCleRefusee))

    def refuser_la_cle(*arguments, **options):
        feu.wait(ATTENTE_MAX_S)
        raise fiches.ErreurCleRefusee("HTTP 401")
    fiches.chercher = refuser_la_cle
    biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, serie, affiche, vignette) VALUES ('f/Autre.mkv', 'Autre', '', 'Films', 'video', 0, '', 0, '')")
    service.relancer()
    attendre(lambda: service.etat() != "")
    controler("clé refusée : message à part, signalé comme tel", service.etat() == fiches.message_cle_refusee() and service.cleRefusee())
    del os.environ[fiches.VARIABLE_CLE]         # la variable passe avant la clé saisie : on la retire pour la suite
    controler("une clé mal formée n'est pas gardée", service.poserClePerso("pas une clé") == fiches.message_forme_cle() and not service.aUneClePerso())
    feu.clear()
    cle_perso = "eyJhbGciOiJIUzI1NiJ9.essai-de-cle-saisie.signature_42"
    controler("une clé bien formée est gardée, recherche relancée", service.poserClePerso(f"  {cle_perso}\n") == "" and service.aUneClePerso()
              and not service.cleRefusee() and service.restant() == 1)
    feu.set()
    controler("elle est employée", fiches.lire_cle(donnees) == cle_perso and service._cle == cle_perso)
    controler("elle n'est pas dans les réglages", cle_perso not in (donnees / "reglages.json").read_text(encoding="utf-8")
              if (donnees / "reglages.json").exists() else True)
    attendre(lambda: service.etat() != "")
    controler("clé saisie refusée à son tour : message propre à elle", service.etat() == fiches.message_cle_perso_refusee())
    service.oublierClePerso()
    controler("l'oublier efface le fichier et rend la clé de Mire", not service.aUneClePerso()
              and not (donnees / fiches.FICHIER_CLE_PERSO).exists() and service._cle == fiches.lire_cle())
    biblio.fermer()
    del appli
    shutil.rmtree(donnees, ignore_errors=True)

    print()
    print("Fiches en ligne : tout est conforme." if not echecs else f"Fiches en ligne : {len(echecs)} contrôle(s) en échec.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
