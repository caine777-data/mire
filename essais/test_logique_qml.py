"""
Essai : les règles de logique.js (fin d'un titre, lignée, fichiers renommés, neige au zapping), jouées sans fenêtre.

Le fichier est chargé dans un QJSEngine, sans QML ni lecteur : chaque cas décrit une situation et vérifie la
décision rendue. La ligne « .pragma library » est retirée avant l'évaluation (directive propre au QML).
Lancer : banc_qml/.venv/Scripts/python.exe essais/test_logique_qml.py
"""
import json
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QJSEngine

FICHIER = Path(__file__).resolve().parent.parent / "appli" / "mire" / "qml" / "logique.js"

# Situation ordinaire : une vidéo lue seule, hors chaîne, sans file ni minuterie. Chaque cas en change une partie.
BASE = {
    "finDesProgrammes": False, "titresAvantFin": 0, "enChaine": False, "rangFile": 0, "longueurFile": 1,
    "aSuivre": 0, "extraits": 0, "dUneTraite": False, "genre": "video", "rayon": "Films", "regle": "proposer",
}

echecs = []


def verifier(nom, obtenu, attendu):
    if obtenu != attendu:
        echecs.append(f"{nom} : obtenu {obtenu!r}, attendu {attendu!r}")


def charger() -> QJSEngine:
    texte = FICHIER.read_text(encoding="utf-8")
    texte = "\n".join(l for l in texte.split("\n") if l.strip() != ".pragma library")
    moteur = QJSEngine()
    resultat = moteur.evaluate(texte, str(FICHIER))
    if resultat.isError():
        print("logique.js ne se charge pas :", resultat.toString())
        sys.exit(1)
    return moteur


def appeler(moteur: QJSEngine, expression: str):
    """Évalue une expression JavaScript et rend sa valeur, passée par JSON pour comparer des dictionnaires Python."""
    resultat = moteur.evaluate(f"JSON.stringify({expression})")
    if resultat.isError():
        raise AssertionError(f"{expression} : {resultat.toString()}")
    return json.loads(resultat.toString())


def fin_de_titre(moteur: QJSEngine, episode_apres: str = "", **changements):
    """Décision pour BASE modifiée par « changements » ; episodeApres rend « episode_apres » et compte ses appels."""
    situation = dict(BASE, **changements)
    expr = (f"(function() {{ let appels = 0; const e = {json.dumps(situation)};"
            f" e.episodeApres = () => {{ appels++; return {json.dumps(episode_apres)} }};"
            f" const d = decisionFinDeTitre(e); d.appels = appels; return d }})()")
    return appeler(moteur, expr)


def essais_fin_de_titre(m):
    def action(**k):
        d = fin_de_titre(m, **k)
        d.pop("appels")
        return d

    # Film seul, réglage « Proposer » : rien à proposer, la lecture s'arrête. Aucune requête d'épisode pour un film.
    d = fin_de_titre(m)
    verifier("film seul", d, {"action": "arreter", "appels": 0})
    # Épisode, « Proposer » : l'épisode suivant est annoncé.
    verifier("épisode proposé", action(rayon="Séries", episode_apres="E02"), {"action": "annoncer", "chemin": "E02"})
    # Dernier épisode de la série, « Proposer » : arrêt.
    verifier("série finie", action(rayon="Séries"), {"action": "arreter"})
    # « Toujours » : file à son bout, épisode suivant lu ; reste dans la file, titre suivant.
    verifier("toujours, épisode", action(rayon="Séries", regle="toujours", episode_apres="E02"), {"action": "lire", "chemin": "E02"})
    verifier("toujours, file", action(regle="toujours", longueurFile=3), {"action": "suivant"})
    # « Séries » : un film s'arrête, un épisode s'enchaîne.
    verifier("réglage séries, film", action(regle="series"), {"action": "arreter"})
    verifier("réglage séries, épisode", action(rayon="Séries", regle="series", episode_apres="E02"), {"action": "lire", "chemin": "E02"})
    # « Non » : même un épisode s'arrête.
    verifier("réglage non", action(rayon="Séries", regle="non", episode_apres="E02"), {"action": "arreter"})
    # La musique s'enchaîne toujours, quel que soit le réglage.
    verifier("musique", action(genre="audio", rayon="Musique", regle="non", longueurFile=4), {"action": "suivant"})
    # « À suivre » passe avant l'enchaînement, et même pendant une chaîne.
    verifier("à suivre", action(aSuivre=2, rayon="Séries", episode_apres="E02"), {"action": "aSuivre"})
    verifier("à suivre en chaîne", action(aSuivre=1, enChaine=True, longueurFile=3), {"action": "aSuivre"})
    # Extraits : le suivant, puis l'arrêt (le film ne reprend pas).
    verifier("extrait suivant", action(extraits=2, longueurFile=2), {"action": "rangSuivant"})
    verifier("dernier extrait", action(extraits=2, rangFile=1, longueurFile=2), {"action": "arreter"})
    # Chaîne : album morceau après morceau, puis retour à l'antenne.
    verifier("album en chaîne", action(enChaine=True, longueurFile=5, rangFile=2), {"action": "rangSuivant"})
    verifier("retour antenne", action(enChaine=True), {"action": "antenne"})
    # Un moment des vidéos perso : jusqu'au bout, puis arrêt, quel que soit le réglage.
    verifier("traite en cours", action(dUneTraite=True, regle="non", longueurFile=3), {"action": "suivant"})
    verifier("traite finie", action(dUneTraite=True, rangFile=2, longueurFile=3), {"action": "arreter"})

    # Fin des programmes après ce titre : mire de fin, même avec une file ou un épisode suivant.
    fin = {"finDesProgrammes": True, "titresAvantFin": 1}
    verifier("fin après celui-ci", action(aSuivre=3, rayon="Séries", episode_apres="E02", **fin), {"action": "finProgrammes"})
    # Un album sur une chaîne va d'abord jusqu'à son dernier morceau.
    verifier("fin, album en chaîne", action(enChaine=True, longueurFile=4, **fin), {"action": "rangSuivant"})
    verifier("fin, album fini", action(enChaine=True, longueurFile=4, rangFile=3, **fin), {"action": "finProgrammes"})
    # Encore deux épisodes demandés : le suivant part tout de suite (réglage « Non » compris) et le compte baisse.
    deux = {"finDesProgrammes": True, "titresAvantFin": 2, "rayon": "Séries", "regle": "non"}
    verifier("fin dans 2, épisode", action(episode_apres="E02", **deux), {"action": "lire", "chemin": "E02", "decompter": True})
    verifier("fin dans 2, file", action(longueurFile=3, **deux), {"action": "suivant", "decompter": True})
    # La série finit avant le compte : fin des programmes.
    verifier("fin dans 2, série finie", action(**deux), {"action": "finProgrammes"})
    # Le titre suivant est déjà dans la file : aucune requête à la base.
    verifier("pas de requête inutile", fin_de_titre(m, longueurFile=3, **deux)["appels"], 0)


def essais_lignee(m):
    raisons = '{"a": "même artiste", "b": "chanson"}'
    verifier("restante", appeler(m, f'ligneeRestante(["a", "x", "b"], {raisons})'), 2)
    verifier("restante vide", appeler(m, f'ligneeRestante(["x"], {raisons})'), 0)
    verifier("à compléter", appeler(m, "ligneeACompleter(true, false, 5, 5)"), True)
    verifier("encore assez", appeler(m, "ligneeACompleter(true, false, 6, 5)"), False)
    verifier("épuisée", appeler(m, "ligneeACompleter(true, true, 1, 5)"), False)
    verifier("arrêtée", appeler(m, "ligneeACompleter(false, false, 0, 5)"), False)
    r = appeler(m, f'avecFournee({raisons}, ["o", "a", "b"], ["x", "a"], [{{"chemin": "c", "raison": "jazz"}}, {{"chemin": "d", "raison": "jazz"}}])')
    verifier("fournée, raisons", r["raisons"], {"a": "même artiste", "b": "chanson", "c": "jazz", "d": "jazz"})
    verifier("fournée, déjà", r["deja"], ["o", "a", "b", "c", "d"])
    verifier("fournée, file", r["aSuivre"], ["x", "a", "c", "d"])
    verifier("fournée, pas épuisée", r["epuisee"], False)
    r = appeler(m, f'avecFournee({raisons}, ["o"], ["x"], [])')
    verifier("fournée vide", r, {"raisons": {"a": "même artiste", "b": "chanson"}, "deja": ["o"], "aSuivre": ["x"], "epuisee": True})
    # L'objet des raisons reçu n'est pas modifié : la fenêtre compare l'ancien et le nouveau.
    verifier("raisons intactes", appeler(m, f'(function(){{ const r = {raisons}; avecFournee(r, [], [], [{{"chemin": "z", "raison": "x"}}]); return Object.keys(r).length }})()'), 2)
    verifier("sans lignée", appeler(m, f'sansLignee(["x", "a", "y", "b"], {raisons})'), ["x", "y"])


def essais_neige(m):
    verifier("départ au repos", appeler(m, 'neigeAuDepart("")'), "monter")
    verifier("départ en accroche", appeler(m, 'neigeAuDepart("accroche")'), "monter")
    verifier("départ en montée", appeler(m, 'neigeAuDepart("decroche")'), "rien")
    verifier("départ neige pleine", appeler(m, 'neigeAuDepart("pleine")'), "tenir")
    verifier("image, neige tenue", appeler(m, 'neigeAccrocheALArrivee("pleine", false)'), True)
    verifier("image trop tôt", appeler(m, 'neigeAccrocheALArrivee("pleine", true)'), False)
    verifier("image pendant la montée", appeler(m, 'neigeAccrocheALArrivee("decroche", false)'), False)


def essais_deplacements(m: QJSEngine) -> None:
    deplaces = '{"a": "A", "s": "S"}'
    verifier("chemins déplacés, l'ordre et les autres restent", appeler(m, f'listeDeplacee(["x", "a", "y"], {deplaces})'), ["x", "A", "y"])
    verifier("rien n'a bougé : rien à réaffecter", appeler(m, f'listeDeplacee(["x", "y"], {deplaces})'), None)
    verifier("liste vide", appeler(m, f'listeDeplacee([], {deplaces})'), None)
    verifier("un extrait garde ses bornes", appeler(m, f'listeDeplacee([{{"chemin": "a", "debut": 1, "fin": 2}}, {{"chemin": "x"}}], {deplaces})'),
             [{"chemin": "A", "debut": 1, "fin": 2}, {"chemin": "x"}])
    verifier("une raison vaut aussi sous le nouveau chemin", appeler(m, f'raisonsDeplacees({{"a": "jazz", "x": "rock"}}, {deplaces})'),
             {"a": "jazz", "x": "rock", "A": "jazz"})
    verifier("aucune raison à déplacer", appeler(m, f'raisonsDeplacees({{"x": "rock"}}, {deplaces})'), None)


def main():
    # Sans application Qt, le moteur JavaScript fait tomber le processus (code 127, sans message).
    _application = QCoreApplication(sys.argv)
    moteur = charger()
    essais_fin_de_titre(moteur)
    essais_lignee(moteur)
    essais_deplacements(moteur)
    essais_neige(moteur)
    if echecs:
        print("\n".join(echecs))
        print(f"NON CONFORME : {len(echecs)} écart(s)")
        sys.exit(1)
    print("conforme")


if __name__ == "__main__":
    main()
