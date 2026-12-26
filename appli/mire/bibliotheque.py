"""
Bibliothèque : ce que Mire sait des fichiers de l'utilisateur.

Parcourt les dossiers ajoutés (disque local ou partage réseau), range les
fichiers par rayon, garde la position de reprise et les playlists dans une
base SQLite, et fabrique les vignettes avec libmpv en tâche de fond.

La base n'est lue et écrite que dans le fil d'interface. Les deux fils de fond
(parcours des dossiers, vignettes) ne touchent qu'aux fichiers et rendent leurs
résultats par signal.
"""

import logging
import os
import queue
import random
import sqlite3
import threading
import time
from collections.abc import Callable
from datetime import date
from itertools import islice
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from mire import albums, bonus, categories, constats, ecoute_fond, episodes, etiquettes, generiques, genres, morceaux, profils, sagas, sauvegarde, series, sonde, stations, vus
from mire.base_surveillee import BaseSurveillee
from mire.dates import ORIGINE_INTERNE, date_de_tournage, nom_d_appareil, titre_date
from mire.ecoute_fond import EMPREINTE_SANS_SON  # noqa: F401  (les essais la lisent ici)
from mire.moments import composer_frise
from mire.noms import analyser, series_a_reunir, titre_depuis_fichier
from mire import accueil, famille, familles, fiches_base, musique, playlists, rangement, recherche, sauvegarde_base, schema, sources, suivi_fichiers, tri, versions
from mire.cadence import Cadence
from mire.constantes import (
    A_FICHES_DE_FILM, COLONNES, EXTENSIONS_AUDIO, FICHE_A_CHERCHER, FICHE_CHOISIE, FICHE_TROUVEE, FIN_DE_PREFIXE,
    GENRE_RADIO, PREFIXE_SAISON, PREFIXE_SERIE, RAYON_FILMS, RAYON_MUSIQUE, RAYON_PERSO, RAYON_SERIES, SEPARATEUR_NOMS, SEUIL_REPRISE_S, SOUS_DOSSIER)
from mire.langue import LANGUE_D_ORIGINE, tr
from mire.modeles import ModeleMedias, ModelePlaylists
from mire.schema import REVISION_COURANTE, BaseTropRecente
# Noms sortis de ce module au découpage (0.65.2) et encore importés depuis lui par lancer.py ou les essais.
from mire.accueil import RECENTS_MAX  # noqa: F401
from mire.constantes import FICHE_INTROUVABLE, FICHE_REFUSEE  # noqa: F401  (fiches.py et les essais les lisent ici)
from mire.musique import lire_morceaux  # noqa: F401
from mire.suivi_fichiers import EXTENSIONS_VIDEO, OUBLI_APRES_S, RETRAIT_MASSIF_MIN, relever  # noqa: F401

RAYONS_VIDEO = ("Films", "Séries", "Vidéos perso")
RAYONS_SANS_FILM = ("Séries", "Vidéos perso", "Musique")     # ceux que A_FICHES_DE_FILM écarte (constantes.py), pour décider hors d'une requête
# Filtres d'un rayon. Les genres sont rangés « A, B » : on encadre la liste pour ne trouver que le genre entier.
FILTRE_GENRE = "(', ' || genres || ', ') LIKE ?"
ANNEES_PAR_DECENNIE = 10
SANS_FILTRE = {"genre": "", "decennie": 0, "non_vus": False}
# Les résultats des travaux de fond (sondes, écoute, fiches) arrivent un par un, parfois par centaines. Valider la base
# à chacun, c'est une écriture forcée sur le disque à chaque fois, sur le fil d'interface : on les valide par paquets.
# En cas de plantage, on perd au plus ce délai de résultats, que le lancement suivant refait.
VALIDATION_DIFFEREE_MS = 500
ECRITURES_EN_ATTENTE_MAX = 50
journal = logging.getLogger(__name__)


# Images posées à côté d'un film ou dans le dossier d'une série (convention de Kodi et Jellyfin).
NOMS_AFFICHE = ("poster", "folder", "cover", "affiche")
EXTENSIONS_IMAGE = (".jpg", ".jpeg", ".png", ".webp")

# Nouveaux fichiers pendant que Mire tourne (voir Bibliotheque.actualiser).
PAUSE_ENTRE_LECTURES_S = 60    # la position est notée toutes les 5 s : un titre sans note depuis une minute a été arrêté, puis repris
MARQUES_SUR_PLACE_MAX = 20     # au-delà, rafraîchir les cartes une à une coûte plus que relire la grille
PAUSE_ENTRE_PARCOURS_S = 20   # deux retours rapprochés à la fenêtre ne relancent pas deux parcours
# Fins de parcours regroupées (voir _conclure_parcours) : on attend les autres sources au plus ce temps-là,
# pour qu'une source lente (NAS qui se réveille) ne retienne pas longtemps les titres arrivés sur les autres.
ATTENTE_MAX_REGROUPEMENT_MS = 5000
# Une rafale de fiches en ligne relit l'affichage au plus deux fois par seconde (audit de rapidité 0.65, B5).
INTERVALLE_RELECTURE_FICHES_MS = 500
REPOS_FICHIER_S = 30          # un fichier modifié depuis moins longtemps est sans doute en cours de copie : on attend le passage suivant

# Page d'un film, rangée des titres liés : combien on en montre, et au-delà de combien de films un dossier
# n'est plus qu'un fourre-tout. Les réalisateurs d'un film sont écrits « A, B » (voir fiches.realisateur_de).
LIES_MAX = 12
DOSSIER_PARLANT_MAX = 30

# Origine du générique noté pour un épisode (table ecoutes). Vide : écouté, rien trouvé pour l'instant.
GENERIQUE_SON = "son"           # trouvé par le son commun aux épisodes de la saison
GENERIQUE_MANUEL = "manuel"     # marqué par l'utilisateur sur cet épisode
GENERIQUE_REFUS = "refus"
PART_VU = 0.95                # au-delà de 95 %, le titre est tenu pour vu (le générique ne compte pas)
# Colonne « sonde » : 0 à ouvrir, 1 ouvert. Un morceau passe à 3 quand sa pochette et ses étiquettes (artiste, album...)
# ont été lues dans le fichier : ceux qu'une version précédente avait ouverts (1, ou 2 en 0.29.0 : pochette seule)
# y repassent une fois.
SONDE_FAITE = 1
SONDE_MORCEAU_LU = 3
SOUS_TITRE_RADIO = "Radio"     # valeur rangée en base et comparée : elle ne se traduit pas
EXTRAIT_MIN_S = 1             # en dessous, c'est un double appui sur le bouton, pas un extrait

# Les titres dont le fichier est là : c'est ce que montrent les rayons, la recherche, les chaînes et les playlists.
# La recherche trouve aussi par étiquette : « mamie » ramène les vidéos qui portent ce mot.
PORTE_LE_TEXTE = (f"({recherche.porte('titre')} OR {recherche.porte('sous_titre')} "
                  f"OR chemin IN (SELECT chemin FROM etiquettes WHERE retiree = 0 AND {recherche.porte('nom')}))")


def affiche_locale(fichier: Path, est_un_episode: bool) -> str:
    """Cherche une image fournie par l'utilisateur : même nom que le fichier, ou poster/folder/cover dans le dossier."""
    dossiers = [fichier.parent, fichier.parent.parent] if est_un_episode else [fichier.parent]
    candidats = [fichier.with_suffix(e) for e in EXTENSIONS_IMAGE] + [fichier.with_name(fichier.stem + "-poster" + e) for e in EXTENSIONS_IMAGE]
    candidats += [d / (nom + e) for d in dossiers for nom in NOMS_AFFICHE for e in EXTENSIONS_IMAGE]
    return next((str(c) for c in candidats if c.is_file()), "")


def en_cours_de_copie(chemin: str) -> bool:
    """Vrai si le fichier vient d'être modifié : il est sans doute encore en train d'arriver, et illisible en entier."""
    try:
        return time.time() - os.path.getmtime(chemin) < REPOS_FICHIER_S
    except OSError:
        return True


def decrire(chemin: str, rayon: str) -> dict:
    """Fil de fond : tire d'un chemin tout ce qu'on peut savoir sans ouvrir le fichier."""
    fichier = Path(chemin)
    if fichier.suffix.lower() in EXTENSIONS_AUDIO:
        # La musique va toujours au rayon Musique, quel que soit le rayon du dossier.
        return {"chemin": chemin, "titre": titre_depuis_fichier(fichier), "sous_titre": fichier.parent.name, "rayon": RAYON_MUSIQUE,
                "genre": "audio", "annee": 0, "serie": "", "saison": 0, "episode": 0, "vignette": affiche_locale(fichier, False)}
    if rayon == RAYON_PERSO:
        # La date n'est lue que pour les vidéos perso (chaîne « Ce jour-là ») : c'est un appel de plus par fichier sur un NAS.
        try:
            date_fichier = fichier.stat().st_mtime
        except OSError:
            date_fichier = 0.0
        # Première estimation, sans ouvrir le fichier : la sonde la remplacera si le fichier porte sa propre date.
        tournage, origine = date_de_tournage({}, fichier.name, date_fichier)
        return {"chemin": chemin, "titre": titre_depuis_fichier(fichier), "sous_titre": fichier.parent.name, "rayon": rayon,
                "genre": "video", "annee": 0, "serie": "", "saison": 0, "episode": 0, "vignette": "", "date_fichier": date_fichier,
                "tournage": tournage, "tournage_origine": origine}
    identite = analyser(fichier.stem, (fichier.parent.name, fichier.parent.parent.name))
    if identite.est_un_episode:
        # Un épisode rejoint le rayon Séries même s'il traîne dans un dossier de films.
        numero = f"S{identite.saison:02d}E{identite.episode:02d}"
        return {"chemin": chemin, "titre": numero + (" · " + identite.titre_episode if identite.titre_episode else ""),
                "sous_titre": identite.titre, "rayon": RAYON_SERIES, "genre": "video", "annee": identite.annee or 0,
                "serie": identite.titre, "saison": identite.saison, "episode": identite.episode, "vignette": affiche_locale(fichier, True)}
    return {"chemin": chemin, "titre": identite.titre, "sous_titre": str(identite.annee) if identite.annee else fichier.parent.name,
            "rayon": rayon, "genre": "video", "annee": identite.annee or 0, "serie": "", "saison": 0, "episode": 0,
            "vignette": affiche_locale(fichier, False)}


# Les saisons d'au moins deux épisodes (les seules que l'écoute des génériques traite), avec leur nombre
# d'épisodes et ceux qui n'ont pas encore d'empreinte sonore. Un seul passage sur la bibliothèque : compter
# la saison de chaque épisode par une sous-requête figeait l'interface plusieurs dizaines de secondes à partir
# de quelques milliers d'épisodes (ces comptes sont demandés par l'interface à chaque épisode écouté).
SAISONS_ECOUTABLES = (
    "SELECT COUNT(*) AS episodes, SUM(e.empreinte IS NULL OR length(e.empreinte) = 0) AS sans_empreinte "
    "FROM presents m LEFT JOIN ecoutes e ON e.chemin = m.chemin WHERE m.serie != '' AND m.genre = 'video' "
    "GROUP BY m.serie COLLATE NOCASE, m.saison HAVING COUNT(*) >= 2")


class Bibliotheque(QObject):
    """Point d'entrée de l'interface vers les dossiers, les médias et les playlists."""

    parcoursFini = Signal(str, int)                 # dernier dossier conclu, nombre de titres nouveaux (voir _conclure_parcours)
    dossiersChanged = Signal()
    fichiersDeplaces = Signal("QVariantMap")        # { ancien chemin: nouveau } d'un parcours, une fois la base validée
    restauree = Signal()                            # une sauvegarde vient d'être relue : les réglages sont à relire
    _fichiers_trouves = Signal(str, str, list, bool, object)    # dossier, rayon, fichiers décrits, parcours léger (nouveautés seules), relevé (vus, complet)
    _sonde_finie = Signal(str, str, float, str)     # chemin, vignette, durée, constat (voir constats.py)
    _sonde_abandonnee = Signal(str)     # chemin d'un fichier qu'une erreur imprévue a empêché de sonder
    constatsChanged = Signal()                      # un fichier entre dans la page « Fichiers à vérifier », ou en sort
    _tournage_lu = Signal(str, float)               # chemin, date de tournage inscrite dans le fichier
    _morceau_lu = Signal(str, dict)                 # chemin, étiquettes du morceau (voir morceaux.py)
    _saison_ecoutee = Signal(list, list)            # empreintes nouvelles (chemin, octets), génériques (chemin, début, fin) de la saison
    _episode_ecoute = Signal(str, bytes)            # chemin, empreinte : noté tout de suite, une écoute interrompue ne perd rien
    _ecoute_finie = Signal()
    etiquettesChanged = Signal()                    # une étiquette posée ou retirée, ici ou par la synchronisation
    activiteChanged = Signal()                      # un travail de fond commence, avance ou finit : les barres de l'en-tête le montrent
    ecouteChanged = Signal()                        # l'écoute des génériques a avancé : la page Réglages relit ce qu'il reste
    playlistChanged = Signal()
    marquageChanged = Signal()                      # un titre marqué vu ou remis à voir à la main, ou l'annulation n'est plus possible
    radiosChanged = Signal()                        # une radio rangée ou retirée : la page Chaînes relit sa rangée
    extraitsChanged = Signal()                      # un extrait noté ou retiré
    mediaMesure = Signal()                          # la durée d'un fichier vient d'être lue : les chaînes sont à recomposer
    ficheNotee = Signal()                           # genres ou réalisateur viennent de changer : les chaînes qui en vivent aussi
    _morceaux_lus = Signal(object)                   # (jalon, époque, morceaux), émis par le fil de préchargement
    # Une écriture vient d'être refusée (disque plein, dossier protégé). Repart à chaque refus : l'interface ne le dit qu'une fois.
    enregistrementImpossible = Signal()
    lettresChanged = Signal()                       # la grille d'un rayon vient d'être relue : la réglette des lettres aussi (voir tri.py)

    def __init__(self, dossier_donnees: Path, parent=None, sondes_retenues: bool = False,
                 fichier_d_abord: bool = False) -> None:
        """fichier_d_abord : Mire est lancée pour lire un fichier. Ce que la lecture n'attend pas (sauvegarde du jour, contenu
        rangé de nouveau) est laissé à finir_le_lancement."""
        super().__init__(parent)
        self._dossier_donnees = dossier_donnees
        self._dossier_vignettes = dossier_donnees / "vignettes"
        self._dossier_vignettes.mkdir(parents=True, exist_ok=True)
        deja_la = (dossier_donnees / "mire.sqlite").is_file()
        self._base = sqlite3.connect(dossier_donnees / "mire.sqlite", factory=BaseSurveillee)
        self._base.sur_refus = self.enregistrementImpossible.emit
        # Avant toute écriture : une version plus ancienne ne sait pas ce que la plus récente a rangé.
        revision = self._base.execute("PRAGMA user_version").fetchone()[0]
        if revision > REVISION_COURANTE:
            self._base.close()
            raise BaseTropRecente(tr("bibliotheque", "Cette bibliothèque a été ouverte par une version plus récente de Mire. "
                                                     "Installez la dernière version pour la retrouver : rien n'a été modifié."))
        self._garde_code = profils.GardeDuCode()
        self._hasard = random.Random()      # l'ordre des lignées ; les essais lui donnent une graine
        self._base.row_factory = sqlite3.Row
        recherche.brancher(self._base)
        # Jamais quand le schéma va changer : la copie doit alors exister avant, et le contenu suivre aussitôt.
        self._lancement_a_finir = fichier_d_abord and deja_la and revision == REVISION_COURANTE
        if deja_la and not self._lancement_a_finir:
            # Avant toute retouche du schéma : si une mise à jour abîme la base, la copie d'avant existe.
            self._sauvegarder_du_jour()
        schema.preparer_schema(self, ranger=not self._lancement_a_finir)
        self._version_audio = 0         # avance à chaque écriture sur un morceau (voir musique.suivre_les_ecritures)
        musique.suivre_les_ecritures(self)

        self.modele_rayon = ModeleMedias(self)
        self.modele_reprendre = ModeleMedias(self)
        self.modele_recents = ModeleMedias(self)
        # Une rangée par rayon sur l'accueil (voir _apercu).
        self.modele_films = ModeleMedias(self)
        self.modele_series = ModeleMedias(self)
        self.modele_perso = ModeleMedias(self)
        self.modele_elements = ModeleMedias(self)
        self.modele_playlists = ModelePlaylists(self)
        self._modeles = (self.modele_rayon, self.modele_reprendre, self.modele_recents, self.modele_elements,
                         self.modele_films, self.modele_series, self.modele_perso)
        self._rayon_affiche = ""
        self._filtres = dict(SANS_FILTRE)
        self._onglet = ""               # famille affichée dans le rayon (voir familles.py) ; vide : pas d'onglets
        self._onglets: list[dict] = []
        self._serie_ouverte = ""
        self._saga_ouverte = 0          # identifiant TMDB de la saga dont on regarde les films (0 : aucune)
        self._album_ouvert = ""         # dossier de l'album dont on regarde les pistes, dans le rayon Musique (voir albums.py)
        self.accueil_sans_vus = False   # réglable : voir regler_accueil_sans_vus
        self.part_vu = PART_VU      # réglable : part du titre à partir de laquelle il compte comme vu
        self._recherche = ""
        self._playlist_ouverte = 0
        # Ordre de la grille d'un rayon (voir tri.py). Branché par lancer.py sur les réglages « tri@<rayon> » :
        # la bibliothèque ne lit pas les réglages elle-même, les essais la font tourner sans eux.
        self.tri_de: Callable[[str], str] = lambda rayon: tri.ORDRE_PAR_DEFAUT
        # Ce poste échange-t-il son état avec d'autres ? Branché par synchro.Synchro, lu par suivi_fichiers.
        self.est_synchronisee: Callable[[], bool] = lambda: False
        self._lettres: list[dict] = []
        self._rangees: list[dict] = []     # rangées de la recherche en cours (voir recherche.py)
        self._avant_marquage: list[tuple] = []      # de quoi annuler le dernier marquage à la main (voir vus.marquer)
        self._avant_rangement: dict | None = None   # de même pour la dernière correction (voir rangement.corriger)
        self._dit_du_marquage = ""
        for signal in (self.profilsChanged, self.restauree):
            signal.connect(self.oublierMarquage)
        self._parcours_en_cours: set[str] = set()   # dossiers dont le parcours n'est pas fini (un NAS éteint répond très tard)
        self._dernier_parcours = time.time()
        self._introuvables: dict[str, int] = {}     # source -> titres disparus en masse, en attente d'une confirmation
        self._deplaces: dict[str, str] = {}         # ancien chemin -> nouveau, noté par suivi_fichiers, annoncé par fichiersDeplaces
        self._retraits_confirmes: set[str] = set()  # sources dont l'utilisateur a confirmé la disparition massive
        self._parcours_a_conclure: dict[str, int] = {}  # source -> titres nouveaux, en attente de la fin des autres parcours
        self._minuterie_conclusion = QTimer(self, singleShot=True, interval=ATTENTE_MAX_REGROUPEMENT_MS)
        self._minuterie_conclusion.timeout.connect(self._conclure_parcours)
        self._relecture_fiches = Cadence(self._recharger, INTERVALLE_RELECTURE_FICHES_MS, self)
        self._cache_morceaux: tuple[int, list[dict]] | None = None     # voir _morceaux
        self._cache_albums: tuple[list[dict], list[dict]] | None = None  # voir musique.albums_en_memoire
        self._cache_lignee: tuple[list[dict], dict] | None = None       # voir _candidats_de_lignee
        # Préchargement des morceaux (voir precharger_morceaux_apres). L'époque change à chaque oubli de la liste :
        # un profil changé ou une base restaurée n'avancent pas _version_audio.
        self._epoque_morceaux = 0
        self._lecture_morceaux_en_cours = False
        self._essais_prechargement = 0
        self._morceaux_lus.connect(self._recevoir_morceaux)

        self._ecritures_en_attente = 0
        self._minuterie_validation = QTimer(self)
        self._minuterie_validation.setSingleShot(True)
        self._minuterie_validation.setInterval(VALIDATION_DIFFEREE_MS)
        self._minuterie_validation.timeout.connect(self._valider)
        self._fichiers_trouves.connect(self._ranger_fichiers)
        self._sonde_finie.connect(self._noter_sonde)
        self._sonde_abandonnee.connect(self._abandonner_sonde)
        # Le jour que suit « Ce jour-là » : le lanceur le remplace par l'horloge des chaînes, qu'un essai peut figer.
        self.aujourdhui = date.today
        self._tournage_lu.connect(self._noter_tournage)
        self._morceau_lu.connect(self._noter_morceau)
        self.ecoute_active = True       # réglable : chercher les génériques par le son, en tâche de fond
        self._ecoute_en_cours = False
        self._ferme = False
        self._saison_ecoutee.connect(self._noter_ecoute)
        self._episode_ecoute.connect(self._noter_empreinte)
        self.ecouteChanged.connect(self.activiteChanged)
        self._sonde_occupee = False     # écrit par le fil des sondes, lu par activite()
        self._ecoute_finie.connect(self._apres_ecoute)
        self._file_sondes: queue.Queue[str | None] = queue.Queue()
        # Au lancement, ouvrir des fichiers en fond dispute le processeur et le verrou de Python à la construction de
        # l'interface : le lanceur retient les sondes jusqu'à la première image (voir laisser_sonder).
        self._sondes_permises = threading.Event()
        if not sondes_retenues:
            self._sondes_permises.set()
        threading.Thread(target=self._sonder_en_fond, daemon=True).start()

        accueil.charger_accueil(self)
        self._charger_playlists()
        # Les morceaux sans durée sont repris aussi : les versions d'avant la 0.6.0 ne savaient pas la mesurer.
        for ligne in self._base.execute(
                f"SELECT chemin FROM presents WHERE sonde = 0 OR (genre = 'audio' AND (duree = 0 OR sonde < {SONDE_MORCEAU_LU}))"):
            self._file_sondes.put(ligne["chemin"])
        # Les fichiers rangés avant la colonne « constat » repassent une fois à la sonde, qui dira ce qui leur manque.
        # Un fichier resté hors d'atteinte garde NULL : il sera repris au lancement suivant.
        for ligne in self._base.execute(
                f"SELECT chemin FROM medias WHERE constat IS NULL AND sonde != 0 AND absent_depuis = 0 AND genre != '{GENRE_RADIO}'").fetchall():
            self._file_sondes.put(ligne["chemin"])
        # Au lancement, on repasse sur les dossiers connus : des fichiers ont pu arriver depuis.
        for dossier in self._base.execute("SELECT chemin, rayon FROM dossiers").fetchall():
            self._lancer_parcours(dossier["chemin"], dossier["rayon"])

    def _valider_bientot(self) -> None:
        """Valide l'écriture qui vient d'être faite avec les suivantes : dans une demi-seconde, ou dès qu'il y en a cinquante.

        Pour les résultats des travaux de fond seulement. Un geste de l'utilisateur (position, playlist, étiquette)
        se valide tout de suite, et emporte au passage ce qui attendait.
        """
        self._ecritures_en_attente += 1
        if self._ecritures_en_attente >= ECRITURES_EN_ATTENTE_MAX:
            self._valider()
        elif not self._minuterie_validation.isActive():
            self._minuterie_validation.start()

    @Slot()
    def _valider(self) -> None:
        self._minuterie_validation.stop()
        self._ecritures_en_attente = 0
        if not self._ferme:
            self._base.commit()

    def finir_le_lancement(self) -> None:
        """Fait ce que « fichier_d_abord » a remis à plus tard. Appelée une fois le film quitté ; sans effet ensuite."""
        if not self._lancement_a_finir:
            return
        self._lancement_a_finir = False
        self._sauvegarder_du_jour()
        avant = self._base.total_changes
        schema.ranger_le_contenu(self)
        self._base.commit()
        if self._base.total_changes != avant:       # presque jamais : relire l'accueil coûte plus que de ranger
            self._recharger()

    def _sauvegarder_du_jour(self) -> None:
        """Une copie de la base par jour de lancement (voir sauvegarde.py). Un échec n'empêche pas d'ouvrir Mire."""
        try:
            sauvegarde.faire(self._base, self._dossier_donnees / sauvegarde.DOSSIER, date.today())
        except (OSError, sqlite3.Error) as erreur:
            # Disque plein ou dossier protégé : on le note, la bibliothèque reste utilisable.
            journal.warning("Sauvegarde automatique impossible : %s", erreur)

    def _reunir_series(self) -> None:
        """Range sous un seul nom une série que ses fichiers écrivent de deux façons (voir noms.series_a_reunir).

        Les épisodes qui changent de nom reprennent la fiche en ligne de ceux qu'ils rejoignent : tous les
        épisodes d'une série portent la même. Ne valide pas la base : l'appelant le fait.
        """
        # « forme = '' » : un épisode rangé à la main reste dans la série désignée, quel que soit son dossier (voir rangement.suivre_serie).
        episodes = self._base.execute("SELECT chemin, serie, fiche_etat, fiche_id FROM medias WHERE rayon = ? AND serie != '' AND forme = ''", (RAYON_SERIES,)).fetchall()
        # Une fiche choisie ou refusée à la main vaut quel que soit l'identifiant du dossier : l'utilisateur a tranché.
        fiches = frozenset((e["serie"], 0 if e["fiche_etat"] in (FICHE_CHOISIE, FICHE_REFUSEE) else e["fiche_id"]) for e in episodes
                           if e["fiche_etat"] in (FICHE_TROUVEE, FICHE_CHOISIE, FICHE_REFUSEE))
        changements = series_a_reunir([(e["chemin"], e["serie"]) for e in episodes], fiches)
        anciens = {e["chemin"]: e["serie"] for e in episodes}
        for chemin, retenu in changements.items():
            modele = self._base.execute(
                "SELECT fiche_etat, fiche_id, fiche_le, fiche_langue, resume, genres, langue, famille_choisie, affiche_serie, annee FROM medias WHERE rayon = ? AND serie = ? LIMIT 1",
                (RAYON_SERIES, retenu)).fetchone()
            # Personne ne porte encore ce nom (des saisons réunies sous un nom neuf) : la fiche est à chercher.
            fiche = tuple(modele) if modele is not None else (FICHE_A_CHERCHER, 0, 0.0, LANGUE_D_ORIGINE, "", "", "", "", "", 0)
            self._base.execute(
                "UPDATE medias SET serie = ?, sous_titre = ?, fiche_etat = ?, fiche_id = ?, fiche_le = ?, fiche_langue = ?, resume = ?, genres = ?, langue = ?, "
                # Une famille choisie à la main n'est pas perdue parce que la série change de nom.
                "famille_choisie = COALESCE(NULLIF(?, ''), famille_choisie), affiche_serie = ?, annee = COALESCE(NULLIF(?, 0), annee) WHERE chemin = ?", (retenu, retenu, *fiche, chemin))
            # Le générique repéré pour l'ancien nom suit, sauf si le nouveau nom a déjà le sien pour cette saison.
            self._base.execute("UPDATE OR IGNORE generiques SET serie = ? WHERE serie = ?", (retenu, anciens[chemin]))
        for ancien, retenu in {anciens[chemin]: retenu for chemin, retenu in changements.items()}.items():
            rangement.suivre_serie(self, ancien, retenu)

    @property
    def base(self) -> sqlite3.Connection:
        """La base, pour la synchronisation. À n'utiliser que depuis le fil d'interface."""
        return self._base

    def relire_tout(self) -> None:
        """Rafraîchit tout ce qui est affiché, après un changement venu d'ailleurs (synchronisation)."""
        self._recharger()
        self._charger_playlists()

    def changer_de_langue(self) -> None:
        """La langue de l'interface vient de changer : tout ce que Python a déjà écrit est à redire.

        Les titres datés des vidéos perso et les vues SQL portent des mots ; le reste suit le chemin d'un changement de
        profil, qui relit déjà tout ce qui s'affiche.
        """
        self._titrer_videos_perso()
        famille.appliquer_profil(self)
        playlists.charger_elements(self)
        self.dossiersChanged.emit()

    # --- Dossiers et parcours ---

    @Slot(QUrl, str)
    def ajouterDossier(self, adresse: QUrl, rayon: str) -> None:
        """Ajoute un dossier (local ou réseau) à un rayon et lance son parcours."""
        chemin = adresse.toLocalFile() or adresse.toString()
        # Le même dossier écrit autrement est la même source : la déclarer deux fois rangerait chaque titre deux fois.
        chemin = next((d["chemin"] for d in self._base.execute("SELECT chemin FROM dossiers") if sources.normal(d["chemin"]) == sources.normal(chemin)), chemin)
        if rayon not in RAYONS_VIDEO and rayon != RAYON_MUSIQUE and rayon not in categories.noms(self._base):
            rayon = RAYONS_VIDEO[0]
        self._base.execute("INSERT OR REPLACE INTO dossiers VALUES (?, ?)", (chemin, rayon))
        self._base.commit()
        # Le dossier se montre tout de suite (page Réglages, mire de réglage), sans attendre la fin de son parcours.
        self.dossiersChanged.emit()
        self._lancer_parcours(chemin, rayon)

    @Slot()
    def actualiser(self) -> None:
        """Cherche les fichiers arrivés depuis le dernier passage, sans redécrire ceux qu'on connaît.

        Appelée quand la fenêtre revient au premier plan, puis de loin en loin (voir Principal.qml). On ne
        surveille pas les dossiers en continu : sur un NAS, cela empêcherait ses disques de se mettre en veille.
        Les fichiers disparus sont masqués, à condition que le dossier ait répondu en entier (voir suivi_fichiers.suivre_fichiers).
        """
        if time.time() - self._dernier_parcours < PAUSE_ENTRE_PARCOURS_S:
            return
        self._dernier_parcours = time.time()
        for dossier in self._base.execute("SELECT chemin, rayon FROM dossiers").fetchall():
            self._lancer_parcours(dossier["chemin"], dossier["rayon"], leger=True)

    def _lancer_parcours(self, dossier: str, rayon: str, leger: bool = False) -> None:
        if dossier in self._parcours_en_cours:
            return
        self._parcours_en_cours.add(dossier)
        self.activiteChanged.emit()
        condition, valeurs = sources.titres_de(self._base, dossier)
        connus = frozenset(ligne["chemin"] for ligne in self._base.execute(f"SELECT chemin FROM medias WHERE {condition}", valeurs))
        a_part = frozenset(sources.normal(autre) for autre in sources.dedans(self._base, dossier))
        threading.Thread(target=self._parcourir, args=(dossier, rayon, connus, a_part, leger), daemon=True).start()

    def _parcourir(self, dossier: str, rayon: str, connus: frozenset[str], a_part: frozenset[str], leger: bool) -> None:
        """Fil de fond : liste les fichiers lisibles. Un dossier injoignable donne une liste vide, sans erreur.

        Seuls les fichiers inconnus sont décrits : la taille et la date des autres, seules utiles, sont dans le relevé
        (voir suivi_fichiers.suivre_fichiers). Décrire 90 000 fichiers connus à chaque lancement prenait le verrou de
        Python des secondes durant et ralentissait l'interface. Le parcours léger écarte en plus les fichiers en cours de copie.
        """
        vus, complet = relever(dossier, a_part)
        trouves = []
        for chemin, (taille, date_fichier) in vus.items():
            if chemin in connus or (leger and en_cours_de_copie(chemin)):
                continue
            trouves.append({**decrire(chemin, rayon), "taille": taille, "date_fichier": date_fichier})
        self._fichiers_trouves.emit(dossier, rayon, trouves, leger, {"vus": vus, "complet": complet})

    @Slot(str, str, list, bool, object)
    def _ranger_fichiers(self, dossier: str, rayon: str, fiches: list, leger: bool, releve: dict) -> None:
        self._parcours_en_cours.discard(dossier)
        # En fin de fonction plutôt qu'ici : les fichiers à sonder ne sont mis en file que plus bas.
        QTimer.singleShot(0, self.activiteChanged.emit)
        signales = dict(self._introuvables)
        change, fiches = suivi_fichiers.suivre_fichiers(self, dossier, fiches, releve["vus"], releve["complet"])
        if signales != self._introuvables:
            self.dossiersChanged.emit()
        # Les fichiers connus ne sont pas décrits (voir _parcourir) ; leur taille et leur date ont été tenues à jour par
        # suivre_fichiers. Un fichier rangé entre-temps (deux parcours qui se croisent) n'est pas rangé deux fois.
        connus = {ligne["chemin"] for ligne in self._base.execute("SELECT chemin FROM medias")}
        maintenant = time.time()
        nouveaux = 0
        for fiche in fiches:
            if fiche["chemin"] in connus:
                continue
            self._base.execute(
                "INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, annee, serie, saison, episode, vignette, affiche, date_fichier, taille, "
                "tournage, tournage_origine) "
                "VALUES (:chemin, :titre, :sous_titre, :rayon, :genre, :ajoute, :annee, :serie, :saison, :episode, :vignette, :affiche, :date_fichier, :taille, "
                ":tournage, :tournage_origine)",
                {"date_fichier": 0.0, "taille": 0, "tournage": 0.0, "tournage_origine": "", **fiche, "ajoute": maintenant, "affiche": int(bool(fiche["vignette"]))},
            )
            self._file_sondes.put(fiche["chemin"])
            nouveaux += 1
        self._base.commit()
        if self._deplaces:
            # Après la validation : reglages.json ne doit pas suivre un déplacement que la base n'aurait pas gardé.
            deplaces, self._deplaces = self._deplaces, {}
            self.fichiersDeplaces.emit(deplaces)
        # Rien de neuf (le cas de presque chaque lancement) : on ne dérange ni l'affichage, ni les chaînes, ni la
        # recherche des fiches. Avant, chaque source relisait tout et faisait recomposer les chaînes (audit de rapidité 0.65, B3).
        if nouveaux or change:
            self._parcours_a_conclure[dossier] = self._parcours_a_conclure.get(dossier, 0) + nouveaux
        if not self._parcours_en_cours:
            self._conclure_parcours()
        elif self._parcours_a_conclure and not self._minuterie_conclusion.isActive():
            self._minuterie_conclusion.start()

    def _conclure_parcours(self) -> None:
        """Un seul passage pour toutes les sources parcourues ensemble (le lancement en parcourt quatre d'un coup).

        Rattachement des bonus, réunion des séries et des versions, relecture de l'affichage et « parcoursFini »
        (chaînes, fiches en ligne, synchronisation) : chacun relit toute la bibliothèque, une fois suffit.
        Appelée quand le dernier parcours en cours se termine, ou après ATTENTE_MAX_REGROUPEMENT_MS.
        """
        self._minuterie_conclusion.stop()
        if self._parcours_a_conclure:
            dernier = next(reversed(self._parcours_a_conclure))
            nouveaux = sum(self._parcours_a_conclure.values())
            self._parcours_a_conclure.clear()
            # Ce que l'utilisateur a dit de ce dossier passe avant ce que le nom du fichier laisse croire.
            rangement.appliquer_regles(self)
            # Avant tout le reste : un épisode pris pour un film fausserait les bonus, les versions et la recherche des fiches.
            episodes.ranger(self)
            self._rattacher_bonus()
            self._reunir_series()
            # Après le suivi des fichiers : une version disparue rend sa place à celle qui reste.
            self._reunir_versions()
            self._base.commit()
            self._recharger()
            self.parcoursFini.emit(dernier, nouveaux)
            self.dossiersChanged.emit()
        self._lancer_ecoute()

    def _rattacher_bonus(self) -> None:
        """Note, pour chaque vidéo du rayon Films, le film qu'elle accompagne si c'est un bonus (voir bonus.py).

        Refait en entier à chaque passage : un film ajouté après ses bonus les reçoit, un dossier renommé les rend.
        Ce que l'utilisateur a rangé à la main n'est pas refait, sauf un bonus dont le film ou la série n'est plus là.
        """
        lignes = self._base.execute("SELECT chemin, bonus_de, forme FROM medias WHERE rayon = ? AND genre = 'video' AND forme != ?", (RAYON_FILMS, rangement.BONUS)).fetchall()
        liens = bonus.rattacher([ligne["chemin"] for ligne in lignes])
        for ligne in lignes:
            film = liens.get(ligne["chemin"], "") if not ligne["forme"] else ""
            if film != ligne["bonus_de"]:
                self._base.execute("UPDATE medias SET bonus_de = ? WHERE chemin = ?", (film, ligne["chemin"]))
        rangement.liberer_bonus(self)

    @Slot(str, result="QVariantList")
    def bonusDe(self, chemin: str) -> list[dict]:
        """Les bonus de ce film, ou de cette série (« serie:Nom »), pour sa page : [{ chemin, titre, duree }]."""
        return [{"chemin": b["chemin"], "titre": bonus.nom_affiche(b["chemin"], b["titre"]), "duree": b["duree"]}
                # « bonus_de != '' » ne filtre rien de plus : il fait prendre l'index partiel medias_bonus.
                for b in self._base.execute("SELECT chemin, titre, duree FROM lisibles WHERE bonus_de != '' AND bonus_de = ? AND absent_depuis = 0 "
                                            "ORDER BY titre COLLATE NOCASE", (chemin,))]

    def regler_accueil_sans_vus(self, sans_vus: bool) -> None:
        """Réglage « Accueil : cacher ce qui est déjà vu » ; l'accueil est relu tout de suite."""
        if sans_vus != self.accueil_sans_vus:
            self.accueil_sans_vus = sans_vus
            accueil.charger_accueil(self)

    # --- Fichiers disparus, revenus, déplacés ---

    @Slot(str)
    def confirmerRetrait(self, dossier: str) -> None:
        """L'utilisateur confirme que les titres introuvables d'une source ont bien disparu : le prochain parcours les masque."""
        source = self._base.execute("SELECT rayon FROM dossiers WHERE chemin = ?", (dossier,)).fetchone()
        if source is None:
            return
        self._retraits_confirmes.add(dossier)
        self._lancer_parcours(dossier, source["rayon"], leger=True)

    @Slot(result="QVariantList")
    def dossiers(self) -> list[dict]:
        """Sources déclarées, pour la page Réglages : chemin, rayon, nombre de titres. Leur état (en ligne ou non) est vérifié à part, en fil de fond (reseau.py) : un NAS éteint met de longues secondes à répondre."""
        declarees = []
        for d in self._base.execute("SELECT chemin, rayon FROM dossiers ORDER BY rayon, chemin").fetchall():
            condition, valeurs = sources.titres_de(self._base, d["chemin"])
            nombre = self._base.execute(f"SELECT COUNT(*) FROM presents WHERE {condition}", valeurs).fetchone()[0]
            # « introuvables » : disparition massive constatée, que l'utilisateur doit confirmer (voir suivi_fichiers.suivre_fichiers).
            declarees.append({"chemin": d["chemin"], "rayon": d["rayon"], "nombre": nombre, "introuvables": self._introuvables.get(d["chemin"], 0)})
        return declarees

    @Slot(str)
    def retirerDossier(self, dossier: str) -> None:
        """Oublie une source et ses titres, sauf ceux qu'une autre source contient. Les fichiers eux-mêmes ne sont pas touchés."""
        if large := sources.autour(self._base, dossier):
            # « Films/Enfants » retiré, « Films » reste : ses titres sont toujours dans Mire. Le parcours de « Films » les reprend
            # avec leurs reprises (voir suivi_fichiers.reprendre_les_memes) ; les effacer ici les aurait perdues.
            self._base.execute("DELETE FROM dossiers WHERE chemin = ?", (dossier,))
            self._introuvables.pop(dossier, None)
            self._base.commit()
            self.dossiersChanged.emit()
            self._lancer_parcours(large["chemin"], large["rayon"])
            return
        condition, valeurs = sources.titres_de(self._base, dossier)
        vus.oublier_les_vus(self._base, condition, valeurs)
        self._base.execute(f"DELETE FROM medias WHERE {condition}", valeurs)
        self._base.execute("DELETE FROM elements WHERE chemin NOT IN (SELECT chemin FROM medias)")
        self._base.execute("DELETE FROM ecoutes WHERE chemin NOT IN (SELECT chemin FROM medias)")
        self._base.execute("DELETE FROM extraits WHERE chemin NOT IN (SELECT chemin FROM medias)")
        self._base.execute(f"DELETE FROM regles_dossiers WHERE {condition.replace('chemin', 'dossier')}", valeurs)
        self._base.execute("DELETE FROM dossiers WHERE chemin = ?", (dossier,))
        # Un bonus rangé ailleurs, dont le film ou la série était là, reparaît.
        self._rattacher_bonus()
        # La version principale d'un film était peut-être dans ce dossier : celles qui restent ailleurs reparaissent.
        self._reunir_versions()
        self._introuvables.pop(dossier, None)
        self._base.commit()
        self._recharger()
        self._charger_playlists()
        self.dossiersChanged.emit()

    # --- « Dans la lignée de ce morceau » (voir lignee.py) ---

    def _candidats_de_lignee(self, rayon: str) -> tuple[list[dict], dict[tuple[str, str], list[int]]]:
        return musique.candidats_de_lignee(self, rayon)

    @Slot(str, "QVariantList", result="QVariantList")
    def lignee(self, chemin: str, deja: list) -> list[dict]:
        return musique.suite_de_lignee(self, chemin, deja)

    @Slot(str, result=str)
    def refusDeLignee(self, chemin: str) -> str:
        return musique.refus_de_lignee(self, chemin)

    # --- Fichiers à vérifier (voir constats.py) ---

    @Slot(result="QVariantList")
    def fichiersAVerifier(self) -> list[dict]:
        """Les fichiers qui clochent, pour la page des Réglages : rangés par raison, la plus gênante en tête.

        Chaque ligne : chemin, nom et dossier du fichier, code du constat, nom de son groupe, phrase à montrer.
        Un fichier absent (disque éteint) n'y paraît pas, un constat ignoré non plus.
        """
        # Seuls les fichiers qui ont un constat, une coupure, ou une taille partagée par un autre (condition d'un
        # double, voir constats.doubles) sont lus : relire toute la table coûtait 0,4 s à 90 000 titres, et ce compte
        # est fait dès l'ouverture des Réglages (audit de rapidité 0.65, I6). Les tailles partagées ratissent plus large
        # que la règle des doubles (même taille ET même durée, fichiers présents seulement) : constats.doubles fait le
        # tri exact sur ce reste. Elles se lisent dans l'index partiel medias_par_taille, sans relire la table.
        lignes = self._base.execute(
            "SELECT chemin, taille, duree, constat, coupe_a, constats_ignores FROM medias "
            f"WHERE absent_depuis = 0 AND genre != '{GENRE_RADIO}' AND (constat != '' OR coupe_a != 0 OR taille IN ("
            "SELECT taille FROM medias WHERE taille > 0 AND duree > 0 GROUP BY taille HAVING COUNT(*) > 1))").fetchall()
        en_double = constats.doubles((ligne["chemin"], ligne["taille"], ligne["duree"]) for ligne in lignes)
        trouves = []
        for ligne in lignes:
            chemin = ligne["chemin"]
            codes = [ligne["constat"]] if ligne["constat"] else []
            if ligne["coupe_a"]:
                codes.append(constats.COUPE)
            if chemin in en_double:
                codes.append(constats.DOUBLE)
            for code in codes:
                if constats.est_ignore(ligne["constats_ignores"], code, ligne["taille"]):
                    continue
                autre = str(Path(en_double[chemin]).parent) if code == constats.DOUBLE else ""
                trouves.append({
                    "chemin": chemin, "nom": Path(chemin).name, "dossier": str(Path(chemin).parent), "code": code,
                    "groupe": constats.groupe(code),
                    "phrase": constats.phrase(code, coupe_a=ligne["coupe_a"], duree=ligne["duree"], autre_dossier=autre),
                })
        return sorted(trouves, key=lambda f: (constats.ORDRE.index(f["code"]), f["chemin"].lower()))

    @Slot(result=int)
    def nombreDeFichiers(self) -> int:
        """Combien de fichiers la bibliothèque suit en ce moment (les radios n'en sont pas)."""
        return self._base.execute(f"SELECT COUNT(*) FROM medias WHERE absent_depuis = 0 AND genre != '{GENRE_RADIO}'").fetchone()[0]

    @Slot(str)
    def reverifier(self, chemin: str) -> None:
        """Oublie ce qu'on savait du fichier et le repasse à la sonde : il a pu être réparé ou recopié."""
        self._base.execute("UPDATE medias SET constat = NULL, coupe_a = 0 WHERE chemin = ?", (chemin,))
        self._base.commit()
        self._file_sondes.put(chemin)
        self.activiteChanged.emit()
        self.constatsChanged.emit()

    @Slot()
    def toutReverifier(self) -> None:
        for chemin in {fichier["chemin"] for fichier in self.fichiersAVerifier()}:
            self.reverifier(chemin)

    @Slot(str, str)
    def ignorerConstat(self, chemin: str, code: str) -> None:
        """L'utilisateur sait, et ne veut plus voir cette ligne : elle reviendra seulement si le fichier change."""
        ligne = self._base.execute("SELECT taille, constats_ignores FROM medias WHERE chemin = ?", (chemin,)).fetchone()
        if ligne is None:
            return
        self._base.execute("UPDATE medias SET constats_ignores = ? WHERE chemin = ?",
                           (constats.avec_ignore(ligne["constats_ignores"], code, ligne["taille"]), chemin))
        self._base.commit()
        self.constatsChanged.emit()

    @Slot(str, float, float)
    def noterCoupure(self, chemin: str, position: float, duree: float) -> None:
        """Le lecteur est arrivé au bout du fichier bien avant sa durée annoncée : on retient où.

        Vidéos seulement : un MP3 à débit variable sans en-tête Xing a une durée annoncée fausse (mpv l'estime
        d'après le début du fichier) ; un morceau sain y passerait pour coupé (vérifié : 330 s annoncées 1 269 s).
        """
        if not constats.est_coupe(position, duree):
            return
        self._base.execute("UPDATE medias SET coupe_a = ? WHERE chemin = ? AND genre = 'video'", (position, chemin))
        self._base.commit()
        self.constatsChanged.emit()

    @Slot(str)
    def ouvrirDossierDe(self, chemin: str) -> None:
        """Montre le dossier du fichier dans l'explorateur du poste. Mire ne supprime ni ne déplace rien elle-même."""
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(chemin).parent)))

    @Slot()
    def relireDossiers(self) -> None:
        for d in self._base.execute("SELECT chemin, rayon FROM dossiers").fetchall():
            self._lancer_parcours(d["chemin"], d["rayon"])
    # --- Vignettes et durées (fil de fond) ---

    @Slot()
    def laisser_sonder(self) -> None:
        """Libère le fil des sondes, retenu au lancement par « sondes_retenues »."""
        self._sondes_permises.set()

    def _sonder_en_fond(self) -> None:
        """Fil de fond : ouvre chaque fichier de la file (voir sonde.py) et rend les résultats par signal."""
        self._sondes_permises.wait()
        sonde.sonder(
            self._file_sondes, self._dossier_vignettes, EXTENSIONS_AUDIO,
            au_debut=lambda: setattr(self, "_sonde_occupee", True),
            sur_morceau=self._morceau_lu.emit, sur_tournage=self._tournage_lu.emit, sur_fin=self._sonde_finie.emit,
            sur_abandon=self._sonde_abandonnee.emit,
        )

    @Slot(str, float)
    def _noter_tournage(self, chemin: str, tournage: float) -> None:
        # Seules les vidéos perso sont datées : la date de fabrication du fichier d'un film ne dit rien du film.
        # L'écriture est validée avec celle de la sonde, qui suit aussitôt.
        self._base.execute("UPDATE medias SET tournage = ?, tournage_origine = ? WHERE chemin = ? AND rayon = ?",
                           (tournage, ORIGINE_INTERNE, chemin, RAYON_PERSO))

    def _titrer_videos_perso(self, chemin: str = "") -> None:
        """Donne aux vidéos perso au nom d'appareil (« VID 20231225 143012 ») un titre lisible : leur date de tournage.

        Le titre est rangé dans « titre_fiche », que la vue « lisibles » préfère au nom du fichier : accueil,
        chaînes, recherche et téléphone le reçoivent sans rien changer. Les vidéos perso n'ont jamais de fiche
        en ligne, la colonne est libre pour elles. Un fichier nommé par une personne garde son nom.
        Sans chemin : toute la bibliothèque (au lancement, pour les bases d'avant cette règle).
        """
        condition, valeurs = ("AND chemin = ?", (chemin,)) if chemin else ("", ())
        lignes = self._base.execute(
            f"SELECT chemin, titre, titre_fiche, tournage, tournage_origine FROM medias WHERE rayon = ? AND genre = 'video' {condition}",
            (RAYON_PERSO, *valeurs)).fetchall()
        for ligne in lignes:
            voulu = titre_date(ligne["tournage"], ligne["tournage_origine"]) if ligne["tournage"] and nom_d_appareil(ligne["titre"]) else ""
            if voulu != ligne["titre_fiche"]:
                self._base.execute("UPDATE medias SET titre_fiche = ? WHERE chemin = ?", (voulu, ligne["chemin"]))

    @Slot(str, dict)
    def _noter_morceau(self, chemin: str, lues: dict) -> None:
        """Range ce que le morceau dit de lui-même. Un champ absent du fichier ne remplace rien : le nom du fichier reste."""
        if not any(lues.values()):
            # Morceau sans étiquettes, ou fichier hors d'atteinte à cet instant. Un morceau renommé repasse à la sonde alors
            # que Mire connaît déjà son artiste et son album : un NAS endormi ne doit pas les effacer.
            return
        # L'écriture est validée avec celle de la sonde, qui suit aussitôt.
        self._base.execute(
            "UPDATE medias SET titre = CASE WHEN :titre != '' THEN :titre ELSE titre END, sous_titre = :sous_titre, artiste = :artiste, "
            "album = :album, genres = :genre, annee = :annee, piste = :piste WHERE chemin = :chemin AND genre = 'audio'",
            {**lues, "chemin": chemin, "sous_titre": morceaux.sous_titre(lues, Path(chemin).parent.name)})

    @Slot(str, str, float, str)
    def _noter_sonde(self, chemin: str, vignette: str, duree: float, constat: str) -> None:
        # La sonde suivante, s'il y en a une, relève le drapeau aussitôt : le compte de activite() reste juste à un fichier près.
        self._sonde_occupee = False
        self.activiteChanged.emit()
        self._base.execute(
            # La sonde finit parfois après la recherche en ligne : l'image tirée de la vidéo ne doit pas chasser la jaquette.
            "UPDATE medias SET vignette = CASE WHEN affiche = 1 OR ? = '' "
            f"OR (fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE}) AND vignette != '') THEN vignette ELSE ? END, "
            f"duree = MAX(duree, ?), sonde = CASE WHEN genre = 'audio' THEN {SONDE_MORCEAU_LU} ELSE {SONDE_FAITE} END WHERE chemin = ?",
            (vignette, vignette, duree, chemin),
        )
        if constat != constats.INCONNU:
            avant = self._base.execute("SELECT constat FROM medias WHERE chemin = ?", (chemin,)).fetchone()
            self._base.execute("UPDATE medias SET constat = ? WHERE chemin = ?", (constat, chemin))
            if avant is not None and (avant["constat"] or "") != constat:
                self.constatsChanged.emit()
        # La sonde vient peut-être de lire la vraie date de tournage : le titre daté la suit.
        self._titrer_videos_perso(chemin)
        for voisin in self._partager_pochette(chemin):
            self._rafraichir_media(voisin)
        self._valider_bientot()
        self._rafraichir_media(chemin)
        self.mediaMesure.emit()

    def _partager_pochette(self, chemin: str) -> list[str]:
        """Dans un dossier d'album, la pochette d'un morceau sert à ceux qui n'en ont pas ; rend les morceaux changés.

        Un album rippé ne porte souvent l'image que sur une partie de ses pistes : sans ce partage, la
        grille montrerait le même disque tantôt avec, tantôt sans pochette.
        """
        ligne = self._base.execute("SELECT genre, vignette FROM medias WHERE chemin = ?", (chemin,)).fetchone()
        if ligne is None or ligne["genre"] != "audio":
            return []
        dossier = Path(chemin).parent
        # Les voisins sont cherchés par un intervalle sur le texte du chemin jusqu'à son dernier séparateur : la clé
        # de la table sert d'index (un LIKE '%…' relisait toute la table, 24 ms par morceau à 80 000 : audit 0.61, I5).
        # Les chemins rangés mêlent « / » et « \ », mais ceux d'un même dossier viennent du même parcours et partagent
        # ce début ; Path tranche ensuite (un sous-dossier commence pareil).
        fin_du_dossier = max(chemin.rfind("/"), chemin.rfind("\\")) + 1
        prefixe = chemin[:fin_du_dossier]
        voisins = [dict(v) for v in self._base.execute(f"SELECT chemin, vignette FROM medias WHERE genre = 'audio' AND {SOUS_DOSSIER}",
                                                        (prefixe, prefixe + FIN_DE_PREFIXE))
                   if Path(v["chemin"]).parent == dossier and v["chemin"] != chemin]
        if ligne["vignette"]:
            sans_image = [v["chemin"] for v in voisins if not v["vignette"]]
            self._base.executemany("UPDATE medias SET vignette = ? WHERE chemin = ?", [(ligne["vignette"], v) for v in sans_image])
            return sans_image
        pochette = next((v["vignette"] for v in voisins if v["vignette"]), "")
        if pochette:
            self._base.execute("UPDATE medias SET vignette = ? WHERE chemin = ?", (pochette, chemin))
        return []

    # --- Radios (voir radios.py) ---

    @Slot(result="QVariantList")
    def radiosRangees(self) -> list[dict]:
        """Les radios de la maison, par nom : [{ chemin, titre, genre }], pour la rangée de la page Chaînes."""
        return [{"chemin": r["chemin"], "titre": r["titre"], "genre": "" if r["sous_titre"] == SOUS_TITRE_RADIO else r["sous_titre"]}
                for r in self._base.execute(f"SELECT chemin, titre, sous_titre FROM presents WHERE genre = '{GENRE_RADIO}' ORDER BY titre COLLATE NOCASE")]

    def ajouter_radio(self, nom: str, adresse: str, genre: str = "") -> bool:
        """Range un flux ; faux s'il y est déjà. L'adresse a été contrôlée par radios.py.

        La ligne reste attachée au rayon Musique dans la base (la télécommande et les sauvegardes s'y fient),
        mais la grille de ce rayon ne la montre plus.
        """
        if self._base.execute("SELECT 1 FROM medias WHERE chemin = ?", (adresse,)).fetchone():
            return False
        # « sonde » posée d'emblée : un flux n'a ni image à saisir ni durée à mesurer.
        self._base.execute(
            "INSERT INTO medias (chemin, titre, sous_titre, rayon, genre, ajoute, sonde) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (adresse, " ".join(nom.split()) or adresse, " ".join(genre.split()) or SOUS_TITRE_RADIO, RAYON_MUSIQUE, GENRE_RADIO, time.time(), SONDE_FAITE))
        self._base.commit()
        self._recharger()
        self.radiosChanged.emit()
        return True

    def _est_une_radio(self, chemin: str) -> bool:
        return self._base.execute("SELECT 1 FROM medias WHERE chemin = ? AND genre = ?", (chemin, GENRE_RADIO)).fetchone() is not None

    def retirer_radio(self, adresse: str) -> None:
        self._base.execute("DELETE FROM medias WHERE chemin = ? AND genre = ?", (adresse, GENRE_RADIO))
        self._base.execute("DELETE FROM elements WHERE chemin NOT IN (SELECT chemin FROM medias)")
        self._base.execute("DELETE FROM extraits WHERE chemin NOT IN (SELECT chemin FROM medias)")
        self._base.commit()
        self._recharger()
        self._charger_playlists()
        self.radiosChanged.emit()

    # --- Extraits : un début et une fin marqués dans un titre ; aucun fichier n'est écrit ---

    @Slot(str, float, float, result=bool)
    def noterExtrait(self, chemin: str, debut: float, fin: float) -> bool:
        """Note un extrait ; faux s'il est trop court ou à l'envers (la fin marquée avant le début)."""
        if fin - debut < EXTRAIT_MIN_S or debut < 0:
            return False
        self._base.execute("INSERT INTO extraits (chemin, debut, fin, cree) VALUES (?, ?, ?, ?)", (chemin, debut, fin, time.time()))
        self._base.commit()
        self.extraitsChanged.emit()
        return True

    @Slot(result="QVariantList")
    def extraits(self) -> list[dict]:
        """Les extraits des titres présents, du plus ancien au plus récent, avec ce qu'il faut pour les montrer et les lire."""
        return [dict(ligne) for ligne in self._base.execute(
            "SELECT e.id AS identifiant, e.chemin AS chemin, e.debut AS debut, e.fin AS fin, m.titre AS titre, m.sous_titre AS sousTitre, "
            "m.rayon AS rayon FROM extraits e JOIN presents m ON m.chemin = e.chemin ORDER BY e.cree, e.id")]

    @Slot(int)
    def retirerExtrait(self, identifiant: int) -> None:
        self._base.execute("DELETE FROM extraits WHERE id = ?", (identifiant,))
        self._base.commit()
        self.extraitsChanged.emit()

    # --- Fiches en ligne (voir fiches.py) ---

    def sans_fiche(self, avant: float, langue: str = LANGUE_D_ORIGINE) -> list[tuple[str, str, int, bool, int, bool]]:
        return fiches_base.sans_fiche(self, avant, langue)

    @Slot(result="QVariantList")
    def titresSansFiche(self) -> list[dict]:
        return fiches_base.titres_sans_fiche(self)

    @Slot(str, result="QVariantList")
    def titresSansFicheDe(self, rayon: str) -> list[dict]:
        return fiches_base.titres_sans_fiche(self, rayon)

    def noter_fiche(self, cible: str, fiche: dict) -> None:
        fiches_base.noter_fiche(self, cible, fiche)

    def garder_la_fiche(self, cible: str, langue: str) -> None:
        fiches_base.garder_la_fiche(self, cible, langue)

    def sans_saga(self) -> list[tuple[str, int]]:
        return fiches_base.sans_saga(self)

    def noter_saga(self, chemin: str, saga: dict) -> None:
        fiches_base.noter_saga(self, chemin, saga)

    # --- Versions d'un film et sagas (voir sagas.py) ---

    def _reunir_versions(self, fiches_tmdb: tuple[int, ...] = ()) -> bool:
        """Voir versions.reunir_versions : gardée ici parce que les essais l'appellent."""
        return versions.reunir_versions(self, fiches_tmdb)

    @Slot(str, result="QVariantList")
    def versionsDe(self, chemin: str) -> list[dict]:
        """Les versions de ce film, pour sa page : [{ chemin, edition, definition, poids, fichier, duree, choisie }].

        Vide pour un film qui n'en a qu'une. La version lue (« choisie ») vient d'abord.
        """
        return versions.versions_de(self, chemin)

    @Slot(str)
    def choisirVersion(self, chemin: str) -> None:
        """Retient cette version du film : c'est elle que « Lire » lance désormais, et sa carte qui se montre."""
        versions.choisir_version(self, chemin)

    @Slot(str)
    def separerVersion(self, chemin: str) -> None:
        """« Ce n'est pas le même film » : ce fichier quitte le groupe de versions et retrouve sa propre carte."""
        versions.separer_version(self, chemin)

    def _carte_de_saga(self, saga_id: int) -> dict:
        """Voir versions.carte_de_saga : gardée ici parce que les essais l'appellent."""
        return versions.carte_de_saga(self, saga_id)

    def _cartes_de_saga(self) -> list[dict]:
        """Voir versions.cartes_de_saga : gardée ici parce que les essais l'appellent."""
        return versions.cartes_de_saga(self)

    @Slot(int)
    def montrerSaga(self, saga_id: int) -> None:
        """Ouvre une saga : ses films, dans l'ordre de sortie. Le rayon affiché reste le même."""
        versions.montrer_saga(self, saga_id)

    @Slot(int, result="QVariantMap")
    def ficheSaga(self, saga_id: int) -> dict:
        """Ce que l'en-tête d'une saga affiche : nom, compte, années, et le film à lire (le premier pas encore vu)."""
        return versions.fiche_saga(self, saga_id)

    def sans_realisateur(self) -> list[tuple[str, int]]:
        """Les films qui ont une fiche mais dont le réalisateur n'a jamais été demandé : (chemin, identifiant TMDB).

        Ce sont les fiches rangées avant que Mire ne garde le réalisateur ; les nouvelles le reçoivent avec la fiche.
        """
        films = self._base.execute(f"SELECT chemin, fiche_id FROM presents WHERE {A_FICHES_DE_FILM} AND fiche_id > 0 "
                                   f"AND fiche_etat IN ({FICHE_TROUVEE}, {FICHE_CHOISIE}) AND realisateur IS NULL")
        return [(f["chemin"], f["fiche_id"]) for f in films]

    def noter_realisateur(self, chemin: str, realisateur: str) -> None:
        self._base.execute("UPDATE medias SET realisateur = ? WHERE chemin = ?", (realisateur, chemin))
        self._valider_bientot()
        self.ficheNotee.emit()

    @Slot(str, result="QVariantMap")
    def fiche(self, chemin: str) -> dict:
        """Tout ce que la page d'un titre affiche : identité, avancement, résumé et genres venus de la fiche en ligne."""
        e = self._base.execute("SELECT * FROM lisibles WHERE chemin = ?", (chemin,)).fetchone()
        if e is None:
            return {}
        return {"chemin": chemin, "titre": e["titre"], "sousTitre": e["sous_titre"], "annee": e["annee"], "duree": e["duree"],
                "rayon": e["rayon"], "genre": e["genre"], "vignette": QUrl.fromLocalFile(e["vignette"]).toString() if e["vignette"] else "",
                "resume": e["resume"], "genres": genres.liste_affichee(e["genres"]), "ficheEtat": e["fiche_etat"], "vu": bool(e["vu"]),
                "reprise": e["position"] if e["position"] > SEUIL_REPRISE_S else 0.0,
                "avance": e["position"] / e["duree"] if e["duree"] > 0 else 0.0, "dossier": str(Path(chemin).parent)}

    # --- Lecture : reprise et « vu » ---

    @Slot(str, float, float)
    def noterPosition(self, chemin: str, position: float, duree: float) -> None:
        if self._est_une_radio(chemin):
            # Un flux n'a ni point de reprise ni fin : la « durée » que mpv lui donne n'est que ce qu'il a déjà reçu.
            return
        vu = duree > 0 and position >= self.part_vu * duree
        # Le cache des morceaux suit cette note au lieu d'être jeté (voir _morceaux) : relevé avant toute écriture.
        cache_a_jour = self._morceaux_a_jour()
        # Une lecture de plus, comptée une seule fois : la position est notée plusieurs fois pendant les dernières
        # secondes, mais dès la première elle est remise à zéro. Un titre très court n'est noté qu'à sa fin : pour lui,
        # c'est le temps passé depuis la dernière note qui dit qu'il s'agit bien d'une nouvelle écoute.
        avant = self._base.execute("SELECT position, lu_le, vu FROM medias WHERE chemin = ?", (chemin,)).fetchone()
        maintenant = time.time()
        nouvelle_lecture = vu and avant is not None and (avant["position"] > 0 or time.time() - avant["lu_le"] > duree)
        self._base.execute(
            "UPDATE medias SET position = ?, duree = ?, vu = MAX(vu, ?), lu_le = ?, lectures = lectures + ? WHERE chemin = ?",
            # Un titre terminé repart du début la fois suivante.
            (0.0 if vu else position, duree, int(vu), maintenant, int(nouvelle_lecture), chemin),
        )
        if vu:
            # « Vu » vaut pour le film entier : ses autres versions le sont aussi.
            film = self._base.execute("SELECT version_de FROM medias WHERE chemin = ?", (chemin,)).fetchone()
            principale = (film["version_de"] if film else "") or chemin
            self._base.execute("UPDATE medias SET vu = 1 WHERE version_de = ? OR chemin = ?", (principale, principale))
            vus.noter_lecture(self._base, vus.versions_comprises(self._base, [chemin]), True, maintenant)
        elif avant is not None and avant["vu"]:
            vus.noter_lecture(self._base, [chemin], False, avant["lu_le"])
        self._base.commit()
        if cache_a_jour:
            musique.suivre_note_en_memoire(self, chemin)
        self._rafraichir_media(chemin)
        # La position est notée toutes les cinq secondes pendant une lecture : relire tout l'accueil à chaque fois
        # figeait l'image 0,6 s à 90 000 titres (audit de rapidité 0.65, B1). La carte affichée vient d'être
        # rafraîchie ; l'accueil n'est relu que si ses rangées changent : titre vu, titre qui entre dans
        # « Reprendre » ou en sort, ou titre qui n'y est pas déjà en tête (l'ordre suit la dernière lecture).
        # Un titre déjà vu n'entre pas dans « Reprendre » et n'y serait jamais « en tête » : pour lui, seul le début
        # d'une lecture compte (l'épisode ou le film proposé ensuite en dépend).
        commence = not vu and position > SEUIL_REPRISE_S
        commencait = avant is not None and avant["position"] > SEUIL_REPRISE_S
        reprise = self.modele_reprendre.chemins()
        deja_en_tete = bool(reprise) and reprise[0] == chemin
        deja_vu = avant is not None and bool(avant["vu"])
        vient_de_finir = vu and (nouvelle_lecture or not deja_vu)
        ordre_change = commence and (time.time() - avant["lu_le"] > PAUSE_ENTRE_LECTURES_S if deja_vu else not deja_en_tete)
        if vient_de_finir or commence != commencait or ordre_change:
            accueil.charger_accueil(self)

    # --- Marquer comme vu, remettre à voir (voir vus.py) ---

    def _titres_de(self, cible: str) -> list[str]:
        """Les titres que désigne une carte : les épisodes d'une série ou d'une saison, les films d'une saga, ou le titre lui-même."""
        if cible.startswith(PREFIXE_SAISON):
            numero, serie = cible[len(PREFIXE_SAISON):].split(":", 1)
            return [e["chemin"] for e in self._base.execute(
                "SELECT chemin FROM presents WHERE serie = ? COLLATE NOCASE AND saison = ?", (serie, int(numero)))]
        if cible.startswith(PREFIXE_SERIE):
            return [e["chemin"] for e in self._base.execute(
                "SELECT chemin FROM presents WHERE serie = ? COLLATE NOCASE", (cible[len(PREFIXE_SERIE):],))]
        if cible.startswith(sagas.PREFIXE):
            return [film["chemin"] for film in versions.films_de_saga(self, int(cible[len(sagas.PREFIXE):]))]
        present = self._base.execute("SELECT 1 FROM presents WHERE chemin = ? AND genre = 'video'", (cible,)).fetchone()
        return [cible] if present else []

    @Slot(str, result="QVariantMap")
    def etatVu(self, cible: str) -> dict:
        """{nombre, vus} des titres que désigne une carte : de quoi choisir entre « Marquer comme vu » et « Remettre à voir »."""
        titres = self._titres_de(cible)
        combien = sum(self._base.execute("SELECT vu FROM medias WHERE chemin = ?", (chemin,)).fetchone()["vu"] for chemin in titres)
        return {"nombre": len(titres), "vus": combien}

    @Slot(str, bool)
    def marquerVu(self, cible: str, vu: bool) -> None:
        """Marque un titre, une série ou une saga comme vu, ou le remet à voir. Annulable (voir annulerMarquage)."""
        titres = self._titres_de(cible)
        # Seuls ceux qui changent : remettre à voir un titre jamais ouvert, ou marquer un titre déjà vu, effacerait sa date pour rien.
        titres = [chemin for chemin in titres if bool(self._base.execute("SELECT vu FROM medias WHERE chemin = ?", (chemin,)).fetchone()["vu"]) != vu]
        if not titres:
            return
        self._avant_rangement = None
        self._avant_marquage = vus.marquer(self._base, vus.versions_comprises(self._base, titres), vu)
        self._base.commit()
        if len(titres) == 1:
            titre = self.infos(titres[0]).get("titre", "")
            self._dit_du_marquage = (tr("bibliotheque", "« {} » est marqué comme vu") if vu else tr("bibliotheque", "« {} » est à voir")).format(titre)
        else:
            # Le mot suit ce que l'on a marqué : « 4 films », « 12 épisodes ».
            nombre = len(titres)
            if cible.startswith((PREFIXE_SERIE, PREFIXE_SAISON)):
                self._dit_du_marquage = (tr("bibliotheque", "%n épisode(s) marqué(s) comme vu(s)", "", nombre) if vu
                                         else tr("bibliotheque", "%n épisode(s) à voir", "", nombre))
            else:
                self._dit_du_marquage = (tr("bibliotheque", "%n film(s) marqué(s) comme vu(s)", "", nombre) if vu
                                         else tr("bibliotheque", "%n film(s) à voir", "", nombre))
        self._montrer_marquage()

    @Slot(result=str)
    def marquageDit(self) -> str:
        """Ce que le dernier marquage a fait, en une phrase ; "" quand il n'est plus annulable."""
        return self._dit_du_marquage

    @Slot()
    def annulerMarquage(self) -> None:
        """Rend aux titres du dernier marquage l'état qu'ils avaient, point de reprise compris ; ou défait la dernière correction."""
        if self._avant_rangement:
            rangement.annuler(self)
            return
        if not self._avant_marquage:
            return
        vus.retablir(self._base, self._avant_marquage)
        self._base.commit()
        self._montrer_marquage()
        self.oublierMarquage()

    @Slot()
    def oublierMarquage(self) -> None:
        """Le délai d'annulation est passé, ou l'état a changé de mains (profil, sauvegarde)."""
        self._avant_marquage, self._avant_rangement, self._dit_du_marquage = [], None, ""
        self.marquageChanged.emit()

    def _montrer_marquage(self) -> None:
        # Les cartes d'un seul film se rafraîchissent sur place : recharger la grille y ferait perdre le focus.
        # Au-delà, ou quand la grille dépend de l'état (filtre « pas vus », carte de saga), elle est relue.
        touches = {ligne[0] for ligne in self._avant_marquage}
        affiches = [chemin for chemin in self.modele_rayon.chemins() if chemin in touches]
        if len(touches) <= MARQUES_SUR_PLACE_MAX and affiches and not self._filtres["non_vus"]:
            for chemin in affiches:
                self._rafraichir_media(chemin)
            accueil.charger_accueil(self)
        else:
            self._recharger()
        self._charger_playlists()      # une playlist par règles peut dépendre de « vu »
        self.marquageChanged.emit()

    @Slot(str, result="QVariant")
    def frisePerso(self, filtre: str) -> dict:
        """Le rayon Vidéos perso en frise : années, mois, moments d'un même jour, et le moment de « Ce jour-là ».

        filtre : "" pour tout, etiquettes.SANS_ETIQUETTE, ou le nom d'une étiquette.
        """
        videos = self._base.execute(
            "SELECT chemin, titre, tournage, duree, vignette FROM presents WHERE rayon = ? AND genre = 'video'", (RAYON_PERSO,)).fetchall()
        posees = etiquettes.par_chemin(self._base)
        # Même forme d'adresse que pour les cartes : l'interface charge l'image telle quelle.
        adresse = lambda vignette: QUrl.fromLocalFile(vignette).toString() if vignette else ""  # noqa: E731
        gardees = etiquettes.garder([dict(v) for v in videos], posees, filtre)
        return composer_frise([{**v, "vignette": adresse(v["vignette"]), "etiquettes": posees.get(v["chemin"], [])} for v in gardees], self.aujourdhui())

    # --- Étiquettes libres (voir etiquettes.py) ---

    @Slot(result="QVariantList")
    def etiquettesPerso(self) -> list[dict]:
        """Les étiquettes en usage dans les vidéos perso, pour les filtres de la frise."""
        return etiquettes.connues(self._base, RAYON_PERSO)

    @Slot(result=str)
    def filtreSansEtiquette(self) -> str:
        return etiquettes.SANS_ETIQUETTE

    @Slot("QVariantList", result="QVariantList")
    def etiquettesDe(self, chemins: list) -> list[dict]:
        """Pour le volet d'étiquetage : chaque étiquette connue, portée par toutes ces vidéos, une partie ou aucune."""
        return etiquettes.pour_selection(self._base, [str(c) for c in chemins])

    @Slot("QVariantList", str, bool)
    def etiqueter(self, chemins: list, nom: str, poser: bool) -> None:
        (etiquettes.poser if poser else etiquettes.retirer)(self._base, [str(c) for c in chemins], nom, time.time())
        self.etiquettesChanged.emit()

    @Slot(str, result="QVariantMap")
    def titresLies(self, chemin: str) -> dict:
        """Sous la page d'un film : ses voisins. Rend {"titre": ..., "cartes": [...]}, ou des cartes vides s'il n'y en a pas.

        D'abord les autres films du même réalisateur ; à défaut, ceux du même dossier, s'il n'en range pas trop
        (un dossier fourre-tout ne dit rien du film).
        """
        film = self._base.execute(f"SELECT realisateur FROM presents WHERE chemin = ? AND {A_FICHES_DE_FILM}", (chemin,)).fetchone()
        if film is None:
            return {"titre": "", "cartes": []}

        def autres(condition: str, *valeurs: str) -> list[dict]:
            return [dict(a) for a in self._base.execute(
                f"SELECT chemin, titre, annee, vignette, realisateur FROM presents WHERE {condition} AND chemin != ? "
                "ORDER BY annee, titre COLLATE NOCASE", (*valeurs, chemin))]

        # NULL tant que la fiche n'a pas été demandée (voir schema.py) : c'est le cas de tous les films sans fiches en ligne.
        realisateurs = set((film["realisateur"] or "").split(SEPARATEUR_NOMS)) - {""}
        if realisateurs:
            # Les rayons nommés un à un font prendre leur index : un « NOT IN » relisait toute la musique à chaque fiche ouverte.
            des_films = f"rayon IN (SELECT DISTINCT rayon FROM medias WHERE {A_FICHES_DE_FILM})"
            # « Jean R. » se trouve aussi dans « Jean R. Martin » : les noms entiers sont comparés ensuite.
            proches = autres(f"{des_films} AND (" + " OR ".join(["instr(realisateur, ?) > 0"] * len(realisateurs)) + ")", *realisateurs)
            du_meme = [a for a in proches if realisateurs & set(a["realisateur"].split(SEPARATEUR_NOMS))]
            if du_meme:
                return {"titre": tr("bibliotheque", "Du même réalisateur"), "cartes": du_meme[:LIES_MAX]}
        # Le dossier avec sa barre, telle qu'elle est écrite en base ; un film posé plus bas dans un sous-dossier n'est pas un voisin.
        dossier = chemin[:max(chemin.rfind("/"), chemin.rfind("\\")) + 1]
        dedans, bornes = f"{A_FICHES_DE_FILM} AND chemin >= ? AND chemin < ?", (dossier, dossier + FIN_DE_PREFIXE)

        def direct(voisin: str) -> bool:
            return "/" not in (reste := voisin[len(dossier):]) and "\\" not in reste

        # Un dossier de trois mille films s'écarte sans les lire tous.
        directs = (c for (c,) in self._base.execute(f"SELECT chemin FROM presents WHERE {dedans}", bornes) if c != chemin and direct(c))
        if len(list(islice(directs, DOSSIER_PARLANT_MAX + 1))) > DOSSIER_PARLANT_MAX:
            return {"titre": "", "cartes": []}
        voisins = [a for a in autres(dedans, *bornes) if direct(a["chemin"])]
        if 0 < len(voisins) <= DOSSIER_PARLANT_MAX:
            return {"titre": tr("bibliotheque", "Dans le même dossier"), "cartes": voisins[:LIES_MAX]}
        return {"titre": "", "cartes": []}

    @Slot(str, result="QVariantMap")
    def infos(self, chemin: str) -> dict:
        """Ce que l'interface doit savoir d'un média pour le lire : titre, genre, point de reprise."""
        e = self._base.execute("SELECT * FROM lisibles WHERE chemin = ?", (chemin,)).fetchone()
        if e is None:
            return {}
        reprise = e["position"] if e["position"] > SEUIL_REPRISE_S else 0.0
        return {"chemin": chemin, "titre": e["titre"], "sousTitre": e["sous_titre"], "genre": e["genre"], "rayon": e["rayon"], "reprise": reprise,
                "vu": bool(e["vu"]), "repere": series.repere(e["saison"], e["episode"]) if e["serie"] else "",
                "serie": e["serie"], "saison": e["saison"], "episode": e["episode"], "duree": e["duree"], "annee": e["annee"],
                "artiste": e["artiste"] or "", "album": e["album"] or "",
                "vignette": QUrl.fromLocalFile(e["vignette"]).toString() if e["vignette"] else ""}

    # --- Générique : ce que dit l'épisode, puis le repère de sa saison ---
    #
    # Pour un épisode, dans l'ordre (l'ordre est appliqué par Principal.qml) : ce qui est noté pour lui
    # (marqué à la main sur cet épisode, ou trouvé par le son), puis les chapitres de son fichier, puis
    # le repère de la saison, qui est le dernier marquage fait à la main sur un de ses épisodes.

    def _saison_de(self, chemin: str) -> tuple[str, int] | None:
        e = self._base.execute("SELECT serie, saison FROM medias WHERE chemin = ?", (chemin,)).fetchone()
        return (e["serie"], e["saison"]) if e is not None and e["serie"] else None

    @Slot(str, result="QVariantMap")
    def generique(self, chemin: str) -> dict:
        """Le repère du générique pour la saison de cet épisode : {debut, fin} en secondes, vide s'il n'y en a pas."""
        saison = self._saison_de(chemin)
        if saison is None:
            return {}
        e = self._base.execute("SELECT debut, fin FROM generiques WHERE serie = ? AND saison = ?", saison).fetchone()
        return {"debut": e["debut"], "fin": e["fin"]} if e is not None else {}

    @Slot(str, result="QVariantMap")
    def generiqueEpisode(self, chemin: str) -> dict:
        """Le générique noté pour cet épisode précis : {debut, fin, origine}, vide s'il n'y en a pas."""
        e = self._base.execute("SELECT debut, fin, origine FROM ecoutes WHERE chemin = ? AND origine IN (?, ?)",
                               (chemin, GENERIQUE_SON, GENERIQUE_MANUEL)).fetchone()
        return {"debut": e["debut"], "fin": e["fin"], "origine": e["origine"]} if e is not None else {}

    def _noter_generique_episode(self, chemin: str, debut: float, fin: float, origine: str) -> None:
        # L'empreinte déjà relevée reste : elle sert encore à comparer les autres épisodes de la saison.
        self._base.execute(
            "INSERT INTO ecoutes (chemin, debut, fin, origine) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(chemin) DO UPDATE SET debut = excluded.debut, fin = excluded.fin, origine = excluded.origine", (chemin, debut, fin, origine))

    @Slot(str, float, float, result=bool)
    def marquerGenerique(self, chemin: str, debut: float, fin: float) -> bool:
        """Retient le générique marqué à la main : pour cet épisode, et comme repère du reste de la saison.

        Faux si ce n'est pas un épisode ou si la durée est invraisemblable.
        """
        saison = self._saison_de(chemin)
        if saison is None or not generiques.DUREE_MIN_S <= fin - debut <= generiques.DUREE_MAX_S:
            return False
        self._base.execute("INSERT OR REPLACE INTO generiques (serie, saison, debut, fin) VALUES (?, ?, ?, ?)", (*saison, debut, fin))
        self._noter_generique_episode(chemin, debut, fin, GENERIQUE_MANUEL)
        self._base.commit()
        return True

    @Slot(str)
    def oublierGenerique(self, chemin: str) -> None:
        """Oublie le générique de cet épisode. Trouvé par le son : il ne sera plus proposé pour lui. Marqué à la main, ou sans rien de noté pour l'épisode : le repère de la saison part aussi."""
        saison = self._saison_de(chemin)
        if saison is None:
            return
        note = self.generiqueEpisode(chemin)
        if note:
            self._noter_generique_episode(chemin, 0.0, 0.0, GENERIQUE_REFUS)
        if note.get("origine") != GENERIQUE_SON:
            self._base.execute("DELETE FROM generiques WHERE serie = ? AND saison = ?", saison)
        self._base.commit()

    # --- Écoute des saisons en tâche de fond (voir ecoute_fond.py) ---

    def _lancer_ecoute(self) -> None:
        """Lance l'écoute des saisons dont un épisode n'a pas encore d'empreinte. Une seule écoute à la fois."""
        if not self.ecoute_active or self._ecoute_en_cours or self._ferme:
            return
        saisons: dict[tuple[str, int], list[tuple[str, bytes | None]]] = {}
        for ligne in self._base.execute(
            "SELECT m.chemin, m.serie, m.saison, e.empreinte FROM presents m LEFT JOIN ecoutes e ON e.chemin = m.chemin "
            "WHERE m.serie != '' AND m.genre = 'video' ORDER BY m.saison, m.episode, m.chemin"):
            # Pas de ligne ou empreinte vide : l'épisode n'a pas encore été écouté.
            saisons.setdefault((ligne["serie"].lower(), ligne["saison"]), []).append((ligne["chemin"], ligne["empreinte"] or None))
        # Un épisode seul n'a personne à qui être comparé ; une saison déjà écoutée en entier n'apprend rien de neuf.
        a_ecouter = [episodes for episodes in saisons.values() if len(episodes) >= 2 and any(empreinte is None for _chemin, empreinte in episodes)]
        if not a_ecouter:
            return
        self._ecoute_en_cours = True
        self.ecouteChanged.emit()
        threading.Thread(target=self._ecouter, args=(a_ecouter,), daemon=True).start()

    def _ecouter(self, saisons: list[list[tuple[str, bytes | None]]]) -> None:
        """Fil de fond : écoute ces saisons (voir ecoute_fond.py) et rend les résultats par signal."""
        try:
            ecoute_fond.ecouter(
                saisons, doit_arreter=lambda: self._ferme or not self.ecoute_active,
                sur_episode=self._episode_ecoute.emit, sur_saison=lambda resultats: self._saison_ecoutee.emit([], resultats),
            )
        finally:
            self._ecoute_finie.emit()

    @Slot(str, bytes)
    def _noter_empreinte(self, chemin: str, empreinte: bytes) -> None:
        if self._ferme:
            return
        self._base.execute("INSERT INTO ecoutes (chemin, empreinte) VALUES (?, ?) ON CONFLICT(chemin) DO UPDATE SET empreinte = excluded.empreinte", (chemin, empreinte))
        self._valider_bientot()
        self.ecouteChanged.emit()

    @Slot(list, list)
    def _noter_ecoute(self, nouvelles: list, resultats: list) -> None:
        if self._ferme:
            return
        for chemin, empreinte in nouvelles:
            self._base.execute("INSERT INTO ecoutes (chemin, empreinte) VALUES (?, ?) ON CONFLICT(chemin) DO UPDATE SET empreinte = excluded.empreinte", (chemin, empreinte))
        for chemin, debut, fin in resultats:
            # Ce que l'utilisateur a marqué ou refusé sur un épisode n'est jamais remplacé par l'écoute.
            self._base.execute("UPDATE ecoutes SET debut = ?, fin = ?, origine = ? WHERE chemin = ? AND origine IN ('', ?)",
                               (debut, fin, GENERIQUE_SON if fin > debut else "", chemin, GENERIQUE_SON))
        self._base.commit()
        self.ecouteChanged.emit()

    @Slot(str)
    def _abandonner_sonde(self, _chemin: str) -> None:
        """Rien n'est noté dans la base : le fichier reste à sonder, et repassera au prochain lancement."""
        self._sonde_occupee = False
        self.activiteChanged.emit()

    @Slot()
    def _apres_ecoute(self) -> None:
        self._ecoute_en_cours = False
        self.ecouteChanged.emit()

    @Slot(result=str)
    def activite(self) -> str:
        """Ce que Mire fait en fond, en une ligne ("" si elle ne fait rien). Le premier travail en cours l'emporte."""
        if self._parcours_en_cours:
            return tr("bibliotheque", "Lecture des dossiers")
        a_sonder = self._file_sondes.qsize() + (1 if self._sonde_occupee else 0)
        if a_sonder:
            return tr("bibliotheque", "Images et durées : encore %n fichier(s)", "", a_sonder)
        if self._ecoute_en_cours:
            reste = self.episodesAEcouter()
            return (tr("bibliotheque", "Écoute des génériques : encore %n épisode(s)", "", reste) if reste
                    else tr("bibliotheque", "Recherche des génériques"))
        return ""

    @Slot(result=bool)
    def ecouteEnCours(self) -> bool:
        """Vrai tant que le fil d'écoute travaille (pour la page Réglages)."""
        return self._ecoute_en_cours

    @Slot(result=int)
    def episodesDeSaisons(self) -> int:
        """Nombre d'épisodes que l'écoute peut traiter : ceux des saisons d'au moins deux épisodes (pour la page Réglages)."""
        return self._base.execute(f"SELECT COALESCE(SUM(episodes), 0) FROM ({SAISONS_ECOUTABLES})").fetchone()[0]

    @Slot(result=int)
    def episodesAEcouter(self) -> int:
        """Nombre d'épisodes dont le son n'a pas encore été écouté (pour la page Réglages).

        Un épisode seul dans sa saison n'est pas compté : il n'a personne à qui être comparé
        et ne sera jamais écouté (voir _lancer_ecoute), le compteur ne retomberait donc jamais à zéro.
        """
        return self._base.execute(f"SELECT COALESCE(SUM(sans_empreinte), 0) FROM ({SAISONS_ECOUTABLES})").fetchone()[0]

    # --- Ce que l'interface affiche ---

    @Slot(str)
    def montrerRayon(self, rayon: str) -> None:
        self._changer_de_rayon(rayon)
        self._rayon_affiche, self._recherche, self._serie_ouverte, self._saga_ouverte, self._album_ouvert = rayon, "", "", 0, ""
        self._recharger_grille()

    def _changer_de_rayon(self, rayon: str) -> None:
        """Un filtre ou un onglet ne suit pas d'un rayon à l'autre : il y surprendrait."""
        if rayon != self._rayon_affiche:
            self._filtres, self._onglet = dict(SANS_FILTRE), ""

    # --- Onglets du rayon affiché (voir familles.py) et rangement à la main (voir rangement.py) ---

    ongletsChanged = Signal()

    @Slot(result="QVariantList")
    def onglets(self) -> list[dict]:
        """Les onglets du rayon affiché : [{ cle, nom, nombre }] ; vide quand il n'en a pas."""
        return self._onglets

    @Slot(result=str)
    def onglet(self) -> str:
        return self._onglet

    @Slot(str)
    def montrerOnglet(self, cle: str) -> None:
        """Passe à cette famille. Les filtres s'effacent : ils ne proposent que ce que la famille contient."""
        change = cle != self._onglet
        if change:
            self._onglet, self._filtres = cle, dict(SANS_FILTRE)
        self._recharger_grille()
        if change:
            self.ongletsChanged.emit()      # _relire_onglets n'annonce que ce que la relecture a changé elle-même

    def _relire_onglets(self) -> None:
        """Recompte les familles du rayon affiché. L'onglet ouvert reste, sauf s'il vient de se vider : le premier le remplace."""
        rayon = self._rayon_affiche
        avant = self._onglet, self._onglets
        a_ranger = rangement.compter_a_ranger(self, rayon)
        self._onglets = familles.onglets(rayon, familles.compter(self._base, rayon), a_ranger, 0 if a_ranger else self._sans_place_visibles())
        if self._onglet not in [o["cle"] for o in self._onglets]:
            if self._onglet:
                self._filtres = dict(SANS_FILTRE)       # ceux de l'onglet qui vient de se vider
            self._onglet = self._onglets[0]["cle"] if self._onglets else ""
        if (self._onglet, self._onglets) != avant:
            self.ongletsChanged.emit()

    def _sans_place_visibles(self) -> int:
        """Vidéos sans série à laisser dans la grille du rayon Séries : pour un profil enfant, qui n'a pas la page « À ranger »."""
        if self._rayon_affiche != RAYON_SERIES or profils.rayons_permis(self._base) is None:
            return 0
        return self._base.execute(f"SELECT COUNT(*) FROM presents WHERE {rangement.SANS_PLACE}").fetchone()[0]

    @Slot(result="QVariantList")
    def aRanger(self) -> list[dict]:
        return rangement.a_ranger(self)

    @Slot(str, result="QVariantMap")
    def rangementDe(self, cible: str) -> dict:
        """Ce que montre le panneau « Corriger » ; vide pour ce qui ne se range pas (musique, vidéo perso, saga)."""
        return rangement.decrire(self, cible)

    @Slot("QVariantList", result="QVariantMap")
    def rangementDuGroupe(self, chemins: list) -> dict:
        return rangement.decrire_groupe(self, list(chemins))

    @Slot(str, bool, result="QVariantList")
    def ciblesDeRangement(self, texte: str, series_seulement: bool) -> list[dict]:
        return rangement.cibles(self, texte, series_seulement)

    @Slot(str, "QVariantMap", result=str)
    def corriger(self, cible: str, demande: dict) -> str:
        """Applique une correction (voir rangement.corriger) et rend la cible à montrer ensuite. Annulable par annulerMarquage."""
        # Un profil enfant ne range pas : ses vues restreintes fausseraient le compte de ce qui est touché.
        return rangement.corriger(self, cible, demande) if profils.rayons_permis(self._base) is None else ""

    # --- Filtres du rayon affiché : genre, décennie, pas encore vus ---

    @Slot(str, result="QVariantMap")
    def filtresPossibles(self, rayon: str) -> dict:
        """Les genres et les décennies qu'on trouve vraiment dans ce rayon : on ne propose pas un filtre vide.

        « genres » : les valeurs de la base, que filtrer attend ; « genresDits » : leurs noms à l'écran, dans le même ordre.
        """
        famille_ouverte, valeurs = familles.condition(rayon, self._onglet) if rayon == self._rayon_affiche else ("", [])
        lignes = self._base.execute(f"SELECT genres, annee FROM presents WHERE rayon = ? AND genre != '{GENRE_RADIO}'{famille_ouverte}", (rayon, *valeurs)).fetchall()
        trouves = sorted({g for l in lignes for g in l["genres"].split(SEPARATEUR_NOMS) if g}, key=lambda g: genres.nom_affiche(g).casefold())
        decennies = sorted({l["annee"] // ANNEES_PAR_DECENNIE * ANNEES_PAR_DECENNIE for l in lignes if l["annee"]}, reverse=True)
        return {"genres": trouves, "genresDits": [genres.nom_affiche(g) for g in trouves], "decennies": decennies}

    @Slot(str, int, bool)
    def filtrer(self, genre: str, decennie: int, non_vus: bool) -> None:
        """Ne garde dans le rayon affiché que ce genre, cette décennie, les titres pas encore vus ("" et 0 : tout)."""
        self._filtres = {"genre": genre, "decennie": decennie, "non_vus": non_vus}
        self._recharger_grille()

    def _conditions_filtres(self) -> tuple[str, list]:
        """Le bout de WHERE des filtres en cours (commence par « AND », ou vide) et ses valeurs."""
        conditions, valeurs = "", []
        if self._filtres["genre"]:
            conditions += f" AND {FILTRE_GENRE}"
            valeurs.append(f"%{SEPARATEUR_NOMS}{self._filtres['genre']}{SEPARATEUR_NOMS}%")
        if self._filtres["decennie"]:
            conditions += " AND annee BETWEEN ? AND ?"
            valeurs += [self._filtres["decennie"], self._filtres["decennie"] + ANNEES_PAR_DECENNIE - 1]
        if self._filtres["non_vus"]:
            conditions += " AND vu = 0"
        return conditions, valeurs

    # --- Profils de la famille (voir profils.py) ---

    profilsChanged = Signal()

    @Slot(result="QVariantList")
    def profils(self) -> list[dict]:
        return famille.liste_profils(self)

    @Slot(result="QVariantMap")
    def profilActif(self) -> dict:
        return famille.profil_actif(self)

    @Slot(str, result=str)
    def creerProfil(self, nom: str) -> str:
        return famille.creer_profil(self, nom)

    @Slot(int, str, bool, "QVariantList", result=str)
    def reglerProfil(self, identifiant: int, nom: str, enfant: bool, rayons: list) -> str:
        return famille.regler_profil(self, identifiant, nom, enfant, rayons)

    @Slot(int, result=str)
    def retirerProfil(self, identifiant: int) -> str:
        return famille.retirer_profil(self, identifiant)

    @Slot(int, "QVariantMap", result="QVariantMap")
    def choisirProfil(self, identifiant: int, seance_en_cours: dict) -> dict:
        return famille.choisir_profil(self, identifiant, seance_en_cours)

    @Slot(result=bool)
    def aUnCodeParental(self) -> bool:
        return famille.a_un_code(self)

    @Slot(str, result=bool)
    def codeParentalJuste(self, code: str) -> bool:
        return famille.code_juste(self, code)

    @Slot(result=int)
    def attenteCodeParental(self) -> int:
        return famille.attente_code(self)

    @Slot(str, result=bool)
    def permis(self, chemin: str) -> bool:
        return famille.permis(self, chemin)

    @Slot(str, result=str)
    def poserCodeParental(self, code: str) -> str:
        return famille.poser_code(self, code)

    # --- Catégories personnelles et ordre de la colonne de gauche (voir categories.py) ---

    categoriesChanged = Signal()

    @Slot(result="QVariantList")
    def categories(self) -> list[dict]:
        return famille.liste_categories(self)

    @Slot(result="QVariantList")
    def ordreRail(self) -> list[str]:
        return famille.ordre_rail(self)

    @Slot("QVariantList")
    def rangerRail(self, cles: list) -> None:
        famille.ranger_rail(self, cles)

    @Slot(str, result=str)
    def creerCategorie(self, nom: str) -> str:
        return famille.creer_categorie(self, nom)

    @Slot(str, str, result=str)
    def renommerCategorie(self, ancien: str, nouveau: str) -> str:
        return famille.renommer_categorie(self, ancien, nouveau)

    @Slot(str)
    def retirerCategorie(self, nom: str) -> None:
        famille.retirer_categorie(self, nom)

    @Slot(str)
    def montrerSerie(self, serie: str) -> None:
        """Ouvre une série : ses épisodes, dans l'ordre des saisons."""
        self._changer_de_rayon(RAYON_SERIES)
        self._rayon_affiche, self._recherche, self._serie_ouverte, self._saga_ouverte, self._album_ouvert = RAYON_SERIES, "", serie, 0, ""
        self._recharger_grille()

    def _image_de_serie(self, serie: str) -> str:
        """L'image d'une série : l'affiche posée dans son dossier, sinon la jaquette en ligne, sinon l'image d'un épisode."""
        image = self._base.execute(
            "SELECT vignette, affiche, affiche_serie FROM presents WHERE serie = ? AND (vignette != '' OR affiche_serie != '') "
            "ORDER BY affiche DESC, saison, episode LIMIT 1", (serie,)
        ).fetchone()
        if image is None:
            return ""
        return image["vignette"] if image["affiche"] or not image["affiche_serie"] else image["affiche_serie"]

    @Slot(str, result="QVariantMap")
    def ficheSerie(self, serie: str) -> dict:
        """Ce que l'en-tête d'une série affiche au-dessus de ses épisodes."""
        e = self._base.execute(
            "SELECT COUNT(*) AS episodes, COUNT(DISTINCT saison) AS saisons, MAX(resume) AS resume, MAX(genres) AS genres, "
            "MAX(fiche_etat) AS etat FROM presents WHERE rayon = ? AND serie = ?", (RAYON_SERIES, serie)
        ).fetchone()
        image = self._image_de_serie(serie)
        # Tous les épisodes portent la même fiche ; un épisode ajouté depuis attend encore la sienne, d'où le MAX.
        return {"episodes": e["episodes"], "saisons": e["saisons"], "resume": e["resume"] or "", "genres": genres.liste_affichee(e["genres"] or ""),
                "vignette": QUrl.fromLocalFile(image).toString() if image else "", "ficheEtat": e["etat"] or FICHE_A_CHERCHER}

    @Slot(str, result="QVariantMap")
    def pageSerie(self, serie: str) -> dict:
        """Les saisons d'une série, ses épisodes et celui qui est à voir (voir series.py)."""
        lignes = self._base.execute(
            "SELECT chemin, titre, saison, episode, duree, position, vu, lu_le, vignette FROM presents WHERE serie = ? COLLATE NOCASE",
            (serie,)).fetchall()
        trouve = series.a_voir(lignes)
        if trouve is None:
            return {}
        suivant, geste = trouve

        def decrit(e: sqlite3.Row) -> dict:
            return {"chemin": e["chemin"], "titre": e["titre"], "saison": e["saison"], "numero": e["episode"], "duree": e["duree"],
                    "vu": bool(e["vu"]), "avance": e["position"] / e["duree"] if series.est_commence(e) and e["duree"] > 0 else 0.0,
                    "repere": series.repere(e["saison"], e["episode"]),
                    "vignette": QUrl.fromLocalFile(e["vignette"]).toString() if e["vignette"] else ""}

        return {"saisons": series.saisons(lignes), "episodes": [decrit(e) for e in series.dans_l_ordre(lignes)],
                "suivant": {**decrit(suivant), "geste": geste, "libelleDuGeste": series.libelle_du_geste(geste)}}

    def _series(self) -> list[dict]:
        """Une carte par série, avec son image (voir _image_de_serie).

        Des filtres du rayon, une série suit le genre, la décennie (celle de sa première diffusion, donnée par sa
        fiche en ligne et répétée sur ses épisodes) et « pas encore vus » (il lui reste un épisode à voir).
        """
        cartes = []
        genre, valeurs = "", []
        if self._filtres["genre"]:
            genre, valeurs = f" AND {FILTRE_GENRE}", [f"%{SEPARATEUR_NOMS}{self._filtres['genre']}{SEPARATEUR_NOMS}%"]
        if self._filtres["decennie"]:
            genre += " AND annee BETWEEN ? AND ?"
            valeurs += [self._filtres["decennie"], self._filtres["decennie"] + ANNEES_PAR_DECENNIE - 1]
        gardees = ["SUM(vu) < COUNT(*)"] if self._filtres["non_vus"] else []
        if self._onglet in familles.NOMMEES or self._onglet == familles.COURANTE:
            gardees.append(f"{familles.FAMILLE_D_UNE_SERIE} = ?")
            valeurs.append(self._onglet)
        condition_du_groupe = f" HAVING {' AND '.join(gardees)}" if gardees else ""
        for s in self._base.execute(
            "SELECT serie, COUNT(*) AS episodes, COUNT(DISTINCT saison) AS saisons, SUM(vu) AS vus, MAX(ajoute) AS ajoute, MIN(NULLIF(annee, 0)) AS annee FROM presents "
            f"WHERE rayon = ? AND serie != ''{genre} GROUP BY serie COLLATE NOCASE{condition_du_groupe} ORDER BY serie COLLATE NOCASE", (RAYON_SERIES, *valeurs)
        ).fetchall():
            saisons = series.nombre_de_saisons(s["saisons"])
            cartes.append({"chemin": PREFIXE_SERIE + s["serie"], "titre": s["serie"],
                           "sous_titre": f"{saisons} · {series.nombre_d_episodes(s['episodes'])}",
                           "sous_titre_court": f"{saisons} · {series.nombre_d_episodes_court(s['episodes'])}",
                           "rayon": RAYON_SERIES, "genre": "serie", "duree": 0.0, "position": 0.0,
                           "vu": s["vus"] == s["episodes"], "vignette": self._image_de_serie(s["serie"]),
                           "ajoute": s["ajoute"] or 0, "annee": s["annee"] or 0})
        return cartes

    def decrire_chemins(self, chemins: list[str]) -> list[dict]:
        """Ces titres, dans l'ordre donné, tels que le téléphone les montre ; un fichier disparu est passé."""
        connus = {}
        for chemin in chemins:
            ligne = self._base.execute("SELECT chemin, titre, sous_titre, rayon, duree FROM presents WHERE chemin = ?", (chemin,)).fetchone()
            if ligne:
                connus[chemin] = dict(ligne)
        return [connus[chemin] for chemin in chemins if chemin in connus]

    def trouver(self, texte: str, limite: int) -> list[dict]:
        """Les titres qui portent ce texte, pour la recherche tapée au téléphone : chemin, titre, sous-titre, rayon, durée."""
        if not recherche.assez_long(texte):
            return []
        lignes = self._base.execute(
            f"SELECT chemin, titre, sous_titre, rayon, duree FROM presents WHERE {PORTE_LE_TEXTE} "
            "ORDER BY titre COLLATE NOCASE LIMIT ?3", (*recherche.parametres(texte), limite))
        return [dict(ligne) for ligne in lignes]

    @Slot(str)
    def chercher(self, texte: str) -> None:
        # Moins de deux lettres : la page Recherche s'ouvre vide, comme avant toute saisie (voir recherche.LETTRES_MIN).
        texte = texte.strip() if recherche.assez_long(texte) else ""
        self._rayon_affiche, self._recherche, self._saga_ouverte, self._album_ouvert = "", texte, 0, ""
        self._recharger_grille()

    def _recharger(self) -> None:
        """La grille affichée et l'accueil, après un changement des données (parcours, fiche, version, profil)."""
        self._recharger_grille()
        accueil.charger_accueil(self)

    def _recharger_grille(self) -> None:
        """La grille affichée seule : changer de page ne change rien à l'accueil, inutile de le relire
        (jusqu'à 0,6 s à 90 000 titres, audit de rapidité 0.65, I1)."""
        colonnes = ", ".join(COLONNES)
        self._lettres = []      # posées par _ranger, seulement pour la grille d'un rayon triée par titre
        self._rangees = []
        if not self._recherche and not self._serie_ouverte and not self._saga_ouverte:
            self._relire_onglets()
        if self._recherche:
            trouves = self._base.execute(
                f"SELECT {colonnes}, saga_id, artiste, album FROM presents WHERE {PORTE_LE_TEXTE}",
                recherche.parametres(self._recherche),
            ).fetchall()
            # Une rangée par rayon (recherche.py) ; la grille, cachée pendant une recherche, garde les mêmes cartes dans
            # le même ordre : « lire à partir d'ici » enchaîne alors sur les titres qu'on voit à la suite.
            self._rangees = recherche.par_rayon(self, trouves, self._recherche)
            lignes = [carte for rangee in self._rangees for carte in rangee["cartes"]]
        elif self._saga_ouverte:
            lignes = self._cartes_de_saga()
        elif self._rayon_affiche == RAYON_SERIES and self._serie_ouverte:
            lignes = self._base.execute(
                f"SELECT {colonnes} FROM presents WHERE serie = ? COLLATE NOCASE ORDER BY saison, episode", (self._serie_ouverte,)
            ).fetchall()
        elif self._onglet == familles.A_RANGER:
            lignes = []         # une page à part, pas une grille (PageARanger.qml)
        elif self._rayon_affiche == RAYON_SERIES:
            lignes = self._series()
            if self._onglet in ("", familles.TOUT) and self._sans_place_visibles():
                conditions, valeurs = self._conditions_filtres()
                lignes += self._base.execute(f"SELECT {colonnes}, ajoute, annee FROM presents WHERE {rangement.SANS_PLACE}{conditions}", valeurs).fetchall()
            lignes = self._ranger(lignes)
        elif self._rayon_affiche == RAYON_MUSIQUE:
            lignes = musique.pistes_ou_albums(self)
        else:
            # Les radios ne sont pas dans la grille du rayon Musique : elles ont leur rangée dans la page Chaînes.
            # Les morceaux se rangent par artiste, album et piste : un disque reste d'un seul tenant (ailleurs ces colonnes sont vides).
            conditions, valeurs = self._conditions_filtres()
            de_la_famille, sa_valeur = familles.condition(self._rayon_affiche, self._onglet)
            conditions, valeurs = conditions + de_la_famille, valeurs + sa_valeur
            # Sous un filtre, les stations maison s'effacent : elles ne sont d'aucun genre ni d'aucune année.
            lignes = (musique.stations_maison(self) if self._rayon_affiche == RAYON_MUSIQUE and not conditions else []) + self._base.execute(
                f"SELECT {colonnes}, saga_id, ajoute, annee FROM presents WHERE rayon = ? AND genre != '{GENRE_RADIO}'{conditions}", (self._rayon_affiche, *valeurs)
            ).fetchall()
            if self._rayon_affiche not in RAYONS_SANS_FILM:
                lignes = versions.avec_sagas(self, lignes)
            lignes = self._ranger(lignes)
        self.modele_rayon.charger(lignes)
        self.lettresChanged.emit()

    def _ranger(self, cartes: list) -> list:
        """Les cartes de la grille d'un rayon dans l'ordre choisi pour ce rayon, et les lettres de la réglette."""
        ordre = self.tri_de(self._rayon_affiche)
        cartes = tri.trier(cartes, ordre)
        if ordre == tri.ORDRE_PAR_DEFAUT:
            self._lettres = tri.premiers_rangs(cartes)
        return cartes

    @Slot()
    def retrier(self) -> None:
        """L'ordre du rayon vient de changer dans les réglages : la grille est relue (l'accueil n'en dépend pas)."""
        self._recharger_grille()

    @Slot(result="QVariantList")
    def resultatsParRayon(self) -> list[dict]:
        """Rangées de la recherche en cours : [{rayon, format, detail, cartes}], cartes sous la forme des rôles de la grille."""
        return [{**rangee, "cartes": [ModeleMedias._ligne(carte) for carte in rangee["cartes"]]} for rangee in self._rangees]

    @Slot(result="QVariantList")
    def lettres(self) -> list[dict]:
        """Réglette des lettres : [{lettre, rang}] de la grille affichée, vide hors d'un rayon trié par titre."""
        return self._lettres

    def _a_reprendre(self) -> list:
        """Voir accueil.a_reprendre : gardée ici parce que les essais l'appellent."""
        return accueil.a_reprendre(self)

    @Slot(str, result=str)
    def episodeSuivant(self, chemin: str) -> str:
        """L'épisode qui suit celui-ci dans sa série (saison puis numéro), ou « » : dernier épisode, ou pas un épisode."""
        return accueil.episode_suivant(self, chemin)

    def _recents(self) -> list:
        """Voir accueil.recents : gardée ici parce que les essais l'appellent."""
        return accueil.recents(self)

    def _apercu(self, rayon: str, deja: set[str] = frozenset()) -> list:
        """Voir accueil.apercu : gardée ici parce que les essais l'appellent."""
        return accueil.apercu(self, rayon, deja)

    def _rafraichir_media(self, chemin: str) -> None:
        e = self._base.execute(f"SELECT {', '.join(COLONNES)} FROM lisibles WHERE chemin = ?", (chemin,)).fetchone()
        if e is None:
            return
        carte_rayon = e
        if self._saga_ouverte and not self._recherche:
            # Dans la page d'une saga, la carte porte son numéro d'ordre : on la refait telle quelle.
            carte_rayon = next((carte for carte in self._cartes_de_saga() if carte["chemin"] == chemin), e)
        elif self._recherche:
            carte_rayon = versions.avec_rang_de_saga(self, [e])[0]
        for modele in self._modeles:
            modele.rafraichir(carte_rayon if modele is self.modele_rayon else e)
        # Sur l'accueil, un morceau se montre par son album : la pochette que la sonde vient de trouver va à cette carte.
        if e["genre"] == "audio" and albums.PREFIXE + albums.dossier_de(chemin) in self.modele_recents.chemins():
            carte = accueil.carte_d_album(self, chemin)
            if carte is not None:
                self.modele_recents.rafraichir(carte)

    # --- Playlists ---

    def _charger_playlists(self) -> None:
        playlists.charger_playlists(self)

    # --- Playlists par règles (voir regles.py) ---

    def medias_pour_regles(self) -> tuple[list[dict], dict[str, list[str]]]:
        return playlists.medias_pour_regles(self)

    def chemins_de_playlist(self, identifiant: int, titres: Callable[[], tuple] | None = None) -> list[str]:
        return playlists.chemins_de_playlist(self, identifiant, titres)

    @Slot(str, result=int)
    def creerPlaylistParRegles(self, nom: str) -> int:
        return playlists.creer_par_regles(self, nom)

    @Slot(int, result="QVariantList")
    def phrasePlaylist(self, identifiant: int) -> list[dict]:
        return playlists.phrase(self, identifiant)

    @Slot(int, str, result="QVariantList")
    def choixRegle(self, identifiant: int, critere: str) -> list[dict]:
        return playlists.choix_regle(self, identifiant, critere)

    @Slot(int, str, str)
    def reglerPlaylist(self, identifiant: int, critere: str, code: str) -> None:
        playlists.regler(self, identifiant, critere, code)

    @Slot(str, result=int)
    def creerPlaylist(self, nom: str) -> int:
        return playlists.creer(self, nom)

    @Slot(int, str, result=str)
    def refusDuNom(self, identifiant: int, nom: str) -> str:
        return playlists.refus_du_nom(self, identifiant, nom)

    @Slot(int, str, result=str)
    def renommerPlaylist(self, identifiant: int, nom: str) -> str:
        return playlists.renommer(self, identifiant, nom)

    @Slot(int)
    def supprimerPlaylist(self, identifiant: int) -> None:
        playlists.supprimer(self, identifiant)

    @Slot(int)
    def ouvrirPlaylist(self, identifiant: int) -> None:
        playlists.ouvrir(self, identifiant)

    @Slot(int, str)
    def ajouterAPlaylist(self, identifiant: int, chemin: str) -> None:
        playlists.ajouter(self, identifiant, chemin)

    @Slot(str, result="QVariantList")
    def playlistsDe(self, chemin: str) -> list[dict]:
        return playlists.playlists_de(self, chemin)

    @Slot(int, str)
    def retirerDePlaylist(self, identifiant: int, chemin: str) -> None:
        playlists.retirer(self, identifiant, chemin)

    @Slot(int, int)
    def deplacerElement(self, depuis: int, vers: int) -> None:
        playlists.deplacer_element(self, depuis, vers)

    @Slot(int, int)
    def glisserElement(self, depuis: int, vers: int) -> None:
        playlists.glisser_element(self, depuis, vers)

    @Slot()
    def poserElements(self) -> None:
        playlists.poser_elements(self)

    @Slot()
    def annulerGlissement(self) -> None:
        playlists.annuler_glissement(self)

    @Slot(int)
    def retirerElement(self, rang: int) -> None:
        playlists.retirer_element(self, rang)

    @Slot(result=int)
    def playlistOuverte(self) -> int:
        return playlists.ouverte(self)

    @Slot(result="QStringList")
    def cheminsPlaylist(self) -> list[str]:
        return playlists.chemins_affiches(self)

    @Slot(result="QStringList")
    def cheminsRayon(self) -> list[str]:
        """Les titres du rayon affiché, dans l'ordre de la grille, sans les cartes de station (ce ne sont pas des titres)."""
        return [chemin for chemin in self.modele_rayon.chemins() if not chemin.startswith((stations.PREFIXE, sagas.PREFIXE, albums.PREFIXE, PREFIXE_SERIE))]

    # --- Albums du rayon Musique (voir albums.py) ---

    @Slot(str)
    def montrerAlbum(self, carte: str) -> None:
        musique.montrer_album(self, carte)

    @Slot(str, result="QVariantMap")
    def ficheAlbum(self, carte: str) -> dict:
        return musique.fiche_album(self, carte)

    def albums_en_memoire(self) -> list[dict]:
        """Les albums du rayon Musique, pour la page du téléphone (voir partage.py)."""
        return musique.albums_en_memoire(self)

    @Slot(result="QVariantList")
    def stationsMusique(self) -> list[dict]:
        return musique.stations_musique(self)

    # --- Stations maison (voir stations.py) ---

    def _morceaux(self) -> list[dict]:
        return musique.morceaux_en_memoire(self)

    def _morceaux_a_jour(self) -> bool:
        return musique.morceaux_a_jour(self)

    def precharger_morceaux_apres(self, fenetre) -> None:
        musique.precharger_apres(self, fenetre)

    @Slot()
    def _image_vue_pour_morceaux(self) -> None:
        musique.image_vue(self)

    def _precharger_morceaux(self) -> None:
        musique.precharger(self)

    def _lire_morceaux_en_fond(self, fichier: str, jalon: int, epoque: int) -> None:
        musique.lire_en_fond(self, fichier, jalon, epoque)

    def _recevoir_morceaux(self, resultat: tuple) -> None:
        musique.recevoir(self, resultat)

    def _oublier_morceaux(self) -> None:
        musique.oublier(self)

    @Slot(str, result="QStringList")
    def cheminsStation(self, carte: str) -> list[str]:
        return musique.chemins_station(self, carte)

    @Slot(result="QVariantList")
    def fondDuGuide(self) -> list[dict]:
        return musique.fond_du_guide(self)

    # --- Sauvegarde, restauration, playlists en fichiers ---

    @Slot(QUrl, result=str)
    def sauvegarder(self, adresse: QUrl) -> str:
        return sauvegarde_base.sauvegarder(self, Path(adresse.toLocalFile()))

    @Slot(QUrl, result=str)
    def restaurer(self, adresse: QUrl) -> str:
        return sauvegarde_base.restaurer(self, Path(adresse.toLocalFile()))

    @Slot(result="QVariantList")
    def sauvegardesAuto(self) -> list[dict]:
        return sauvegarde_base.sauvegardes_auto(self)

    @Slot(str, result=str)
    def revenirASauvegarde(self, fichier: str) -> str:
        return sauvegarde_base.revenir_a_sauvegarde(self, fichier)

    @Slot(QUrl, result=str)
    def exporterPlaylists(self, adresse: QUrl) -> str:
        return sauvegarde_base.exporter_playlists(self, Path(adresse.toLocalFile()))

    @Slot(QUrl, result=str)
    def importerPlaylist(self, adresse: QUrl) -> str:
        return sauvegarde_base.importer_playlist(self, Path(adresse.toLocalFile()))

    def fermer(self) -> None:
        self._ferme = True
        self._sondes_permises.set()
        self._file_sondes.put(None)
        self._base.commit()
        if self._lancement_a_finir:
            # Mire fermée pendant le film : sans cela, qui n'ouvre que des fichiers n'aurait jamais de sauvegarde. Le contenu,
            # lui, sera rangé au prochain lancement ordinaire.
            self._sauvegarder_du_jour()
        self._base.close()
