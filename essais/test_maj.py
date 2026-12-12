"""
Essai de la mise à jour et du blocage : comparaison des versions, décisions tirées
des fichiers publiés, lecture réelle par HTTP sur un petit serveur local.

Lancement : python test_maj.py   (code de sortie 1 si un contrôle échoue)
"""

import functools
import http.server
import json
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))

from mire.maj import comparer_versions, etat_blocage, etat_mise_a_jour, telecharger_json  # noqa: E402

PUBLIEE = {"version": "1.4.0", "notes": "Chaînes thématiques.", "version_minimale": "1.2.0", "obligatoire": True}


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
        serveur.shutdown()
        verifier("serveur arrêté", telecharger_json(adresse + "/version.json", delai=2), None)

    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Mise à jour et blocage : tout est conforme." if not echecs else f"Mise à jour et blocage : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
