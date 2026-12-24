"""
Heures, durées et dates telles que Mire les dit, dans la langue de l'interface.

Une seule porte : « 20 h 50 », « 1 h 52 » et « 25 décembre 2023 » changent de forme d'une langue à l'autre, pas seulement
de mots. Les heures et les durées prennent leurs textes dans le contexte « Jetons », celui de Jetons.heureDite et
Jetons.dureeDite : une traduction sert aux deux, et l'écran ne dit pas l'heure de deux façons.
L'arrondi reste à l'appelant : une attente s'arrondit au-dessus, une durée au plus près. Module sans Qt.
"""

from datetime import date

from mire.langue import phrase, tr

MINUTES_PAR_HEURE = 60


def duree_dite(minutes: int) -> str:
    """« 1 h 52 » ou « 38 min »."""
    if minutes < MINUTES_PAR_HEURE:
        return phrase(tr("Jetons", "%1 min", "durée"), minutes)
    return phrase(tr("Jetons", "%1 h %2", "durée"), minutes // MINUTES_PAR_HEURE, f"{minutes % MINUTES_PAR_HEURE:02d}")


def heure_dite(minutes: int, minutes_toujours: bool = False) -> str:
    """« 19 h 30 » et « 8 h », d'après les minutes depuis minuit. « minutes_toujours » : « 8 h 00 »."""
    heures, reste = divmod(minutes, MINUTES_PAR_HEURE)
    if not reste and not minutes_toujours:
        return phrase(tr("Jetons", "%1 h", "heure"), heures)
    return phrase(tr("Jetons", "%1 h %2", "heure"), heures, f"{reste:02d}")


def mois(numero: int) -> str:
    """Le nom du mois (1 à 12), comme il s'écrit dans une date."""
    return (tr("temps", "janvier"), tr("temps", "février"), tr("temps", "mars"), tr("temps", "avril"),
            tr("temps", "mai"), tr("temps", "juin"), tr("temps", "juillet"), tr("temps", "août"),
            tr("temps", "septembre"), tr("temps", "octobre"), tr("temps", "novembre"), tr("temps", "décembre"))[numero - 1]


def _jour_de_la_semaine(jour: date) -> str:
    return (tr("temps", "lundi"), tr("temps", "mardi"), tr("temps", "mercredi"), tr("temps", "jeudi"),
            tr("temps", "vendredi"), tr("temps", "samedi"), tr("temps", "dimanche"))[jour.weekday()]


def _quantieme(jour: date) -> str:
    return tr("temps", "1er", "premier jour du mois") if jour.day == 1 else str(jour.day)


def jour_et_mois(jour: date) -> str:
    """« 25 décembre », « 1er mars »."""
    return tr("temps", "{jour} {mois}").format(jour=_quantieme(jour), mois=mois(jour.month))


def date_dite(jour: date) -> str:
    """« 25 décembre 2023 »."""
    return tr("temps", "{jour} {mois} {annee}").format(jour=_quantieme(jour), mois=mois(jour.month), annee=jour.year)


def semaine_jour_et_mois(jour: date) -> str:
    """« Mercredi 24 décembre », tel qu'il s'écrit seul sur une ligne."""
    dit = tr("temps", "{semaine} {jour} {mois}").format(semaine=_jour_de_la_semaine(jour), jour=_quantieme(jour), mois=mois(jour.month))
    return dit[:1].upper() + dit[1:]
