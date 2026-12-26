"""
Essai de la mise à jour et du blocage : comparaison des versions, décisions tirées
des fichiers publiés, lecture réelle par HTTP sur un petit serveur local.

Lancement : python test_maj.py   (code de sortie 1 si un contrôle échoue)
"""

import functools
import hashlib
import http.server
import json
import socketserver
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import langue, maj, radios  # noqa: E402
from mire.maj import (ErreurInstallation, Veille, adresse_installeur, comparer_versions, etat_blocage, etat_mise_a_jour,  # noqa: E402
                      notes_dites, telecharger_installeur, telecharger_json, versions_annoncees)

# Le délai de Mire (30 s) face à un serveur muet, raccourci ici : l'essai contrôle l'abandon, pas la patience.
DELAI_ESSAI_S = 2

PUBLIEE = {"version": "1.4.0", "notes": "Chaînes thématiques.", "version_minimale": "1.2.0", "obligatoire": True}


# Ce qu'un proxy ou une box fait d'une réponse. « coupée » : la taille annoncée n'est pas atteinte.
REPONSES_DEFORMEES = {
    "coupée": b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\nConnection: close\r\n\r\n" + b"x" * 400,
    "aux morceaux invalides": b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n400\r\n" + b"x" * 100,
    "qui n'est pas du HTTP": b"Bienvenue sur votre box\r\n\r\n",
}
MESSAGE_COUPURE = "Le téléchargement n'a pas abouti. Vérifiez la connexion, puis réessayez."
ATTENTE_MAX_S = 10


class ReponseDeformee(socketserver.BaseRequestHandler):
    """Répond toujours par « octets », puis raccroche."""

    octets = b""

    def handle(self) -> None:
        self.request.recv(65536)
        self.request.sendall(self.octets)


def controler_reponses_deformees(application: QCoreApplication, verifier) -> None:
    """Mise à jour et annuaire des radios : une réponse déformée se dit, et ne laisse ni fil mort ni fichier."""
    serveur = socketserver.ThreadingTCPServer(("127.0.0.1", 0), ReponseDeformee)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    adresse = f"http://127.0.0.1:{serveur.server_address[1]}/"
    vraie_adresse, maj.adresse_installeur = maj.adresse_installeur, lambda _version: adresse
    radios.ADRESSE_ANNUAIRE = adresse

    def attendre(condition) -> None:
        fin = time.monotonic() + ATTENTE_MAX_S
        while not condition() and time.monotonic() < fin:
            application.processEvents()
            time.sleep(0.01)

    for nom, octets in REPONSES_DEFORMEES.items():
        ReponseDeformee.octets = octets
        with tempfile.TemporaryDirectory() as dossier:
            veille = Veille.__new__(Veille)
            # Construite sans son __init__, qui interrogerait le dépôt public : on ne pose que ce que l'installation lit.
            super(Veille, veille).__init__()
            veille._mise_a_jour, veille._essai_installable = {"version": "9.9.9", "sha256": "0" * 64}, True
            veille._etat_installation, veille._dossier_installeur = maj.ETAT_REPOS, Path(dossier)
            veille._avance.connect(veille._noter_avancement)
            veille._telecharge.connect(veille._finir_telechargement)
            veille.installer()
            attendre(lambda: veille.etatInstallation != maj.ETAT_TELECHARGEMENT)      # noqa: B023 (attendu dans ce tour)
            verifier(f"installeur, réponse {nom}", (veille.etatInstallation, veille.erreurInstallation), (maj.ETAT_ERREUR, MESSAGE_COUPURE))
            verifier(f"installeur, réponse {nom} : rien ne reste sur le disque", [p.name for p in Path(dossier).iterdir()], [])
        try:
            verifier(f"version.json, réponse {nom}", telecharger_json(adresse), None)
        except Exception as erreur:  # noqa: BLE001  (l'essai dit laquelle, et passe à la suite)
            verifier(f"version.json, réponse {nom}", repr(erreur), None)
        recus = []
        annuaire = radios.Radios(None)
        annuaire.resultats.connect(lambda _texte, stations, message: recus.append((stations, bool(message))))      # noqa: B023
        annuaire.chercher("jazz")
        attendre(lambda: recus)      # noqa: B023
        verifier(f"annuaire des radios, réponse {nom}", recus, [([], True)])
    maj.adresse_installeur = vraie_adresse
    serveur.shutdown()


def main() -> int:
    echecs = []

    def verifier(nom: str, obtenu, attendu) -> None:
        if obtenu != attendu:
            echecs.append(f"{nom} : obtenu {obtenu!r}, attendu {attendu!r}")

    verifier("1.10.0 > 1.9.0", comparer_versions("1.10.0", "1.9.0"), 1)
    verifier("1.2 = 1.2.0", comparer_versions("1.2", "1.2.0"), 0)
    verifier("0.4.0 < 0.4.1-beta", comparer_versions("0.4.0", "0.4.1-beta"), -1)

    verifier("à jour", etat_mise_a_jour("1.4.0", PUBLIEE), None)
    verifier("en avance (build local)", etat_mise_a_jour("1.5.0", PUBLIEE), None)
    verifier("retard simple : bandeau", etat_mise_a_jour("1.3.0", PUBLIEE)["obligatoire"], False)
    verifier("sous le seuil : obligatoire", etat_mise_a_jour("1.1.0", PUBLIEE)["obligatoire"], True)
    verifier("sous le seuil, non obligatoire", etat_mise_a_jour("1.1.0", {**PUBLIEE, "obligatoire": False})["obligatoire"], False)
    verifier("obligatoire sans seuil", etat_mise_a_jour("1.1.0", {"version": "1.4.0", "obligatoire": True})["obligatoire"], False)
    verifier("rien de lu", etat_mise_a_jour("1.1.0", None), None)

    # La phrase de l'annonce dans la langue de Mire ; sans traduction publiée, une phrase toute faite plutôt que du français.
    application = QCoreApplication.instance() or QCoreApplication(sys.argv)
    toute_faite = "A new version is available."
    bilingue = {**PUBLIEE, "notes_langues": {"en": "Themed channels."}}
    for code, infos, attendue in (("fr", bilingue, "Chaînes thématiques."), ("en", bilingue, "Themed channels."), ("en", PUBLIEE, toute_faite),
                                  ("en", {**PUBLIEE, "notes_langues": {"en": ""}}, toute_faite), ("en", {**PUBLIEE, "notes_langues": "abîmé"}, toute_faite),
                                  ("de", bilingue, "Eine neue Version ist verfügbar."), ("de", {**PUBLIEE, "notes_langues": {"de": "Neue Sender."}}, "Neue Sender."),
                                  ("es", bilingue, "Hay una nueva versión disponible.")):
        langue.charger(application, code)
        verifier(f"annonce en {code} de {infos.get('notes_langues')!r}", notes_dites(etat_mise_a_jour("1.3.0", infos)), attendue)
    langue.charger(application, "fr")

    verifier("bloqué", etat_blocage({"bloque": True}), True)
    verifier("débloqué", etat_blocage({"bloque": False}), False)
    verifier("texte au lieu d'un booléen", etat_blocage({"bloque": "oui"}), None)
    verifier("champ absent", etat_blocage({}), None)
    verifier("rien de lu", etat_blocage(None), None)

    # Lecture réelle : un serveur local sert les deux fichiers, comme le fera le dépôt public.
    with tempfile.TemporaryDirectory() as dossier:
        (Path(dossier) / "version.json").write_text(json.dumps(PUBLIEE), encoding="utf-8")
        (Path(dossier) / "etat.json").write_text('{"bloque": true}', encoding="utf-8")
        (Path(dossier) / "abime.json").write_text("{pas du json", encoding="utf-8")
        gestionnaire = functools.partial(http.server.SimpleHTTPRequestHandler, directory=dossier)
        gestionnaire.log_message = lambda *arguments: None      # pas de journal des requêtes dans la sortie de l'essai
        serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), gestionnaire)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        adresse = f"http://127.0.0.1:{serveur.server_address[1]}"
        verifier("version.json lu", telecharger_json(adresse + "/version.json"), PUBLIEE)
        verifier("etat.json lu", etat_blocage(telecharger_json(adresse + "/etat.json")), True)
        verifier("fichier absent", telecharger_json(adresse + "/absent.json"), None)
        verifier("fichier abîmé", telecharger_json(adresse + "/abime.json"), None)
        (Path(dossier) / "demesure.json").write_text(json.dumps(PUBLIEE) + " " * maj.JSON_MAX_OCTETS, encoding="utf-8")
        verifier("fichier démesuré", telecharger_json(adresse + "/demesure.json"), None)
        # Installation en un clic : l'installeur n'est rendu que si son empreinte est celle qui a été publiée.
        contenu = bytes(range(256)) * 4096          # un mégaoctet : plusieurs blocs de lecture
        (Path(dossier) / "Setup.exe").write_bytes(contenu)
        bonne = hashlib.sha256(contenu).hexdigest()
        cible = Path(dossier) / "recu" / "Setup.exe"
        parts = []
        recu = telecharger_installeur(adresse + "/Setup.exe", bonne, cible, parts.append)
        verifier("installeur reçu entier", recu.read_bytes() == contenu, True)
        verifier("avancement jusqu'au bout", (parts[-1], parts == sorted(parts), len(parts) > 1), (1.0, True, True))
        cible.unlink()
        for nom, source, empreinte in (("empreinte fausse", "/Setup.exe", "0" * 64), ("installeur absent", "/absent.exe", bonne)):
            try:
                telecharger_installeur(adresse + source, empreinte, cible)
                verifier(nom, "accepté", "refusé")
            except ErreurInstallation:
                pass
            verifier(nom + " : rien ne reste sur le disque", sorted(p.name for p in cible.parent.iterdir()), [])
        serveur.shutdown()
        verifier("serveur arrêté", telecharger_json(adresse + "/version.json", delai=DELAI_ESSAI_S), None)
        maj.DELAI_TELECHARGEMENT_S = DELAI_ESSAI_S
        try:
            telecharger_installeur(adresse + "/Setup.exe", bonne, cible)
            verifier("installeur, serveur arrêté", "accepté", "refusé")
        except ErreurInstallation:
            pass

    controler_reponses_deformees(application, verifier)

    bonne_publiee = "ab" * 32
    verifier("empreinte publiée gardée", etat_mise_a_jour("1.3.0", {**PUBLIEE, "sha256": bonne_publiee.upper()})["sha256"], bonne_publiee)
    verifier("empreinte mal formée écartée", etat_mise_a_jour("1.3.0", {**PUBLIEE, "sha256": "abc"})["sha256"], "")
    verifier("pas d'empreinte", etat_mise_a_jour("1.3.0", PUBLIEE)["sha256"], "")
    verifier("adresse de l'installeur", adresse_installeur("1.4.0"), "https://github.com/caine777-data/mire-releases/releases/download/v1.4.0/Mire-Windows-Setup.exe")
    verifier("numéro piégé : pas d'adresse", adresse_installeur("1.4.0/../../autre"), "")

    # Linux ne reçoit plus l'annonce des versions (aucun fichier publié pour lui) ; le blocage y vaut toujours.
    verifier("Windows : versions annoncées", versions_annoncees("win32"), True)
    verifier("Mac : versions annoncées", versions_annoncees("darwin"), True)
    verifier("Linux : versions non annoncées", versions_annoncees("linux"), False)
    with tempfile.TemporaryDirectory() as dossier:
        veille = Veille.__new__(Veille)
        # Construite sans son __init__ : il interrogerait le dépôt public. On ne pose que ce que _appliquer lit.
        super(Veille, veille).__init__()
        veille._version, veille._fichier, veille._bloquee, veille._mise_a_jour = "1.1.0", Path(dossier) / "etat.json", False, {}
        veille._annonce = False
        veille._appliquer(PUBLIEE, {"bloque": True})
        verifier("Linux : rien d'annoncé, même une version obligatoire", veille.miseAJour, {})
        verifier("Linux : le blocage vaut quand même", veille.bloquee, True)
        veille._annonce = True
        veille._appliquer(PUBLIEE, {"bloque": False})
        verifier("Windows : la version est annoncée", veille.miseAJour.get("version"), "1.4.0")

    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Mise à jour et blocage : tout est conforme." if not echecs else f"Mise à jour et blocage : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
