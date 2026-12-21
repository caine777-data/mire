"""
Essai des vidéos courtes réunies en un bloc (« 6 vidéos ») sur la page Chaînes.

- La règle seule (guide.reunir_les_courts), sur des programmes écrits à la main ;
- le service (chaines.py) : un bloc se lit en entier et dans l'ordre depuis sa première vidéo, « en cours de route » prend
  la bonne vidéo au bon instant ; le Guide et le téléphone reçoivent la même chose qu'avant ;
- la page dans la vraie appli, sans fenêtre visible, en Bureau et en Canapé : aucun bloc réuni illisible, les flèches les
  parcourent tous, le panneau donne leurs titres, le focus ne se perd ni quand la fenêtre avance ni quand « Depuis le
  début » disparaît, et la fenêtre principale reçoit bien tous les fichiers du bloc.

Lancement : python test_chaines_regroupees.py   (code de sortie 1 si un contrôle échoue)
"""
import json
import os
import runpy
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
sys.path.insert(0, str(ICI))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

import test_chaines  # noqa: E402  (service nourri sans base)
import test_places_ecran as ecran  # noqa: E402  (outils pour lire l'écran et presser une touche)
from mire import chaines, guide, telecommande  # noqa: E402
from mire.constantes import FICHE_INTROUVABLE, RAYON_ATTENTE, RAYON_FILMS, RAYON_MUSIQUE, RAYON_PERSO, RAYON_SERIES  # noqa: E402

VARIABLE_MODE = "ESSAI_REGROUPEES_MODE"     # posée : ce processus est Mire
JOUR, HEURE = "2026-12-21", "20:47"         # un lundi, pendant l'attente du film du soir (20 h 50)
SOIREE = datetime(2026, 12, 21, 20, 47)
DEBUT_MIN, DUREE_MIN = 20 * 60 + 30, 180
LISIBLE_MIN = 16                            # ce que dure 5,6 u à la largeur ordinaire de la page
LARGEURS = (1440, 1100, 1900)               # fenêtre au départ, resserrée, élargie
RETRAIT_MAX_PX, PAS_RETRAIT_PX = 80, 20     # de quoi amener la ligne tenue au bas de la grille
DELAI_MAX_S = 150
MARQUE = "CONTROLES "
SECONDES_PAR_TITRE = 60

# Durées, en minutes, de vidéos perso qui n'ont pas de quoi porter un nom, quelques-unes un peu plus longues au milieu.
DUREES_PERSO = (2, 1.5, 3, 4, 1, 5, 8, 2.5, 1, 3, .8, 2, 14, 1.2, 2, 3.5, 4.5, 11, 2, 3, 1.4, 2.2, 1.8, 1, 2.7, 3.3, 19, 2.1, 1.6, 1)
echecs: list[str] = []


def controler(nom: str, obtenu, attendu=True) -> None:
    reussi = obtenu == attendu
    print(f"  {'ok    ' if reussi else 'ÉCHEC '} {nom}" + ("" if reussi else f"\n         attendu {attendu!r}, obtenu {obtenu!r}"))
    if not reussi:
        echecs.append(nom)


# --- La règle seule ---

def suite(*durees: float, debut: float = 0, rayon: str = RAYON_PERSO) -> list[dict]:
    """Des programmes qui se suivent, chacun nommé par son rang."""
    programmes = []
    for rang, duree in enumerate(durees):
        programmes.append({"debut": debut, "fin": debut + duree, "titre": f"t{rang}", "precision": "", "rayon": rayon, "clips": 1})
        debut += duree
    return programmes


def essais_de_la_regle() -> None:
    print("Règle")

    def nombres(programmes: list[dict], debut: float = 0, fin: float = 180) -> list[int]:
        return [b["nombre"] for b in guide.reunir_les_courts(programmes, debut, fin, LISIBLE_MIN)]

    bloc = guide.reunir_les_courts(suite(3, 3, 3, 3, 3, 3), 0, 180, LISIBLE_MIN)[0]
    controler("six vidéos de 3 minutes font un bloc, avec ses heures et ses titres",
              (bloc["titre"], bloc["debut"], bloc["fin"], bloc["titres"]), ("6 vidéos", 0, 18, [f"t{n}" for n in range(6)]))
    controler("un bloc lisible ne grandit plus", nombres(suite(*[4] * 8)), [4, 4])
    controler("le reste trop étroit rejoint le bloc d'avant", nombres(suite(*[4] * 9)), [4, 5])
    controler("un film ne se joint à personne", nombres(suite(3, 90, 3, 3, 3, 3, 3, 3)), [1, 1, 6])
    controler("une vidéo courte isolée entre deux films garde son nom",
              [b["titre"] for b in guide.reunir_les_courts(suite(60, 2, 60), 0, 180, LISIBLE_MIN)], ["t0", "t1", "t2"])
    controler("des épisodes de 13 minutes gardent chacun le leur", nombres(suite(13, 13, 13, rayon=RAYON_SERIES)), [1, 1, 1])
    controler("coupé par le bord gauche, un bloc compte ce qui se voit", nombres(suite(12, 4, 4, 4, 4), debut=11), [5])
    controler("coupé par le bord droit aussi", nombres(suite(8, 8, 5, 5), fin=18), [4])
    attente = [{**suite(4)[0], "rayon": RAYON_ATTENTE}, *suite(2, 2, 2, 2, 2, 2, 2, 2, debut=4)]
    controler("l'attente du film du soir reste seule", nombres(attente), [1, 8])
    controler("une séance de souvenirs aussi", nombres([{**suite(4)[0], "clips": 5}, *suite(9, 9, debut=4)]), [1, 1, 1])
    controler("un film coupé par minuit aussi : le lire depuis le début durerait deux heures",
              nombres([{**suite(3)[0], "dureeEntiere": 120}, *suite(4, 4, 4, 4, debut=3)]), [1, 4])
    controler("avec un morceau de musique, on dit « titres »",
              guide.reunir_les_courts(suite(3, 3) + suite(3, debut=6, rayon=RAYON_MUSIQUE), 0, 180, LISIBLE_MIN)[0]["titre"], "3 titres")
    recus = suite(3, 3)
    guide.reunir_les_courts(recus, 0, 180, LISIBLE_MIN)
    controler("les programmes reçus ne sont pas modifiés", recus, suite(3, 3))


# --- Le service des chaînes ---

def bibliotheque_de_courts() -> list[dict]:
    medias = [test_chaines.media(f"films/Long {n}.mkv", RAYON_FILMS, 100 + n, annee=2000 + n) for n in range(8)]
    medias += [test_chaines.media(f"perso/Clip {n:02d}.mp4", RAYON_PERSO, minutes) for n, minutes in enumerate(DUREES_PERSO)]
    return medias


def essais_du_service() -> None:
    print("Service")
    service = test_chaines.ChainesFictives(bibliotheque_de_courts(), lambda: SOIREE)
    brutes = {ligne["numero"]: ligne["programmes"] for ligne in service.antenne(DEBUT_MIN, DUREE_MIN)}
    lignes = {ligne["numero"]: ligne["programmes"] for ligne in service.antenneRegroupee(DEBUT_MIN, DUREE_MIN, LISIBLE_MIN)}
    courts = lignes[chaines.NUMERO_COURTS]
    controler("Souvenirs garde sa ligne telle quelle", lignes[chaines.NUMERO_SOUVENIRS], brutes[chaines.NUMERO_SOUVENIRS])
    controler("Formats courts : mêmes titres qu'avant, dans le même ordre",
              [t for b in courts for t in b.get("titres", [b["titre"]])], [p["titre"] for p in brutes[chaines.NUMERO_COURTS]])
    controler("Formats courts : les blocs se suivent sans trou", all(a["fin"] == b["debut"] for a, b in zip(courts, courts[1:])))

    # Lire un bloc : ses fichiers sont ceux des programmes qu'il couvre, ni plus ni moins.
    for quand, reuni in (("en cours", next(b for b in courts if b["debut"] <= 1247 < b["fin"])), ("à venir", next(b for b in courts if b["debut"] > 1247 and b["nombre"] > 1))):
        controler(f"bloc {quand} : c'est un bloc réuni", reuni["nombre"] > 1)
        lu = service.lecture(chaines.NUMERO_COURTS, reuni["debut"], reuni["fin"])
        controler(f"bloc {quand}, depuis le début : toutes ses vidéos, dans l'ordre", [Path(c).stem for c in lu["chemins"]], reuni["titres"])
        controler(f"bloc {quand}, depuis le début : la première, à zéro, et le bandeau dit le bloc",
                  (lu["rang"], lu["position"], lu["titre"], lu["enDirect"], round(lu["fin"], 6)), (0, 0.0, reuni["titre"], False, round(reuni["fin"], 6)))
    seul = service.lecture(chaines.NUMERO_COURTS, courts[0]["debut"])
    controler("sans fin de bloc (cartouche, téléphone) : le programme seul, comme avant", len(seul["chemins"]), 1)

    # En cours de route : ce qui passe à cet instant, là où l'antenne en est.
    en_direct = service.lecture(chaines.NUMERO_COURTS, -1)
    a_l_antenne = next(p for p in brutes[chaines.NUMERO_COURTS] if p["debut"] <= 1247 < p["fin"])
    ecoule = (1247 - a_l_antenne["debut"]) * SECONDES_PAR_TITRE
    controler("en cours de route : la vidéo à l'antenne", [Path(c).stem for c in en_direct["chemins"]], [a_l_antenne["titre"]])
    controler("en cours de route : au bon instant", abs(en_direct["position"] - (ecoule if ecoule >= chaines.SEUIL_DEBUT_S else 0)) < 0.01)

    # Un bloc à cheval sur minuit se lit sur les deux journées.
    tard = test_chaines.ChainesFictives(bibliotheque_de_courts(), lambda: datetime(2026, 12, 21, 23, 40))
    nuit = next(ligne for ligne in tard.antenneRegroupee(23 * 60 + 30, DUREE_MIN, LISIBLE_MIN) if ligne["numero"] == chaines.NUMERO_COURTS)["programmes"]
    minuit = next((b for b in nuit if b["nombre"] > 1 and b["debut"] < 1440 < b["fin"]), None)
    controler("la grille d'essai a un bloc à cheval sur minuit", minuit is not None)
    if minuit:
        controler("ce bloc se lit en entier", [Path(c).stem for c in tard.lecture(chaines.NUMERO_COURTS, minuit["debut"], minuit["fin"])["chemins"]], minuit["titres"])


def essais_des_autres_ecrans() -> None:
    print("Guide et téléphone")
    service = test_chaines.ChainesFictives(bibliotheque_de_courts(), lambda: SOIREE)
    courts = next(r for r in service.leGuide()["rangees"] if r["numero"] == chaines.NUMERO_COURTS)["programmes"]
    controler("le Guide garde ses blocs coupés à la demi-heure et ses mots",
              all(b["titre"] == f"{b['nombre']} vidéos courtes" and "titres" not in b for b in courts if b["nombre"] > 1) and any(b["nombre"] > 1 for b in courts))
    au_telephone = next(c for c in telecommande.chaines_pour_telephone(service) if c["numero"] == chaines.NUMERO_COURTS)
    controler("le téléphone dit la vidéo qui passe, pas un bloc", au_telephone["titre"], service.programme(chaines.NUMERO_COURTS, 1247)["titre"])


# --- Dans le processus de Mire : la page ---

def valeur(objet, nom: str):
    """Une propriété QML « var », en valeurs Python."""
    lue = objet.property(nom)
    return lue.toVariant() if hasattr(lue, "toVariant") else lue


def controles_de_la_page(fenetre) -> list[tuple]:
    from PySide6.QtCore import Q_ARG, QMetaObject
    from PySide6.QtQml import qmlContext

    page = ecran.premier(fenetre.contentItem(), "PageChaines")
    liste = next(e for e in ecran.descendants(page) if ecran.type_de(e) == "QQuickListView" and e.property("headerItem") is not None)
    service = qmlContext(fenetre).engine().rootContext().contextProperty("chaines")
    controles = []
    hauteur = fenetre.height()

    def bouton(texte: str):
        return next(e for e in ecran.descendants(page) if ecran.type_de(e) == "Bouton" and e.property("texte") == texte)

    def tenu() -> str:
        """Ce que tient la télécommande : « grille », le texte d'un bouton, ou rien si le focus est ailleurs ou caché."""
        element = fenetre.activeFocusItem()
        if element is None or not element.isVisible():
            return ""
        return "grille" if liste.isAncestorOf(element) else element.property("texte") or ""

    def programmes(numero: int) -> list[dict]:
        return next(ligne for ligne in valeur(page, "lignes") if ligne["numero"] == numero)["programmes"]

    def mettre_a_l_heure(heure: int, minute: int) -> None:
        service._horloge = lambda: datetime(2026, 12, 21, heure, minute)
        QMetaObject.invokeMethod(page, "avancer")
        ecran.attendre()

    def aller_a(numero: int) -> None:
        for _ in range(numero):
            if valeur(page, "choix")["numero"] == numero:
                return
            ecran.appuyer(fenetre, "Down")

    def aller_au_bloc(debut: float) -> None:
        """Gauche ou Droite jusqu'au bloc qui commence là. Borné : une flèche sans effet ne doit pas bloquer l'essai."""
        for _ in range(len(programmes(chaines.NUMERO_COURTS))):
            actuel = valeur(page, "choix")["debut"]
            if actuel == debut or tenu() != "grille":
                return
            ecran.appuyer(fenetre, "Right" if actuel < debut else "Left")

    # À l'ouverture, le panneau montre l'attente du film du soir : elle ne se reprend pas à son début.
    depuis_le_debut = bouton("Depuis le début")
    controles.append(("pendant l'attente, « Depuis le début » est caché", (valeur(page, "programmeChoisi")["rayon"], depuis_le_debut.isVisible()), (RAYON_ATTENTE, False)))
    bouton("Prendre en cours de route").forceActiveFocus()
    ecran.appuyer(fenetre, "Right")
    controles.append(("pendant l'attente, Droite ne perd pas le focus", tenu(), "Prendre en cours de route"))

    # Aucun bloc réuni n'est trop étroit pour son texte, quelle que soit la largeur de la fenêtre.
    for largeur in LARGEURS:
        fenetre.resize(largeur, fenetre.height())
        ecran.attendre()
        piste = page.width() - page.property("marge") - page.property("colonne")
        debut, duree, lisible = page.property("debut"), page.property("fenetreMin"), page.property("lisibleMin")
        blocs = programmes(chaines.NUMERO_COURTS)
        etroits = [rang for rang, b in enumerate(blocs)
                   if b["nombre"] > 1 and (min(b["fin"], debut + duree) - max(b["debut"], debut)) * piste / duree < page.property("largeurLisible") - ecran.TOLERANCE_PX]
        # Un bloc ne reste étroit qu'enfermé entre deux vidéos assez longues pour garder leur nom.
        enfermes = [rang for rang in etroits if all(b["nombre"] == 1 and b["fin"] - b["debut"] >= lisible for b in blocs[max(0, rang - 1):rang] + blocs[rang + 1:rang + 2])]
        controles += [(f"fenêtre de {largeur} px : des vidéos courtes sont réunies", any(b["nombre"] > 1 for b in blocs)),
                      (f"fenêtre de {largeur} px : un bloc réuni a la largeur de son texte, sauf enfermé entre deux longues vidéos", etroits, enfermes)]
    fenetre.resize(LARGEURS[0], fenetre.height())
    ecran.attendre()

    # Les flèches : jusqu'à Formats courts, puis tous ses blocs dans un sens et dans l'autre.
    QMetaObject.invokeMethod(page, "entrerGrille")
    aller_a(chaines.NUMERO_COURTS)
    controles.append(("Bas mène à Formats courts, le focus sur un bloc", (valeur(page, "choix")["numero"], tenu()), (chaines.NUMERO_COURTS, "grille")))
    blocs = [b["debut"] for b in programmes(chaines.NUMERO_COURTS)]
    for touche, attendus in (("Left", blocs[::-1]), ("Right", blocs)):
        vus = [valeur(page, "choix")["debut"]]
        while vus[-1] != attendus[-1] and len(vus) <= len(blocs):
            ecran.appuyer(fenetre, touche)
            vus.append(valeur(page, "choix")["debut"])
        controles.append((f"{touche} passe par tous les blocs, un à un", vus, attendus[attendus.index(vus[0]):] if vus[0] in attendus else attendus))
    ecran.appuyer(fenetre, "Right")
    controles.append(("au bout de la ligne, Droite ne perd pas le focus", (tenu(), valeur(page, "choix")["debut"]), ("grille", blocs[-1])))

    # Les titres d'un bloc réuni donnent une ligne de plus au panneau, que la grille perd en hauteur : la ligne tenue reste
    # entière. À plusieurs hauteurs de fenêtre, pour ne pas dépendre d'un ajustement heureux.
    coupes = []
    for retrait in range(0, RETRAIT_MAX_PX + 1, PAS_RETRAIT_PX):
        fenetre.resize(LARGEURS[0], hauteur - retrait)
        premier = programmes(chaines.NUMERO_CINE)[-1]
        page.setProperty("choix", {"numero": chaines.NUMERO_CINE, "debut": premier["debut"], "fin": premier["fin"]})
        QMetaObject.invokeMethod(page, "entrerGrille")
        QMetaObject.invokeMethod(liste, "positionViewAtBeginning")
        ecran.attendre()
        aller_a(chaines.NUMERO_COURTS)
        haut = ecran.place(fenetre.activeFocusItem(), liste)[1]
        if tenu() != "grille" or haut < 0 or haut + fenetre.activeFocusItem().height() > liste.height():
            coupes.append(retrait)
    controles.append(("le bloc tenu est entier à l'écran, à toutes les hauteurs de fenêtre", coupes, []))
    fenetre.resize(LARGEURS[0], hauteur)
    ecran.attendre()

    # Le panneau : les titres du bloc choisi, après son horaire.
    reuni = next(b for b in programmes(chaines.NUMERO_COURTS) if b["nombre"] > 1 and b["debut"] > page.property("maintenant"))
    aller_au_bloc(reuni["debut"])
    lignes_du_panneau = [e.property("text") for e in ecran.descendants(page) if e.isVisible() and isinstance(e.property("text"), str) and "Commence à" in e.property("text")]
    controles.append(("le panneau donne tous les titres du bloc", len(lignes_du_panneau) == 1 and lignes_du_panneau[0].endswith(" · ".join(reuni["titres"]))))

    # La demi-heure change : les premières vidéos du bloc sortent de la fenêtre, il n'a plus le même début.
    pas = page.property("pasGraduation")
    fins = [p["fin"] for ligne in service.antenne(DEBUT_MIN, DUREE_MIN) if ligne["numero"] == chaines.NUMERO_COURTS for p in ligne["programmes"]]
    a_cheval, demi_heure = next(((b, h) for b in programmes(chaines.NUMERO_COURTS) for h in range(DEBUT_MIN + pas, DEBUT_MIN + DUREE_MIN, pas)
                                 if b["nombre"] > 1 and any(b["debut"] < fin <= h < b["fin"] for fin in fins)), (None, 0))
    controles.append(("la grille d'essai a un bloc réuni à cheval sur une demi-heure", a_cheval is not None))
    aller_au_bloc(a_cheval["debut"])
    mettre_a_l_heure(*divmod(demi_heure + 1, 60))
    choix = valeur(page, "choix")
    controles.append(("la fenêtre avance : la télécommande tient encore ce qui reste du bloc",
                      (choix["numero"], choix["debut"] > a_cheval["debut"], choix["debut"] < a_cheval["fin"], tenu()), (chaines.NUMERO_COURTS, True, True, "grille")))

    # Le programme finit pendant que la télécommande est sur « Depuis le début », qui disparaît.
    mettre_a_l_heure(20, 47)
    QMetaObject.invokeMethod(page, "entrerGrille")
    aller_a(chaines.NUMERO_COURTS)
    en_cours = next(b for b in programmes(chaines.NUMERO_COURTS) if b["debut"] <= 1247 < b["fin"])
    aller_au_bloc(en_cours["debut"])
    bouton("Prendre en cours de route").forceActiveFocus()
    ecran.appuyer(fenetre, "Right")
    controles.append(("sur un bloc en cours, Droite mène à « Depuis le début »", tenu(), "Depuis le début"))
    mettre_a_l_heure(*divmod(int(en_cours["fin"]) + 1, 60))
    # « Regarder maintenant » si le bloc fini est encore dans la fenêtre ; sinon le panneau est passé à un autre programme.
    controles.append(("le bloc finit : le focus passe au bouton principal", tenu() in ("Regarder maintenant", "Prendre en cours de route")))

    # OK sur un bloc à venir : la fenêtre reçoit tous ses fichiers, dans l'ordre. En dernier, le lecteur couvre la page.
    mettre_a_l_heure(20, 47)
    QMetaObject.invokeMethod(page, "entrerGrille")
    aller_a(chaines.NUMERO_COURTS)
    demandes = []
    page.regarder.connect(lambda *mots: demandes.append(mots))
    reuni = next(b for b in programmes(chaines.NUMERO_COURTS) if b["nombre"] > 1 and b["debut"] > 1247)
    aller_au_bloc(reuni["debut"])
    ecran.appuyer(fenetre, "Return")
    controles += [("OK demande le bloc entier, de son début à sa fin", demandes, [(chaines.NUMERO_COURTS, reuni["debut"], reuni["fin"])]),
                  ("la fenêtre principale met tout le bloc dans la file", ([Path(c).stem for c in valeur(fenetre, "file")], fenetre.property("rangFile")), (reuni["titres"], 0))]
    # Un fichier du bloc renommé pendant la lecture : la file le retrouve sous son nouveau nom, à sa place.
    dernier = valeur(fenetre, "file")[-1]
    QMetaObject.invokeMethod(fenetre, "suivreDeplacements", Q_ARG("QVariant", {dernier: "Z:/essai/Renommé.mkv"}))
    controles.append(("un fichier du bloc renommé reste dans la file", [Path(c).stem for c in valeur(fenetre, "file")], [*reuni["titres"][:-1], "Renommé"]))
    return controles


def jouer_la_page() -> None:
    from PySide6.QtCore import QTimer

    from mire import essais_gestes

    def juger(fenetre) -> None:
        try:
            controles = [(libelle, *(reste if len(reste) == 2 else (reste[0], True))) for libelle, *reste in controles_de_la_page(fenetre)]
            print(MARQUE + json.dumps([(libelle, repr(obtenu), repr(attendu), obtenu == attendu) for libelle, obtenu, attendu in controles]), flush=True)
        finally:
            fenetre.close()

    essais_gestes.programmer_gestes = lambda fenetre, *_reste: QTimer.singleShot(ecran.DEPART_MS, lambda: juger(fenetre))
    sys.argv = [str(ecran.LANCEUR)]
    runpy.run_path(sys.argv[0], run_name="__main__")


# --- Dans l'essai : une petite base, puis Mire en Bureau et en Canapé ---

def fabriquer_base(donnees: Path, canape: bool) -> None:
    from mire.bibliotheque import Bibliotheque
    from mire.reglages import Reglages

    biblio = Bibliotheque(donnees)
    lignes = [(f"Long métrage {n:02d}", RAYON_FILMS, 82 + 5 * n) for n in range(10)]
    # Avec une chaîne Séries au-dessus, Formats courts est la dernière ligne montrée en Canapé.
    lignes += [(f"Épisode {n}", RAYON_SERIES, 45) for n in range(1, 9)]
    # Des noms assez longs pour que les titres d'un bloc prennent deux lignes du panneau en Canapé.
    lignes += [(f"Vacances au lac {n:02d}", RAYON_PERSO, minutes) for n, minutes in enumerate(DUREES_PERSO)]
    for rang, (titre, rayon, minutes) in enumerate(lignes):
        media = {"chemin": f"Z:/essai/{rayon}/{titre}.mkv", "titre": titre, "sous_titre": "", "rayon": rayon, "genre": "video", "duree": minutes * 60, "position": 0,
                 "ajoute": SOIREE.timestamp() - rang * chaines.JOUR_S, "sonde": 3, "taille": 10**6 + rang, "fiche_etat": FICHE_INTROUVABLE, "vignette": "", "constat": ""}
        if rayon == RAYON_SERIES:
            media |= {"serie": "Hautes Terres", "saison": 1, "episode": int(titre.split()[1])}
        biblio.base.execute(f"INSERT INTO medias ({','.join(media)}) VALUES ({','.join('?' * len(media))})", tuple(media.values()))
    biblio.base.commit()
    biblio.fermer()
    reglages = Reglages(donnees / "reglages.json", lambda _chemin: RAYON_FILMS)
    for cle, choisi in (("depart", "fait"), ("fiches_en_ligne", False), ("canape", "oui" if canape else "non")):
        reglages.regler(cle, choisi)


def resultats_en_mode(mode: str, donnees: Path) -> list[tuple]:
    env = ecran.environnement(MIRE_DONNEES=str(donnees), MIRE_OUVERTURE="aucune", MIRE_VUE="chaines", MIRE_HEURE=HEURE, MIRE_JOUR=JOUR, **{VARIABLE_MODE: mode})
    mire = subprocess.run([sys.executable, __file__], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_MAX_S)
    ligne = next((ligne for ligne in mire.stdout.splitlines() if ligne.startswith(MARQUE)), None)
    erreurs = [e for e in mire.stderr.splitlines() if "PageChaines.qml" in e]
    sans_erreur = ("aucune erreur QML dans la page", repr(erreurs[:3]), "[]", not erreurs)
    if ligne is None:
        return [("la page a été jouée jusqu'au bout", f"code {mire.returncode}, {mire.stderr[-1500:]}", "", False)]
    return [*json.loads(ligne[len(MARQUE):]), sans_erreur]


def essais_de_la_page() -> None:
    modes = {"Bureau": False, "Canapé": True}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        for mode, canape in modes.items():
            (Path(nom) / mode).mkdir()
            fabriquer_base(Path(nom) / mode, canape)
        with ThreadPoolExecutor(len(modes)) as equipe:
            resultats = dict(zip(modes, equipe.map(lambda mode: resultats_en_mode(mode, Path(nom) / mode), modes)))
    for mode, controles in resultats.items():
        print(mode)
        for libelle, obtenu, attendu, reussi in controles:
            print(f"  {'ok    ' if reussi else 'ÉCHEC '} {libelle}" + ("" if reussi else f"\n         attendu {attendu}, obtenu {obtenu}"))
            if not reussi:
                echecs.append(f"{mode} : {libelle}")


def main() -> int:
    from PySide6.QtCore import QCoreApplication

    appli = QCoreApplication.instance() or QCoreApplication(sys.argv)  # noqa: F841 (les minuteries du service en ont besoin)
    essais_de_la_regle()
    essais_du_service()
    essais_des_autres_ecrans()
    essais_de_la_page()
    print("Vidéos courtes réunies : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    return 1 if echecs else 0


if __name__ == "__main__":
    if os.environ.get(VARIABLE_MODE):
        jouer_la_page()
    else:
        sys.exit(main())
