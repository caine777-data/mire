"""
Essai des finitions d'écran (audit esthétique 0.96.1), dans la vraie appli.

- le contour de la première carte tient en entier dans la grille, et dans les résultats d'une recherche (I3) ;
- mire de départ : les langues sont sur une ligne, et le focus est sur le bouton plein (I5, C10) ;
- page d'une série avec affiche, à la taille minimale : ses boutons ne sortent pas de l'écran (I6) ;
- chaque signe affiché existe dans la police qui l'écrit (C2) ;
- « Ajouter une radio » a le même voile que les autres panneaux (C8) ;
- « Pas de signal » ne laisse rien voir de la page, en Canapé (I1).

Mire est lancée sans fenêtre visible, une fois par scène, sur une petite base factice.
Lancement : python test_finitions.py [scène]   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from test_debordements import DELAI_MAX_S, DEPART_MS, FACTEUR_BASE, ICI, LANCEUR, REPOS_MS, environnement

MARQUE = "FINITIONS "
VARIABLE_SCENE = "ESSAI_FINITIONS"       # posée : ce processus est Mire
SERIE = "Série 0000"
AFFICHE = "affiche.png"
TOLERANCE_PX = 0.6                      # un contour qui affleure le bord est entier : les arrondis de l'écran ne comptent pas
PETITE, GRANDE, SALON = (960, 600), (1440, 900), (1920, 1080)


# --- Dans le processus de Mire ---

class Banc:
    """La fenêtre de Mire et de quoi la faire agir : du JavaScript évalué dans Principal.qml, avec ses identifiants."""

    def __init__(self, fenetre) -> None:
        self.fenetre = fenetre

    def dire(self, script: str, repos_ms: int = REPOS_MS):
        from PySide6.QtQml import QQmlExpression, qmlContext
        from PySide6.QtTest import QTest
        expression = QQmlExpression(qmlContext(self.fenetre), self.fenetre, script)
        valeur = expression.evaluate()
        if expression.hasError():
            raise RuntimeError(expression.error().toString())
        if repos_ms:
            QTest.qWait(repos_ms)
        return valeur[0] if isinstance(valeur, tuple) else valeur


def descendants(element) -> Iterator:
    for enfant in element.childItems():
        yield enfant
        yield from descendants(enfant)


def type_de(element) -> str:
    return element.metaObject().className().split("_QML")[0]


def cadre(element):
    """La place d'un élément dans la fenêtre, agrandissement compris."""
    from PySide6.QtCore import QRectF
    return element.mapRectToScene(QRectF(0, 0, element.width(), element.height()))


def contour_entier(carte) -> bool:
    """Vrai si aucun parent qui rogne ne coupe le contour de focus de cette carte."""
    contour = next(e for e in carte.childItems() if type_de(e) == "QQuickRectangle" and e.isVisible() and e.z() == 0 and e.x() < 0)
    vu = cadre(contour)
    parent = carte.parentItem()
    while parent is not None:
        if parent.clip():
            borne = cadre(parent)
            if vu.left() < borne.left() - TOLERANCE_PX or vu.top() < borne.top() - TOLERANCE_PX:
                return False
        parent = parent.parentItem()
    return True


def carte_en_focus(banc: Banc):
    return next(e for e in descendants(banc.dire("contenu")) if type_de(e) == "Carte" and e.isVisible() and e.property("enFocus"))


def contours(banc: Banc) -> Iterator[tuple[str, bool]]:
    premiere = "pageRayon.grille.forceActiveFocus(); pageRayon.grille.currentIndex = 0"
    for vue, ouvrir in (("Films", ""), ("Vidéos perso", "afficherPerso('grille')"), ("Musique", "")):
        banc.dire(f"aller('{vue}'); {ouvrir}")
        banc.dire(premiere)
        yield f"{vue} : le contour de la première carte est entier", contour_entier(carte_en_focus(banc))
    banc.dire("outils.champ.text = '20'; aller('recherche')")
    formats = set()
    for liste in [e for e in descendants(banc.dire("contenu")) if type_de(e) == "QQuickListView" and e.isVisible() and e.property("largeurCarte")]:
        liste.setProperty("currentIndex", 0)
        liste.forceActiveFocus()
        banc.dire("0")
        carte = carte_en_focus(banc)
        formats.add(bool(carte.property("paysage")))
        yield f"Recherche, rangée {liste.property('largeurCarte'):.0f} px : contour entier", contour_entier(carte)
    yield "la recherche a montré des affiches et des vidéos", formats == {True, False}


def depart(banc: Banc) -> Iterator[tuple[str, bool]]:
    banc.dire("departOuvert = true")
    mire = banc.dire("mireReglage")
    langues = [e for e in descendants(mire) if type_de(e) == "QQuickRectangle" and e.isVisible() and e.property("modelData") and
               e.parentItem().property("options") and len(e.parentItem().childItems()) >= 4]
    yield "les langues sont sur une ligne", len({round(cadre(e).top()) for e in langues}) == 1
    for etape in range(5):
        banc.dire(f"mireReglage.aller({etape})")
        pleins = [e for e in descendants(mire) if type_de(e) == "Bouton" and e.isVisible() and e.property("principal")]
        # L'étape des autres rayons n'a pas de bouton plein : aucun de ses trois dossiers n'est plus attendu qu'un autre.
        yield f"étape {etape + 1} : le focus est sur le bouton plein", not pleins or banc.fenetre.activeFocusItem() in pleins
    banc.dire("mireReglage.aller(1)")
    # Le dossier arrive comme après la boîte du système : « Continuer » devient le bouton plein, et le focus l'y suit.
    dossier = Path(os.environ["MIRE_DONNEES"]) / "Mes films"
    dossier.mkdir()
    banc.dire(f"bibliotheque.ajouterDossier({json.dumps(dossier.as_uri())}, 'Films')")
    focus = banc.fenetre.activeFocusItem()
    yield "le dossier choisi, le focus passe à « Continuer »", (focus.property("texte"), focus.property("principal")) == ("Continuer", True)


def serie(banc: Banc) -> Iterator[tuple[str, bool]]:
    banc.dire(f"aller('Séries'); ouvrirCarte('serie:{SERIE}', 0)")
    page = next(e for e in descendants(banc.dire("contenu")) if type_de(e) == "PageSerie")
    yield "l'affiche est là", any(type_de(e) == "QQuickImage" and e.isVisible() and e.property("source").fileName() == AFFICHE for e in descendants(page))
    limite = banc.fenetre.width() - banc.dire("marge")
    for langue in ("fr", "en", "de", "es"):
        banc.dire(f"langues.choisir('{langue}')")
        sortis = [e.property("texte") for e in descendants(page) if type_de(e) == "Bouton" and e.isVisible() and cadre(e).right() > limite + TOLERANCE_PX]
        yield f"{langue} : aucun bouton ne passe la marge ({sortis or 'aucun'})", not sortis


def signes(banc: Banc) -> Iterator[tuple[str, bool]]:
    from PySide6.QtGui import QRawFont
    # Lues dans leurs fichiers : le système, lui, compléterait la police avec une autre.
    dossier = LANCEUR.parent / "mire" / "polices"
    polices = {banc.dire(nom): QRawFont(str(dossier / fichier), 16)
               for nom, fichier in (("Jetons.policeTitre", "Unbounded.ttf"), ("Jetons.policeTexte", "SchibstedGrotesk.ttf"))}

    def absents(racine) -> set[str]:
        trouves = set()
        for e in descendants(racine):
            if not e.inherits("QQuickText") or not e.isVisible():
                continue
            trouves |= {c for c in e.property("text") if c.isprintable() and not polices[e.property("font").family()].supportsCharacter(ord(c))}
        return trouves

    banc.dire("aideOuverte = true")
    etrangers = absents(banc.dire("scene"))
    yield f"fiche des raccourcis : aucun signe étranger à la police ({' '.join(sorted(etrangers)) or 'aucun'})", not etrangers
    banc.dire("aideOuverte = false; visiter('accueil')")
    for etape in range(7):
        banc.dire(f"visite.aller({etape})")
        yield f"visite, étape {etape + 1} : aucun signe étranger à la police", not absents(banc.dire("visite"))


def voiles(banc: Banc) -> Iterator[tuple[str, bool]]:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    def eclat(x: int, y: int) -> int:
        return banc.fenetre.grabWindow().pixelColor(x, y).lightness()

    banc.dire("aller('chaines')")
    # Un point de l'entrée « Chaînes » de la colonne, un autre du bandeau de mire : tout ce que le voile doit couvrir.
    points = [(int(banc.dire("rail.width")) - 4, int(cadre(banc.dire("rail.entreeChaines")).center().y())), (banc.fenetre.width() - 40, 3)]
    avant = [eclat(*p) for p in points]
    banc.dire("panneauRadio.ouvrir()")
    radio = [eclat(*p) for p in points]
    banc.dire("panneauRadio.fermer()")
    banc.dire("depot.demander([{ nom: 'Concerts', adresse: '' }])")
    depot = [eclat(*p) for p in points]
    banc.dire("depot.fermer()")
    yield "le voile des radios couvre la colonne et le bandeau", all(a > r for a, r in zip(avant, radio, strict=True))
    yield "il est celui du dépôt d'un dossier", radio == depot
    banc.dire("panneauRadio.ouvrir()")
    QTest.mouseClick(banc.fenetre, Qt.LeftButton, Qt.NoModifier, QPoint(banc.fenetre.width() - 60, banc.fenetre.height() - 60))
    banc.dire("0")
    yield "un clic sur le voile ferme le panneau, sans atteindre la page", not banc.dire("panneauRadio.visible") and not banc.dire("videoOuverte")


def panne(banc: Banc) -> Iterator[tuple[str, bool]]:
    banc.dire("aller('Films'); enCours = { titre: 'x', genre: 'audio' }; panneLecture = true")
    mire = cadre(banc.dire("panne"))
    image = banc.fenetre.grabWindow()
    # Une colonne de pixels au milieu de chaque barre, au-dessus du cartouche : d'une seule couleur, ou la page se lit au travers.
    barres = 7
    unies = [len({image.pixelColor(int(mire.left() + mire.width() * (n + 0.5) / barres), y).name() for y in range(10, int(mire.height() * 0.3), 2)}) == 1
             for n in range(barres)]
    yield f"les {barres} barres sont unies", all(unies)


# Pour chaque scène : ce qu'elle joue, en Canapé ou non, et la taille de la fenêtre.
SCENES: dict[str, tuple[Callable, bool, tuple[int, int]]] = {
    "contours, Bureau": (contours, False, GRANDE), "contours, Canapé": (contours, True, SALON),
    "départ, Bureau": (depart, False, GRANDE), "départ, Canapé": (depart, True, SALON),
    "série, taille minimale": (serie, False, PETITE), "série, Canapé": (serie, True, (1280, 720)),
    "signes, Bureau": (signes, False, GRANDE), "signes, Canapé": (signes, True, SALON),
    "voiles, Bureau": (voiles, False, GRANDE), "voiles, Canapé": (voiles, True, SALON),
    "panne, Canapé": (panne, True, SALON),
}


def dans_mire(nom: str, scenes: dict) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QTimer
    from PySide6.QtTest import QTest

    from mire import essais_gestes

    def jouer(fenetre) -> None:
        jeu, _canape, taille = scenes[nom]
        vus = []
        try:
            fenetre.resize(*taille)
            QTest.qWait(REPOS_MS)
            for quoi, juste in jeu(Banc(fenetre)):
                vus.append((quoi, bool(juste)))
        except Exception as erreur:         # Qt avalerait l'exception, et l'essai finirait sans rien dire
            vus.append((f"{type(erreur).__name__} : {erreur}", False))
        finally:
            print(MARQUE + json.dumps(vus), flush=True)
            fenetre.close()

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: jouer(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


# --- Dans l'essai : fabriquer la base, lancer Mire, juger ---

def fabriquer(dossier: Path) -> Path:
    from PySide6.QtGui import QColor, QImage
    subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier), "--facteur", FACTEUR_BASE], check=True, capture_output=True,
                   timeout=DELAI_MAX_S, env=environnement())
    affiche = QImage(300, 450, QImage.Format.Format_RGB32)
    affiche.fill(QColor("#4a6a7a"))
    affiche.save(str(dossier / AFFICHE))
    with closing(sqlite3.connect(dossier / "donnees" / "mire.sqlite")) as base, base:
        base.execute("UPDATE medias SET vignette = ?, affiche = 1 WHERE serie = ?", (str(dossier / AFFICHE), SERIE))
        # Un épisode commencé : son bouton dit aussi ce qu'il reste, c'est là qu'il est le plus long.
        base.execute("UPDATE medias SET vu = 0, position = duree / 2, lu_le = 9e9 WHERE serie = ? AND saison = 1 AND episode = 1", (SERIE,))
    return dossier / "donnees"


def jouer_une_scene(nom: str, modele: Path, scenes: dict, essai: str) -> list[tuple[str, bool]]:
    donnees = modele.parent / nom
    shutil.copytree(modele, donnees)
    fichier = donnees / "reglages.json"
    reglages = json.loads(fichier.read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if scenes[nom][1] else "non", "depart": "fait", "decouvrir": "fait", "fiches_en_ligne": False})
    fichier.write_text(json.dumps(reglages), encoding="utf-8")
    fini = subprocess.run([sys.executable, essai], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                          env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_GESTES="x", MIRE_HEURE="21:07",
                                            MIRE_JOUR="2026-12-14", **{VARIABLE_SCENE: nom}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        return [(f"rien n'a été relevé (code {fini.returncode}) : {fini.stderr[-1200:]}", False)]
    plaintes = [p for p in fini.stderr.splitlines() if ".qml:" in p]
    return [*json.loads(ligne[len(MARQUE):]), ("aucune plainte du QML" + "".join(f"\n         {p}" for p in plaintes[:5]), not plaintes)]


def main(scenes: dict, essai: str) -> int:
    """Joue ces scènes, chacune dans une Mire que lance le fichier « essai », et en fait le compte rendu."""
    sys.stdout.reconfigure(encoding="utf-8")
    voulues = [nom for nom in scenes if not sys.argv[1:] or sys.argv[1] in nom]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        modele = fabriquer(Path(dossier))
        # Quatre Mire à la fois : chacune dessine sa fenêtre sans carte graphique.
        with ThreadPoolExecutor(4) as ensemble:
            resultats = dict(zip(voulues, ensemble.map(lambda nom: jouer_une_scene(nom, modele, scenes, essai), voulues), strict=True))
    controles = [(f"{nom} : {quoi}", juste) for nom, vus in resultats.items() for quoi, juste in vus]
    for quoi, juste in controles:
        print(f"  {'ok    ' if juste else 'ÉCHEC '} {quoi}")
    print(f"{sum(juste for _, juste in controles)} contrôles réussis sur {len(controles)}.")
    return 0 if all(juste for _, juste in controles) else 1


if __name__ == "__main__":
    if os.environ.get(VARIABLE_SCENE):
        dans_mire(os.environ[VARIABLE_SCENE], SCENES)
    else:
        sys.exit(main(SCENES, __file__))
