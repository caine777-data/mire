"""
Banc d'essai de fluidité : grille de jaquettes en Qt Quick (QML) pilotée par Python.

Fabrique des jaquettes factices, fait défiler la grille toute seule (aller
puis retour) et mesure l'intervalle entre chaque image affichée. Sert à
décider, chiffres à l'appui, si PySide6 + QML tient la cadence de l'écran.

Dépendance : PySide6-Essentials. Résultats écrits dans resultats.json.
"""

import json
import os
import statistics
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QUrl, Slot
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter
from PySide6.QtQml import QQmlApplicationEngine

DOSSIER = Path(__file__).parent
DOSSIER_JAQUETTES = DOSSIER / "jaquettes"
FICHIER_RESULTATS = DOSSIER / "resultats.json"

NB_JAQUETTES = 500
# Taille proche d'une affiche TMDB courante (w342 à w500) : le décodage et
# l'envoi à la carte graphique pèsent comme dans la vraie médiathèque.
LARGEUR_JAQUETTE = 400
HAUTEUR_JAQUETTE = 600

# Une image compte comme saccade quand elle arrive plus d'une période et
# demie après la précédente : l'écran a donc sauté au moins un rafraîchissement.
SEUIL_SACCADE = 1.5

# Variable posée par le lanceur (millisecondes Unix) pour mesurer le
# démarrage depuis la création du processus, interpréteur Python compris.
VARIABLE_DEPART = "BANC_T0_MS"


# --- Jaquettes factices ---

def fabriquer_jaquettes() -> None:
    """Crée les jaquettes de test si elles n'existent pas encore."""
    if DOSSIER_JAQUETTES.exists():
        return
    DOSSIER_JAQUETTES.mkdir()
    police = QFont("Segoe UI", 64, QFont.Weight.Bold)
    for numero in range(NB_JAQUETTES):
        image = QImage(LARGEUR_JAQUETTE, HAUTEUR_JAQUETTE, QImage.Format.Format_RGB32)
        # Teinte différente par jaquette : sinon le cache d'images de Qt
        # et la compression JPEG rendraient le test trop facile.
        teinte = (numero * 37) % 360
        degrade = QLinearGradient(0, 0, LARGEUR_JAQUETTE, HAUTEUR_JAQUETTE)
        degrade.setColorAt(0, QColor.fromHsv(teinte, 200, 230))
        degrade.setColorAt(1, QColor.fromHsv((teinte + 60) % 360, 220, 60))
        peintre = QPainter(image)
        peintre.fillRect(image.rect(), degrade)
        peintre.setPen(QColor("white"))
        peintre.setFont(police)
        peintre.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, str(numero + 1))
        peintre.end()
        image.save(str(DOSSIER_JAQUETTES / f"jaquette_{numero}.jpg"), "JPG", 85)


# --- Mesure ---

class Banc(QObject):
    """Reçoit les tops d'image de la fenêtre et les ordres du scénario QML."""

    def __init__(self, depart_ms: float | None) -> None:
        super().__init__()
        self._depart_ms = depart_ms
        self._demarrage_ms: float | None = None
        self._tops_ns: list[int] = []
        self._nom_passe: str | None = None
        self._passes: dict[str, list[int]] = {}
        self._intervalles_qml: dict[str, list[float]] = {}
        self.frequence_ecran_hz = 60.0

    def noter_image(self) -> None:
        """Appelé à chaque image réellement présentée à l'écran."""
        if self._demarrage_ms is None and self._depart_ms is not None:
            self._demarrage_ms = time.time() * 1000 - self._depart_ms
        if self._nom_passe is not None:
            self._tops_ns.append(time.perf_counter_ns())

    @Slot(str)
    def debuterPasse(self, nom: str) -> None:
        self._nom_passe = nom
        self._tops_ns = []

    @Slot("QVariantList")
    def recevoirIntervallesQml(self, intervalles_ms: list) -> None:
        """Reçoit la mesure prise par Qt (FrameAnimation) pour la passe en cours."""
        if self._nom_passe is not None:
            self._intervalles_qml[self._nom_passe] = [float(i) for i in intervalles_ms]

    @Slot()
    def terminerPasse(self) -> None:
        if self._nom_passe is not None:
            self._passes[self._nom_passe] = self._tops_ns
        self._nom_passe = None

    @Slot()
    def terminer(self) -> None:
        """Calcule les statistiques, les écrit et ferme l'application."""
        periode_ms = 1000 / self.frequence_ecran_hz
        resultats = {
            "frequence_ecran_hz": round(self.frequence_ecran_hz, 1),
            "demarrage_ms": None if self._demarrage_ms is None else round(self._demarrage_ms),
            "passes": {nom: resumer(tops, periode_ms) for nom, tops in self._passes.items()},
            "mesure_qt": {
                nom: {
                    "images": len(intervalles),
                    "pire_intervalle_ms": round(max(intervalles), 1),
                    "saccades": sum(1 for i in intervalles if i > SEUIL_SACCADE * periode_ms),
                }
                for nom, intervalles in self._intervalles_qml.items()
                if intervalles
            },
        }
        FICHIER_RESULTATS.write_text(json.dumps(resultats, indent=2, ensure_ascii=False), "utf-8")
        print(json.dumps(resultats, indent=2, ensure_ascii=False))
        QGuiApplication.quit()


def resumer(tops_ns: list[int], periode_ms: float) -> dict:
    """Résume une passe de défilement à partir des instants d'affichage."""
    intervalles_ms = [(b - a) / 1e6 for a, b in zip(tops_ns, tops_ns[1:])]
    if not intervalles_ms:
        return {"images": len(tops_ns)}
    tries = sorted(intervalles_ms)
    return {
        "images": len(tops_ns),
        "images_par_seconde": round(1000 / statistics.mean(intervalles_ms), 1),
        "intervalle_median_ms": round(statistics.median(intervalles_ms), 2),
        "intervalle_p99_ms": round(tries[int(len(tries) * 0.99)], 2),
        "pire_intervalle_ms": round(tries[-1], 2),
        "saccades": sum(1 for i in intervalles_ms if i > SEUIL_SACCADE * periode_ms),
        # Où tombent les pires accrocs dans la passe (instant en ms, durée en ms) :
        # un accroc au tout début ne dit pas la même chose qu'un accroc en plein défilement.
        "pires_accrocs": sorted(
            (
                (round((tops_ns[rang + 1] - tops_ns[0]) / 1e6), round(duree, 1))
                for rang, duree in enumerate(intervalles_ms)
            ),
            key=lambda accroc: -accroc[1],
        )[:6],
    }


# --- Point d'entrée ---

def main() -> int:
    depart = os.environ.get(VARIABLE_DEPART)
    application = QGuiApplication(sys.argv)
    fabriquer_jaquettes()

    banc = Banc(float(depart) if depart else None)
    moteur = QQmlApplicationEngine()
    contexte = moteur.rootContext()
    contexte.setContextProperty("banc", banc)
    contexte.setContextProperty("nbJaquettes", NB_JAQUETTES)
    # Interrupteurs de diagnostic, posés par variable d'environnement :
    # grille immobile (mesure le bruit de fond du poste) et recyclage des cartes.
    contexte.setContextProperty("defilementActif", os.environ.get("BANC_STATIQUE") != "1")
    contexte.setContextProperty("recyclageActif", os.environ.get("BANC_RECYCLER") == "1")
    contexte.setContextProperty("dossierJaquettes", QUrl.fromLocalFile(str(DOSSIER_JAQUETTES)).toString())
    moteur.load(QUrl.fromLocalFile(str(DOSSIER / "Banc.qml")))
    if not moteur.rootObjects():
        print("Le fichier Banc.qml n'a pas pu être chargé.", file=sys.stderr)
        return 1

    fenetre = moteur.rootObjects()[0]
    banc.frequence_ecran_hz = fenetre.screen().refreshRate()
    # Connexion directe : le top est pris dans le fil de rendu, à l'instant
    # de l'affichage. Une connexion en file d'attente ajouterait le retard
    # de la boucle d'événements à chaque mesure.
    # BANC_SANS_TOP=1 retire Python du fil de rendu : si les accrocs
    # disparaissent alors, c'est la mesure qui les provoquait.
    if os.environ.get("BANC_SANS_TOP") != "1":
        fenetre.frameSwapped.connect(banc.noter_image, Qt.ConnectionType.DirectConnection)
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
