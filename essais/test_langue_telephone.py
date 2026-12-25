"""
Essai : la page du téléphone dans la langue de Mire, dans un vrai navigateur contre le vrai serveur.

Contrôle : la page et telephone_textes.py disent les mêmes textes, aucun français ne reste en anglais, une page ouverte
suit un changement de langue, rien ne dépasse d'un petit écran, et en français la page est servie telle qu'elle est écrite.
Les données sont inventées et le serveur n'écoute que sur ce poste. Sans Edge ni Chrome, l'écran n'est pas essayé, et c'est dit.

Lancement : python test_langue_telephone.py [dossier]   (code de sortie 1 si un contrôle échoue ; dossier : où ranger des photos)
"""
import os
import re
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from PySide6.QtGui import QGuiApplication  # noqa: E402

import navigateur  # noqa: E402
from mire import categories, langue, telephone_textes  # noqa: E402
from mire.telecommande import Telecommande, regle_de_contenu  # noqa: E402

DOSSIER_APPLI = Path(__file__).parent.parent / "appli" / "mire"
PETIT_ECRAN = (360, 740)
RESULTATS = []
# Un nom de famille piégé : il ne doit pas se prendre pour un trou de la phrase qui le porte.
FAMILLE = "Drama %1"
TITRES = [{"cle": f"k{n}", "id": f"k{n}", "titre": f"Movie {n}", "precision": "1h 30", "encre": "jaune", "genre": "video", "image": False, "vu": n == 1} for n in range(3)]
FICHE = TITRES[0] | {"duree": 4680, "reprise": 1234, "annee": 1926, "resume": "An engineer chases the spies."}
EN_LECTURE = {"enLecture": True, "titre": "The General", "duree": 4680, "position": 1234, "volume": 70, "pisteSon": "English 5.1", "aSuivre": 3, "soiree": True}
# Un bouton dont le texte est plus large que lui. « coupe » : ceux-là se terminent par « … », c'est voulu.
DEPASSENT = """[...document.querySelectorAll('button, h1, #libelle-suite')].filter(e => e.offsetParent && e.scrollWidth > e.clientWidth + 1
  && getComputedStyle(e).display !== 'inline').map(e => e.textContent.trim())"""
# Ce que l'utilisateur lit ou entend : textes de toute la page, ouverte ou non, et noms donnés aux lecteurs d'écran.
TOUT_LE_TEXTE = """[document.title, document.querySelector('#telephone').textContent,
  ...[...document.querySelectorAll('[aria-label], [placeholder]')].map(e => (e.getAttribute('aria-label') || '') + ' ' + (e.placeholder || ''))].join(' | ')"""


def controler(quoi: str, obtenu, attendu=True) -> None:
    RESULTATS.append(obtenu == attendu)
    print(f"  {'ok    ' if RESULTATS[-1] else 'ÉCHEC '} {quoi}" + ("" if RESULTATS[-1] else f" : {obtenu!r} au lieu de {attendu!r}"))


class ReglagesFactices:
    def valeur(self, _cle: str) -> str:
        return "oui"

    def regler(self, _cle: str, _valeur) -> None:
        return


def textes_de_la_page() -> tuple[set[str], str]:
    """Les textes que la page montre, relevés dans son code ; et ce qui reste du script une fois ses textes et commentaires ôtés."""
    page = (DOSSIER_APPLI / "telephone" / "page.html").read_text(encoding="utf-8")
    html, script = page[page.index("<body>"):].split('<script type="application/json"', 1)
    html = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)
    textes = {t.strip() for t in re.findall(r">([^<>]*[A-Za-zÀ-ÿ][^<>]*)<", html)} | set(re.findall(r'(?:aria-label|placeholder)="([^"]+)"', html))
    textes |= set(re.findall(r"<title>(.*?)</title>", page))
    appel = re.compile(r"dire\('((?:[^'\\]|\\.)*)'")
    textes |= {t.replace("\\'", "'") for t in appel.findall(script)}
    reste = re.sub(r"(?m)(^|\s)//.*$", "", appel.sub("", script))
    return textes, reste


def essai_de_la_liste() -> None:
    textes, reste = textes_de_la_page()
    controler("chaque texte de la page est relevé", textes - set(telephone_textes.TEXTES), set())
    controler("rien n'est relevé qui n'y soit plus", set(telephone_textes.TEXTES) - textes, set())
    oublies = [ligne.strip() for ligne in reste.splitlines() if re.search(r"[À-ÖØ-öø-ÿ«»]", ligne)]
    controler("aucun texte accentué du script n'échappe à dire()", oublies, [])


def essai_de_la_page_servie(application) -> None:
    ecrite = (DOSSIER_APPLI / "telephone" / "page.html").read_bytes()
    langue.charger(application, "fr")
    controler("en français, la page est servie telle quelle", telephone_textes.page(DOSSIER_APPLI) == ecrite)
    langue.charger(application, "en")
    servie = telephone_textes.page(DOSSIER_APPLI)
    controler("en anglais, elle porte ses textes et sa langue", (b'<html lang="en">' in servie, b"Link this phone" in servie), (True, True))
    controler("la règle de contenu n'autorise rien de plus", regle_de_contenu(servie), regle_de_contenu(ecrite))


def essai_a_l_ecran(application, photos: Path | None) -> None:
    navigateur.LARGEUR, navigateur.HAUTEUR = PETIT_ECRAN
    langue.charger(application, "en")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        telecommande = Telecommande(Path(dossier), DOSSIER_APPLI, ReglagesFactices(), hote="127.0.0.1")
        chaines = [{"numero": 1, "nom": "Movies", "titre": "The General", "part": 40, "ensuite": "Nosferatu, 9:40 PM"}]
        rayon = {"titres": TITRES, "famille": "f", "familles": [{"cle": "f", "nom": FAMILLE, "nombre": 3}, {"cle": "tout", "nom": "All", "nombre": 3}]}
        telecommande.fournisseurs = {
            "chaines": lambda _t: {"chaines": chaines}, "suite": lambda _t: {"suite": TITRES}, "recherche": lambda _t: {"resultats": TITRES},
            "rayons": lambda _t: {"rayons": [{"nom": n, "libelle": categories.nom_affiche(n), "nombre": 1 + 41 * (n == "Films"), "encre": "jaune"} for n in ("Films", "Vidéos perso")]},
            "rayon": lambda _t: rayon, "titre": lambda _t: {"titre": FICHE}}
        try:
            page = navigateur.Navigateur(application.processEvents)
        except (TimeoutError, OSError) as panne:
            print(f"Navigateur inutilisable ici, écran non essayé : {panne}")
            return
        with page:
            def regarder(nom: str) -> None:
                page.patienter(0.3)
                controler(f"{langue.courante()}, {nom} : rien ne dépasse sur un petit écran", page.evaluer(DEPASSENT), [])
                if photos:
                    page.photographier(photos / f"telephone_{langue.courante()}_{nom}.png")

            def lire(selecteur: str) -> str:
                return page.evaluer(f"document.querySelector({selecteur!r}).textContent.trim()")

            page.ouvrir(telecommande.adresse + "/")
            page.attendre("!document.querySelector('#appairage').hidden")
            controler("la page s'annonce en anglais", page.evaluer("[document.documentElement.lang, document.title].join()"), "en,Mire, phone remote")
            regarder("relier")
            page.ouvrir(f"{telecommande.adresse}/?code={telecommande.code}")
            page.attendre("!document.querySelector('main').hidden")
            telecommande.publier(EN_LECTURE | {"sousTitres": langue.tr("Principal", "Sous-titres : aucun")})
            page.attendre("document.querySelector('#etat-lecture').textContent === 'Now playing'")
            controler("la touche des sous-titres ne répète pas son nom", lire("#sous-titres small"), "none")
            controler("la file compte ses titres", lire("#libelle-suite"), "Up next (3)")
            regarder("touches")
            page.toucher("[data-onglet=chaines]")
            page.attendre("!!document.querySelector('[data-chaine]')")
            regarder("chaines")
            page.toucher("[data-onglet=suite]")
            regarder("suite")
            page.toucher("[data-onglet=bibliotheque]")
            page.attendre("!!document.querySelector('[data-rayon=Films]')")
            controler("les rayons portent leur nom anglais, au singulier et au pluriel",
                      page.evaluer("[...document.querySelectorAll('[data-rayon] .corps')].map(e => [...e.children].map(c => c.textContent).join(' '))"),
                      ["Movies 42 titles", "Home Videos 1 title"])
            regarder("rayons")
            page.toucher("[data-rayon=Films]")
            page.attendre("!!document.querySelector('[data-titre]')")
            controler("le rayon ouvert aussi", lire("#biblio-titre"), "Movies")
            regarder("rayon")
            page.evaluer("(() => { const c = document.querySelector('#biblio-filtre'); c.value = 'zzz'; c.dispatchEvent(new Event('input')); return 0; })()")
            page.attendre("!document.querySelector('#vide-biblio').hidden")
            controler("le filtre dit où il a cherché, nom piégé compris", lire("#vide-biblio"), f"Nothing has this name in “{FAMILLE}”.")
            page.evaluer("(() => { const c = document.querySelector('#biblio-filtre'); c.value = ''; c.dispatchEvent(new Event('input')); return 0; })()")
            page.attendre("!!document.querySelector('[data-titre=k0]')")
            page.toucher("[data-titre=k0]")
            page.attendre("!!document.querySelector('#fiche h2')")
            controler("la fiche dit la durée et la reprise à l'anglaise", (lire("#fiche .meta"), lire("#fiche .pleine")), ("1926 · 1h 18", "Resume at 20:34"))
            regarder("fiche")
            restes = [t for t in telephone_textes.TEXTES if re.search(r"[À-ÖØ-öø-ÿ]| (?:de|du|le|la|les|ce|ne) ", t) and t in page.evaluer(TOUT_LE_TEXTE)]
            controler("aucun texte français ne reste", restes, [])

            # Les autres langues livrées, dans la page restée ouverte : elle se recharge seule.
            for code in set(langue.LANGUES) - {langue.LANGUE_D_ORIGINE, "en"}:
                langue.charger(application, code)
                # « ?. » : pendant le rechargement, la page n'a pas encore ses éléments.
                page.attendre(f"document.documentElement?.lang === '{code}' && document.querySelector('main')?.hidden === false"
                              " && !!document.querySelector('#libelle-suite')?.textContent.includes('3')")
                regarder("touches")
                for onglet, arrive in (("chaines", "[data-chaine]"), ("suite", "[data-onglet=suite]"), ("bibliotheque", "[data-rayon=Films]")):
                    page.toucher(f"[data-onglet={onglet}]")
                    page.attendre(f"!!document.querySelector('{arrive}')")
                    regarder(onglet)
                page.toucher("[data-rayon=Films]")
                page.attendre("!!document.querySelector('[data-titre=k0]')")
                page.toucher("[data-titre=k0]")
                page.attendre("!!document.querySelector('#fiche h2')")
                regarder("fiche")
                restes = [t for t in telephone_textes.TEXTES if re.search(r"[À-ÖØ-öø-ÿ]| (?:de|du|le|la|les|ce|ne) ", t) and t in page.evaluer(TOUT_LE_TEXTE)]
                controler(f"{code} : aucun texte français ne reste", restes, [])

            langue.charger(application, "fr")
            controler("Mire repasse en français : la page ouverte suit", page.attendre("document.documentElement?.lang === 'fr'"))
            page.attendre("document.querySelector('main')?.hidden === false && document.querySelector('#etat-lecture')?.textContent === 'En lecture'")
            controler("... sans redonner le code, et entière", (page.evaluer("document.querySelector('#appairage').hidden"), lire("[data-onglet=chaines]"), lire("#soiree")),
                      (True, "Chaînes", "Soirée"))
            controler("le navigateur ne reproche rien à la page", [p for p in page.plaintes() if "/favicon.ico" not in p], [])
        telecommande.fermer()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    application = QGuiApplication(sys.argv)
    essai_de_la_liste()
    essai_de_la_page_servie(application)
    if navigateur.trouver():
        essai_a_l_ecran(application, Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    else:
        print("Ni Edge ni Chrome sur ce poste : écran non essayé.")
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
