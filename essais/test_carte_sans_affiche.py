"""
Essai : la carte d'un titre sans affiche (Carte.qml et SansAffiche.qml), prise seule, sans ouvrir Mire.

Le titre n'est écrit qu'une fois, en grand dans la case ; l'année ou « S2 É4 » y figure aussi et quitte la légende.
Un titre long ou un mot large y tient entier. Une affiche, même arrivée en retard, garde la légende ordinaire.

Lancement : python test_carte_sans_affiche.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Property, QObject  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtQuick import QQuickItem  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

DOSSIER_QML = Path(__file__).parent.parent / "appli" / "mire" / "qml"
CHARGEMENT_MS = 250
H, MIN = 3600, 60
RESULTATS: list[bool] = []


def controler(libelle: str, obtenu, attendu=True) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    print(f"  {'ok    ' if reussi else 'ÉCHEC '} {libelle}" + ("" if reussi else f"\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}"))


class Application(QObject):
    mouvementReduit = Property(bool, lambda _soi: True, constant=True)  # noqa: N815  (nom lu par le QML)


def ecrits(carte: QQuickItem) -> tuple[str, str, str, str]:
    """Ce qui se lit sur la carte : mention et titre dans la case, puis les deux lignes de légende. Vide si caché."""
    def lu(nom: str) -> str:
        element = carte.findChild(QQuickItem, nom)
        return element.property("text") if element.isVisible() else ""
    return lu("mention"), lu("titreAffiche"), lu("legendeTitre"), lu("legendePrecision")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    appli = QGuiApplication(sys.argv)  # noqa: F841
    plaintes: list[str] = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        affiche = Path(dossier) / "affiche.png"
        image = QImage(40, 60, QImage.Format.Format_RGB32)
        image.fill(QColor("#336699"))
        image.save(str(affiche))
        page = Path(dossier) / "essai.qml"
        page.write_text(f"""import QtQuick
import "{DOSSIER_QML.as_uri()}"
Window {{
    visible: true; width: 600; height: 500
    property bool canape: false
    onCanapeChanged: Jetons.canape = canape
    Carte {{
        objectName: "carte"
        chemin: "x"; titre: ""; sousTitre: ""; rayon: "Films"; genre: "video"; avance: 0; vu: false; vignette: ""; duree: 0; index: 0
        serie: ""; repere: ""; titreEpisode: ""; sousTitreCourt: ""; aVersions: false
    }}
}}""", encoding="utf-8")
        moteur = QQmlApplicationEngine()
        moteur.warnings.connect(lambda avis: plaintes.extend(a.toString() for a in avis))
        application = Application()
        moteur.rootContext().setContextProperty("application", application)
        moteur.load(str(page))
        if not moteur.rootObjects():
            print("\n".join(plaintes))
            return 1
        fenetre = moteur.rootObjects()[0]
        carte = fenetre.findChild(QQuickItem, "carte")
        repos = {"titre": "", "sousTitre": "", "rayon": "Films", "genre": "video", "avance": 0, "vignette": "", "duree": 0, "serie": "", "repere": "",
                 "titreEpisode": "", "sousTitreCourt": "", "aVersions": False,
                 "paysage": False, "largeur": 150}

        def montrer(**proprietes) -> tuple[str, str, str, str]:
            for nom, valeur in (repos | proprietes).items():
                carte.setProperty(nom, valeur)
            QTest.qWait(CHARGEMENT_MS if proprietes.get("vignette") else 20)
            return ecrits(carte)

        film = {"titre": "Le Verger des ombres", "sousTitre": "1982", "duree": 1 * H + 57 * MIN}
        episode = {"titre": "Crue", "titreEpisode": "Crue", "serie": "Rivière basse", "repere": "S2 É4", "rayon": "Séries", "sousTitre": "Rivière basse", "duree": 52 * MIN}
        controler("film : titre et année dans la case, durée seule dessous", montrer(**film), ("1982", film["titre"], "", "1 h 57"))
        controler("film commencé : le reste", montrer(**film, avance=0.5), ("1982", film["titre"], "", "reste 59 min"))
        controler("film à versions : « 3 versions » demeure", montrer(**film | {"sousTitre": "1982 · 3 versions", "aVersions": True}), ("1982", film["titre"], "", "3 versions"))
        controler("film sans année", montrer(titre="Sans date", duree=88 * MIN), ("", "Sans date", "", "1 h 28"))
        controler("titre fait d'une année : l'année seule ne s'efface pas", montrer(titre="1917", sousTitre="2019", duree=H), ("2019", "1917", "", "1 h 00"))
        controler("vidéo perso : son dossier n'est pas pris pour une année", montrer(titre="Plage", sousTitre="2018 été", rayon="Vidéos perso", duree=MIN),
                  ("", "Plage", "", "2018 été · 1 min"))
        controler("épisode : la série et son repère dans la case", montrer(**episode), ("S2 É4", "Rivière basse", "", "Crue · 52 min"))
        sans_titre = episode | {"titre": "Saison 2 · Épisode 4", "titreEpisode": ""}
        controler("épisode sans titre : le repère suffit", montrer(**sans_titre), ("S2 É4", "Rivière basse", "", "52 min"))
        controler("saga", montrer(titre="Les Marées de fer", sousTitre="2 films · 1 vu", genre="saga"), ("", "Les Marées de fer", "", "2 films · 1 vu"))
        controler("série entière", montrer(titre="Sémaphore", sousTitre="1 saison", genre="serie", rayon="Séries"), ("", "Sémaphore", "", "1 saison"))
        controler("morceau sans pochette : inchangé", montrer(titre="Valse", sousTitre="Les Tilleuls", genre="audio", rayon="Musique", duree=3 * MIN),
                  ("", "", "Valse", "Les Tilleuls · 3 min"))
        controler("avec une affiche : inchangé", montrer(**film, vignette=affiche.as_uri()), ("", "", film["titre"], "1982 · 1 h 57"))
        controler("épisode avec image : inchangé", montrer(**episode, vignette=affiche.as_uri()), ("", "", "Rivière basse", "S2 É4 · Crue · 52 min"))
        perdue = montrer(**film, vignette=(Path(dossier) / "perdue.png").as_uri())
        controler("affiche disparue du disque : comme sans affiche", perdue, ("1982", film["titre"], "", "1 h 57"))
        plaintes[:] = [p for p in plaintes if "perdue.png" not in p]       # celle-là est voulue

        # Une affiche en cours d'arrivée ne doit rien écrire de provisoire : la légende sauterait à chaque défilement.
        for nom, valeur in (repos | film | {"vignette": affiche.as_uri() + "?tard"}).items():
            carte.setProperty(nom, valeur)
        controler("affiche en chargement : légende ordinaire tout de suite", ecrits(carte)[2:], (film["titre"], "1982 · 1 h 57"))

        longs = ("L'Extraordinaire Voyage du professeur Barnabé au pays des horloges", "Transatlantique", "Petit matin sur la Garonne")
        for canape, unite in ((False, 15), (True, 24)):      # 24 : l'unité du Canapé en 1080p
            fenetre.setProperty("canape", canape)
            for paysage, largeur in ((False, 10 * unite), (True, 16 * unite)):
                for titre in longs:
                    montrer(titre=titre, sousTitre="1974", paysage=paysage, largeur=largeur)
                    lettres = carte.findChild(QQuickItem, "titreAffiche")
                    controler(f"{'Canapé' if canape else 'Bureau'}, {'16/9' if paysage else 'affiche'} : « {titre[:24]} » tient entier",
                              (lettres.property("truncated"), lettres.property("contentWidth") <= lettres.width() + 1,
                               lettres.property("contentHeight") <= lettres.height() + 1), (False, True, True))
        serie = {"titre": "Sémaphore", "sousTitre": "2 saisons · 53 épisodes", "sousTitreCourt": "2 saisons · 53 ép.", "genre": "serie", "rayon": "Séries"}
        controler("série entière en Canapé : la forme courte", montrer(**serie)[3], "2 saisons · 53 ép.")
        fenetre.setProperty("canape", False)
        controler("... et en entier au Bureau", montrer(**serie)[3], "2 saisons · 53 épisodes")
        controler("aucune plainte du QML", plaintes, [])
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)      # le moteur QML se détruit mal pendant l'arrêt de Python
