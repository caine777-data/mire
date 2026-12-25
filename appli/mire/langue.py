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
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtCore import QCoreApplication, QTranslator

LANGUE_D_ORIGINE = "fr"
# Les langues livrées, chacune écrite comme la lisent ceux qui la parlent. En ajouter une : une ligne ici, puis outils/langues.py.
LANGUES = {"fr": "Français", "en": "English", "de": "Deutsch", "es": "Español"}
DOSSIER = Path(__file__).parent / "langues"
# Une même langue écrit l'heure et la date de deux façons : « 8:50 PM, December 22 » aux États-Unis, « 20:50, 22 December » en
# Grande-Bretagne. Pour celles-ci on suit la région du poste ; les autres n'ont qu'un usage, celui de leur traduction.
LANGUES_SELON_LA_REGION = ("en",)
COMME_MIRE = "mire"                 # la valeur d'un réglage de langue (fiches, son, sous-titres) qui suit celle de l'interface
SANS_NOMBRE = -1                    # la valeur par laquelle Qt reconnaît un texte sans pluriel

# « %n épisode(s) » : la marque du pluriel, entre parenthèses et collée à son mot, comme Qt la demande dans le texte d'origine.
_MARQUE_DU_PLURIEL = re.compile(r"(?<=\w)\((\w+)\)")

_TROU = re.compile(r"%([1-9])")



@dataclass(frozen=True)
class Region:
    """Ce que le poste impose à l'heure et à la date quand la langue laisse le choix."""

    douze_heures: bool = False          # « 8:50 PM » plutôt que « 20:50 »
    jour_avant_mois: bool = False       # l'ordre du français plutôt que celui de la traduction


_traduire: Callable[[str, str, str, int], str] | None = None
_traducteur: "QTranslator | None" = None
_region = Region()
_code = LANGUE_D_ORIGINE
BASCULE = threading.Lock()        # tenu pendant un changement de langue, et par qui traduit depuis un autre fil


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


def region() -> Region:
    """La région à suivre pour écrire une heure ou une date dans la langue en cours."""
    return _region


def courante() -> str:
    """Le code de la langue de l'interface."""
    return _code


def resolue(valeur: object) -> str:
    """La langue que désigne un réglage : « Comme Mire » devient celle de l'interface, le reste se rend tel quel."""
    return _code if valeur == COMME_MIRE else str(valeur or "")


def en_chaque_langue(contexte: str, texte: str) -> set[str]:
    """Ce texte dans toutes les langues livrées, le français compris : de quoi reconnaître un nom réservé dans n'importe laquelle."""
    from PySide6.QtCore import QTranslator

    dits = {texte}
    for code in LANGUES:
        traducteur = QTranslator()
        if traducteur.load(str(DOSSIER / f"mire_{code}.qm")):
            dits.add(traducteur.translate(contexte, texte) or texte)
    return dits


def charger(application: "QCoreApplication", code: str, region_du_poste: Region | None = None) -> str:
    """Met l'interface dans cette langue, QML et Python. Rend la langue réellement posée : le français si l'autre manque.

    À appeler avant le premier écran ; un second appel remplace la langue (voir choix_langue.py, qui fait relire les écrans). Le français a son fichier lui aussi : sans lui, `qsTr` écrirait « 3 épisode(s) ».
    """
    # La page du téléphone se traduit sur le fil du serveur : elle attend que la bascule soit finie.
    with BASCULE:
        return _charger(application, code, region_du_poste)


def _charger(application: "QCoreApplication", code: str, region_du_poste: Region | None) -> str:
    global _traduire, _traducteur, _region, _code
    from PySide6.QtCore import QCoreApplication, QTranslator

    _traduire, _region, _code = None, Region(), LANGUE_D_ORIGINE
    if _traducteur is not None:
        # Sinon un texte absent de la nouvelle langue ressortirait dans l'ancienne.
        application.removeTranslator(_traducteur)
        _traducteur = None
    if code not in LANGUES:
        code = LANGUE_D_ORIGINE
    traducteur = QTranslator(application)
    if not traducteur.load(str(DOSSIER / f"mire_{code}.qm")):
        return LANGUE_D_ORIGINE
    application.installTranslator(traducteur)
    _traducteur, _code = traducteur, code
    if code in LANGUES_SELON_LA_REGION and region_du_poste is not None:
        _region = region_du_poste
    # Le français de Python se passe de Qt : c'est le texte d'origine, et ses pluriels sont réglés par en_francais.
    if code != LANGUE_D_ORIGINE:
        _traduire = QCoreApplication.translate
    return code
