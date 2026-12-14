"""
Essais du partage de la bibliothèque : les listes (partage.py) et le vrai serveur, interrogé comme le ferait la page.

Lancement : python test_partage.py   (code de sortie 1 si un contrôle échoue)
Le serveur écoute sur l'adresse du poste sur le réseau local : sans réseau, l'essai s'arrête en le disant.
libmpv doit être dans le PATH (la bibliothèque la charge à l'import).
"""

import json
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import partage  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.telecommande import NOM_TEMOIN, Telecommande  # noqa: E402

DOSSIER_APPLI = Path(__file__).parent.parent / "appli" / "mire"
RESULTATS: list[bool] = []
CONTENU_FILM = bytes(range(256)) * 40       # 10 240 octets reconnaissables : on vérifie les parties servies octet pour octet


def controler(libelle: str, obtenu, attendu) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    if not reussi:
        print(f"ÉCHEC  {libelle}\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}")


class ReglagesFactices:
    """Les deux réglages lus ici ; « partage » se bascule pendant l'essai."""

    def __init__(self) -> None:
        self.valeurs = {"telecommande": "oui", "partage": "oui"}

    def valeur(self, cle: str):
        return self.valeurs[cle]

    def regler(self, cle: str, valeur) -> None:
        self.valeurs[cle] = valeur


def requete(adresse: str, chemin: str, corps: dict | None = None, entetes: dict | None = None) -> tuple[int, dict, bytes]:
    """Une requête comme en fait la page : rend (statut, en-têtes, corps)."""
    donnees = json.dumps(corps).encode() if corps is not None else None
    demande = urllib.request.Request(adresse + chemin, data=donnees, method="POST" if donnees is not None else "GET", headers=entetes or {})
    try:
        with urllib.request.urlopen(demande, timeout=5) as reponse:
            return reponse.status, dict(reponse.headers), reponse.read()
    except urllib.error.HTTPError as erreur:
        return erreur.code, dict(erreur.headers), erreur.read()


def remplir(bibliotheque: Bibliotheque, dossier: Path) -> dict[str, str]:
    """Une petite bibliothèque : deux films (un vrai fichier), une série, deux morceaux, une radio, un film disparu."""
    film = dossier / "Le Film.mp4"
    film.write_bytes(CONTENU_FILM)
    image = dossier / "image.jpg"
    image.write_bytes(b"\xff\xd8image")
    lignes = [
        # chemin, titre, sous_titre, rayon, genre, duree, position, vu, vignette, annee, serie, saison, episode, absent_depuis
        (str(film), "Le Film", "Dossier", "Films", "video", 6000, 1500, 0, str(image), 1954, "", 0, 0, 0),
        (str(dossier / "Autre.mkv"), "Autre film", "Dossier", "Films", "video", 5400, 0, 1, "", 2001, "", 0, 0, 0),
        (str(dossier / "Parti.mkv"), "Film parti", "Dossier", "Films", "video", 5400, 0, 0, "", 1999, "", 0, 0, 1.0),
        (str(dossier / "s01e02.mkv"), "Épisode 2", "Saison 1", "Séries", "video", 1500, 0, 0, "", 0, "La Série", 1, 2, 0),
        (str(dossier / "s01e01.mkv"), "Épisode 1", "Saison 1", "Séries", "video", 1500, 0, 0, "", 0, "La Série", 1, 1, 0),
        (str(dossier / "b.mp3"), "Morceau B", "Artiste · Album", "Musique", "audio", 200, 0, 0, "", 1970, "", 0, 0, 0),
        ("https://exemple.invalid/flux", "Radio", "Radio", "Musique", "radio", 0, 0, 0, "", 0, "", 0, 0, 0),
    ]
    bibliotheque.base.executemany(
        "INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, position, vu, vignette, annee, serie, saison, episode, absent_depuis, ajoute) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)", lignes)
    bibliotheque.base.commit()
    return {"film": str(film), "parti": str(dossier / "Parti.mkv")}


def controler_listes(bibliotheque: Bibliotheque, chemins: dict[str, str]) -> None:
    base = bibliotheque.base
    controler("rayons non vides, dans l'ordre du rail, sans le film disparu ni la radio",
              [(r["nom"], r["nombre"]) for r in partage.rayons(base)], [("Films", 2), ("Séries", 2), ("Musique", 1)])
    films = partage.titres_du_rayon(base, "Films")
    controler("films par ordre alphabétique", [f["titre"] for f in films], ["Autre film", "Le Film"])
    le_film = films[1]
    controler("une ligne : clé, précision, image, avancement", (le_film["cle"], le_film["precision"], le_film["image"], le_film["part"], le_film["vu"]),
              (partage.cle_de(chemins["film"]), "1954 · Dossier · 1 h 40", True, 25, False))
    controler("la radio ne sort pas du rayon Musique", [m["titre"] for m in partage.titres_du_rayon(base, "Musique")], ["Morceau B"])
    controler("les séries, avec leur nombre d'épisodes", [(s["nom"], s["nombre"]) for s in partage.series(base)], [("La Série", 2)])
    controler("les épisodes dans l'ordre", [(e["titre"], e["precision"]) for e in partage.episodes(base, "La Série")],
              [("Épisode 1", "Saison 1 · épisode 1 · 25 min"), ("Épisode 2", "Saison 1 · épisode 2 · 25 min")])


def controler_partage(bibliotheque: Bibliotheque, chemins: dict[str, str]) -> None:
    notees: list[tuple] = []
    ouvert = {"oui": True}
    service = partage.Partage(bibliotheque.base, lambda *position: notees.append(position), lambda: ouvert["oui"])
    cle = partage.cle_de(chemins["film"])
    controler("une clé connue rend son chemin", service.chemin_de(cle), chemins["film"])
    controler("clé inconnue, clé d'un film disparu, clé mal formée : rien",
              [service.chemin_de("0" * 40), service.chemin_de(partage.cle_de(chemins["parti"])), service.chemin_de("../" + cle)], ["", "", ""])
    # Une clé inconnue répétée ne relit pas la bibliothèque à chaque fois ; un titre ajouté reste trouvé après le délai.
    maintenant = [1000.0]
    service.horloge = lambda: maintenant[0]
    service.oublier()
    nouveau = str(Path(chemins["film"]).parent / "Nouveau.mkv")
    service.chemin_de(cle)      # relevé fait
    bibliotheque.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute) VALUES (?, 'Nouveau', '', 'Films', 'video', 0)", (nouveau,))
    controler("relevé non refait à chaque clé inconnue", service.chemin_de(partage.cle_de(nouveau)), "")
    maintenant[0] += partage.RELEVE_DELAI_MIN_S
    controler("relevé refait après le délai : le nouveau titre est trouvé", service.chemin_de(partage.cle_de(nouveau)), nouveau)
    service.oublier()
    controler("après oublier(), la relecture est immédiate", service.chemin_de(cle), chemins["film"])
    bibliotheque.base.execute("DELETE FROM medias WHERE chemin = ?", (nouveau,))
    service.oublier()
    fiche = service.titre(cle)
    controler("la fiche porte l'année, la durée et la reprise", (fiche["annee"], fiche["duree"], fiche["reprise"]), (1954, 6000, 1500))
    controler("position notée", (service.noter(f"{cle}|120.5|6000"), notees), (True, [(chemins["film"], 120.5, 6000.0)]))
    controler("positions mal formées refusées",
              [service.noter(t) for t in ("", f"{cle}|x|6000", f"{cle}|7000|6000", f"{cle}|-1|6000", f"{cle}|nan|6000", f"{'0' * 40}|1|2", f"{cle}|1|inf")], [False] * 7)
    fournisseurs = service.fournisseurs()
    controler("partage ouvert : le fichier est rendu au serveur", fournisseurs["fichier"](cle), {"chemin": chemins["film"]})
    ouvert["oui"] = False
    controler("partage éteint : rien ne sort, la liste des rayons dit pourquoi",
              [fournisseurs["fichier"](cle), fournisseurs["rayon"]("Films"), fournisseurs["titre"](cle), fournisseurs["rayons"]("")],
              [{}, {}, {}, {"rayons": [], "ferme": True}])


def controler_serveur(appli: QCoreApplication, bibliotheque: Bibliotheque, chemins: dict[str, str], dossier: Path) -> bool:
    reglages = ReglagesFactices()
    telecommande = Telecommande(dossier, DOSSIER_APPLI, reglages)
    if not telecommande.actif:
        print("Pas de réseau local sur ce poste : essai du serveur impossible. " + telecommande.erreur)
        return False
    notees: list[tuple] = []
    service = partage.Partage(bibliotheque.base, lambda *position: notees.append(position), lambda: reglages.valeur("partage") == "oui")
    telecommande.fournisseurs = service.fournisseurs()
    adresse = telecommande.adresse

    def demander(*arguments, **nommes) -> tuple[int, dict, bytes]:
        # Les listes et les fichiers sont cherchés par le fil d'interface pendant que le serveur attend : la requête part d'un autre fil.
        reponses: list = []
        fil = threading.Thread(target=lambda: reponses.append(requete(adresse, *arguments, **nommes)))
        fil.start()
        while fil.is_alive():
            appli.processEvents()
        return reponses[0]

    jeton = json.loads(demander("/api/relier", {"code": telecommande.code})[2])["jeton"]
    porteur = {"Authorization": "Bearer " + jeton}
    cle = partage.cle_de(chemins["film"])

    controler("fichier refusé sans témoin", demander("/media/" + cle)[0], 401)
    controler("fichier refusé avec un faux témoin", demander("/media/" + cle, entetes={"Cookie": f"{NOM_TEMOIN}=faux"})[0], 401)
    controler("témoin refusé sans jeton", demander("/api/temoin", {})[0], 401)
    statut, entetes, _ = demander("/api/temoin", {}, porteur)
    pose = entetes.get("Set-Cookie", "")
    controler("le jeton s'échange contre un témoin fermé aux scripts et aux autres sites",
              (statut, pose.startswith(NOM_TEMOIN + "=" + jeton), "HttpOnly" in pose, "SameSite=Strict" in pose), (204, True, True, True))
    temoin = {"Cookie": f"{NOM_TEMOIN}={jeton}"}

    statut, entetes, corps = demander("/media/" + cle, entetes=temoin)
    controler("le fichier entier est servi", (statut, corps == CONTENU_FILM, entetes.get("Accept-Ranges"), entetes.get("Content-Type")), (200, True, "bytes", "video/mp4"))
    statut, entetes, corps = demander("/media/" + cle, entetes={**temoin, "Range": "bytes=1000-1999"})
    controler("une partie du fichier", (statut, corps == CONTENU_FILM[1000:2000], entetes.get("Content-Range")), (206, True, "bytes 1000-1999/10240"))
    statut, entetes, corps = demander("/media/" + cle, entetes={**temoin, "Range": "bytes=10000-"})
    controler("de tel octet jusqu'à la fin", (statut, corps == CONTENU_FILM[10000:], entetes.get("Content-Range")), (206, True, "bytes 10000-10239/10240"))
    statut, _, corps = demander("/media/" + cle, entetes={**temoin, "Range": "bytes=-240"})
    controler("les derniers octets", (statut, corps == CONTENU_FILM[-240:]), (206, True))
    controler("partie hors du fichier refusée", demander("/media/" + cle, entetes={**temoin, "Range": "bytes=20000-"})[0], 416)
    # Un Range illisible ou insatisfiable (dont « bytes=-0 ») donne 416 et la taille du fichier, jamais un 206 avec tout le fichier.
    for illisible in ("bytes=-0", "bytes=-", "bytes=abc", "octets=0-10", "bytes=5-2"):
        statut, entetes, _ = demander("/media/" + cle, entetes={**temoin, "Range": illisible})
        controler(f"Range {illisible!r} refusé", (statut, entetes.get("Content-Range")), (416, "bytes */10240"))
    controler("clé inconnue, chemin déguisé en clé : introuvables",
              [demander(c, entetes=temoin)[0] for c in ("/media/" + "0" * 40, "/media/..%2F..%2Fmire.sqlite", "/media/", "/vignette/" + "0" * 40)], [404, 404, 404, 404])
    statut, entetes, corps = demander("/vignette/" + cle, entetes=temoin)
    controler("l'image du titre est servie", (statut, corps, entetes.get("Content-Type")), (200, b"\xff\xd8image", "image/jpeg"))
    controler("un titre sans image : introuvable", demander("/vignette/" + partage.cle_de(str(dossier / "Autre.mkv")), entetes=temoin)[0], 404)

    statut, _, corps = demander("/api/liste", {"quoi": "rayons"}, porteur)
    controler("la liste des rayons", (statut, [r["nom"] for r in json.loads(corps)["rayons"]]), (200, ["Films", "Séries", "Musique"]))
    controler("le rayon Séries rend des séries", list(json.loads(demander("/api/liste", {"quoi": "rayon", "texte": "Séries"}, porteur)[2])), ["series"])
    controler("la fiche d'un titre", json.loads(demander("/api/liste", {"quoi": "titre", "texte": cle}, porteur)[2])["titre"]["titre"], "Le Film")
    controler("la position envoyée par la page est notée",
              (json.loads(demander("/api/liste", {"quoi": "position", "texte": f"{cle}|300|6000"}, porteur)[2]), notees), ({"notee": True}, [(chemins["film"], 300.0, 6000.0)]))
    controler("le chemin d'un fichier ne se demande pas par l'API", [demander("/api/liste", {"quoi": q, "texte": cle}, porteur)[0] for q in ("fichier", "image")], [400, 400])

    reglages.regler("partage", "non")
    controler("partage éteint : plus de fichier, plus d'image", [demander("/media/" + cle, entetes=temoin)[0], demander("/vignette/" + cle, entetes=temoin)[0]], [404, 404])
    controler("partage éteint : la liste des rayons le dit", json.loads(demander("/api/liste", {"quoi": "rayons"}, porteur)[2]), {"rayons": [], "ferme": True})
    reglages.regler("partage", "oui")
    telecommande.oublierAppareils()
    controler("un appareil oublié ne lit plus rien", demander("/media/" + cle, entetes=temoin)[0], 401)
    telecommande.fermer()
    return True


def main() -> int:
    appli = QCoreApplication(sys.argv)
    with tempfile.TemporaryDirectory() as nom:
        dossier = Path(nom)
        bibliotheque = Bibliotheque(dossier)
        chemins = remplir(bibliotheque, dossier)
        controler_listes(bibliotheque, chemins)
        controler_partage(bibliotheque, chemins)
        serveur_essaye = controler_serveur(appli, bibliotheque, chemins, dossier)
        bibliotheque.fermer()
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) and serveur_essaye else 1


if __name__ == "__main__":
    sys.exit(main())
