"""
Essais de la télécommande sur téléphone : le vrai serveur, interrogé comme le ferait un téléphone.

Lancement : python test_telecommande.py   (code de sortie 1 si un contrôle échoue)
Le serveur écoute sur l'adresse du poste sur le réseau local : sans réseau, l'essai s'arrête en le disant.
"""

import json
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import telecommande as module_telecommande  # noqa: E402
from mire.telecommande import (  # noqa: E402
    DELAI_SOCKET_S,
    ESSAIS_MAX,
    TAILLE_MAX_REQUETE,
    VERROU_PREMIER_DELAI_S,
    Telecommande,
    _Requete,
    _Serveur,
    regle_de_contenu,
)

DOSSIER_APPLI = Path(__file__).parent.parent / "appli" / "mire"
RESULTATS: list[bool] = []


def controler(libelle: str, obtenu, attendu) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    if not reussi:
        print(f"ÉCHEC  {libelle}\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}")


class ReglagesFactices:
    """Le seul réglage que lit la télécommande."""

    def __init__(self) -> None:
        self.valeurs = {"telecommande": "oui"}

    def valeur(self, cle: str):
        return self.valeurs[cle]

    def regler(self, cle: str, valeur) -> None:
        self.valeurs[cle] = valeur


# Statut rendu par demander() quand le serveur a coupé la connexion sans que la réponse soit lue.
CONNEXION_COUPEE = 0
ARRET_MAX_S = 0.1


def demander(adresse: str, chemin: str, corps: dict | bytes | None = None, jeton: str = "", origine: str = "") -> tuple[int, bytes]:
    """Une requête comme en fait la page : rend (statut, corps)."""
    donnees = corps if isinstance(corps, bytes) else json.dumps(corps).encode() if corps is not None else None
    requete = urllib.request.Request(adresse + chemin, data=donnees, method="POST" if donnees is not None else "GET")
    if jeton:
        requete.add_header("Authorization", "Bearer " + jeton)
    if origine:
        requete.add_header("Origin", origine)
    try:
        with urllib.request.urlopen(requete, timeout=5) as reponse:
            return reponse.status, reponse.read()
    except urllib.error.HTTPError as erreur:
        return erreur.code, erreur.read()
    except ConnectionError:
        # Le serveur refuse un corps trop gros sans le lire, puis ferme : selon l'instant, le client lit le 400
        # ou voit la connexion tomber pendant qu'il envoie encore. Les deux sont un refus.
        return CONNEXION_COUPEE, b""


def entetes(adresse: str, chemin: str) -> dict:
    """Les en-têtes d'une réponse, quel que soit son statut."""
    try:
        with urllib.request.urlopen(adresse + chemin, timeout=5) as reponse:
            return reponse.headers
    except urllib.error.HTTPError as erreur:
        return erreur.headers


def essayer_le_plafond() -> None:
    """Au-delà du plafond de connexions : refus immédiat ; une place rendue resert aussitôt."""
    class _PetitServeur(_Serveur):
        connexions_max = 2

    serveur = _PetitServeur(("127.0.0.1", 0), _Requete)
    serveur.telecommande = type("Accueillante", (), {"hote_permis": lambda _soi, _entete: True})()
    serveur.dossier = DOSSIER_APPLI
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    adresse = f"http://127.0.0.1:{serveur.server_port}"
    # Deux clients qui ouvrent une connexion et se taisent : ils tiennent les deux places.
    muets = [socket.create_connection(serveur.server_address) for _ in range(2)]
    time.sleep(0.3)
    controler("serveur complet : refus tout de suite", demander(adresse, "/")[0] in (503, CONNEXION_COUPEE), True)
    for muet in muets:
        muet.close()
    time.sleep(0.3)
    controler("les places rendues resservent, plusieurs fois", [demander(adresse, "/")[0] for _ in range(5)], [200] * 5)
    serveur.shutdown()
    serveur.server_close()


def essayer_les_hotes(dossier: Path) -> None:
    """En mode serveur : toute adresse en chiffres, IPv6 comprise, avec ou sans port ; jamais un nom."""
    reglages = ReglagesFactices()
    reglages.valeurs["telecommande"] = "non"
    serveur = Telecommande(dossier, DOSSIER_APPLI, reglages, hote="0.0.0.0")
    permis = ("192.168.1.5", "192.168.1.5:8765", "[2001:db8::1]", "[2001:db8::1]:8765", "[::1]:8765", "localhost", "localhost:8765")
    refuses = ("", "attaquant.example", "attaquant.example:8765", "[attaquant.example]", "[::1].attaquant.example", "[::1", "192.168.1.5:80:80", "192.168.1.5:abc")
    controler("adresses acceptées en mode serveur", [h for h in permis if not serveur.hote_permis(h)], [])
    controler("noms et écritures bancales refusés", [h for h in refuses if serveur.hote_permis(h)], [])


def essayer_l_adresse(dossier: Path) -> None:
    """Mire ouverte avant le Wi-Fi, poste qui change d'adresse, réseau privé allumé par-dessus : l'adresse montrée suit, le jeton reste."""
    vraies = module_telecommande.adresse_locale, module_telecommande.adresse_du_poste
    controler("une adresse du poste est reconnue, une autre non", [vraies[1](a) for a in ("127.0.0.1", "192.0.2.1")], [True, False])
    trouvee, encore_au_poste = [""], [True]
    module_telecommande.adresse_locale = lambda: trouvee[0]
    module_telecommande.adresse_du_poste = lambda _adresse: encore_au_poste[0]
    telecommande = Telecommande(dossier, DOSSIER_APPLI, ReglagesFactices())
    annonces: list[str] = []
    telecommande.change.connect(lambda: annonces.append(telecommande.adresse))
    try:
        controler("sans réseau au lancement : inactive", (telecommande.actif, telecommande.erreur != ""), (False, True))
        telecommande.verifierAdresse()
        controler("toujours sans réseau : rien n'est annoncé", annonces, [])
        trouvee[0] = "127.0.0.1"
        telecommande.verifierAdresse()
        premiere = telecommande.adresse
        controler("le réseau arrive : active, sans rien toucher", (telecommande.actif, telecommande.erreur, premiere.startswith("http://127.0.0.1:"), len(annonces)), (True, "", True, 1))
        jeton = json.loads(demander(premiere, "/api/relier", {"code": telecommande.code})[1])["jeton"]
        serveur, code = telecommande._serveur, telecommande.code
        annonces.clear()
        for quoi, adresse in (("la même adresse", "127.0.0.1"), ("un réseau privé passé devant, l'ancienne adresse toujours bonne", "127.0.0.2"), ("réseau coupé un instant", "")):
            trouvee[0] = adresse
            telecommande.verifierAdresse()
            controler(f"{quoi} : le téléphone relié n'est pas dérangé", (telecommande._serveur is serveur, telecommande.adresse, telecommande.code, annonces), (True, premiere, code, []))
        trouvee[0], encore_au_poste[0] = "127.0.0.2", False
        telecommande.verifierAdresse()
        nouvelle = telecommande.adresse
        controler("le poste a changé d'adresse : elle est annoncée", (nouvelle.startswith("http://127.0.0.2:"), annonces), (True, [nouvelle]))
        controler("le téléphone relié garde son jeton à la nouvelle adresse", demander(nouvelle, "/api/etat", jeton=jeton)[0], 200)
        telecommande.activer(False)
        trouvee[0] = "127.0.0.1"
        telecommande.verifierAdresse()
        controler("éteinte par l'utilisateur, elle le reste", telecommande.actif, False)
    finally:
        telecommande.fermer()
        module_telecommande.adresse_locale, module_telecommande.adresse_du_poste = vraies


def essayer_l_arret(dossier: Path) -> None:
    """Couper la télécommande se fait sur le fil d'interface : le meilleur de trois arrêts, la machine peut être chargée."""
    telecommande = Telecommande(dossier, DOSSIER_APPLI, ReglagesFactices())
    durees = []
    for _ in range(3):
        telecommande.activer(True)
        time.sleep(0.05)            # le serveur s'est mis à attendre
        debut = time.perf_counter()
        telecommande.activer(False)
        durees.append(time.perf_counter() - debut)
    controler(f"l'arrêt ne fige pas l'interface ({min(durees) * 1000:.0f} ms)", min(durees) < ARRET_MAX_S, True)


def main() -> int:
    appli = QCoreApplication(sys.argv)
    with tempfile.TemporaryDirectory() as dossier:
        telecommande = Telecommande(Path(dossier), DOSSIER_APPLI, ReglagesFactices())
        if not telecommande.actif:
            print("Pas de réseau local sur ce poste : essai impossible. " + telecommande.erreur)
            return 1
        adresse = telecommande.adresse
        recues: list[str] = []
        telecommande.commande.connect(lambda action, valeur: recues.append(action + (":" + valeur if valeur else "")))
        telecommande.fournisseurs = {"recherche": lambda texte: {"resultats": [texte.upper()]}}

        statut, page = demander(adresse, "/")
        controler("la page est servie", (statut, b"<!doctype html" in page[:200].lower()), (200, True))
        controler("une police est servie", demander(adresse, "/polices/Unbounded.ttf")[0], 200)
        controler("aucun autre fichier n'est servi", [demander(adresse, c)[0] for c in ("/polices/../telecommande.py", "/polices/autre.ttf", "/telecommande.py", "/api/inconnu")],
                  [404, 404, 404, 404])
        controler("état refusé sans jeton", demander(adresse, "/api/etat")[0], 401)
        controler("commande refusée sans jeton", demander(adresse, "/api/commande", {"action": "haut"})[0], 401)
        controler("commande refusée avec un faux jeton", demander(adresse, "/api/commande", {"action": "haut"}, "faux")[0], 401)
        controler("la socket a un délai de lecture", _Requete.timeout, DELAI_SOCKET_S)
        controler("toute réponse refuse d'être encadrée et n'accepte rien d'ailleurs",
                  [(e["X-Frame-Options"], "frame-ancestors 'none'" in e["Content-Security-Policy"]) for e in map(lambda c: entetes(adresse, c), ("/", "/api/etat", "/inconnu"))],
                  [("DENY", True)] * 3)
        regle = entetes(adresse, "/")["Content-Security-Policy"]
        script = regle.split("script-src", 1)[1].split(";")[0]
        controler("seul le script de la page est autorisé, par son empreinte", ("sha256-" in script, "unsafe-inline" in script), (True, False))
        controler("l'empreinte ne dépend pas des fins de ligne du fichier",
                  regle_de_contenu(b"<script>\r\na()\r\n</script>"), regle_de_contenu(b"<script>\na()\n</script>"))
        telecommande._appareils = ["empreinte"]
        telecommande._ecrire_appareils()
        controler("appareils écrits d'un bloc, sans fichier provisoire oublié",
                  (json.loads((Path(dossier) / "telecommande.json").read_text(encoding="utf-8")), (Path(dossier) / "telecommande.tmp").exists()),
                  ({"appareils": ["empreinte"]}, False))
        telecommande._appareils = []

        code = telecommande.code
        faux = "000000" if code != "000000" else "111111"
        controler("code faux refusé", demander(adresse, "/api/relier", {"code": faux})[0], 403)
        controler("le code ne change pas pour une erreur", telecommande.code, code)
        statuts = [demander(adresse, "/api/relier", {"code": faux})[0] for _ in range(ESSAIS_MAX - 1)]
        controler("au dernier essai permis, trop d'essais", statuts, [403] * (ESSAIS_MAX - 2) + [429])
        controler("le code a changé après trop d'essais", telecommande.code != code, True)
        # Après la salve, l'appairage est fermé à tous : même le bon code est refusé, le temps du délai.
        controler("appairage fermé après la salve, bon code compris", demander(adresse, "/api/relier", {"code": telecommande.code})[0], 429)
        instant = [telecommande.horloge()]
        telecommande.horloge = lambda: instant[0]
        instant[0] += VERROU_PREMIER_DELAI_S + 1
        controler("l'ancien code ne vaut plus rien", demander(adresse, "/api/relier", {"code": code})[0], 403)
        # Deuxième salve : le délai a doublé.
        statuts = [demander(adresse, "/api/relier", {"code": faux})[0] for _ in range(ESSAIS_MAX - 1)]
        controler("deuxième salve", statuts[-1], 429)
        instant[0] += VERROU_PREMIER_DELAI_S + 1
        controler("le délai a doublé : toujours fermé", demander(adresse, "/api/relier", {"code": telecommande.code})[0], 429)
        instant[0] += VERROU_PREMIER_DELAI_S
        # Une requête qui vise un autre nom que le nôtre (page web piégée) est refusée avant tout.
        intruse = urllib.request.Request(adresse + "/", headers={"Host": "attaquant.example:8765"})
        try:
            statut_intrus = urllib.request.urlopen(intruse, timeout=5).status
        except urllib.error.HTTPError as erreur:
            statut_intrus = erreur.code
        controler("un autre nom d'hôte est refusé", statut_intrus, 421)

        # Un site ouvert sur un poste du réseau ne lit pas la réponse, mais il pouvait user les essais et fermer l'appairage à tous.
        controler("code venu d'un autre site : refusé", [demander(adresse, "/api/relier", {"code": faux}, origine=o)[0] for o in ("http://attaquant.example", "null") for _ in range(ESSAIS_MAX)],
                  [403] * 2 * ESSAIS_MAX)
        controler("et sans user les essais", telecommande._essais, 0)
        for essai, bancal in enumerate(("é123", "", "٠١٢٣٤٥"), 1):
            controler(f"code qui n'est pas six chiffres ({bancal!r}) : refusé, et compté", (demander(adresse, "/api/relier", {"code": bancal})[0], telecommande._essais), (403, essai))

        code = telecommande.code
        statut, corps = demander(adresse, "/api/relier", {"code": code}, origine=adresse)
        jeton = json.loads(corps).get("jeton", "") if statut == 200 else ""
        controler("le bon code relie le téléphone", (statut, len(jeton) > 20), (200, True))
        controler("le code ne sert qu'une fois", (telecommande.code != code, demander(adresse, "/api/relier", {"code": code})[0]), (True, 403))
        controler("un appareil est compté", telecommande.appareils, 1)
        controler("le jeton n'est pas écrit en clair", jeton in (Path(dossier) / "telecommande.json").read_text(encoding="utf-8"), False)

        telecommande.publier({"titre": "Le Titre", "enLecture": True, "position": 12.5, "intrus": "x"})
        statut, corps = demander(adresse, "/api/etat", jeton=jeton)
        etat = json.loads(corps)
        controler("l'état publié est rendu, sans clé inconnue", (statut, etat["titre"], etat["enLecture"], etat["position"], "intrus" in etat), (200, "Le Titre", True, 12.5, False))

        controler("commandes acceptées", [demander(adresse, "/api/commande", {"action": a}, jeton)[0] for a in ("haut", "lecture", "son_plus")], [204, 204, 204])
        controler("commande avec valeur acceptée", demander(adresse, "/api/commande", {"action": "chaine", "valeur": "3"}, jeton)[0], 204)
        controler("aller à un instant : des secondes, et rien d'autre",
                  [demander(adresse, "/api/commande", {"action": "aller_a", "valeur": v}, jeton)[0] for v in ("4575", "12.5", "", "-3", "nan", "1e999", "12; stop", "9999999")],
                  [204, 204] + [400] * 6)
        controler("aller à un instant : refusé sans jeton", demander(adresse, "/api/commande", {"action": "aller_a", "valeur": "10"})[0], 401)
        controler("valeur démesurée refusée", demander(adresse, "/api/commande", {"action": "lire", "valeur": "x" * 700}, jeton)[0], 400)
        controler("liste refusée sans jeton", demander(adresse, "/api/liste", {"quoi": "recherche", "texte": "a"})[0], 401)
        controler("actions de la file et de la soirée acceptées",
                  [demander(adresse, "/api/commande", c, jeton)[0] for c in ({"action": "soiree"}, {"action": "suite", "valeur": "x"}, {"action": "suite_retirer", "valeur": "0"})],
                  [204, 204, 204])
        controler("liste inconnue refusée", demander(adresse, "/api/liste", {"quoi": "fichiers"}, jeton)[0], 400)
        controler("action inconnue refusée", demander(adresse, "/api/commande", {"action": "formater"}, jeton)[0], 400)
        controler("corps illisible refusé", demander(adresse, "/api/commande", b"pas du json", jeton)[0], 400)
        controler("corps trop gros refusé", demander(adresse, "/api/commande", b"{" + b" " * TAILLE_MAX_REQUETE + b"}", jeton)[0] in (400, CONNEXION_COUPEE), True)
        # Les commandes traversent du fil du serveur au fil d'interface : on laisse la boucle les livrer.
        limite = time.monotonic() + 2
        while len(recues) < 9 and time.monotonic() < limite:
            appli.processEvents()
        controler("les commandes arrivent à l'interface, dans l'ordre", recues, ["haut", "lecture", "son_plus", "chaine:3", "aller_a:4575", "aller_a:12.5", "soiree", "suite:x", "suite_retirer:0"])
        telecommande.publier({"soiree": True, "aSuivre": 2})
        etat = json.loads(demander(adresse, "/api/etat", jeton=jeton)[1])
        controler("la soirée et la file sont dans l'état", (etat["soiree"], etat["aSuivre"]), (True, 2))
        telecommande.publierSuite(["a", "b"])
        controler("la file publiée est gardée", telecommande.suite(), ["a", "b"])
        # Une liste est dressée par le fil d'interface pendant que le fil du serveur attend : la requête part d'un autre fil.
        reponses: list = []
        fil = threading.Thread(target=lambda: reponses.append(demander(adresse, "/api/liste", {"quoi": "recherche", "texte": "brume"}, jeton)))
        fil.start()
        while fil.is_alive():
            appli.processEvents()
        controler("une liste demandée est rendue", (reponses[0][0], json.loads(reponses[0][1])), (200, {"resultats": ["BRUME"]}))

        essayer_les_hotes(Path(dossier))
        essayer_le_plafond()
        essayer_l_arret(Path(dossier))
        with tempfile.TemporaryDirectory() as autre_dossier:
            essayer_l_adresse(Path(autre_dossier))
        telecommande.oublierAppareils()
        controler("un téléphone oublié n'est plus reconnu", demander(adresse, "/api/etat", jeton=jeton)[0], 401)
        telecommande.activer(False)
        controler("éteinte, la télécommande ne répond plus", telecommande.actif, False)
        try:
            demander(adresse, "/")
            joignable = True
        except OSError:
            joignable = False
        controler("le port est rendu", joignable, False)
        telecommande.fermer()

    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
