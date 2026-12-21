"""
Essai du lecteur sans fenêtre : ouverture, durée, note de position, fin de fichier.

LecteurMpv est piloté tel quel, image coupée et son envoyé nulle part : seule
compte ici la tenue de son état quand un titre en remplace un autre. Lit deux
fichiers d'essais/echantillons/.

Lancement : banc_qml/.venv/Scripts/python.exe essais/test_lecteur.py
"""

import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
# Comme lancer.py : libmpv doit être trouvée avant l'import du module mpv.
DOSSIER_LIBMPV = Path(os.environ.get("MIRE_LIBMPV") or RACINE / "banc_qml" / "libmpv")
os.environ["PATH"] = str(DOSSIER_LIBMPV) + os.pathsep + os.environ["PATH"]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")     # aucune fenêtre n'est montrée

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from mire.lecteur import LecteurMpv, libelle_de_piste  # noqa: E402

ECHANTILLONS = RACINE / "essais" / "echantillons"
ATTENTE_MAX_MS = 30000
PERIODE_MS = 50
# Les rappels de mpv arrivent d'un autre fil : on laisse la boucle de Qt tourner un peu avant de conclure.
REPIT_MS = 400


def main() -> int:
    fichiers = sorted(str(f) for f in ECHANTILLONS.glob("cas_*.mkv"))[:2]
    if len(fichiers) < 2:
        print("Lecteur : il faut deux fichiers cas_*.mkv dans essais/echantillons.")
        return 1
    premier, second = fichiers
    appli = QGuiApplication(sys.argv)
    lecteur = LecteurMpv()
    lecteur.mpv["vid"] = "no"
    lecteur.mpv["ao"] = "null"
    lecteur.contexte_rendu = object()     # sans surface de rendu, « ouvrir » attendrait une fenêtre qui ne viendra pas

    echecs: list[str] = []
    # Une piste se nomme par sa langue et ses canaux, jamais par son codec.
    attendus = (({"type": "audio", "lang": "eng", "demux-channel-count": 6, "codec": "ac3"}, "anglais, 5.1"),
                ({"type": "audio", "lang": "fr", "demux-channel-count": 2, "codec": "aac"}, "français, stéréo"),
                ({"type": "audio", "codec": "aac"}, "piste 1 sur 2"),
                ({"type": "sub", "lang": "und"}, "piste 1 sur 2"),
                ({"type": "sub", "lang": "fin"}, "fin"))
    for piste, attendu in attendus:
        if libelle_de_piste(piste, 1, 2) != attendu:
            echecs.append(f"Libellé de piste : {libelle_de_piste(piste, 1, 2)!r} au lieu de {attendu!r}")
    notes: list[tuple[str, float, float]] = []
    fins: list[str] = []
    lecteur.a_enregistrer.connect(lambda chemin, position, duree: notes.append((chemin, position, duree)))
    lecteur.fini.connect(lambda: fins.append(lecteur.chemin))
    durees: dict[str, float] = {}
    etape = {"nom": "ouverture"}

    def charge(chemin: str) -> bool:
        return lecteur.chemin == chemin and lecteur._charge and lecteur.duree > 0

    def avancer() -> None:
        if etape["nom"] == "ouverture":
            lecteur.ouvrir(premier, 0)
            etape["nom"] = "premier"
        elif etape["nom"] == "premier" and charge(premier):
            durees[premier] = lecteur.duree
            # Le second remplace le premier en pleine lecture : c'est là que l'ancienne durée traînait.
            lecteur.ouvrir(second, 0)
            if lecteur.duree != 0:
                echecs.append(f"Après « ouvrir », la durée du titre d'avant est encore là ({lecteur.duree})")
            lecteur._enregistrer_position()
            if any(chemin == second for chemin, _position, _duree in notes):
                echecs.append("Une position a été notée pour un titre que mpv n'avait pas encore chargé")
            etape["nom"] = "second"
        elif etape["nom"] == "second" and charge(second):
            durees[second] = lecteur.duree
            lecteur._enregistrer_position()
            if not any(chemin == second for chemin, _position, _duree in notes):
                echecs.append("Une fois le titre chargé, sa position devrait être notée")
            # Aller près de la fin : mpv doit signaler la fin et noter le titre entier.
            lecteur.allerA(lecteur.duree - 1)
            etape["nom"] = "fin"
        elif etape["nom"] == "fin" and fins:
            etape["nom"] = "repit"
            QTimer.singleShot(REPIT_MS, conclure)

    def conclure() -> None:
        if (second, durees[second], durees[second]) not in notes:
            echecs.append(f"La fin du fichier n'a pas noté le titre entier : {notes}")
        for chemin, position, duree in notes:
            if abs(duree - durees.get(chemin, -1)) > 0.01 or not 0 <= position <= duree:
                echecs.append(f"Note incohérente : {Path(chemin).name}, position {position}, durée {duree}")
        lecteur.arreter()
        if lecteur.chemin != "" or lecteur.duree != 0:
            echecs.append("Après « arreter », il reste un titre ou une durée")
        # Le fond sonore du Guide est un autre mpv : lui non plus ne passe rien à youtube-dl. Fichier absent, donc aucun son.
        lecteur.jouerFond([str(ECHANTILLONS / "absent.mp3")])
        try:
            ytdl_actif = bool(lecteur._mpv_fond["ytdl"])
        except AttributeError:
            ytdl_actif = False      # libmpv compilée sans Lua : l'option n'existe pas
        if ytdl_actif:
            echecs.append("Le fond sonore du Guide peut encore appeler youtube-dl")
        appli.quit()

    minuterie = QTimer()
    minuterie.timeout.connect(avancer)
    minuterie.start(PERIODE_MS)
    QTimer.singleShot(ATTENTE_MAX_MS, lambda: (echecs.append(f"Trop long, arrêté à l'étape « {etape['nom']} »"), appli.quit()))
    appli.exec()

    for echec in echecs:
        print("ÉCHEC ", echec)
    print("Lecteur : " + ("tout est conforme." if not echecs else f"{len(echecs)} contrôle(s) en échec."))
    sys.stdout.flush()
    # Sortie directe : défaire mpv et Qt objet par objet n'apporte rien à un essai (voir lancer.py).
    os._exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
