"""
Outil (pas un test_*.py) : rejoue des touches dans Mire sans fenêtre visible et dit, après chacune, où est le focus.

Sert à contrôler la télécommande : un écran qui s'ouvre sous un autre, un focus resté sur une page cachée ou un
Retour sans effet ne se voient pas sur une capture. Les touches passent par QTest, donc par les Shortcut.
Limite : sans écran, la vidéo ne s'ouvre pas ; une fin de titre ou une panne se simulent par « appel » et « etat ».

Usage (Git Bash, libmpv dans le PATH, QT_QPA_PLATFORM=offscreen) :
  MIRE_DONNEES=<copie d'une base factice> MIRE_OUVERTURE=aucune MIRE_VUE=Films \\
  MIRE_GESTES="4000:touche:Return;5000:etat:titresAvantFin=1;6000:appel:finDeTitre;7000:touche:Return;8000:quitter:" \\
  python essais/rejouer_touches.py
Chaque geste s'écrit « délai en ms:geste:valeur » ; gestes : touche, appel, etat, telecommande, voir, quitter.
Le délai compte depuis le lancement, mais un geste n'est joué qu'une fois le focus du précédent écrit.
"""
import os
import runpy
import sys
from pathlib import Path

APPLI = Path(__file__).parent.parent / "appli"
REPOS_MS = 400              # le temps que les appels différés de QML posent le focus avant qu'on le lise
ANIMATION_MS = 100          # la liste glisse encore tant que l'élément n'a pas la même place deux lectures de suite
LECTURES_MAX = 20           # au-delà, on écrit ce qu'on voit : quelque chose bouge sans fin
ANCETRES_MONTRES = 7
ETATS = ("vue", "enEcoute", "videoOuverte", "ficheOuverte", "serieOuverte", "sagaOuverte", "albumOuvert", "finAffichee", "panneLecture",
         "episodePropose", "suiteSurPage", "cartonEnMain", "telecommandeSurBarre", "titresAvantFin", "guideOuvert",
         "visiteOuverte", "menuDeVisite")

sys.path.insert(0, str(APPLI))
if not os.environ.get("MIRE_DONNEES"):
    sys.exit("MIRE_DONNEES est obligatoire : cet outil écrit dans la base qu'il ouvre.")

from PySide6.QtCore import QElapsedTimer, QMetaObject, QPointF, Qt, QTimer  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from mire import essais_gestes  # noqa: E402


def decrire(element) -> str:
    """Le type QML d'un élément, son texte, son rang dans une liste, et s'il est en déplacement ou invisible."""
    nom = element.metaObject().className().split("_QML")[0]
    # Une option de Choix.qml ne porte pas son libellé elle-même : il est dans le texte qu'elle contient.
    porteurs = [element, *element.childItems()] if nom == "QQuickRectangle" else [element]
    texte = next((v for porteur in porteurs for v in map(porteur.property, ("texte", "text", "mots", "titre", "nom"))
                  if isinstance(v, str) and v), "")
    rang = element.property("index")
    suite = (f" n°{rang}" if isinstance(rang, int) else "") + (" EN MAIN" if element.property("enMain") else "")
    return nom + (f' "{texte}"' if texte else "") + suite + ("" if element.property("visible") else " (INVISIBLE)")


def place(fenetre) -> str:
    """La place à l'écran de l'élément qui a le focus : elle dit aussi si la page a défilé jusqu'à lui."""
    element = fenetre.property("activeFocusItem")
    if element is None:
        return ""
    coin = element.mapToItem(None, QPointF(0, 0))
    return f"{coin.x():.0f},{coin.y():.0f}"


def montrer(fenetre, quoi: str) -> None:
    """Écrit l'état de la fenêtre et la chaîne des parents de l'élément qui a le focus."""
    etats = {nom: fenetre.property(nom) for nom in ETATS}
    etats = {nom: Path(v).name if isinstance(v, str) else v for nom, v in etats.items() if v}
    chaine, element = [], fenetre.property("activeFocusItem")
    endroit = place(fenetre)
    while element is not None and len(chaine) < ANCETRES_MONTRES:
        chaine.append(decrire(element))
        element = element.parentItem()
    print(f"[{quoi}] {etats}\n      focus : {' < '.join(chaine)}", flush=True)
    if endroit:
        print(f"      place : {endroit}", flush=True)


def jouer(fenetre, telecommande, geste: str, valeur: str, ensuite) -> None:
    """Joue un geste, écrit où est le focus une fois l'interface reposée, puis appelle « ensuite »."""
    if geste == "touche":
        QTest.keyClick(fenetre, *essais_gestes.lire_touche(valeur))
    elif geste == "appel":
        QMetaObject.invokeMethod(fenetre, valeur)
    elif geste == "etat":
        nom, brut = valeur.split("=", 1)
        fenetre.setProperty(nom, int(brut) if brut.isdigit() else brut)
    elif geste == "telecommande":
        telecommande.recevoir(*valeur.split("=", 1))
    elif geste == "quitter":
        fenetre.close()
        return
    elif geste != "voir":
        raise ValueError(f"geste inconnu : {geste}")

    def conclure(avant: str, lectures: int) -> None:
        endroit = place(fenetre)
        if endroit != avant and lectures < LECTURES_MAX:
            QTimer.singleShot(ANIMATION_MS, lambda: conclure(endroit, lectures + 1))
            return
        montrer(fenetre, f"{geste} {valeur}")
        ensuite()

    QTimer.singleShot(REPOS_MS - ANIMATION_MS, lambda: conclure("?", 0))


def programmer(fenetre, description: str, telecommande=None) -> None:
    """Remplace essais_gestes.programmer_gestes, qui poste les touches à l'élément sans passer par les Shortcut."""
    # L'un après l'autre, et non chacun à son heure : sur un poste chargé, une touche en retard était décrite après la
    # suivante, et le focus lu n'était pas le sien.
    attente = [morceau.split(":", 2) for morceau in (m.strip() for m in description.split(";")) if morceau]
    depuis = QElapsedTimer()
    depuis.start()

    def suivant() -> None:
        if attente:
            delai, geste, valeur = attente.pop(0)
            QTimer.singleShot(max(0, int(delai) - depuis.elapsed()), lambda: jouer(fenetre, telecommande, geste, valeur, suivant))

    suivant()


essais_gestes.programmer_gestes = programmer
sys.argv = [str(APPLI / "lancer.py")]
runpy.run_path(sys.argv[0], run_name="__main__")
