"""
Journal des lectures : une ligne par séance (un titre regardé ou écouté d'une traite), gardée dans la base locale.

Rien ne l'affiche encore : il prépare le bilan « L'année sur Mire », qui a besoin d'une année pleine de données.
Avant lui, Mire ne gardait que la date de la dernière lecture de chaque titre. Rien ne sort du poste, et la table
suit la sauvegarde de la bibliothèque puisqu'elle vit dans la même base.

Contient le schéma de la table, les écritures (fonctions sans Qt, essayables seules) et `Seances`, qui écoute le
lecteur et compte les secondes réellement passées devant un titre.
"""

import sqlite3
import time

from PySide6.QtCore import QObject, QTimer, Slot

from mire import profils

# Titre, rayon, genre et série sont recopiés : la ligne doit rester lisible quand le fichier a quitté la bibliothèque.
SCHEMA = """
CREATE TABLE IF NOT EXISTS seances (
    id INTEGER PRIMARY KEY, chemin TEXT NOT NULL, titre TEXT NOT NULL DEFAULT '', rayon TEXT NOT NULL DEFAULT '',
    genre TEXT NOT NULL DEFAULT '', debut REAL NOT NULL, secondes INTEGER NOT NULL DEFAULT 0,
    termine INTEGER NOT NULL DEFAULT 0, profil TEXT NOT NULL DEFAULT '', origine TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS seances_debut ON seances (debut);
CREATE INDEX IF NOT EXISTS seances_par_chemin ON seances (chemin);
"""
# « seances_par_chemin » : un dossier renommé fait suivre ses séances fichier par fichier (suivi_fichiers.deplacer_references).
# Colonnes arrivées après la table, posées par schema.ajouter_colonnes_manquantes. « serie » : le nom de la série d'un
# épisode, sans lequel « Saison 1 · Épisode 2 » ne dit plus rien une fois le fichier parti ; vide pour tout autre titre.
COLONNES_AJOUTEES = {"serie": "TEXT NOT NULL DEFAULT ''"}

# En dessous, c'est du zapping ou une erreur de clic : la séance n'est pas notée.
SEUIL_SEANCE_S = 30
# Une séance en cours est réécrite à ce rythme : une coupure de courant ne fait perdre que ce temps-là.
PERIODE_ECRITURE_S = 30
PERIODE_COMPTE_MS = 1000


def creer_table(base: sqlite3.Connection) -> None:
    base.executescript(SCHEMA)


def completer_series(base: sqlite3.Connection) -> None:
    """Donne leur série aux séances notées avant la colonne, quand l'épisode est encore dans la bibliothèque. Ne valide pas."""
    base.execute("UPDATE seances SET serie = (SELECT serie FROM medias WHERE medias.chemin = seances.chemin) "
                 "WHERE serie = '' AND chemin IN (SELECT chemin FROM medias WHERE serie != '')")


def ouvrir(base: sqlite3.Connection, chemin: str, debut: float, origine: str) -> int:
    """Inscrit une séance qui vient de passer le seuil et renvoie son identifiant."""
    # « lisibles » et non « medias » : le titre que l'utilisateur voit (celui de la fiche), pas celui du nom de fichier.
    titre = base.execute("SELECT titre, rayon, genre, serie FROM lisibles WHERE chemin = ?", (chemin,)).fetchone()
    profil = profils.actif(base)
    curseur = base.execute(
        "INSERT INTO seances (chemin, titre, rayon, genre, serie, debut, profil, origine) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (chemin, titre["titre"] if titre else "", titre["rayon"] if titre else "", titre["genre"] if titre else "",
         titre["serie"] if titre else "", debut, profil["nom"] if profil else "", origine))
    return curseur.lastrowid


def mettre_a_jour(base: sqlite3.Connection, identifiant: int, secondes: int, termine: bool, origine: str) -> None:
    base.execute("UPDATE seances SET secondes = ?, termine = ?, origine = ? WHERE id = ?", (secondes, int(termine), origine, identifiant))
    base.commit()


class Seances(QObject):
    """Compte le temps passé devant le titre en cours et le note dans la base de la bibliothèque."""

    def __init__(self, bibliotheque, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._bibliotheque = bibliotheque
        self._base: sqlite3.Connection = bibliotheque._base
        creer_table(self._base)
        self._lecteur = None
        # Un fichier ouvert depuis le système sans être de la bibliothèque (branché par lancer.py sur Ouvreur) : sa ligne
        # n'aurait ni titre ni rayon, elle n'est pas écrite.
        self.hors_bibliotheque = lambda chemin: False
        self._origine = ""          # la chaîne suivie, pour les séances à venir
        self._raz()
        self._compte = QTimer(self, interval=PERIODE_COMPTE_MS)
        self._compte.timeout.connect(self._compter)
        bibliotheque.restauree.connect(self._repartir)

    def _raz(self) -> None:
        self._chemin = ""
        self._identifiant = 0       # 0 tant que la séance n'a pas passé le seuil
        self._debut = 0.0
        self._secondes = 0
        self._termine = False
        self._origine_seance = ""

    def suivre(self, lecteur) -> None:
        """Branche le journal sur le lecteur (créé par l'interface, donc après le journal)."""
        self._lecteur = lecteur
        lecteur.cheminChanged.connect(self._changer_de_titre)
        lecteur.enPauseChanged.connect(self._accorder_le_compte)
        self._accorder_le_compte()

    @Slot()
    def _accorder_le_compte(self) -> None:
        """Ne réveille l'appli chaque seconde que pendant une lecture : ni lecteur vide, ni pause.

        Reste un Slot : le lecteur annonce la pause depuis le fil de mpv, et un QTimer ne se commande que du sien.
        """
        joue = self._chemin != "" and not self._lecteur.enPause
        if joue and not self._compte.isActive():
            self._compte.start()
        elif not joue:
            self._compte.stop()

    @Slot(str)
    def situer(self, origine: str) -> None:
        """La chaîne d'où vient la lecture (« Chaîne 2 · Jamais vus »), ou rien quand on la quitte.

        Quitter une chaîne ne retire pas son nom à la séance en cours : l'interface l'annonce juste avant de lancer
        le titre suivant, et la séance qui se termine venait bien de la chaîne.
        """
        self._origine = origine
        if origine:
            self._origine_seance = origine

    def _changer_de_titre(self) -> None:
        if self._lecteur.chemin == self._chemin:
            return
        self.clore()
        self._chemin = self._lecteur.chemin
        self._debut = time.time()
        self._origine_seance = self._origine
        self._accorder_le_compte()

    @Slot()
    def _repartir(self) -> None:
        """Une sauvegarde vient de remplacer la base : la lecture qui continue s'y notera sur une nouvelle ligne.

        Le numéro de la séance en cours valait dans l'ancienne base. Dans celle-ci il désigne une autre séance, que la
        prochaine écriture aurait effacée. Rien n'est écrit ici : le temps d'avant est resté dans l'ancienne base.
        """
        chemin, origine = self._chemin, self._origine_seance
        self._raz()
        self._chemin, self._origine_seance, self._debut = chemin, origine, time.time()

    def _compter(self) -> None:
        """Une seconde de plus si un titre joue vraiment : ni pause, ni lecteur vide."""
        if not self._chemin or self._lecteur.enPause:
            return
        self._secondes += 1
        duree = self._lecteur.duree
        # Une radio n'a pas de fin : sa « durée » n'est que ce que mpv a déjà reçu.
        if duree > 0 and not self._bibliotheque._est_une_radio(self._chemin) and self._lecteur.position >= self._bibliotheque.part_vu * duree:
            self._termine = True
        if self._secondes >= SEUIL_SEANCE_S and self._secondes % PERIODE_ECRITURE_S == 0:
            self._ecrire()

    def _ecrire(self) -> None:
        if self.hors_bibliotheque(self._chemin):
            return
        if self._identifiant == 0:
            self._identifiant = ouvrir(self._base, self._chemin, self._debut, self._origine_seance)
        mettre_a_jour(self._base, self._identifiant, self._secondes, self._termine, self._origine_seance)

    def clore(self) -> None:
        """Fin du titre ou fermeture de Mire : dernière écriture de la séance, si elle a passé le seuil."""
        if self._chemin and self._secondes >= SEUIL_SEANCE_S:
            self._ecrire()
        self._compte.stop()
        self._raz()
