"""
Essai : en Canapé, l'en-tête d'un rayon s'efface quand on descend, et « Qui regarde ? » tient à six (maquettes du lot 5, P1 et C5).

Vraies touches, Mire lancée sans fenêtre visible sur une base factice : l'en-tête part à la deuxième rangée et revient à la
première, la rangée choisie reste calée en haut, Retour remonte avant de sortir, la place est gardée au retour d'une fiche,
et rien de caché ne prend le focus ni les clics. Au Bureau, l'en-tête ne bouge jamais.

Lancement : python test_entete_canape.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from test_debordements import DELAI_MAX_S, DEPART_MS, FACTEUR_BASE, ICI, LANCEUR, environnement

VARIABLE_FILS = "ESSAI_ENTETE"
MARQUE = "ENTETE "
MODES = ("canape", "bureau")
ATTENTE_MS = 120            # le temps qu'un geste soit pris ; puis on attend que plus rien ne glisse
IMMOBILE_MS = 60            # deux lectures égales à cet écart : le glissement est fini
GLISSEMENT_MAX_MS = 3000    # 200 ms sur un poste libre, bien plus sur une machine chargée
PARTS_DE_SERIE = 12
# Au passage du Bureau au Canapé, déjà là en 0.97.1 et sans rapport avec l'en-tête : à retirer d'ici quand ce sera corrigé.
PLAINTE_CONNUE = 'Cartouche.qml:256:13: QML QQuickFlickable: Binding loop detected for property "height"'
RAFALE = 6                  # appuis enchaînés sans attendre, comme une touche tenue
TOLERANCE_PX = 1.5

# Écart entre la rangée choisie et le haut de la grille : 0 quand elle est calée, sauf en fin de liste.
ECART = """(() => { const g = pageRayon.grille
    const fin = g.contentY + g.height >= g.originY + g.contentHeight - 2
    return fin ? 0 : g.currentItem.y - g.contentY })()"""
CARTE_VISIBLE = """(() => { const g = pageRayon.grille, y = g.currentItem.y - g.contentY
    return y > -2 && y + g.cellHeight <= g.height + 2 })()"""
# La ligne « Films · 37 » : le premier enfant de l'élément posé entre le champ et le bouton « Bureau ».
REPERES_VISIBLES = "outils.children[1].children[0].visible"
PROFILS = """[['Camille', true], ['Alex', false], ['Louise', false], ['Papi Jean', false], ['Nour', false], ['Zoé', false]]
    .map((p, i) => ({ id: i + 1, nom: p[0], actif: p[1], enfant: %s }))"""


def dans_mire(mode: str) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QPointF, Qt, QTimer
    from PySide6.QtQml import QQmlExpression, qmlContext
    from PySide6.QtTest import QTest

    from mire import essais_gestes

    def jouer(fenetre) -> None:
        vus: dict[str, bool] = {}

        def immobile() -> None:
            avant, reste = None, GLISSEMENT_MAX_MS
            while reste > 0:
                ici = QQmlExpression(qmlContext(fenetre), fenetre, "pageRayon.grille.contentY + ' ' + pageRayon.retrait").evaluate()
                # Après une grosse mise en page, l'animation peut n'être pas encore partie : l'en-tête doit être arrivé où il va.
                if ici == avant and lire("pageRayon.retrait === (pageRayon.enTeteRetire ? 1 : 0)"):
                    return
                avant, reste = ici, reste - IMMOBILE_MS
                QTest.qWait(IMMOBILE_MS)

        def dire(script: str, attente: int = ATTENTE_MS):
            expression = QQmlExpression(qmlContext(fenetre), fenetre, script)
            valeur = expression.evaluate()
            if expression.hasError():
                raise RuntimeError(expression.error().toString())
            if attente:
                QTest.qWait(attente)
                immobile()
            return valeur[0] if isinstance(valeur, tuple) else valeur

        def lire(script: str):
            return dire(script, 0)

        def touche(une, fois: int = 1, attente: int = ATTENTE_MS) -> None:
            for _ in range(fois):
                QTest.keyClick(fenetre, une)
                QTest.qWait(attente)
            immobile()

        def range_() -> bool:
            return lire("pageRayon.enTeteRetire") and lire("pageRayon.retrait") == 1

        def en_place() -> bool:
            return not lire("pageRayon.enTeteRetire") and lire("pageRayon.retrait") == 0

        def calee() -> bool:
            return abs(lire(ECART)) <= TOLERANCE_PX

        def entrer(rayon: str) -> None:
            dire(f"aller('{rayon}')")
            dire("entrerContenu()")

        def champ() -> tuple:
            c = fenetre_champ()
            coin = c.mapToItem(None, QPointF(0, 0))
            return coin.x(), coin.y(), c.width(), c.height()

        def fenetre_champ():
            return lire("outils.champ")

        def descendre_et_remonter() -> None:
            entrer("Films")
            avant = champ()
            vus["première rangée : l'en-tête est en place"] = en_place()
            touche(Qt.Key_Down)
            vus["deuxième rangée : il s'efface"] = range_()
            vus["la rangée choisie est calée en haut"] = calee() and lire("pageRayon.grille.rangee") == 1
            vus["la barre d'outils dit le rayon à sa place"] = lire(REPERES_VISIBLES)
            vus["le champ de recherche n'a pas bougé"] = champ() == avant
            touche(Qt.Key_Down, RAFALE, 15)
            vus["après une rafale, la carte choisie est entière à l'écran"] = lire(CARTE_VISIBLE) and calee()
            touche(Qt.Key_Up, lire("pageRayon.grille.rangee"), 15)
            vus["de retour en haut, l'en-tête revient et la carte se voit"] = en_place() and lire(CARTE_VISIBLE) and lire("pageRayon.grille.activeFocus")
            touche(Qt.Key_Up)
            vus["Haut mène alors aux filtres"] = not lire("pageRayon.grille.activeFocus") and lire("activeFocusItem.enabled && activeFocusItem.visible")

        def retour_en_deux_temps() -> None:
            entrer("Films")
            touche(Qt.Key_Down, 3)
            touche(Qt.Key_Backspace)
            vus["Retour remonte d'abord en haut du rayon"] = en_place() and lire("pageRayon.grille.currentIndex") == 0 and lire("pageRayon.grille.activeFocus")
            touche(Qt.Key_Backspace)
            vus["puis mène à la colonne"] = not lire("pageRayon.grille.activeFocus") and lire("activeFocusItem.actif === true")

        def garder_sa_place() -> None:
            entrer("Films")
            touche(Qt.Key_Down, 3)
            etat = "pageRayon.grille.currentIndex + ' ' + Math.round(pageRayon.grille.contentY) + ' ' + pageRayon.grille.width"
            quitte = lire(etat)
            dire("ouvrirFicheDe(pageRayon.grille.currentItem.model.chemin, 'Films')")
            ouverte = lire("ficheOuverte") != ""
            vus["fiche ouverte, la barre d'outils ne dit plus le rayon"] = not lire(REPERES_VISIBLES)
            dire("fermerFiche()", 0)        # sans attendre : la page ne doit pas défiler sous les yeux
            vus["au retour d'une fiche, même carte, même place, en-tête rangé"] = ouverte and lire(etat) == quitte and range_()
            dire("videoOuverte = true")
            dire("arreterLecture()")
            vus["au retour d'une vidéo aussi"] = lire(etat) == quitte and range_()

        def rien_de_cache() -> None:
            entrer("Films")
            touche(Qt.Key_Down, 2)
            dire("outils.boutonCanape.forceActiveFocus()")
            touche(Qt.Key_Down)
            vus["Bas depuis « Bureau » rend la grille, pas un bouton caché"] = lire("pageRayon.grille.activeFocus")
            vus["les boutons cachés ne répondent plus"] = not lire("pageRayon.boutonDossier.enabled || pageRayon.barreFiltres.enabled || pageRayon.onglets.enabled")
            dire("conduiteVisite.preparer('dossier')")
            vus["la visite guidée retrouve l'en-tête"] = en_place()
            touche(Qt.Key_Down, 2)
            dire("aller('Séries')")
            vus["un autre rayon s'ouvre à son début, en-tête en place"] = en_place() and lire("pageRayon.grille.currentIndex") <= 0

        def ouvrir_et_revenir() -> None:
            """Une série, un album ouverts d'une rangée basse gardent leur en-tête ; Retour rend la carte quittée."""
            for rayon, ouvert in (("Séries", "serieOuverte"), ("Musique", "albumOuvert")):
                entrer(rayon)
                touche(Qt.Key_Down, 2)
                quittee = lire("pageRayon.grille.currentIndex")
                basse = lire("pageRayon.grille.rangee") > 0
                touche(Qt.Key_Return)
                vus[f"{rayon} : ouvrir depuis le bas montre l'en-tête"] = basse and lire(ouvert) != "" and en_place()
                touche(Qt.Key_Backspace)
                vus[f"{rayon} : Retour rend la carte quittée, visible, en-tête rangé"] = (
                    lire(ouvert) == "" and lire("pageRayon.grille.currentIndex") == quittee and range_() and lire(CARTE_VISIBLE))

        def changer_de_mode() -> None:
            entrer("Films")
            touche(Qt.Key_Down, 3)
            dire("Jetons.canape = false")
            vus["passer au Bureau rend l'en-tête"] = en_place() and lire("pageRayon.boutonDossier.enabled")
            dire("Jetons.canape = true")
            vus["revenir au Canapé cale la rangée de la carte choisie"] = range_() and lire(CARTE_VISIBLE) and calee()

        def lettres() -> None:
            entrer("Films")
            touche(Qt.Key_Right, lire("Math.floor(pageRayon.grille.width / pageRayon.grille.cellWidth)"))
            vus["Droite, en bout de rangée, prend la réglette"] = not lire("pageRayon.grille.activeFocus")
            touche(Qt.Key_Down, 2)
            vus["un saut de lettre cale la rangée et range l'en-tête"] = calee() and lire(CARTE_VISIBLE) and range_() and lire(
                "bibliotheque.lettres().find(l => l.lettre === pageRayon.lettreChoisie).rang === pageRayon.grille.currentIndex")
            touche(Qt.Key_Backspace)
            vus["Retour dans la réglette rend la carte de départ, visible"] = lire("pageRayon.grille.activeFocus") and lire(CARTE_VISIBLE) and en_place()

        def musique() -> None:
            entrer("Musique")
            haut = lire("pageRayon.grille.originY")
            touche(Qt.Key_Down)
            touche(Qt.Key_Up)
            vus["Musique : la première rangée remontre les stations"] = en_place() and (haut == 0 or lire("pageRayon.grille.contentY") < 0)

        def frise() -> None:
            dire("aller('Vidéos perso'); afficherPerso('frise')")
            dire("entrerContenu()")
            vus["frise : l'en-tête est là à l'arrivée"] = en_place()
            touche(Qt.Key_Down, 4)
            vus["frise : il s'efface en descendant, l'année le remplace"] = range_() and str(lire("pageRayon.reperes")).isdigit()
            touche(Qt.Key_Backspace)
            vus["frise : Retour remonte au début"] = en_place() and lire("pageRayon.frisePerso.aLeFocus")
            dire("afficherPerso('grille')")

        def qui_regarde() -> None:
            hauteur = "quiRegarde.children[2].y + ' ' + quiRegarde.children[2].height"
            dire("aller('accueil')")
            dire(f"profils = {PROFILS % 'false'}; quiRegardeOuvert = true")
            vus["six profils tiennent sur une rangée"] = lire("6 * quiRegarde.cote + 5 * quiRegarde.ecartCases <= quiRegarde.width - 2 * marge + 1")
            touche(Qt.Key_Right, 5)
            vus["Droite mène jusqu'au sixième"] = lire("activeFocusItem.modelData.nom") == "Zoé"
            dire("quiRegarde.rendezVous = ({ titre: 'Un film', surtitre: 'Ce soir', detail: '2 h' })")
            avec = lire(hauteur)
            dire("quiRegarde.rendezVous = ({})")
            vus["les cases ne bougent pas quand le film du soir arrive"] = lire(hauteur) == avec
            dire(f"profils = {PROFILS % 'i === 2'}")
            vus["aucun titre de film dès qu'un profil enfant existe"] = lire("quiRegarde.unEnfant && quiRegarde.rendezVous.titre === undefined")
            dire("quiRegardeOuvert = false; relireProfils()")

        def au_bureau() -> None:
            entrer("Films")
            dire("pageRayon.grille.forceActiveFocus()")
            touche(Qt.Key_Down, 3)
            vus["au Bureau, l'en-tête reste"] = lire("pageRayon.grille.rangee") > 0 and en_place() and lire("pageRayon.boutonDossier.enabled")

        parties = (au_bureau,) if mode == "bureau" else (descendre_et_remonter, retour_en_deux_temps, garder_sa_place, rien_de_cache, ouvrir_et_revenir, lettres, musique, frise, changer_de_mode, qui_regarde)
        try:
            fenetre.resize(1920, 1080)
            for partie in parties:
                try:
                    partie()
                except Exception as erreur:         # une partie en panne n'empêche pas de jouer les autres
                    vus[f"{partie.__name__} : {type(erreur).__name__} {erreur}"] = False
        finally:
            print(MARQUE + json.dumps({quoi: bool(juste) for quoi, juste in vus.items()}), flush=True)
            fenetre.close()

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: jouer(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


def jouer_un_mode(mode: str, base: Path) -> tuple[dict[str, bool], str]:
    donnees = base.parent / mode
    shutil.copytree(base, donnees)
    # La base factice nomme tous ses films « Film 00001 » : la réglette des lettres ne se montrerait pas.
    base_copiee = sqlite3.connect(donnees / "mire.sqlite")
    with base_copiee:
        base_copiee.execute("UPDATE medias SET titre = char(65 + rowid * 4 / (SELECT max(rowid) FROM medias WHERE rayon = 'Films')) || ' ' || titre, "
                            "titre_fiche = '' WHERE rayon = 'Films'")
        # Et trop peu de séries pour faire deux rangées : chacune est partagée en plusieurs.
        base_copiee.execute("UPDATE medias SET serie = serie || ' ' || (rowid % ?) WHERE rayon = 'Séries'", (PARTS_DE_SERIE,))
    base_copiee.close()
    fichier = donnees / "reglages.json"
    reglages = json.loads(fichier.read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if mode == "canape" else "non", "depart": "fait", "fiches_en_ligne": False,
                                               "decouvrir": "fait"})
    fichier.write_text(json.dumps(reglages), encoding="utf-8")
    fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                          env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_HEURE="21:07", MIRE_JOUR="2026-12-14", MIRE_GESTES="x",
                                            MIRE_LANGUE="fr", **{VARIABLE_FILS: mode}))
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        return {f"{mode} : rien n'a été relevé (code {fini.returncode})": False}, fini.stderr[-1500:]
    plaintes = [p for p in fini.stderr.splitlines() if ".qml:" in p and PLAINTE_CONNUE not in p]
    return {**json.loads(ligne[len(MARQUE):]), f"{mode} : aucune plainte du QML": not plaintes}, "\n".join(plaintes[:5])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    vus: dict[str, bool] = {}
    details = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), nom, "--facteur", FACTEUR_BASE], check=True, capture_output=True,
                       timeout=DELAI_MAX_S, env=environnement())
        # L'un après l'autre : les contrôles attendent des glissés de 200 ms, qu'une machine chargée ferait durer.
        for mode in MODES:
            controles, detail = jouer_un_mode(mode, Path(nom) / "donnees")
            vus |= controles
            details.append(detail)
    for quoi, juste in vus.items():
        print(f"  {'ok    ' if juste else 'ÉCHEC '} {quoi}")
    print("\n".join(filter(None, details)))
    print(f"{sum(vus.values())} contrôles réussis sur {len(vus)}.")
    return 0 if all(vus.values()) else 1


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        dans_mire(os.environ[VARIABLE_FILS])
    else:
        sys.exit(main())
