"""
Essais des « fichiers à vérifier » : les règles (constats.py), la sonde sur de vrais fichiers abîmés fabriqués par
ffmpeg (vide, illisible, sans son, sans image, hors d'atteinte), puis la bibliothèque sur une base garnie à la
main (liste rangée par raison, doubles, coupure notée par le lecteur, « Ignorer », « Revérifier »).

Sans ffmpeg dans le PATH, la partie « sonde » est sautée et le dit.

Lancement : python test_constats.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import queue
import shutil
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
sys.path.insert(0, str(ICI))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

import fabriquer_bibliotheque_constats as fabrique  # noqa: E402
from mire import constats, sonde  # noqa: E402
from mire.bibliotheque import EXTENSIONS_AUDIO, RAYON_FILMS, Bibliotheque  # noqa: E402

HEURE_S = 3600
GO = 1024 ** 3
# Chemins écrits à la façon du système qui joue l'essai : Mire découpe un chemin avec les règles du poste
# (des chemins Windows écrits en dur échouaient sous Linux, dans la CI).
RACINE = Path("D:/") if os.name == "nt" else Path("/media/disque")
FILMS = str(RACINE / "Films")
A, B, C = (str(RACINE / "Films" / nom) for nom in ("A.mkv", "B.mkv", "C.mkv"))
D = str(RACINE / "Vrac" / "A.mkv")
echecs: list[str] = []


def controler(nom: str, vrai: bool) -> None:
    print(("  ok   " if vrai else "  ÉCHEC ") + nom)
    if not vrai:
        echecs.append(nom)


def essais_des_regles() -> None:
    video, son = {"type": "video"}, {"type": "audio"}
    controler("règle : rien de lu dans un fichier de 0 octet, il est vide", constats.constat_de_sonde(False, [], 0, False, 0) == constats.VIDE)
    controler("règle : rien de lu dans un fichier plein, il est illisible", constats.constat_de_sonde(False, [], 0, False, 4096) == constats.ILLISIBLE)
    controler("règle : fichier hors d'atteinte, on ne conclut rien", constats.constat_de_sonde(False, [], 0, False, None) == constats.INCONNU)
    controler("règle : image et son, rien à dire", constats.constat_de_sonde(False, [video, son], 90, True, 1) == "")
    controler("règle : vidéo sans piste son", constats.constat_de_sonde(False, [video], 90, True, 1) == constats.SANS_SON)
    controler("règle : « film » sans piste image", constats.constat_de_sonde(False, [son], 90, False, 1) == constats.SANS_IMAGE)
    controler("règle : un morceau sans image n'a rien d'anormal", constats.constat_de_sonde(True, [son], 90, False, 1) == "")
    controler("règle : arrêt à 1 h 12 sur 2 h 22, coupé", constats.est_coupe(72 * 60, 142 * 60))
    controler("règle : arrêt une minute avant la fin, pas coupé", not constats.est_coupe(141 * 60, 142 * 60))
    controler("règle : durée inconnue, pas coupé", not constats.est_coupe(600, 0))
    controler("règle : phrase de la coupure", constats.phrase(constats.COUPE, coupe_a=72 * 60, duree=142 * 60) == "S'est arrêté à 1 h 12 sur 2 h 22 annoncées")
    ignores = constats.avec_ignore("", constats.SANS_SON, 500)
    controler("règle : un constat ignoré le reste à taille égale", constats.est_ignore(ignores, constats.SANS_SON, 500))
    controler("règle : il revient si le fichier change de taille", not constats.est_ignore(ignores, constats.SANS_SON, 501))
    controler("règle : ignorer l'un n'ignore pas l'autre", not constats.est_ignore(ignores, constats.DOUBLE, 500))
    deux = constats.avec_ignore(ignores, constats.DOUBLE, 500)
    controler("règle : deux constats ignorés sur le même fichier", constats.est_ignore(deux, constats.SANS_SON, 500) and constats.est_ignore(deux, constats.DOUBLE, 500))
    trouves = constats.doubles([(D, 7, 60.2), (A, 7, 60.4), (B, 7, 90.0), (C, 0, 60.0)])
    controler("règle : même taille et même durée, le second chemin est le double", trouves == {D: A})


def essais_de_la_sonde(dossier: Path) -> None:
    if shutil.which("ffmpeg") is None:
        print("  sauté : ffmpeg est introuvable, la sonde n'est pas essayée sur de vrais fichiers")
        return
    chemins = fabrique.fabriquer_fichiers(dossier / "fichiers")
    absent = str(dossier / "fichiers" / "Films" / "Parti.mkv")
    file: queue.Queue = queue.Queue()
    for chemin in [*chemins.values(), absent, None]:
        file.put(chemin)
    lus: dict[str, tuple[str, float, str]] = {}
    vignettes = dossier / "vignettes"
    vignettes.mkdir()
    sonde.sonder(file, vignettes, EXTENSIONS_AUDIO, au_debut=lambda: None, sur_morceau=lambda *_: None, sur_tournage=lambda *_: None,
                 sur_fin=lambda chemin, vignette, duree, constat: lus.__setitem__(chemin, (vignette, duree, constat)))
    constat = {nom: lus[chemin][2] for nom, chemin in chemins.items()}
    controler("sonde : fichier de 0 octet", constat[fabrique.VIDE] == constats.VIDE)
    controler("sonde : octets sans queue ni tête", constat[fabrique.ILLISIBLE] == constats.ILLISIBLE)
    controler("sonde : vidéo sans son", constat[fabrique.SANS_SON] == constats.SANS_SON)
    controler("sonde : fichier vidéo qui n'a que du son", constat[fabrique.SANS_IMAGE] == constats.SANS_IMAGE)
    controler("sonde : film sain, rien à dire, image et durée rendues",
              constat[fabrique.SAIN] == "" and lus[chemins[fabrique.SAIN]][0] != "" and lus[chemins[fabrique.SAIN]][1] > 0)
    controler("sonde : fichier disparu, constat laissé à faire", lus[absent][2] == constats.INCONNU)


def essais_de_la_bibliotheque(dossier: Path) -> None:
    biblio = Bibliotheque(dossier / "donnees")
    for chemin, duree, taille in ((A, 2 * HEURE_S, 4 * GO), (B, 2 * HEURE_S, 3 * GO), (C, HEURE_S, 2 * GO), (D, 2 * HEURE_S, 4 * GO)):
        biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, duree, taille, constat) "
                            "VALUES (?, ?, '', ?, 'video', 100, 1, ?, ?, '')", (chemin, Path(chemin).stem, RAYON_FILMS, duree, taille))
    changements: list[int] = []
    biblio.constatsChanged.connect(lambda: changements.append(1))

    controler("liste : A est aussi dans Vrac, c'est le seul fichier signalé",
              [(f["chemin"], f["code"]) for f in biblio.fichiersAVerifier()] == [(D, constats.DOUBLE)] and FILMS in biblio.fichiersAVerifier()[0]["phrase"])
    controler("compte : quatre fichiers suivis", biblio.nombreDeFichiers() == 4)

    biblio._noter_sonde(B, "", 0.0, constats.SANS_SON)
    biblio._noter_sonde(C, "", 0.0, constats.ILLISIBLE)
    controler("sonde : un constat nouveau prévient la page", len(changements) == 2)
    biblio._noter_sonde(B, "", 0.0, constats.INCONNU)
    controler("sonde : un fichier hors d'atteinte ne défait pas le constat connu",
              biblio.base.execute("SELECT constat FROM medias WHERE chemin = ?", (B,)).fetchone()[0] == constats.SANS_SON)
    controler("liste : rangée du plus gênant au moins gênant",
              [f["code"] for f in biblio.fichiersAVerifier()] == [constats.ILLISIBLE, constats.SANS_SON, constats.DOUBLE])
    controler("liste : nom, dossier et groupe de chaque ligne",
              (lambda f: f["nom"] == "C.mkv" and f["dossier"] == FILMS and f["groupe"] == "Ne s'ouvre pas")(biblio.fichiersAVerifier()[0]))

    biblio.noterCoupure(B, 141 * 60, 142 * 60)
    controler("coupure : une minute avant la fin, rien n'est noté", len(biblio.fichiersAVerifier()) == 3)
    biblio.noterCoupure(B, 72 * 60, 2 * HEURE_S)
    coupes = [f for f in biblio.fichiersAVerifier() if f["code"] == constats.COUPE]
    controler("coupure : arrêt à 1 h 12 sur 2 h, le fichier est signalé", len(coupes) == 1 and coupes[0]["phrase"] == "S'est arrêté à 1 h 12 sur 2 h 00 annoncées")
    # Un MP3 sans en-tête Xing annonce une durée fausse : un morceau n'est jamais noté coupé (audit 0.61, C1).
    morceau = str(RACINE / "Musique" / "Album" / "01.mp3")
    biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde, duree, taille, constat) "
                        "VALUES (?, '01', '', 'Musique', 'audio', 100, 1, 1269, 5000000, '')", (morceau,))
    biblio.noterCoupure(morceau, 330, 1269)
    controler("coupure : un morceau arrivé au bout avant sa durée estimée n'est pas noté",
              biblio.base.execute("SELECT coupe_a FROM medias WHERE chemin = ?", (morceau,)).fetchone()[0] == 0)
    biblio.base.execute("DELETE FROM medias WHERE chemin = ?", (morceau,))
    controler("liste : un fichier peut porter deux constats", len([f for f in biblio.fichiersAVerifier() if f["chemin"] == B]) == 2)

    biblio.ignorerConstat(B, constats.SANS_SON)
    controler("ignorer : la ligne part, l'autre constat du fichier reste",
              [f["code"] for f in biblio.fichiersAVerifier() if f["chemin"] == B] == [constats.COUPE])
    biblio.base.execute("UPDATE medias SET taille = taille + 1 WHERE chemin = ?", (B,))
    controler("ignorer : le fichier a changé de taille, la ligne revient",
              constats.SANS_SON in [f["code"] for f in biblio.fichiersAVerifier() if f["chemin"] == B])

    biblio.reverifier(B)
    ligne = biblio.base.execute("SELECT constat, coupe_a FROM medias WHERE chemin = ?", (B,)).fetchone()
    controler("revérifier : constat et coupure oubliés, le fichier repart à la sonde", ligne["constat"] is None and ligne["coupe_a"] == 0)
    biblio.base.execute("UPDATE medias SET absent_depuis = 5 WHERE chemin = ?", (C,))
    controler("liste : un fichier dont le disque est éteint n'est pas signalé", C not in [f["chemin"] for f in biblio.fichiersAVerifier()])
    biblio.fermer()

    # Une base d'avant cette version n'a pas la colonne : elle l'obtient, et ses fichiers attendent leur constat.
    relue = Bibliotheque(dossier / "donnees")
    colonnes = {c["name"] for c in relue.base.execute("PRAGMA table_info(medias)")}
    controler("base : colonnes constat, coupe_a et constats_ignores présentes", {"constat", "coupe_a", "constats_ignores"} <= colonnes)
    relue.fermer()


def main() -> int:
    appli = QCoreApplication(sys.argv)  # noqa: F841  (les signaux de la bibliothèque demandent une application)
    dossier = Path(tempfile.mkdtemp(prefix="mire_constats_"))
    try:
        essais_des_regles()
        essais_de_la_sonde(dossier)
        essais_de_la_bibliotheque(dossier)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    if echecs:
        print(f"\n{len(echecs)} contrôle(s) en échec")
        return 1
    print("\nTout passe.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
