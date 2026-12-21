"""
Essai : relancé du début, un film commencé garde son ancienne reprise pendant les trente premières secondes.

« Depuis le début » choisi par erreur puis refermé aussitôt faisait perdre l'endroit où l'on en était. Le vrai lecteur est
employé sans rien lire : la position est posée à la main, et l'on regarde ce qu'il demande à la base de noter.
Que la fenêtre le demande bien au lecteur se contrôle dans test_depuis_le_debut.py.

Lancement : python test_reprise_gardee.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from PySide6.QtGui import QGuiApplication  # noqa: E402

from mire.lecteur import LecteurMpv  # noqa: E402

FILM_S, CLIP_S = 7200.0, 40.0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    appli = QGuiApplication(sys.argv)      # noqa: F841 (doit rester en vie)
    lecteur = LecteurMpv()                  # sans surface de rendu, « ouvrir » n'envoie rien à mpv
    notes: list[float] = []
    lecteur.a_enregistrer.connect(lambda _chemin, position, _duree: notes.append(position))
    echecs: list[str] = []

    def jouer(duree: float, tenue: bool, positions: list[float], arreter: bool = False) -> list[float]:
        """Ouvre un titre à zéro, passe par ces positions, et rend ce qui a été noté."""
        lecteur.ouvrir("film.mkv", 0.0)
        lecteur.garderTrace(True)
        lecteur.tenirReprise(tenue)
        lecteur._charge, lecteur._duree, lecteur._en_pause = True, duree, False
        notes.clear()
        for position in positions:
            lecteur._position = position
            lecteur._enregistrer_position()
        if arreter:
            lecteur.arreter()
        return list(notes)

    def controler(nom: str, obtenu, attendu) -> None:
        print(("  ok   " if obtenu == attendu else "  ÉCHEC ") + nom + ("" if obtenu == attendu else f" : {obtenu} au lieu de {attendu}"))
        if obtenu != attendu:
            echecs.append(nom)

    controler("Refermé au bout de quelques secondes : rien n'est noté", jouer(FILM_S, True, [1.0, 12.0], arreter=True), [])
    controler("Passé trente secondes, la nouvelle position est notée", jouer(FILM_S, True, [12.0, 31.0], arreter=True), [31.0, 31.0])
    controler("Un saut plus loin compte comme un vrai départ, et un retour en arrière se note ensuite", jouer(FILM_S, True, [2.0, 900.0, 5.0]), [900.0, 5.0])
    controler("Sans reprise à garder, la position est notée dès le début", jouer(FILM_S, False, [2.0]), [2.0])
    controler("Un clip court est noté dès sa moitié", jouer(CLIP_S, True, [10.0, 21.0]), [21.0])
    # Le titre d'après ne doit pas hériter de la tenue du précédent.
    lecteur.ouvrir("un.mkv", 0.0)
    lecteur.tenirReprise(True)
    lecteur.ouvrir("deux.mkv", 0.0)
    controler("Le titre suivant n'hérite pas de la tenue", lecteur._reprise_tenue, False)
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nTout passe.")
    sys.stdout.flush()
    os._exit(1 if echecs else 0)       # défaire mpv et Qt objet par objet n'apporte rien à un essai (voir lancer.py)


if __name__ == "__main__":
    main()
