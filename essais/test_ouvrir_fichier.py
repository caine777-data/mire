"""
Essai : un fichier ouvert depuis le système (double-clic, « Ouvrir avec ») est lu par Mire (mire/ouvrir_fichier.py).

Trois parties : les règles seules (arguments, message du canal, comparaison des chemins) ; la déclaration des formats
à l'installeur Windows et au paquet Mac ; puis la vraie appli (lancer.py), sans fenêtre visible, à qui de vraies
secondes Mire viennent remettre leurs fichiers. Sans écran la vidéo elle-même ne s'ouvre pas : on lit ce que la
fenêtre demande au lecteur. La base et les fichiers sont fabriqués, rien ne touche au registre ni aux vraies données.

Lancement : python test_ouvrir_fichier.py   (code de sortie 1 si un contrôle échoue)
"""

import json
import os
import plistlib
import queue
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
APPLI = RACINE / "appli"
LIBMPV = RACINE / "banc_qml" / "libmpv"
sys.path[:0] = [str(APPLI), str(RACINE / "outils")]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PATH"] = str(LIBMPV) + os.pathsep + os.environ["PATH"]

MARQUE = "ETAT "
DELAI_S = 60                # sur une machine de compilation chargée, Mire met plus de dix secondes à s'ouvrir
REPRISE_S = 1200.0
LENTEUR = "ESSAI_LENTEUR"   # où ralentir Mire, en secondes : « canal:1.5,base:2,fermeture:2 »
CALME_S = 2.5               # plus que ouvrir_fichier.DELAI_GROUPE_S : le fichier suivant n'est plus « à la suite »
echecs: list[str] = []


def controler(nom: str, obtenu, attendu=True) -> None:
    reussi = obtenu == attendu
    print(("  ok   " if reussi else "  ÉCHEC ") + nom + ("" if reussi else f"\n     attendu : {attendu!r}\n     obtenu  : {obtenu!r}"), flush=True)
    if not reussi:
        echecs.append(nom)


# --- Dans le processus de Mire : répond aux ordres reçus sur son entrée ---

def tourner_dans_mire(arguments: list[str]) -> None:
    from PySide6.QtCore import Q_ARG, QMetaObject, Qt, QTimer
    from PySide6.QtQuick import QQuickItem

    from mire import bibliotheque, essais_gestes, maj, ouvrir_fichier, synchro

    lenteurs = dict(morceau.split(":") for morceau in os.environ.get(LENTEUR, "").split(",") if morceau)

    def ralentir(classe, methode: str, cle: str) -> None:
        if cle not in lenteurs:
            return
        originale = getattr(classe, methode)

        def lente(self, *args, **options):
            print(f"LENT {cle}", flush=True)
            time.sleep(float(lenteurs[cle]))
            return originale(self, *args, **options)
        setattr(classe, methode, lente)

    ralentir(ouvrir_fichier.Ouvreur, "ecouter", "canal")
    ralentir(bibliotheque.Bibliotheque, "__init__", "base")
    ralentir(synchro.Synchro, "fermer", "fermeture")
    veilles = []

    class VeilleSuivie(maj.Veille):
        def __init__(self, *args, **options) -> None:
            super().__init__(*args, **options)
            veilles.append(self)

    maj.Veille = VeilleSuivie
    montrees = {"nombre": 0}
    montrer = ouvrir_fichier.Ouvreur._montrer

    def compter(self) -> None:
        montrees["nombre"] += 1
        montrer(self)

    ouvrir_fichier.Ouvreur._montrer = compter
    ordres: queue.Queue[str] = queue.Queue()
    threading.Thread(target=lambda: [ordres.put(ligne.strip()) for ligne in sys.stdin], daemon=True).start()

    def programmer(fenetre, _description: str, _telecommande=None) -> None:
        lecteur = fenetre.findChild(QQuickItem, "lecteur")

        def liste(nom: str) -> list:
            valeur = fenetre.property(nom)
            return list(valeur.toVariant() if hasattr(valeur, "toVariant") else valeur)

        def etat() -> dict:
            en_cours = fenetre.property("enCours")
            en_cours = en_cours.toVariant() if hasattr(en_cours, "toVariant") else en_cours
            return {"chemin": lecteur.property("chemin"), "position": round(lecteur.property("position")), "file": liste("file"),
                    "titre": en_cours.get("titre"), "video": fenetre.property("videoOuverte"), "trace": lecteur._garde_trace,
                    "tour": fenetre.property("departOuvert"), "qui": fenetre.property("quiRegardeOuvert"),
                    "alerte": fenetre.property("messageAlerte"), "montrees": montrees["nombre"], "reduite": fenetre.visibility() == fenetre.Visibility.Minimized, "active": fenetre.isActive(), "attente": liste("fichiersEnAttente")}

        def obeir() -> None:
            while not ordres.empty():
                ordre, _, valeur = ordres.get().partition(" ")
                if ordre == "etat":
                    print(MARQUE + json.dumps(etat()), flush=True)
                elif ordre == "profil":
                    QMetaObject.invokeMethod(fenetre, "changerProfil", Q_ARG("QVariant", int(valeur)))
                elif ordre == "arreter":
                    QMetaObject.invokeMethod(fenetre, "arreterLecture")
                elif ordre == "debloquer":
                    veilles[0]._bloquee = False
                    veilles[0].change.emit()
                elif ordre in ("close", "showMinimized"):
                    # Déposé dans la file de Qt : appelé d'ici pendant une vidéo, il gèlerait Mire (voir Ouvreur._montrer).
                    QMetaObject.invokeMethod(fenetre, ordre, Qt.ConnectionType.QueuedConnection)

        minuterie = QTimer(fenetre, interval=50)
        minuterie.timeout.connect(obeir)
        minuterie.start()

    essais_gestes.programmer_gestes = programmer
    sys.argv = [str(APPLI / "lancer.py"), *arguments]
    runpy.run_path(sys.argv[0], run_name="__main__")


class Mire:
    """Une Mire lancée dans son processus, qu'on interroge et qu'on commande."""

    def __init__(self, donnees: Path, *fichiers, lenteur: str = "", blocage: str = "aucun") -> None:
        env = {cle: valeur for cle, valeur in os.environ.items() if not cle.startswith("MIRE_")}
        # MIRE_ESSAI_ETAT posée, quelle que soit sa valeur : la veille ne demande rien à internet.
        env |= {"MIRE_DONNEES": str(donnees), "MIRE_ESSAI_ETAT": blocage, "PYTHONIOENCODING": "utf-8", LENTEUR: lenteur}
        self.processus = subprocess.Popen([sys.executable, __file__, "--dans-mire", *map(str, fichiers)], env=env, text=True, encoding="utf-8",
                                          errors="replace", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.lignes: queue.Queue[str] = queue.Queue()
        self.sortie: list[str] = []
        threading.Thread(target=self._lire, daemon=True).start()

    def _lire(self) -> None:
        for ligne in self.processus.stdout:
            self.sortie.append(ligne.rstrip())
            self.lignes.put(ligne.rstrip())

    def ordonner(self, ordre: str) -> None:
        self.processus.stdin.write(ordre + "\n")
        self.processus.stdin.flush()

    def attendre_ligne(self, debut: str, delai: float = DELAI_S) -> str:
        fin = time.monotonic() + delai
        while (reste := fin - time.monotonic()) > 0:
            try:
                ligne = self.lignes.get(timeout=reste)
            except queue.Empty:
                break
            if ligne.startswith(debut):
                return ligne
        raise TimeoutError(f"« {debut} » jamais écrit par Mire :\n" + "\n".join(self.sortie[-15:]))

    def etat(self) -> dict:
        self.ordonner("etat")
        return json.loads(self.attendre_ligne(MARQUE)[len(MARQUE):])

    def jusqu_a(self, condition, delai: float = DELAI_S) -> dict:
        """L'état dès que la condition est vraie, ou le dernier lu : le contrôle qui suit dira ce qui manque."""
        fin = time.monotonic() + delai
        while not condition(etat := self.etat()) and time.monotonic() < fin:
            time.sleep(0.1)
        return etat

    def finir(self) -> int | None:
        """Attend la fin du processus ; None s'il tourne encore."""
        try:
            return self.processus.wait(DELAI_S)
        except subprocess.TimeoutExpired:
            return None

    def fermer(self) -> None:
        if self.processus.poll() is None:
            self.ordonner("close")
            if self.finir() is None:
                self.processus.kill()


# --- Jeu d'essai ---

def fabriquer(dossier: Path, profils: tuple = (), depart: str = "fait") -> tuple[Path, dict[str, Path]]:
    """Une base de deux films et d'un épisode, avec leurs fichiers (vides), et deux fichiers qu'elle ne connaît pas.

    profils : (nom, enfant, rayons) ; le premier est le profil en cours.
    """
    from mire.bibliotheque import Bibliotheque

    donnees = dossier / "donnees"
    donnees.mkdir(parents=True)
    fichiers = {nom: dossier / sous / f"{nom}.{ext}" for nom, sous, ext in
                (("alien", "Films", "mkv"), ("brazil", "Films", "avi"), ("dessin", "Dessins", "mp4"), ("mes_vacances.2019", "Bureau", "mov"), ("chanson", "Bureau", "mp3"))}
    for fichier in fichiers.values():
        fichier.parent.mkdir(exist_ok=True)
        fichier.touch()
    biblio = Bibliotheque(donnees)
    for nom, rayon, position in (("alien", "Films", REPRISE_S), ("brazil", "Films", 0), ("dessin", "Dessins animés", 0)):
        ligne = {"chemin": fichiers[nom].as_posix(), "titre": nom.capitalize(), "sous_titre": "", "rayon": rayon, "genre": "video", "ajoute": time.time(),
                 "sonde": 3, "duree": 7000, "position": position, "lu_le": time.time() if position else 0}
        biblio.base.execute(f"INSERT INTO medias ({', '.join(ligne)}) VALUES ({', '.join('?' * len(ligne))})", tuple(ligne.values()))
    biblio.base.commit()
    for rang, (nom, enfant, rayons) in enumerate(profils, start=1):
        assert biblio.creerProfil(nom) == "" and biblio.reglerProfil(rang, nom, enfant, rayons) == ""
    biblio.fermer()
    (donnees / "reglages.json").write_text(json.dumps({"general": {
        "fiches_en_ligne": False, "generiques_auto": "non", "depart": depart, "canape": "non", "telecommande": "non", "partage": "non"}}), encoding="utf-8")
    return donnees, fichiers


# --- 1. Les règles seules ---

def essai_arguments(dossier: Path) -> None:
    from mire.ouvrir_fichier import lire_arguments

    film, autre, texte = dossier / "L'été à Nîmes.MKV", dossier / "b.mp3", dossier / "notes.txt"
    for fichier in (film, autre, texte):
        fichier.touch()
    (dossier / "faux.mkv").mkdir()
    controler("un fichier", lire_arguments([str(film)]).chemins, [str(film)])
    controler("deux fichiers, dans l'ordre, sans doublon", lire_arguments([str(autre), str(film), str(autre)]).chemins, [str(autre), str(film)])
    controler("une adresse file://", [Path(c) for c in lire_arguments([film.as_uri()]).chemins], [film])
    controler("aucun argument", (lire_arguments([]).chemins, lire_arguments([]).message), ([], ""))
    controler("une option de Qt n'est pas un fichier", (lire_arguments(["-platform"]).chemins, lire_arguments(["-platform"]).message), ([], ""))
    ici = os.getcwd()
    os.chdir(dossier)
    controler("un chemin relatif devient complet", [Path(c).name for c in lire_arguments(["b.mp3"]).chemins if os.path.isabs(c)], ["b.mp3"])
    os.chdir(ici)
    for nom, argument, mot in (("absent", dossier / "parti.mkv", "introuvable"), ("dossier, même nommé comme une vidéo", dossier / "faux.mkv", "dossier"),
                               ("extension inconnue", texte, "ne sait pas lire")):
        demande = lire_arguments([str(argument)])
        controler(f"{nom} : écarté, et dit", (demande.chemins, mot in demande.message, argument.name in demande.message), ([], True, True))
    melange = lire_arguments([str(texte), str(film), str(dossier / "parti.mkv")])
    controler("un bon parmi deux mauvais", (melange.chemins, melange.message), ([str(film)], "2 fichiers n'ont pas pu être ouverts."))


def essai_travaux_remis(dossier: Path) -> None:
    """Lancée pour un fichier, Mire laisse à plus tard la sauvegarde du jour et le rangement, sans jamais les perdre."""
    from mire.bibliotheque import Bibliotheque
    from mire.schema import REVISION_COURANTE

    print("Travaux de lancement remis après le film")

    def sauvegardes(donnees: Path) -> int:
        return len(list((donnees / "sauvegardes").glob("mire-*.sqlite")))

    def rayon(biblio) -> str:
        return biblio.base.execute("SELECT rayon FROM medias WHERE chemin LIKE '%E01.mkv'").fetchone()[0]

    def base_a_ranger(nom: str) -> Path:
        donnees, _fichiers = fabriquer(dossier / nom)
        base = sqlite3.connect(donnees / "mire.sqlite")
        # Des épisodes rangés en films, comme les laissait une version d'avant.
        for numero in range(1, 13):
            base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute) VALUES (?, ?, '', 'Films', 'video', 1)",
                         (f"{(dossier / nom).as_posix()}/Films/Ma serie/Ma serie E{numero:02d}.mkv", f"Ma serie E{numero:02d}"))
        base.commit()
        base.close()
        for ancienne in (donnees / "sauvegardes").glob("*"):
            ancienne.unlink()
        return donnees

    donnees = base_a_ranger("remis")
    biblio = Bibliotheque(donnees, fichier_d_abord=True)
    controler("rien n'est fait avant le film", (sauvegardes(donnees), rayon(biblio)), (0, "Films"))
    biblio.finir_le_lancement()
    controler("... tout l'est après", (sauvegardes(donnees), rayon(biblio)), (1, "Séries"))
    biblio.fermer()
    donnees = base_a_ranger("ferme_avant")
    Bibliotheque(donnees, fichier_d_abord=True).fermer()
    controler("Mire fermée sur le film : la sauvegarde du jour existe quand même", sauvegardes(donnees), 1)
    biblio = Bibliotheque(donnees)
    controler("... et le rangement se fait au lancement suivant", rayon(biblio), "Séries")
    biblio.fermer()
    donnees = base_a_ranger("ancienne")
    base = sqlite3.connect(donnees / "mire.sqlite")
    base.execute(f"PRAGMA user_version = {REVISION_COURANTE - 1}")
    base.commit()
    base.close()
    biblio = Bibliotheque(donnees, fichier_d_abord=True)
    controler("base d'une version d'avant : sauvegardée tout de suite, avant d'être retouchée", (sauvegardes(donnees), rayon(biblio)), (1, "Séries"))
    biblio.fermer()


def essai_remise_apres_le_film(dossier: Path) -> None:
    """Le même report, dans l'appli : rien pendant le film, tout une fois qu'il est quitté."""
    donnees, f = fabriquer(dossier)
    gardees = donnees / "sauvegardes"
    mire = Mire(donnees, f["alien"])
    try:
        mire.jusqu_a(lit(f["alien"]))
        time.sleep(3)
        controler("pas de sauvegarde pendant le film", list(gardees.glob("mire-*.sqlite")), [])
        mire.ordonner("arreter")
        fin = time.monotonic() + DELAI_S
        while not list(gardees.glob("mire-*.sqlite")) and time.monotonic() < fin:
            time.sleep(0.1)
        controler("... elle se fait une fois le film quitté", len(list(gardees.glob("mire-*.sqlite"))), 1)
        controler("aucune erreur QML au lancement", [ligne for ligne in mire.sortie if "TypeError" in ligne or "ReferenceError" in ligne], [])
    finally:
        mire.fermer()


def essai_message(dossier: Path) -> None:
    from mire import ouvrir_fichier as o

    bon = str(dossier / "L'été « à » Nîmes.mkv")
    controler("un message s'écrit et se relit", o.lire_message(o.ecrire_message([bon, bon])), [bon, bon])
    tient = len(o.lire_message(o.ecrire_message([bon] * 5000)))
    controler("une liste trop longue est coupée, et reste lisible", 0 < tient <= o.FICHIERS_MAX)
    controler("... même avec des chemins très longs", len(o.ecrire_message([str(dossier / ("é" * 9000 + ".mkv"))] * 100)) <= o.TAILLE_MAX_OCTETS)

    def brut(contenu) -> bytes:
        return json.dumps(contenu).encode()

    mauvais = {"vide": b"\n", "pas du JSON": b"ouvrir C:\\film.mkv\n", "octets quelconques": b"\xff\xfe\x00\x01\n", "une liste nue": brut([bon]),
               "une autre clé": brut({"supprimer": [bon]}), "une clé de trop": brut({"ouvrir": [bon], "x": 1}), "un texte": brut({"ouvrir": bon}),
               "un nombre dans la liste": brut({"ouvrir": [bon, 3]}), "un chemin relatif": brut({"ouvrir": ["film.mkv"]}),
               "une adresse": brut({"ouvrir": ["https://exemple.org/film.mkv"]}), "une autre extension": brut({"ouvrir": [str(dossier / "a.exe")]}),
               "un caractère nul": brut({"ouvrir": [str(dossier / "a\0.mkv")]}), "trop de fichiers": brut({"ouvrir": [bon] * (o.FICHIERS_MAX + 1)}),
               "imbriqué à l'infini": b"[" * 100_000}
    controler("tout message mal formé est ignoré", [nom for nom, message in mauvais.items() if o.lire_message(message)], [])


def essai_chemins() -> None:
    from mire.ouvrir_fichier import comparable

    def windows(chemin: str) -> str:
        return comparable(chemin, windows=True, partage_de=lambda lettre: "\\\\NAS\\Films" if lettre == "Z:" else "")

    controler("Windows : ni la casse ni le sens des barres", windows("D:/Films/ALIEN.mkv"), windows("d:\\films\\Alien.MKV"))
    controler("Windows : un lecteur réseau vaut son partage", windows("z:/Alien.mkv"), windows("\\\\nas\\films\\alien.mkv"))
    controler("Windows : un partage écrit avec des barres obliques", windows("//NAS/Films/Alien.mkv"), windows("\\\\nas\\films\\alien.mkv"))
    controler("Windows : le préfixe des chemins longs", windows("\\\\?\\UNC\\nas\\films\\a.mkv"), windows("Z:\\a.mkv"))
    controler("Windows : deux disques restent différents", windows("D:\\a.mkv") != windows("E:\\a.mkv"))
    controler("Ailleurs, la casse compte", comparable("/films/A.mkv", windows=False) != comparable("/films/a.mkv", windows=False))


# --- 2. Les formats déclarés au système ---

def essai_associations(dossier: Path) -> None:
    import re

    import associations

    from mire.constantes import EXTENSIONS_AUDIO
    from mire.suivi_fichiers import EXTENSIONS_VIDEO

    sortie = dossier / "associations.iss"
    associations.ecrire_windows(sortie)
    texte = sortie.read_text(encoding="utf-8-sig")
    lues = {famille: set(re.findall(rf'Subkey: "Software\\Classes\\(\.\w+)\\OpenWithProgids"; ValueType: string; ValueName: "Mire\.{famille}"', texte))
            for famille in ("Video", "Audio")}
    capacites = {famille: set(re.findall(rf'FileAssociations"; ValueType: string; ValueName: "(\.\w+)"; ValueData: "Mire\.{famille}"', texte))
                 for famille in ("Video", "Audio")}
    attendues = {"Video": EXTENSIONS_VIDEO, "Audio": EXTENSIONS_AUDIO}
    controler("« Ouvrir avec » : les formats de l'appli, tous et eux seuls", lues, attendues)
    controler("« Applications par défaut » : les mêmes", capacites, attendues)
    lignes = [ligne for ligne in texte.splitlines() if ligne and ligne != "[Registry]"]
    controler("rien hors du compte de l'utilisateur", [ligne for ligne in lignes if not ligne.startswith("Root: HKCU; ")], [])
    controler("tout part à la désinstallation", [ligne for ligne in lignes if "Flags: uninsdelete" not in ligne], [])
    controler("le choix de l'utilisateur n'est jamais touché", "UserChoice" in texte, False)
    partagees = [ligne for ligne in lignes if re.search(r'Subkey: "Software\\(Classes\\\.\w+|RegisteredApplications)', ligne)]
    controler("une clé partagée ne perd que ce qui est à Mire", [ligne for ligne in partagees if "uninsdeletekey" in ligne and not ligne.endswith("uninsdeletekeyifempty")], [])
    controler("aucune association existante n'est remplacée", [ligne for ligne in partagees if 'ValueName: ""' in ligne], [])
    controler("la commande passe le fichier entre guillemets", texte.count(r'ValueData: """{app}\Mire.exe"" ""%1"""'), 3)

    ci = (RACINE / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    controler("l'installeur inclut ce que l'outil écrit", ("outils/associations.py windows associations.iss" in ci, '#include "associations.iss"' in ci,
                                                           "ChangesAssociations=yes" in ci), (True, True, True))
    controler("le paquet Mac aussi", "outils/associations.py mac dist/Mire.app/Contents/Info.plist" in ci)
    reglages = (APPLI / "mire" / "qml" / "PageReglages.qml").read_text(encoding="utf-8")
    controler("la page de Windows est demandée sous le nom enregistré", f"registeredAppUser={associations.NOM_ENREGISTRE}\"" in reglages)

    plist = dossier / "Info.plist"
    avant = {"CFBundleName": "Mire", "CFBundleIdentifier": "fr.icareetdedale.mire", "NSHighResolutionCapable": True}
    plist.write_bytes(plistlib.dumps(avant))
    associations.completer_mac(plist)
    apres = plistlib.loads(plist.read_bytes())
    types = apres.pop("CFBundleDocumentTypes")
    controler("Mac : le reste de l'Info.plist ne change pas", apres, avant)
    controler("Mac : les mêmes formats", {f".{e}" for t in types for e in t["CFBundleTypeExtensions"]}, EXTENSIONS_VIDEO | EXTENSIONS_AUDIO)


def essai_journal(dossier: Path) -> None:
    """Le journal des lectures (seances.py) : rien pour un fichier hors bibliothèque, comme d'habitude pour un titre."""
    from types import SimpleNamespace

    from mire.bibliotheque import Bibliotheque
    from mire.ouvrir_fichier import Demande, Ouvreur
    from mire.seances import SEUIL_SEANCE_S, Seances

    donnees, f = fabriquer(dossier / "base")
    biblio = Bibliotheque(donnees)
    ouvreur, seances = Ouvreur(Demande(), biblio), Seances(biblio)
    seances.hors_bibliotheque = ouvreur.est_hors_bibliotheque
    seances._lecteur = SimpleNamespace(enPause=False, duree=7000.0, position=100.0)
    lus = ouvreur.lisibles([os.path.normpath(f["alien"]), str(f["chanson"])])
    controler("un titre connu est lu sous le nom que lui donne la bibliothèque", lus, [f["alien"].as_posix(), str(f["chanson"])])
    for chemin in lus:
        seances._chemin, seances._debut = chemin, time.time()
        for _ in range(SEUIL_SEANCE_S):
            seances._compter()
        seances.clore()
    controler("le journal des lectures ne note que lui", [ligne["chemin"] for ligne in biblio.base.execute("SELECT chemin FROM seances")], lus[:1])
    biblio.fermer()


def essai_evenement_mac() -> None:
    """L'événement du Finder, joué sur n'importe quel système. Dans son processus : une application Qt par programme."""
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtGui import QFileOpenEvent

    from mire.ouvrir_fichier import ApplicationMac, Demande, Ouvreur

    application = ApplicationMac(sys.argv[:1])
    application.ouvreur = Ouvreur(Demande())
    film = str(Path(tempfile.gettempdir()) / "Alien.mkv")
    for chemin in (film, str(Path(tempfile.gettempdir()) / "notes.txt")):
        QCoreApplication.sendEvent(application, QFileOpenEvent(chemin))
    print(MARQUE + json.dumps([Path(c) == Path(film) for c in application.ouvreur._en_attente]), flush=True)


# --- 3. La vraie appli ---

def lit(fichier: Path):
    return lambda etat: etat["chemin"] and Path(etat["chemin"]) == fichier


def nombre_de_titres(donnees: Path) -> int:
    import sqlite3
    base = sqlite3.connect(donnees / "mire.sqlite")
    try:
        return base.execute("SELECT COUNT(*) FROM medias").fetchone()[0]
    finally:
        base.close()


def essai_lancement_et_remise(dossier: Path) -> None:
    donnees, f = fabriquer(dossier, depart="")
    # Le chemin tel que l'Explorateur l'écrit : la base, elle, garde des barres obliques.
    mire = Mire(donnees, os.path.normpath(f["alien"]))
    try:
        etat = mire.jusqu_a(lit(f["alien"]))
        controler("lancée sur un film connu : il est lu à sa reprise", (etat["titre"], etat["position"], etat["file"]), ("Alien", REPRISE_S, [f["alien"].as_posix()]))
        controler("... sans tour de premier lancement", etat["tour"], False)
        controler("... et sa position sera notée", etat["trace"])
        time.sleep(CALME_S)

        inconnu = f["mes_vacances.2019"]
        seconde = Mire(donnees, inconnu)
        controler("la seconde Mire se termine", seconde.finir(), 0)
        etat = mire.jusqu_a(lit(inconnu))
        controler("son fichier remplace le premier, sous son nom", (etat["titre"], etat["video"], etat["file"]), ("mes vacances 2019", True, [str(inconnu)]))
        controler("... la fenêtre passe devant", etat["montrees"] >= 1)
        controler("... et rien n'en sera noté", etat["trace"], False)
        time.sleep(CALME_S)

        mire.ordonner("showMinimized")
        avant = mire.jusqu_a(lambda e: e["reduite"])
        controler("une seconde Mire sans fichier se termine", Mire(donnees).finir(), 0)
        etat = mire.jusqu_a(lambda e: not e["reduite"])
        controler("... rouvre la première, qui était réduite, sans toucher à la lecture", (avant["reduite"], etat["reduite"], etat["chemin"]), (True, False, avant["chemin"]))
        controler("un fichier refusé ne fait que la réveiller", (Mire(donnees, dossier / "parti.mkv").finir(), mire.etat()["chemin"]), (0, avant["chemin"]))

        essai_messages_directs(donnees, mire, f)
        time.sleep(CALME_S)
        # Plusieurs fichiers choisis dans l'Explorateur : un Mire.exe chacun, presque en même temps.
        ensemble = [Mire(donnees, f[nom]) for nom in ("brazil", "dessin", "chanson")]
        controler("trois fichiers ouverts ensemble : les trois se terminent", [m.finir() for m in ensemble], [0, 0, 0])
        etat = mire.jusqu_a(lambda e: len(e["file"]) == 3)
        controler("... et forment une seule suite", sorted(Path(c).name for c in etat["file"]), ["brazil.avi", "chanson.mp3", "dessin.mp4"])
        mire.ordonner("arreter")
        etat = mire.jusqu_a(lambda e: not e["chemin"])
        controler("Retour ramène dans Mire", (etat["chemin"], etat["video"]), ("", False))
    finally:
        mire.fermer()
    controler("la bibliothèque n'a pas reçu de titre", nombre_de_titres(donnees), 3)


def essai_messages_directs(donnees: Path, mire: Mire, f: dict[str, Path]) -> None:
    """Ce qu'un autre programme pourrait envoyer sur le canal : il est ignoré, et Mire répond encore ensuite."""
    from PySide6.QtNetwork import QLocalSocket

    import hashlib

    from mire import ouvrir_fichier as o

    canal = "mire-" + hashlib.sha1(str(donnees).encode()).hexdigest()[:12]     # comme lancer.CANAL_REVEIL
    avant = mire.etat()
    reponses = []
    for message in (b"n'importe quoi\n", json.dumps({"ouvrir": ["C:\\Windows\\notepad.exe"]}).encode() + b"\n", b"x" * (o.TAILLE_MAX_OCTETS + 10), b'{"ouvrir": ['):
        liaison = QLocalSocket()
        liaison.connectToServer(canal)
        liaison.waitForConnected(5000)
        liaison.write(message)
        while liaison.state() == QLocalSocket.LocalSocketState.ConnectedState and liaison.waitForReadyRead(10_000):
            pass
        reponses.append(liaison.readAll().data())
        liaison.abort()
    controler("canal : ni accusé ni effet pour un message mal formé, trop long ou inachevé", (reponses, mire.etat()), ([b""] * 4, avant))
    double = QLocalSocket()
    double.connectToServer(canal)
    double.waitForConnected(5000)
    double.write(o.ecrire_message([str(f["brazil"])]) + o.ecrire_message([str(f["chanson"])]))
    double.waitForReadyRead(10_000)
    controler("canal : deux messages arrivés d'un coup ne se perdent pas", double.readAll().data(), o.ACCUSE)
    double.abort()
    etat = mire.jusqu_a(lambda e: len(e["file"]) == 2)
    controler("... leurs fichiers se suivent", [Path(c).name for c in etat["file"]], ["brazil.avi", "chanson.mp3"])


def essai_plusieurs_au_lancement(dossier: Path) -> None:
    donnees, f = fabriquer(dossier)
    mire = Mire(donnees, f["brazil"], f["chanson"], dossier / "parti.mkv")
    try:
        etat = mire.jusqu_a(lit(f["brazil"]))
        controler("plusieurs fichiers au lancement forment la suite", [Path(c).name for c in etat["file"]], ["brazil.avi", "chanson.mp3"])
        controler("... et celui qui manque est dit", etat["alerte"], "« parti.mkv » est introuvable.")
    finally:
        mire.fermer()
    mire = Mire(donnees, dossier)
    try:
        etat = mire.etat()
        controler("un dossier en argument : Mire s'ouvre normalement et le dit", (etat["chemin"], "est un dossier" in etat["alerte"]), ("", True))
    finally:
        mire.fermer()


def essai_courses(dossier: Path) -> None:
    donnees, f = fabriquer(dossier)
    # La première tient le verrou mais n'écoute pas encore, puis se charge longuement : la seconde insiste.
    mire = Mire(donnees, lenteur="canal:2,base:2")
    try:
        mire.attendre_ligne("LENT canal")
        seconde = Mire(donnees, f["alien"])
        etat = mire.jusqu_a(lit(f["alien"]))
        controler("fichier reçu pendant le démarrage : lu dès que la fenêtre est prête", (Path(etat["chemin"]).name, etat["position"]), ("alien.mkv", REPRISE_S))
        controler("... et la seconde Mire se termine", seconde.finir(), 0)
    finally:
        mire.fermer()

    # La première se ferme : la seconde attend qu'elle ait tout rangé, prend sa place et lit le fichier, s'il y en a un.
    for nom, fichiers, attendu in (("avec un fichier", [f["brazil"]], "brazil.avi"), ("sans fichier", [], "")):
        essai_fermeture(donnees, nom, fichiers, attendu)


def essai_fermeture(donnees: Path, nom: str, fichiers: list, attendu: str) -> None:
    mire = Mire(donnees, lenteur="fermeture:3")
    suivante = None
    try:
        mire.etat()
        mire.ordonner("close")
        mire.attendre_ligne("LENT fermeture")
        suivante = Mire(donnees, *fichiers)
        etat = suivante.jusqu_a(lambda e: Path(e["chemin"]).name == attendu)
        controler(f"Mire relancée {nom} pendant qu'elle se ferme : une nouvelle s'ouvre", (Path(etat["chemin"]).name, mire.finir()), (attendu, 0))
    finally:
        mire.fermer()
        if suivante:
            suivante.fermer()


def essai_enfant(dossier: Path) -> None:
    donnees, f = fabriquer(dossier, profils=(("Léo", True, ["Dessins animés"]),))
    mire = Mire(donnees, f["alien"])
    try:
        etat = mire.jusqu_a(lambda e: e["alerte"])
        controler("profil enfant : un titre d'un rayon fermé n'est pas lu, et c'est dit", (etat["chemin"], etat["alerte"]), ("", "Le profil « Léo » ne peut pas lire ce fichier."))
        time.sleep(CALME_S)
        Mire(donnees, f["dessin"]).finir()
        etat = mire.jusqu_a(lit(f["dessin"]))
        controler("... un titre de son rayon l'est", Path(etat["chemin"]).name, "dessin.mp4")
        time.sleep(CALME_S)
        Mire(donnees, f["mes_vacances.2019"]).finir()
        etat = mire.jusqu_a(lambda e: "ne peut pas" in e["alerte"])
        controler("... un fichier inconnu de la bibliothèque non plus, et le dessin animé continue", Path(etat["chemin"]).name, "dessin.mp4")
        # À la suite, le même refus : ce chemin-là ne contourne pas la règle.
        Mire(donnees, f["dessin"], f["alien"]).finir()
        time.sleep(1)
        controler("... même glissé derrière un titre permis", [Path(c).name for c in mire.etat()["file"]], ["dessin.mp4"])
    finally:
        mire.fermer()


def essai_qui_regarde(dossier: Path) -> None:
    donnees, f = fabriquer(dossier, profils=(("Anne", False, []), ("Léo", True, ["Dessins animés"])))
    for nom, profil, attendu in (("un adulte", 1, "alien.mkv"), ("un enfant", 2, "")):
        mire = Mire(donnees, f["alien"])
        try:
            etat = mire.etat()
            controler(f"« Qui regarde ? » passe avant le fichier ({nom})", (etat["qui"], etat["chemin"], len(etat["attente"])), (True, "", 1))
            mire.ordonner(f"profil {profil}")
            etat = mire.jusqu_a(lambda e: not e["qui"] and not e["attente"])
            controler(f"... puis {nom} est choisi", Path(etat["chemin"]).name, attendu)
        finally:
            mire.fermer()


def essai_blocage(dossier: Path) -> None:
    donnees, f = fabriquer(dossier)
    mire = Mire(donnees, f["alien"], blocage="bloque")
    try:
        etat = mire.etat()
        controler("Mire suspendue à distance ne lit pas le fichier", (etat["chemin"], len(etat["attente"])), ("", 1))
        mire.ordonner("debloquer")
        controler("... elle le lit si le blocage est levé", Path(mire.jusqu_a(lit(f["alien"]))["chemin"]).name, "alien.mkv")
    finally:
        mire.fermer()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from PySide6.QtCore import QCoreApplication
    appli = QCoreApplication(sys.argv)  # noqa: F841  (la bibliothèque et les liaisons locales en demandent une)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as brut:
        # Résolu : sous macOS et Windows, le dossier temporaire a deux écritures.
        racine = Path(brut).resolve()
        for essai in (essai_arguments, essai_travaux_remis, essai_message, essai_associations, essai_journal):
            (racine / essai.__name__).mkdir()
            essai(racine / essai.__name__)
        essai_chemins()
        fini = subprocess.run([sys.executable, __file__, "--evenement-mac"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_S, check=False)
        controler("Mac : le fichier du Finder est retenu, pas les autres", MARQUE + "[true]" in fini.stdout.splitlines())
        for essai in (essai_lancement_et_remise, essai_remise_apres_le_film, essai_plusieurs_au_lancement, essai_courses, essai_enfant, essai_qui_regarde, essai_blocage):
            print(essai.__name__)
            essai(racine / essai.__name__)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    return 1 if echecs else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--dans-mire"]:
        tourner_dans_mire(sys.argv[2:])
    elif sys.argv[1:2] == ["--evenement-mac"]:
        essai_evenement_mac()
    else:
        code = main()
        sys.stdout.flush()
        # Sortie directe, comme l'appli : les fils de fond des bibliothèques fabriquées ici peuvent tenir un lecteur mpv.
        os._exit(code)
