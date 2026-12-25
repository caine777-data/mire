"""
Essai : la langue au lancement, l'anglais selon la région, et ce que la langue ne doit pas changer.

Se passe d'écran ; le changement en marche se vérifie dans test_langue_a_chaud.py.

Lancement : python test_choix_langue.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import categories, choix_langue, langue, regles, sauvegarde_base, series, temps  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

RESULTATS = []
NOEL = date(2023, 12, 25)
# Une vidéo au nom d'appareil : Mire lui donne un titre daté, donc traduit. 14 h 30 à l'heure du poste, quel que soit son
# fuseau : les machines de GitHub sont à l'heure universelle.
TOURNE_LE = datetime(2023, 12, 25, 14, 30).timestamp()


def controler(quoi: str, obtenu, attendu) -> None:
    RESULTATS.append(obtenu == attendu)
    print(f"  {'ok    ' if RESULTATS[-1] else 'ÉCHEC '} {quoi}" + ("" if RESULTATS[-1] else f" : {obtenu!r} au lieu de {attendu!r}"))


def parler(application: QCoreApplication, code: str, region: str = "") -> None:
    os.environ["MIRE_REGION"] = region
    langue.charger(application, code, choix_langue.region_du_poste())


def reglages_neufs(dossier: Path, general: dict | None = None) -> Reglages:
    fichier = dossier / "reglages.json"
    fichier.unlink(missing_ok=True)
    if general is not None:
        fichier.write_text(json.dumps({"general": general}), encoding="utf-8")
    return Reglages(fichier, lambda _chemin: "")


def essais_du_lancement(dossier: Path) -> None:
    def ouvrir(region: str, deja_installee: bool, general: dict | None = None) -> tuple[str, str]:
        os.environ["MIRE_REGION"] = region
        reglages = reglages_neufs(dossier, general)
        return choix_langue.au_lancement(reglages, deja_installee), reglages.valeur("langue")

    controler("première Mire, système anglais", ouvrir("en_US", False), ("en", "auto"))
    controler("première Mire, système français", ouvrir("fr_FR", False), ("fr", "auto"))
    controler("première Mire, système que Mire ne parle pas : l'anglais", ouvrir("ja_JP", False), ("en", "auto"))
    controler("Mire déjà installée : reste en français sur un système anglais", ouvrir("en_US", True, {"canape": "oui"}), ("fr", "fr"))
    controler("le choix fait reste, installée ou non", (ouvrir("fr_FR", True, {"langue": "en"}), ouvrir("en_US", True, {"langue": "auto"})),
              (("en", "en"), ("en", "auto")))
    os.environ["MIRE_LANGUE"] = "fr"
    controler("MIRE_LANGUE impose la langue sans toucher au réglage", ouvrir("en_US", False), ("fr", "auto"))
    controler("... ni rien écrire", (dossier / "reglages.json").exists(), False)
    del os.environ["MIRE_LANGUE"]


def essais_de_la_region(application: QCoreApplication) -> None:
    def dites() -> tuple:
        return (temps.heure_dite(20 * 60 + 50), temps.heure_dite(0), temps.heure_dite(12 * 60 + 5), temps.heure_au_cadran(9 * 60 + 7),
                temps.date_dite(NOEL), temps.jour_et_mois(date(2024, 3, 1)), temps.semaine_jour_et_mois(NOEL))

    parler(application, "en", "en_US")
    controler("anglais, États-Unis", dites(), ("8:50\u00a0PM", "12\u00a0AM", "12:05\u00a0PM", "9:07\u00a0AM", "December 25, 2023", "March 1", "Monday, December 25"))
    parler(application, "en", "en_GB")
    controler("anglais, Grande-Bretagne", dites(), ("20:50", "0:00", "12:05", "09:07", "25 December 2023", "1 March", "Monday 25 December"))
    parler(application, "de", "en_US")
    controler("allemand : la région n'y change rien non plus", dites(),
              ("20:50", "0:00", "12:05", "09:07", "25. Dezember 2023", "1. März", "Montag, 25. Dezember"))
    parler(application, "es", "en_US")
    controler("espagnol : de même", dites(),
              ("20:50", "0:00", "12:05", "09:07", "25 de diciembre de 2023", "1 de marzo", "Lunes, 25 de diciembre"))
    parler(application, "fr", "en_US")
    controler("français : la région n'y change rien", dites(), ("20 h 50", "0 h", "12 h 05", "09:07", "25 décembre 2023", "1er mars", "Lundi 25 décembre"))


def essais_de_l_anglais(application: QCoreApplication, b: Bibliotheque) -> None:
    parler(application, "en", "en_US")
    controler("pluriels : zéro au pluriel", [series.nombre_d_episodes(n) for n in (0, 1, 2)], ["0 episodes", "1 episode", "2 episodes"])
    phrase = regles.phrase({**regles.lire(""), "genre": "Drame", "rayon": "Films"}, {"genre": ["Drame"]})
    controler("phrase d'une playlist : tous ses critères y sont", sorted(m["critere"] for m in phrase), sorted([*regles.CHOIX, *regles.LIBRES]))

    def refus(nom: str) -> bool:
        try:
            categories._controler(b.base, nom)
        except categories.ErreurCategorie:
            return True
        return False

    controler("un nom de rayon est réservé dans toutes les langues", [refus(nom) for nom in ("Movies", "films", "TV shows", "Settings", "Concerts")],
              [True, True, True, True, False])


def essais_de_l_allemand(application: QCoreApplication, b: Bibliotheque) -> None:
    parler(application, "de", "de_AT")
    controler("pluriels allemands : zéro au pluriel", [series.nombre_d_episodes(n) for n in (0, 1, 2)], ["0 Folgen", "1 Folge", "2 Folgen"])
    phrase = regles.phrase({**regles.lire(""), "genre": "Drame", "rayon": "Films"}, {"genre": ["Drame"]})
    controler("phrase d'une playlist en allemand : tous ses critères y sont", sorted(m["critere"] for m in phrase), sorted([*regles.CHOIX, *regles.LIBRES]))
    for nom in ("Filme", "Serien", "Einstellungen"):
        try:
            categories._controler(b.base, nom)
            refuse = False
        except categories.ErreurCategorie:
            refuse = True
        controler(f"« {nom} » est réservé", refuse, True)


def essais_de_l_espagnol(application: QCoreApplication, b: Bibliotheque) -> None:
    parler(application, "es", "es_MX")
    controler("pluriels espagnols : zéro au pluriel", [series.nombre_d_episodes(n) for n in (0, 1, 2)], ["0 episodios", "1 episodio", "2 episodios"])
    phrase = regles.phrase({**regles.lire(""), "genre": "Drame", "rayon": "Films"}, {"genre": ["Drame"]})
    controler("phrase d'une playlist en espagnol : tous ses critères y sont", sorted(m["critere"] for m in phrase), sorted([*regles.CHOIX, *regles.LIBRES]))
    for nom in ("Películas", "Ajustes", "Música"):
        try:
            categories._controler(b.base, nom)
            refuse = False
        except categories.ErreurCategorie:
            refuse = True
        controler(f"« {nom} » est réservé", refuse, True)


def essai_de_la_restauration(dossier: Path) -> None:
    class Poste:
        _dossier_donnees = dossier

    reglages_neufs(dossier, {"langue": "en", "langue_fiches": "fr", "canape": "non"})
    sauvegarde_base.reprendre_reglages(Poste, json.dumps({"general": {"langue": "fr", "langue_fiches": "en", "canape": "oui"}, "titres": {"a": {}}}))
    controler("une restauration rend les réglages, sauf les langues de ce poste", json.loads((dossier / "reglages.json").read_text(encoding="utf-8")),
              {"general": {"langue": "en", "langue_fiches": "fr", "canape": "oui"}, "titres": {"a": {}}})
    sauvegarde_base.reprendre_reglages(Poste, "{abîmé")
    controler("des réglages abîmés passent tels quels", (dossier / "reglages.json").read_text(encoding="utf-8"), "{abîmé")


def peupler(dossier: Path) -> Bibliotheque:
    """La même vie dans chaque langue : des titres, une position, une correction, une playlist par règles."""
    b = Bibliotheque(dossier)
    b.base.execute("INSERT INTO dossiers VALUES ('X:\\Séries', 'Séries')")
    lignes = [("X:\\Séries\\e1.mkv", "S03E01", "Séries", "Brigade", 3, 1, 0.0, "Drame"), ("X:\\Films\\Marée.mkv", "Marée", "Films", "", 0, 0, 0.0, "Drame, Crime"),
              ("X:\\Perso\\VID_20231225_143000.mp4", "VID 20231225 143000", "Vidéos perso", "", 0, 0, TOURNE_LE, "")]
    for chemin, titre, rayon, serie, saison, episode, tournage, genres in lignes:
        b.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, serie, saison, episode, tournage, genres) "
                       "VALUES (?, ?, ?, ?, 'video', 3000, 1, ?, ?, ?, ?, ?)", (chemin, titre, serie, rayon, serie, saison, episode, tournage, genres))
    b.base.commit()
    b.changer_de_langue()
    b.noterPosition(lignes[1][0], 600.0, 3000.0)
    b.marquerVu(lignes[0][0], True)
    b.creerPlaylist("Soir")
    return b


def contenu(b: Bibliotheque) -> dict[str, list]:
    """Toute la base, sans les heures d'écriture ni le titre daté des vidéos perso, propre au poste et jamais synchronisé."""
    tables = [ligne[0] for ligne in b.base.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    rendu = {}
    for table in tables:
        colonnes = [c["name"] for c in b.base.execute(f"PRAGMA table_info({table})")]
        rendu[table] = [{c: ligne[c] for c in colonnes if c != "titre_fiche" and not isinstance(ligne[c], float) and c not in ("cle", "id")}
                        for ligne in b.base.execute(f"SELECT * FROM {table}")]
    return rendu


def essais_des_deux_postes(application: QCoreApplication, dossier: Path) -> None:
    postes = {}
    for code in ("fr", "en"):
        parler(application, code, "en_US")
        (dossier / code).mkdir()
        postes[code] = peupler(dossier / code)
        postes[code].montrerRayon("Vidéos perso")
    titre = "SELECT titre FROM lisibles WHERE rayon = ?"
    controler("chacun dit ses titres dans sa langue", [[b.base.execute(titre, (r,)).fetchone()[0] for r in ("Séries", "Vidéos perso")] for b in postes.values()],
              [["Saison 3 · Épisode 1", "25 décembre 2023, 14 h 30"], ["Season 3 · Episode 1", "December 25, 2023, 2:30\u00a0PM"]])
    controler("mais les deux bases rangent la même chose", contenu(postes["en"]), contenu(postes["fr"]))
    parler(application, "en", "en_US")
    postes["fr"].changer_de_langue()
    controler("et le poste français passé à l'anglais redit les siens", [postes["fr"].base.execute(titre, (r,)).fetchone()[0] for r in ("Séries", "Vidéos perso")],
              ["Season 3 · Episode 1", "December 25, 2023, 2:30\u00a0PM"])
    essais_de_l_anglais(application, postes["fr"])
    essais_de_l_allemand(application, postes["fr"])
    essais_de_l_espagnol(application, postes["fr"])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    application = QCoreApplication(sys.argv)
    os.environ.pop("MIRE_LANGUE", None)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        essais_du_lancement(Path(nom))
        essais_de_la_region(application)
        essai_de_la_restauration(Path(nom))
        essais_des_deux_postes(application, Path(nom))
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.", flush=True)
    # Les bibliothèques ont lancé des fils de fond : on n'attend pas leur fin.
    os._exit(0 if all(RESULTATS) else 1)


if __name__ == "__main__":
    main()
