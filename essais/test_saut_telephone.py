"""
Essai du fil d'avancement du téléphone glissé jusqu'au bout (LecteurMpv.allerDuTelephone).

Le lecteur est piloté sans fenêtre, sur un son de dix minutes fabriqué ici, et ses notes de position vont dans une
vraie bibliothèque. On contrôle : le saut s'arrête avant la fin, le titre n'est pas marqué vu et garde sa position de
reprise ; revenir en arrière remet tout en ordre ; le saut du poste et la fin naturelle marquent vu comme avant.

Lancement : python test_saut_telephone.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
import tempfile
import time
import wave
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
# Comme lancer.py : libmpv doit être trouvée avant l'import du module mpv.
os.environ["PATH"] = str(Path(os.environ.get("MIRE_LIBMPV") or RACINE / "banc_qml" / "libmpv")) + os.pathsep + os.environ["PATH"]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication  # noqa: E402

from mire.bibliotheque import Bibliotheque  # noqa: E402
from mire.lecteur import MARGE_FIN_TELEPHONE_S, LecteurMpv  # noqa: E402

# Dix minutes : à dix secondes de la fin, le seuil de « vu » (95 %) est largement passé.
DUREE_S, DUREE_COURTE_S = 600, 8
REPRISE_S = 30
CADENCE_HZ = 8000
ATTENTE_MAX_S = 20
ECART_S = 3                 # la lecture avance pendant qu'on regarde
echecs = 0


def controler(libelle: str, reussi: bool, vu="") -> None:
    global echecs
    echecs += not reussi
    print(f"  {'ok    ' if reussi else 'ÉCHEC '} {libelle}" + ("" if reussi else f"  ({vu})"))


def fabriquer(chemin: Path, secondes: int) -> str:
    with wave.open(str(chemin), "wb") as son:
        son.setnchannels(1)
        son.setsampwidth(2)
        son.setframerate(CADENCE_HZ)
        son.writeframes(bytes(2 * CADENCE_HZ * secondes))
    return str(chemin)


def main() -> int:
    appli = QGuiApplication(sys.argv)
    dossier = Path(tempfile.mkdtemp())
    film, court = fabriquer(dossier / "film.wav", DUREE_S), fabriquer(dossier / "court.wav", DUREE_COURTE_S)
    biblio = Bibliotheque(dossier / "donnees")
    for chemin in (film, court):
        biblio.base.execute("INSERT INTO medias (chemin, titre, sous_titre, vignette, rayon, genre, ajoute, sonde) VALUES (?, ?, '', '', 'Films', 'video', ?, 3)",
                            (chemin, Path(chemin).stem, time.time()))
    biblio.base.commit()
    lecteur = LecteurMpv()
    lecteur.mpv["ao"] = "null"
    lecteur.contexte_rendu = object()       # sans surface de rendu, « ouvrir » attendrait une fenêtre qui ne viendra pas
    lecteur.a_enregistrer.connect(biblio.noterPosition)
    fins: list[str] = []
    lecteur.fini.connect(lambda: fins.append(lecteur.chemin))

    def attendre(condition) -> bool:
        limite = time.monotonic() + ATTENTE_MAX_S
        while time.monotonic() < limite:
            appli.processEvents()
            if condition():
                return True
            time.sleep(0.02)
        return False

    def en_base(chemin: str) -> tuple[int, float]:
        ligne = biblio.base.execute("SELECT vu, position FROM medias WHERE chemin = ?", (chemin,)).fetchone()
        return ligne["vu"], ligne["position"]

    def ouvrir(chemin: str, reprise: float = 0) -> None:
        lecteur.ouvrir(chemin, reprise)
        attendre(lambda: lecteur._charge and lecteur.duree > 0 and abs(lecteur.position - reprise) < ECART_S)

    def arrive_pres_de(instant: float) -> bool:
        return attendre(lambda: abs(lecteur.position - instant) < ECART_S)

    plafond = DUREE_S - MARGE_FIN_TELEPHONE_S
    ouvrir(film, REPRISE_S)
    lecteur._enregistrer_position()
    lecteur.allerDuTelephone(DUREE_S)
    controler("glissé jusqu'au bout : la lecture s'arrête avant la fin", arrive_pres_de(plafond) and not fins, lecteur.position)
    lecteur._enregistrer_position()         # ce que fait la minuterie toutes les cinq secondes
    vu, position = en_base(film)
    controler("le titre n'est pas marqué vu et garde sa reprise", vu == 0 and abs(position - REPRISE_S) < ECART_S, en_base(film))
    lecteur.allerDuTelephone(60)
    lecteur._enregistrer_position()         # tout de suite : mpv n'a pas encore dit sa nouvelle position
    vu, position = en_base(film)
    controler("revenu en arrière aussitôt : pas vu, la reprise suit de nouveau", vu == 0 and abs(position - 60) < ECART_S, en_base(film))
    controler("et la lecture y est", arrive_pres_de(60), lecteur.position)
    lecteur.allerDuTelephone(9999)
    arrive_pres_de(plafond)
    lecteur.arreter()
    controler("arrêté au bout : toujours pas vu", en_base(film)[0] == 0, en_base(film))

    ouvrir(film)
    lecteur.allerA(DUREE_S - 3)
    arrive_pres_de(DUREE_S - 3)
    lecteur._enregistrer_position()
    controler("le saut du poste marque vu au seuil, comme avant", en_base(film)[0] == 1, en_base(film))
    lecteur.arreter()

    ouvrir(court)
    lecteur.allerDuTelephone(DUREE_COURTE_S)
    controler("titre plus court que la marge : le saut mène à sa moitié", arrive_pres_de(DUREE_COURTE_S / 2) and not fins, lecteur.position)
    controler("laissé jusqu'à sa fin naturelle : terminé et vu", attendre(lambda: court in fins) and en_base(court)[0] == 1, en_base(court))

    print("Saut du téléphone : " + ("tout est conforme." if not echecs else f"{echecs} contrôle(s) en échec."))
    sys.stdout.flush()
    # Sortie directe, comme test_lecteur.py : défaire mpv et Qt objet par objet n'apporte rien à un essai.
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
