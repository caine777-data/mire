"""
Essai de la recherche des dossiers partagés dans la mire de réglage, dans la vraie appli, sans réseau.

Mire est lancée sans fenêtre visible par lancer_reseau_factice.py : les appareils sont inventés, un partage est un
dossier temporaire. La télécommande mène aux boutons ; on lit après chaque geste l'étape, la liste et le focus.
On contrôle : rien n'est cherché avant le clic, la liste prend le focus, un dossier ajouté rejoint son rayon, une
réponse tardive ne dérange pas l'étape suivante, Retour ferme la liste avant le tour, un seul sélecteur s'ouvre
pour le bon rayon, et Linux n'a pas de bouton sans effet. Sur Mac un partage est long à monter : la réponse d'un
partage abandonné n'est jamais prise pour celle du suivant.

Lancement : python test_depart_reseau.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
LANCEUR = Path(__file__).resolve().parent / "lancer_reseau_factice.py"
DELAI_MAX_S = 120
EN_MEME_TEMPS = 4
DEPART_MS, PAS_MS = 5000, 600
# Sur une machine chargée (CI Linux du 2026-12-22), deux touches se suivent avant que l'écran soit redessiné et une étape
# manque au relevé. Une partie en échec est donc rejouée seule, tout ralenti d'autant : les mêmes attentes, plus de temps.
RALENTI = 2
ATTENTE_REPONSE_PAS = 3         # la réponse du faux réseau (0,3 s) et sa mise en page
# FAUX_SYSTEME ne trompe que le tour de départ : la page Réglages, elle, lit le vrai système.
SOUS_LINUX = sys.platform.startswith("linux")
VERS_CHERCHER = ("touche:Left", "touche:Left", "touche:Return")     # depuis « Plus tard », focus d'arrivée
VERS_CHERCHER_FILMS = ("touche:Right", "touche:Return")             # étape des films : on arrive sur « Choisir le dossier des films »


class Partie:
    """Un lancement de Mire (etape 0 : sans le tour de départ) : ce qu'elle a écrit, et l'état final de sa base."""

    ralenti = 1         # vaut pour toutes les parties : changé une seule fois, quand plus rien ne joue en parallèle

    def __init__(self, dossier: Path, etape: int, suite: tuple[str, ...], **variables: str) -> None:
        pas_ms = PAS_MS * self.ralenti
        # Le faux réseau ralentit avec les touches : « la réponse arrive après l'étape suivante » doit rester vrai.
        if "FAUX_DELAI_S" in variables:
            variables["FAUX_DELAI_S"] = str(float(variables["FAUX_DELAI_S"]) * self.ralenti)
        if "FAUX_LENTS" in variables:
            variables["FAUX_LENTS"] = json.dumps({nom: s * self.ralenti for nom, s in json.loads(variables["FAUX_LENTS"]).items()})
        donnees = dossier / "donnees"
        donnees.mkdir(parents=True)
        general = {"canape": variables.pop("canape", "oui"), "fiches_en_ligne": False} | ({} if etape else {"depart": "fait"})
        (donnees / "reglages.json").write_text(json.dumps({"general": general}), encoding="utf-8")
        gestes, instant, autres = [], DEPART_MS * self.ralenti, {"FAUX_CLAVIER": [], "FAUX_BOUTONS": []}
        for geste in suite:
            nature, _, valeur = geste.partition(":")
            if nature == "attendre":
                instant += int(valeur) * pas_ms
                continue
            autres.get({"clavier": "FAUX_CLAVIER", "bouton": "FAUX_BOUTONS"}.get(nature, ""), gestes).append(
                f"{instant}:{valeur if nature in ('clavier', 'bouton') else geste}")
            instant += pas_ms
        env = dict(os.environ, MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_DEPART=str(etape) if etape else "", MIRE_ESSAI_ETAT="aucun",
                   MIRE_GESTES=";".join(gestes), MIRE_CAPTURE=str(dossier / "capture.png"), MIRE_DELAI_CAPTURE=str(instant + 2 * pas_ms),
                   MIRE_QUITTER="1", FAUX_RELEVE="1", FAUX_PARTAGES=str(dossier / "partages"), QT_QPA_PLATFORM="offscreen",
                   QT_FORCE_STDERR_LOGGING="1", PYTHONIOENCODING="utf-8", **{nom: ";".join(g) for nom, g in autres.items()},
                   # Windows sauf mention : sous Linux, où ces essais sont aussi joués, Mire n'offre pas la recherche des partages.
                   **({"FAUX_SYSTEME": "windows"} | variables))
        env["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + env.get("PATH", "")
        resultat = subprocess.run([sys.executable, str(LANCEUR)], env=env, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=DELAI_MAX_S)
        self.sortie = resultat.stdout + resultat.stderr
        self.etats = [json.loads(ligne) for ligne in re.findall(r"^RELEVE (.*)$", self.sortie, re.M)]
        base = sqlite3.connect(donnees / "mire.sqlite")
        self.dossiers = sorted((Path(chemin).name, rayon) for chemin, rayon in base.execute("SELECT chemin, rayon FROM dossiers"))
        base.close()

    @property
    def fin(self) -> dict:
        return self.etats[-1] if self.etats else {}

    def suite_de(self, *cles: str) -> list[tuple]:
        """Les valeurs successives de ces clés, sans les répétitions."""
        valeurs = [tuple(e[c] for c in cles) for e in self.etats]
        return [v for rang, v in enumerate(valeurs) if rang == 0 or v != valeurs[rang - 1]]

    def sans_erreur_qml(self) -> bool:
        return not re.search(r"ReferenceError|TypeError|Traceback|Binding loop", self.sortie)


def films(dossier: Path) -> list[tuple]:
    p = Partie(dossier, 2, VERS_CHERCHER_FILMS + (f"attendre:{ATTENTE_REPONSE_PAS}", "touche:Down", "touche:Right", "touche:Up", "touche:Left", "touche:Return"),
               FAUX_RESEAU="trouve")
    focus = p.suite_de("liste", "focus", "ligne")
    return [
        ("films : focus sur le premier résultat, puis flèches par ligne et par colonne",
         [f[1:] for f in focus if f[2] >= 0], [("Ajouter", 0), ("Ajouter", 1), ("Choisir dedans", 1), ("Choisir dedans", 0), ("Ajouter", 0)]),
        ("films : « Ajouter » range le dossier dans Films", p.dossiers, [("Films", "Films")]),
        # La page Réglages, dessous, reçoit la même réponse : elle ne doit pas ouvrir le sien.
        ("films : « Ajouter » n'ouvre aucun sélecteur", p.suite_de("selecteur"), [("",)]),
        ("films : la liste se ferme, le focus passe à « Continuer »", (p.fin["liste"], p.fin["focus"]), (False, "Continuer")),
        ("films : aucune erreur QML", p.sans_erreur_qml(), True),
    ]


def le_reste(dossier: Path) -> list[tuple]:
    # Haut depuis la première ligne remonte à « Revenir aux rayons », « Chercher à nouveau », « Musique », « Vidéos perso ».
    p = Partie(dossier, 3, VERS_CHERCHER + (f"attendre:{ATTENTE_REPONSE_PAS}", "touche:Return", *["touche:Up"] * 3, "touche:Return",
               "touche:Down", "touche:Down", "touche:Down", *["touche:Down"] * 4, "touche:Return"), FAUX_RESEAU="beaucoup")
    return [
        ("le reste : chaque dossier dans le rayon choisi", p.dossiers, [("Documents", "Séries"), ("Séries", "Musique")]),
        ("le reste : la liste reste ouverte pour les autres rayons", (p.fin["liste"], p.fin["focus"], p.fin["ligne"]), (True, "Ajouté", 4)),
        ("le reste : aucune erreur QML", p.sans_erreur_qml(), True),
    ]


def reponse_tardive(dossier: Path) -> list[tuple]:
    # La réponse arrive deux secondes après la demande : on est déjà à l'étape suivante.
    p = Partie(dossier, 2, VERS_CHERCHER_FILMS + ("touche:Right", "touche:Right", "touche:Return", "attendre:5"), FAUX_RESEAU="trouve", FAUX_DELAI_S="2.5")
    return [("réponse tardive : étape suivante ni changée ni privée de son focus",
             (p.fin["etape"], p.fin["liste"], p.fin["focus"], ("encours",) in p.suite_de("recherche")), (3, False, "Plus tard", True))]


def rien_sans_clic(dossier: Path) -> list[tuple]:
    p = Partie(dossier, 2, ("touche:Right", "attendre:3"), FAUX_RESEAU="trouve")
    return [("rien n'est cherché avant le clic", (p.fin["focus"], p.suite_de("recherche")), ("Chercher sur le réseau", [("",)]))]


def mot_de_passe(dossier: Path) -> list[tuple]:
    p = Partie(dossier, 2, VERS_CHERCHER_FILMS + (f"attendre:{ATTENTE_REPONSE_PAS}", "touche:Return"), FAUX_RESEAU="ferme", FAUX_SYSTEME="windows")
    return [("mot de passe : demandé au système, puis « Chercher à nouveau »",
             ("MOT_DE_PASSE NAS-SALON" in p.sortie, p.fin["focus"], p.dossiers), (True, "Chercher à nouveau", []))]


def retour(dossier: Path, geste: str) -> list[tuple]:
    p = Partie(dossier, 3, VERS_CHERCHER + (f"attendre:{ATTENTE_REPONSE_PAS}", geste, "attendre:1", geste), FAUX_RESEAU="trouve")
    etats = p.suite_de("ouverte", "liste")
    return [(f"{geste} : ferme la liste, puis le tour au second appui", etats, [(True, False), (True, True), (True, False), (False, False)])]


def retour_apres_etape(dossier: Path) -> list[tuple]:
    # Liste ouverte, on change d'étape par son bouton : Retour doit de nouveau quitter le tour.
    p = Partie(dossier, 3, VERS_CHERCHER + (f"attendre:{ATTENTE_REPONSE_PAS}", "bouton:Plus tard", "touche:Escape"), FAUX_RESEAU="trouve")
    return [("changer d'étape ferme la liste et rend Retour au tour", p.suite_de("ouverte", "etape", "liste"),
             [(True, 3, False), (True, 3, True), (True, 4, False), (False, 4, False)])]


def un_seul_selecteur(dossier: Path) -> list[tuple]:
    # Tour rejoué depuis Réglages, dont la page vise le rayon Films.
    p = Partie(dossier, 3, VERS_CHERCHER + (f"attendre:{ATTENTE_REPONSE_PAS}", "touche:Right", "touche:Return", "attendre:2"),
               FAUX_RESEAU="trouve", MIRE_VUE="reglages")
    return [("« Choisir dedans » : le sélecteur vise le rayon du tour", [s for (s,) in p.suite_de("selecteur") if s], ["Séries"])]


def selecteur_des_reglages(dossier: Path) -> list[tuple]:
    p = Partie(dossier, 0, ("bouton:Chercher sur le réseau", f"attendre:{ATTENTE_REPONSE_PAS}",
               "bouton:NAS-SALON", "attendre:2", "bouton:Y choisir un dossier", "attendre:2"), FAUX_RESEAU="trouve", MIRE_VUE="reglages")
    return [("page Réglages : son propre sélecteur s'ouvre toujours", (p.fin["ouverte"], [s for (s,) in p.suite_de("selecteur") if s]), (False, ["Films"]))]


def partage_abandonne(dossier: Path) -> list[tuple]:
    # « Films » est demandé pour les séries, puis la liste refermée et rouverte ; « Séries » est demandé avant qu'il réponde.
    p = Partie(dossier, 3, VERS_CHERCHER + (f"attendre:{ATTENTE_REPONSE_PAS}", "touche:Return", "telecommande:retour", "touche:Return", f"attendre:{ATTENTE_REPONSE_PAS}",
               "touche:Down", "touche:Return", "attendre:12"), FAUX_RESEAU="trouve", FAUX_SYSTEME="osx", FAUX_LENTS=json.dumps({"Films": 5, "Séries": 5}))
    return [("un partage abandonné ne répond pas à la place du suivant", p.dossiers, [("Séries", "Séries")]),
            ("partage abandonné : aucune erreur QML", p.sans_erreur_qml(), True)]


def reglages_deux_partages(dossier: Path) -> list[tuple]:
    # Deux « Y choisir un dossier » de suite : le premier répond d'abord, mais le sélecteur est celui du dernier demandé.
    p = Partie(dossier, 0, ("bouton:Chercher sur le réseau", f"attendre:{ATTENTE_REPONSE_PAS}", "bouton:NAS-SALON", "attendre:2",
               "bouton:Y choisir un dossier", "bouton:Y choisir un dossier#1", "attendre:8"),
               FAUX_RESEAU="trouve", MIRE_VUE="reglages", FAUX_LENTS=json.dumps({"Films": 1.5, "Séries": 3}))
    return [("page Réglages : le dernier partage demandé ouvre le sélecteur, une seule fois",
             [s for s in p.suite_de("selecteur", "selecteur_dans") if s[0]], [("Films", "Séries")])]


def reglages_quittes(dossier: Path) -> list[tuple]:
    p = Partie(dossier, 0, ("bouton:Chercher sur le réseau", f"attendre:{ATTENTE_REPONSE_PAS}", "bouton:NAS-SALON", "attendre:2",
               "bouton:Y choisir un dossier", "telecommande:accueil", "attendre:6"), FAUX_RESEAU="trouve", MIRE_VUE="reglages", FAUX_LENTS=json.dumps({"Films": 2}))
    return [("page Réglages quittée : aucun sélecteur ne s'ouvre ailleurs", (p.fin["vue"], p.suite_de("selecteur")), ("accueil", [("",)]))]


def reglages_sous_linux(dossier: Path) -> list[tuple]:
    p = Partie(dossier, 0, ("bouton:Chercher sur le réseau", "bouton:Voir ses partages", "bouton:Choisir un dossier", "attendre:2"), FAUX_RESEAU="trouve", MIRE_VUE="reglages")
    return [("page Réglages sous Linux : pas de bouton sans effet, le choix d'un dossier reste",
             [f"{libelle} : {etat}" in p.sortie for libelle, etat in (("Chercher sur le réseau", "ABSENT"), ("Voir ses partages", "ABSENT"), ("Choisir un dossier", "trouvé"))],
             [True] * 3),
            ("page Réglages sous Linux : aucune erreur QML", p.sans_erreur_qml(), True)]


def linux(dossier: Path) -> list[tuple]:
    p = Partie(dossier, 2, ("bouton:Chercher sur le réseau",), FAUX_RESEAU="trouve", FAUX_SYSTEME="linux")
    return [("Linux : pas de bouton sans effet", (p.fin["focus"], "Chercher sur le réseau : ABSENT" in p.sortie), ("Choisir le dossier des films", True))]


def main() -> int:
    parties = [films, le_reste, reponse_tardive, rien_sans_clic, mot_de_passe, retour_apres_etape, un_seul_selecteur, linux, partage_abandonne]
    parties += [reglages_sous_linux] if SOUS_LINUX else [selecteur_des_reglages, reglages_deux_partages, reglages_quittes]
    parties += [lambda d, g=geste: retour(d, g) for geste in ("clavier:Escape", "clavier:Backspace", "telecommande:retour")]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as racine, ThreadPoolExecutor(EN_MEME_TEMPS) as groupe:
        taches = [groupe.submit(partie, Path(racine) / str(rang)) for rang, partie in enumerate(parties)]
        resultats = [tache.result() for tache in taches]
        Partie.ralenti = RALENTI
        for rang, partie in enumerate(parties):
            if any(obtenu != attendu for _nom, obtenu, attendu in resultats[rang]):
                print("Rejouée seule, au ralenti : " + resultats[rang][0][0])
                resultats[rang] = partie(Path(racine) / f"{rang}_bis")
        cas = [c for resultat in resultats for c in resultat]
    echecs = 0
    for nom, obtenu, attendu in cas:
        if obtenu != attendu:
            echecs += 1
            print(f"ÉCHEC  {nom}\n   attendu {attendu!r}\n   obtenu  {obtenu!r}")
    print(f"{len(cas) - echecs} cas conformes sur {len(cas)}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
