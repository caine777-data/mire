"""
Essai de Mire au clavier seul (audit d'ergonomie 0.96.1), dans la vraie appli.

- sous chacun des sept panneaux, Tab n'atteint pas la page cachée, et le focus y revient à la fermeture (I1) ;
- un film trouvé par la recherche ouvre sa page, et la quitter rend la carte trouvée (I5) ;
- Droite depuis la colonne entre dans la page, Ctrl+F va au champ de recherche (I12) ;
- la barre du lecteur ne se cache pas sous le focus (I13).

Le banc (lancer Mire sans fenêtre visible, une fois par scène) est celui de test_finitions.py.
Lancement : python test_clavier_seul.py [scène]   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
from collections.abc import Callable, Iterator

from test_finitions import GRANDE, SALON, VARIABLE_SCENE, Banc, dans_mire, main

REPOS_TOUCHE_MS = 40
TABS = 14           # plus que de boutons dans le plus fourni des panneaux
DELAI_BARRE_MS = 3000       # habillage : la barre s'efface après ce délai sans geste

# Ce qui ouvre et ferme chaque panneau, la page où il s'ouvre, et s'il laisse cette page en place.
PANNEAUX: dict[str, tuple[str, str, str, bool]] = {
    "réglages de départ": ("Films", "departOuvert = true", "fermerDepart()", False),
    "« Qui regarde ? »": ("Films", "quiRegardeOuvert = true", "changerProfil(profil.id)", True),
    "cartouche": ("Films", "ouvrirCartouche(pageRayon.grille.currentItem.model.chemin, pageRayon.grille.currentItem)", "cartouche.fermer()", True),
    "Guide": ("chaines", "ouvrirGuide()", "fermerGuide()", True),
    "ajout d'une radio": ("chaines", "panneauRadio.ouvrir()", "panneauRadio.fermer()", True),
    "fin des programmes": ("Films", "finAffichee = true", "resterEncore()", True),
    "fiche F1": ("Films", "aideOuverte = true", "aideOuverte = false", True),
}


def touche(banc: Banc, nom: str, ctrl: bool = False, fois: int = 1) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    for _ in range(fois):
        QTest.keyClick(banc.fenetre, getattr(Qt, f"Key_{nom}"), Qt.ControlModifier if ctrl else Qt.NoModifier)
        QTest.qWait(REPOS_TOUCHE_MS)


def focus_dans(banc: Banc, racine: str) -> bool:
    """Vrai si l'élément qui a le clavier est à l'écran, et dans cet ensemble."""
    element, ensemble = banc.fenetre.activeFocusItem(), banc.dire(racine, 0)
    if element is None or not element.isVisible():
        return False
    while element is not None and element != ensemble:
        element = element.parentItem()
    return element is not None


def panneaux(banc: Banc, noms: tuple[str, ...]) -> Iterator[tuple[str, bool]]:
    canape = banc.dire("Jetons.canape")
    for nom in noms:
        vue, ouvrir, fermer, reste = PANNEAUX[nom]
        banc.dire(f"aller('{vue}')")
        banc.dire("entrerContenu()")
        quitte = banc.fenetre.activeFocusItem()
        banc.dire(ouvrir)
        dessous = set()
        for sens in ("Tab",) * TABS + ("Backtab",) * TABS:
            touche(banc, sens)
            if focus_dans(banc, "appli"):
                dessous.add(banc.fenetre.activeFocusItem().metaObject().className().split("_QML")[0])
        yield f"{nom} : Tab ne va pas sur la page cachée ({', '.join(sorted(dessous)) or 'jamais'})", not dessous
        banc.dire(fermer)
        banc.dire("0")
        actif = banc.fenetre.activeFocusItem()
        yield f"{nom} fermé : le focus est à l'écran", actif is not None and actif.isVisible() and actif.isEnabled()
        if canape or reste:
            yield f"{nom} fermé : il est sur la page", focus_dans(banc, "appli")
        if reste and not canape:
            yield f"{nom} fermé : l'élément quitté l'a repris", actif == quitte
        touche(banc, "Tab")
        yield f"{nom} fermé : Tab parcourt la page", focus_dans(banc, "appli")


def premiers_panneaux(banc: Banc) -> Iterator[tuple[str, bool]]:
    return panneaux(banc, tuple(PANNEAUX)[:4])


def derniers_panneaux(banc: Banc) -> Iterator[tuple[str, bool]]:
    return panneaux(banc, tuple(PANNEAUX)[4:])


def fiche_par_dessus(banc: Banc) -> Iterator[tuple[str, bool]]:
    """La fiche F1 s'ouvre aussi sur le Guide et sur la vidéo."""
    banc.dire("ouvrirGuide()")
    touche(banc, "F1")
    touche(banc, "Tab", fois=3)
    yield "sur le Guide : la fiche garde le clavier", banc.dire("aideOuverte") and not focus_dans(banc, "leGuide")
    touche(banc, "Escape")
    yield "Échap ferme la fiche, pas le Guide, qui reprend le clavier", banc.dire("!aideOuverte && guideOuvert") and focus_dans(banc, "leGuide")
    banc.dire("fermerGuide()")
    banc.dire("enCours = { titre: 'x', genre: 'video' }; videoOuverte = true")
    touche(banc, "F1")
    touche(banc, "Tab", fois=5)
    yield "sur la vidéo : Tab n'atteint pas la barre du lecteur", banc.dire("aideOuverte") and not focus_dans(banc, "habillage")
    touche(banc, "F1")
    yield "F1 la referme, la vidéo reste", banc.dire("!aideOuverte && videoOuverte")
    banc.dire("videoOuverte = false")


def colonne(banc: Banc) -> Iterator[tuple[str, bool]]:
    for vue in ("accueil", "Films", "Séries", "Musique", "playlists", "chaines", "reglages"):
        banc.dire(f"aller('{vue}')")
        banc.dire("focusRail()")
        touche(banc, "Right")
        yield f"{vue} : Droite entre dans la page", focus_dans(banc, "contenu")
    banc.dire("rail.entreeCategorie.ouvrirSaisie()")
    touche(banc, "A")
    touche(banc, "Right", fois=2)
    yield "Droite dans le nom d'une catégorie reste dans son champ", focus_dans(banc, "rail") and banc.dire("rail.entreeCategorie.saisieOuverte")


def ctrl_f(banc: Banc) -> Iterator[tuple[str, bool]]:
    banc.dire("aller('Films')")
    banc.dire("outils.champ.text = 'film'; entrerContenu()")
    touche(banc, "F", ctrl=True)
    yield "Ctrl+F va au champ de recherche, son texte sélectionné", banc.dire("outils.champ.activeFocus && outils.champ.selectedText === 'film'")
    yield "sans quitter la page", banc.dire("vue") == "Films"
    for nom, ouvrir, fermer in (("un cartouche", *PANNEAUX["cartouche"][1:3]), ("la fiche F1", *PANNEAUX["fiche F1"][1:3]),
                                ("la vidéo", "videoOuverte = true", "videoOuverte = false")):
        banc.dire("entrerContenu()")
        banc.dire(ouvrir)
        touche(banc, "F", ctrl=True)
        yield f"sous {nom}, Ctrl+F ne fait rien", not banc.dire("outils.champ.activeFocus")
        banc.dire(fermer)


def lecteur(banc: Banc) -> Iterator[tuple[str, bool]]:
    from PySide6.QtTest import QTest
    banc.dire("enCours = { titre: 'x', genre: 'video' }; videoOuverte = true")
    QTest.qWait(DELAI_BARRE_MS + 500)
    yield "la barre s'est effacée", not banc.dire("habillage.montre")
    touche(banc, "Tab")
    yield "barre cachée : Tab la ramène", banc.dire("habillage.montre") and focus_dans(banc, "habillage")
    for nom in ("Tab", "Backtab", "Control", "Tab"):
        QTest.qWait(DELAI_BARRE_MS * 2 // 3)
        touche(banc, nom)
    yield "chaque touche relance son délai", banc.dire("habillage.montre")
    bouton = banc.fenetre.activeFocusItem()
    QTest.qWait(DELAI_BARRE_MS + 500)
    yield "sans geste, elle s'efface toujours", not banc.dire("habillage.montre")
    yield "effacée, aucun de ses boutons ne garde le clavier", not focus_dans(banc, "habillage") and banc.fenetre.activeFocusItem() != bouton
    touche(banc, "Tab")
    yield "Tab la ramène sur le bouton quitté", banc.dire("habillage.montre") and banc.fenetre.activeFocusItem() == bouton
    QTest.qWait(DELAI_BARRE_MS + 500)
    touche(banc, "Control")
    yield "une touche sans rapport ne la ramène pas", not banc.dire("habillage.montre")


def lecteur_canape(banc: Banc) -> Iterator[tuple[str, bool]]:
    banc.dire("enCours = { titre: 'x', genre: 'video' }; videoOuverte = true; prendreBarre(null)")
    yield "la barre est appelée", banc.dire("habillage.montre && habillage.barreEnMain")
    touche(banc, "Backspace")
    yield "Retour la range, et elle ne revient pas au relâchement", banc.dire("videoOuverte && !habillage.montre")


def recherche(banc: Banc) -> Iterator[tuple[str, bool]]:
    banc.dire("outils.champ.text = '1'; outils.champ.text = '01'; aller('recherche')")
    banc.dire("pageRayon.resultats.entrer()")
    rang = {"Films": -1, "Vidéos perso": -1}
    rayons = banc.dire("pageRayon.resultats.rangees.map(r => r.rayon).join('|')").split("|")
    for rayon in rang:
        rang[rayon] = rayons.index(rayon)
    banc.dire(f"pageRayon.resultats.entrerDans(pageRayon.resultats.listes()[{rang['Films']}])")
    touche(banc, "Right", fois=2)
    chemin, avant = banc.dire("activeFocusItem.chemin"), banc.dire("pageRayon.resultats.contentY")
    touche(banc, "Return")
    yield "un film trouvé ouvre sa page, sans se lancer", banc.dire("ficheOuverte") == chemin and not banc.dire("videoOuverte || panneLecture")
    yield "elle dit où l'on revient", banc.dire("ficheTitre.retour") == "Recherche"
    touche(banc, "Escape")
    yield "Échap rend les résultats", banc.dire("ficheOuverte === '' && vue === 'recherche' && pageRayon.resultats.visible")
    yield "sur la carte du film", focus_dans(banc, "pageRayon.resultats") and banc.dire("activeFocusItem.chemin") == chemin
    yield "sans avoir défilé", abs(banc.dire("pageRayon.resultats.contentY") - avant) < 1
    banc.dire(f"pageRayon.resultats.entrerDans(pageRayon.resultats.listes()[{rang['Vidéos perso']}])")
    touche(banc, "Return")
    yield "une vidéo perso, qui n'a pas de page, se lance", banc.dire("ficheOuverte === '' && (videoOuverte || panneLecture)")


SCENES: dict[str, tuple[Callable, bool, tuple[int, int]]] = {
    "premiers panneaux, Bureau": (premiers_panneaux, False, GRANDE), "premiers panneaux, Canapé": (premiers_panneaux, True, SALON),
    "derniers panneaux, Bureau": (derniers_panneaux, False, GRANDE), "derniers panneaux, Canapé": (derniers_panneaux, True, SALON),
    "fiche F1 par-dessus, Bureau": (fiche_par_dessus, False, GRANDE), "fiche F1 par-dessus, Canapé": (fiche_par_dessus, True, SALON),
    "colonne, Bureau": (colonne, False, GRANDE), "colonne, Canapé": (colonne, True, SALON),
    "Ctrl+F, Bureau": (ctrl_f, False, GRANDE), "Ctrl+F, Canapé": (ctrl_f, True, SALON),
    "lecteur, Bureau": (lecteur, False, GRANDE), "lecteur, Canapé": (lecteur_canape, True, SALON),
    "recherche, Bureau": (recherche, False, GRANDE), "recherche, Canapé": (recherche, True, SALON),
}

if __name__ == "__main__":
    if os.environ.get(VARIABLE_SCENE):
        dans_mire(os.environ[VARIABLE_SCENE], SCENES)
    else:
        sys.exit(main(SCENES, __file__))
