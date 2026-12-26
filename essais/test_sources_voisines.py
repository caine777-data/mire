"""
Essai : une source ne touche jamais aux titres d'une autre, voisine par le nom ou rangée dedans.

Deux sources se croisent de deux façons : « Films » et « Films HD » commencent par les mêmes lettres, « Films » et
« Films/Enfants » sont l'une dans l'autre. Retirer ou parcourir la première ne doit ni effacer ni masquer les titres de la
seconde, avec leurs « vus » et leurs reprises. Vrais dossiers, vrais parcours.

Lancement : python test_sources_voisines.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire.bibliotheque import REPOS_FICHIER_S, Bibliotheque  # noqa: E402

ATTENTE_MAX_S = 20
echecs: list[str] = []


def controler(nom: str, condition: bool) -> None:
    print(("  ok    " if condition else "  ÉCHEC ") + nom)
    if not condition:
        echecs.append(nom)


class Poste:
    """Une bibliothèque neuve et ses dossiers, dans un dossier à part."""

    def __init__(self, appli: QCoreApplication, racine: Path, **fichiers: list[str]) -> None:
        self.appli, self.racine = appli, racine
        (racine / "donnees").mkdir(parents=True)
        ancien = time.time() - 10 * REPOS_FICHIER_S - 3600
        rang = 0
        for dossier, noms in fichiers.items():
            for nom in noms:
                rang += 1
                fichier = racine / dossier.replace("__", "/").replace("_", " ") / nom
                fichier.parent.mkdir(parents=True, exist_ok=True)
                fichier.write_bytes(b"x" * (1000 + rang))
                os.utime(fichier, (ancien + rang, ancien + rang))
        self.biblio = Bibliotheque(racine / "donnees", sondes_retenues=True)

    def attendre(self) -> None:
        fin = time.time() + ATTENTE_MAX_S
        self.appli.processEvents()
        while self.biblio._parcours_en_cours and time.time() < fin:
            self.appli.processEvents()
            time.sleep(0.005)
        self.appli.processEvents()

    def source(self, nom: str) -> str:
        return QUrl.fromLocalFile(str(self.racine / nom)).toLocalFile()

    def ajouter(self, nom: str, rayon: str = "Films") -> None:
        self.biblio.ajouterDossier(QUrl.fromLocalFile(str(self.racine / nom)), rayon)
        self.attendre()

    def reparcourir(self) -> None:
        self.biblio._dernier_parcours = 0
        self.biblio.actualiser()
        self.attendre()

    def titres(self) -> list[tuple[str, int, int]]:
        """[(nom du fichier, vu, masqué)] ; un fichier rangé deux fois paraît deux fois."""
        return sorted((Path(ligne["chemin"]).name, ligne["vu"], int(ligne["absent_depuis"] > 0))
                      for ligne in self.biblio.base.execute("SELECT chemin, vu, absent_depuis FROM medias"))

    def tout_voir(self) -> None:
        self.biblio.base.execute("UPDATE medias SET vu = 1")
        self.biblio.base.commit()


def essai_voisines(appli: QCoreApplication, racine: Path) -> None:
    poste = Poste(appli, racine, Films=["a.mkv", "b.mkv", "c.mkv"], Films_HD=["grand.mkv"])
    poste.ajouter("Films")
    poste.ajouter("Films HD")
    poste.tout_voir()
    poste.reparcourir()
    controler("parcourir « Films » ne masque rien de « Films HD »", ("grand.mkv", 1, 0) in poste.titres())
    comptes = {Path(d["chemin"]).name: d["nombre"] for d in poste.biblio.dossiers()}
    controler(f"chaque source compte ses titres seulement ({comptes})", comptes == {"Films": 3, "Films HD": 1})
    poste.biblio.retirerDossier(poste.source("Films"))
    controler("retirer « Films » garde « Films HD » et son « vu »", poste.titres() == [("grand.mkv", 1, 0)])


def essai_imbriquees(appli: QCoreApplication, racine: Path) -> None:
    attendus = [("a.mkv", 1, 0), ("dessin.mkv", 1, 0)]
    poste = Poste(appli, racine / "dedans_d_abord", Films=["a.mkv"], Films__Enfants=["dessin.mkv"])
    poste.ajouter("Films/Enfants")
    poste.ajouter("Films")
    poste.tout_voir()
    poste.reparcourir()
    controler("« Films/Enfants » puis « Films » : chaque film une seule fois", poste.titres() == attendus)
    poste.biblio.retirerDossier(poste.source("Films"))
    controler("retirer « Films » garde « Films/Enfants » et son « vu »", poste.titres() == [("dessin.mkv", 1, 0)])
    poste.ajouter("Films")
    poste.tout_voir()
    poste.biblio.retirerDossier(poste.source("Films/Enfants"))
    poste.attendre()
    controler("retirer « Films/Enfants » : « Films » reprend ses titres, « vus » compris", poste.titres() == attendus)
    poste.reparcourir()
    controler("et les garde au parcours suivant", poste.titres() == attendus)

    # Une base d'avant ce remède, où chaque film était rangé deux fois : douze titres, assez pour une « disparition massive ».
    noms = [f"dessin {n:02d}.mkv" for n in range(12)]
    poste = Poste(appli, racine / "doubles", Films=["a.mkv"], Films__Enfants=noms)
    poste.ajouter("Films/Enfants")
    poste.ajouter("Films")
    enfants = poste.source("Films/Enfants")
    base = poste.biblio.base
    colonnes = ", ".join(c["name"] for c in base.execute("PRAGMA table_info(medias)") if c["name"] not in ("chemin", "vu", "position", "lu_le"))
    base.execute(f"INSERT INTO medias (chemin, vu, position, lu_le, {colonnes}) SELECT ? || substr(chemin, ?), 1, 0, 50, {colonnes} FROM medias "
                 "WHERE substr(chemin, 1, ?) = ?", (str(Path(poste.source("Films"))).replace("\\", "/") + os.sep + "Enfants", len(enfants) + 1, len(enfants), enfants))
    base.commit()
    controler("(les doubles sont posés)", len(poste.titres()) == 25)
    poste.reparcourir()
    visibles = [t for t in poste.titres() if not t[2]]
    controler("les doubles d'une ancienne version s'en vont, le « vu » reste", visibles == [("a.mkv", 0, 0), *((n, 1, 0) for n in noms)])
    controler("sans rien faire confirmer", all(d["introuvables"] == 0 for d in poste.biblio.dossiers()))

    poste = Poste(appli, racine / "dehors_d_abord", Films=["a.mkv"], Films__Enfants=["dessin.mkv"])
    poste.ajouter("Films")
    poste.tout_voir()
    poste.ajouter("Films/Enfants", "Vidéos perso")
    poste.reparcourir()
    controler("« Films » puis « Films/Enfants » : une seule fois, « vus » gardés", poste.titres() == attendus)
    rayons = dict(poste.biblio.base.execute("SELECT titre, rayon FROM medias").fetchall())
    controler(f"et chacun au rayon de sa source ({rayons})", sorted(rayons.values()) == ["Films", "Vidéos perso"])
    poste.biblio.retirerDossier(poste.source("Films"))
    controler("dans l'autre ordre, « Films/Enfants » garde ses titres aussi", poste.titres() == [("dessin.mkv", 1, 0)])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    appli = QCoreApplication(sys.argv)
    with tempfile.TemporaryDirectory(prefix="mire_voisines_", ignore_cleanup_errors=True) as nom:
        essai_voisines(appli, Path(nom) / "voisines")
        essai_imbriquees(appli, Path(nom) / "imbriquees")
    print("Tout passe." if not echecs else f"{len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
