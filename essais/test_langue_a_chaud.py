"""
Essai : Mire change de langue en marche, et montre alors ce qu'elle montrerait lancée dans cette langue.

Deux Mire sans fenêtre visible, sur la même base factice. L'une est lancée en anglais, l'autre en
français. Chacune visite tous ses écrans, choisit l'anglais dans les réglages, puis les revisite. Elles doivent alors montrer les
mêmes textes : un mot resté en français est un texte que le changement n'a pas fait relire. Les écrans et les gestes sont
ceux de test_debordements.py.

Limites : un écran absent de ses SCENES n'est pas comparé ; les textes lus par un lecteur d'écran non plus.

Lancement : python test_langue_a_chaud.py                    (code de sortie 1 si un écran diffère)
            python test_langue_a_chaud.py --seul Réglages    les seules scènes dont le nom contient ce mot
"""
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import test_debordements as ecrans

DEPART, ARRIVEE = "fr", "en"
# L'heure de fin d'un film suit la vraie horloge, et les deux Mire ne lisent pas à la même minute ; une durée court.
# Le morceau de fond du Guide est tiré au hasard ; chaque Mire a son dossier de données.
QUI_BOUGE = re.compile(r"\b\d{1,2}:\d{2}(\u00a0[AP]M)?|\b\d+ (s|min)\b|Morceau [\d-]+ · Artiste \d+|(froid|chaud)(bureau|canape)_\d")


def lire_les_ecrans(canape: bool, part: int, a_chaud: bool, seulement: str, dossier: Path) -> dict:
    """Une Mire sur sa copie de la base, pour une part des écrans. Rend ses textes, scène par scène."""
    # Les deux choisissent l'anglais après une première visite : pour celle qui le parle déjà, ce choix ne change rien.
    en_plus = {ecrans.VARIABLE_TEXTES: "1", ecrans.VARIABLE_A_CHAUD: ARRIVEE, "MIRE_REGION": ecrans.REGIONS[ARRIVEE]}
    return ecrans.jouer_la_part(canape, part, seulement, dossier, DEPART if a_chaud else ARRIVEE, en_plus, "chaud" if a_chaud else "froid")


def ecrits(textes: list[str]) -> set[str]:
    return {QUI_BOUGE.sub("<variable>", texte.replace(ecrans.TEMOIN, "")) for texte in textes}


def differences(releves: list[dict], reference: list[dict], tort: str) -> list[str]:
    """Les textes de ces relevés que la référence ne montre nulle part.

    Nulle part, et non sur le même écran : une liste garde plus ou moins de cartes prêtes hors de vue, et leurs titres
    varient d'une Mire à l'autre. Un mot de la mauvaise langue, lui, n'est sur aucun écran de l'autre.
    """
    connus = set().union(*(ecrits(textes) for releve in reference for textes in releve.get("lus", {}).values()))
    return [f"{scene} : « {texte[:90]} » {tort}" for releve in releves for scene, textes in releve.get("lus", {}).items()
            for texte in sorted(ecrits(textes) - connus)]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    seulement = sys.argv[sys.argv.index("--seul") + 1] if "--seul" in sys.argv else ""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
        dossier = Path(nom)
        ecrans.fabriquer_la_langue(dossier / "langues", ARRIVEE, 0)
        subprocess.run([sys.executable, str(ecrans.ICI / "banc_fabriquer.py"), str(dossier / "base"), "--facteur", ecrans.FACTEUR_BASE],
                       check=True, capture_output=True, timeout=ecrans.DELAI_MAX_S, env=ecrans.environnement())
        parts = [(canape, part) for canape in (False, True) for part in range(ecrans.PARTS_PAR_MODE)]
        with ThreadPoolExecutor(2 * len(parts)) as groupe:
            # Les douze ensemble : chacune attend surtout que ses écrans se posent.
            froids, chauds = (groupe.map(lambda p, a_chaud=a_chaud: lire_les_ecrans(*p, a_chaud, seulement, dossier), parts) for a_chaud in (False, True))
            froids, chauds = list(froids), list(chauds)
    return juger(parts, froids, chauds)


def juger(parts: list, froids: list[dict], chauds: list[dict]) -> int:
    fautes = [f"la scène n'a pas joué, {'Canapé' if canape else 'Bureau'} : {rate}"
              for (canape, _), froid, chaud in zip(parts, froids, chauds, strict=True) for rate in froid["rates"] + chaud["rates"]]
    fautes += differences(chauds, froids, "n'est pas dans la nouvelle langue") + differences(froids, chauds, "ne paraît plus")
    compares = sum(len(textes) for froid in froids for textes in froid.get("lus", {}).values())
    for faute in fautes:
        print("ÉCHEC :", faute)
    if not compares:
        print("ÉCHEC : aucun texte n'a été comparé, l'essai ne prouve rien")
    print(f"Langue en marche : {compares} textes comparés, {len(fautes)} différences.")
    return 1 if fautes or not compares else 0


if __name__ == "__main__":
    sys.exit(main())
