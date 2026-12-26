"""
Essai des fichiers écrits ou repris d'un bloc (audit expert 0.75.1, C5), sans réseau ni vidéo.

- une restauration dont les réglages sont abîmés reprend la bibliothèque et garde les réglages d'ici ;
- l'état du blocage à distance survit à une écriture interrompue (disque plein) ;
- deux playlists dont les noms donnent le même fichier .m3u8 sont exportées toutes les deux ;
- deux clics sur « Chercher sur le réseau » ne lancent qu'une recherche.

Lancement : python test_ecritures_sures.py
"""

import json
import os
import sys
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import maj, reglages, reseau, sauvegarde, sauvegarde_base  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

echecs: list[str] = []


def verifier(vrai: bool, nom: str) -> None:
    print(("ok    " if vrai else "ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def essayer_la_restauration(biblio: Bibliotheque, racine: Path) -> None:
    d_ici = racine / "donnees" / "reglages.json"
    d_ici.write_text('{"general": {"canape": "oui"}}', encoding="utf-8")
    sauvegarde_base.sauvegarder(biblio, racine)
    copie = racine / sauvegarde_base.NOM_SAUVEGARDE / "reglages.json"

    d_ici.write_text('{"general": {"canape": "non"}}', encoding="utf-8")
    for contenu, nom in ((b'{"general": {"cana', "tronqués"), (b"[1, 2]", "d'une autre forme"), (b'{"general": "\xff"}', "mal encodés")):
        copie.write_bytes(contenu)
        biblio.base.execute("DELETE FROM playlists")
        message = sauvegarde_base.restaurer(biblio, racine)
        verifier(b"non" in d_ici.read_bytes(), f"réglages {nom} : ceux d'ici sont gardés")
        verifier(message.startswith("Sauvegarde restaurée") and "réglages" in message, f"et le message le dit : {message}")
        verifier(biblio.base.execute("SELECT COUNT(*) FROM playlists").fetchone()[0] == 2, "la bibliothèque, elle, est reprise")

    copie.write_text('{"general": {"canape": "oui"}}', encoding="utf-8")
    message = sauvegarde_base.restaurer(biblio, racine)
    verifier(message == "Sauvegarde restaurée." and json.loads(d_ici.read_text(encoding="utf-8"))["general"]["canape"] == "oui",
             "des réglages sains sont repris")


def essayer_la_sauvegarde(biblio: Bibliotheque, racine: Path) -> None:
    """Une sauvegarde qui échoue en route laisse intacte celle d'avant, et ne laisse aucun reste à côté."""
    depot = racine / "cle_usb"
    depot.mkdir()
    sauvegarde_base.sauvegarder(biblio, depot)
    cible = depot / sauvegarde_base.NOM_SAUVEGARDE
    avant = {f.name: f.read_bytes() for f in cible.iterdir()}
    verifier(sauvegarde.defaut_de(cible / "mire.sqlite") == "", "la première sauvegarde est bonne")

    class BaseQuiLache:
        """La vraie base, dont la copie écrit un début de fichier puis perd le disque."""
        def __init__(self, base) -> None:
            self.vraie = base

        def __getattr__(self, nom):
            return getattr(self.vraie, nom)

        def backup(self, copie) -> None:
            copie.execute("CREATE TABLE debut (x)")
            copie.commit()
            raise sqlite3.OperationalError("disk I/O error")

    vraie = biblio._base
    biblio._base = BaseQuiLache(vraie)
    try:
        message = sauvegarde_base.sauvegarder(biblio, depot)
    finally:
        biblio._base = vraie
    verifier("échoué" in message, f"une copie coupée le dit : {message}")
    verifier({f.name: f.read_bytes() for f in cible.iterdir()} == avant, "et la sauvegarde d'avant est intacte, sans reste à côté")

    controle, sauvegarde.defaut_de = sauvegarde.defaut_de, lambda *_: "Cette sauvegarde est abîmée."
    try:
        message = sauvegarde_base.sauvegarder(biblio, depot)
    finally:
        sauvegarde.defaut_de = controle
    verifier("abîmée" in message and {f.name: f.read_bytes() for f in cible.iterdir()} == avant, f"une copie abîmée ne la remplace pas non plus : {message}")
    verifier(sauvegarde_base.sauvegarder(biblio, depot).startswith("Sauvegarde faite"), "la suivante passe")


def essayer_les_reglages(racine: Path) -> None:
    """Un fichier de réglages abîmé n'empêche pas Mire de s'ouvrir, et reste récupérable à côté."""
    for rang, contenu in enumerate((b'{"general": {"cana', b"[1, 2]", b'{"general": "\xff"}')):
        fichier = racine / f"reglages{rang}.json"
        fichier.write_bytes(contenu)
        try:
            reglages.Reglages(fichier, lambda chemin: "")
            garde = fichier.with_suffix(".abime.json")
            verifier(garde.is_file() and garde.read_bytes() == contenu, f"réglages abîmés ({contenu!r}) : Mire s'ouvre, le fichier est gardé de côté")
        except (ValueError, TypeError) as erreur:
            verifier(False, f"réglages abîmés ({contenu!r}) : Mire ne s'ouvre pas ({erreur!r})")


def essayer_le_blocage(racine: Path) -> None:
    """Le blocage décidé par l'éditeur est retenu, même si l'écriture suivante s'arrête au milieu."""
    os.environ[maj.VARIABLE_ESSAI] = "maj"      # aucune lecture en ligne pendant l'essai
    dossier = racine / "veille"
    dossier.mkdir()
    veille = maj.Veille("1.0.0", dossier)
    veille._appliquer(None, {"bloque": True})
    verifier(maj.Veille("1.0.0", dossier).bloquee, "le blocage est retenu sur le poste")

    ecrire = Path.write_text

    def ecrire_a_moitie(fichier: Path, texte: str, *arguments, **options):
        ecrire(fichier, texte[: len(texte) // 2], *arguments, **options)
        raise OSError("disque plein")

    Path.write_text = ecrire_a_moitie
    try:
        veille._appliquer(None, {"bloque": False})
    finally:
        Path.write_text = ecrire
    verifier(maj.Veille("1.0.0", dossier).bloquee, "une écriture interrompue laisse l'état d'avant")
    veille._bloquee = True
    veille._appliquer(None, {"bloque": False})
    verifier(not maj.Veille("1.0.0", dossier).bloquee, "une levée bien écrite est retenue")


def essayer_l_export(biblio: Bibliotheque, racine: Path) -> None:
    biblio.base.execute("DELETE FROM playlists")
    for nom in ("Rock/Pop", "Rock:Pop", "rock_pop", "Rock_Pop (2)", "Calme"):
        biblio.creerPlaylist(nom)
    for passage in ("export", "second export au même endroit"):
        sortie = racine / "export"
        sortie.mkdir(exist_ok=True)
        sauvegarde_base.exporter_playlists(biblio, sortie)
        noms = sorted(f.name for f in sortie.glob("*.m3u8"))
        verifier(len(noms) == 5 and "Calme.m3u8" in noms, f"{passage} : un fichier par playlist {noms}")


def essayer_la_recherche(application: QCoreApplication) -> None:
    """Deux clics pendant que le réseau répond : une seule recherche, un seul résultat ; puis une nouvelle est possible."""
    lancees, repondre, recus = [], threading.Event(), []

    def lente(*poste) -> list:
        lancees.append(poste)
        repondre.wait(5)
        return []

    reseau.postes_qui_partagent = reseau.partages_de = lente
    service = reseau.Reseau()
    service.postesTrouves.connect(recus.append)
    service.partagesTrouves.connect(lambda poste, noms: recus.append(poste))

    def attendre(nombre: int) -> None:
        fin = time.monotonic() + 5
        while len(recus) < nombre and time.monotonic() < fin:
            application.processEvents()
            time.sleep(0.01)

    for _ in range(3):
        service.chercherPostes()
        service.chercherPartages("nas")
    service.chercherPartages("autre")
    time.sleep(0.2)
    verifier(sorted(lancees) == [(), ("autre",), ("nas",)], f"une recherche par demande différente : {lancees}")
    repondre.set()
    attendre(3)
    service.chercherPostes()
    attendre(4)
    verifier(len(recus) == 4 and len(lancees) == 4, "la recherche suivante repart une fois la première finie")


def main() -> None:
    application = QCoreApplication(sys.argv)
    racine = Path(tempfile.mkdtemp(prefix="mire_ecritures_"))
    biblio = Bibliotheque(racine / "donnees")
    biblio.creerPlaylist("Une")
    biblio.creerPlaylist("Deux")
    essayer_la_restauration(biblio, racine)
    essayer_la_sauvegarde(biblio, racine)
    essayer_les_reglages(racine)
    essayer_l_export(biblio, racine)
    essayer_le_blocage(racine)
    essayer_la_recherche(application)
    print("\n" + ("Tout est conforme." if not echecs else f"{len(echecs)} écart(s)."))
    sys.stdout.flush()
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
