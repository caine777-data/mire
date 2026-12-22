"""
Essai : des fichiers qui prennent le nom les uns des autres (décalage d'épisodes, échange de deux noms) entre deux parcours.

Chaque titre doit garder son historique, celui de son contenu et non celui de son nom ; et au moindre doute, rien ne doit
bouger : un film remplacé par une meilleure version garde le sien. Les renommages simples sont dans test_deplacement.py.
Les relevés sont fabriqués, sauf pour le dernier essai, qui renomme de vrais fichiers et les fait parcourir.
Lancement : python test_noms_echanges.py   (code de sortie 1 si un contrôle échoue)
"""

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402

from mire import etiquettes, profils, seances, synchro  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.constantes import FICHE_CHOISIE, FICHE_TROUVEE  # noqa: E402
from mire.reglages import Reglages  # noqa: E402

SEP = os.sep        # « F:\\Films\\Alien » n'est qu'un seul nom de fichier sous Linux, où ces essais sont aussi joués
FILMS, AILLEURS = f"F:{SEP}Films", f"G:{SEP}Ailleurs"
A, B, C, D = (f"{FILMS}{SEP}{nom}.mkv" for nom in ("Alien", "Brazil", "Casablanca", "Diva"))
TEMOIN = FILMS + f"{SEP}Temoin.mkv"
TAILLES = {A: 1001, B: 1002, C: 1003, D: 1004, TEMOIN: 9}
DATE = 1_600_000_000.0
SONDE_FAITE = 3
ATTENTE_MAX_S = 30
echecs: list[str] = []
ouvertes: list[Bibliotheque] = []       # gardées jusqu'au bout : leur fil des sondes émet encore des signaux en s'arrêtant


def controler(nom: str, condition: bool, detail: object = "") -> None:
    print(("  ok   " if condition else "  ÉCHEC ") + nom + ("" if condition else f"   [{detail}]"))
    if not condition:
        echecs.append(nom)


def nouvelle_bibliotheque() -> Bibliotheque:
    biblio = Bibliotheque(Path(tempfile.mkdtemp(prefix="mire_echanges_")) / "donnees")
    ouvertes.append(biblio)
    return biblio


def ranger(biblio: Bibliotheque, chemin: str, taille: int, **colonnes) -> None:
    valeurs = {"chemin": chemin, "titre": Path(chemin).stem, "sous_titre": "", "rayon": "Films", "genre": "video", "duree": 6000, "ajoute": 1,
               "sonde": SONDE_FAITE, "taille": taille, "date_fichier": DATE} | colonnes
    biblio.base.execute(f"INSERT INTO medias ({', '.join(valeurs)}) VALUES ({', '.join('?' * len(valeurs))})", tuple(valeurs.values()))


def poste(*chemins: str) -> Bibliotheque:
    """Chaque titre a une position égale à sa taille, une étiquette à son nom et sa playlist : on voit où va chaque chose."""
    biblio = nouvelle_bibliotheque()
    base = biblio.base
    base.execute("INSERT INTO dossiers VALUES (?, 'Films')", (FILMS,))
    actif, lea = profils.creer(base, "Cédric"), profils.creer(base, "Léa")
    for rang, chemin in enumerate(chemins, start=1):
        nom, taille = Path(chemin).stem, TAILLES[chemin]
        ranger(biblio, chemin, taille, position=taille, lu_le=taille)
        etiquettes.poser(base, [chemin], nom, 10.0)
        base.execute("INSERT INTO playlists (id, nom, cle, modifie) VALUES (?, ?, ?, 1)", (rang, nom, nom))
        base.execute("INSERT INTO elements VALUES (?, 0, ?)", (rang, chemin))
        base.execute("INSERT INTO suivis VALUES (?, ?, ?, 0, 5)", (lea, chemin, taille * 2))
        base.execute("INSERT INTO dates_vu VALUES (?, ?, ?)", (actif, chemin, taille))
        seances.ouvrir(base, chemin, 1.0, nom)
    base.execute("UPDATE profils SET seance = ? WHERE id = ?", (json.dumps({"a_suivre": list(chemins)}), lea))
    ranger(biblio, TEMOIN, TAILLES[TEMOIN])
    base.commit()
    return biblio


def fiche(chemin: str, taille: int) -> dict:
    return {"chemin": chemin, "titre": Path(chemin).stem, "sous_titre": "", "rayon": "Films", "genre": "video", "annee": 0, "serie": "",
            "saison": 0, "episode": 0, "vignette": "", "taille": taille, "date_fichier": DATE}


def parcourir(biblio: Bibliotheque, disque: dict[str, int], *, complet: bool = True, date: float = DATE) -> None:
    """« disque » : { chemin: taille } de ce qu'on y trouve, le témoin en plus."""
    connus = {ligne[0] for ligne in biblio.base.execute("SELECT chemin FROM medias")}
    vus = {chemin: (taille, date) for chemin, taille in (disque | {TEMOIN: TAILLES[TEMOIN]}).items()}
    biblio._ranger_fichiers(FILMS, "Films", [fiche(c, t) for c, t in disque.items() if c not in connus], True, {"vus": vus, "complet": complet})


def histoire(biblio: Bibliotheque, chemin: str) -> tuple | None:
    """Tout ce que ce chemin porte : (position, étiquettes, playlists, reprise de Léa, date de « vu », chaîne des séances)."""
    base = biblio.base
    ligne = base.execute("SELECT position FROM medias WHERE chemin = ? AND absent_depuis = 0", (chemin,)).fetchone()
    if ligne is None:
        return None

    def liste(requete: str) -> list:
        return [valeur[0] for valeur in base.execute(requete, (chemin,))]
    return (ligne["position"], sorted(liste("SELECT nom FROM etiquettes WHERE chemin = ?")),
            sorted(liste("SELECT nom FROM playlists p JOIN elements e ON e.playlist = p.id WHERE e.chemin = ?")),
            liste("SELECT position FROM suivis WHERE chemin = ?"), liste("SELECT date FROM dates_vu WHERE chemin = ?"),
            liste("SELECT origine FROM seances WHERE chemin = ?"))


def celle_de(chemin: str) -> tuple:
    """L'histoire que ce titre avait au départ (voir poste)."""
    nom, taille = Path(chemin).stem, TAILLES[chemin]
    return taille, [nom], [nom], [taille * 2], [taille], [nom]


def file_de_lea(biblio: Bibliotheque) -> list[str]:
    return json.loads(biblio.base.execute("SELECT seance FROM profils WHERE nom = 'Léa'").fetchone()[0])["a_suivre"]


def essai_noms_pris(nom: str, contenus: dict[str, str]) -> None:
    """contenus : { chemin après: chemin que ce fichier portait avant }. Chaque histoire doit suivre son fichier."""
    avant = sorted(contenus.values())
    biblio = poste(*avant)
    annonces: list[dict] = []
    biblio.fichiersDeplaces.connect(annonces.append)
    parcourir(biblio, {apres: TAILLES[ancien] for apres, ancien in contenus.items()})
    for apres, ancien in contenus.items():
        obtenue = histoire(biblio, apres)
        controler(f"{nom} : « {Path(ancien).stem} », devenu « {Path(apres).stem} », garde toute son histoire", obtenue == celle_de(ancien), obtenue)
    vers = {ancien: apres for apres, ancien in contenus.items()}
    controler(f"{nom} : la file du profil au repos suit", file_de_lea(biblio) == [vers[chemin] for chemin in avant], file_de_lea(biblio))
    controler(f"{nom} : annoncé d'un bloc, sans nom provisoire", annonces == [{a: n for a, n in vers.items() if a != n}], annonces)
    titres = {ligne["chemin"]: ligne["titre"] for ligne in biblio.base.execute("SELECT chemin, titre FROM medias")}
    controler(f"{nom} : chacun porte le titre de son nouveau nom, sans ligne en trop",
              titres == {chemin: Path(chemin).stem for chemin in (*contenus, TEMOIN)}, titres)
    memoire = {chemin: histoire(biblio, chemin) for chemin in contenus}
    parcourir(biblio, {apres: TAILLES[ancien] for apres, ancien in contenus.items()})
    controler(f"{nom} : le parcours suivant n'y touche plus", memoire == {chemin: histoire(biblio, chemin) for chemin in contenus} and len(annonces) == 1)


def essai_rien_ne_bouge(nom: str, disque: dict[str, int], gardent: tuple[str, ...], *, complet: bool = True, preparer=lambda biblio: None,
                        date: float = DATE, connus: tuple[str, ...] = (A, B)) -> None:
    """Un cas douteux : ces titres gardent l'histoire de leur nom, comme avant."""
    biblio = poste(*connus)
    preparer(biblio)
    biblio.base.commit()
    annonces: list[dict] = []
    biblio.fichiersDeplaces.connect(annonces.append)
    parcourir(biblio, disque, complet=complet, date=date)
    controler(f"{nom} : rien n'est déplacé", annonces == [], annonces)
    for chemin in gardent:
        controler(f"{nom} : « {Path(chemin).stem} » garde son histoire", histoire(biblio, chemin) == celle_de(chemin), histoire(biblio, chemin))


def essai_cas_douteux() -> None:
    autre = FILMS + f"{SEP}Alien (ancien).mkv"
    essai_rien_ne_bouge("remplacé par une meilleure version, même nom", {A: 7777, B: TAILLES[B]}, (A, B))
    essai_rien_ne_bouge("... l'ancienne gardée à côté sous un autre nom", {A: 7777, autre: TAILLES[A], B: TAILLES[B]}, (A, B))
    essai_rien_ne_bouge("... la meilleure version, déjà connue, a pris son nom", {B: TAILLES[A]}, (B,))
    essai_rien_ne_bouge("décalage dont le bout n'est pas retrouvé", {B: TAILLES[A], C: TAILLES[B]}, (C,), connus=(A, B, C))
    essai_rien_ne_bouge("échange, mais l'un des deux fichiers existe en double", {A: TAILLES[B], B: TAILLES[A], D: TAILLES[A]}, (A, B))
    essai_rien_ne_bouge("échange, mais une autre source connaît le même fichier", {A: TAILLES[B], B: TAILLES[A]}, (A, B),
                        preparer=lambda biblio: ranger(biblio, AILLEURS + f"{SEP}copie.mkv", TAILLES[A]))
    essai_rien_ne_bouge("échange vu par un relevé incomplet", {A: TAILLES[B], B: TAILLES[A]}, (A, B), complet=False)
    essai_rien_ne_bouge("dates de tous les fichiers changées (disque recopié)", {A: TAILLES[A], B: TAILLES[B]}, (A, B), date=DATE + 7200)
    essai_rien_ne_bouge("tailles jamais relevées (ancienne base)", {A: TAILLES[B], B: TAILLES[A]}, (A, B),
                        preparer=lambda biblio: biblio.base.execute("UPDATE medias SET taille = 0"))


def essai_reglages() -> None:
    dossier = Path(tempfile.mkdtemp(prefix="mire_echanges_"))
    reglages = Reglages(dossier / "reglages.json", lambda chemin: "Films")
    for chemin in (A, B, C):
        reglages.reglerDecalageSousTitres(chemin, TAILLES[chemin])
    reglages.noterSeance([A, B, C], False)
    reglages.suivre_deplacements({A: B, B: A})
    controler("réglages échangés avec les noms", [reglages.decalageSousTitres(c) for c in (A, B, C)] == [TAILLES[B], TAILLES[A], TAILLES[C]])
    controler("... la file aussi", reglages.seance()["a_suivre"] == [B, A, C])
    reglages.suivre_deplacements({A: B, B: C, C: D})
    controler("réglages décalés avec les noms", [reglages.decalageSousTitres(c) for c in (A, B, C, D)] == [0, TAILLES[B], TAILLES[A], TAILLES[C]])


def essai_saison_decalee() -> None:
    """Le cas ordinaire : il manquait un épisode, toute la saison est renumérotée. La fiche de la série reste, et son année."""
    def episode(numero: int) -> str:
        return f"{FILMS}{SEP}Dallas{SEP}Dallas S01E{numero:02d}.mkv"
    biblio = nouvelle_bibliotheque()
    for numero in range(1, 21):
        ranger(biblio, episode(numero), 100 + numero, rayon="Séries", serie="Dallas", saison=1, episode=numero, titre=f"S01E{numero:02d}", annee=1978,
               vu=int(numero <= 12), lu_le=numero, fiche_etat=FICHE_TROUVEE, fiche_id=5)
    biblio.base.commit()
    neuve = fiche(episode(21), 120) | {"rayon": "Séries", "serie": "Dallas", "saison": 1, "episode": 21, "titre": "S01E21"}
    biblio._ranger_fichiers(FILMS, "Séries", [neuve], True, {"vus": {episode(n + 1): (100 + n, DATE) for n in range(1, 21)}, "complet": True})
    lignes = biblio.base.execute("SELECT episode, titre, vu, lu_le, annee, serie FROM medias ORDER BY episode").fetchall()
    controler("saison décalée : chaque épisode garde son « vu », sous son nouveau numéro",
              [tuple(ligne) for ligne in lignes] == [(n + 1, f"S01E{n + 1:02d}", int(n <= 12), n, 1978, "Dallas") for n in range(1, 21)], [tuple(x) for x in lignes[:3]])


def essai_ce_qui_suit_le_contenu() -> None:
    """Étiquettes d'un morceau et fiche choisie vont avec le fichier ; l'image posée à côté va avec le nom."""
    biblio = nouvelle_bibliotheque()
    un, deux = FILMS + f"{SEP}M{SEP}01.mp3", FILMS + f"{SEP}M{SEP}02.mp3"
    ranger(biblio, un, 11, rayon="Musique", genre="audio", titre="Heroes", sous_titre="Bowie", artiste="Bowie", annee=1977)
    ranger(biblio, deux, 12, rayon="Musique", genre="audio", titre="02", sous_titre="M")
    ranger(biblio, A, TAILLES[A], fiche_etat=FICHE_CHOISIE, fiche_id=348, titre_fiche="Alien, le 8e passager", vignette="F:/a.jpg", affiche=1)
    ranger(biblio, B, TAILLES[B], vignette="tiree_de_b.jpg")
    biblio.base.commit()
    biblio._ranger_fichiers(FILMS, "Films", [], True, {"vus": {un: (12, DATE), deux: (11, DATE), A: (TAILLES[B], DATE), B: (TAILLES[A], DATE)}, "complet": True})
    lignes = {ligne["chemin"]: ligne for ligne in biblio.base.execute("SELECT * FROM medias")}
    controler("morceaux échangés : l'étiqueté garde son titre, l'autre prend son nouveau nom",
              [(lignes[c]["titre"], lignes[c]["sous_titre"], lignes[c]["annee"]) for c in (deux, un)] == [("Heroes", "Bowie", 1977), ("01", "M", 0)])
    controler("fiche choisie : elle suit le film", (lignes[B]["fiche_id"], lignes[B]["titre_fiche"], lignes[A]["fiche_id"]) == (348, "Alien, le 8e passager", 0))
    controler("image posée près du fichier : elle reste avec le nom", (lignes[A]["vignette"], lignes[A]["affiche"], lignes[B]["affiche"]) == ("F:/a.jpg", 1, 0))


def essai_synchro() -> None:
    """Sur un poste synchronisé, rien ne bouge : l'état d'un poste qui n'a pas vu l'échange mêlerait les deux histoires."""
    echange = {A: TAILLES[B], B: TAILLES[A]}
    ici, autre = poste(A, B), poste(A, B)
    dossier = Path(tempfile.mkdtemp(prefix="mire_echanges_"))
    reglages = Reglages(dossier / "reglages.json", lambda chemin: "Films")
    reglages.regler(synchro.CLE_REGLAGE, str(dossier))
    service = synchro.Synchro(ici, reglages, dossier)
    parcourir(ici, echange)
    synchro.integrer(ici.base, synchro.exporter(autre.base))
    synchro.integrer(autre.base, synchro.exporter(ici.base))
    for nom, biblio in (("ici", ici), ("l'autre poste", autre)):
        obtenues = histoire(biblio, A), histoire(biblio, B)
        controler(f"poste synchronisé : rien ne bouge, rien ne se mêle ({nom})", obtenues == (celle_de(A), celle_de(B)), obtenues)
    seul = poste(A, B)
    reglages.regler(synchro.CLE_REGLAGE, "")
    service = synchro.Synchro(seul, reglages, dossier)  # noqa: F841  (gardé en vie : la bibliothèque l'interroge)
    parcourir(seul, echange)
    controler("synchronisation arrêtée : l'échange est suivi", (histoire(seul, A), histoire(seul, B)) == (celle_de(B), celle_de(A)))


def essai_vrais_fichiers(appli: QCoreApplication) -> None:
    """De vrais fichiers, échangés et décalés par de vrais renommages, relevés par un vrai parcours en tâche de fond."""
    dossier = Path(tempfile.mkdtemp(prefix="mire_echanges_")) / "Perso"
    dossier.mkdir()
    ancien = time.time() - 86400
    for rang, nom in enumerate(("un", "deux", "trois", "quatre")):
        (dossier / f"{nom}.mkv").write_bytes(b"x" * (100 + rang))
        os.utime(dossier / f"{nom}.mkv", (ancien + rang, ancien + rang))
    biblio = nouvelle_bibliotheque()

    def attendre() -> None:
        fin = time.monotonic() + ATTENTE_MAX_S
        while time.monotonic() < fin and (biblio._parcours_en_cours or biblio._sonde_occupee or biblio._file_sondes.qsize()):
            appli.processEvents()
            time.sleep(0.02)
        appli.processEvents()
    biblio.ajouterDossier(QUrl.fromLocalFile(str(dossier)), "Vidéos perso")
    attendre()
    for ligne in biblio.base.execute("SELECT chemin FROM medias").fetchall():
        etiquettes.poser(biblio.base, [ligne["chemin"]], Path(ligne["chemin"]).stem, 10.0)
    biblio.base.commit()
    # « un » et « deux » échangent leurs noms ; « trois » prend celui de « quatre », qui devient « cinq ».
    for avant, apres in (("un", "x"), ("deux", "un"), ("x", "deux"), ("quatre", "cinq"), ("trois", "quatre")):
        (dossier / f"{avant}.mkv").rename(dossier / f"{apres}.mkv")
    biblio.relireDossiers()
    attendre()
    portees = {Path(ligne["chemin"]).stem: ligne["nom"] for ligne in biblio.base.execute(
        "SELECT m.chemin, e.nom FROM medias m LEFT JOIN etiquettes e ON e.chemin = m.chemin WHERE m.absent_depuis = 0")}
    controler("vrais fichiers : chaque étiquette a suivi son fichier", portees == {"un": "deux", "deux": "un", "quatre": "trois", "cinq": "quatre"}, portees)


def main() -> int:
    appli = QCoreApplication(sys.argv)
    essai_noms_pris("décalage", {B: A, C: B})
    essai_noms_pris("long décalage", {B: A, C: B, D: C})
    essai_noms_pris("échange", {A: B, B: A})
    essai_noms_pris("ronde à trois", {A: C, B: A, C: B})
    essai_noms_pris("échange et décalage ensemble", {A: B, B: A, D: C} | {FILMS + f"{SEP}Eva.mkv": D})
    essai_cas_douteux()
    essai_reglages()
    essai_saison_decalee()
    essai_ce_qui_suit_le_contenu()
    essai_synchro()
    essai_vrais_fichiers(appli)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
