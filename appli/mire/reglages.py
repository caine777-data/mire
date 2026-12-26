"""
Réglages de Mire, à trois niveaux : général, dossier, titre.

Le plus précis l'emporte (titre, puis dossier le plus proche, puis réglage du
rayon, puis réglage général), et l'interface peut toujours dire d'où vient une
valeur. Tout est rangé dans un fichier JSON lisible, à côté de la bibliothèque.
Ce module ne connaît ni mpv ni l'interface : la traduction vers le lecteur est
dans reglages_mpv.py.
"""

import json
import logging
import os
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

journal = logging.getLogger(__name__)

DEFAUTS = {
    "langue": "auto",             # auto (celle du système) | fr | en : l'interface de ce poste, jamais synchronisée (voir choix_langue.py)
    "langue_fiches": "mire",      # mire (celle de l'interface) | fr | en : titres, résumés et jaquettes de TMDB, propre au poste (voir fiches.py)
    # Ordre de la grille d'un rayon, retenu par rayon (« tri@Films ») : titre | ajout | annee | duree (voir tri.py)
    "tri": "titre",
    # Lecture
    "reprise": "reprendre",        # reprendre | debut
    "part_vu": 0.95,
    # non | proposer | series | toujours. « proposer » : en fin d'épisode, une carte annonce le suivant et le lance
    # au bout de quelques secondes si on ne dit rien ; un film ne s'enchaîne pas.
    "enchainer": "proposer",
    "saut_arriere": 10,
    "saut_avant": 30,
    "generiques_auto": "oui",     # oui | non : chercher les génériques par le son, en tâche de fond
    "affichage_perso": "frise",   # frise | grille : le rayon Vidéos perso par années et moments, ou en cartes
    "telecommande": "non",        # oui | non : serveur local de la télécommande sur téléphone (voir telecommande.py)
    "partage": "non",             # oui | non : le serveur de la télécommande sert aussi la bibliothèque et ses fichiers (voir partage.py)
    "episodes_flous": "non",      # oui | non : l'image d'un épisode pas encore vu est floutée (elle peut en dire trop)
    "accueil_sans_vus": "non",    # oui | non : « Ajoutés récemment » et « Vidéos perso », à l'accueil, sans les titres déjà vus
    "canape": "non",              # oui | non : l'interface de salon, gardée d'un lancement à l'autre
    "depart": "a_faire",          # a_faire | fait : la mire de réglage du premier lancement (qml/MireReglage.qml)
    "decouvrir": "a_faire",       # a_faire | fait : la visite guidée a été proposée sur ce poste (qml/Decouverte.qml)
    "sortie_son": "auto",         # nom mpv de la sortie audio choisie ; « auto » : celle du système
    "rendez_vous": "20:50",       # "" (aucun) ou « 20:50 » : heure du film du soir sur la chaîne Ciné du soir
    "neige_zapping": "oui",       # oui | non : neige et souffle d'un poste à tube en changeant de chaîne (qml/NeigeZapping.qml)
    "antenne_jeunesse": "",       # "" (toute la journée) ou « 08:00-19:30 » : heures d'antenne de la chaîne Jeunesse
    "ouverture": "complete",      # complete | reduite | aucune : l'animation jouée au lancement (voir lancer.py)
    "langue_son": "mire",          # mire (celle de l'interface) | fr | en | fichier (voir langues_pistes.py)
    "decodage": "auto",            # auto | processeur
    # Sous-titres
    "st_afficher": "si_etranger",  # toujours | si_etranger | jamais
    "st_langue": "mire",           # mire | fr | en
    "st_taille": "moyenne",
    "st_style": "blanc",
    "st_position": "image",
    # Image et son (ceux-là se règlent aussi par dossier et par titre)
    "image": "naturelle",
    "format": "original",
    "dialogues": "normal",
    "egaliseur": "neutre",
    "affiner": {},                 # écarts des curseurs par rapport au regard : luminosite, contraste, couleur, nettete, grain
    "volume_egal": True,
    "desentrelacer": "seule",      # seule | non
    "proposer_format": "proposer",  # proposer | non
    "fiches_en_ligne": True,        # chercher jaquettes, résumés et genres des films et séries sur TMDB
    "synchro_dossier": "",          # dossier partagé où les postes échangent positions et playlists ("" : pas de synchronisation)
}
VOLUME_D_USINE = 100             # celui de mpv : plein volume, le système règle le reste
# Le volume change par salves (touche maintenue, télécommande) : on l'écrit une fois la salve finie.
DELAI_ECRITURE_VOLUME_MS = 1000
# Clé annoncée par le signal « regle » quand tout a pu changer d'un coup (relecture, remise au général).
TOUT = ""
CLE_SEANCE = "seance"          # la file de la dernière séance : elle ne règle rien dans le lecteur
GENRES_DE_PISTE = ("son", "st", "st2")     # piste son, sous-titres, deuxième sous-titre
PAR_TITRE = ("image", "affiner", "format", "dialogues", "egaliseur")
NIVEAU_GENERAL, NIVEAU_DOSSIER, NIVEAU_TITRE = "general", "dossier", "titre"


def _en_python(valeur):
    """Un objet venu de QML (les curseurs « Affiner ») arrive enveloppé : on le ramène à un dictionnaire enregistrable."""
    return valeur.toVariant() if hasattr(valeur, "toVariant") else valeur


class Reglages(QObject):
    """Lit, résout et enregistre les réglages. Exposé à QML sous le nom « reglages »."""

    change = Signal()             # une valeur a changé : sert au compteur « version » auquel QML se lie
    # Clé du réglage touché (TOUT si plusieurs). Les abonnés qui font un vrai travail (recherche des fiches,
    # options du lecteur, sortie du son) s'y branchent et filtrent : s'abonner à « change » les relançait
    # tous à chaque écriture, quelle qu'elle soit.
    regle = Signal(str)
    enregistrementImpossible = Signal()     # le fichier n'a pas pu être écrit (disque plein, dossier protégé)

    def __init__(self, fichier: Path, rayon_de: Callable[[str], str], parent=None) -> None:
        super().__init__(parent)
        self._fichier = fichier
        self._rayon_de = rayon_de
        self._version = 0
        self._donnees: dict = {}
        self._minuterie_volume = QTimer(self, singleShot=True, interval=DELAI_ECRITURE_VOLUME_MS)
        self._minuterie_volume.timeout.connect(self._ecrire)
        self._lire()

    def _lire(self) -> None:
        self._donnees = {"general": {}, "dossiers": {}, "titres": {}, "decalages_son": {}, "volumes_son": {}, "seance": {}, "series": {}}
        if self._fichier.is_file():
            # Un fichier abîmé ne doit pas empêcher l'appli de s'ouvrir : on repart des valeurs d'usine
            # en gardant l'ancien fichier de côté pour qu'il reste récupérable.
            try:
                lues = json.loads(self._fichier.read_text(encoding="utf-8-sig"))
                if not isinstance(lues, dict):
                    raise ValueError("les réglages ne sont pas un dictionnaire")
                self._donnees.update(lues)
            except (ValueError, OSError):      # ValueError couvre le JSON abîmé et un mauvais encodage
                self._fichier.replace(self._fichier.with_suffix(".abime.json"))

    @Slot()
    def relire(self) -> None:
        """Relit le fichier après une restauration de sauvegarde."""
        self._minuterie_volume.stop()     # un volume en attente appartenait au fichier d'avant la restauration
        self._lire()
        self._annoncer(TOUT)

    # --- Écriture ---

    def _ecrire(self) -> None:
        # Écriture dans un fichier voisin puis remplacement : une coupure ne laisse jamais un fichier à moitié écrit.
        provisoire = self._fichier.with_suffix(".tmp")
        try:
            provisoire.write_text(json.dumps(self._donnees, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(provisoire, self._fichier)
        except OSError as erreur:
            # Le réglage vaut pour cette séance : l'erreur ne remonte pas, sans quoi l'écran ne suivrait même plus le geste.
            journal.warning("Réglages non enregistrés : %s", erreur)
            self.enregistrementImpossible.emit()

    def _annoncer(self, cle: str) -> None:
        self._version += 1
        self.change.emit()
        self.regle.emit(cle)

    def _enregistrer(self, cle: str) -> None:
        """Écrit le fichier et annonce le réglage touché."""
        self._minuterie_volume.stop()     # le fichier écrit ici emporte aussi le volume en attente
        self._ecrire()
        self._annoncer(cle)

    @Slot()
    def vider(self) -> None:
        """Écrit tout de suite ce qui attendait (le volume). À appeler avant de quitter."""
        if self._minuterie_volume.isActive():
            self._minuterie_volume.stop()
            self._ecrire()

    @Property(int, notify=change)
    def version(self) -> int:
        """Compteur de modifications : QML s'y lie pour relire une valeur quand elle change."""
        return self._version

    # --- Réglage général ---

    @Slot(str, result="QVariant")
    def valeur(self, cle: str):
        return self._donnees["general"].get(cle, DEFAUTS.get(cle.split("@")[0]))

    def est_regle(self, cle: str) -> bool:
        """Vrai si ce réglage a été écrit sur ce poste ; faux s'il n'a que sa valeur d'usine."""
        return cle in self._donnees["general"]

    @Slot(str, "QVariant")
    def regler(self, cle: str, valeur) -> None:
        self._donnees["general"][cle] = _en_python(valeur)
        self._enregistrer(cle)

    # --- Réglage d'un titre, avec sa provenance ---

    def _dossier_regle(self, chemin: str, cle: str) -> str:
        """Dossier le plus proche du fichier qui porte ce réglage, ou chaîne vide."""
        for parent in Path(chemin).parents:
            if cle in self._donnees["dossiers"].get(str(parent), {}):
                return str(parent)
        return ""

    @Slot(str, str, result="QVariantMap")
    def pour(self, chemin: str, cle: str) -> dict:
        """Valeur en vigueur pour ce fichier, et le niveau qui la donne."""
        titre = self._donnees["titres"].get(chemin, {})
        if cle in titre:
            return {"valeur": titre[cle], "niveau": NIVEAU_TITRE, "dossier": ""}
        if dossier := self._dossier_regle(chemin, cle):
            return {"valeur": self._donnees["dossiers"][dossier][cle], "niveau": NIVEAU_DOSSIER, "dossier": Path(dossier).name}
        # Un rayon peut avoir son propre défaut (« image@Films »), sinon le réglage général.
        general = self._donnees["general"]
        valeur = general.get(f"{cle}@{self._rayon_de(chemin)}", general.get(cle, DEFAUTS.get(cle)))
        return {"valeur": valeur, "niveau": NIVEAU_GENERAL, "dossier": ""}

    @Slot(str, str, "QVariant")
    def reglerTitre(self, chemin: str, cle: str, valeur) -> None:
        self._donnees["titres"].setdefault(chemin, {})[cle] = _en_python(valeur)
        self._enregistrer(cle)

    @Slot(str, str)
    def etendreAuDossier(self, chemin: str, cle: str) -> None:
        """Le réglage en vigueur pour ce titre devient celui de tout son dossier."""
        valeur = self.pour(chemin, cle)["valeur"]
        self._donnees["dossiers"].setdefault(str(Path(chemin).parent), {})[cle] = valeur
        self._retirer(self._donnees["titres"], chemin, cle)
        self._enregistrer(cle)

    @Slot(str, str)
    def revenirAuGeneral(self, chemin: str, cle: str) -> None:
        """Oublie le réglage du titre et celui de son dossier pour cette clé."""
        self._retirer(self._donnees["titres"], chemin, cle)
        if dossier := self._dossier_regle(chemin, cle):
            self._retirer(self._donnees["dossiers"], dossier, cle)
        self._enregistrer(cle)

    @staticmethod
    def _retirer(niveau: dict, nom: str, cle: str) -> None:
        niveau.get(nom, {}).pop(cle, None)
        if nom in niveau and not niveau[nom]:
            del niveau[nom]

    # --- Décalages : le son par sortie audio, les sous-titres par fichier ---

    @Slot(str, result=int)
    def decalageSon(self, sortie: str) -> int:
        return int(self._donnees["decalages_son"].get(sortie, 0))

    @Slot(str, int)
    def reglerDecalageSon(self, sortie: str, millisecondes: int) -> None:
        self._donnees["decalages_son"][sortie] = millisecondes
        self._enregistrer("decalage_son_ms")

    # Un fichier dont le son est mal calé a aussi son décalage à lui : il s'ajoute à celui de la sortie.

    @Slot(str, result=int)
    def decalageSonTitre(self, chemin: str) -> int:
        return int(self._donnees["titres"].get(chemin, {}).get("decalage_son", 0))

    @Slot(str, int)
    def reglerDecalageSonTitre(self, chemin: str, millisecondes: int) -> None:
        if millisecondes:
            self._donnees["titres"].setdefault(chemin, {})["decalage_son"] = millisecondes
        else:
            self._retirer(self._donnees["titres"], chemin, "decalage_son")
        self._enregistrer("decalage_son_ms")

    # --- Pistes choisies à la main, retenues par série : la VO sous-titrée du premier épisode vaut pour les suivants.
    # On retient une langue (« eng »), pas un numéro de piste : l'ordre des pistes change d'un fichier à l'autre. ---

    @Slot(str, result="QVariantMap")
    def pistesDeSerie(self, serie: str) -> dict:
        """Langues retenues pour cette série : {son, st, st2}, chacune absente si rien n'a été choisi."""
        return dict(self._donnees["series"].get(serie, {}))

    @Slot(str, str, str)
    def reglerPisteDeSerie(self, serie: str, genre: str, langue: str) -> None:
        if not serie or genre not in GENRES_DE_PISTE or not langue:
            return
        self._donnees["series"].setdefault(serie, {})[genre] = langue
        self._enregistrer("pistes_de_serie")

    # --- Volume, par sortie audio : la barre de son du salon et le casque du bureau ne se règlent pas pareil ---

    @Slot(str, result=int)
    def volumeSon(self, sortie: str) -> int:
        return int(self._donnees["volumes_son"].get(sortie, VOLUME_D_USINE))

    @Slot(str, int)
    def reglerVolumeSon(self, sortie: str, volume: int) -> None:
        # Le lecteur signale aussi la coupure du son : sans changement de volume, rien à écrire.
        if self.volumeSon(sortie) != volume:
            self._donnees["volumes_son"][sortie] = volume
            # Ni écriture immédiate ni annonce : une touche maintenue réécrirait le fichier et relancerait
            # les abonnés à chaque pas, alors que personne d'autre que le lecteur ne suit le volume.
            self._minuterie_volume.start()

    # --- Dernière séance : la file « À suivre » laissée à la fermeture, proposée au lancement suivant ---

    @Slot(result="QVariantMap")
    def seance(self) -> dict:
        """{"a_suivre": [chemins], "soiree": bool}, ou vide s'il ne reste rien de la dernière séance."""
        return dict(self._donnees["seance"])

    @Slot("QVariant", bool)
    def noterSeance(self, a_suivre, soiree: bool) -> None:
        self._donnees["seance"] = {"a_suivre": list(_en_python(a_suivre)), "soiree": soiree}
        self._enregistrer(CLE_SEANCE)

    @Slot()
    def oublierSeance(self) -> None:
        if self._donnees["seance"]:
            self._donnees["seance"] = {}
            self._enregistrer(CLE_SEANCE)

    # --- Fichiers renommés ou déplacés (voir suivi_fichiers.py) ---

    @Slot("QVariantMap")
    def suivre_deplacements(self, deplaces: dict) -> None:
        """Les réglages des titres et la file de la dernière séance suivent les fichiers : { ancien chemin: nouveau }.

        Tous les fichiers d'un parcours en un appel, donc une seule écriture ; aucune s'il n'y avait rien à suivre.
        """
        titres, file = self._donnees["titres"], self._donnees["seance"].get("a_suivre", [])
        regles = [ancien for ancien in deplaces if ancien in titres]
        if not regles and not any(chemin in deplaces for chemin in file):
            return
        # Tous retirés avant d'être reposés : deux fichiers peuvent avoir échangé leurs noms.
        retires = {deplaces[ancien]: titres.pop(ancien) for ancien in regles}
        for nouveau, reglages in retires.items():
            # Le nouveau chemin n'a encore jamais été lu : ce qui a été réglé en regardant l'ancien l'emporte.
            titres[nouveau] = {**titres.get(nouveau, {}), **reglages}
        if file:
            self._donnees["seance"]["a_suivre"] = [deplaces.get(chemin, chemin) for chemin in file]
        # Annoncé comme la file, non comme les réglages d'image ou de son : ceux du titre en cours de lecture n'ont pas
        # changé, et les reposer sur le lecteur se verrait.
        self._enregistrer(CLE_SEANCE)

    @Slot(str, result=int)
    def decalageSousTitres(self, chemin: str) -> int:
        return int(self._donnees["titres"].get(chemin, {}).get("decalage_st", 0))

    @Slot(str, int)
    def reglerDecalageSousTitres(self, chemin: str, millisecondes: int) -> None:
        if millisecondes:
            self._donnees["titres"].setdefault(chemin, {})["decalage_st"] = millisecondes
        else:
            self._retirer(self._donnees["titres"], chemin, "decalage_st")
        self._enregistrer("decalage_st_ms")

    # --- Vue d'ensemble ---

    @Slot(str, str, result="QVariantMap")
    def effectifs(self, chemin: str, sortie: str) -> dict:
        """Tous les réglages en vigueur pour lire ce fichier sur cette sortie audio."""
        reglages = {cle: self.valeur(cle) for cle in DEFAUTS}
        reglages.update({cle: self.pour(chemin, cle)["valeur"] for cle in PAR_TITRE})
        reglages["decalage_son_ms"] = self.decalageSon(sortie) + self.decalageSonTitre(chemin)
        reglages["decalage_st_ms"] = self.decalageSousTitres(chemin)
        return reglages

    @Slot(result="QVariantMap")
    def particuliers(self) -> dict:
        return {"titres": len(self._donnees["titres"]), "dossiers": len(self._donnees["dossiers"])}

    @Slot()
    def toutRemettreAuGeneral(self) -> None:
        self._donnees["titres"], self._donnees["dossiers"] = {}, {}
        self._enregistrer(TOUT)
