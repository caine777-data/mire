"""
Essai : ce qui ne s'atteignait qu'au clavier s'atteint à la souris, et les messages ne couvrent plus la page (lot 4 des audits
de la 0.96.1).

Au Bureau, vrais clics : sortir du Guide et changer la chaîne qu'il présente, les touches CH du lecteur, la fiche des
raccourcis et la version remise à plus tard dans « À propos ». Un profil enfant sans rayon le dit. Dans les deux modes : place du
message de l'appli, et voile d'une mise à jour obligatoire. Mire est lancée sans fenêtre visible, sur une base factice ; la
vidéo ne s'ouvre pas ainsi, « videoOuverte » et « chaineSuivie » la remplacent.

Lancement : python test_messages_et_souris.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from test_debordements import DELAI_MAX_S, DEPART_MS, FACTEUR_BASE, ICI, LANCEUR, environnement

VARIABLE_FILS = "ESSAI_MESSAGES_ET_SOURIS"
MARQUE = "MESSAGES "
ATTENTE_MS = 450            # le temps qu'une page se place ou qu'un panneau s'ouvre
CAS = (("bureau", "maj"), ("canape", "maj"), ("bureau", "obligatoire"), ("canape", "obligatoire"))


def dans_mire(mode: str, annonce: str) -> None:
    sys.path.insert(0, str(LANCEUR.parent))
    from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
    from PySide6.QtQml import QQmlExpression, qmlContext
    from PySide6.QtQuick import QQuickItem
    from PySide6.QtTest import QTest

    from mire import essais_gestes

    def descendants(element: QQuickItem):
        for enfant in element.childItems():
            yield enfant
            yield from descendants(enfant)

    def jouer(fenetre) -> None:
        vus: dict[str, bool] = {}

        def dire(script: str):
            expression = QQmlExpression(qmlContext(fenetre), fenetre, script)
            valeur = expression.evaluate()
            if expression.hasError():
                raise RuntimeError(expression.error().toString())
            QTest.qWait(ATTENTE_MS)
            return valeur[0] if isinstance(valeur, tuple) else valeur

        def element(texte: str, debut: bool = False) -> QQuickItem | None:
            """Le premier élément visible qui porte ce texte (ou le commence)."""
            for e in descendants(fenetre.contentItem()):
                for porte in (e.property("texte"), e.property("text")):
                    if e.isVisible() and isinstance(porte, str) and (porte == texte or debut and porte.startswith(texte)):
                        return e
            return None

        def cadre(e: QQuickItem) -> QRectF:
            return QRectF(e.mapToItem(None, QPointF(0, 0)), e.size())

        def cliquer(e: QQuickItem | None) -> bool:
            if e is None:
                return False
            QTest.mouseClick(fenetre, Qt.LeftButton, Qt.NoModifier, cadre(e).center().toPoint())
            QTest.qWait(ATTENTE_MS)
            return True

        def dire_en_lecture(chemin: str) -> None:
            """La barre de musique ne paraît que si le lecteur dit jouer ; rien ne joue ici."""
            lecteur = fenetre.findChild(QQuickItem, "lecteur")
            lecteur._chemin = chemin
            lecteur.cheminChanged.emit()
            QTest.qWait(ATTENTE_MS)

        def guide() -> None:
            dire("aller('accueil'); ouvrirGuide()")
            plusieurs = dire("leGuide.presentees.length") > 1
            avant = dire("leGuide.rang")
            suivant = cliquer(element("Chaîne présentée suivante"))
            apres = dire("leGuide.rang")
            precedent = cliquer(element("Chaîne présentée précédente"))
            vus["Guide : les deux chevrons changent la chaîne présentée"] = plusieurs and suivant and precedent and apres != avant and dire("leGuide.rang") == avant
            vus["Guide : « Retour » le quitte"] = cliquer(element("Retour")) and not dire("guideOuvert")

        def touches_ch() -> None:
            # Ouvrir une vraie chaîne demanderait une vidéo : on note l'appel, « zapper » a ses propres essais.
            dire("aller('Films'); file = ['a', 'b']; chaineSuivie = { numero: 2, nom: 'Essai' }; videoOuverte = true; habillage.montrer()")
            vus["sur une chaîne : CH à la place de Précédent et Suivant"] = bool(element("Chaîne −") and element("Chaîne +")) and not element("Précédent") and not element("Suivant")
            depart = dire("chaineSuivie.numero")
            attendu = dire("chaines.voisineAvecGuide(2, 1)")
            dire("habillage.montrer()")
            cliquer(element("Chaîne +"))
            obtenu = dire("guideOuvert ? 0 : enAttente ? attente.numero : chaineSuivie.numero")
            vus["« Chaîne + » mène à la chaîne suivante"] = depart == 2 and obtenu == attendu != 2
            dire("arreterLecture(); guideOuvert = false; attente = ({}); chaineSuivie = ({}); file = ['a', 'b']; videoOuverte = true; habillage.montrer()")
            vus["hors chaîne : Précédent et Suivant reviennent"] = bool(element("Précédent") and element("Suivant")) and not element("Chaîne +")
            dire("videoOuverte = false; file = []")

        def a_propos() -> None:
            cliquer(element("Plus tard"))
            dire("aller('reglages'); pageReglages.section = 'apropos'")
            vus["À propos : la version remise à plus tard s'y retrouve"] = dire("annonceFermee") and bool(element("Mire 9.9.9 est disponible") and element("Télécharger"))
            vus["À propos : « Raccourcis » ouvre la fiche"] = cliquer(element("Raccourcis")) and bool(dire("aideOuverte"))
            dire("aideOuverte = false")

        def profil_enfant() -> None:
            phrase = "Aucun rayon choisi : ce profil ne verra rien."
            dire("aller('reglages'); pageReglages.section = 'famille'; bibliotheque.creerProfil('Anne'); bibliotheque.creerProfil('Léa')")      # il faut un adulte
            identifiant = dire("pageReglages.profils.find(p => p.nom === 'Léa').id")
            dire(f"bibliotheque.reglerProfil({identifiant}, 'Léa', true, [])")
            sans = bool(element(phrase))
            dire(f"bibliotheque.reglerProfil({identifiant}, 'Léa', true, ['Films'])")
            vus["profil enfant sans rayon : Mire le dit, et se tait dès qu'un rayon est choisi"] = sans and not element(phrase)

        def message() -> None:
            dire("aller('Films'); dire('Chaîne fermée.')")
            boite = cadre(element("Chaîne fermée.").parentItem())
            haut, gauche = fenetre.height() * 0.75, dire("rail.width")
            vus[f"{mode} : le message est en bas à gauche de la page"] = boite.top() > haut and gauche < boite.left() < gauche + fenetre.width() * 0.1
            vus[f"{mode} : il n'est pas plus large que son texte"] = boite.width() < fenetre.width() * 0.3
            long = "Mire n'arrive plus à enregistrer : le disque est peut-être plein ou protégé. " * 2
            dire(f"dire({json.dumps(long)})")
            boite = cadre(element(long).parentItem())
            annonce_visible = dire("annonceVersion.visible")
            bulle = cadre(element("Plus tard")) if annonce_visible else None
            vus[f"{mode} : un long message tient à l'écran et s'arrête avant l'annonce d'une version"] = (
                boite.bottom() <= fenetre.height() and bulle is not None and boite.right() < dire("annonceVersion.x"))
            dire("enCours = { titre: 'Valse du port', sousTitre: 'Artiste', genre: 'audio', rayon: 'Musique' }")
            dire_en_lecture("morceau")
            dire("dire('Chaîne fermée.')")
            vus[f"{mode} : il passe au-dessus de la barre de musique"] = dire("pied.height") > 0 and cadre(element("Chaîne fermée.").parentItem()).bottom() <= fenetre.height() - dire("pied.height")
            dire_en_lecture("")
            dire("enCours = ({}); videoOuverte = true; dire('Chaîne fermée.')")
            boite = cadre(element("Chaîne fermée.").parentItem())
            vus[f"{mode} : pendant une vidéo, il reste en haut et centré"] = boite.top() < fenetre.height() * 0.3 and abs(boite.center().x() - fenetre.width() / 2) < 2
            dire("videoOuverte = false; messageAlerte = ''")

        def voile() -> None:
            titre, bouton = element("Une mise à jour est nécessaire"), element("Télécharger")
            vus[f"{mode}, mise à jour obligatoire : le voile est sur la mire, au nom de Mire"] = bool(titre and bouton and element("Mire"))
            vus[f"{mode}, mise à jour obligatoire : son premier bouton a le clavier"] = bool(bouton) and bouton.hasActiveFocus()

        try:
            if annonce == "obligatoire":
                voile()
            else:
                message()
                if mode == "bureau":
                    for controle in (guide, touches_ch, a_propos, profil_enfant):
                        controle()
        finally:
            print(MARQUE + json.dumps(vus), flush=True)
            fenetre.close()

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(DEPART_MS, lambda: jouer(fenetre))
    sys.argv = [str(LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


def jouer_un_cas(mode: str, annonce: str, base: Path) -> tuple[dict[str, bool], str]:
    donnees = base.parent / f"{mode}_{annonce}"
    shutil.copytree(base, donnees)
    fichier = donnees / "reglages.json"
    reglages = json.loads(fichier.read_text(encoding="utf-8"))
    reglages.setdefault("general", {}).update({"canape": "oui" if mode == "canape" else "non", "depart": "fait", "fiches_en_ligne": False, "decouvrir": "fait"})
    fichier.write_text(json.dumps(reglages), encoding="utf-8")
    fini = subprocess.run([sys.executable, __file__], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False,
                          env=environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_GESTES="x", MIRE_LANGUE="fr", MIRE_ESSAI_ETAT=annonce,
                                            MIRE_HEURE="21:07", MIRE_JOUR="2026-12-14", **{VARIABLE_FILS: f"{mode} {annonce}"}))
    plaintes = [p for p in fini.stderr.splitlines() if ".qml:" in p or "Error" in p]
    ligne = next((ligne for ligne in fini.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    if ligne is None:
        return {f"{mode}, {annonce} : rien n'a été relevé (code {fini.returncode})": False}, fini.stderr[-1500:]
    return {**json.loads(ligne[len(MARQUE):]), f"{mode}, {annonce} : aucune plainte": not plaintes}, "\n".join(plaintes[:5])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        subprocess.run([sys.executable, str(ICI / "banc_fabriquer.py"), nom, "--facteur", FACTEUR_BASE], check=True, capture_output=True,
                       timeout=DELAI_MAX_S, env=environnement())
        with ThreadPoolExecutor(2) as ensemble:
            resultats = list(ensemble.map(lambda cas: jouer_un_cas(*cas, Path(nom) / "donnees"), CAS))
    vus = {quoi: juste for controles, _detail in resultats for quoi, juste in controles.items()}
    for quoi, juste in vus.items():
        print(f"  {'ok    ' if juste else 'ÉCHEC '} {quoi}")
    for _controles, detail in resultats:
        if detail:
            print(detail)
    print(f"{sum(vus.values())} contrôles réussis sur {len(vus)}.")
    return 0 if all(vus.values()) else 1


if __name__ == "__main__":
    if os.environ.get(VARIABLE_FILS):
        dans_mire(*os.environ[VARIABLE_FILS].split())
    else:
        sys.exit(main())
