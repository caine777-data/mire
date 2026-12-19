"""
Essais du choix des pistes retenues par série (lecteur.py), sur un faux mpv : aucune lecture, aucun écran.

Lancement : python test_pistes.py   (code de sortie 1 si un cas échoue)
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire.lecteur import LecteurMpv  # noqa: E402

PISTES = [{"id": 1, "type": "video"}, {"id": 1, "type": "audio", "lang": "fre"}, {"id": 2, "type": "audio"},
          {"id": 1, "type": "sub", "lang": "fre"}, {"id": 2, "type": "sub"}, {"id": 3, "type": "sub", "lang": "eng"}]

class Faux:
    """Ce que les deux méthodes lisent de LecteurMpv, sans Qt ni mpv."""
    def __init__(self, voulues):
        self.mpv, self._pistes_voulues, self.annonces = {}, voulues, []
        self.pisteChoisie = type("S", (), {"emit": lambda _s, *a: self.annonces.append(a)})()
    def _poser(self, propriete, valeur):
        self.mpv[propriete] = valeur
    def _lire_depuis_mpv(self, propriete):
        return PISTES if propriete == "track-list" else self.mpv[propriete]

def apres(voulues):
    faux = Faux(voulues)
    LecteurMpv._appliquer_pistes_voulues(faux, PISTES)
    return dict(faux.mpv)

cas = [
    ("rien de retenu : aucune piste forcée", apres({}), {"secondary-sid": "no"}),
    ("langues retenues", apres({"son": "fre", "st": "eng", "st2": "fre"}), {"aid": 1, "sid": 3, "secondary-sid": 1}),
    ("rang retenu", apres({"son": "#2", "st": "#2"}), {"aid": 2, "sid": 2, "secondary-sid": "no"}),
    ("aucun sous-titre retenu", apres({"st": "no"}), {"sid": "no", "secondary-sid": "no"}),
    ("langue absente du fichier, rang hors limites", apres({"son": "ger", "st": "#9"}), {"secondary-sid": "no"}),
]
faux = Faux({})
faux.mpv.update({"aid": 2, "sid": 3, "secondary-sid": "no"})
for genre, propriete in (("son", "aid"), ("st", "sid"), ("st2", "secondary-sid")):
    LecteurMpv._annoncer_piste(faux, genre, propriete)
cas.append(("annonces : rang, langue, aucun", faux.annonces, [("son", "#2"), ("st", "eng"), ("st2", "no")]))
echecs = [nom for nom, obtenu, attendu in cas if obtenu != attendu]
for nom, obtenu, attendu in cas:
    if obtenu != attendu:
        print(f"ÉCHEC  {nom}\n   attendu {attendu}\n   obtenu  {obtenu}")
print(f"{len(cas) - len(echecs)} cas conformes sur {len(cas)}.")
sys.exit(1 if echecs else 0)
