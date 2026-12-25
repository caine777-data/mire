"""
Essai : la langue du son et des sous-titres, d'après les réglages et la langue de Mire.

Contrôle : « Comme Mire » suit l'interface, une Mire en français lit comme avant ces réglages, et les sous-titres ne
s'affichent que si le son est dans une autre langue que celle du spectateur.

Lancement : python test_langues_pistes.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import langue, langues_pistes  # noqa: E402
from mire.lecteur import LecteurMpv  # noqa: E402
from mire.reglages import DEFAUTS  # noqa: E402
from mire.reglages_mpv import options_mpv  # noqa: E402

RESULTATS = []


def controler(quoi: str, obtenu, attendu) -> None:
    RESULTATS.append(obtenu == attendu)
    print(f"  {'ok    ' if RESULTATS[-1] else 'ÉCHEC '} {quoi}" + ("" if RESULTATS[-1] else f" : {obtenu!r} au lieu de {attendu!r}"))


class FauxLecteur:
    """Le peu de LecteurMpv que lit la règle des sous-titres."""

    def __init__(self, reglages: dict) -> None:
        self._reglages, self.pose = reglages, {}

    def _poser(self, nom: str, valeur) -> None:
        self.pose[nom] = valeur


def sous_titres(langue_de_la_piste: str, **reglages) -> bool:
    """Vrai si un fichier dont le son est dans cette langue s'ouvre avec ses sous-titres."""
    lecteur = FauxLecteur({**DEFAUTS, **reglages})
    LecteurMpv._choisir_sous_titres(lecteur, [{"type": "audio", "selected": True, "lang": langue_de_la_piste}])
    return lecteur.pose["sid"] == "auto"


def pistes(**reglages) -> tuple[str, str]:
    options = options_mpv({**DEFAUTS, **reglages})
    return options["alang"], options["slang"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    application = QCoreApplication(sys.argv)
    francais, anglais = "fr,fre,fra,french", "en,eng,english"
    controler("chaque langue livrée se dit et se donne à mpv", set(langue.LANGUES) - (set(langues_pistes.CODES) & set(langues_pistes.POUR_MPV)), set())

    langue.charger(application, "fr")
    controler("Mire en français : le français d'abord, comme avant", pistes(), (francais, francais))
    controler("... et des sous-titres si le son n'est pas en français", [sous_titres(p) for p in ("fre", "fr-CA", "fra", "eng", "jpn", "")], [False, False, False, True, True, True])
    controler("un réglage écrit avant « Comme Mire » reste compris", pistes(langue_son="fichier", st_langue="en"), ("", anglais))

    langue.charger(application, "en")
    controler("Mire en anglais : l'anglais d'abord", pistes(), (anglais, anglais))
    controler("... et des sous-titres si le son n'est pas en anglais", [sous_titres(p) for p in ("eng", "en-US", "fre", "")], [False, False, True, True])
    controler("un choix à part ne suit pas Mire", pistes(langue_son="fr", st_langue="fr"), (francais, francais))
    controler("le son voulu en français s'y passe de sous-titres", [sous_titres(p, langue_son="fr") for p in ("fre", "eng")], [False, True])
    controler("le son laissé au fichier : c'est la langue de Mire qui compte", [sous_titres(p, langue_son="fichier") for p in ("eng", "fre")], [False, True])
    controler("« Toujours » et « Jamais » ne regardent pas la langue", [sous_titres("eng", st_afficher=v) for v in ("toujours", "jamais")], [True, False])

    langue.charger(application, "de")
    controler("Mire en allemand : l'allemand d'abord", pistes(), ("de,ger,deu,german",) * 2)
    controler("... et des sous-titres si le son n'est pas en allemand", [sous_titres(p) for p in ("ger", "de-AT", "deu", "eng", "")], [False, False, False, True, True])

    langue.charger(application, "es")
    controler("Mire en espagnol : l'espagnol d'abord", pistes(), ("es,spa,spanish",) * 2)
    controler("... et des sous-titres si le son n'est pas en espagnol", [sous_titres(p) for p in ("spa", "es-419", "eng")], [False, False, True])

    print(f"\n{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
