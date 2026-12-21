"""
Essai : le focus et la page quittés, puis retrouvés, dans la vraie appli.

Une vidéo lancée du téléphone pendant qu'on écrit dans un champ (panneau des radios, recherche) doit obéir à Retour, et le
champ se retrouver au retour du lecteur ; la page « Sans fiche » se retrouve depuis la colonne de gauche ; le panneau des
radios ne suit ni un changement de page ni un changement de profil. Mire est lancée sans fenêtre visible sur une base
factice, avec un annuaire fabriqué. Sans écran la vidéo ne s'ouvre pas vraiment, mais le lecteur, lui, est bien à l'écran.

Lancement : python test_page_derriere.py [racine d'une autre version]   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ICI = Path(__file__).resolve().parent
FACTEUR_BASE = "0.01"
DELAI_MAX_S = 150
DEPART_MS = 5000            # l'appli s'ouvre et remplit sa page
PAS_MS = 500                # les appels différés de QML ont posé le focus
VARIABLE_FILS = "ESSAI_PAGE_FILS"       # posée : ce processus est Mire
MARQUE = "RELEVE "
RECHERCHE = "Rechercher un titre ou un dossier"      # le nom que lit un lecteur d'écran sur le champ
CHAMP_RADIO = "Le nom d'une station, ou l'adresse de son flux"

# Pour chaque scénario : le mode Canapé, la page de départ, puis les gestes. « lire » : le téléphone lance le premier film.
# Un geste suivi d'un dictionnaire est contrôlé : chaque clé est comparée à ce que montre la fenêtre.
OUVRIR_LE_PANNEAU = [("panneau",), ("ecrire", "fi"), ("voir", {"champ": CHAMP_RADIO, "texte": "fi", "panneau": True})]
RETOUR_ARRETE = [("lire", {"video": True}), ("tel", "retour", {"video": True}), ("tel", "retour", {"video": False})]
SCENARIOS = {
    "panneau des radios, Canapé": (True, "chaines", [
        *OUVRIR_LE_PANNEAU, *RETOUR_ARRETE, ("voir", {"champ": CHAMP_RADIO, "texte": "fi", "panneau": True})]),
    "recherche, Canapé": (True, "Films", [
        ("champ", RECHERCHE), ("ecrire", "film"), ("voir", {"champ": RECHERCHE, "vue": "recherche"}),
        *RETOUR_ARRETE, ("voir", {"champ": RECHERCHE, "texte": "film", "vue": "recherche"})]),
    # En Bureau, l'espace met en pause et Échap arrête : aucune des deux ne s'écrit dans le champ caché.
    "recherche, Bureau": (False, "Films", [
        ("champ", RECHERCHE), ("ecrire", "film"), ("lire", {"video": True}), ("touche", "Space"),
        ("touche", "Escape", {"video": False}), ("voir", {"champ": RECHERCHE, "texte": "film"})]),
    # Ce qui marchait : lancé depuis une carte, le film y ramène.
    "carte d'un rayon, Canapé": (True, "Films", [
        ("touche", "Right", {"dans": "PageRayon"}), *RETOUR_ARRETE, ("voir", {"dans": "PageRayon"})]),
    # Un champ encore à l'écran, dans un voile posé sur la vidéo, garde le focus : c'est lui qu'on regarde.
    "nouvelle playlist, Canapé": (True, "Films", [
        ("playlist",), ("voir", {"dans": "NomPlaylist"}), ("lire", {"video": True, "dans": "NomPlaylist"})]),
    # La page a changé pendant le film : le champ n'est plus là, le focus va à ce qui est à l'écran.
    "page changée pendant le film, Canapé": (True, "chaines", [
        *OUVRIR_LE_PANNEAU, ("lire", {"video": True}), ("tel", "accueil", {"video": False, "vue": "accueil", "panneau": False, "dans": "PageAccueil"})]),
    "sans fiche, Canapé": (True, "Films", [
        ("etat", "sansFicheOuverte", True), ("voir", {"dans": "PageSansFiche"}), ("touche", "Left", {"dans": "Rail"}),
        ("touche", "Right", {"dans": "PageSansFiche"})]),
    # L'écran « Qui regarde ? » s'ouvre par-dessus le panneau : choisir l'enfant l'emmène à l'accueil, sans le panneau.
    "changement de profil, Canapé": (True, "chaines", [
        *OUVRIR_LE_PANNEAU, ("profil", {"enfant": True, "vue": "accueil", "panneau": False, "voile": False, "dans": "Rail"}),
        ("touche", "Right", {"dans": "PageAccueil"}), ("touche", "Backspace", {"dans": "Rail"})]),
    "changement de profil, Bureau": (False, "chaines", [
        *OUVRIR_LE_PANNEAU, ("profil", {"enfant": True, "vue": "accueil", "panneau": False})]),
    # La page quittée d'un clic dans la colonne, panneau ouvert : la télécommande passe à la nouvelle page.
    "page quittée, Canapé": (True, "chaines", [
        *OUVRIR_LE_PANNEAU, ("tel", "accueil", {"vue": "accueil", "panneau": False, "voile": False, "dans": "PageAccueil"})]),
}


# --- Dans le processus de Mire ---

class Joueur:
    """Joue les gestes d'un scénario et relève ce que montre la fenêtre."""

    def __init__(self, fenetre, telecommande) -> None:
        from PySide6.QtCore import QObject
        from PySide6.QtQml import QQmlEngine
        self.fenetre, self.telecommande = fenetre, telecommande
        self.bibliotheque = QQmlEngine.contextForObject(fenetre).contextProperty("bibliotheque")
        objets = fenetre.findChildren(QObject)
        self.panneau = next(o for o in objets if o.property("adresseSaisie") is not None)
        self.nom_playlist = next(o for o in objets if o.metaObject().className().startswith("NomPlaylist_QML"))

    def etat(self) -> dict:
        from PySide6.QtQml import QQmlProperty, qmlContext
        focus = self.fenetre.property("activeFocusItem")
        parents, element = [], focus
        while element is not None:
            parents.append(element.metaObject().className().split("_QML")[0])
            element = element.parentItem()
        nom = "" if focus is None else focus.property("placeholderText") or ""
        if nom and nom != CHAMP_RADIO:
            nom = QQmlProperty(focus, "Accessible.name", qmlContext(focus)).read() or nom
        return {"champ": nom, "texte": focus.property("text") if nom else "", "parents": parents, "panneau": self.panneau.property("visible"),
                "video": self.fenetre.property("videoOuverte"), "vue": self.fenetre.property("vue"), "voile": self.fenetre.property("voileOuvert"),
                "enfant": self.bibliotheque.profilActif().get("enfant", False)}

    def jouer(self, geste: str, *valeurs) -> None:
        from PySide6.QtCore import Q_ARG, QMetaObject
        from PySide6.QtTest import QTest

        from mire import essais_gestes
        if geste == "touche":
            QTest.keyClick(self.fenetre, *essais_gestes.lire_touche(valeurs[0]))
        elif geste == "ecrire":
            for lettre in valeurs[0]:
                QTest.keyClick(self.fenetre, lettre)
        elif geste == "tel":
            self.telecommande.recevoir(valeurs[0], "")
        elif geste == "lire":
            film = self.bibliotheque.base.execute("SELECT chemin FROM medias WHERE rayon = 'Films' ORDER BY chemin LIMIT 1").fetchone()[0]
            self.telecommande.recevoir("lire", film)
        elif geste == "panneau":
            QMetaObject.invokeMethod(self.panneau, "ouvrir")
        elif geste == "playlist":
            QMetaObject.invokeMethod(self.nom_playlist, "demander", Q_ARG("QVariant", self.bibliotheque.cheminsRayon()[0]))
        elif geste == "champ":
            self.champ_nomme(valeurs[0]).forceActiveFocus()
        elif geste == "etat":
            self.fenetre.setProperty(*valeurs)
        elif geste == "profil":
            self.passer_a_l_enfant()
        elif geste != "voir":
            raise ValueError(f"geste inconnu : {geste}")

    def champ_nomme(self, nom: str):
        from PySide6.QtQml import QQmlProperty, qmlContext
        attente = [self.fenetre.contentItem()]
        while attente:
            element = attente.pop()
            if element.property("placeholderText") and QQmlProperty(element, "Accessible.name", qmlContext(element)).read() == nom:
                return element
            attente.extend(element.childItems())
        raise LookupError(nom)

    def passer_a_l_enfant(self) -> None:
        """Comme l'écran « Qui regarde ? » : il s'ouvre, puis rend le profil choisi."""
        from PySide6.QtCore import Q_ARG, QMetaObject
        for nom in ("Camille", "Alex"):
            self.bibliotheque.creerProfil(nom)
        enfant = self.bibliotheque.profils()[-1]["id"]
        self.bibliotheque.reglerProfil(enfant, "Alex", True, ["Films"])
        self.fenetre.setProperty("quiRegardeOuvert", True)
        QMetaObject.invokeMethod(self.fenetre, "changerProfil", Q_ARG("QVariant", enfant))


def dans_mire() -> None:
    racine = Path(os.environ[VARIABLE_FILS])
    sys.path.insert(0, str(racine / "appli"))
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest

    from mire import essais_gestes, radios

    radios.chercher = lambda texte: []
    gestes = SCENARIOS[os.environ["ESSAI_PAGE_SCENARIO"]][2]

    def programmer(fenetre, _description: str, telecommande=None) -> None:
        def jouer() -> None:
            try:
                joueur = Joueur(fenetre, telecommande)
                for geste, *valeurs in gestes:
                    joueur.jouer(geste, *[v for v in valeurs if not isinstance(v, dict)])
                    QTest.qWait(PAS_MS)
                    print(MARQUE + json.dumps(joueur.etat()), flush=True)
            finally:
                fenetre.close()     # quoi qu'il arrive : Mire laissée ouverte retiendrait l'essai jusqu'à son délai

        QTimer.singleShot(DEPART_MS, jouer)

    essais_gestes.programmer_gestes = programmer
    sys.argv = [str(racine / "appli" / "lancer.py")]
    runpy.run_path(sys.argv[0], run_name="__main__")


# --- Dans l'essai : lancer Mire et juger ---

def environnement(**variables: str) -> dict[str, str]:
    env = {cle: valeur for cle, valeur in os.environ.items() if not cle.startswith("MIRE_")}
    env |= {"QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1", "PYTHONIOENCODING": "utf-8", **variables}
    env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    return env


def jouer(racine: Path, nom: str, modele: Path, dossier: Path) -> list[str]:
    """Joue un scénario sur sa propre copie de la base ; rend les contrôles en échec."""
    canape, vue, gestes = SCENARIOS[nom]
    donnees = dossier / str(list(SCENARIOS).index(nom))
    shutil.copytree(modele, donnees)
    reglages = json.loads((donnees / "reglages.json").read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if canape else "non", "depart": "fait"})
    (donnees / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
    fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S,
                          env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_VUE=vue, MIRE_HEURE="21:07", MIRE_JOUR="2026-12-14",
                                            MIRE_GESTES="x", **{VARIABLE_FILS: str(racine), "ESSAI_PAGE_SCENARIO": nom}))
    releves = [json.loads(ligne[len(MARQUE):]) for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)]
    if len(releves) != len(gestes):
        return [f"{nom} : {len(releves)} gestes joués sur {len(gestes)}\n{fini.stderr[-900:]}"]
    echecs = []
    for rang, (geste, vu) in enumerate(zip(gestes, releves), 1):
        for cle, attendu in (geste[-1] if isinstance(geste[-1], dict) else {}).items():
            obtenu = attendu if cle == "dans" and attendu in vu["parents"] else vu["parents"][:5] if cle == "dans" else vu[cle]
            if obtenu != attendu:
                echecs.append(f"{nom}, geste {rang} ({geste[0]}) : {cle} attendu {attendu!r}, vu {obtenu!r}")
    if any(mot in fini.stderr for mot in ("ReferenceError", "TypeError", "is not a function", "Binding loop")):
        echecs.append(f"{nom} : erreur QML\n{fini.stderr[-900:]}")
    return echecs


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    racine = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ICI.parent
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        subprocess.run([sys.executable, str(racine / "essais" / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE],
                       check=True, capture_output=True, timeout=DELAI_MAX_S, env=environnement())
        modele = dossier / "base" / "donnees"
        with ThreadPoolExecutor(min(len(SCENARIOS), max(1, (os.cpu_count() or 2) // 2))) as groupe:
            echecs = [e for liste in groupe.map(lambda scenario: jouer(racine, scenario, modele, dossier), SCENARIOS) for e in liste]
    for echec in echecs:
        print("ÉCHEC :", echec)
    print("Page laissée puis retrouvée : " + ("tout est conforme." if not echecs else f"{len(echecs)} échec(s)."))
    return 1 if echecs else 0


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        dans_mire()
    else:
        sys.exit(main())
