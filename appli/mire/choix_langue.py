"""
Le choix de la langue sur ce poste : laquelle au lancement, et comment en changer sans relancer Mire.

Trois valeurs possibles pour le réglage « langue » : « auto » (celle du système), ou une langue de `langue.LANGUES`.
Le réglage appartient au poste : ni synchronisé, ni repris d'une sauvegarde (voir sauvegarde_base.reprendre_reglages).
"""

import os
import re
from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import Property, QCoreApplication, QLocale, QObject, Signal, Slot

from mire import langue, langues_pistes

if TYPE_CHECKING:
    from PySide6.QtQml import QQmlEngine

    from mire.reglages import Reglages

CLE = "langue"
AUTOMATIQUE = "auto"
LANGUE_PAR_DEFAUT = "en"        # pour un système dans une langue que Mire ne parle pas


def _systeme() -> QLocale:
    """La langue et la région du système. MIRE_REGION (« en_US ») les impose pour un essai."""
    impose = os.environ.get("MIRE_REGION", "")
    return QLocale(impose) if impose else QLocale.system()


def langue_du_systeme() -> str:
    """La première des langues préférées du système que Mire parle ; l'anglais si elle n'en parle aucune."""
    preferees = (nom.split("-")[0].lower() for nom in _systeme().uiLanguages())
    return next((code for code in preferees if code in langue.LANGUES), LANGUE_PAR_DEFAUT)


def region_du_poste() -> langue.Region:
    """Comment ce poste écrit l'heure et la date, d'après les formats courts réglés dans le système."""
    systeme = _systeme()
    # Entre apostrophes, un format porte du texte (« HH 'h' mm ») : il ne dit rien de l'ordre ni des douze heures.
    heure = re.sub("'[^']*'", "", systeme.timeFormat(QLocale.FormatType.ShortFormat))
    jour = re.sub("'[^']*'", "", systeme.dateFormat(QLocale.FormatType.ShortFormat))
    return langue.Region(douze_heures="a" in heure.lower(), jour_avant_mois=0 <= jour.find("d") < jour.find("M"))


def _effective(choisie: str) -> str:
    return langue_du_systeme() if choisie == AUTOMATIQUE else choisie


def au_lancement(reglages: "Reglages", deja_installee: bool) -> str:
    """La langue dans laquelle ouvrir Mire. MIRE_LANGUE l'impose pour un essai, sans toucher au réglage.

    Une Mire installée avant les langues reste en français, même sur un Windows en anglais : elle ne change pas de langue
    toute seule après une mise à jour. Le choix est écrit dès ce premier passage, il ne se redevine pas au suivant.
    """
    if os.environ.get("MIRE_LANGUE"):
        return os.environ["MIRE_LANGUE"]
    if not reglages.est_regle(CLE):
        reglages.regler(CLE, langue.LANGUE_D_ORIGINE if deja_installee else AUTOMATIQUE)
    return _effective(str(reglages.valeur(CLE)))


class ChoixLangue(QObject):
    """La langue de l'interface, vue du QML (« langues ») : ce qu'on peut choisir, et le changement à chaud."""

    change = Signal()

    def __init__(self, application: QCoreApplication, reglages: "Reglages", moteur: "QQmlEngine", code: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._application, self._reglages, self._moteur, self._code = application, reglages, moteur, code
        # Ce que Python a gardé en mémoire et doit redire dans la nouvelle langue ; rempli par lancer.py.
        self.a_redire: list[Callable[[], None]] = []

    @Property(str, notify=change)
    def code(self) -> str:
        """La langue affichée, une fois « Automatique » résolu."""
        return self._code

    @Property(bool, notify=change)
    def douzeHeures(self) -> bool:
        return langue.region().douze_heures

    @Property(bool, notify=change)
    def suitLaRegion(self) -> bool:
        """Vrai si l'heure et la date dépendent de la région du poste dans cette langue."""
        return self._code in langue.LANGUES_SELON_LA_REGION

    @Property("QVariantList", constant=True)
    def disponibles(self) -> list[dict]:
        """Les langues livrées, prêtes pour un Choix : chacune se nomme dans sa propre langue."""
        return [{"v": code, "t": nom} for code, nom in langue.LANGUES.items()]

    @Property("QVariantList", notify=change)
    def pistes(self) -> list[dict]:
        """Les mêmes, pour le son et les sous-titres : nommées, elles, dans la langue de l'interface."""
        noms = ((code, langues_pistes.nom(code)) for code in langue.LANGUES if code in langues_pistes.CODES)
        return [{"v": code, "t": nom[0].upper() + nom[1:]} for code, nom in noms]

    @Slot(str, result=str)
    def duSpectateur(self, reglage_du_son: str) -> str:
        """Le nom de la langue qui se passe de sous-titres, pour ce réglage du son (« français »)."""
        code = langues_pistes.du_spectateur(reglage_du_son)
        return langues_pistes.nom(code) if code in langues_pistes.CODES else langue.LANGUES[code]

    @Slot(str)
    def choisir(self, valeur: str) -> None:
        """Retient ce choix pour ce poste et met Mire dans cette langue tout de suite."""
        self._reglages.regler(CLE, valeur)
        code = _effective(valeur)
        if code == self._code:
            return
        self._code = langue.charger(self._application, code, region_du_poste())
        for redire in self.a_redire:
            redire()
        self.change.emit()
        # En dernier : les écrans relisent alors des données déjà dites dans la nouvelle langue.
        self._moteur.retranslate()
