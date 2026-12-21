"""
Essai : des fichiers renommés pendant que Mire est ouverte sont suivis par ses files, dans le vrai programme lancer.py.

test_deplacement.py contrôle la base et test_deplacement_appli.py les réglages ; celui-ci, ce que la fenêtre garde en
mémoire : « À suivre », la file de la dernière séance, la file en cours de lecture, les extraits et la lignée.
lancer.py tourne dans son processus, sans fenêtre visible. Les fichiers sont renommés sous lui, et chaque étape note ce
qu'il en reste. Sans écran la vidéo ne s'ouvre pas, mais le lecteur tient son titre : c'est ce qu'on lit.
Des vidéos perso : elles n'ont pas de fiche en ligne, aucun titre ne part sur le réseau.
Lancement : python test_deplacement_en_marche.py   (code de sortie 1 si un contrôle échoue)
"""

import json
import os
import runpy
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
APPLI = ICI.parent / "appli"
sys.path.insert(0, str(APPLI))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

VARIABLE_FILS = "MIRE_ESSAI_EN_MARCHE"      # posée pour le processus qui fait tourner lancer.py : le dossier de l'essai
LISTES = ("aSuivre", "fileDHier", "file")    # celles dont on compte les réaffectations
NOTES = "notes.json"                        # ce que ce processus a relevé, relu ensuite par l'essai
EN_COURS, SUIVANT, MIS_A_LA_SUITE, HIER, HIER_BIS = "En cours", "Suivant", "Mis à la suite", "Hier", "Hier, second"
TITRES = (EN_COURS, SUIVANT, MIS_A_LA_SUITE, HIER, HIER_BIS)
PREMIERE_FOURNEE = TITRES[:4]
AGE_DES_FICHIERS_S = 7200                   # un fichier trop récent passerait pour une copie en cours
PERIODE_MS, ETAPE_MAX_S, ESSAI_MAX_S = 50, 30, 120
DEBUT_EXTRAIT_S, FIN_EXTRAIT_S = 10.0, 20.0
DERNIERES_LIGNES = 1500                     # caractères de la sortie du programme montrés avec un échec
echecs: list[str] = []


def chemin_de(racine: Path, titre: str, renomme: bool = False) -> str:
    """Le chemin tel que Mire l'écrit : la source, barres droites comme Qt la rend, puis le fichier à la façon du système."""
    return os.path.join((racine / "Films").as_posix(), f"{titre}{' (renommé)' if renomme else ''}.mkv")


# --- Dans le processus qui fait tourner lancer.py ---

def jouer_dans_mire(racine: Path) -> None:
    from PySide6.QtCore import QTimer
    from PySide6.QtQml import QQmlEngine, QQmlExpression

    from mire import bibliotheque, essais_gestes
    from mire.lecteur import LecteurMpv

    bibliotheque.PAUSE_ENTRE_PARCOURS_S = 0     # l'essai n'attend pas la pause entre deux parcours

    def demarrer(fenetre, _description: str, _telecommande=None) -> None:
        contexte = QQmlEngine.contextForObject(fenetre)
        biblio = contexte.contextProperty("bibliotheque")
        notes: dict = {}

        def qml(code: str, *valeurs):
            """Évalue une expression dans Principal.qml ; %s y reçoit les valeurs, écrites en JavaScript."""
            expression = QQmlExpression(contexte, fenetre, f"JSON.stringify({code % tuple(json.dumps(v) for v in valeurs)})")
            rendu = expression.evaluate()
            if expression.hasError():
                raise RuntimeError(expression.error().toString())
            texte = rendu[0] if isinstance(rendu, tuple) else rendu
            return json.loads(texte) if texte else None

        def noter(etape: str) -> None:
            notes[etape] = {nom: qml(code) for nom, code in {
                "aSuivre": "aSuivre", "hier": "fileDHier", "file": "file", "joue": "lecteur.chemin", "titre": "enCours.chemin",
                "lignee": "ligneeEnRoute", "raisons": "aSuivre.map(c => ligneeRaisons[c])", "origine": "ligneeDe"}.items()}
            notes[etape]["annonces"] = dict(annonces)

        annonces = dict.fromkeys((*LISTES, "joue"), 0)

        def compter(signal, nom: str) -> None:
            signal.connect(lambda: annonces.update({nom: annonces[nom] + 1}))

        lecteur = fenetre.findChild(LecteurMpv)
        chemin = {titre: chemin_de(racine, titre) for titre in TITRES}
        nouveau = {titre: chemin_de(racine, titre, True) for titre in TITRES}

        def au_calme() -> bool:
            return not (biblio._parcours_en_cours or biblio._deplaces or biblio._sonde_occupee or biblio._file_sondes.qsize())

        def renommer(titres) -> None:
            for titre in titres:
                os.replace(chemin[titre], nouveau[titre])
            qml("bibliotheque.actualiser()")

        def scenario():
            """Chaque « yield » rend la main à Mire jusqu'à ce que sa condition soit vraie."""
            yield au_calme
            qml("lire(%s, 0)", [chemin[EN_COURS], chemin[SUIVANT]])
            qml("mettreALaSuite(%s)", chemin[MIS_A_LA_SUITE])
            # Une lignée partie du titre en cours, dont le titre mis à la suite est le dernier.
            fenetre.setProperty("ligneeRaisons", {chemin[MIS_A_LA_SUITE]: "même artiste"})
            fenetre.setProperty("ligneeDe", chemin[EN_COURS])
            for nom in LISTES:
                compter(getattr(fenetre, nom + "Changed"), nom)
            compter(lecteur.cheminChanged, "joue")
            noter("avant")
            renommer(PREMIERE_FOURNEE)
            yield lambda: au_calme() and qml("bibliotheque.infos(%s).chemin", nouveau[EN_COURS])
            noter("apres")
            renommer((HIER_BIS,))
            yield lambda: au_calme() and qml("bibliotheque.infos(%s).chemin", nouveau[HIER_BIS])
            noter("second")

            qml("suivant()")
            noter("suivant")
            qml("precedent()")
            noter("precedent")

            # « À suivre » passerait avant le second extrait : elle est mise de côté le temps de ces deux-là.
            suite = qml("aSuivre")
            fenetre.setProperty("aSuivre", [])
            # Deux extraits ; le fichier du premier retrouve son ancien nom pendant qu'il joue : l'extrait doit finir quand même.
            qml("lireExtraits(%s, 0)", [{"chemin": nouveau[titre], "debut": DEBUT_EXTRAIT_S, "fin": FIN_EXTRAIT_S} for titre in (EN_COURS, SUIVANT)])
            for titre in (EN_COURS, SUIVANT):
                os.replace(nouveau[titre], chemin[titre])
            qml("bibliotheque.actualiser()")
            yield lambda: au_calme() and qml("bibliotheque.infos(%s).chemin", chemin[EN_COURS])
            for position in (DEBUT_EXTRAIT_S, FIN_EXTRAIT_S):
                lecteur._position = position
                lecteur.positionChanged.emit()
            noter("extrait")
            fenetre.setProperty("aSuivre", suite)
            fenetre.close()     # comme l'utilisateur : onClosing écrit la file de la séance

        etapes = scenario()
        etat = {"condition": lambda: True, "depuis": time.monotonic()}
        minuterie = QTimer(fenetre)

        def avancer() -> None:
            try:
                if not etat["condition"]():
                    if time.monotonic() - etat["depuis"] > ETAPE_MAX_S:
                        raise TimeoutError("une étape n'a jamais abouti")
                    return
                etat.update(condition=next(etapes), depuis=time.monotonic())
                return
            except StopIteration:
                pass
            except Exception as erreur:  # noqa: BLE001  (toute erreur doit être rendue à l'essai et fermer Mire, sinon il attendrait son délai)
                notes["erreur"] = repr(erreur)
                fenetre.close()
            minuterie.stop()
            (racine / NOTES).write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")

        minuterie.timeout.connect(avancer)
        minuterie.start(PERIODE_MS)

    essais_gestes.programmer_gestes = demarrer
    sys.argv = [str(APPLI / "lancer.py")]
    runpy.run_path(sys.argv[0], run_name="__main__")


# --- Dans l'essai : préparer, lancer, juger ---

def controler(nom: str, obtenu, attendu) -> None:
    print(("  ok   " if obtenu == attendu else "  ÉCHEC ") + nom + ("" if obtenu == attendu else f"\n         obtenu  {obtenu}\n         attendu {attendu}"))
    if obtenu != attendu:
        echecs.append(nom)


def preparer(racine: Path) -> None:
    """Cinq vidéos perso, une source, et une file laissée à la dernière séance ; Mire range les fichiers elle-même."""
    from PySide6.QtCore import QCoreApplication, QUrl

    from mire.bibliotheque import Bibliotheque
    from mire.constantes import RAYON_PERSO
    from mire.reglages import Reglages

    appli = QCoreApplication(sys.argv)
    (racine / "Films").mkdir()
    ancien = time.time() - AGE_DES_FICHIERS_S
    for rang, titre in enumerate(TITRES, 1):
        fichier = Path(chemin_de(racine, titre))
        fichier.write_bytes(b"x" * 1000 * rang)     # une taille chacun : c'est à elle qu'un fichier renommé se reconnaît
        os.utime(fichier, (ancien, ancien))
    biblio = Bibliotheque(racine / "donnees")
    biblio.ajouterDossier(QUrl.fromLocalFile(str(racine / "Films")), RAYON_PERSO)
    fin = time.monotonic() + ETAPE_MAX_S
    while time.monotonic() < fin and (biblio._parcours_en_cours or biblio._sonde_occupee or biblio._file_sondes.qsize()
                                      or biblio.base.execute("SELECT 1 FROM medias WHERE sonde = 0").fetchone()):
        appli.processEvents()
        time.sleep(PERIODE_MS / 1000)
    ranges = {ligne["chemin"] for ligne in biblio.base.execute("SELECT chemin FROM medias")}
    controler("préparation : les cinq vidéos sont rangées", ranges, {chemin_de(racine, titre) for titre in TITRES})
    biblio.fermer()
    reglages = Reglages(racine / "donnees" / "reglages.json", lambda chemin: RAYON_PERSO)
    reglages.regler("depart", "fait")
    reglages.regler("fiches_en_ligne", False)
    reglages.noterSeance([chemin_de(racine, HIER), chemin_de(racine, HIER_BIS)], False)


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        racine = Path(dossier).resolve()
        preparer(racine)
        env = os.environ | {"QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1", "PYTHONIOENCODING": "utf-8",
                            "MIRE_DONNEES": str(racine / "donnees"), "MIRE_OUVERTURE": "aucune", VARIABLE_FILS: str(racine)}
        fini = subprocess.run([sys.executable, __file__], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=ESSAI_MAX_S, check=False)
        notes = json.loads((racine / NOTES).read_text(encoding="utf-8")) if (racine / NOTES).exists() else {"erreur": "aucune note"}
        controler("le programme va au bout du scénario", notes.get("erreur"), None)
        if "erreur" in notes:
            print(fini.stderr[-DERNIERES_LIGNES:])
            return 1

        ancien = {titre: chemin_de(racine, titre) for titre in TITRES}
        nouveau = {titre: chemin_de(racine, titre, True) for titre in TITRES}
        avant, apres, second = notes["avant"], notes["apres"], notes["second"]
        controler("départ : les files portent les anciens chemins", (avant["aSuivre"], avant["hier"], avant["file"], avant["lignee"]),
                  ([ancien[MIS_A_LA_SUITE]], [ancien[HIER], ancien[HIER_BIS]], [ancien[EN_COURS], ancien[SUIVANT]], True))
        controler("« À suivre » suit le fichier renommé", apres["aSuivre"], [nouveau[MIS_A_LA_SUITE]])
        controler("la file d'hier aussi, un titre non renommé y reste tel quel", apres["hier"], [nouveau[HIER], ancien[HIER_BIS]])
        controler("la file en cours de lecture aussi", apres["file"], [nouveau[EN_COURS], nouveau[SUIVANT]])
        controler("la lignée reste en route, avec ses raisons et son origine", (apres["lignee"], apres["raisons"], apres["origine"]),
                  (True, ["même artiste"], nouveau[EN_COURS]))
        controler("le titre qui joue n'est ni relancé ni changé", (apres["joue"], apres["titre"], apres["annonces"]["joue"]),
                  (ancien[EN_COURS], ancien[EN_COURS], 0))
        controler("chaque liste n'est réaffectée qu'une fois", {nom: apres["annonces"][nom] for nom in LISTES}, dict.fromkeys(LISTES, 1))
        controler("un second renommage ne réaffecte que la liste concernée", {nom: second["annonces"][nom] for nom in LISTES},
                  {"aSuivre": 1, "fileDHier": 2, "file": 1})
        controler("... et la file d'hier suit ce second renommage", second["hier"], [nouveau[HIER], nouveau[HIER_BIS]])
        controler("« suivant » ouvre le fichier sous son nouveau nom", notes["suivant"]["joue"], nouveau[SUIVANT])
        controler("« précédent » aussi", notes["precedent"]["joue"], nouveau[EN_COURS])
        controler("un extrait renommé pendant sa lecture finit, et le suivant s'ouvre", notes["extrait"]["joue"], ancien[SUIVANT])
        seance = json.loads((racine / "donnees" / "reglages.json").read_text(encoding="utf-8"))["seance"]
        controler("à la fermeture, la file écrite porte le nouveau chemin", seance.get("a_suivre"), [nouveau[MIS_A_LA_SUITE]])
        fautes = [ligne for ligne in fini.stderr.splitlines() if "TypeError" in ligne or "ReferenceError" in ligne]
        controler("aucune erreur QML", fautes, [])
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        jouer_dans_mire(Path(os.environ[VARIABLE_FILS]))
    else:
        sys.exit(main())
