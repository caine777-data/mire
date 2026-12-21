"""
Essai : un fichier renommé entre deux lancements garde ses réglages, dans les vrais programmes lancer.py et serveur.py.

test_deplacement.py contrôle le mécanisme ; celui-ci prouve que les deux programmes le branchent. Chacun est lancé dans
son processus, sur une bibliothèque fabriquée dont un fichier vient d'être renommé, et l'on attend que reglages.json
suive. Contrôle d'abord, dans ce processus et avec un vrai parcours en tâche de fond, que l'annonce part une fois la
base validée et que les réglages l'écoutent dans leur propre fil.
Un vrai morceau étiqueté enfin, dans un dossier renommé : son titre reste affiché pendant que la sonde le relit.
Des vidéos perso : elles n'ont pas de fiche en ligne, aucun titre ne part sur le réseau.
Lancement : python test_deplacement_appli.py   (code de sortie 1 si un contrôle échoue)
"""

import json
import os
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
APPLI = ICI.parent / "appli"
sys.path.insert(0, str(APPLI))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QThread, QUrl, Slot  # noqa: E402

from mire.bibliotheque import REPOS_FICHIER_S, Bibliotheque  # noqa: E402
from mire.constantes import RAYON_MUSIQUE, RAYON_PERSO  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

ATTENTE_MAX_S = 60
CALME_S = 0.5               # reglages.json n'est lu qu'une fois tranquille : Windows refuse de remplacer un fichier ouvert
DECALAGE_MS = 250
DERNIERES_LIGNES = 1500     # caractères de la sortie du programme montrés avec un échec
echecs: list[str] = []
ouvertes: list[Bibliotheque] = []       # gardées jusqu'au bout : leur fil des sondes émet encore des signaux en s'arrêtant


def controler(nom: str, condition: bool, detail: str = "") -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom + ("" if condition else f"\n{detail}"))
    if not condition:
        echecs.append(nom)


class ReglagesObserves(Reglages):
    """Note, à chaque annonce, le fil où elle est reçue et ce qu'une autre connexion lit alors dans la base."""

    base_sur_disque: Path
    dans_son_fil: bool | None = None
    deja_valides: set[str] = set()

    @Slot("QVariantMap")
    def suivre_deplacements(self, deplaces: dict) -> None:
        self.dans_son_fil = QThread.currentThread() == self.thread()
        autre = sqlite3.connect(self.base_sur_disque)       # ne voit que ce qui est validé
        self.deja_valides = {ligne[0] for ligne in autre.execute("SELECT chemin FROM medias")}
        autre.close()
        super().suivre_deplacements(deplaces)


def au_repos(biblio: Bibliotheque) -> bool:
    """Ni parcours ni sonde : fermer la base sous le fil des sondes le ferait échouer."""
    return not (biblio._parcours_en_cours or biblio._sonde_occupee or biblio._file_sondes.qsize()
                or biblio.base.execute("SELECT 1 FROM medias WHERE sonde = 0").fetchone())


def attendre(appli: QCoreApplication, condition) -> bool:
    fin = time.monotonic() + ATTENTE_MAX_S
    while time.monotonic() < fin:
        if condition():
            return True
        appli.processEvents()
        time.sleep(0.02)
    return False


def preparer(appli: QCoreApplication, racine: Path) -> tuple[Bibliotheque, ReglagesObserves, Path, str]:
    """Une source d'une vidéo, parcourue, avec un décalage de sous-titres et une file. Rend aussi le fichier et son chemin en base."""
    films, donnees = racine / "Films", racine / "donnees"
    films.mkdir(parents=True)
    fichier = films / "Anniversaire de Papi.mkv"
    fichier.write_bytes(b"x" * 1000)
    ancien = time.time() - 10 * REPOS_FICHIER_S - 3600
    os.utime(fichier, (ancien, ancien))
    biblio = Bibliotheque(donnees)
    ouvertes.append(biblio)
    reglages = ReglagesObserves(donnees / "reglages.json", lambda chemin: RAYON_PERSO)
    reglages.base_sur_disque = donnees / "mire.sqlite"
    reglages.regler("depart", "fait")
    reglages.regler("fiches_en_ligne", False)
    biblio.ajouterDossier(QUrl.fromLocalFile(str(films)), RAYON_PERSO)
    attendre(appli, lambda: au_repos(biblio))
    chemin = biblio.base.execute("SELECT chemin FROM medias").fetchone()["chemin"]
    reglages.reglerDecalageSousTitres(chemin, DECALAGE_MS)
    reglages.noterSeance([chemin], False)
    return biblio, reglages, fichier, chemin


def renommer(fichier: Path, chemin: str) -> str:
    """Renomme sur le disque ; rend le nouveau chemin, écrit comme Mire l'écrit (elle garde les barres de la source)."""
    nouveau = fichier.with_name("Les 80 ans de Papi.mkv")
    fichier.rename(nouveau)
    return chemin.replace(fichier.name, nouveau.name)


def essai_ordre_et_fil(appli: QCoreApplication, racine: Path) -> None:
    biblio, reglages, fichier, chemin = preparer(appli, racine)
    biblio.fichiersDeplaces.connect(reglages.suivre_deplacements)
    nouveau = renommer(fichier, chemin)
    biblio._dernier_parcours = 0        # l'essai n'attend pas la pause entre deux parcours
    biblio.actualiser()
    attendre(appli, lambda: au_repos(biblio))
    # Sans écoute, les attributs observés garderaient leur valeur de départ et les contrôles échoueraient.
    controler("l'annonce est reçue dans le fil des réglages", reglages.dans_son_fil is True, str(reglages.dans_son_fil))
    controler("... une fois le nouveau chemin validé en base", reglages.deja_valides == {nouveau}, str(reglages.deja_valides))
    controler("... et le décalage suit", reglages.decalageSousTitres(nouveau) == DECALAGE_MS)
    biblio.fermer()


def essai_programme(appli: QCoreApplication, racine: Path, programme: str, *arguments: str) -> None:
    biblio, _, fichier, chemin = preparer(appli, racine)
    biblio.fermer()
    nouveau = renommer(fichier, chemin)
    donnees, sortie = racine / "donnees", racine / "sortie.txt"
    env = os.environ | {"QT_QPA_PLATFORM": "offscreen", "PYTHONIOENCODING": "utf-8", "MIRE_DONNEES": str(donnees), "MIRE_OUVERTURE": "aucune"}

    lue_le = 0.0

    def a_suivi() -> bool:
        nonlocal lue_le
        ecrite_le = (donnees / "reglages.json").stat().st_mtime
        if ecrite_le == lue_le or time.time() - ecrite_le < CALME_S:
            return False
        lue_le = ecrite_le
        lus = json.loads((donnees / "reglages.json").read_text(encoding="utf-8"))
        return lus["titres"] == {nouveau: {"decalage_st": DECALAGE_MS}} and lus["seance"].get("a_suivre") == [nouveau]

    with sortie.open("w", encoding="utf-8") as journal:
        lance = subprocess.Popen([sys.executable, str(APPLI / programme), *arguments], env=env, stdout=journal, stderr=subprocess.STDOUT)
        try:
            reussi = attendre(appli, a_suivi)
        finally:
            lance.kill()
            lance.wait()
    controler(f"{programme} : les réglages et la file suivent le fichier renommé", reussi,
              sortie.read_text(encoding="utf-8", errors="replace")[-DERNIERES_LIGNES:])


def morceau_etiquete(**champs: str) -> bytes:
    """Un court mp3 muet précédé de ses étiquettes (ID3v2.3) ; sans champ, un mp3 sans étiquettes."""
    cadres = b""
    for nom, texte in champs.items():
        contenu = b"\x03" + texte.encode()             # 3 : texte en UTF-8
        cadres += nom.encode() + struct.pack(">I", len(contenu)) + b"\0\0" + contenu
    # La taille de l'en-tête s'écrit sur quatre fois sept bits.
    entete = b"ID3\x03\0\0" + bytes((len(cadres) >> decalage) & 127 for decalage in (21, 14, 7, 0)) + cadres if champs else b""
    trame_muette = bytes([0xFF, 0xFB, 0x90, 0xC0]) + b"\0" * 413
    return entete + trame_muette * 200


def essai_vrai_morceau(appli: QCoreApplication, racine: Path) -> None:
    dossier = racine / "Musique" / "Vieux"
    dossier.mkdir(parents=True)
    # Le titre de « Heroes » est aussi son nom de fichier : seule la relecture sait qu'il vient des étiquettes.
    (dossier / "piste04.mp3").write_bytes(morceau_etiquete(TIT2="Golden Years", TPE1="Bowie", TALB="Station to Station", TYER="1976"))
    (dossier / "Heroes.mp3").write_bytes(morceau_etiquete(TIT2="Heroes", TPE1="Bowie") + b"\0")
    (dossier / "maquette.mp3").write_bytes(morceau_etiquete() + b"\0\0")
    biblio = Bibliotheque(racine / "donnees")
    ouvertes.append(biblio)
    biblio.ajouterDossier(QUrl.fromLocalFile(str(racine / "Musique")), RAYON_MUSIQUE)
    attendre(appli, lambda: au_repos(biblio))

    def montres() -> dict[str, tuple]:
        return {Path(m["chemin"]).name: (m["titre"], m["sous_titre"], m["annee"]) for m in biblio.base.execute("SELECT * FROM presents")}
    controler("morceaux : étiquettes lues à l'arrivée", montres().get("piste04.mp3") == ("Golden Years", "Bowie · Station to Station", 1976), str(montres()))
    neuf = dossier.with_name("Neuf")
    dossier.rename(neuf)
    (neuf / "maquette.mp3").rename(neuf / "maquette finale.mp3")
    (neuf / "Heroes.mp3").rename(neuf / "09.mp3")
    sur_le_moment: list[dict] = []
    biblio.fichiersDeplaces.connect(lambda _: sur_le_moment.append(montres()))      # avant tout résultat de la sonde
    biblio.relireDossiers()
    attendre(appli, lambda: sur_le_moment and au_repos(biblio))
    controler("dossier renommé : le titre étiqueté ne disparaît pas un instant",
              bool(sur_le_moment) and sur_le_moment[0].get("piste04.mp3") == ("Golden Years", "Bowie · Station to Station", 1976), str(sur_le_moment))
    attendus = {"piste04.mp3": ("Golden Years", "Bowie · Station to Station", 1976), "09.mp3": ("Heroes", "Bowie", 0), "maquette finale.mp3": ("maquette finale", "Neuf", 0)}
    controler("... une fois relus : chacun ses étiquettes, sinon son nouveau nom", montres() == attendus, str(montres()))
    biblio.fermer()


def main() -> int:
    appli = QCoreApplication(sys.argv)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        racine = Path(dossier)
        essai_ordre_et_fil(appli, racine / "ordre")
        essai_vrai_morceau(appli, racine / "morceau")
        essai_programme(appli, racine / "lancer", "lancer.py")
        essai_programme(appli, racine / "serveur", "serveur.py", "--donnees", str(racine / "serveur" / "donnees"),
                        "--dossier", f"{RAYON_PERSO}={racine / 'serveur' / 'Films'}", "--hote", "127.0.0.1")
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
