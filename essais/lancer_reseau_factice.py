"""
Lance la vraie Mire avec de faux appareils sur le réseau, pour les essais de la mire de réglage.

Aucune adresse n'est interrogée : les portes, les noms et les partages sont inventés ici, un partage
« ouvert » est un dossier local, et la demande de mot de passe est seulement notée. Avec FAUX_RELEVE=1,
écrit une ligne « RELEVE {json} » à chaque changement d'état du tour de départ.

Variables, en plus de celles de lancer.py :
  FAUX_RESEAU      trouve | beaucoup | rien | ferme | melange
  FAUX_DELAI_S     temps de réponse du faux réseau (0,3 s par défaut)
  FAUX_PARTAGES    dossier local qui tient lieu de partages (un sous-dossier par partage)
  FAUX_CLAVIER     « délai_ms:Escape;... » : touches entrées comme celles d'un vrai clavier (les gestes de
                   MIRE_GESTES sont des touches fabriquées, comme celles du téléphone : les raccourcis de la
                   fenêtre ne les traitent pas par le même chemin)
  FAUX_BOUTONS     « délai_ms:libellé;... » : appuie sur le premier bouton visible qui porte ce libellé (« libellé#1 » : le deuxième)
  FAUX_LENTS       « {"Films": 5} » : secondes que met chaque partage à s'ouvrir, comme un montage sur Mac
  FAUX_FENETRE     « 1920x1080 » : taille de la fenêtre
  FAUX_SYSTEME     windows | osx | linux : le système que croit voir le tour de départ

Utilisé par test_depart_reseau.py, et à la main avec MIRE_CAPTURE pour les images.
"""
import json
import os
import runpy
import sys
import time
from pathlib import Path

APPLI = Path(__file__).resolve().parent.parent / "appli"
sys.path.insert(0, str(APPLI))

from PySide6.QtCore import QMetaObject, QObject, Qt, QTimer, QUrl  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtQuick import QQuickItem, QQuickWindow  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from mire import reseau  # noqa: E402

PAS_RELEVE_MS = 60
NAS, PC = "192.0.2.10", "192.0.2.20"      # adresses réservées à la documentation : elles n'existent nulle part
NOMS = {NAS: "NAS-SALON", PC: "PC-BUREAU"}
# Pour chaque scène, ce que répond chaque appareil : ses dossiers, et s'il demande un mot de passe.
SCENES = {
    "trouve": {NAS: (["Films", "Séries"], False), PC: (["Vidéos de vacances"], False)},
    "beaucoup": {NAS: (["Documents", "Films", "Musique", "Photos", "Séries"], False), PC: (["Vidéos de vacances"], False)},
    "rien": {},
    "ferme": {NAS: ([], True)},
    "melange": {NAS: ([], True), PC: (["Vidéos de vacances", "Films"], False)},
}
scene = SCENES[os.environ.get("FAUX_RESEAU") or "trouve"]


def adresses_fausses() -> list[str]:
    time.sleep(float(os.environ.get("FAUX_DELAI_S") or 0.3))
    return list(scene)


def partages_faux(poste: str) -> tuple[list[str], bool]:
    adresse = next((a for a, nom in NOMS.items() if poste in (a, nom)), "")
    return scene.get(adresse, ([], False))


def ouvrir_faux(poste: str, partage: str) -> tuple[str, str]:
    dossier = Path(os.environ["FAUX_PARTAGES"]) / partage
    dossier.mkdir(parents=True, exist_ok=True)
    time.sleep(json.loads(os.environ.get("FAUX_LENTS", "{}")).get(partage, 0))
    return QUrl.fromLocalFile(str(dossier)).toString(), ""


def demander_faux(poste: str) -> bool:
    print(f"MOT_DE_PASSE {poste}", flush=True)
    return True


def interdit(*_arguments, **_options):
    raise AssertionError("un essai ne lance aucune commande réseau")


# Avant le lancement : Reseau lit ces fonctions dans son module à chaque demande.
reseau.adresses_qui_partagent = adresses_fausses
reseau._nom_du_poste = lambda adresse: NOMS.get(adresse, "")
reseau.lire_partages = partages_faux
reseau.ouvrir_partage = ouvrir_faux
reseau.ouvrir_poste = demander_faux
reseau._executer = interdit


def fenetre_de_mire() -> QQuickWindow | None:
    return next((f for f in QGuiApplication.topLevelWindows() if isinstance(f, QQuickWindow)), None)


def boutons_visibles(element: QQuickItem):
    if element.isVisible():
        if element.property("principal") is not None:
            yield element
        for enfant in element.childItems():
            yield from boutons_visibles(enfant)


def appuyer(demande: str) -> None:
    libelle, _, rang = demande.partition("#")
    trouves = [b for b in boutons_visibles(fenetre_de_mire().contentItem()) if b.property("texte") == libelle]
    bouton = trouves[int(rang or 0)] if len(trouves) > int(rang or 0) else None
    print(f"BOUTON {libelle} : {'trouvé' if bouton else 'ABSENT'}", flush=True)
    if bouton:
        QMetaObject.invokeMethod(bouton, "clique")


def tailler(taille: str) -> None:
    largeur, hauteur = map(int, taille.split("x"))
    fenetre_de_mire().resize(largeur, hauteur)


def programmer(variable: str, geste) -> None:
    for morceau in filter(None, (os.environ.get(variable) or "").split(";")):
        delai, _, valeur = morceau.partition(":")
        QTimer.singleShot(int(delai), lambda v=valeur: geste(v))


class Releve(QObject):
    """Lit l'état du tour dans la fenêtre ouverte, à intervalle court, et écrit ce qui a changé."""

    def __init__(self, application: QGuiApplication) -> None:
        super().__init__(application)
        self._dernier, self._tour, self._dialogue = None, None, None
        self._minuteur = QTimer(self, interval=PAS_RELEVE_MS)
        self._minuteur.timeout.connect(self.relever)
        self._minuteur.start()

    def _trouver(self, fenetre: QQuickWindow) -> None:
        for objet in fenetre.findChildren(QObject):
            if objet.property("etapeCherchee") is not None:
                self._tour = objet
            elif objet.property("currentFolder") is not None and objet.property("rayon") is not None:
                self._dialogue = objet
        if self._tour is not None and os.environ.get("FAUX_SYSTEME"):
            self._tour.setProperty("systeme", os.environ["FAUX_SYSTEME"])

    def relever(self) -> None:
        fenetre = fenetre_de_mire()
        if fenetre is None:
            return
        if self._tour is None:
            self._trouver(fenetre)
            return
        focus = fenetre.activeFocusItem()
        selecteur_ouvert = self._dialogue is not None and self._dialogue.property("visible")
        etat = {
            "ouverte": self._tour.property("ouverte"), "etape": self._tour.property("etape") + 1,
            "recherche": self._tour.property("recherche"), "liste": self._tour.property("listeOuverte"),
            # Le nom lu par un lecteur d'écran distingue les boutons « Ajouter » entre eux.
            "focus": (focus.property("texte") or "") if focus else "",
            "ligne": ligne_de(focus),
            "selecteur": self._dialogue.property("rayon") if selecteur_ouvert else "",
            "selecteur_dans": self._dialogue.property("currentFolder").fileName() if selecteur_ouvert else "",
            "vue": fenetre.property("vue"),
        }
        if etat != self._dernier and os.environ.get("FAUX_RELEVE"):
            print("RELEVE " + json.dumps(etat, ensure_ascii=False), flush=True)
        self._dernier = etat


def ligne_de(element) -> int:
    """Rang de la ligne trouvée qui contient cet élément, -1 ailleurs."""
    while element is not None:
        if element.property("rayonRecu") is not None:
            return element.property("index")
        element = element.parentItem()
    return -1


# L'application Qt n'existe qu'une fois lancer.py parti : le relevé se branche au premier tour de sa boucle.
executer = QGuiApplication.exec


def executer_avec_releve(*_arguments) -> int:
    application = QGuiApplication.instance()
    application.releve = Releve(application)
    programmer("FAUX_CLAVIER", lambda nom: QTest.keyClick(fenetre_de_mire(), getattr(Qt.Key, "Key_" + nom)))
    programmer("FAUX_BOUTONS", appuyer)
    if os.environ.get("FAUX_FENETRE"):
        QTimer.singleShot(0, lambda: tailler(os.environ["FAUX_FENETRE"]))
    return executer()


QGuiApplication.exec = executer_avec_releve
sys.argv = [str(APPLI / "lancer.py")]
runpy.run_path(sys.argv[0], run_name="__main__")
