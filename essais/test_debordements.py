"""
Essai : aucun texte ne déborde quand la langue l'allonge, en Bureau comme en Canapé.

L'allemand ou l'espagnol prennent souvent un tiers de place en plus. Mire est donc lancée, sans fenêtre visible et sur une
base factice, dans une fausse langue qui rallonge d'un tiers tout ce qui se traduit. Chaque écran est ouvert à la plus petite
taille et à la taille courante ; on relève tout texte traduit qui est coupé, qui sort de sa case ou de la fenêtre, ou qui
passe sur son voisin.

Limites : un écran absent de SCENES n'est pas vu ; une bulle d'aide non plus, elle ne paraît qu'au survol. Les textes
de Python sont rallongés comme les autres ; ceux de la base (titres, noms d'albums) restent tels quels, ils ne se traduisent pas.

Lancement : python test_debordements.py                  (code de sortie 1 s'il y a un débordement hors de TOLERES)
            python test_debordements.py --francais       le même relevé sans rallonge : ce qui déborde déjà
            python test_debordements.py --langue en      dans la vraie traduction anglaise, avec les heures des États-Unis
            python test_debordements.py --seul Réglages  les seules scènes dont le nom contient ce mot
            python test_debordements.py --captures dossier   garde aussi une image de chaque écran
"""
import json
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

ICI = Path(__file__).resolve().parent
LANCEUR = ICI.parent / "appli" / "lancer.py"
FACTEUR_BASE = "0.01"
DELAI_MAX_S = 170
DEPART_MS = 4500                # l'appli s'ouvre et remplit sa page
REPOS_MS = 350                  # le temps que QML pose la mise en page et les appels différés
PAGE_POSEE_MS = 200             # une page qui arrive prend le focus et referme les menus : les gestes viennent après
ANIMATION_MS = 700              # la plus longue transition d'un écran à l'autre
TOLERANCE_PX = 1.5
RALLONGE = 1 / 3
MARQUE = "DEBORDEMENTS "        # la ligne du fils que le père relit, au milieu de ce que Mire écrit
VARIABLE_FILS = "ESSAI_DEBORDEMENTS"            # posée : ce processus est Mire, et voici la part qu'il joue
VARIABLE_LANGUE = "ESSAI_DEBORDEMENTS_LANGUE"   # le dossier de la fausse langue
VARIABLE_CAPTURES = "ESSAI_DEBORDEMENTS_CAPTURES"
VARIABLE_TEXTES = "ESSAI_DEBORDEMENTS_TEXTES"   # posée par test_langue_a_chaud.py : rendre aussi tous les textes lus, scène par scène
VARIABLE_A_CHAUD = "ESSAI_DEBORDEMENTS_A_CHAUD" # de même : la langue à prendre en marche, une fois les écrans visités dans la première
CODE_DE_LA_FAUSSE = "xx"
REGIONS = {"en": "en_US"}       # la région essayée avec une vraie langue : « 12:50 PM » est plus long que « 12:50 »
# Un caractère qui ne se voit pas et ne prend pas de place : il dit qu'un texte est passé par la traduction.
TEMOIN = "\u2063"
PARTS_PAR_MODE = 3              # chaque mode est partagé entre trois Mire, jouées en même temps
TAILLES = {False: ((960, 600), (1440, 900)), True: ((1280, 720), (1920, 1080))}      # Bureau : la plus petite fenêtre permise

class Scene(NamedTuple):
    """Un écran à regarder. Les gestes sont du JavaScript évalué dans Principal.qml, avec ses identifiants."""
    vue: str                    # la page à montrer d'abord ("" : celle qui est là)
    gestes: str = ""            # ce qui ouvre l'écran, une fois la page posée : une page qui arrive referme les menus
    fin: str = ""               # ce qui le referme
    temoin: str = "true"        # vrai si l'écran annoncé est bien ouvert : sans lui, une scène ratée passerait pour un écran sans reproche
    morceau: str = ""           # ce que le lecteur dit jouer : la barre de musique ne paraît qu'avec lui, et rien ne joue dans l'essai


LIRE = """ouvrirCarte('serie:Série 0000', 0); const episodes = bibliotheque.cheminsRayon();
    file = episodes; rangFile = 0; enCours = bibliotheque.infos(episodes[0]); aSuivre = episodes.slice(1, 4); videoOuverte = true; habillage.montrer(); """
RANGER = "videoOuverte = false; aSuivre = []; file = []; enCours = ({}); episodePropose = ''; choixFinOuvert = false; titresAvantFin = 0; chaineSuivie = ({}); "
MUSIQUE = "file = ['a', 'b', 'c']; aSuivre = ['b', 'c']; enCours = { titre: 'Valse du port', sousTitre: 'Artiste', genre: 'audio', rayon: 'Musique' }; "
PREMIER = "bibliotheque.cheminsRayon()[0]"
SECTIONS = ("langue", "sources", "lecture", "antenne", "soustitres", "image-son", "telecommande", "famille", "bibliotheque", "sauvegarde", "vie-privee", "apropos")


def menu(vue: str, cible: str, volet: str = "") -> Scene:
    return Scene(vue, f"ouvrirCartouche({cible}, pageRayon, '{volet}')", "cartouche.fermer(true)", f"cartouche.ouverte && cartouche.volet === '{volet}'")


SCENES: dict[str, Scene] = {
    "Accueil": Scene("accueil"),
    "Films": Scene("Films"),
    "Films, page d'un film": Scene("Films", f"ouvrirFicheDe({PREMIER}, 'Films')", "fermerFiche()", "ficheOuverte !== ''"),
    "Films, page d'une saga": Scene("Films", "ouvrirCarte('saga:1', 0)", "fermerSaga()", "!!sagaOuverte"),
    "Films, titres sans fiche": Scene("Films", "sansFicheOuverte = true", "sansFicheOuverte = false", "sansFicheOuverte"),
    "Films, filtre sans réponse": Scene("Films", "bibliotheque.filtrer('Aucun', 0, false)", "bibliotheque.filtrer('', 0, false)", "bibliotheque.cheminsRayon().length === 0"),
    "Films, « Corriger »": Scene("Films", f"corrigerTitre({PREMIER})", "panneauCorriger.fermer()", "panneauCorriger.ouverte"),
    "Séries, « Corriger » un épisode": Scene("Séries", f"ouvrirCarte('serie:Série 0000', 0); corrigerTitre({PREMIER})", "panneauCorriger.fermer()", "panneauCorriger.ouverte"),
    "Films, menu d'un titre": menu("Films", PREMIER),
    "Films, menu, playlists": menu("Films", PREMIER, "playlists"),
    "Films, menu, étiquettes": menu("Films", PREMIER, "etiquettes"),
    "Films, menu d'une saga": menu("Films", "'saga:1'"),
    "Séries, menu d'une série": menu("Séries", "'serie:Série 0000'"),
    "Films, dossier déposé": Scene("Films", "depot.demander([{ nom: 'Concerts', adresse: '' }])", "depot.fermer()", "depot.ouverte"),
    "Films, nouvelle playlist": Scene("Films", f"nomPlaylist.demander({PREMIER})", "nomPlaylist.fermer()", "nomPlaylist.ouverte"),
    "Séries": Scene("Séries"),
    "Séries, page d'une série": Scene("Séries", "ouvrirCarte('serie:Série 0000', 0)", "", "serieOuverte !== ''"),
    "Musique": Scene("Musique"),
    "Vidéos perso, frise": Scene("Vidéos perso", "afficherPerso('frise')"),
    "Vidéos perso, grille": Scene("Vidéos perso", "afficherPerso('grille')"),
    "Vidéos perso, étiquettes": Scene("Vidéos perso", "voletEtiquettes.ouvrir(bibliotheque.cheminsRayon().slice(0, 3), 'Trois vidéos')", "voletEtiquettes.visible = false",
                                      "voletEtiquettes.visible"),
    "Une catégorie": Scene("Films", "creerCategorie('Concerts'); aller('Concerts')", "", "vue === 'Concerts'"),
    "Chaînes": Scene("chaines"),
    "Chaînes, radios": Scene("chaines", "panneauRadio.ouvrir()", "panneauRadio.fermer()", "panneauRadio.visible"),
    "Guide": Scene("chaines", "ouvrirGuide()", "fermerGuide()", "guideOuvert"),
    "Playlists": Scene("playlists"),
    # Retirée ensuite : les autres écrans d'une liste vide restent ceux d'une Mire sans playlist.
    "Playlists, par règles": Scene("playlists", "vuePlaylists.choisie = bibliotheque.creerPlaylistParRegles('Soir'); vuePlaylists.nomChoisie = 'Soir'; bibliotheque.ouvrirPlaylist(vuePlaylists.choisie)",
                                   "bibliotheque.supprimerPlaylist(vuePlaylists.choisie); vuePlaylists.choisie = 0", "vuePlaylists.choisie > 0"),
    "Recherche, vide": Scene("recherche"),
    "Recherche": Scene("recherche", "outils.champ.text = 'film'", "outils.champ.text = ''"),
    **{f"Réglages, {s}": Scene("reglages", f"pageReglages.section = '{s}'", "", f"pageReglages.section === '{s}'") for s in SECTIONS},
    "Réglages, fichiers à vérifier": Scene("reglages", "pageReglages.aVerifierOuvert = true", "pageReglages.aVerifierOuvert = false", "pageReglages.aVerifierOuvert"),
    "Raccourcis": Scene("accueil", "aideOuverte = true", "aideOuverte = false", "aideOuverte"),
    **{f"Mire de réglage, étape {n + 1}": Scene("accueil", f"departOuvert = true; mireReglage.aller({n})", "departOuvert = false", f"mireReglage.visible && mireReglage.etape === {n}")
       for n in range(5)},
    **{f"Visite, étape {n + 1}": Scene("accueil", f"visiter('accueil'); visite.aller({n})", "conduiteVisite.quitter()", f"visiteOuverte && visite.etape === {n}") for n in range(7)},
    "Lecture, barre": Scene("Séries", LIRE, RANGER, "habillage.visible"),
    "Lecture, fin des programmes": Scene("Séries", LIRE + "choixFinOuvert = true; titresAvantFin = 3", RANGER, "choixFinOuvert"),
    "Lecture, image et son": Scene("Séries", LIRE + "voletReglages.visible = true", "voletReglages.visible = false; " + RANGER, "voletReglages.visible"),
    "Lecture, à suivre": Scene("Séries", LIRE + "voletSuite.ouvert = true", "voletSuite.ouvert = false; " + RANGER, "voletSuite.ouvert"),
    "Lecture, épisode suivant": Scene("Séries", LIRE + "annoncerEpisode(episodes[1])", "retirerAnnonceEpisode(); " + RANGER, "episodePropose !== ''"),
    "Lecture, sur une chaîne": Scene("Séries", LIRE + "chaineSuivie = { numero: 2, nom: 'Jamais vus', enDirect: true, fin: 1290, ensuite: { titre: 'Marée', debut: 1290 } }", RANGER,
                                     "chaineSuivie.numero === 2"),
    "Attente du film du soir": Scene("chaines", """attente = { chaine: 1, nom: 'Ciné du soir', titre: 'Film 00001', heure: '20 h 50', attente: true, debut: 1250, commence: 1250,
        demain: { titre: 'Film 00002', heure: '20 h 50' } }""", "attente = ({})", "enAttente"),
    "Fin des programmes": Scene("accueil", "finAffichee = true", "finAffichee = false", "finAffichee"),
    "Pas de signal": Scene("Films", "panneLecture = true", "panneLecture = false", "panneLecture"),
    "Musique, barre": Scene("Musique", MUSIQUE, RANGER, "pied.visible", "a"),
    "Qui regarde": Scene("accueil", "bibliotheque.creerProfil('Camille'); bibliotheque.creerProfil('Alex'); relireProfils(); quiRegardeOuvert = true", "quiRegardeOuvert = false",
                         "quiRegardeOuvert"),
}
EN_CANAPE_SEULEMENT = {
    "En écoute": Scene("Musique", MUSIQUE + "enEcoute = true", "enEcoute = false; " + RANGER, "enEcoute", "a"),
}
# Vus et gardés tels quels, par type d'élément et texte français (avec ses trous). Une raison par ligne.
_TITRE = "le titre d'un programme, coupé par la durée de sa case comme dans tout journal de télévision"
TOLERES: dict[tuple[str, str], str] = {
    ("TuileAntenne", "Série 0000"): _TITRE,
    ("LeGuide", "Série 0000"): _TITRE,
    ("PageChaines", "Série 0000"): _TITRE,
    # Une séance de souvenirs et une suite de vidéos courtes sont des programmes comme les autres, nommés par Mire.
    ("TuileAntenne", "Souvenirs mêlés"): _TITRE,
    ("LeGuide", "Souvenirs mêlés"): _TITRE,
    ("PageChaines", "Souvenirs mêlés"): _TITRE,
    ("LeGuide", "vidéos courtes"): _TITRE,
}


# --- La langue de l'essai ---

TRADUITS: dict[str, str] = {}        # texte français -> tel qu'il s'affiche dans l'essai


def rallonger(texte: str, part: float) -> str:
    """Le texte, un tiers plus long. Les mots s'étirent, comme en allemand ; les trous (%1, %n, {saison}) restent."""
    trous = r"%\w|\{\w*\}"
    reste = round(len(re.sub(trous, "", texte)) * part)

    def etirer(mot: re.Match) -> str:
        nonlocal reste
        if re.fullmatch(trous, mot[0]):
            return mot[0]
        ajout = min(reste, -(-len(mot[0]) // 3))
        reste -= ajout
        return mot[0] + mot[0][-1] * ajout

    return re.sub(rf"{trous}|[^\W\d_]{{2,}}", etirer, texte) + TEMOIN


def fabriquer_la_langue(dossier: Path, code: str, part: float) -> None:
    """Les textes de la fausse langue (« part » : leur rallonge) ou d'une vraie, chacun suivi du témoin."""
    sys.path[:0] = [str(ICI.parent / "appli"), str(ICI.parent / "outils")]
    import langues
    dossier.mkdir()
    fausse = code == CODE_DE_LA_FAUSSE
    arbre = ET.parse(ICI.parent / "appli" / "mire" / "langues" / ("mire_fr.ts" if fausse else f"mire_{code}.ts"))
    for message in arbre.iter("message"):
        traduction, original = message.find("translation"), message.findtext("source", "")
        traduction.attrib.pop("type", None)
        formes = traduction.findall("numerusform")
        for forme in formes:
            forme.text = rallonger(forme.text, part)
        if not formes:
            traduction.text = rallonger(original if fausse else traduction.text, part)
            TRADUITS[original] = traduction.text.replace(TEMOIN, "")
    fichier = dossier / f"mire_{code}.ts"
    fichier.write_text(langues.ENTETE + ET.tostring(arbre.getroot(), encoding="unicode"), encoding="utf-8")
    langues.outil_de_qt("lrelease", str(fichier), "-qm", str(fichier.with_suffix(".qm")))


# --- Dans le processus de Mire ---

BLOCS = {"Bouton", "BoutonPicto", "Choix", "Champ", "CroixEffacer", "Interrupteur"}


def type_de(element) -> str:
    return element.metaObject().className().split("_QML")[0]


class Releve:
    """Ce qui déborde dans la fenêtre, telle qu'elle est affichée."""

    def __init__(self, fenetre) -> None:
        from PySide6.QtQml import QQmlEngine
        self.fenetre, self.contexte = fenetre, QQmlEngine.contextForObject(fenetre)
        self.trouves: list[dict] = []
        self.textes = 0
        self.lus: dict[str, list[str]] = {}

    def affiches(self, element, parents: tuple = ()) -> Iterator[tuple]:
        """Chaque élément visible et sa lignée, du plus proche parent au plus lointain."""
        if not element.isVisible() or element.opacity() < 0.05:
            return
        yield element, parents
        for enfant in element.childItems():
            yield from self.affiches(enfant, (element, *parents))

    @staticmethod
    def dans_la_fenetre(element, x: float, y: float, largeur: float, hauteur: float):
        from PySide6.QtCore import QRectF
        return element.mapRectToScene(QRectF(x, y, largeur, hauteur))

    def place_ecrite(self, texte):
        """Le rectangle que les lettres occupent, qui peut dépasser celui de l'élément."""
        from PySide6.QtQml import QQmlExpression
        large, haut = texte.property("contentWidth"), texte.property("contentHeight")
        # Les alignements sont d'un type que Python ne convertit pas ; en JavaScript, ce sont des nombres.
        lu = QQmlExpression(self.contexte, texte, "effectiveHorizontalAlignment + ' ' + verticalAlignment").evaluate()
        a_l_horizontale, a_la_verticale = map(int, str(lu[0] if isinstance(lu, tuple) else lu).split())
        # Gauche 1, droite 2, centre 4 ; haut 32, bas 64, milieu 128.
        x = {2: texte.width() - large, 4: (texte.width() - large) / 2}.get(a_l_horizontale, 0)
        y = {64: texte.height() - haut, 128: (texte.height() - haut) / 2}.get(a_la_verticale, 0)
        return self.dans_la_fenetre(texte, x, y, large, haut)

    @staticmethod
    def est_un_cadre(element) -> bool:
        if not element.inherits("QQuickRectangle"):
            return False
        from PySide6.QtQml import QQmlProperty
        # « border » est un groupe de QML : Python ne le lit pas par property().
        return element.property("color").alphaF() > 0.1 or (QQmlProperty(element, "border.width").read() > 0
                                                            and QQmlProperty(element, "border.color").read().alphaF() > 0.1)

    def part_montree(self, place, parents: tuple):
        """Ce qu'on voit de cette place : une liste qui défile cache ce qui la dépasse, qui ne peut donc couvrir aucun voisin."""
        for parent in parents:
            if parent.inherits("QQuickFlickable") and parent.property("clip"):
                place = place.intersected(self.dans_la_fenetre(parent, 0, 0, parent.width(), parent.height()))
        return place

    def sorties(self, texte, parents: tuple) -> list[str]:
        """De quoi ce texte sort : sa case, la zone qui défile, la fenêtre."""
        ecrit, dehors = self.place_ecrite(texte), []
        for parent in parents:
            place = self.dans_la_fenetre(parent, 0, 0, parent.width(), parent.height())
            if parent.inherits("QQuickFlickable"):
                # Ce qui défile sort en hauteur, c'est son rôle ; en largeur, seulement si la liste défile de côté.
                if parent.property("contentWidth") <= parent.width() + TOLERANCE_PX and (
                        ecrit.left() < place.left() - TOLERANCE_PX or ecrit.right() > place.right() + TOLERANCE_PX):
                    dehors.append("sort de la zone qui défile")
                break
            if self.est_un_cadre(parent) or parent.property("clip"):
                gauche, droite = place.left() - ecrit.left(), ecrit.right() - place.right()
                haut, bas = place.top() - ecrit.top(), ecrit.bottom() - place.bottom()
                pire = max(gauche, droite, haut, bas)
                if pire > TOLERANCE_PX:
                    dehors.append(f"sort de sa case de {pire:.0f} px, en {'largeur' if max(gauche, droite) >= max(haut, bas) else 'hauteur'}")
                break
        defile_de_cote = any(p.inherits("QQuickFlickable") and p.property("contentWidth") > p.width() + TOLERANCE_PX for p in parents)
        if not defile_de_cote and (ecrit.right() > self.fenetre.width() + TOLERANCE_PX or ecrit.left() < -TOLERANCE_PX):
            dehors.append("sort de la fenêtre")
        return dehors

    def relever(self, scene: str) -> None:
        blocs = []
        for element, parents in self.affiches(self.fenetre.contentItem()):
            est_texte = element.inherits("QQuickText")
            if not est_texte and type_de(element) not in BLOCS:
                continue
            contenu = str(element.property("text") if est_texte else element.property("texte") or "")
            if est_texte and not contenu.strip(TEMOIN + " "):
                continue
            fond = next((p for p in parents if self.est_un_cadre(p) or type_de(p) in BLOCS), None)
            place = self.place_ecrite(element) if est_texte else self.dans_la_fenetre(element, 0, 0, element.width(), element.height())
            if est_texte:
                self.lus.setdefault(scene, []).append(contenu)
            blocs.append((element, contenu, fond, self.part_montree(place, parents), parents))
            if not est_texte or TEMOIN not in contenu:
                continue
            self.textes += 1
            torts = self.sorties(element, parents)
            if element.property("truncated"):
                torts.append(f"coupé ({element.width():.0f} px pour {element.property('implicitWidth'):.0f})")
            for tort in torts:
                self.noter(scene, element, contenu, parents, tort)
        for rang, (un, texte_un, fond_un, place_un, parents) in enumerate(blocs):
            for autre, texte_autre, fond_autre, place_autre, _ in blocs[rang + 1:]:
                if fond_un != fond_autre or autre.isAncestorOf(un) or un.isAncestorOf(autre) or TEMOIN not in texte_un + texte_autre:
                    continue
                commun = place_un.intersected(place_autre)
                if commun.width() > 2 * TOLERANCE_PX and commun.height() > 2 * TOLERANCE_PX:
                    self.noter(scene, un, texte_un, parents, f"passe sur « {texte_autre.replace(TEMOIN, '')[:50]} » ({commun.width():.0f} x {commun.height():.0f} px)")

    def noter(self, scene: str, element, texte: str, parents: tuple, tort: str) -> None:
        lignee = [type_de(p) for p in (element, *parents)]
        porteurs = [t for t in lignee if not t.startswith("QQuick")]
        self.trouves.append({"scene": scene, "taille": f"{self.fenetre.width():.0f}x{self.fenetre.height():.0f}", "ou": " < ".join(porteurs[:4]),
                             "texte": texte.replace(TEMOIN, ""), "tort": tort})


def le_releve_voit(fenetre) -> list[str]:
    """Trois débordements fabriqués, que le relevé doit trouver : sans cela, une mesure cassée passerait pour des écrans sans reproche."""
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    composant = QQmlComponent(QQmlEngine.contextForObject(fenetre).engine())
    composant.setData(f"""import QtQuick
Rectangle {{ z: 999; width: 300; height: 200; color: "black"
    Text {{ y: 10; width: 60; elide: Text.ElideRight; text: "{TEMOIN}un texte bien trop long" }}
    Rectangle {{ y: 60; width: 40; height: 30; color: "gray"; Text {{ text: "{TEMOIN}trop large" }} }}
    Text {{ y: 120; text: "{TEMOIN}celui de gauche" }}
    Text {{ x: 20; y: 120; text: "{TEMOIN}celui de droite" }} }}""".encode(), QUrl())
    piege = composant.create()
    piege.setParentItem(fenetre.contentItem())
    releve = Releve(fenetre)
    releve.relever("piège")
    piege.setParentItem(None)
    torts = " ; ".join(t["tort"] for t in releve.trouves if t["ou"] == "")
    return [f"le relevé ne voit pas un texte qui « {mot} »" for mot in ("coupé", "sort de sa case", "passe sur") if mot not in torts]


def dans_mire(canape: bool, scenes: dict[str, Scene]) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QTimer
    from PySide6.QtQml import QQmlExpression
    from PySide6.QtTest import QTest

    from mire import essais_gestes, langue
    from mire.lecteur import LecteurMpv

    langue.DOSSIER, langue.LANGUES = Path(os.environ[VARIABLE_LANGUE]), {**langue.LANGUES, CODE_DE_LA_FAUSSE: "Fausse"}

    def jouer(fenetre) -> None:
        releve, rates = Releve(fenetre), []

        lecteur = fenetre.findChild(LecteurMpv, "lecteur")

        def faire(nom: str, code: str, repos: int = REPOS_MS):
            expression = QQmlExpression(releve.contexte, fenetre, "(function() {" + code + "})()")
            rendu = expression.evaluate()
            if expression.hasError():
                rates.append(f"{nom} : {expression.error().toString()}")
            QTest.qWait(repos)
            return rendu[0] if isinstance(rendu, tuple) else rendu

        def dire_en_lecture(morceau: str) -> None:
            lecteur._chemin = morceau
            lecteur.cheminChanged.emit()

        def regarder(nom: str, scene: Scene) -> None:
            if scene.vue:
                faire(nom, f"aller('{scene.vue}')", PAGE_POSEE_MS if scene.gestes else REPOS_MS)
            if scene.morceau:
                dire_en_lecture(scene.morceau)
            if scene.gestes:
                faire(nom, scene.gestes)
            avant = len(releve.trouves)
            releve.relever(nom)
            if not all(tolerance_de(t) for t in releve.trouves[avant:]):
                # Peut-être pris en pleine animation (la visite glisse d'une étape à l'autre) : seul compte ce qui reste.
                del releve.trouves[avant:]
                QTest.qWait(ANIMATION_MS)
                releve.relever(nom)
            if faire(nom, f"return {scene.temoin}", 0) is not True:
                rates.append(f"{nom} : l'écran annoncé n'est pas ouvert ({scene.temoin})")

        def photographier(nom: str, largeur: int) -> None:
            fichier = re.sub(r"\W+", "_", f"{'canape' if canape else 'bureau'} {largeur} {nom}") + ".png"
            fenetre.grabWindow().save(str(Path(os.environ[VARIABLE_CAPTURES]) / fichier))

        try:
            rates.extend(le_releve_voit(fenetre))
            if os.environ.get(VARIABLE_A_CHAUD):
                for nom, scene in scenes.items():       # les pages se construisent dans la première langue
                    regarder(nom, scene)
                    faire(nom, scene.fin, PAGE_POSEE_MS)
                    dire_en_lecture("")
                releve.trouves.clear()
                releve.lus.clear()
                faire("changer de langue", f"aller('reglages'); langues.choisir('{os.environ[VARIABLE_A_CHAUD]}')", ANIMATION_MS)
            for nom, scene in scenes.items():
                for taille in TAILLES[canape]:
                    fenetre.resize(*taille)
                    regarder(nom, scene)
                    if os.environ.get(VARIABLE_CAPTURES):
                        photographier(nom, taille[0])
                    if scene.fin:
                        faire(nom, scene.fin, PAGE_POSEE_MS)
                    if scene.morceau:
                        dire_en_lecture("")
            print(MARQUE + json.dumps({"trouves": releve.trouves, "textes": releve.textes, "rates": rates}
                                     | ({"lus": releve.lus} if os.environ.get(VARIABLE_TEXTES) else {})), flush=True)
        finally:
            fenetre.close()     # quoi qu'il arrive : Mire laissée ouverte retiendrait l'essai jusqu'à son délai

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: jouer(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


# --- Dans l'essai : lancer Mire et juger ---

def environnement(**variables: str) -> dict[str, str]:
    env = {cle: valeur for cle, valeur in os.environ.items() if not cle.startswith("MIRE_")}
    env |= {"QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1", "PYTHONIOENCODING": "utf-8", **variables}
    env["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
    return env


def scenes_de(canape: bool, seulement: str) -> dict[str, Scene]:
    return {nom: gestes for nom, gestes in {**SCENES, **(EN_CANAPE_SEULEMENT if canape else {})}.items() if seulement in nom}


def jouer_la_part(canape: bool, part: int, seulement: str, dossier: Path, code: str, en_plus: dict[str, str] | None = None, prefixe: str = "") -> dict:
    """Une Mire, sur sa propre copie de la base, pour une scène sur PARTS_PAR_MODE."""
    donnees = dossier / f"{prefixe}{'canape' if canape else 'bureau'}_{part}"
    shutil.copytree(dossier / "base" / "donnees", donnees)
    fichier = donnees / "reglages.json"
    reglages = json.loads(fichier.read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if canape else "non", "depart": "fait", "fiches_en_ligne": False})
    fichier.write_text(json.dumps(reglages), encoding="utf-8")
    fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                          env=environnement(**dict(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_HEURE="21:07", MIRE_JOUR="2026-12-14", MIRE_GESTES="x",
                                            MIRE_LANGUE=code, MIRE_REGION=REGIONS.get(code, "")) | {VARIABLE_LANGUE: str(dossier / "langues"),
                                                                              VARIABLE_FILS: json.dumps([canape, part, seulement]), **(en_plus or {})}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        return {"trouves": [], "textes": 0, "rates": [f"rien n'a été relevé (code {fini.returncode})\n{fini.stderr[-600:]}"]}
    return json.loads(ligne[len(MARQUE):])


def tolerance_de(cas: dict) -> tuple[str, str] | None:
    """La ligne de TOLERES qui couvre ce débordement, s'il y en a une."""
    def est_ce_texte(francais: str) -> bool:
        # Les trous sont remplis à l'écran ; le texte y est en français (--francais, un titre) ou rallongé.
        # « francais » peut n'être qu'un bout de texte, que la table ne connaît pas.
        formes = (francais, TRADUITS.get(francais, francais), rallonger(francais, RALLONGE).replace(TEMOIN, ""))
        return any(re.search(re.sub(r"%\w", ".+", re.escape(forme)), cas["texte"]) for forme in formes)

    return next((cle for cle in TOLERES if cle[0] in cas["ou"].split(" < ") and est_ce_texte(cle[1])), None)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    seulement = sys.argv[sys.argv.index("--seul") + 1] if "--seul" in sys.argv else ""
    if "--captures" in sys.argv:
        captures = Path(sys.argv[sys.argv.index("--captures") + 1]).resolve()
        captures.mkdir(parents=True, exist_ok=True)
        os.environ[VARIABLE_CAPTURES] = str(captures)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        code = sys.argv[sys.argv.index("--langue") + 1] if "--langue" in sys.argv else CODE_DE_LA_FAUSSE
        fabriquer_la_langue(dossier / "langues", code, RALLONGE if code == CODE_DE_LA_FAUSSE and "--francais" not in sys.argv else 0)
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", FACTEUR_BASE],
                       check=True, capture_output=True, timeout=DELAI_MAX_S, env=environnement())
        parts = [(canape, part) for canape in (False, True) for part in range(PARTS_PAR_MODE)]
        with ThreadPoolExecutor(min(len(parts), os.cpu_count() or 1)) as groupe:
            releves = list(groupe.map(lambda p: jouer_la_part(*p, seulement, dossier, code), parts))
    # Le même texte au même endroit ne compte qu'une fois, avec les tailles et les scènes où il déborde.
    cas: dict[tuple, dict] = {}
    servies: set[tuple[str, str]] = set()
    for (canape, _), releve in zip(parts, releves, strict=True):
        for t in releve["trouves"]:
            tolerance = tolerance_de(t)
            if tolerance:
                servies.add(tolerance)
            else:
                vu = cas.setdefault((canape, t["ou"], t["texte"], re.sub(r"\d+", "", t["tort"])), t | {"ou_ca": []})
                vu["ou_ca"].append(f"{t['scene']} {t['taille']}")
    rates = [f"{'Canapé' if p[0] else 'Bureau'} : {r}" for p, releve in zip(parts, releves, strict=True) for r in releve["rates"]]
    for (canape, *_), c in sorted(cas.items(), key=lambda e: (e[0][0], e[1]["scene"])):
        print(f"ÉCHEC : {'Canapé' if canape else 'Bureau'}, {c['scene']} : « {c['texte'][:90]} » {c['tort']}   [{c['ou']}] {len(c['ou_ca'])} fois, dont {c['ou_ca'][0]}")
    for r in rates:
        print("ÉCHEC : la scène n'a pas joué :", r)
    if not seulement and "--francais" not in sys.argv and code == CODE_DE_LA_FAUSSE:
        for type_qml, francais in sorted(TOLERES.keys() - servies):
            print(f"À retirer de TOLERES, plus rien n'y déborde : {type_qml}, « {francais} »")
    textes = sum(r["textes"] for r in releves)
    if not textes:
        print("ÉCHEC : aucun texte traduit n'a été vu, le relevé ne prouve rien")
    print(f"Débordements : {textes} textes regardés, {len(cas)} à revoir, {len(servies)} connus.")
    return 1 if cas or rates or not textes else 0


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        en_canape, rang, mot = json.loads(os.environ[VARIABLE_FILS])
        toutes = scenes_de(en_canape, mot)
        dans_mire(en_canape, {nom: toutes[nom] for nom in list(toutes)[rang::PARTS_PAR_MODE]})
    else:
        sys.exit(main())
