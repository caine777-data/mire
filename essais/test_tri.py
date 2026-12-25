"""
Essai du tri d'un rayon et de la réglette des lettres (audit designer 0.65, I10), sans interface.

Vérifie la clé de rangement (accents et articles ignorés, « À » français gardé), les quatre ordres, la place des
cartes de série, et que la bibliothèque applique l'ordre du rayon et ne pose les lettres qu'avec le tri par titre.

Lancement : python essais/test_tri.py
"""

import os
import sys
import tempfile
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]
sys.path.insert(0, str(RACINE / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import langue, tri  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

echecs: list[str] = []


def verifier(condition: bool, libelle: str) -> None:
    print(("ok    " if condition else "ÉCHEC ") + libelle)
    if not condition:
        echecs.append(libelle)


def essais_purs() -> None:
    verifier(tri.cle_titre("Écluse") == "ecluse", "accent retiré : « Écluse » range à E")
    verifier(tri.cle_titre("Le Samouraï") == "samourai", "article « Le » ignoré")
    verifier(tri.cle_titre("L'Atalante") == "atalante" and tri.cle_titre("L’Atalante") == "atalante", "« L' » droit et typographique ignorés")
    verifier(tri.cle_titre("The Thing") == "thing" and tri.cle_titre("A Star Is Born") == "star is born", "articles anglais ignorés")
    verifier(tri.cle_titre("À bout de souffle") == "a bout de souffle", "le « À » français n'est pas un article")
    verifier(tri.cle_titre("Les") == "les", "un titre réduit à son article le garde")
    verifier(tri.cle_titre("« Lacombe Lucien »").startswith("lacombe"), "ponctuation de tête ignorée")
    verifier(tri.cle_titre("Lebowski") == "lebowski", "« Le » collé au mot n'est pas un article")
    verifier(tri.lettre_de("2001, l'odyssée") == "#" and tri.lettre_de("Écluse") == "E", "lettres de la réglette")

    application = QCoreApplication.instance() or QCoreApplication(sys.argv)
    langue.charger(application, "de")
    verifier([tri.cle_titre(t) for t in ("Das Boot", "Die Brücke", "Le Samouraï", "The Thing", "Derrick")] == ["boot", "brucke", "samourai", "thing", "derrick"],
             "Mire en allemand : ses articles ignorés, les autres aussi")
    verifier(tri.lettre_de("El Bola") == "E", "... mais pas ceux de l'espagnol")
    langue.charger(application, "es")
    verifier([tri.cle_titre(t) for t in ("El Bola", "Los otros", "La caza", "Una historia", "The Thing", "Elena", "Die Hard")]
             == ["bola", "otros", "caza", "historia", "thing", "elena", "die hard"], "Mire en espagnol : ses articles ignorés, pas ceux de l'allemand")
    langue.charger(application, "fr")
    verifier(tri.lettre_de("Die Hard") == "D", "Mire en français : « Die Hard » reste à D")

    cartes = [{"titre": "Le Bac", "ajoute": 30, "annee": 2015, "duree": 4900},
              {"titre": "Écluse", "ajoute": 10, "annee": 0, "duree": 6600},
              {"titre": "Vent d'est", "ajoute": 20, "annee": 2019, "duree": 0},
              {"titre": "Atalante", "ajoute": 40, "annee": 1934, "duree": 5300}]
    noms = lambda liste: [c["titre"] for c in liste]  # noqa: E731
    verifier(noms(tri.trier(cartes, "titre")) == ["Atalante", "Le Bac", "Écluse", "Vent d'est"], "par titre")
    verifier(noms(tri.trier(cartes, "ajout")) == ["Atalante", "Le Bac", "Vent d'est", "Écluse"], "par ajout, récents d'abord")
    verifier(noms(tri.trier(cartes, "annee")) == ["Vent d'est", "Le Bac", "Atalante", "Écluse"], "par année, récents d'abord, inconnue en fin")
    verifier(noms(tri.trier(cartes, "duree")) == ["Le Bac", "Atalante", "Écluse", "Vent d'est"], "par durée, courts d'abord, inconnue en fin")
    verifier(noms(tri.trier(cartes, "n'importe")) == noms(tri.trier(cartes, "titre")), "ordre inconnu = par titre")
    verifier(tri.premiers_rangs(tri.trier(cartes, "titre")) == [{"lettre": "A", "rang": 0}, {"lettre": "B", "rang": 1},
                                                                  {"lettre": "E", "rang": 2}, {"lettre": "V", "rang": 3}], "premiers rangs")


def essais_bibliotheque() -> None:
    QCoreApplication.instance() or QCoreApplication(sys.argv)
    maintenant = time.time()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        biblio = Bibliotheque(Path(dossier))
        base = biblio.base
        for rang, (titre, annee, duree) in enumerate([("Écluse", 2004, 6600), ("Le Bac", 2015, 4900), ("Zoo", 1990, 5000),
                                                      ("Atalante", 1934, 5300), ("Hiver", 2020, 5600)]):
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, annee, ajoute, sonde) VALUES (?, ?, '', 'Films', 'video', ?, ?, ?, 1)",
                         (f"F:\\{titre}.mkv", titre, duree, annee, maintenant - rang * 100))
        for episode in (1, 2):
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde, serie, saison, episode) "
                         "VALUES (?, ?, '', 'Séries', 'video', 2000, ?, 1, 'Les Brigades', 1, ?)", (f"S:\\B{episode}.mkv", f"E{episode}", maintenant, episode))
        base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, sonde, serie, saison, episode) "
                     "VALUES ('S:\\A1.mkv', 'E1', '', 'Séries', 'video', 2000, ?, 1, 'Arsène', 1, 1)", (maintenant - 9999,))
        base.commit()

        ordres = {"Films": "titre", "Séries": "titre"}
        biblio.tri_de = lambda rayon: ordres.get(rayon, "titre")
        biblio.montrerRayon("Films")
        titres = [biblio.modele_rayon._lignes[r]["titre"] for r in range(biblio.modele_rayon.rowCount())]
        verifier(titres == ["Atalante", "Le Bac", "Écluse", "Hiver", "Zoo"], f"rayon trié par titre : {titres}")
        verifier([l["lettre"] for l in biblio.lettres()] == ["A", "B", "E", "H", "Z"], "lettres du rayon")

        ordres["Films"] = "annee"
        biblio.retrier()
        titres = [biblio.modele_rayon._lignes[r]["titre"] for r in range(biblio.modele_rayon.rowCount())]
        verifier(titres == ["Hiver", "Le Bac", "Écluse", "Zoo", "Atalante"], f"rayon trié par année : {titres}")
        verifier(biblio.lettres() == [], "pas de lettres hors du tri par titre")

        biblio.montrerRayon("Séries")
        titres = [biblio.modele_rayon._lignes[r]["titre"] for r in range(biblio.modele_rayon.rowCount())]
        verifier(titres == ["Arsène", "Les Brigades"], f"séries par titre, article ignoré : {titres}")
        ordres["Séries"] = "ajout"
        biblio.retrier()
        titres = [biblio.modele_rayon._lignes[r]["titre"] for r in range(biblio.modele_rayon.rowCount())]
        verifier(titres == ["Les Brigades", "Arsène"], f"séries par ajout (épisode le plus récent) : {titres}")

        base.close()


def main() -> int:
    essais_purs()
    essais_bibliotheque()
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout est conforme.")
    sys.stdout.flush()
    # Sortie directe : les fils de fond de la bibliothèque (sondes) ne doivent pas tenir la fin de Python.
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
