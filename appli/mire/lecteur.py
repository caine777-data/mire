"""
Lecteur : élément QML « LecteurMpv », une lecture mpv dessinée dans la scène Qt Quick.

Contient le rendu OpenGL (repris du banc d'essai, avec ses pièges), l'état de
lecture exposé à l'interface (position, durée, pistes) et les garde-fous contre
les pannes classiques des lecteurs : fichier refusé, image sans le son.

Dépendances : PySide6, python-mpv, libmpv. Rien ici n'est propre à un système : les
fonctions OpenGL sont demandées à Qt, qui sait les trouver sous Windows, macOS et Linux.
"""

import hashlib
import sys
import tempfile
from pathlib import Path

import mpv
from PySide6.QtCore import Property, QTimer, Signal, Slot
from PySide6.QtGui import QOpenGLContext
from PySide6.QtOpenGL import QOpenGLFramebufferObject
from PySide6.QtQuick import QQuickFramebufferObject

from mire import constats, generiques, niveaux
from mire.guide import FOND_MORCEAUX_MAX
from mire.reglages_mpv import a_besoin_d_ombrage, couper_ytdl, options_mpv, regard_effectif, texte_ombrage

# Ombrages écrits à la demande (un petit fichier par regard). Dossier temporaire : rien à sauvegarder.
DOSSIER_OMBRAGES = Path(tempfile.gettempdir()) / "mire_ombrages"

PROPORTION_ETROITE = 1.5      # en dessous (4/3 = 1,33), l'image laisse de larges bandes sur un écran 16/9

DELAI_VERIFICATION_MS = 2500      # temps laissé à mpv pour sortir une première image et du son
INTERVALLE_SAUVEGARDE_MS = 5000   # la position de reprise est notée toutes les cinq secondes
PAS_POSITION_S = 0.25             # l'interface n'a pas besoin d'une position plus fine

# --- Accès aux fonctions OpenGL ---

def _adresse_fonction_gl(_contexte, nom: bytes) -> int:
    """Donne à mpv l'adresse d'une fonction OpenGL du contexte courant.

    C'est Qt qui cherche : il connaît la façon de chaque système (WGL, CGL, GLX, EGL), ce qui
    évite d'en écrire une par plateforme. mpv appelle depuis le fil de rendu, contexte actif.
    """
    contexte = QOpenGLContext.currentContext()
    return contexte.getProcAddress(nom) if contexte is not None else 0


VOLUME_MAX = 100    # au-delà, mpv amplifie et sature
SORTIE_SON_SYSTEME = "auto"     # nom que mpv donne à « la sortie choisie par le système »
# Note d'essai de la mire de réglage : un la de deux secondes, fabriqué par FFmpeg (aucun fichier à embarquer).
NOTE_D_ESSAI = "av://lavfi:sine=frequency=440:duration=2"
# Souffle de la neige au zapping : un bruit blanc sans fin, allégé de ses graves, fabriqué lui aussi par FFmpeg.
# L'amplitude est basse exprès : le souffle accompagne l'image, il ne doit pas faire sursauter.
SOUFFLE_DE_NEIGE = "av://lavfi:anoisesrc=color=white:amplitude=0.12,highpass=f=900"
# Une minute sans zapping et le mpv du souffle est arrêté : une sortie son tenue ouverte empêche certains
# périphériques (HDMI, Bluetooth) de se mettre en veille (audit 0.61, C2). Le zapping suivant le recrée.
REPOS_DU_SOUFFLE_MS = 60_000
# Fond sonore du Guide (chaîne 0) : une part du volume de Mire, pour qu'on puisse parler par-dessus en lisant la grille.
PART_VOLUME_FOND = 0.35

class RenduMpv(QQuickFramebufferObject.Renderer):
    """Dessine l'image mpv dans le tampon de l'élément. Vit dans le fil de rendu."""

    def __init__(self, lecteur: "LecteurMpv") -> None:
        super().__init__()
        self._lecteur = lecteur
        # Référence gardée : ctypes libérerait sinon la fonction de rappel.
        self._rappel_gl = mpv.MpvGlGetProcAddressFn(_adresse_fonction_gl)

    def createFramebufferObject(self, taille) -> QOpenGLFramebufferObject:
        if self._lecteur.contexte_rendu is None:
            contexte = mpv.MpvRenderContext(
                self._lecteur.mpv, "opengl", opengl_init_params={"get_proc_address": self._rappel_gl}
            )
            contexte.update_cb = self._lecteur.image_prete.emit
            self._lecteur.contexte_rendu = contexte
            self._lecteur.surface_prete.emit()
        return super().createFramebufferObject(taille)

    def render(self) -> None:
        contexte = self._lecteur.contexte_rendu
        if contexte is None:
            return
        tampon = self.framebufferObject()
        contexte.render(
            flip_y=False,
            # Par défaut mpv fait patienter render() jusqu'à l'heure d'affichage de l'image
            # (14 ms mesurés au banc), ce qui gèle l'interface : c'est Qt qui cadence ici.
            block_for_target_time=False,
            opengl_fbo={"w": tampon.width(), "h": tampon.height(), "fbo": tampon.handle()},
        )


# Codes de langue rencontrés dans les fichiers (ISO 639-1 et 639-2), écrits comme on les dit.
LANGUES = {
    "fr": "français", "fre": "français", "fra": "français", "en": "anglais", "eng": "anglais",
    "de": "allemand", "ger": "allemand", "deu": "allemand", "es": "espagnol", "spa": "espagnol",
    "it": "italien", "ita": "italien", "pt": "portugais", "por": "portugais", "ja": "japonais", "jpn": "japonais",
    "nl": "néerlandais", "dut": "néerlandais", "nld": "néerlandais", "ru": "russe", "rus": "russe",
    "zh": "chinois", "chi": "chinois", "zho": "chinois", "ko": "coréen", "kor": "coréen", "ar": "arabe", "ara": "arabe",
}
# Nombre de canaux d'une piste son, dit comme sur une jaquette.
CANAUX = {1: "mono", 2: "stéréo", 6: "5.1", 8: "7.1"}
VITESSE_NORMALE = 1.0
SANS_PISTE = "no"               # « aucun sous-titre », retenu comme un choix (le mot de mpv)
MARQUE_DE_RANG = "#"            # « #2 » : la deuxième piste, quand le fichier ne dit pas sa langue
RANG_DU_SECOND = 1              # « main-selection » de mpv : 0 pour le sous-titre principal, 1 pour le deuxième


def libelle_de_piste(piste: dict, rang: int, total: int) -> str:
    """Ce que l'habillage écrit pour une piste son ou de sous-titres : sa langue, et pour le son ses canaux.

    « anglais, 5.1 », « français, stéréo » ; sans langue connue, « piste 1 sur 2 ». Le codec n'est pas dit :
    il ne renseigne personne devant un film. Un code de langue inconnu de la table est écrit tel quel.
    """
    code = str(piste.get("lang") or "").lower()
    langue = LANGUES.get(code, code if code not in ("", "und") else "")
    parties = [langue or f"piste {rang} sur {total}"]
    if piste.get("type") == "audio" and (canaux := CANAUX.get(piste.get("demux-channel-count"))):
        parties.append(canaux)
    return ", ".join(parties)


class LecteurMpv(QQuickFramebufferObject):
    """Élément QML « LecteurMpv » : lecture, état et garde-fous."""

    # mpv prévient depuis son propre fil : le signal ramène la demande de redessin
    # dans le fil d'interface, seul autorisé à appeler update().
    image_prete = Signal()
    # Émis par le fil de rendu quand mpv a sa surface de dessin. Ouvrir un fichier
    # avant cet instant fait abandonner la piste vidéo à mpv (image noire).
    surface_prete = Signal()

    positionChanged = Signal()
    dureeChanged = Signal()
    enPauseChanged = Signal()
    cheminChanged = Signal()
    pistesChanged = Signal()
    vitesseChanged = Signal()
    pisteChoisie = Signal(str, str)               # genre (« son », « st », « st2 ») et langue d'une piste choisie à la main
    chapitresChanged = Signal()
    sonChanged = Signal()           # volume ou coupure du son, changés par la télécommande
    sortieSonChanged = Signal()     # le son part vers une autre sortie (mire de réglage)
    niveauxChanged = Signal()       # niveau du son par bande, pour les barres qui battent pendant une radio
    fondRangChanged = Signal()      # le fond sonore du Guide passe à un autre morceau (ou s'arrête)
    _fond_rang_recu = Signal(int)   # rang du morceau du fond, reçu dans le fil de mpv
    titreCharge = Signal()                        # le fichier demandé est ouvert : son image arrive
    fini = Signal()                               # le fichier est arrivé à sa fin
    alerte = Signal(str)                          # message pour l'utilisateur
    echec = Signal()                              # le titre n'a pas pu être ouvert : l'interface montre « Pas de signal »
    a_enregistrer = Signal(str, float, float)     # chemin, position, durée
    coupe = Signal(str, float, float)             # chemin, position, durée : le fichier a fini bien avant sa durée annoncée
    ferme = Signal()                              # mpv est arrêté proprement : l'appli peut quitter
    _fichier_charge = Signal()
    _echec_ouverture = Signal()
    _rendu_libere = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.mpv = mpv.MPV(
            vo="libmpv",
            # « auto-safe » : décodage par la carte graphique quand il est fiable,
            # repli silencieux sur le processeur sinon. Aucun format n'est refusé pour cela.
            hwdec="auto-safe",
            # Le son est toujours décodé par mpv (pas de renvoi brut vers un ampli) et
            # ramené au nombre de canaux que la sortie accepte : c'est ce qui évite
            # « l'image sans le son » sur du DTS ou du TrueHD.
            audio_channels="auto-safe",
            keep_open="yes",          # en fin de fichier on garde la dernière image, l'interface décide de la suite
            sub_auto="fuzzy",         # sous-titres posés à côté du fichier
            audio_file_auto="fuzzy",  # pistes son posées à côté du fichier
        )
        couper_ytdl(self.mpv)
        self._mpv_essai: mpv.MPV | None = None      # second mpv, pour la note d'essai (voir essayerSon)
        self._mpv_souffle: mpv.MPV | None = None    # troisième mpv, pour le souffle de la neige (voir souffler)
        self._repos_du_souffle = QTimer(self, singleShot=True, interval=REPOS_DU_SOUFFLE_MS)
        self._repos_du_souffle.timeout.connect(self._arreter_souffle)
        self._mpv_fond: mpv.MPV | None = None       # quatrième mpv, pour le fond sonore du Guide (voir jouerFond)
        self._fond_rang = -1
        self.contexte_rendu: mpv.MpvRenderContext | None = None
        self._chemin = ""
        self._reprise_s = 0.0
        self._position = 0.0
        self._duree = 0.0
        # Vrai une fois que mpv a chargé le fichier demandé. Entre « ouvrir » et ce moment, position et durée
        # peuvent encore être celles du titre d'avant : rien n'est noté pour la reprise.
        self._charge = False
        self._sortie_son = SORTIE_SON_SYSTEME
        self._en_pause = False
        self._pistes_son: list[dict] = []
        self._sous_titres: list[dict] = []
        self._chapitres: list[dict] = []
        self._pistes_son_a_essayer: list[int] = []
        # Gardée ici : l'interface la relit encore pendant la fermeture, quand mpv ne répond plus.
        self._vitesse = VITESSE_NORMALE
        self._pistes_voulues: dict = {}     # langues retenues pour la série du titre à ouvrir (voir vouloirPistes)
        self._ouverture_en_attente = False
        self._reglages: dict = {}
        self._comparaison = False
        self._image_etroite = False
        self._options_refusees: set[str] = set()
        self._options_posees: dict = {}
        self._mesure_niveaux = False
        self._niveaux = [0.0] * len(niveaux.BANDES_HZ)
        # Faux pour un titre pris en cours de route sur une chaîne : sa position n'est pas notée.
        self._garde_trace = True
        self._fermeture_demandee = False
        self.arrete_proprement = False

        # Sens vertical vérifié sur une mire horodatée : mpv dessine déjà dans le sens du tampon de Qt
        # (flip_y=False dans render), il ne faut donc pas de miroir ici.
        self.setMirrorVertically(False)
        self.image_prete.connect(self.update)
        self.surface_prete.connect(self._ouvrir_en_attente)
        self._fichier_charge.connect(self._apres_chargement)
        self._echec_ouverture.connect(self._signaler_echec)
        self._rendu_libere.connect(self._finir)
        self._fond_rang_recu.connect(self._noter_fond_rang)
        # Le volume se règle aussi pendant le Guide (télécommande, téléphone) : le fond suit, à sa part.
        self.sonChanged.connect(self._accorder_fond)

        self._minuterie_verification = QTimer(self, singleShot=True, interval=DELAI_VERIFICATION_MS)
        self._minuterie_verification.timeout.connect(self._verifier_image_et_son)
        self._minuterie_sauvegarde = QTimer(self, interval=INTERVALLE_SAUVEGARDE_MS)
        self._minuterie_sauvegarde.timeout.connect(self._enregistrer_position)
        self._minuterie_sauvegarde.start()

        # Les rappels ci-dessous sont appelés dans le fil de mpv : ils ne font que
        # ranger une valeur et émettre un signal, que Qt remet au fil d'interface.
        self.mpv.observe_property("time-pos", self._sur_position)
        self.mpv.observe_property("duration", self._sur_duree)
        self.mpv.observe_property("pause", self._sur_pause)
        self.mpv.observe_property("track-list", self._sur_pistes)
        self.mpv.observe_property("chapter-list", self._sur_chapitres)
        self.mpv.observe_property("eof-reached", self._sur_fin)
        self.mpv.observe_property(f"af-metadata/{niveaux.ETIQUETTE}", self._sur_niveaux)
        self.mpv.event_callback("file-loaded")(lambda _evenement: self._fichier_charge.emit())
        self.mpv.event_callback("end-file")(self._sur_fin_de_fichier)

    def createRenderer(self) -> RenduMpv:
        return RenduMpv(self)

    # --- Rappels mpv (fil de mpv) ---

    def _sur_position(self, _nom, valeur) -> None:
        if valeur is not None and abs(valeur - self._position) >= PAS_POSITION_S:
            self._position = valeur
            self.positionChanged.emit()

    def _sur_niveaux(self, _nom, mesures) -> None:
        if not self._mesure_niveaux:
            return
        self._niveaux = niveaux.hauteurs(mesures)
        self.niveauxChanged.emit()

    def _sur_duree(self, _nom, valeur) -> None:
        self._duree = valeur or 0.0
        self.dureeChanged.emit()
        self.chapitresChanged.emit()      # le générique lu dans les chapitres dépend aussi de la durée

    def _sur_pause(self, _nom, valeur) -> None:
        self._en_pause = bool(valeur)
        self.enPauseChanged.emit()

    def _sur_pistes(self, _nom, pistes) -> None:
        son, sous_titres = [], []
        par_genre = {"audio": son, "sub": sous_titres}
        totaux = {genre: sum(1 for piste in pistes or [] if piste["type"] == genre) for genre in par_genre}
        for piste in pistes or []:
            liste = par_genre.get(piste["type"])
            if liste is None:
                continue
            # mpv marque « selected » les deux sous-titres affichés ; « main-selection » vaut 1 pour le deuxième.
            choisie = bool(piste.get("selected"))
            seconde = choisie and piste["type"] == "sub" and piste.get("main-selection") == RANG_DU_SECOND
            liste.append({"id": piste["id"], "libelle": libelle_de_piste(piste, len(liste) + 1, totaux[piste["type"]]),
                          "choisie": choisie and not seconde, "seconde": seconde,
                          "langue": str(piste.get("lang") or "").lower(), "codec": str(piste.get("codec") or "")})
        self._pistes_son, self._sous_titres = son, sous_titres
        self.pistesChanged.emit()

    def _sur_chapitres(self, _nom, chapitres) -> None:
        self._chapitres = list(chapitres or [])
        self.chapitresChanged.emit()

    def _sur_fin(self, _nom, valeur) -> None:
        if valeur:
            # Arrivé au bout, le titre est vu : on le note ici. La note périodique s'arrête dès que mpv se met en
            # pause sur la dernière image, et un titre court finirait sans jamais avoir été noté.
            if self._charge and self._garde_trace and self._chemin and self._duree > 0:
                # Un fichier tronqué arrive « au bout » loin de sa durée : la bibliothèque le retient (voir constats.py).
                if constats.est_coupe(self._position, self._duree):
                    self.coupe.emit(self._chemin, self._position, self._duree)
                self.a_enregistrer.emit(self._chemin, self._duree, self._duree)
            self.fini.emit()

    def _sur_fin_de_fichier(self, evenement) -> None:
        raison = str(evenement.as_dict().get("reason", b"")).lower()
        if "error" in raison:
            self._echec_ouverture.emit()

    # --- Garde-fous (fil d'interface) ---

    @Slot()
    def _apres_chargement(self) -> None:
        # La reprise ne vaut que pour le fichier qu'on vient d'ouvrir.
        self.mpv["start"] = "none"
        # Le titre d'avant a pu envoyer une dernière position après « ouvrir » : on repart de la reprise.
        self._position = self._reprise_s
        self._charge = True
        pistes = self.mpv.track_list or []
        self._pistes_son_a_essayer = [p["id"] for p in pistes if p["type"] == "audio" and not p.get("selected")]
        self._choisir_sous_titres(pistes)
        self._appliquer_pistes_voulues(pistes)
        self._minuterie_verification.start()
        self.titreCharge.emit()

    def _choisir_sous_titres(self, pistes: list[dict]) -> None:
        """Applique la règle d'affichage des sous-titres au fichier qui vient de s'ouvrir."""
        regle = self._reglages.get("st_afficher", "toujours")
        if regle == "si_etranger":
            # Son déjà en français : pas de sous-titres. Langue inconnue ou étrangère : on les montre.
            langue_son = next((p.get("lang") or "" for p in pistes if p["type"] == "audio" and p.get("selected")), "")
            regle = "jamais" if langue_son.lower().startswith("fr") else "toujours"
        self.mpv["sid"] = "no" if regle == "jamais" else "auto"

    def _appliquer_pistes_voulues(self, pistes: list[dict]) -> None:
        """Reprend les langues retenues pour la série. Une langue absente du fichier laisse le choix ordinaire."""
        def piste_en(genre: str, langue: str):
            if not langue:
                return None     # rien de retenu : sans ce retour, une piste sans langue passerait pour « la bonne »
            du_genre = [p for p in pistes if p["type"] == genre]
            # Une piste sans langue a été retenue par son rang (« #2 ») : on reprend la piste de même rang.
            if langue.startswith(MARQUE_DE_RANG):
                rang = int(langue[len(MARQUE_DE_RANG):] or 0)
                return du_genre[rang - 1]["id"] if 1 <= rang <= len(du_genre) else None
            return next((p["id"] for p in du_genre if str(p.get("lang") or "").lower() == langue), None)

        voulues = self._pistes_voulues
        if (son := piste_en("audio", voulues.get("son", ""))) is not None:
            self.mpv["aid"] = son
        if voulues.get("st") == SANS_PISTE:
            self.mpv["sid"] = "no"
        elif (st := piste_en("sub", voulues.get("st", ""))) is not None:
            self.mpv["sid"] = st
        # Le deuxième sous-titre ne se devine jamais : sans choix retenu, il est éteint à chaque titre.
        second = piste_en("sub", voulues.get("st2", ""))
        self.mpv["secondary-sid"] = second if second is not None else "no"

    # --- Réglages d'image, de son et de sous-titres ---

    def _ecrire_ombrage(self) -> str:
        """Écrit l'ombrage du regard en vigueur et rend son chemin (vide si l'image reste telle quelle)."""
        regard = regard_effectif(self._reglages)
        if not a_besoin_d_ombrage(regard):
            return ""
        texte = texte_ombrage(regard, moitie=self._comparaison)
        # Un nom par contenu : mpv ne recharge un ombrage que si son chemin change.
        DOSSIER_OMBRAGES.mkdir(exist_ok=True)
        fichier = DOSSIER_OMBRAGES / (hashlib.sha1(texte.encode()).hexdigest()[:16] + ".glsl")
        if not fichier.exists():
            fichier.write_text(texte, encoding="utf-8")
        return str(fichier)

    def _poser_options(self) -> None:
        for nom, valeur in options_mpv(self._reglages, self._ecrire_ombrage()).items():
            # Reposer une option inchangée peut relancer le décodeur ou la chaîne de son : on ne pose que ce qui change.
            if self._options_posees.get(nom) == valeur:
                continue
            self._options_posees[nom] = valeur
            # Pose sans attendre la réponse de mpv. Une pose bloquante depuis le fil d'interface peut figer
            # l'appli pour de bon : mpv attend le fil de rendu, qui attend lui-même le fil d'interface
            # (constaté en ouvrant les curseurs pendant la lecture).
            self.mpv.command_async("set", nom, str(valeur), callback=lambda erreur, _resultat, nom=nom, valeur=valeur: self._noter_refus(nom, valeur, erreur))
            if nom == "af" and self._mesure_niveaux:
                # Poser « af » remplace toute la chaîne de son : le filtre de mesure est à remettre derrière.
                self._poser_mesure()

    def _poser_mesure(self) -> None:
        self.mpv.command_async("af", "add", niveaux.FILTRE, callback=lambda erreur, _resultat: self._noter_refus("af add", niveaux.ETIQUETTE, erreur))

    @Slot(bool)
    def mesurerNiveaux(self, actif: bool) -> None:
        """Lance ou arrête la mesure du son par bande (voir niveaux.py). Le son écouté n'est pas changé,
        mais il passe en stéréo : la mesure n'est demandée que pour les radios."""
        if actif == self._mesure_niveaux:
            return
        self._mesure_niveaux = actif
        if actif:
            self._poser_mesure()
            return
        self.mpv.command_async("af", "remove", "@" + niveaux.ETIQUETTE)
        self._niveaux = [0.0] * len(niveaux.BANDES_HZ)
        self.niveauxChanged.emit()

    def _noter_refus(self, nom: str, valeur, erreur) -> None:
        """Appelé par mpv après chaque pose. Une option refusée est signalée une seule fois dans la console."""
        if erreur and nom not in self._options_refusees:
            self._options_refusees.add(nom)
            print(f"Option mpv refusée : {nom}={valeur!r} ({erreur})", file=sys.stderr)

    @Slot("QVariantMap")
    def appliquer(self, reglages: dict) -> None:
        """Pose les réglages en vigueur pour le titre en cours. Sans effet de coupure sur la lecture."""
        self._reglages = dict(reglages)
        self._poser_options()

    @Slot(bool)
    def comparer(self, actif: bool) -> None:
        """Tant que c'est actif, l'image est montrée sans son regard, pour juger de la différence."""
        if actif != self._comparaison:
            self._comparaison = actif
            self._poser_options()

    def _get_image_etroite(self) -> bool:
        return self._image_etroite

    imageEtroite = Property(bool, _get_image_etroite, notify=cheminChanged)

    def _get_sortie_son(self) -> str:
        # Gardée ici plutôt que relue à mpv : l'interface la demande à chaque pas de volume, et une lecture
        # de propriété mpv depuis le fil d'interface attend le cœur de mpv. Seul choisirSortieSon la change.
        return self._sortie_son

    sortieSon = Property(str, _get_sortie_son, notify=sortieSonChanged)

    @Slot(result="QVariantList")
    def sortiesSon(self) -> list[dict]:
        """Les sorties audio du poste, pour la mire de réglage : [{ v: nom pour mpv, t: libellé }].

        On ne garde que les vrais appareils (leur nom porte le pilote, « wasapi/… », « coreaudio/… ») et la
        sortie du système : les entrées de pilote seul (« openal ») doublent celle-ci sans rien dire à l'utilisateur.
        """
        sorties = [{"v": SORTIE_SON_SYSTEME, "t": "Celle du système"}]
        for appareil in self.mpv.audio_device_list or []:
            if "/" in appareil["name"]:
                sorties.append({"v": appareil["name"], "t": appareil["description"]})
        return sorties

    @Slot(str)
    def choisirSortieSon(self, nom: str) -> None:
        """Envoie le son vers cette sortie. Une sortie débranchée depuis le dernier lancement ramène à celle du système."""
        if nom not in [sortie["v"] for sortie in self.sortiesSon()]:
            nom = SORTIE_SON_SYSTEME
        if nom == self._get_sortie_son():
            return
        self.mpv.audio_device = nom
        self._sortie_son = nom
        self.sortieSonChanged.emit()

    @Slot()
    def essayerSon(self) -> None:
        """Joue une courte note sur la sortie choisie, au volume en cours.

        Un second mpv, sans image, la joue : la passer par le lecteur principal ouvrirait l'écran de lecture.
        Il est créé au premier essai seulement et arrêté avec le lecteur (voir _finir).
        """
        if self._mpv_essai is None:
            self._mpv_essai = mpv.MPV(vid="no")
        self._mpv_essai.audio_device = self._get_sortie_son()
        self._mpv_essai.volume = self.mpv.volume or 0
        self._mpv_essai.play(NOTE_D_ESSAI)

    @Slot()
    def souffler(self) -> None:
        """Fait entendre le souffle de la neige, au volume en cours ; rien si le son est coupé.

        Le souffle a son propre mpv, gardé en pause entre deux zappings rapprochés : la sortie son reste ouverte
        et le souffle part sans retard. Le créer à chaque fois le ferait arriver après la neige. Après une minute
        sans zapping il est arrêté (voir REPOS_DU_SOUFFLE_MS) : seul le premier zapping d'une série attend.
        """
        if self.mpv.mute:
            return
        self._repos_du_souffle.stop()
        if self._mpv_souffle is None:
            self._mpv_souffle = mpv.MPV(vid="no", pause=True)
            self._mpv_souffle.play(SOUFFLE_DE_NEIGE)
        sortie = self._get_sortie_son()
        if self._mpv_souffle.audio_device != sortie:
            self._mpv_souffle.audio_device = sortie
        self._mpv_souffle.volume = self.mpv.volume or 0
        self._mpv_souffle.pause = False

    @Slot()
    def taireSouffle(self) -> None:
        if self._mpv_souffle is not None:
            self._mpv_souffle.pause = True
            self._repos_du_souffle.start()

    @Slot()
    def _arreter_souffle(self) -> None:
        if self._mpv_souffle is not None and not self.arrete_proprement:
            self._mpv_souffle.terminate()
            self._mpv_souffle = None

    # --- Fond sonore du Guide ---
    # Un mpv à part, sans image : le lecteur principal garde son état (titre, reprise, journal des lectures),
    # et ouvrir une chaîne depuis le Guide n'a rien à défaire. Rien n'est noté pour la reprise ni compté comme écouté.

    @Slot("QStringList")
    def jouerFond(self, chemins: list[str]) -> None:
        """Joue ces morceaux en boucle, à une part du volume de Mire ; rien si la liste est vide."""
        if not chemins:
            return
        if self._mpv_fond is None:
            self._mpv_fond = mpv.MPV(vid="no", loop_playlist="inf")
            # Rappel dans le fil de mpv : il ne fait que transmettre le rang au fil d'interface.
            self._mpv_fond.observe_property("playlist-pos", lambda _nom, rang: self._fond_rang_recu.emit(-1 if rang is None else int(rang)))
        self._mpv_fond.audio_device = self._get_sortie_son()
        self._accorder_fond()
        retenus = chemins[:FOND_MORCEAUX_MAX]
        self._mpv_fond.command("loadfile", retenus[0], "replace")
        for chemin in retenus[1:]:
            self._mpv_fond.command("loadfile", chemin, "append")
        self._mpv_fond.pause = False

    @Slot()
    def taireFond(self) -> None:
        if self._mpv_fond is not None:
            self._mpv_fond.command("stop")
        self._noter_fond_rang(-1)

    def _accorder_fond(self) -> None:
        if self._mpv_fond is None:
            return
        self._mpv_fond.volume = (self.mpv.volume or 0) * PART_VOLUME_FOND
        self._mpv_fond.mute = bool(self.mpv.mute)

    def _noter_fond_rang(self, rang: int) -> None:
        if rang != self._fond_rang:
            self._fond_rang = rang
            self.fondRangChanged.emit()

    @Property(int, notify=fondRangChanged)
    def fondRang(self) -> int:
        """Rang, dans la liste passée à jouerFond, du morceau qu'on entend ; -1 quand le fond se tait."""
        return self._fond_rang

    @Slot()
    def _verifier_image_et_son(self) -> None:
        """Vérifie qu'une image et du son sortent vraiment ; essaie les autres pistes son sinon."""
        if not self._chemin:
            return
        pistes = self.mpv.track_list or []
        a_du_son = any(p["type"] == "audio" for p in pistes)
        a_de_l_image = any(p["type"] == "video" and not p.get("albumart") for p in pistes)
        # Image nettement moins large qu'un écran 16/9 (4/3, vidéo de téléphone) : l'interface peut proposer de remplir.
        proportion = (self.mpv.video_params or {}).get("aspect") or 0
        etroite = a_de_l_image and 0 < proportion < PROPORTION_ETROITE
        if etroite != self._image_etroite:
            self._image_etroite = etroite
            self.cheminChanged.emit()
        if a_de_l_image and not self.mpv.video_params:
            codec = next((p.get("codec") for p in pistes if p["type"] == "video"), "inconnu")
            self.alerte.emit(f"L'image de ce fichier n'a pas pu être décodée (format {codec}). Le son continue.")
        if a_du_son and not self.mpv.audio_params:
            if self._pistes_son_a_essayer:
                # Une piste illisible ne doit pas rendre le film muet : on passe à la suivante.
                self.mpv.aid = self._pistes_son_a_essayer.pop(0)
                self._minuterie_verification.start()
                return
            codec = next((p.get("codec") for p in pistes if p["type"] == "audio"), "inconnu")
            self.alerte.emit(f"Le son de ce fichier n'a pas pu être décodé (format {codec}).")

    @Slot()
    def _signaler_echec(self) -> None:
        if self._chemin:
            self.echec.emit()

    @Slot()
    def _enregistrer_position(self) -> None:
        if self._charge and self._garde_trace and self._chemin and self._duree > 0 and not self._en_pause:
            self.a_enregistrer.emit(self._chemin, self._position, self._duree)

    # --- Commandes offertes à l'interface ---

    @Slot(str, float)
    def ouvrir(self, chemin: str, reprise_s: float) -> None:
        """Lit un fichier, à partir de reprise_s secondes."""
        self._enregistrer_position()
        self._oublier_le_titre()
        self._chemin, self._reprise_s = chemin, reprise_s
        self._position = reprise_s
        self.cheminChanged.emit()
        if self.contexte_rendu is None:
            self._ouverture_en_attente = True
            return
        self._ouvrir_maintenant()

    def _oublier_le_titre(self) -> None:
        """Efface la durée du titre qui s'en va. Sans cela, une note de position tombée avant que mpv donne
        la durée du titre suivant écrirait en base le nouveau chemin avec l'ancienne durée, et le marquerait
        « vu » à tort (un clip de 5 min suivi d'un film repris à 4 min 50)."""
        self._charge = False
        self._duree = 0.0
        self.dureeChanged.emit()

    @Slot()
    def _ouvrir_en_attente(self) -> None:
        if self._ouverture_en_attente:
            self._ouverture_en_attente = False
            self._ouvrir_maintenant()

    def _ouvrir_maintenant(self) -> None:
        # La vitesse ne vaut que pour le titre où elle a été choisie.
        self._vitesse = VITESSE_NORMALE
        self.mpv.speed = VITESSE_NORMALE
        self.vitesseChanged.emit()
        self.mpv["start"] = f"{self._reprise_s:.1f}" if self._reprise_s > 0 else "none"
        self.mpv.play(self._chemin)
        # Après le chargement demandé, pas avant : avec keep-open, un titre arrivé au bout laisse mpv en pause
        # interne (la propriété « pause » se lit pourtant « non ») et le titre suivant démarrait figé à 0:00.
        # Remettre la pause à non avant le chargement ne suffit pas (vérifié sur mpv seul le 2026-12-16).
        self.mpv.pause = False

    @Slot()
    def basculerPause(self) -> None:
        if self._chemin:
            self.mpv.pause = not self._en_pause

    @Slot(float)
    def allerA(self, secondes: float) -> None:
        if self._chemin and self._duree > 0:
            self.mpv.seek(max(0.0, min(secondes, self._duree - 1)), "absolute")

    @Slot(bool)
    def garderTrace(self, oui: bool) -> None:
        """Dit si la position du titre en cours doit être notée pour la reprise."""
        self._garde_trace = oui

    @Slot(float)
    def sauter(self, secondes: float) -> None:
        self.allerA(self._position + secondes)

    @Slot()
    def arreter(self) -> None:
        """Arrête la lecture en notant la position de reprise."""
        if not self._chemin:
            return
        if self._charge and self._duree > 0 and self._garde_trace:
            self.a_enregistrer.emit(self._chemin, self._position, self._duree)
        self._minuterie_verification.stop()
        self._oublier_le_titre()
        self._chemin = ""
        self.mpv.stop()
        self.cheminChanged.emit()

    @Slot(int)
    def changerVolume(self, pas: int) -> None:
        """Monte ou baisse le son de ce nombre de points, entre 0 et 100 ; monter le son le rétablit s'il était coupé."""
        self.mpv.volume = max(0, min(VOLUME_MAX, round(self.mpv.volume or 0) + pas))
        if pas > 0:
            self.mpv.mute = False
        self.sonChanged.emit()

    @Slot(int)
    def reglerVolume(self, volume: int) -> None:
        """Pose le volume gardé pour cette sortie audio (voir reglages.volumeSon), au lancement."""
        self.mpv.volume = max(0, min(VOLUME_MAX, volume))
        self.sonChanged.emit()

    @Slot()
    def basculerMuet(self) -> None:
        self.mpv.mute = not self.mpv.mute
        self.sonChanged.emit()

    def _annoncer_piste(self, genre: str, propriete: str) -> None:
        """Dit quelle langue vient d'être choisie à la main, pour que l'interface la retienne (voir Reglages.pistesDeSerie)."""
        numero = self.mpv[propriete]
        if not numero or numero == "no":
            self.pisteChoisie.emit(genre, SANS_PISTE)
            return
        du_genre = [p for p in self.mpv.track_list or [] if p["type"] == ("audio" if genre == "son" else "sub")]
        rang = next((r for r, p in enumerate(du_genre, start=1) if p["id"] == numero), 0)
        if not rang:
            return
        # Sans langue écrite dans le fichier, on retient le rang de la piste : dans une série, les épisodes
        # rangent presque toujours leurs pistes dans le même ordre.
        langue = str(du_genre[rang - 1].get("lang") or "").lower()
        self.pisteChoisie.emit(genre, langue if langue not in ("", "und") else f"{MARQUE_DE_RANG}{rang}")

    @Slot()
    def pisteSonSuivante(self) -> None:
        self.mpv.command("cycle", "aid")
        self._annoncer_piste("son", "aid")

    @Slot()
    def sousTitresSuivants(self) -> None:
        self.mpv.command("cycle", "sid")
        self._annoncer_piste("st", "sid")

    @Slot(int)
    def choisirPisteSon(self, numero: int) -> None:
        self.mpv["aid"] = numero
        self._annoncer_piste("son", "aid")

    @Slot(int)
    def choisirSousTitres(self, numero: int) -> None:
        """Affiche cette piste de sous-titres ; 0 les éteint."""
        # La même piste en haut et en bas n'aurait pas de sens : le deuxième sous-titre lui cède la place.
        if numero and self.mpv["secondary-sid"] == numero:
            self.choisirSecondSousTitre(0)
        self.mpv["sid"] = numero or "no"
        self._annoncer_piste("st", "sid")

    @Slot(int)
    def choisirSecondSousTitre(self, numero: int) -> None:
        """Affiche une deuxième piste de sous-titres en haut de l'image ; 0 l'éteint."""
        if numero and self.mpv["sid"] == numero:
            return
        self.mpv["secondary-sid"] = numero or "no"
        self._annoncer_piste("st2", "secondary-sid")

    @Slot("QVariantMap")
    def vouloirPistes(self, langues: dict) -> None:
        """Langues à reprendre au prochain titre ouvert : {son, st, st2}. Vide : le choix ordinaire."""
        self._pistes_voulues = dict(langues or {})

    @Slot(float)
    def reglerVitesse(self, vitesse: float) -> None:
        self._vitesse = vitesse
        self.mpv.speed = vitesse
        self.vitesseChanged.emit()

    # --- État exposé à l'interface ---

    position = Property(float, lambda self: self._position, notify=positionChanged)
    volume = Property(int, lambda self: round(self.mpv.volume or 0), notify=sonChanged)
    muet = Property(bool, lambda self: bool(self.mpv.mute), notify=sonChanged)
    duree = Property(float, lambda self: self._duree, notify=dureeChanged)
    vitesse = Property(float, lambda self: self._vitesse, notify=vitesseChanged)
    enPause = Property(bool, lambda self: self._en_pause, notify=enPauseChanged)
    chemin = Property(str, lambda self: self._chemin, notify=cheminChanged)
    pistesSon = Property("QVariantList", lambda self: self._pistes_son, notify=pistesChanged)
    sousTitres = Property("QVariantList", lambda self: self._sous_titres, notify=pistesChanged)
    niveaux = Property("QVariantList", lambda self: self._niveaux, notify=niveauxChanged)

    def _get_generique_du_fichier(self) -> dict:
        """Le générique de début d'après les chapitres du fichier : {debut, fin} en secondes, vide s'il n'y en a pas."""
        trouve = generiques.depuis_chapitres(self._chapitres, self._duree) if self._chemin else None
        return {"debut": trouve[0], "fin": trouve[1]} if trouve else {}

    generiqueDuFichier = Property("QVariantMap", _get_generique_du_fichier, notify=chapitresChanged)

    # --- Fermeture ---

    # Ordre imposé par mpv : son contexte de dessin doit être libéré dans le fil de rendu, contexte OpenGL
    # actif, AVANT l'arrêt de mpv (sinon plantage 0xC0000409, constaté). D'où trois temps :
    #   1. l'interface annonce la fermeture (preparerFermeture) et laisse Qt défaire sa scène ;
    #   2. Qt prévient depuis le fil de rendu (sceneGraphInvalidated), où liberer_rendu rend le contexte ;
    #   3. de retour dans le fil d'interface, _finir arrête mpv et émet « ferme ».

    @Slot()
    def preparerFermeture(self) -> None:
        """La fenêtre se ferme : la prochaine scène défaite par Qt est la dernière."""
        self._fermeture_demandee = True
        # Par défaut Qt garde sa scène quand la fenêtre se cache : on lui demande de la défaire.
        if self.window() is not None:
            self.window().setPersistentSceneGraph(False)

    def liberer_rendu(self) -> None:
        """Appelé dans le fil de rendu quand Qt défait sa scène. Sans effet hors fermeture."""
        # Qt défait aussi sa scène quand la carte graphique se réinitialise : là, la lecture doit survivre.
        if not self._fermeture_demandee:
            return
        if self.contexte_rendu is not None:
            self.contexte_rendu.free()
            self.contexte_rendu = None
        self._rendu_libere.emit()

    @Slot()
    def _finir(self) -> None:
        if self.arrete_proprement:
            return
        if self._mpv_essai is not None:
            self._mpv_essai.terminate()
        self._repos_du_souffle.stop()
        if self._mpv_souffle is not None:
            self._mpv_souffle.terminate()
            self._mpv_souffle = None
        if self._mpv_fond is not None:
            self._mpv_fond.terminate()
        self.mpv.terminate()
        self.arrete_proprement = True
        self.ferme.emit()
