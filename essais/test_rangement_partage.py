"""
Essai des corrections partagées : deux postes rangent les mêmes fichiers sous des chemins différents et échangent leur état.
Ce qui est corrigé sur l'un se retrouve sur l'autre ; le dernier geste l'emporte ; un état abîmé n'abîme rien.

Lancement : python test_rangement_partage.py   (code de sortie 1 si un contrôle échoue)
"""

import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import rangement, schema  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.constantes import FICHE_CHOISIE, FICHE_REFUSEE, FICHE_TROUVEE  # noqa: E402
from mire.reglages import Reglages  # noqa: E402
from mire.synchro import Synchro, exporter, integrer, integrer_rangement  # noqa: E402

echecs = 0
KAAMELOTT = [f"Kaamelott/Kaamelott S01E0{n}.mkv" for n in (1, 2, 3)]
BLEACH = [f"Animes/Bleach/Bleach S01E0{n}.mkv" for n in (1, 2)]
NARUTO = [f"Animes/Naruto/Naruto S01E0{n}.mkv" for n in (1, 2)]
PILOTE, MAKING = "Kaamelott/Pilote.mkv", "Kaamelott/Making of.mkv"
ALIEN, ALIEN_BONUS, SOLO = "Alien (1979).mkv", "Les coulisses.mkv", "Dune (2021).mkv"


def controler(nom: str, obtenu, attendu=True) -> None:
    global echecs
    if obtenu != attendu:
        echecs += 1
    print(f"{'ok   ' if obtenu == attendu else 'ÉCHEC'} {nom}" + ("" if obtenu == attendu else f" : {obtenu!r} au lieu de {attendu!r}"))


class Poste:
    """Une bibliothèque remplie sans parcours : les fichiers n'existent pas, seuls leurs chemins comptent."""

    def __init__(self, racine: Path, nom: str, films: str, series: str) -> None:
        self.films, self.series, self.donnees = films, series, racine / nom
        self.donnees.mkdir()
        self.biblio = Bibliotheque(self.donnees)
        self.base = self.biblio.base
        self.base.executemany("INSERT INTO dossiers (chemin, rayon) VALUES (?, ?)", [(films, "Films"), (series, "Séries")])
        for relatif in (ALIEN, ALIEN_BONUS, SOLO):
            self.ajouter(relatif, "Films", titre=Path(relatif).stem, fiche_id=7, titre_fiche=Path(relatif).stem)
        for serie, episodes in (("Kaamelott", KAAMELOTT), ("Bleach", BLEACH), ("Naruto", NARUTO)):
            for n, relatif in enumerate(episodes, 1):
                self.ajouter(relatif, "Séries", titre=f"S01E0{n}", serie=serie, sous_titre=serie, saison=1, episode=n, fiche_id=len(serie), genres="Comédie")
        for relatif in (PILOTE, MAKING):
            self.ajouter(relatif, "Séries", titre=Path(relatif).stem, fiche_etat=0)
        self.base.commit()

    def chemin(self, relatif: str) -> str:
        """Le chemin d'ici, avec les barres de ce poste."""
        source = self.films if relatif in (ALIEN, ALIEN_BONUS, SOLO) else self.series
        barre = "\\" if "\\" in source else "/"
        return source + barre + relatif.replace("/", barre)

    def ajouter(self, relatif: str, rayon: str, **champs) -> None:
        valeurs = {"sous_titre": "", "genre": "video", "ajoute": 1.0, "fiche_etat": FICHE_TROUVEE, "sonde": 1, "duree": 1500.0} | champs
        self.base.execute(f"INSERT INTO medias (chemin, rayon, {', '.join(valeurs)}) VALUES (?, ?{', ?' * len(valeurs)})", (self.chemin(relatif), rayon, *valeurs.values()))

    def corriger(self, cible: str, **demande) -> None:
        time.sleep(0.01)        # deux gestes ne tombent jamais au même instant
        if "rattache" in demande and not demande["rattache"].startswith("serie:"):
            demande["rattache"] = self.chemin(demande["rattache"])
        if "chemins" in demande:
            demande["chemins"] = [self.chemin(c) for c in demande["chemins"]]
        self.biblio.corriger(cible if cible.startswith("serie:") or not cible else self.chemin(cible), demande)

    def annuler(self) -> None:
        time.sleep(0.01)
        self.biblio.annulerMarquage()

    def recevoir(self, autre: "Poste") -> int:
        """Comme Synchro, mais sans fichier : l'état passe quand même par le JSON."""
        nombre = integrer_rangement(self.biblio, json.loads(json.dumps(exporter(autre.base))))
        if nombre:
            rangement.conclure_des_corrections_recues(self.biblio)
        return nombre

    def lire(self, relatif: str, *champs: str) -> tuple:
        return tuple(self.base.execute(f"SELECT {', '.join(champs)} FROM medias WHERE chemin = ?", (self.chemin(relatif),)).fetchone())

    def famille(self, cible: str) -> str:
        return self.biblio.rangementDe(cible if cible.startswith("serie:") else self.chemin(cible))["famille"]


def essayer(a: Poste, b: Poste, racine: Path, appli: QCoreApplication) -> None:
    controler("rien à dire, rien à prendre", (b.recevoir(a), sum(len(r) for r in exporter(a.base)["rangement"].values())), (0, 0))

    # --- La forme ---
    a.corriger(PILOTE, forme="episode", rattache="serie:Kaamelott", saison=0, episode=4)
    a.corriger(MAKING, forme="bonus", rattache="serie:Kaamelott")
    a.corriger(ALIEN_BONUS, forme="bonus", rattache=ALIEN)
    controler("trois corrections reprises", b.recevoir(a), 3)
    controler("une vidéo devient un épisode, à son numéro", b.lire(PILOTE, "forme", "rayon", "serie", "saison", "episode"), ("episode", "Séries", "Kaamelott", 0, 4))
    controler("un bonus de série", b.lire(MAKING, "forme", "bonus_de"), ("bonus", "serie:Kaamelott"))
    controler("un bonus de film, dont le chemin est celui d'ici", b.lire(ALIEN_BONUS, "forme", "bonus_de"), ("bonus", b.chemin(ALIEN)))
    controler("rien de plus la seconde fois", b.recevoir(a), 0)
    controler("ni en retour", a.recevoir(b), 0)
    a.corriger(KAAMELOTT[2], forme="film")
    b.recevoir(a)
    controler("un épisode devient un film", b.lire(KAAMELOTT[2], "forme", "rayon", "serie"), ("film", "Films", ""))
    a.annuler()
    controler("l'annulation se partage", (b.recevoir(a) > 0, *b.lire(KAAMELOTT[2], "forme", "rayon", "serie", "saison", "episode")), (True, "", "Séries", "Kaamelott", 1, 3))
    controler("l'annulation ne revient pas à l'envoyeur", (a.recevoir(b), *a.lire(KAAMELOTT[2], "forme", "serie")), (0, "", "Kaamelott"))

    # --- La famille et la fiche, chacune à sa date ---
    a.corriger("serie:Kaamelott", forme="serie", famille="documentaire")
    b.corriger("serie:Kaamelott", forme="serie", fiche=4242)
    b.recevoir(a)
    a.recevoir(b)
    for nom, poste in (("premier", a), ("second", b)):
        controler(f"famille d'ici et fiche de là-bas se cumulent ({nom} poste)",
                  (poste.famille("serie:Kaamelott"), *poste.lire(KAAMELOTT[0], "fiche_etat", "fiche_id")), ("documentaire", FICHE_CHOISIE, 4242))
    a.corriger(SOLO, forme="film", famille="animation")
    b.corriger(SOLO, forme="film", famille="documentaire")
    a.recevoir(b), b.recevoir(a)
    controler("deux avis contraires : le dernier l'emporte partout", (a.famille(SOLO), b.famille(SOLO)), ("documentaire", "documentaire"))
    a.corriger(SOLO, forme="film", famille="", fiche=-1)
    b.recevoir(a)
    controler("rendre la famille à Mire, refuser la fiche", b.lire(SOLO, "famille_choisie", "fiche_etat"), ("", FICHE_REFUSEE))
    a.annuler()
    b.recevoir(a)
    controler("l'annulation rend la famille et la recherche de la fiche", b.lire(SOLO, "famille_choisie", "fiche_etat"), ("documentaire", 0))
    a.corriger(PILOTE, forme="episode", rattache="serie:Bleach", saison=0, episode=1)
    b.corriger("serie:Bleach", forme="serie", famille="animation")
    b.recevoir(a)
    controler("rejoindre une série n'en change pas la famille", (b.famille("serie:Bleach"), b.lire(PILOTE, "serie")), ("animation", ("Bleach",)))

    # --- Les règles de dossier ---
    a.recevoir(b)
    a.corriger("serie:Naruto", forme="serie", famille="animation", toutLeDossier=True)
    controler("la règle part avec le dossier", list(exporter(a.base)["rangement"]["dossiers"]), ["séries/animes/"])
    b.recevoir(a)
    controler("elle s'applique aux titres d'ici", (b.famille("serie:Naruto"), b.lire(NARUTO[0], "famille_dossier")), ("animation", ("animation",)))
    a.corriger("serie:Naruto", forme="serie", famille="")
    b.recevoir(a)
    controler("son retrait aussi", (b.famille("serie:Naruto"), b.lire(NARUTO[0], "famille_dossier")), ("courant", ("",)))
    controler("et il ne revient pas", (a.recevoir(b), a.famille("serie:Naruto")), (0, "courant"))
    for poste in (a, b):
        poste.base.execute("DELETE FROM regles_dossiers")
    rangement._noter_regle(a.biblio, a.series + "/", famille="animation")
    controler("le dossier donné à Mire part avec son nom", list(exporter(a.base)["rangement"]["dossiers"]), ["séries///séries"])
    controler("il ne vise pas un dossier d'un autre nom", (b.recevoir(a), b.famille("serie:Naruto")), (0, "courant"))
    a.base.execute("DELETE FROM regles_dossiers")

    # --- Ce qui n'est pas encore là, et ce qui est abîmé ---
    b.base.execute("DELETE FROM medias WHERE chemin = ?", (b.chemin(ALIEN),))
    forme_d_avant = b.lire(SOLO, "forme", "bonus_de")
    a.corriger(SOLO, forme="bonus", rattache=ALIEN)
    controler("un film absent : la correction attend", (b.recevoir(a), b.lire(SOLO, "forme", "bonus_de")), (0, forme_d_avant))
    b.ajouter(ALIEN, "Films", titre="Alien")
    b.recevoir(a)
    controler("elle s'applique à son arrivée", b.lire(SOLO, "forme", "bonus_de"), ("bonus", b.chemin(ALIEN)))
    avant = b.lire(KAAMELOTT[0], "forme", "famille_choisie", "fiche_id", "serie")
    cle, futur, tantot = "séries/kaamelott/kaamelott s01e01.mkv", time.time() + 10 * 365 * 86400, time.time() + 60
    abime = {"formes": {cle: [futur, "film", "", 0, 0], "x": [tantot, "film"], "y": 3, "z": [tantot, "episode", "serie:", 1, 1], "t": [tantot, ["film"], "", 0, 0]},
             "familles": {cle: [tantot, "nouvelle famille"], "x": [tantot, None]}, "fiches": {cle: [tantot, True], "x": [tantot, 2**80]}, "dossiers": [1]}
    controler("entrées abîmées, folles ou inconnues refusées", (integrer_rangement(b.biblio, {"rangement": abime}), b.lire(KAAMELOTT[0], "forme", "famille_choisie", "fiche_id", "serie")), (0, avant))
    controler("une rubrique qui n'en est pas une", integrer_rangement(b.biblio, {"rangement": "oui"}), 0)
    ancien = exporter(a.base)
    del ancien["rangement"]
    controler("un poste d'avant 0.88 ne dit rien, et ne gêne pas", (integrer_rangement(b.biblio, ancien), integrer(b.base, ancien) >= 0), (0, True))

    # --- Les corrections faites avant d'être datées ---
    for poste in (a, b):
        poste.base.execute("UPDATE medias SET forme_le = 0, famille_le = 0, fiche_choisie_le = 0, famille_choisie = ''")
    a.base.execute("UPDATE medias SET famille_choisie = 'emission' WHERE serie = 'Naruto'")
    b.base.execute("UPDATE medias SET famille_choisie = 'drama', famille_le = 50 WHERE serie = 'Bleach'")
    a.base.execute("UPDATE medias SET famille_choisie = 'emission' WHERE serie = 'Bleach'")
    schema.dater_les_corrections(a.biblio)
    b.recevoir(a)
    controler("elles se partagent, mais cèdent à un geste daté", (b.famille("serie:Naruto"), b.famille("serie:Bleach")), ("emission", "drama"))

    # --- Par le vrai dossier de synchronisation ---
    partage = racine / "partage"
    partage.mkdir()
    synchros = []
    for poste in (a, b):
        reglages = Reglages(poste.donnees / "reglages.json", lambda chemin: "Films")
        reglages.regler("synchro_dossier", str(partage))
        synchros.append(Synchro(poste.biblio, reglages, poste.donnees))
    a.corriger("serie:Naruto", forme="serie", famille="documentaire")
    b.corriger("serie:Kaamelott", forme="serie", famille="animation")
    controler("une correction s'annule tant que rien n'est arrivé", b.biblio._avant_rangement is not None)
    for synchro in (*synchros, *synchros):
        synchro.synchroniser()
        limite = time.monotonic() + 20
        while not synchro.message.startswith("Synchronisé") and time.monotonic() < limite:
            appli.processEvents()
            time.sleep(0.01)
    controler("les deux postes disent la même chose", [(p.famille("serie:Naruto"), p.famille("serie:Kaamelott")) for p in (a, b)], [("documentaire", "animation")] * 2)
    controler("ce qui est arrivé ne s'efface pas par « Annuler »", b.biblio._avant_rangement, None)


def main() -> int:
    appli = QCoreApplication(sys.argv)
    racine = Path(tempfile.mkdtemp(prefix="mire_partage_"))
    # Le second poste est sous Windows quand l'essai l'est aussi. Ailleurs, « Z:\\… » n'est pas un chemin : une appli Linux
    # n'en a jamais dans sa base, et relire le nom d'un épisode y donnerait le chemin entier pour nom de série.
    du_bureau = (r"Z:\Mes films", r"Z:\Mes séries") if sys.platform == "win32" else ("/media/bureau/Mes films", "/media/bureau/Mes séries")
    a, b = Poste(racine, "salon", "/nas/Films", "/nas/Séries"), Poste(racine, "bureau", *du_bureau)
    try:
        essayer(a, b, racine, appli)
    finally:
        for poste in (a, b):
            poste.biblio.fermer()
        shutil.rmtree(racine, ignore_errors=True)
    print("Corrections partagées : tout est conforme." if not echecs else f"Corrections partagées : {echecs} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)      # même sortie que l'appli : les fils de sonde de mpv ne rendent pas toujours la main
