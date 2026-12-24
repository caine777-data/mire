"""
Essai : l'interface ne décide de rien d'après un texte affiché.

Un test comme `texte !== "Plus tard"` marche en français et devient faux dans une autre langue, sans aucune erreur. On
relève donc dans le code les comparaisons à un texte qui se lit (une majuscule ou une espace dedans) ; seules restent
permises celles à une valeur rangée en base, jamais traduite.

Limite : un libellé d'un seul mot en minuscules ne se distingue pas d'un code, et une constante passe au travers. La
fausse langue de test_langue.py complète.

Lancement : python test_libelles.py   (code de sortie 1 au premier signalement)
"""
import re
import sys
from pathlib import Path

MIRE = Path(__file__).parent.parent / "appli" / "mire"
QUI_SE_LIT = r'[^"\n]*[A-ZÀ-Ý ][^"\n]*'
COMPARAISONS_QML = (re.compile(rf'[!=]==?\s*"({QUI_SE_LIT})"'), re.compile(rf'"({QUI_SE_LIT})"\s*[!=]=='),
                    re.compile(rf'\.(?:startsWith|endsWith|includes|indexOf)\("({QUI_SE_LIT})"'))
COMPARAISONS_PYTHON = (re.compile(rf'[!=]=\s*f?"({QUI_SE_LIT})"'),
                       re.compile(rf'\.(?:startswith|endswith|removeprefix|removesuffix)\(f?"({QUI_SE_LIT})"'))
# Les rayons sont des valeurs de base : leur nom affiché est à part (« nom » de Jetons.rayons).
VALEURS_DE_BASE = {"Films", "Séries", "Musique", "Vidéos perso"}
# Ni affiché ni traduit : fuseau d'une date, mention « DC » d'un nom de fichier, chemin réseau de Windows, en-tête HTTP,
# touche du mode d'essai.
AUTRES_CODES = {"Z", "DC", r"\\\\?\\UNC\\", "Bearer ", "Ctrl"}


def signalements() -> list[str]:
    trouves = []
    for fichiers, motifs in ((sorted((MIRE / "qml").glob("*.qml")), COMPARAISONS_QML), (sorted(MIRE.glob("*.py")), COMPARAISONS_PYTHON)):
        for fichier in fichiers:
            for numero, ligne in enumerate(fichier.read_text(encoding="utf-8").splitlines(), start=1):
                textes = [t for motif in motifs for t in motif.findall(ligne)]
                trouves += [f"{fichier.name}:{numero} : comparaison au texte « {t} »" for t in textes if t not in VALEURS_DE_BASE | AUTRES_CODES]
    return trouves


def main() -> int:
    # Le relevé doit voir ce qu'il cherche : sans cela, un motif cassé passerait pour un code sans reproche.
    for piege in ('principal: texte !== "Plus tard"', 'a.some(a => a.mots === "Corriger")', 'avancement.startsWith("Reste ")'):
        if not any(motif.search(piege) for motif in COMPARAISONS_QML):
            print(f"ÉCHEC : le relevé ne voit pas « {piege} »")
            return 1
    trouves = signalements()
    for ligne in trouves:
        print("ÉCHEC :", ligne)
    if not trouves:
        print("Aucune décision prise d'après un texte affiché.")
    return 1 if trouves else 0


if __name__ == "__main__":
    sys.exit(main())
