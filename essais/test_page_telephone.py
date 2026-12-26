"""
Essai : la page du téléphone, ouverte dans un vrai navigateur sans fenêtre, contre le vrai serveur.

Ce que les essais du serveur ne voient pas : la règle de contenu (CSP) qui bloquerait le script ou les images, le QR
code qui doit relier sans rien demander, une touche éteinte qui agit quand même, une liste de milliers de titres.
Les données sont inventées et le serveur n'écoute que sur ce poste. Sans Edge ni Chrome, l'essai est passé en le disant.

Lancement : python test_page_telephone.py [dossier]   (code de sortie 1 si un contrôle échoue ; dossier : où ranger des photos)
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from PySide6.QtCore import QBuffer, QIODevice  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402

import navigateur  # noqa: E402
from mire.telecommande import Telecommande  # noqa: E402

DOSSIER_APPLI = Path(__file__).parent.parent / "appli" / "mire"
NOMBRE_DE_FILMS = 3000
TRANCHE = 100                   # lignes affichées d'un coup (TRANCHE_BIBLIO dans la page)
LIGNES = "document.querySelectorAll('#liste-biblio > *').length"
FAMILLES_DE_SERIES = (("courant", "Enquête", 30), ("animation", "Dessin", 7), ("drama", "Palais", 4), ("documentaire", "Fleuve", 1))
RESULTATS: list[bool] = []


def controler(libelle: str, obtenu, attendu=True) -> None:
    reussi = obtenu == attendu
    RESULTATS.append(reussi)
    print(f"  {'ok    ' if reussi else 'ÉCHEC '} {libelle}" + ("" if reussi else f"\n   attendu : {attendu!r}\n   obtenu  : {obtenu!r}"))


class ReglagesFactices:
    def valeur(self, _cle: str) -> str:
        return "oui"

    def regler(self, _cle: str, _valeur) -> None:
        return


def fabriquer_vignette(dossier: Path) -> Path:
    image = QImage(160, 90, QImage.Format.Format_RGB32)
    image.fill(QColor("#e4cf1c"))
    tampon = QBuffer()
    tampon.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(tampon, "PNG")
    chemin = dossier / "vignette.png"
    chemin.write_bytes(bytes(tampon.data()))
    return chemin


def fournisseurs(vignette: Path) -> dict:
    """Les listes que dresserait Mire, avec des titres inventés."""
    films = [{"cle": f"k{n}", "titre": f"Film {n:04d}", "precision": "1 h 30", "encre": "jaune", "genre": "video", "image": True, "part": 40 if n == 2 else 0}
             for n in range(1, NOMBRE_DE_FILMS + 1)]
    # Un nom de fichier piégé : il doit s'afficher tel quel et ne rien exécuter.
    films[0]["titre"] = "Film 0001 <img src=x onerror=\"window.pirate = 1\">"

    def rayon(texte: str) -> dict:
        nom, _, voulue = texte.partition("\n")
        if nom == "Films":
            return {"titres": films, "familles": [], "famille": ""}
        contenu = {f: [{"nom": f"{titre} {n}", "nombre": n, "cle": ""} for n in range(1, combien + 1)] for f, titre, combien in FAMILLES_DE_SERIES}
        contenu["tout"] = [s for series in contenu.values() for s in series]
        ouverte = voulue or "courant"
        noms = dict(zip(contenu, ("Séries", "Animation", "Dramas asiatiques", "Documentaires", "Tout")))
        return {"series": contenu[ouverte], "famille": ouverte, "familles": [{"cle": f, "nom": noms[f], "nombre": len(s)} for f, s in contenu.items()]}

    return {"rayons": lambda _t: {"rayons": [{"nom": "Films", "nombre": NOMBRE_DE_FILMS, "encre": "jaune"}, {"nom": "Séries", "nombre": 42, "encre": "cyan"}]}, "rayon": rayon,
            "serie": lambda _t: {"titres": films[:3]},
            "titre": lambda cle: {"titre": {"cle": cle, "id": "x", "titre": "Film 0002", "genre": "video", "image": True, "duree": 5400, "encre": "jaune"}},
            "image": lambda _cle: {"chemin": str(vignette)}, "chaines": lambda _t: {"chaines": []}, "suite": lambda _t: {"suite": []},
            "recherche": lambda _t: {"resultats": []}}


def essayer_les_erreurs(page: navigateur.Navigateur, adresse: str, photos: Path | None) -> None:
    """Une erreur et une panne se disent par un signe et le blanc de crête : le rouge nomme les playlists (C3 de l'audit 0.96.1)."""
    page.ouvrir(adresse)
    page.attendre("!document.querySelector('#appairage').hidden")
    signe = "getComputedStyle(document.querySelector('{}'), '::before').content.startsWith('\"!\"')"
    controler("sans erreur, pas de signe", page.evaluer(signe.format("#erreur")), False)
    page.evaluer("document.querySelector('#code').value = '12'; document.querySelector('#relier').click(); 0")
    page.attendre("document.querySelector('#erreur').textContent !== ''")
    if photos:
        page.photographier(photos / "telephone_erreur.png")
    page.evaluer("document.querySelector('#bandeau').hidden = false; document.querySelector('main').hidden = false; 0")
    if photos:
        page.photographier(photos / "telephone_panne.png")
    for quoi, selecteur, propriete in (("l'erreur du code", "#erreur", "color"), ("le bandeau de panne", "#bandeau", "borderTopColor")):
        controler(f"{quoi} porte un signe", page.evaluer(signe.format(selecteur)))
        controler(f"{quoi} est en blanc de crête", page.evaluer(f"getComputedStyle(document.querySelector('{selecteur}')).{propriete}"), "rgb(246, 246, 240)")


def essayer_les_touches(page: navigateur.Navigateur, telecommande: Telecommande, recues: list[str]) -> None:
    """Une touche éteinte ne réagit pas : ni vibration, ni effet d'appui, ni requête (I4)."""
    page.evaluer("window.vibrations = 0; navigator.vibrate = () => { window.vibrations++; return true; };"
                 "window.enfonces = 0; new MutationObserver(l => l.forEach(m => { if (m.target.classList.contains('enfonce')) window.enfonces++; }))"
                 ".observe(document.body, { subtree: true, attributes: true, attributeFilter: ['class'] }); 0")
    page.attendre("document.querySelector('#lecture').disabled")
    for touche in ("#lecture", "#piste-son", "#fin-programmes"):
        page.toucher(touche)
        page.patienter(0.2)
    controler("rien en lecture : les touches éteintes n'envoient rien, ne vibrent pas, ne s'enfoncent pas",
              (recues[:], page.evaluer("[window.vibrations, window.enfonces]")), ([], [0, 0]))
    page.toucher("[data-action=ok]")
    page.patienter(0.3)
    controler("une touche allumée agit toujours", (recues[:], page.evaluer("[window.vibrations, window.enfonces > 0]")), (["ok"], [1, True]))
    telecommande.publier({"enLecture": True, "titre": "Film 0002", "duree": 100, "position": 10})
    page.attendre("!document.querySelector('#lecture').disabled")
    page.toucher("#lecture")
    page.patienter(0.3)
    controler("un film joue : sa touche agit", recues[-1], "lecture")


def essayer_le_fil(page: navigateur.Navigateur, telecommande: Telecommande, recues: list[str], photos: Path | None) -> None:
    """Le fil d'avancement se touche et se glisse ; le film saute quand le doigt se lève (P3)."""
    film = {"enLecture": True, "titre": "Film 0002", "duree": 6000, "position": 600, "volume": 65}
    vu = "[document.querySelector('#temps-ecoule').textContent, document.querySelector('#cible').hidden, document.querySelector('#fil').classList.contains('tenu')]"

    def publier(**change) -> None:
        telecommande.publier(film | change)
        page.patienter(1.3)         # la page relit l'état chaque seconde

    publier()
    recues.clear()
    page.glisser("#fil", [0.1, 0.3, 0.5], lever="")
    controler("doigt posé : l'instant visé se lit, rien n'est encore envoyé", (page.evaluer(vu), recues[:]), (["50:00", False, True], []))
    if photos:
        page.photographier(photos / "telephone_fil.png")
    page.patienter(1.3)
    controler("l'état relu chaque seconde n'arrache pas le fil au doigt", page.evaluer(vu), ["50:00", False, True])
    page.lever()
    page.patienter(0.3)
    controler("doigt levé : un seul saut, à l'instant visé", recues[:], ["aller_a:3000"])
    controler("l'anneau ne revient pas en arrière en attendant le film", page.evaluer(vu), ["50:00", True, False])
    publier(position=3004)
    controler("le film y est : la vraie position reprend", page.evaluer(vu)[0], "50:04")
    recues.clear()
    page.toucher("#fil")
    page.patienter(0.2)
    page.glisser("#fil", [0.5, 5])
    page.patienter(0.2)
    controler("un simple appui saute ; au-delà du bout, la fin du titre", recues[:], ["aller_a:3000", "aller_a:6000"])
    # Posé 20 px au-dessus du trait : la zone prise au doigt est plus haute que le dessin.
    controler("le fil se prend sur 44 px de haut au moins", page.evaluer(
        "(() => { const r = document.querySelector('#fil').getBoundingClientRect(), y = r.y + r.height / 2; return [-22, 22].every(d => document.elementFromPoint(r.x + 50, y + d)?.closest('#fil')); })()"))
    controler("le film n'a pas suivi : la page finit par dire où il en est", page.attendre("document.querySelector('#temps-ecoule').textContent === '50:04'", 5))
    recues.clear()
    page.glisser("#fil", [0.2, 0.8], lever="touchCancel")
    page.patienter(0.2)
    controler("geste repris par le système : rien ne saute", (recues[:], page.evaluer(vu)), ([], ["50:04", True, False]))
    page.glisser("#fil", [0.2, 0.8], lever="")
    publier(titre="Film 0003", position=5)
    page.lever()
    page.patienter(0.2)
    controler("le titre change sous le doigt : rien ne saute", (recues[:], page.evaluer(vu)), ([], ["0:05", True, False]))
    publier(titre="Radio", duree=0, position=40)
    page.glisser("#fil", [0.2, 0.8])
    page.patienter(0.2)
    controler("une radio n'a pas de fil à parcourir", (recues[:], page.evaluer("document.querySelector('#fil').getAttribute('aria-disabled')")), ([], "true"))


def essayer_le_niveau(page: navigateur.Navigateur, telecommande: Telecommande, photos: Path | None) -> None:
    """Volume − et + montrent le niveau rendu par le poste, un instant seulement (P3)."""
    niveau = "(() => { const n = document.querySelector('#niveau'); return n.hidden ? null : n.textContent.trim(); })()"
    film = {"enLecture": True, "titre": "Film 0002", "duree": 6000, "position": 600}
    telecommande.publier(film | {"volume": 65})
    page.patienter(1.3)
    controler("sans appui, pas de niveau", page.evaluer(niveau), None)
    # Le poste agit puis publie, comme Principal.qml.
    reponses = iter(({"volume": 70}, {"volume": 70, "muet": True}))
    relais = telecommande.commande.connect(lambda _a, _v: telecommande.publier(film | next(reponses, {"volume": 70})))
    page.toucher("[data-action=son_plus]")
    controler("Volume + : le niveau du poste", page.attendre(f"{niveau} === '70 %'", 1))
    if photos:
        page.photographier(photos / "telephone_volume.png")
    controler("il s'efface de lui-même", page.attendre(f"{niveau} === null", 3))
    page.toucher("[data-action=muet]")
    controler("Muet : « Son coupé »", page.attendre(f"{niveau} === 'Son coupé'", 1))
    telecommande.commande.disconnect(relais)


def essayer_la_bibliotheque(page: navigateur.Navigateur, photos: Path | None) -> None:
    """Trois mille films : par tranches, filtre compris, avec un mot d'attente quand le poste tarde (C2)."""
    page.toucher("[data-onglet=bibliotheque]")
    page.attendre(f"{LIGNES} === 2")
    # La lenteur est posée dans la page : côté serveur elle figerait aussi l'essai, qui partage le fil de Mire.
    page.evaluer("window.vraiFetch = fetch; window.fetch = async (...a) => { await new Promise(f => setTimeout(f, 1500)); return vraiFetch(...a); }; 0")
    page.toucher("[data-rayon=Films]")
    controler("le poste tarde : « Chargement… » s'affiche", page.attendre("document.querySelector('#attente')?.hidden === false", 3))
    if photos:
        page.photographier(photos / "telephone_chargement.png")
    page.attendre(f"{LIGNES} > 2")
    controler("la liste arrive : « Chargement… » disparaît", page.evaluer("document.querySelector('#attente')?.hidden"))
    page.evaluer("window.fetch = window.vraiFetch; 0")
    page.patienter(0.3)
    controler("une tranche seulement au départ", page.evaluer(LIGNES), TRANCHE)
    page.evaluer("document.querySelector('main').scrollTop = 1e7; 0")
    controler("défiler jusqu'en bas amène la suite", page.attendre(f"{LIGNES} >= {2 * TRANCHE}", 5))
    if photos:
        page.photographier(photos / "telephone_liste.png")
    controler("les vignettes s'affichent (cookie et règle de contenu)", page.attendre("[...document.querySelectorAll('.vignette img')].some(i => i.naturalWidth > 0)", 5))
    controler("un titre piégé s'affiche sans rien exécuter", page.evaluer("[window.pirate === undefined, document.querySelector('#liste-biblio .corps span').textContent.includes('<img')]"), [True, True])
    # Le filtre porte sur toute la liste, pas sur les seules lignes déjà affichées.
    page.evaluer("""window.passes = 0; new MutationObserver(() => window.passes++).observe(document.querySelector('#liste-biblio'), { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden'] });
                 const c = document.querySelector('#biblio-filtre');
                 for (const t of ['2', '29', '299', '2999']) { c.value = t; c.dispatchEvent(new Event('input')); } 0""")
    controler("le filtre attend une pause de frappe", page.evaluer("window.passes"), 0)
    controler("il trouve un titre jamais affiché", page.attendre("[...document.querySelectorAll('#liste-biblio > *')].filter(l => !l.hidden).map(l => l.querySelector('.corps span').textContent).join() === 'Film 2999'", 3))
    page.evaluer("document.querySelector('#biblio-filtre').value = 'zzz'; document.querySelector('#biblio-filtre').dispatchEvent(new Event('input')); 0")
    controler("rien ne répond au filtre : c'est dit", page.attendre("document.querySelector('#vide-biblio').textContent === 'Rien ne porte ce nom.'", 3))
    page.evaluer("document.querySelector('#biblio-filtre').value = ''; document.querySelector('#biblio-filtre').dispatchEvent(new Event('input')); 0")
    controler("filtre vidé : la liste revient", page.attendre(f"{LIGNES} === {TRANCHE} && document.querySelector('#vide-biblio').hidden", 3))
    page.toucher("#liste-biblio > :nth-child(2)")
    controler("une ligne ouvre toujours sa fiche", page.attendre("document.querySelector('#fiche h2')?.textContent === 'Film 0002'", 5))


def essayer_les_familles(page: navigateur.Navigateur, photos: Path | None) -> None:
    """Les onglets d'un rayon : une ligne qui défile, un onglet retenu par rayon, un filtre qui suit d'un onglet à l'autre."""
    ouvert = "document.querySelector('#familles [aria-selected=true]')?.dataset.famille"
    premier = "document.querySelector('#liste-biblio .corps span')?.textContent"
    entier = "(() => { const o = document.querySelector('#familles [aria-selected=true]').getBoundingClientRect(); return o.left >= 0 && o.right <= innerWidth; })()"
    page.evaluer("aller([{ quoi: 'rayons' }]); 0")
    page.attendre("!!document.querySelector('[data-rayon=Films]')")
    page.toucher("[data-rayon=Films]")
    page.attendre("!!document.querySelector('[data-titre]')")
    controler("un rayon d'une seule famille n'a pas d'onglets", page.evaluer("document.querySelector('#familles').hidden"))
    page.toucher("#biblio-retour")
    page.attendre("!!document.querySelector('[data-rayon=Séries]')")
    controler("la liste des rayons non plus", page.evaluer("document.querySelector('#familles').hidden"))
    page.toucher("[data-rayon=Séries]")
    page.attendre(f"{ouvert} === 'courant'")
    controler("le rayon s'ouvre sur sa première famille", page.evaluer(f"[{premier}, document.querySelector('#familles').innerText.replace(/\\s+/g, ' ').trim()]"),
              ["Enquête 1", "Séries 30 Animation 7 Dramas asiatiques 4 Documentaires 1 Tout 42"])
    controler("le bord dit qu'il en reste à droite", page.evaluer("document.querySelector('#familles').classList.contains('suite')"))
    if photos:
        page.photographier(photos / "telephone_familles.png")
    page.evaluer("document.querySelector('main').scrollTop = 900; 0")
    page.patienter(0.3)
    controler("les onglets restent en haut de la liste", page.evaluer(
        "Math.abs(document.querySelector('#familles').getBoundingClientRect().top - document.querySelector('main').getBoundingClientRect().top) < 2"))
    if photos:
        page.photographier(photos / "telephone_familles_bas.png")
    page.toucher("[data-famille=drama]")
    page.attendre(f"{ouvert} === 'drama'")
    controler("un autre onglet montre sa famille, depuis le début, en entier dans l'écran",
              page.evaluer(f"[{premier}, {LIGNES}, document.querySelector('main').scrollTop, {entier}]"), ["Palais 1", 4, 0, True])
    if photos:
        page.photographier(photos / "telephone_familles_drama.png")
    page.toucher("[data-serie]")
    page.attendre("!!document.querySelector('[data-titre]')")
    controler("dans une série, plus d'onglets", page.evaluer("document.querySelector('#familles').hidden"))
    page.toucher("#biblio-retour")
    controler("Retour ramène à l'onglet quitté", page.attendre(f"{ouvert} === 'drama'"))
    page.toucher("#biblio-retour")
    page.attendre("!!document.querySelector('[data-rayon=Séries]')")
    page.toucher("[data-rayon=Séries]")
    controler("le rayon rouvre sur l'onglet qu'on y a laissé", page.attendre(f"{ouvert} === 'drama'"))
    page.evaluer("(() => { const f = document.querySelector('#biblio-filtre'); f.value = 'dessin 5'; f.dispatchEvent(new Event('input')); return 0; })()")
    page.patienter(0.4)
    controler("rien de ce nom ici : la page dit où elle a cherché", page.evaluer("document.querySelector('#vide-biblio').textContent"), "Rien ne porte ce nom dans « Dramas asiatiques ».")
    page.toucher("[data-famille=animation]")
    page.attendre(f"{ouvert} === 'animation'")
    controler("ce qu'on a tapé vaut pour l'onglet suivant", page.evaluer(f"[document.querySelector('#biblio-filtre').value, {premier}, {LIGNES}]"), ["dessin 5", "Dessin 5", 1])
    page.toucher("[data-famille=courant]")
    page.evaluer("document.querySelector('#biblio-filtre').value = 'enquête 2'; 0")
    page.attendre(f"{ouvert} === 'courant'")
    controler("ce qu'on tape pendant que le poste répond n'est pas perdu", page.evaluer(f"[document.querySelector('#biblio-filtre').value, {premier}, {LIGNES}]"), ["enquête 2", "Enquête 2", 11])
    if photos:
        page.demander("Emulation.setDeviceMetricsOverride", width=844, height=390, deviceScaleFactor=1, mobile=True)
        page.evaluer("document.querySelector('main').scrollTop = 150; 0")
        page.patienter(0.5)
        page.photographier(photos / "telephone_familles_couche.png")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if not navigateur.trouver():
        print("Ni Edge ni Chrome sur ce poste : essai passé.")
        return 0
    photos = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    appli = QGuiApplication(sys.argv)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        telecommande = Telecommande(Path(dossier), DOSSIER_APPLI, ReglagesFactices(), hote="127.0.0.1")
        recues: list[str] = []
        telecommande.commande.connect(lambda action, valeur: recues.append(action + (":" + valeur if valeur else "")))
        telecommande.fournisseurs = fournisseurs(fabriquer_vignette(Path(dossier)))
        try:
            page = navigateur.Navigateur(appli.processEvents)
        except (TimeoutError, OSError) as panne:
            # Une machine qui ne sait pas lancer son navigateur ne dit rien sur la page : on ne bloque pas pour elle.
            print(f"Navigateur inutilisable ici, essai passé : {panne}")
            return 0
        with page:
            essayer_les_erreurs(page, telecommande.adresse, photos)
            # L'adresse même que porte le QR code (voir Telecommande._get_qr).
            page.ouvrir(f"{telecommande.adresse}/?code={telecommande.code}")
            controler("le QR code relie sans rien demander", page.attendre("document.querySelector('#appairage').hidden && !document.querySelector('main').hidden", 5))
            controler("un appareil est relié", telecommande.appareils, 1)
            controler("le code disparaît de l'adresse", page.evaluer("location.search"), "")
            controler("les polices de Mire se chargent", page.evaluer("document.fonts.load('16px Unbounded').then(f => f.length)"), 1)
            if photos:
                page.patienter(1.2)
                page.photographier(photos / "telephone_touches.png")
            essayer_les_touches(page, telecommande, recues)
            essayer_le_fil(page, telecommande, recues, photos)
            essayer_le_niveau(page, telecommande, photos)
            essayer_la_bibliotheque(page, photos)
            essayer_les_familles(page, photos)
            controler("un script ajouté à la page est refusé", page.evaluer(
                "(() => { const s = document.createElement('script'); s.textContent = 'window.pirate = 2'; document.body.append(s); return window.pirate === undefined; })()"))
            # Attendus : le script refusé ci-dessus, et l'icône d'onglet que tout navigateur réclame (Mire n'en sert pas).
            controler("le navigateur ne reproche rien d'autre à la page",
                      [p for p in page.plaintes() if "Executing inline script" not in p and "/favicon.ico" not in p], [])
        telecommande.fermer()
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    # Sortie directe : des fils du serveur peuvent encore tenir une connexion du navigateur qu'on vient de fermer.
    os._exit(code)
