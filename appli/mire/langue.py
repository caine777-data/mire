"""
Langue de l'interface : la porte par laquelle passent les textes écrits en Python.

Le français est la langue d'origine : il est écrit dans le code et sert de clé de traduction. Les écrans QML passent
par `qsTr`, les modules Python par `tr`, et les deux lisent les mêmes fichiers (dossier `langues`, tenus par
`outils/langues.py`).

Ce module ne charge Qt que dans `charger` : beaucoup de modules de Mire s'essaient sans Qt, `tr` leur rend alors le
français. Une valeur rangée en base ou synchronisée ne passe JAMAIS par ici : deux postes reliés peuvent être dans des
langues différentes.
"""

import re
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtCore import QCoreApplication

LANGUE_D_ORIGINE = "fr"
# Les langues livrées, chacune écrite comme la lisent ceux qui la parlent. En ajouter une : une ligne ici, puis outils/langues.py.
LANGUES = {"fr": "Français"}
DOSSIER = Path(__file__).parent / "langues"
SANS_NOMBRE = -1                    # la valeur par laquelle Qt reconnaît un texte sans pluriel

# « %n épisode(s) » : la marque du pluriel, entre parenthèses et collée à son mot, comme Qt la demande dans le texte d'origine.
_MARQUE_DU_PLURIEL = re.compile(r"(?<=\w)\((\w+)\)")

_TROU = re.compile(r"%([1-9])")

_traduire: Callable[[str, str, str, int], str] | None = None


def en_francais(texte: str, nombre: int = SANS_NOMBRE) -> str:
    """Le texte d'origine tel qu'il se lit : « %n épisode(s) » devient « 1 épisode » ou « 3 épisodes ». Zéro est au singulier."""
    if nombre == SANS_NOMBRE:
        return texte
    return _MARQUE_DU_PLURIEL.sub(r"\1" if nombre > 1 else "", texte).replace("%n", str(nombre))


def phrase(texte: str, *valeurs: object) -> str:
    """Remplit « %1 », « %2 »... comme le fait Jetons.phrase.

    Pour les textes que Python et un écran ont en commun : pris dans le contexte de l'écran, ils n'ont qu'une traduction.
    D'un seul passage : une valeur (un titre) peut contenir « %2 ».
    """
    return _TROU.sub(lambda trou: str(valeurs[int(trou.group(1)) - 1]), texte)


def tr(contexte: str, texte: str, precision: str = "", nombre: int = SANS_NOMBRE) -> str:
    """Le texte dans la langue de l'interface.

    « contexte » : le module, pour le traducteur. « precision » : ce que le mot veut dire, quand il est ambigu. Les trous
    se remplissent APRÈS l'appel (`tr("series", "Saison {}").format(2)`) : lupdate lit le code, pas les valeurs, et ne
    trouve donc que des textes écrits en toutes lettres dans l'appel.
    """
    return _traduire(contexte, texte, precision, nombre) if _traduire else en_francais(texte, nombre)


def charger(application: "QCoreApplication", code: str) -> str:
    """Met l'interface dans cette langue, QML et Python. Rend la langue réellement posée : le français si l'autre manque.

    À appeler avant le premier écran. Le français a son fichier lui aussi : sans lui, `qsTr` écrirait « 3 épisode(s) ».
    """
    global _traduire
    from PySide6.QtCore import QCoreApplication, QTranslator

    _traduire = None
    if code not in LANGUES:
        code = LANGUE_D_ORIGINE
    traducteur = QTranslator(application)
    if not traducteur.load(str(DOSSIER / f"mire_{code}.qm")):
        return LANGUE_D_ORIGINE
    application.installTranslator(traducteur)
    # Le français de Python se passe de Qt : c'est le texte d'origine, et ses pluriels sont réglés par en_francais.
    if code != LANGUE_D_ORIGINE:
        _traduire = QCoreApplication.translate
    return code
