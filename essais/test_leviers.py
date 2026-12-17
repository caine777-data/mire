"""
Essai : les variables d'essai MIRE_* dans l'appli compilée, et la trace laissée par un plantage dur.

L'appli compilée ignore ces variables (audit 0.61, C5), sauf si MIRE_ESSAI=1 les rend : la compilation en a
besoin pour ouvrir l'appli qu'elle vient de fabriquer. Sans ce contrôle, l'essai de lancement de la compilation
avait cessé de marcher en 0.61.1 sans que rien ne le dise.

L'appli « compilée » est simulée : lancer.py tourne dans un processus à part où sys.frozen vaut True.

Lancement : python test_leviers.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

LANCEUR = Path(__file__).parent.parent / "appli" / "lancer.py"
DELAI_MAX_S = 60

# Le lanceur est chargé comme module : son en-tête écarte les leviers, puis on regarde ce qui reste.
LIRE_LES_LEVIERS = """
import sys, os, runpy
sys.frozen, sys._MEIPASS = True, {libmpv!r}
sys.path.insert(0, {appli!r})
lanceur = runpy.run_path({lanceur!r}, run_name="essai")
print("RESTE", os.environ.get("MIRE_VUE"), os.environ.get("MIRE_CHRONO"))
if {planter}:
    lanceur["main"]()
"""

echecs = 0


def verifier(quoi: str, obtenu, attendu) -> None:
    global echecs
    if obtenu == attendu:
        print(f"  ok     {quoi}")
        return
    echecs += 1
    print(f"  ÉCHEC  {quoi} : {obtenu!r} au lieu de {attendu!r}")


def jouer(donnees: Path, planter: bool = False, **variables: str) -> subprocess.CompletedProcess:
    """Charge lancer.py comme s'il était compilé, avec ces variables en plus."""
    # Le dossier de libmpv n'a pas à exister : le paquet mpv la trouve par le PATH, comme les autres essais.
    libmpv = os.environ.get("MIRE_LIBMPV") or str(LANCEUR.parent.parent / "banc_qml" / "libmpv")
    code = LIRE_LES_LEVIERS.format(libmpv=libmpv, appli=str(LANCEUR.parent), lanceur=str(LANCEUR), planter=planter)
    propre = {nom: valeur for nom, valeur in os.environ.items() if not nom.upper().startswith("MIRE_")}
    # Les dossiers personnels aussi sont détournés : sans MIRE_DONNEES, lancer.py viserait la vraie bibliothèque.
    propre |= {"LOCALAPPDATA": str(donnees), "HOME": str(donnees), "XDG_DATA_HOME": str(donnees), "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, "-c", code], env=propre | variables, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=DELAI_MAX_S, check=False)


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as dossier:
        donnees = Path(dossier)
        print("Leviers dans l'appli compilée")
        sans = jouer(donnees, MIRE_VUE="Films", MIRE_CHRONO="1").stdout
        verifier("sans MIRE_ESSAI, le levier est écarté, le diagnostic reste", "RESTE None 1" in sans, True)
        avec = jouer(donnees, MIRE_VUE="Films", MIRE_ESSAI="1").stdout
        verifier("avec MIRE_ESSAI=1, le levier agit", "RESTE Films" in avec, True)

        print("Plantage provoqué")
        essai = donnees / "plantage"
        resultat = jouer(essai, planter=True, MIRE_ESSAI="1", MIRE_PLANTER="1", MIRE_DONNEES=str(essai))
        trace = essai / "journal" / "plantage.log"
        verifier("l'appli tombe", resultat.returncode != 0, True)
        texte = trace.read_text(encoding="utf-8", errors="replace") if trace.exists() else ""
        verifier("plantage.log nomme l'erreur", "Fatal" in texte, True)
        verifier("plantage.log dit où", "lancer.py" in texte, True)
    print("Tout passe." if not echecs else f"{echecs} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
