"""
Essai : la porte des textes (langue.py), ses fichiers, et Mire dans une autre langue que le français.

La « fausse langue » met chaque texte entre crochets et l'épisode avant la saison : ce qui se compare encore à du
français, ou suppose l'ordre des mots, se voit sans attendre une vraie traduction.

Lancement : python test_langue.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ICI = Path(__file__).parent
sys.path[:0] = [str(ICI.parent / "appli"), str(ICI.parent / "outils")]
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

import langues  # noqa: E402
from PySide6.QtCore import QCoreApplication, QUrl  # noqa: E402
from PySide6.QtQml import QQmlComponent, QQmlEngine  # noqa: E402

from mire import langue, series  # noqa: E402
from mire.bibliotheque import Bibliotheque  # noqa: E402

FAUSSE = "en"
SERIE = "Brigade des canaux"
RESULTATS = []


def controler(quoi: str, obtenu, attendu) -> None:
    RESULTATS.append(obtenu == attendu)
    print(f"  {'ok    ' if RESULTATS[-1] else 'ÉCHEC '} {quoi}" + ("" if RESULTATS[-1] else f" : {obtenu!r} au lieu de {attendu!r}"))


def deguiser(texte: str) -> str:
    # L'apostrophe : la vue « lisibles » écrit ces textes dans du SQL.
    return "[l'" + texte.replace("Saison {saison} · Épisode {episode}", "Épisode {episode}, saison {saison}") + "]"


def fabriquer_la_fausse_langue(dossier: Path) -> None:
    """Relève les textes comme le fait l'outil, les déguise, puis compile."""
    langues.fabriquer(dossier)
    fichier = dossier / f"mire_{FAUSSE}.ts"
    arbre = ET.parse(fichier)
    for message in arbre.iter("message"):
        traduction, original = message.find("translation"), message.findtext("source", "")
        traduction.attrib.pop("type", None)
        formes = traduction.findall("numerusform")
        for forme, marque in zip(formes, ("un ", "des "), strict=False):
            forme.text = deguiser(marque + original)
        if not formes:
            traduction.text = deguiser(original)
    fichier.write_text(langues.ENTETE + ET.tostring(arbre.getroot(), encoding="unicode"), encoding="utf-8")
    langues.outil_de_qt("lrelease", str(fichier), "-qm", str(fichier.with_suffix(".qm")))


def essais_sans_porte() -> None:
    controler("sans porte, le français tel quel", langue.tr("series", "Revoir"), "Revoir")
    controler("pluriels : zéro et un au singulier", [langue.en_francais("%n épisode(s)", n) for n in (0, 1, 2)], ["0 épisode", "1 épisode", "2 épisodes"])
    controler("une parenthèse ordinaire n'est pas une marque", langue.en_francais("%n titre(s) (bonus)", 1), "1 titre (bonus)")
    suite = "import sys, mire.langue, mire.series; mire.series.libelle_du_geste('revoir'); sys.exit('PySide6' in sys.modules)"
    controler("langue.py et series.py se passent de Qt",
              subprocess.run([sys.executable, "-c", suite], cwd=ICI.parent / "appli", check=False).returncode, 0)


def essais_du_francais(application: QCoreApplication) -> None:
    controler("les fichiers de langue sont à jour (python outils/langues.py)", langues.ecarts(), [])
    controler("français", langue.charger(application, "fr"), "fr")
    controler("langue inconnue, réglage abîmé : français", (langue.charger(application, "xx"), langue.charger(application, "")), ("fr", "fr"))
    controler("textes de Python", (series.libelle_du_geste(series.REVOIR), series.nombre_d_episodes(53), series.nom_de_saison(2)),
              ("Revoir", "53 épisodes", "Saison 2"))
    controler("pluriels de qsTr, donnés par le fichier du français", dire_en_qml(), "Revoir / 1 épisode / 3 épisodes")


def dire_en_qml() -> str:
    """Ce qu'un écran affiche, par la même table que Python (contexte « series »)."""
    moteur = QQmlEngine()
    composant = QQmlComponent(moteur)
    composant.setData(b"""import QtQml
QtObject { property string dit: [qsTranslate("series", "Revoir"), qsTranslate("series", "%n \xc3\xa9pisode(s)", "", 1),
                                 qsTranslate("series", "%n \xc3\xa9pisode(s)", "", 3)].join(" / ") }""", QUrl())
    objet = composant.create()
    return objet.property("dit")


def essais_de_la_fausse_langue(application: QCoreApplication, dossier: Path) -> None:
    langue.DOSSIER, langue.LANGUES = dossier, {**langue.LANGUES, FAUSSE: "Fausse"}
    langues.LANGUES = langue.LANGUES
    fabriquer_la_fausse_langue(dossier)
    controler("la fausse langue se charge", langue.charger(application, FAUSSE), FAUSSE)
    controler("QML et Python disent la même chose", dire_en_qml(), "[l'Revoir] / [l'un 1 épisode(s)] / [l'des 3 épisode(s)]")

    b = Bibliotheque(dossier / "donnees")
    b.base.execute("INSERT INTO dossiers VALUES ('X:\\Séries', 'Séries')")
    for numero, titre in ((1, "Crue"), (2, "S03E02")):
        b.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, serie, saison, episode) "
                       "VALUES (?, ?, ?, 'Séries', 'video', 3000, 1, ?, 3, ?)", (f"X:\\Séries\\e{numero}.mkv", titre, SERIE, SERIE, numero))
    b.base.execute("INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, duree, ajoute, versions) "
                   "VALUES ('X:\\Films\\Marée.mkv', 'Marée', '1982', 'Films', 'video', 3000, 1, 3)")
    b.base.commit()
    b.relire_tout()

    page = b.pageSerie(SERIE)
    controler("le geste reste un code, son libellé est traduit", (page["suivant"]["geste"], page["suivant"]["libelleDuGeste"]),
              (series.COMMENCER, "[l'Commencer]"))
    controler("épisode sans titre : la base l'écrit dans l'ordre de la langue", page["episodes"][1]["titre"], "[l'Épisode 2, saison 3]")
    b.montrerSerie(SERIE)
    controler("sa carte sait que ce n'est pas un titre", [c["titreEpisode"] for c in b.modele_rayon._lignes], ["Crue", ""])
    b.montrerRayon("Séries")
    carte = b.modele_rayon._lignes[0]
    controler("carte de série, en entier et en court", (carte["sousTitre"], carte["sousTitreCourt"]),
              ("[l'un 1 saison(s)] · [l'des 2 épisode(s)]", "[l'un 1 saison(s)] · [l'des 2 ép.]"))
    b.montrerRayon("Films")
    film = b.modele_rayon._lignes[0]
    controler("film à versions : reconnu à autre chose que son texte", (film["sousTitre"], film["aVersions"]), ("1982 · [l'3 versions]", True))


def main() -> int:
    application = QCoreApplication(sys.argv)
    essais_sans_porte()
    essais_du_francais(application)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        essais_de_la_fausse_langue(application, Path(dossier))
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.", flush=True)
    # La bibliothèque a lancé des fils de fond : on n'attend pas leur fin.
    os._exit(0 if all(RESULTATS) else 1)


if __name__ == "__main__":
    main()
