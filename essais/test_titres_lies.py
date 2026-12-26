"""
Essai de la page d'un film quand aucune fiche en ligne n'a été demandée (fiches désactivées, poste hors ligne).

La colonne « realisateur » vaut alors NULL, pas une chaîne vide. Avant la correction, Bibliotheque.titresLies levait une
exception et FicheTitre.qml s'arrêtait là : ni « Marquer comme vu », ni bonus, ni versions. Les films entrent ici par le
vrai chemin, un dossier ajouté, et l'on demande tout ce que la page demande.

Lancement : python test_titres_lies.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire.bibliotheque import Bibliotheque  # noqa: E402
from petite_video import petite_video  # noqa: E402

ECHANTILLON = petite_video(Path(tempfile.mkdtemp(prefix="mire_video_")) / "essai.mkv")
FILMS = ("La Barque (2001).mkv", "Le Phare (1999).mkv", "Le Quai (2010).mkv")
BONUS = "La Barque (2001)-trailer.mkv"
ATTENTE_MAX_S = 20
echecs: list[str] = []


def controler(nom: str, obtenu, attendu=True) -> None:
    reussi = obtenu == attendu
    print(("  ok   " if reussi else "  ÉCHEC ") + nom + ("" if reussi else f"\n     attendu : {attendu!r}\n     obtenu  : {obtenu!r}"))
    if not reussi:
        echecs.append(nom)


def ouvrir_avec_films(appli: QCoreApplication, racine: Path) -> Bibliotheque:
    """Une bibliothèque neuve où les films sont entrés par un dossier ajouté, comme chez un utilisateur."""
    films = racine / "Films"
    films.mkdir()
    (racine / "donnees").mkdir()
    for nom in (*FILMS, BONUS):
        shutil.copyfile(ECHANTILLON, films / nom)
    biblio = Bibliotheque(racine / "donnees")
    biblio.ajouterDossier(QUrl.fromLocalFile(str(films)), "Films")
    limite = time.monotonic() + ATTENTE_MAX_S
    while time.monotonic() < limite and (biblio._parcours_en_cours or biblio.base.execute(
            "SELECT COUNT(*) FROM medias WHERE duree > 0").fetchone()[0] < len(FILMS) + 1):
        appli.processEvents()
        time.sleep(0.02)
    return biblio


def lies(biblio: Bibliotheque, chemin: str) -> tuple[str, list[str]] | str:
    """Le titre de la rangée et les films qu'elle montre, ou l'erreur : en dehors d'un essai, QML l'écrit au journal et s'arrête."""
    try:
        rangee = biblio.titresLies(chemin)
    except AttributeError as erreur:
        return f"exception : {erreur}"
    return rangee["titre"], [carte["titre"] for carte in rangee["cartes"]]


def main() -> int:
    appli = QCoreApplication(sys.argv)
    with tempfile.TemporaryDirectory(prefix="mire_lies_", ignore_cleanup_errors=True) as nom:
        biblio = ouvrir_avec_films(appli, Path(nom))
        chemins = {Path(ligne["chemin"]).name: ligne["chemin"] for ligne in biblio.base.execute("SELECT chemin FROM medias")}
        barque, phare, quai = (chemins[film] for film in FILMS)
        jamais_demandes = biblio.base.execute("SELECT COUNT(*) FROM medias WHERE realisateur IS NULL").fetchone()[0]
        controler("les films entrent sans réalisateur demandé (NULL)", jamais_demandes, len(FILMS) + 1)

        controler("sans fiche : les films du même dossier", lies(biblio, barque), ("Dans le même dossier", ["Le Phare", "Le Quai"]))
        controler("la fiche se lit : textes vides, jamais absents", [biblio.fiche(barque)[cle] for cle in ("resume", "genres")], ["", ""])
        controler("« Marquer comme vu » a de quoi s'afficher", biblio.etatVu(barque), {"nombre": 1, "vus": 0})
        controler("les bonus sont là", [b["chemin"] for b in biblio.bonusDe(barque)], [chemins[BONUS]])
        controler("aucune autre version", biblio.versionsDe(barque), [])

        # Recherche en cours : deux films ont leur réponse, le troisième pas encore.
        biblio.base.executemany("UPDATE medias SET realisateur = ? WHERE chemin = ?", [("Anne Rey, Luc Vial", barque), ("Luc Vial", quai)])
        controler("un film sans réponse n'empêche pas « Du même réalisateur »", lies(biblio, barque), ("Du même réalisateur", ["Le Quai"]))
        controler("et sa propre page s'ouvre", lies(biblio, phare), ("Dans le même dossier", ["La Barque", "Le Quai"]))
        biblio.fermer()
    print("Titres liés sans fiche : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    return 1 if echecs else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)      # la sonde et l'écoute tournent dans des fils : on ne les attend pas
