// Fenêtre principale de Mire : rail des rayons, vues (accueil, rayon, playlists, recherche),
// barre de lecture, lecteur vidéo plein cadre. La vidéo mpv est dessinée sous l'interface.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import Mire
import "logique.js" as Logique

ApplicationWindow {
    id: fenetre
    // En premier : dès que cet enfant existe, l'ouverture se montre et joue pendant que le reste se construit
    // (voir allumage.py). Rien ne doit être déclaré avant lui.
    Amorce { id: amorce }
    width: 1440
    height: 900
    Binding { target: Jetons; property: "hauteurFenetre"; value: fenetre.height }
    // En dessous, le rail, la grille et la barre de lecture ne tiennent plus côte à côte.
    minimumWidth: 960
    minimumHeight: 600
    visible: true
    title: "Mire"
    // Ce que Mire fait en fond, en une ligne ("" si rien) : parcours, images, écoute des génériques, puis fiches en ligne.
    property int activiteRelue: 0
    Connections { target: bibliotheque; function onActiviteChanged() { fenetre.activiteRelue++ } }

    // --- Télécommande sur téléphone (telecommande.py). Les flèches arrivent ensuite comme de vraies touches. ---
    readonly property int pasVolume: 5
    readonly property var actionsDeTouches: ["haut", "bas", "gauche", "droite", "ok", "retour", "menu"]
    Connections {
        target: telecommande
        function onCommande(action, valeur) {
            // Les flèches ne mènent le focus qu'en mode canapé : qui pilote au téléphone est dans le canapé.
            if (fenetre.actionsDeTouches.includes(action)) { if (!Jetons.canape) Jetons.canape = true }
            else if (action === "accueil") { if (fenetre.videoOuverte) fenetre.arreterLecture(); fenetre.aller("accueil") }
            else if (action === "lecture") lecteur.basculerPause()
            else if (action === "reculer") lecteur.sauter(-fenetre.sautArriere)
            else if (action === "avancer") lecteur.sauter(fenetre.sautAvant)
            // Le fil d'avancement du téléphone. Rien en lecture ou radio (sans durée) : le lecteur ne fait rien, et il s'arrête avant la fin du titre.
            else if (action === "aller_a") lecteur.allerDuTelephone(parseFloat(valeur) || 0)
            else if (action === "son_moins") lecteur.changerVolume(-fenetre.pasVolume)
            else if (action === "son_plus") lecteur.changerVolume(fenetre.pasVolume)
            else if (action === "muet") lecteur.basculerMuet()
            else if (action === "piste_son") lecteur.pisteSonSuivante()
            else if (action === "sous_titres") lecteur.sousTitresSuivants()
            else if (action === "generique" && fenetre.dansGenerique) fenetre.passerGenerique()
            // Les Chaînes sont cachées au profil enfant : le téléphone ne les ouvre pas non plus.
            else if (action === "chaine") { if (!fenetre.profilEnfant) fenetre.ouvrirChaine(parseInt(valeur) || 0, -1) }
            else if (action === "soiree") fenetre.soiree = !fenetre.soiree
            // « Fin des programmes après ce titre » : la touche du téléphone pose ou retire l'arrêt après le titre en cours.
            else if (action === "fin_programmes") { if (fenetre.videoOuverte || lecteur.chemin !== "") fenetre.titresAvantFin = fenetre.titresAvantFin > 0 ? 0 : 1 }
            else if (action === "suite") fenetre.mettreALaSuite(valeur)
            else if (action === "suite_monter") fenetre.monterDansLaSuite(parseInt(valeur))
            else if (action === "suite_retirer") fenetre.retirerDeLaSuite(parseInt(valeur))
            // Le téléphone renvoie l'identifiant reçu de la recherche : on ne lit que ce que la bibliothèque connaît.
            // « permis » et non « infos » : un titre d'un rayon interdit au profil en cours est connu, mais ne se lit pas.
            else if (action === "lire" && bibliotheque.permis(valeur)) fenetre.lire([valeur], 0)
            fenetre.publierEtat()
        }
    }
    function publierEtat() {
        const son = lecteur.pistesSon.find(p => p.choisie), texte = lecteur.sousTitres.find(p => p.choisie)
        telecommande.publier({
            titre: enCours.titre || "", sousTitre: enCours.sousTitre || "", enLecture: lecteur.chemin !== "", enPause: lecteur.enPause,
            position: lecteur.position, duree: lecteur.duree, dansGenerique: dansGenerique, muet: lecteur.muet, volume: lecteur.volume, chaine: chaineSuivie.numero || 0, soiree: soiree, aSuivre: aSuivre.length, finProgrammes: titresAvantFin,
            pisteSon: son ? son.libelle : "", sousTitres: texte ? texte.libelle : lecteur.sousTitres.length > 0 ? qsTr("Sous-titres : aucun") : ""
        })
    }
    // Le téléphone relit l'état chaque seconde : inutile de le publier plus souvent, ni quand le serveur est éteint.
    Timer { interval: 1000; repeat: true; running: telecommande.actif; triggeredOnStart: true; onTriggered: fenetre.publierEtat() }
    Connections { target: fiches; function onAvance() { fenetre.activiteRelue++ } }
    readonly property string activite: {
        activiteRelue
        const travail = bibliotheque.activite()
        if (travail !== "") return travail
        const reste = fiches.restant()
        return reste > 0 ? qsTr("Fiches en ligne : encore %n titre(s)", "", reste) : ""
    }
    color: "#000000"

    // Menus et champs de Qt aux couleurs de l'habillage.
    palette.window: Jetons.surface
    palette.windowText: Jetons.texte
    palette.base: Jetons.surface
    palette.text: Jetons.texte
    palette.button: Jetons.surface
    palette.buttonText: Jetons.texte
    palette.highlight: Jetons.crete
    palette.highlightedText: Jetons.fond
    palette.placeholderText: Jetons.texte2
    palette.light: Jetons.surface2
    palette.midlight: Jetons.surface2
    palette.mid: Jetons.trait
    palette.dark: Jetons.trait

    // --- Nouveaux fichiers : on regarde quand la fenêtre revient devant, puis de loin en loin tant qu'elle y reste ---
    readonly property int periodeActualisation: 5 * 60 * 1000       // millisecondes
    onActiveChanged: if (active) bibliotheque.actualiser()
    Timer { interval: fenetre.periodeActualisation; repeat: true; running: fenetre.active && !fenetre.videoOuverte; onTriggered: bibliotheque.actualiser() }

    // --- Navigation ---
    property string vue: "accueil"       // clé d'un rayon de Jetons.rayons
    readonly property var rayonCourant: Jetons.rayon(vue)
    // La barre de la mire qui s'allume : celle du rayon, ou celle dont une catégorie reprend l'encre.
    readonly property int rangRayon: rayonCourant.perso ? rayonCourant.rangEncre : Jetons.rayons.findIndex(r => r.cle === vue)
    // Vidéos perso : en frise (années, mois, moments) ou en grille. Le choix est gardé d'un lancement à l'autre.
    property string affichagePerso: reglages.valeur("affichage_perso")
    readonly property bool enFrise: vue === "Vidéos perso" && affichagePerso === "frise" && !sansFicheOuverte && ficheOuverte === ""
    function afficherPerso(mode) { affichagePerso = mode; reglages.regler("affichage_perso", mode); pageRayon.frisePerso.relire() }
    readonly property bool vueRayon: ["Films", "Séries", "Vidéos perso", "Musique"].includes(vue) || rayonCourant.perso === true

    // --- Catégories personnelles et ordre de la colonne de gauche (voir categories.py) ---
    property string cibleDepot: ""       // pendant qu'on glisse une entrée : la clé de celle devant laquelle elle tomberait
    readonly property string finDuRail: "fin"
    function relireRail() { Jetons.personnels = bibliotheque.categories(); Jetons.ordre = bibliotheque.ordreRail() }
    Connections { target: bibliotheque; function onCategoriesChanged() { fenetre.relireRail() } }
    // Où tomberait l'entrée glissée : devant la première entrée dont le milieu est plus bas que le sien.
    function entreeSousLaGlissee(glissee) {
        for (let i = 0; i < rail.rayonsRail.count; i++) {
            const autre = rail.rayonsRail.itemAt(i)
            if (autre !== glissee && autre.y + autre.height / 2 > glissee.y + glissee.height / 2) return autre.modelData.cle
        }
        return finDuRail
    }
    function deposerEntree(cle, devant) {
        const cles = Jetons.rail.map(r => r.cle).filter(c => c !== cle)
        cles.splice(devant === finDuRail ? cles.length : cles.indexOf(devant), 0, cle)
        cibleDepot = ""
        // Même sans changement, l'ordre est reposé : la colonne se redessine et l'entrée lâchée reprend sa place.
        bibliotheque.rangerRail(cles)
    }
    // Au clavier : Ctrl+Haut et Ctrl+Bas déplacent l'entrée qui a le focus.
    function deplacerEntree(cle, pas) {
        const cles = Jetons.rail.map(r => r.cle)
        const rang = cles.indexOf(cle), cible = rang + pas
        if (cible < 0 || cible >= cles.length) return
        cles.splice(rang, 1)
        cles.splice(cible, 0, cle)
        bibliotheque.rangerRail(cles)
        Qt.callLater(() => { const entree = rail.rayonsRail.itemAt(cible); if (entree) entree.forceActiveFocus() })
    }
    property string refusCategorie: ""   // pourquoi le nom proposé est refusé
    function creerCategorie(nom) {
        refusCategorie = bibliotheque.creerCategorie(nom)
        if (refusCategorie !== "") return
        rail.saisieCategorie.text = ""
        // Refermé au tour suivant : la touche Entrée remonte encore jusqu'à l'entrée « + Catégorie », qui rouvrirait le champ.
        Qt.callLater(() => rail.entreeCategorie.saisieOuverte = false)
        aller(nom.trim().split(/\s+/).join(" "))
    }
    function renommerCategorie(nom) {
        pageRayon.barreFiltres.refus = bibliotheque.renommerCategorie(vue, nom)
        if (pageRayon.barreFiltres.refus !== "") return
        pageRayon.barreFiltres.renommage = false
        aller(nom.trim().split(/\s+/).join(" "))
        // Le champ qui portait le focus vient de disparaître : la télécommande repart de la catégorie renommée.
        if (Jetons.canape) Qt.callLater(focusRail)
    }
    readonly property real marge: Jetons.canape ? width * 0.05 : 2.2 * Jetons.u   // zone sûre de 5 % sur une télé
    readonly property real margeV: Jetons.canape ? height * 0.05 : 1.4 * Jetons.u

    property int rangSerieOuverte: 0     // place de cette série dans la liste des séries : Retour y ramène le focus
    property string serieOuverte: ""     // série dont on regarde les épisodes, dans le rayon Séries
    // Ce que l'en-tête de la série ouverte affiche (voir bibliotheque.ficheSerie) ; relu quand une fiche en ligne arrive.
    property var serieDecrite: ({})
    onSerieOuverteChanged: serieDecrite = serieOuverte ? bibliotheque.ficheSerie(serieOuverte) : ({})
    // Saga dont on regarde les films, dans un rayon de films (identifiant TMDB ; 0 : aucune). Le rayon reste le même.
    property int sagaOuverte: 0
    property int rangSagaOuverte: 0      // place de sa carte dans le rayon : Retour y ramène le focus
    // Ce que l'en-tête de la saga ouverte affiche (voir bibliotheque.ficheSaga) ; relu quand un film change d'état.
    property var sagaDecrite: ({})
    onSagaOuverteChanged: sagaDecrite = sagaOuverte ? bibliotheque.ficheSaga(sagaOuverte) : ({})
    function fermerSaga() {
        const rang = rangSagaOuverte
        aller(vue)
        // La grille se recharge : la carte de la saga n'est sélectionnable qu'au tour suivant.
        Qt.callLater(() => { pageRayon.grille.currentIndex = Math.min(rang, pageRayon.grille.count - 1); if (Jetons.canape) entrerContenu() })
    }
    // Album dont on regarde les pistes, dans le rayon Musique (carte « album:<dossier> », voir albums.py).
    property string albumOuvert: ""
    property int rangAlbumOuvert: 0      // place de sa carte dans le rayon : Retour y ramène le focus
    property var albumDecrit: ({})
    onAlbumOuvertChanged: albumDecrit = albumOuvert ? bibliotheque.ficheAlbum(albumOuvert) : ({})
    function fermerAlbum() {
        const rang = rangAlbumOuvert
        aller(vue)
        Qt.callLater(() => { pageRayon.grille.currentIndex = Math.min(rang, pageRayon.grille.count - 1); if (Jetons.canape) entrerContenu() })
    }
    // L'album entier dans l'ordre du disque, ou mêlé.
    function lireAlbum(melange) {
        const chemins = bibliotheque.cheminsRayon()
        if (melange) for (let i = chemins.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [chemins[i], chemins[j]] = [chemins[j], chemins[i]] }
        lire(chemins, 0)
    }
    // Ce que Haut atteint au-dessus de la grille du rayon Musique : la rangée des stations, ou « Lire l'album ».
    function enTeteMusiqueVisible() {
        const enTete = pageRayon.grille.headerItem
        if (!enTete || !enTete.enMusique) return null
        const musique = enTete.enTeteMusique
        return musique.enAlbum ? musique.boutonLireAlbum : musique.rangee.visible ? musique.rangee : null
    }
    function monterDuContenu() { pageRayon.monterDuContenu() }
    // Lit la saga ouverte à partir du premier film pas encore vu ; les suivants s'enchaînent.
    function lireSaga() { lire(bibliotheque.cheminsRayon(), sagaDecrite.rangSuivant || 0) }
    property string ficheOuverte: ""     // chemin du film dont on regarde la page (voir FicheTitre.qml)
    property int fichesRestantes: fiches.restant()      // fiches en ligne encore à chercher (voir fiches.py)
    property int rangFiche: 0            // sa place dans le rayon, pour que la lecture enchaîne sur les suivants
    property bool sansFicheOuverte: false               // page des titres non reconnus (voir PageSansFiche.qml)
    property int fichesArrivees: 0                      // avance à chaque rafale de fiches : le compte ci-dessous se refait
    readonly property int nombreSansFiche: { fichesArrivees; return rayonCourant.perso === true ? bibliotheque.titresSansFicheDe(vue).length : 0 }
    // Le rayon et l'onglet où ramène « ‹ », tels qu'on les lit : « Films », « Films, Animation ».
    // « courant » : l'onglet qui porte le nom du rayon (voir familles.py).
    readonly property string nomDuRetour: {
        const ici = pageRayon.onglets.liste.find(o => o.cle === pageRayon.onglets.ouvert)
        return rayonCourant.nom + (ici && ici.cle !== "courant" ? ", " + ici.nom : "")
    }

    function aller(cle) {
        // Un profil enfant ne va ni aux Réglages ni aux Chaînes, quel que soit le chemin qui y mène.
        if (profilEnfant && (cle === "reglages" || cle === "chaines")) return
        vue = cle
        attente = ({})
        serieOuverte = ""
        sagaOuverte = 0
        albumOuvert = ""
        retourAccueil = null
        ficheOuverte = ""
        sansFicheOuverte = false
        if (vueRayon) bibliotheque.montrerRayon(cle)
        else if (cle === "recherche") bibliotheque.chercher(outils.champ.text)
    }

    // --- Lecture : une file de chemins, lue dans l'ordre ---
    property var file: []
    property int rangFile: -1
    property var enCours: ({})
    property bool videoOuverte: false
    property string messageAlerte: ""
    property bool panneLecture: false         // le titre lancé n'a pas pu être ouvert : la mire de service le dit

    // dUneTraite : la file se lit jusqu'au bout quel que soit le réglage « Enchaîner » (un moment des vidéos perso).
    property bool dUneTraite: false
    // position : voir lancer. Zéro pour « Depuis le début » de la page d'un titre.
    function lire(chemins, rang, traite, position) {
        if (!chemins.length) return
        dUneTraite = traite === true
        // Ouvrir un titre par les voies ordinaires fait quitter la chaîne suivie.
        chaineSuivie = ({})
        extraitsLus = []
        file = chemins
        rangFile = rang
        lancer(position)
    }
    // position : où prendre le titre, en secondes ; sans elle, le réglage « Reprise » décide.
    function lancer(position) {
        retirerAnnonceEpisode()
        attente = ({})      // tout titre lancé, d'où qu'il vienne, met fin à l'attente du rendez-vous
        guideOuvert = false     // et au Guide (un titre lancé du téléphone ne joue pas dessous)
        // Et rallume l'écran : un titre lancé du téléphone ne doit pas jouer sous la mire de fin ou dans le noir.
        finAffichee = false
        eteint = false
        enCours = decrireTitre(file[rangFile])
        videoOuverte = enCours.genre === "video"
        propositionTraitee = false
        repereSaison = bibliotheque.generique(enCours.chemin)
        repereEpisode = bibliotheque.generiqueEpisode(enCours.chemin)
        debutMarque = -1
        debutExtrait = -1
        extraitArme = false
        const extrait = extraitEnCours()
        appliquerReglages()
        // Les pistes choisies à la main dans un épisode valent pour toute la série.
        lecteur.vouloirPistes(enCours.serie ? reglages.pistesDeSerie(enCours.serie) : ({}))
        lecteur.ouvrir(enCours.chemin, extrait ? extrait.debut : position !== undefined ? position : reglages.valeur("reprise") === "debut" ? 0 : enCours.reprise)
        // Un titre pris en cours de route sur une chaîne ne laisse pas de trace : zapper ne doit ni
        // remplir « Reprendre » ni marquer des films comme vus. Posé après l'ouverture, car celle-ci
        // note d'abord la position du titre précédent, selon la règle qui valait pour lui.
        // Un extrait non plus : revoir une scène ne doit pas déplacer le point de reprise du film.
        // Ni un fichier que la bibliothèque ne connaît pas : il n'y a nulle part où noter sa position.
        lecteur.garderTrace(chaineSuivie.enDirect !== true && !extrait && enCours.horsBibliotheque !== true)
        // « Depuis le début », ou le réglage « Repart du début » : l'ancienne reprise tient tant que le film n'a pas vraiment recommencé.
        lecteur.tenirReprise(enCours.reprise > 0 && (position === 0 || (position === undefined && reglages.valeur("reprise") === "debut")))
        habillage.montrer()
    }

    // --- Fichiers ouverts depuis le système : double-clic, « Ouvrir avec » (voir ouvrir_fichier.py) ---
    // Ceux qui attendent que Mire puisse les lire : elle est suspendue, ou demande qui regarde.
    property var fichiersEnAttente: []
    function decrireTitre(chemin) {
        const connu = bibliotheque.infos(chemin)
        return connu.chemin !== undefined ? connu : ouvreur.decrire(chemin)
    }
    Connections {
        target: ouvreur
        function onOuvrir(chemins) { fenetre.fichiersEnAttente = chemins; fenetre.ouvrirFichiers() }
        function onAjouter(chemins) {
            if (fenetre.fichiersEnAttente.length > 0) fenetre.fichiersEnAttente = fenetre.fichiersEnAttente.concat(chemins)
            else fenetre.ajouterFichiers(chemins)
        }
        function onAvertir(message) { fenetre.dire(message) }
    }
    function ouvrirFichiers() {
        if (fichiersEnAttente.length === 0) return
        if (amorce.ouverture) amorce.ouverture.fermer()
        // Le tour de départ se referme sans être tenu pour fait : il reviendra au prochain lancement ordinaire.
        departOuvert = false
        if (visiteOuverte) conduiteVisite.quitter()
        // Le blocage à distance passe avant tout. Et le titre se note au compte de quelqu'un : on attend de savoir de qui.
        if (suspendue || quiRegardeOuvert) return
        const demandes = fichiersEnAttente
        fichiersEnAttente = []
        const chemins = fichiersPermis(demandes)
        if (chemins.length === 0) return
        aideOuverte = false
        if (cartouche.ouverte) cartouche.fermer(true)
        if (nomPlaylist.ouverte) nomPlaylist.fermer()
        // Plusieurs : ils passent tous, quel que soit le réglage « Enchaîner ». Un seul : comme lancé depuis Mire.
        lire(chemins, 0, chemins.length > 1)
    }
    function ajouterFichiers(chemins) {
        const nouveaux = fichiersPermis(chemins).filter(chemin => !file.includes(chemin))
        if (nouveaux.length === 0) return
        if (lecteur.chemin === "") { lire(nouveaux, 0, nouveaux.length > 1); return }
        file = file.concat(nouveaux)
        dUneTraite = true
    }
    function fichiersPermis(chemins) {
        const permis = ouvreur.lisibles(chemins)
        if (permis.length < chemins.length)
            dire(Jetons.phrase(chemins.length > 1 ? qsTr("Le profil « %1 » ne peut pas lire tous ces fichiers.") : qsTr("Le profil « %1 » ne peut pas lire ce fichier."), profil.nom))
        return permis
    }
    onQuiRegardeOuvertChanged: if (!quiRegardeOuvert) Qt.callLater(ouvrirFichiers)

    // --- Extraits : un début et une fin marqués dans un titre (voir bibliotheque.py) ; aucun fichier n'est écrit ---
    property real debutExtrait: -1       // début de l'extrait en cours de marquage, en secondes ; négatif hors marquage
    // Les extraits en cours de lecture, dans l'ordre de la file ({ chemin, debut, fin }) ; vide hors lecture d'extraits.
    property var extraitsLus: []
    // Vrai une fois la lecture arrivée dans l'extrait : avant, la position est encore celle du titre précédent.
    property bool extraitArme: false
    function extraitEnCours() { return extraitsLus.length > 0 ? extraitsLus[rangFile] : undefined }
    function lireExtraits(liste, rang) {
        if (!liste.length) return
        dUneTraite = false
        chaineSuivie = ({})
        extraitsLus = liste
        file = liste.map(e => e.chemin)
        rangFile = rang
        lancer()
    }
    // Un seul bouton, deux temps : marquer le début, puis la fin.
    function marquerExtrait() {
        if (enCours.horsBibliotheque) { dire(qsTr("Un extrait se note sur un titre de votre bibliothèque. Ce fichier n'en fait pas partie.")); return }
        if (debutExtrait < 0) {
            debutExtrait = lecteur.position
            dire(Jetons.phrase(qsTr("Début de l'extrait noté à %1. Avancez jusqu'à sa fin, puis marquez-la."), Jetons.minutage(debutExtrait, lecteur.duree)))
            return
        }
        if (bibliotheque.noterExtrait(enCours.chemin, debutExtrait, lecteur.position))
            dire(Jetons.phrase(qsTr("Extrait noté de %1 à %2. Vous le retrouvez dans Playlists, sous « Extraits »."), Jetons.minutage(debutExtrait, lecteur.duree), Jetons.minutage(lecteur.position, lecteur.duree)))
        else dire(qsTr("Extrait refusé : la fin doit venir après le début. Recommencez par le début."))
        debutExtrait = -1
    }
    Connections {
        target: lecteur
        function onPositionChanged() {
            const extrait = fenetre.extraitEnCours()
            // « enCours » et non l'extrait : si le fichier est renommé pendant qu'il joue, l'extrait prend le nouveau nom, pas le lecteur.
            if (!extrait || lecteur.chemin !== fenetre.enCours.chemin) return
            if (!fenetre.extraitArme) fenetre.extraitArme = lecteur.position >= extrait.debut - 1 && lecteur.position < extrait.fin
            else if (lecteur.position >= extrait.fin) fenetre.finDeTitre()
        }
    }

    // --- Générique : ce qui est noté pour l'épisode (marqué à la main ou trouvé par le son), puis les chapitres
    // du fichier, puis le repère de la saison (voir bibliotheque.py) ---
    property var repereSaison: ({})
    property var repereEpisode: ({})
    readonly property bool aUnRepere: repereEpisode.fin !== undefined || repereSaison.fin !== undefined
    property real debutMarque: -1        // début du générique en cours de marquage, en secondes ; négatif hors marquage
    readonly property bool estEpisode: !!enCours.serie
    Connections {
        target: lecteur
        function onPisteChoisie(genre, langue) { if (fenetre.enCours.serie) reglages.reglerPisteDeSerie(fenetre.enCours.serie, genre, langue) }
    }
    readonly property var generique: repereEpisode.fin !== undefined ? repereEpisode : lecteur.generiqueDuFichier.fin !== undefined ? lecteur.generiqueDuFichier : repereSaison
    // La dernière seconde est exclue : le bouton ne doit pas clignoter au moment où l'on arrive à la fin.
    readonly property bool dansGenerique: videoOuverte && generique.fin !== undefined && lecteur.position >= generique.debut && lecteur.position < generique.fin - 1
    function dire(message) { messageAlerte = message; effacerAlerte.restart() }
    // Disque plein : chaque reprise, chaque réglage est refusé. Le dire une fois suffit, le répéter toutes les cinq secondes gênerait.
    property bool refusDit: false
    function direRefus() {
        if (refusDit) return
        refusDit = true
        dire(qsTr("Mire n'arrive plus à enregistrer : le disque est peut-être plein ou protégé. Libérez de la place, sinon vos reprises et vos réglages seront perdus à la fermeture."))
    }
    Connections { target: bibliotheque; function onEnregistrementImpossible() { fenetre.direRefus() } }
    Connections { target: reglages; function onEnregistrementImpossible() { fenetre.direRefus() } }
    function passerGenerique() {
        lecteur.allerA(generique.fin)
        habillage.montrer()
    }
    // Un seul bouton, trois temps : marquer le début, marquer la fin, puis oublier le repère.
    function marquerGenerique() {
        if (aUnRepere) {
            const trouveParLeSon = repereEpisode.origine === "son"
            bibliotheque.oublierGenerique(enCours.chemin)
            repereSaison = bibliotheque.generique(enCours.chemin)
            repereEpisode = ({})
            dire(trouveParLeSon ? qsTr("Générique oublié pour cet épisode.") : qsTr("Repère du générique oublié pour cette saison."))
        } else if (debutMarque < 0) {
            debutMarque = lecteur.position
            dire(Jetons.phrase(qsTr("Début du générique noté à %1. Avancez jusqu'à sa fin, puis marquez-la."), Jetons.minutage(debutMarque, lecteur.duree)))
        } else {
            if (bibliotheque.marquerGenerique(enCours.chemin, debutMarque, lecteur.position)) {
                repereSaison = bibliotheque.generique(enCours.chemin)
                repereEpisode = bibliotheque.generiqueEpisode(enCours.chemin)
                dire(Jetons.phrase(qsTr("Générique noté de %1 à %2, pour toute la saison %3."), Jetons.minutage(repereSaison.debut, lecteur.duree), Jetons.minutage(repereSaison.fin, lecteur.duree), enCours.saison))
            } else dire(qsTr("Repère refusé : un générique dure entre 15 secondes et 4 minutes. Recommencez par le début."))
            debutMarque = -1
        }
    }

    // --- Chaînes : la chaîne suivie dans le lecteur (voir chaines.py) ---
    // Vide hors chaîne. Sinon la description rendue par chaines.lecture : numéro, nom, encre, programme, suite.
    property var chaineSuivie: ({})
    readonly property bool enChaine: chaineSuivie.numero !== undefined
    // Une radio n'a ni image ni fil de lecture : les barres de mire battent avec son niveau, bande par bande.
    // La mesure n'est demandée au lecteur que pendant une radio (elle passe le son en stéréo).
    readonly property bool radioEnCours: lecteur.chemin !== "" && enCours.genre === "radio"
    // « Réduire les animations » du système : les barres restent au repos.
    readonly property var niveauxRadio: radioEnCours && !lecteur.enPause && !application.mouvementReduit ? lecteur.niveaux : []
    // L'écran « En écoute » fait battre les barres pour un morceau aussi. La mesure passe le son en stéréo : elle
    // n'est demandée que le temps de cet écran (ou d'une radio).
    readonly property bool mesureDuSon: radioEnCours || (enEcoute && enCours.genre === "audio")
    onMesureDuSonChanged: lecteur.mesurerNiveaux(mesureDuSon)
    readonly property var niveauxEcoute: mesureDuSon && !lecteur.enPause && !application.mouvementReduit ? lecteur.niveaux : []
    // debut négatif : on prend l'antenne en cours de route ; sinon le programme qui commence à cette minute, depuis le début.
    // fin : celle d'un bloc réuni de la page Chaînes (« 6 vidéos »), dont tous les programmes passent dans la file.
    function ouvrirChaine(numero, debut, fin) {
        const description = chaines.lecture(numero, debut, fin || 0)
        attente = ({})
        // Ouvrir une chaîne ferme le Guide, et avec lui son fond sonore.
        guideOuvert = false
        if (description.attente) {
            // Demandée du téléphone pendant la fin des programmes : l'écran d'attente ne reste pas dans le noir.
            finAffichee = false
            eteint = false
            // Rien à lire avant l'heure du film du soir : l'écran d'attente tient l'antenne (voir ecranAttente).
            arreterLecture()
            attente = description
            return
        }
        if (description.numero === undefined) {
            // Chaîne fermée à cette heure (heures d'antenne) : on quitte le lecteur en le disant.
            if (description.ferme) {
                if (enChaine) arreterLecture()
                dire(description.nom + " : " + description.ferme.charAt(0).toLowerCase() + description.ferme.slice(1) + ".")
            }
            return
        }
        chaineSuivie = description
        extraitsLus = []
        file = description.chemins
        rangFile = description.rang
        lancer(description.position)
        if (zappe && neigeAuZapping && videoOuverte) neigeZapping.partir()
    }
    // Vrai le temps d'un changement de chaîne aux touches : une chaîne ouverte depuis la grille arrive sans neige.
    property bool zappe: false
    readonly property bool neigeAuZapping: { reglages.version; return reglages.valeur("neige_zapping") === "oui" && !application.mouvementReduit }
    // Attente du rendez-vous du soir : la description rendue par chaines.lecture (chaîne, titre du film, début et fin
    // de l'attente en minutes, heure dite). Vide hors attente.
    property var attente: ({})
    readonly property bool enAttente: attente.chaine !== undefined
    function fermerAttente() {
        attente = ({})
        // Le focus était à l'écran d'attente, qui vient de disparaître : en Canapé il retourne à la page.
        Qt.callLater(rendreFocusALaPage)
    }
    function zapperDepuisAttente(pas) {
        const numero = chaines.voisineAvecGuide(attente.chaine, pas)
        if (numero === 0) ouvrirGuide()
        else if (numero !== attente.chaine) { zappe = true; ouvrirChaine(numero, -1); zappe = false }
    }
    // Haut et bas changent de chaîne, comme sur une télécommande. Le Guide (chaîne 0) se place avant la première.
    function zapper(pas) {
        const numero = chaines.voisineAvecGuide(chaineSuivie.numero, pas)
        if (numero === 0) { ouvrirGuide(); return }
        if (numero !== chaineSuivie.numero) { zappe = true; ouvrirChaine(numero, -1); zappe = false }
        habillage.montrer()
    }

    // --- Le Guide, chaîne 0 (voir LeGuide.qml et guide.py) : ne s'ouvre que sur un geste, jamais seul ---
    property bool guideOuvert: false
    function ouvrirGuide() {
        // Les chaînes sont fermées à un profil enfant : le Guide aussi.
        if (profilEnfant) return
        // Le Guide a son propre fond sonore : ce qui jouait s'arrête, comme en changeant de chaîne.
        arreterLecture()
        attente = ({})
        finAffichee = false
        eteint = false
        guideOuvert = true
    }
    function fermerGuide() {
        guideOuvert = false
        // Le focus était au Guide, qui vient de disparaître : en Canapé il retourne à la page.
        Qt.callLater(rendreFocusALaPage)
    }
    function zapperDepuisGuide(pas) {
        const numero = chaines.voisineAvecGuide(0, pas)
        if (numero > 0) { zappe = true; ouvrirChaine(numero, -1); zappe = false }
    }
    // --- Réglages : posés avant l'ouverture, puis à chaque changement pendant la lecture ---
    property bool propositionTraitee: false
    property bool compare: false         // vrai tant que le bouton de comparaison est tenu
    readonly property int sautArriere: { reglages.version; return reglages.valeur("saut_arriere") }
    readonly property int sautAvant: { reglages.version; return reglages.valeur("saut_avant") }
    // Soirée : voix relevées et écarts de volume resserrés, pour ne réveiller personne. Vaut pour la séance, pas pour un titre :
    // rien n'est enregistré, et le réglage « Dialogues » de chaque titre revient dès qu'on l'éteint.
    property bool soiree: false
    onSoireeChanged: appliquerReglages()
    function appliquerReglages() {
        if (!enCours.chemin) return
        const effectifs = reglages.effectifs(enCours.chemin, lecteur.sortieSon)
        if (soiree) effectifs.dialogues = "soiree"
        lecteur.appliquer(effectifs)
    }
    // --- File « À suivre » : des titres mis de côté pour passer après celui qui joue. Elle ne vit que le temps de la séance. ---
    property var aSuivre: []
    onASuivreChanged: telecommande.publierSuite(aSuivre)
    // --- Volume, au clavier et à la molette (la réglette est dans ReglageVolume.qml) ---
    readonly property bool railEnMain: { let e = activeFocusItem; while (e && e !== rail) e = e.parent; return e === rail }
    function changerVolume(sens) { lecteur.changerVolume(sens * pasVolume); habillage.montrerVolume() }
    function couperSon() { lecteur.basculerMuet(); habillage.montrerVolume() }
    // --- Marquer comme vu, remettre à voir ---
    property string cibleMarquee: ""
    property bool marqueeVue: false
    // Le geste inverse, tant que le bandeau est là, annule vraiment : point de reprise et date de lecture reviennent.
    function basculerVu(cible, vu) {
        if (bandeauMarquage.visible && cible === cibleMarquee && vu !== marqueeVue) { bibliotheque.annulerMarquage(); return }
        cibleMarquee = cible
        marqueeVue = vu
        bibliotheque.marquerVu(cible, vu)
    }
    function mettreALaSuite(chemin) {
        if (!bibliotheque.permis(chemin)) return
        // Rien ne joue : « à la suite » de rien, c'est maintenant.
        if (lecteur.chemin === "") lire([chemin], 0)
        else aSuivre = aSuivre.concat([chemin])
    }
    function monterDansLaSuite(rang) {
        if (!(rang > 0 && rang < aSuivre.length)) return
        const file = aSuivre.slice()
        file.splice(rang - 1, 0, file.splice(rang, 1)[0])
        aSuivre = file
    }
    // Un titre choisi dans la file de l'écran « En écoute » : il part tout de suite, les autres gardent leur rang.
    function lireDeLaSuite(rang) {
        const chemin = aSuivre[rang]
        if (chemin === undefined) return
        aSuivre = aSuivre.filter((c, i) => i !== rang)
        completerLignee()
        lire([chemin], 0)
    }
    function retirerDeLaSuite(rang) {
        if (!(rang >= 0 && rang < aSuivre.length)) return
        completerLignee()
        aSuivre = aSuivre.filter((_, i) => i !== rang)
    }
    // --- « Dans la lignée de ce morceau » : des morceaux proches de celui qui joue, rangés dans « À suivre » derrière ce
    // qui y attendait. Le choix se fait dans lignee.py ; ici, on retient d'où part la lignée et ce qu'elle a déjà donné. ---
    property string ligneeDe: ""             // chemin du morceau d'origine
    property string ligneeTitre: ""
    property string ligneeRayon: ""
    property var ligneeRaisons: ({})         // chemin -> « même artiste », « chanson · années 70 »... : dit aussi quels titres de la file sont les siens
    property var ligneeDeja: []              // l'origine et tout ce que la lignée a donné : rien n'y passe deux fois
    property bool ligneeEpuisee: false       // plus rien de proche à ajouter : inutile de redemander
    readonly property int ligneeSeuil: 5     // elle se complète quand il lui reste autant de morceaux à passer
    readonly property int ligneeRestante: ligneeDe === "" ? 0 : Logique.ligneeRestante(aSuivre, ligneeRaisons)
    // Une file vidée (profil changé, tout retiré, tout lu) arrête la lignée d'elle-même.
    readonly property bool ligneeEnRoute: ligneeRestante > 0
    // Pourquoi aucune lignée ne part du morceau en cours ; "" tant qu'on n'a pas essayé. Calculé au clic seulement :
    // composer une fournée lit tout le rayon (250 ms à 80 000 morceaux), à ne pas refaire à chaque morceau (audit 0.61, I4).
    property string refusDeLignee: ""
    function ajouterALaLignee() { recevoirFournee(bibliotheque.lignee(ligneeDe, ligneeDeja)) }
    function recevoirFournee(fournee) {
        const r = Logique.avecFournee(ligneeRaisons, ligneeDeja, aSuivre, fournee)
        if (r.epuisee) { ligneeEpuisee = true; return }
        ligneeRaisons = r.raisons
        ligneeDeja = r.deja
        aSuivre = r.aSuivre
    }
    property bool refusMontre: false
    onEnCoursChanged: { refusMontre = false; refusDeLignee = "" }
    Timer { interval: 4000; running: fenetre.refusMontre; onTriggered: fenetre.refusMontre = false }
    function montrerLaSuite() {
        // « En écoute » montre déjà la file : le volet s'ouvrirait dessous, invisible, et prendrait le focus.
        if (enEcoute) return
        voletReglages.visible = false
        voletSuite.ouvert = true
    }
    function lancerLignee() {
        // Déjà en route : le bouton rouvre le volet, il ne relance rien.
        if (ligneeEnRoute) { montrerLaSuite(); return }
        if (enCours.genre !== "audio") return
        // Rien ne peut partir de ce morceau : le bouton le dit quelques secondes, à la place de son libellé.
        if (refusDeLignee !== "") { refusMontre = true; return }
        const fournee = bibliotheque.lignee(enCours.chemin, [enCours.chemin])
        if (fournee.length === 0) {
            // Morceau inconnu de la base (refus vide) : rien à dire, le bouton reste tel quel.
            refusDeLignee = bibliotheque.refusDeLignee(enCours.chemin)
            refusMontre = refusDeLignee !== ""
            return
        }
        ligneeDe = enCours.chemin
        ligneeTitre = enCours.titre || ""
        ligneeRayon = enCours.rayon || ""
        ligneeRaisons = ({})
        ligneeDeja = [enCours.chemin]
        ligneeEpuisee = false
        recevoirFournee(fournee)
        montrerLaSuite()
    }
    // À appeler avant de retirer un titre de la file : après, une lignée réduite à ce titre serait déjà tenue pour arrêtée.
    function completerLignee() {
        if (Logique.ligneeACompleter(ligneeEnRoute, ligneeEpuisee, ligneeRestante, ligneeSeuil)) ajouterALaLignee()
    }
    function arreterLignee() {
        const raisons = ligneeRaisons
        ligneeDe = ""
        aSuivre = Logique.sansLignee(aSuivre, raisons)
    }
    // --- Fin des programmes : une minuterie de sommeil. Armée pendant un titre, elle vaut pour celui qui finit ensuite ;
    // à sa fin rien ne s'enchaîne, la mire de fin s'affiche, puis l'écran s'éteint. Mire ne met pas le poste en veille :
    // la commande diffère d'un système à l'autre, et le système éteint l'écran de lui-même quand plus rien ne joue. ---
    // Combien de titres encore avant la fin : 0, pas de fin demandée ; 1, après le titre en cours ; 2 ou 3, pour une série
    // (« encore deux épisodes et au lit »).
    property int titresAvantFin: 0
    readonly property bool finDesProgrammes: titresAvantFin > 0
    readonly property var choixDeFin: [1, 2, 3, 0]     // dans l'ordre du panneau ; 0 : ne pas arrêter
    // Le choix entre un, deux ou trois épisodes n'a de sens que pour un épisode lu hors chaîne : un film n'a pas de suivant.
    readonly property bool finParEpisodes: enCours.rayon === "Séries" && !enChaine
    // Le panneau du choix, dessiné par HabillageLecteur.qml. Pas un Menu : une fenêtre surgissante ouverte pendant
    // une lecture fait tomber l'appli (erreur de segmentation constatée le 2026-12-15).
    property bool choixFinOuvert: false
    onFinParEpisodesChanged: if (!finParEpisodes) choixFinOuvert = false
    function demanderFin() {
        if (finParEpisodes) choixFinOuvert = !choixFinOuvert
        else titresAvantFin = titresAvantFin > 0 ? 0 : 1
    }
    function choisirFin(titres) {
        const aLaTelecommande = choixFinEnMain
        titresAvantFin = titres
        choixFinOuvert = false
        // Le focus était dans le panneau, qui vient de se fermer : il revient au bouton qui l'avait ouvert.
        if (aLaTelecommande) prendreBarre(habillage.boutonFin)
    }
    property bool finAffichee: false        // la mire de fin, pendant le compte à rebours
    property bool eteint: false             // l'écran noir qui la suit
    // Une minute : le temps de regarder la mire et de se raviser sans se presser (allongé à la demande de Cédric).
    readonly property int delaiExtinctionS: 60
    function finAnnoncee() {
        if (titresAvantFin > 1) return Jetons.phrase(qsTr("fin des programmes dans %n épisode(s), vers %1", "", titresAvantFin), heureDeFin())
        return finDesProgrammes ? Jetons.phrase(qsTr("fin des programmes à %1"), heureDeFin()) : Jetons.finDite(heureDeFin())
    }
    // Le journal des lectures note d'où vient un titre (voir seances.py). Rangé en base : cette origine ne se traduit pas.
    onChaineSuivieChanged: seances.situer(chaineSuivie.numero !== undefined ? "Chaîne " + chaineSuivie.numero + " · " + chaineSuivie.nom : "")
    function resterEncore() {
        finAffichee = false
        Qt.callLater(rendreFocusALaPage)
    }
    function eteindre() { finAffichee = false; eteint = true }
    function rallumer() {
        eteint = false
        aller("accueil")
        if (Jetons.canape) Qt.callLater(entrerContenu)
    }
    // Ce qu'il faut faire quand un titre finit : la règle est dans logique.js (essayée par essais/test_logique_qml.py),
    // la fenêtre ne fait qu'appliquer la décision.
    function finDeTitre() {
        const decision = Logique.decisionFinDeTitre({
            finDesProgrammes: finDesProgrammes, titresAvantFin: titresAvantFin,
            enChaine: enChaine, rangFile: rangFile, longueurFile: file.length,
            aSuivre: aSuivre.length, extraits: extraitsLus.length, dUneTraite: dUneTraite,
            genre: enCours.genre, rayon: enCours.rayon, regle: reglages.valeur("enchainer"),
            episodeApres: () => bibliotheque.episodeSuivant(enCours.chemin)
        })
        if (decision.decompter) titresAvantFin--
        switch (decision.action) {
        case "suivant": suivant(); break
        case "lire": lire([decision.chemin], 0); break
        case "finProgrammes": arreterLecture(); finAffichee = true; break
        case "aSuivre": {
            completerLignee()
            const prochain = aSuivre[0]
            aSuivre = aSuivre.slice(1)
            lire([prochain], 0)
            break
        }
        // Un extrait repart de son propre début (lancer sans position) ; un morceau d'album en chaîne, du début du fichier.
        case "rangSuivant": rangFile++; extraitsLus.length > 0 ? lancer() : lancer(0); break
        case "antenne": ouvrirChaine(chaineSuivie.numero, -1); break
        case "annoncer": annoncerEpisode(decision.chemin); break
        default: arreterLecture()
        }
    }
    // --- Épisode suivant : annoncé en fin d'épisode, il part seul au bout du décompte. Entrée le lance tout de suite,
    // Échap (ou Retour) arrête tout. La dernière image de l'épisode fini reste à l'écran pendant ce temps. ---
    readonly property int delaiEpisodeSuivant: 10       // secondes : le temps de poser la télécommande ou de dire non
    readonly property int margeRetourArriere: 5         // secondes : revenir plus loin que cela dans l'épisode, c'est vouloir le revoir
    property string episodePropose: ""
    property string titreEpisodePropose: ""
    property var infosEpisodePropose: ({})
    property int decompte: 0
    // Carton de fin d'épisode (audit designer 0.61, P2) : l'image recule en vignette à gauche, le cartouche de
    // l'épisode suivant se pose à droite. « recul » va de 0 (plein cadre) à 1 (vignette) ; la vignette garde les
    // proportions de la fenêtre, centrée en hauteur.
    readonly property real partVignette: 0.44
    property real recul: episodePropose !== "" ? 1 : 0
    Behavior on recul { enabled: !application.mouvementReduit; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
    function annoncerEpisode(chemin) {
        infosEpisodePropose = bibliotheque.infos(chemin)
        titreEpisodePropose = infosEpisodePropose.titre || ""
        decompte = delaiEpisodeSuivant
        episodePropose = chemin
        minuterieEpisode.restart()
    }
    function retirerAnnonceEpisode() {
        minuterieEpisode.stop()
        episodePropose = ""
    }
    function lancerEpisodePropose() {
        const chemin = episodePropose
        if (chemin !== "") lire([chemin], 0)
    }
    Timer {
        id: minuterieEpisode
        interval: 1000
        repeat: true
        onTriggered: { fenetre.decompte--; if (fenetre.decompte <= 0) fenetre.lancerEpisodePropose() }
    }
    Connections {
        target: lecteur
        // Revenir en arrière dans l'épisode fini retire l'annonce : on veut revoir la fin, pas passer à la suite.
        function onPositionChanged() {
            if (fenetre.episodePropose !== "" && lecteur.position < lecteur.duree - fenetre.margeRetourArriere) fenetre.retirerAnnonceEpisode()
        }
        // Le volume se garde par sortie audio (voir reglages.volumeSon).
        function onSonChanged() { reglages.reglerVolumeSon(lecteur.sortieSon, lecteur.volume) }
        // Chaque sortie a son volume : celui du casque ne doit pas partir dans les enceintes.
        function onSortieSonChanged() { lecteur.reglerVolume(reglages.volumeSon(lecteur.sortieSon)) }
    }
    // --- File de la dernière séance : ce qui restait « à suivre » à la fermeture, proposé sur l'accueil. ---
    property var fileDHier: []
    property bool soireeDHier: false
    function relireSeance() {
        const seance = reglages.seance()
        // Un fichier parti depuis n'a plus sa place dans la file.
        fileDHier = (seance.a_suivre || []).filter(chemin => bibliotheque.infos(chemin).chemin !== undefined)
        soireeDHier = seance.soiree === true
    }
    // Un fichier renommé ou déplacé pendant que Mire est ouverte : tout ce que la fenêtre lira plus tard prend le nouveau
    // chemin. Le titre qui joue n'est pas dérangé : le lecteur et « enCours » gardent le nom sous lequel il a été ouvert.
    Connections { target: bibliotheque; function onFichiersDeplaces(deplaces) { fenetre.suivreDeplacements(deplaces) } }
    function suivreDeplacements(deplaces) {
        // La lignée d'abord : elle se compte sur les titres de « À suivre » dont elle connaît la raison.
        const raisons = Logique.raisonsDeplacees(ligneeRaisons, deplaces)
        if (raisons) ligneeRaisons = raisons
        ligneeDe = deplaces[ligneeDe] || ligneeDe
        // Une liste où rien n'a bougé n'est pas réaffectée : « À suivre » repartirait au téléphone et referait son volet.
        for (const nom of ["ligneeDeja", "aSuivre", "fileDHier", "file", "extraitsLus"]) {
            const liste = Logique.listeDeplacee(fenetre[nom], deplaces)
            if (liste) fenetre[nom] = liste
        }
    }
    function reprendreFileDHier() {
        const reprise = fileDHier
        oublierFileDHier()
        if (!reprise.length) return
        // « Soirée » revient avec la file : c'était le réglage de cette séance-là.
        soiree = soireeDHier
        if (lecteur.chemin === "") { aSuivre = reprise.slice(1); lire([reprise[0]], 0) }
        else aSuivre = aSuivre.concat(reprise)
    }
    function oublierFileDHier() {
        fileDHier = []
        reglages.oublierSeance()
    }
    // --- Profils de la famille (voir profils.py et QuiRegarde.qml). ---
    property var profils: []
    property var profil: ({})                 // le profil en cours ; vide tant qu'aucun profil n'existe
    readonly property bool profilEnfant: profil.enfant === true
    property bool quiRegardeOuvert: false
    // Un écran plein cadre est ouvert (tour de départ, choix du profil) : l'interface dessous ne prend ni focus ni Retour.
    readonly property bool voileOuvert: voileSurTout || enEcoute || panneauRadio.enMain || decouverte.enMain || annonceVersion.enMain || suspendue
    // Les mêmes sans « En écoute » ni « Ajouter une radio », qui peuvent rester ouverts sous l'un d'eux.
    readonly property bool voileSurTout: nomPlaylist.ouverte || cartouche.ouverte || panneauCorriger.ouverte || depot.ouverte || departOuvert || visiteOuverte || quiRegardeOuvert || enAttente || guideOuvert || finAffichee || eteint
    // --- Cartouche d'un titre (voir Cartouche.qml) ---
    function ouvrirCartouche(chemin, element, volet, ajouts) { cartouche.ouvrir(chemin, element, volet, ajouts) }
    function ouvrirCartoucheActions(decrit, element, rendreFocus) { cartouche.ouvrirActions(decrit, element, rendreFocus) }
    function ouvrirCartoucheAntenne(programme, element) { cartouche.ouvrirProgramme(programme, element) }
    // --- Dire ce qu'est un titre (voir Corriger.qml) ---
    function corrigerTitre(cible) { panneauCorriger.ouvrir(bibliotheque.rangementDe(cible)) }
    function corrigerGroupe(groupe) { panneauCorriger.ouvrir(bibliotheque.rangementDuGroupe(groupe.chemins)) }
    // Le titre dont la page est ouverte n'est peut-être plus ce qu'elle montre : on suit ce qu'il est devenu.
    function suivreCorrection(cible, nouvelle) {
        if (nouvelle === "" || nouvelle === cible || (cible !== ficheOuverte && cible !== "serie:" + serieOuverte)) return
        if (nouvelle.startsWith("serie:")) { ficheOuverte = ""; ouvrirRecent(nouvelle) }
        else if (ficheOuverte !== "") ficheOuverte = nouvelle
        else aller("Séries")
    }
    function nomDePlaylistPropose() { return nomPlaylist.proposition() }
    // Ce que la touche Menu désigne : l'élément qui a le focus, ou la carte choisie de la liste qui l'a. Tous ont un « menu ».
    readonly property var elementAMenu: {
        const e = activeFocusItem
        if (!e) return null
        return typeof e.menu === "function" ? e : e.currentItem && typeof e.currentItem.menu === "function" ? e.currentItem : null
    }
    // Rend le focus à ce qui est vraiment à l'écran, en Canapé. Toujours appelée en différé : entre-temps un écran plein
    // cadre (mire de fin, Guide, « Pas de signal »...) a pu s'ouvrir et prendre le focus ; le lui retirer enverrait OK
    // à la page cachée dessous.
    function rendreFocusALaPage() {
        if (suspendue) { colonneVoile.prendre(); return }
        // Au Bureau, la page n'a pas à être choisie, mais un écran refermé gardait le clavier : caché, le Guide avalait
        // encore Échap.
        if (!Jetons.canape) { if (activeFocusItem && !activeFocusItem.visible) scene.forceActiveFocus(); return }
        if (videoOuverte || voileSurTout || panneLecture) return
        if (enEcoute) enEcouteEcran.entrer()
        else if (rendreChamp()) return
        else if (annonceVersion.enMain) choixAnnonce.reprendreFocus()
        else if (decouverte.enMain) decouverte.reprendreFocus()
        else if (panneauRadio.enMain) panneauRadio.reprendreFocus()
        else if (ficheOuverte !== "") ficheTitre.reprendreFocus()
        else entrerContenu()
    }
    // --- Champ de saisie laissé derrière une vidéo ---
    // Une vidéo lancée du téléphone cache la page sans lui prendre le focus. Un champ de saisie qui l'avait garderait pour lui
    // Retour arrière, l'espace et les lettres, avant les raccourcis du lecteur : Retour n'arrêterait plus le film.
    property Item champLaisse: null
    function laisserChamp() {
        const champ = activeFocusItem
        // Encore visible, il est dans un voile posé sur la vidéo (« Nouvelle playlist ») : c'est lui qu'on regarde.
        if (!videoOuverte || !(champ instanceof TextInput) || champ.visible) return
        champLaisse = champ
        champ.focus = false
    }
    // Vrai si le focus est revenu au champ. Il ne sert qu'une fois : la page a pu changer entre-temps.
    function rendreChamp() {
        const champ = champLaisse
        champLaisse = null
        if (!champ || !champ.visible) return false
        champ.forceActiveFocus()
        return true
    }
    // En Bureau, un bouton qui a pris le focus à la fermeture du lecteur (mire de fin, « Pas de signal ») le garde.
    function rendreChampEnBureau() {
        if (videoOuverte || voileSurTout || panneLecture) champLaisse = null
        else rendreChamp()
    }
    // Le panneau « Ajouter une radio » fermé, le focus revient sur la tuile du même nom, seule à l'ouvrir.
    function quitterPanneauRadio() {
        if (vue !== "chaines" || videoOuverte || voileOuvert || panneLecture) rendreFocusALaPage()
        else pageChaines.focusRadio(pageChaines.radiosRangees.length)
    }
    // Le panneau appartient à la page Chaînes : il ne la suit pas ailleurs, ni sous le profil d'un enfant, qui n'y va pas.
    onVueChanged: panneauRadio.abandonner()
    function relireProfils() {
        profils = bibliotheque.profils()
        profil = bibliotheque.profilActif()
        Jetons.rayonsPermis = profilEnfant ? profil.rayons : null
        // Le rayon affiché vient peut-être d'être retiré à ce profil.
        if (profilEnfant && (vue === "reglages" || vue === "chaines" || (vueRayon && !profil.rayons.includes(vue)))) vue = "accueil"
    }
    Connections { target: bibliotheque; function onProfilsChanged() { fenetre.relireProfils() } }
    function changerProfil(identifiant) {
        quiRegardeOuvert = false
        if (identifiant !== profil.id) {
            // La lecture en cours s'arrête d'abord : sa position est notée au compte de celui qui regardait.
            arreterLecture()
            const laissee = bibliotheque.choisirProfil(identifiant, aSuivre.length > 0 ? { a_suivre: aSuivre, soiree: soiree } : ({}))
            aSuivre = []
            soiree = false
            // La file que ce profil avait laissée lui est proposée à l'accueil, comme au lancement.
            if (laissee.a_suivre && laissee.a_suivre.length > 0) reglages.noterSeance(laissee.a_suivre, laissee.soiree === true)
            else reglages.oublierSeance()
            relireSeance()
            aller("accueil")
        }
        if (Jetons.canape) focusRail()
    }
    // --- Mire de réglage : le tour de départ (voir MireReglage.qml). ---
    property bool departOuvert: false
    function fermerDepart() {
        // Fermé, le tour ne revient plus seul : on le rejoue depuis Réglages, ou depuis l'accueil vide.
        reglages.regler("depart", "fait")
        reglages.regler("decouvrir", "fait")       // le tour vient de proposer la visite
        departOuvert = false
        aller("accueil")
        if (Jetons.canape) focusRail()
    }
    // --- Visite guidée (voir ControleurVisite.qml et Visite.qml) ---
    ControleurVisite {
        id: conduiteVisite
        hote: fenetre; racine: scene; panneau: visite; colonne: rail; rayonPage: pageRayon; chainesPage: pageChaines; menu: cartouche
        boutonCanape: outils.boutonCanape
    }
    // La fenêtre les redit : ses autres voiles et les essais les lisent sur elle.
    property alias visiteOuverte: conduiteVisite.ouverte
    property alias menuDeVisite: conduiteVisite.menuOuvert
    function visiter(retour) { reglages.regler("decouvrir", "fait"); decouverte.ouvert = false; conduiteVisite.ouvrir(retour) }
    // --- Fiche des raccourcis (F1 ou « ? ») : voir FicheRaccourcis.qml. ---
    property bool aideOuverte: false
    function focusSousBandeau() {
        const rangee = pageAccueil.premiereRangee()
        if (rangee) pageAccueil.entrer(rangee)
    }
    // La fiche d'un film ouverte d'ailleurs que de son rayon (l'annonce du soir de l'accueil) : on passe par le rayon.
    function ouvrirFicheDe(chemin, rayon) {
        aller(rayon)
        ficheOuverte = chemin
    }
    // Série ou saga ouverte depuis une rangée de l'accueil : la rangée et la carte, pour que Retour y ramène
    // (un cran en arrière, règle de la télécommande) au lieu de mener à un rayon qu'on n'a pas visité.
    property var retourAccueil: null
    function ouvrirRecent(chemin) {
        let rangee = activeFocusItem
        while (rangee && !(rangee.currentIndex !== undefined && rangee.count !== undefined)) rangee = rangee.parent
        const origine = rangee && vue === "accueil" ? { rangee: rangee, rang: rangee.currentIndex } : null
        // Une saison arrivée d'un coup tient en une carte : elle mène à la série, dans son rayon.
        if (chemin.startsWith("serie:")) { aller("Séries"); ouvrirCarte(chemin, 0); retourAccueil = origine }
        // Une saga mène à sa page, dans le rayon Films (sa carte remplace ses films sur l'accueil comme dans le rayon).
        else if (chemin.startsWith("saga:")) { aller("Films"); ouvrirCarte(chemin, 0); retourAccueil = origine }
        // Un disque copié d'un coup tient en une carte : elle mène à ses pistes, dans le rayon Musique.
        else if (chemin.startsWith("album:")) { aller("Musique"); ouvrirCarte(chemin, 0); retourAccueil = origine }
        else lire([chemin], 0)
    }
    function revenirAccueil() {
        const origine = retourAccueil
        aller("accueil")
        Qt.callLater(() => {
            if (origine.rangee.visible && origine.rangee.count > 0) {
                origine.rangee.currentIndex = Math.min(origine.rang, origine.rangee.count - 1)
                pageAccueil.entrer(origine.rangee)
            } else entrerContenu()
        })
    }
    // « rayon » : celui du titre, quand la page affichée en mêle plusieurs (la recherche).
    function ouvrirCarte(chemin, rang, rayon) {
        if (chemin.startsWith("serie:")) {
            rangSerieOuverte = Math.max(0, rang)
            serieOuverte = chemin.slice(6); bibliotheque.montrerSerie(serieOuverte)
            // Télécommande : le focus se pose sur le premier épisode de la grille qui vient de se recharger.
            if (Jetons.canape) Qt.callLater(entrerContenu)
        }
        // Une saga : ses films, dans l'ordre de sortie, à la place du rayon.
        else if (chemin.startsWith("saga:")) {
            rangSagaOuverte = Math.max(0, rang)
            sagaOuverte = parseInt(chemin.slice(5)); bibliotheque.montrerSaga(sagaOuverte)
            Qt.callLater(() => { pageRayon.grille.positionViewAtBeginning(); if (Jetons.canape) entrerContenu() })
        }
        // Un album : ses pistes, à la place des albums.
        else if (chemin.startsWith("album:")) {
            rangAlbumOuvert = Math.max(0, rang)
            albumOuvert = chemin; bibliotheque.montrerAlbum(chemin)
            Qt.callLater(() => { pageRayon.grille.positionViewAtBeginning(); if (Jetons.canape) entrerContenu() })
        }
        // Une station maison : ses morceaux, mêlés à chaque ouverture, lus d'une traite.
        else if (chemin.startsWith("station:")) lire(bibliotheque.cheminsStation(chemin), 0)
        // À la racine du rayon Séries, la grille mêle séries et vidéos isolées : on lit le titre seul.
        else if (vue === "Séries" && !serieOuverte) lire([chemin], 0)
        // Un film s'ouvre sur sa page : on y lit le résumé avant de le lancer.
        else if (Jetons.aFiches(rayon || vue)) { rangFiche = rang; ficheOuverte = chemin }
        // La grille porte aussi des cartes qui ne sont pas des titres (stations) : on retrouve le titre par son chemin.
        else { const chemins = bibliotheque.cheminsRayon(); lire(chemins, Math.max(0, chemins.indexOf(chemin))) }
    }
    // --- Télécommande (mode canapé seulement) : la colonne de gauche, le passage au contenu, la touche Retour. ---
    // La règle complète est dans AGENTS.md (« B1, règle de focus »). En mode bureau, seule Droite répond dans la colonne :
    // sans elle, il fallait dix-huit Tab pour atteindre les affiches.
    function entreesRail() {
        const entrees = []
        for (let i = 0; i < rail.rayonsRail.count; i++) entrees.push(rail.rayonsRail.itemAt(i))
        entrees.push(rail.entreeChaines, rail.entreeCategorie, rail.entreeReglages, rail.entreeProfil)
        // Un profil enfant n'a ni Chaînes, ni Réglages ; sans profils, pas d'entrée de profil.
        return entrees.filter(entree => entree.visible)
    }
    function focusRail() {
        // Le focus revient sur l'entrée de la vue affichée : on retrouve la colonne là où on l'a quittée.
        const entrees = entreesRail()
        const courante = entrees.find(entree => entree.actif) || entrees[0]
        // Mire ouverte sur un film : la colonne est cachée, elle n'a pas d'entrée à qui donner le focus.
        if (courante) courante.forceActiveFocus()
    }
    function toucheRail(event, entree) {
        // Un nom de catégorie en cours de saisie garde ses flèches.
        if (entree.saisieOuverte === true || (!Jetons.canape && event.key !== Qt.Key_Right)) return
        const entrees = entreesRail()
        const rang = entrees.indexOf(entree)
        if (event.key === Qt.Key_Up && rang > 0) entrees[rang - 1].forceActiveFocus()
        else if (event.key === Qt.Key_Down && rang < entrees.length - 1) entrees[rang + 1].forceActiveFocus()
        else if (event.key === Qt.Key_Right) entrerContenu()
        else if (event.key !== Qt.Key_Up && event.key !== Qt.Key_Down) return
        // Haut sur la première entrée, bas sur la dernière : la touche est prise quand même, le focus ne s'échappe pas.
        event.accepted = true
    }
    function prendreRecherche() { outils.prendreChamp() }
    function entrerContenu() {
        if (vue === "chaines") { pageChaines.entrerGrille(); return }
        // La page d'un titre couvre la grille : sans cette ligne, Droite depuis le rail visait la grille cachée et ne faisait rien.
        if (ficheOuverte !== "") { ficheTitre.reprendreFocus(); return }
        if (sansFicheOuverte) { premierFocus(pageSansFiche); return }
        if (pageRayon.enRangement && !serieOuverte && !sagaOuverte) { if (!premierFocus(pageRayon.aRanger)) pageRayon.onglets.entrer(); return }
        if (enFrise) { pageRayon.frisePerso.entrer(); return }
        if (vue === "reglages") { premierFocus(pageReglages); return }
        if (vue === "playlists") { premierFocus(vuePlaylists); return }
        if (serieOuverte !== "") { pageRayon.pageSerie.entrer(); return }
        if (vue === "recherche" && pageRayon.resultats.visible) { pageRayon.resultats.entrer(); return }
        const cible = vue !== "accueil" ? (pageRayon.grille.visible ? pageRayon.grille : null) : pageAccueil.rangeeARendre()
        // Rien de trouvé, ou rien de tapé : la page de recherche n'a que son champ.
        if (vue === "recherche") { prendreRecherche(); return }
        // Page vide : ses seuls gestes sont les boutons de la mire de service (« Ajouter un dossier »…).
        // Sans cela la télécommande n'y entrait pas, et un rayon vide ne pouvait pas être rempli depuis le canapé.
        // Un profil enfant n'a pas ce bouton : sous un filtre qui ne laisse rien, il lui reste la barre qui le retire.
        if (!cible || cible.count === 0) {
            if (!premierFocus(vue !== "accueil" ? pageRayon.mireVide : pageAccueil.mireVide) && pageRayon.barreFiltres.visible) premierFocus(pageRayon.barreFiltres)
            return
        }
        // Une vue qui n'a encore rien de sélectionné avalerait le premier appui sans rien montrer.
        // De même une sélection restée au-delà de la fin, après un rechargement.
        if (cible.currentIndex < 0 || cible.currentIndex >= cible.count) cible.currentIndex = 0
        // Venu d'un bouton de l'en-tête de la grille (« Lire la suite » d'une saga) : la grille est une portée de focus, elle
        // le rendrait à ce bouton. Il le lâche d'abord, sinon Bas ne ramenait jamais aux cartes.
        const quitte = fenetre.activeFocusItem
        if (cible.enTeteAFocus === true && quitte) quitte.focus = false
        // L'accueil a pu défiler entre-temps : la rangée se montre, sinon les flèches avançaient à l'aveugle.
        if (vue === "accueil") prendreFocus(cible)
        else cible.forceActiveFocus()
    }
    // --- Télécommande, dans le lecteur. « barreEnMain » : la barre a été appelée par une touche, les flèches la parcourent. ---
    // Dans l'ordre de l'écran : retour, déplacements, lecture ou pause, réglages.
    function boutonsBarre() { return navigation.boutonsDe(habillage.commandesDroite, navigation.boutonsDe(habillage.commandesGauche, [habillage.retour]).concat([habillage.boutonLecture])) }
    function prendreBarre(cible) {
        habillage.barreEnMain = true
        habillage.montrer()
        // Sans cible : lecture ou pause.
        ;(cible || habillage.boutonLecture).forceActiveFocus()
    }
    function focusBarre(pas) {
        habillage.montrer()
        const boutons = boutonsBarre()
        const rang = boutons.indexOf(fenetre.activeFocusItem)
        if (rang < 0) habillage.boutonLecture.forceActiveFocus()
        else boutons[Math.max(0, Math.min(boutons.length - 1, rang + pas))].forceActiveFocus()
    }
    function retourLecteur() {
        // Le panneau « fin après N épisodes » se ferme d'abord, même pendant l'annonce de l'épisode suivant.
        if (choixFinOuvert) { choixFinOuvert = false; prendreBarre(habillage.boutonFin); return }
        if (episodePropose !== "") { arreterLecture(); return }
        if (voletReglages.visible) { voletReglages.visible = false; prendreBarre(habillage.boutonImageSon); return }
        if (voletSuite.visible) { voletSuite.ouvert = false; prendreBarre(habillage.boutonSoiree); return }
        // Premier appui : la barre vient, focus sur « Retour ». Un second appui, focus resté là, arrête la lecture.
        // Ailleurs dans la barre, Retour ne fait que la ranger : un appui malheureux ne coupe pas le film.
        if (!habillage.montre || !habillage.barreEnMain) prendreBarre(habillage.retour)
        else if (habillage.retour.activeFocus) arreterLecture()
        else habillage.montre = false
    }
    // --- Télécommande : déplacement du focus, dans Navigation.qml. Les pages passent par la fenêtre (leur « hote »),
    // d'où ces relais ; ce qui connaît chaque page (colonne, entrée dans le contenu, Retour, barre) reste ici. ---
    Navigation { id: navigation; hote: fenetre; barreClaire: pied }
    function toucheVoisins(event, voisins) { navigation.toucheVoisins(event, voisins) }
    function toucheSpatiale(event, racine, sortieGauche, sortieHaut, sortieBas) { navigation.toucheSpatiale(event, racine, sortieGauche, sortieHaut, sortieBas) }
    function premierFocus(racine, parLeBas) { return navigation.premierFocus(racine, parLeBas) }
    function prendreFocus(element) { navigation.prendreFocus(element) }
    function montrerEntier(element) { navigation.montrerEntier(element) }
    function atteignables(racine, trouves) { return navigation.atteignables(racine, trouves) }
    // --- Télécommande et barre claire de la musique (audit designer 0.61, B2) : bas depuis le bas du contenu y entre,
    // haut ou Retour en ressort, là où l'on était. Sans cela, en Canapé, un morceau ne s'arrêtait pas depuis la page. ---
    property Item focusAvantPied: null
    property bool piedEnMain: false
    // En Canapé, Bas depuis le bas du contenu ouvre l'écran « En écoute » (audit designer 0.61, P1) : la barre claire
    // est trop petite vue du canapé. Elle reste la barre de la souris, en Bureau.
    function entrerPied() { return ouvrirEnEcoute() }
    property bool enEcoute: false
    function ouvrirEnEcoute() {
        if (!Jetons.canape || !pied.visible || videoOuverte) return false
        if (enEcoute) return true      // Bas depuis l'écran lui-même : ne pas oublier d'où l'on venait
        focusAvantPied = fenetre.activeFocusItem
        enEcoute = true
        Qt.callLater(enEcouteEcran.entrer)
        return true
    }
    function fermerEnEcoute() {
        if (!enEcoute) return
        enEcoute = false
        rendreFocusAvantPied()
    }
    // En différé : ce qui se ferme avec l'arrivée ou le départ de la vidéo doit l'avoir fait. En Canapé, le retour du focus
    // passe par rendreFocusALaPage, comme pour le reste de la page.
    onVideoOuverteChanged: {
        if (videoOuverte && visiteOuverte) conduiteVisite.quitter()        // lancée du téléphone : c'est elle qu'on veut voir
        if (videoOuverte) { enEcoute = false; Qt.callLater(laisserChamp) }
        else if (!Jetons.canape) Qt.callLater(rendreChampEnBureau)
    }
    function sortirPied() {
        piedEnMain = false
        rendreFocusAvantPied()
    }
    function rendreFocusAvantPied() {
        // Une rangée de l'accueil se recharge pendant que le morceau avance (« Reprendre ») et perd sa sélection :
        // on lui en rend une, sinon le focus revient sur une liste sans rien de montré.
        const retour = focusAvantPied
        if (retour && retour.visible) {
            if (retour.count !== undefined && (retour.currentIndex < 0 || retour.currentIndex >= retour.count)) retour.currentIndex = 0
            prendreFocus(retour)
        } else entrerContenu()
        focusAvantPied = null
    }
    // Le focus parti ailleurs (un clic sur une carte) : la télécommande n'est plus dans la barre.
    onActiveFocusItemChanged: {
        if (!piedEnMain || !activeFocusItem) return
        for (let element = activeFocusItem; element; element = element.parent) if (element === pied) return
        piedEnMain = false
    }
    function touchePied(event) {
        if (event.key === Qt.Key_Up) { event.accepted = true; sortirPied() }
        else if (event.key === Qt.Key_Down) event.accepted = true      // rien en dessous : la touche ne s'échappe pas
        else toucheSpatiale(event, pied.boutons, null)
    }

    // Où descendre depuis « Toutes les séries » ou « Tous les films ». Hors saga, l'en-tête de la grille existe encore,
    // replié : son bouton prendrait le focus sans se voir.
    function boutonSerie() {
        if (serieOuverte !== "") return pageRayon.pageSerie.ongletCourant()
        const enTete = pageRayon.grille.headerItem
        return enTete && sagaOuverte ? enTete.boutonLireSaga : null
    }
    function remonter() {
        if (piedEnMain) { sortirPied(); return }
        // Un cran à la fois : de la page d'une série à la liste des séries, puis du contenu à la colonne.
        // La grille se recharge : la première carte n'est sélectionnable qu'au tour suivant.
        // On retrouve la série que l'on vient de quitter, pas la première de la liste.
        if ((serieOuverte || sagaOuverte || albumOuvert) && retourAccueil) revenirAccueil()
        else if (serieOuverte) { aller("Séries"); Qt.callLater(() => { pageRayon.grille.currentIndex = Math.min(rangSerieOuverte, pageRayon.grille.count - 1); entrerContenu() }) }
        else if (sagaOuverte) fermerSaga()
        else if (albumOuvert) fermerAlbum()
        else if (!pageRayon.remonterEnHaut()) focusRail()
    }

    function fermerFiche() {
        ficheOuverte = ""
        if (pageRayon.resultats.visible) Qt.callLater(pageRayon.resultats.reprendre)
        else pageRayon.grille.forceActiveFocus()
    }
    function choisirDossier(rayon, depart) {
        if (profilEnfant) return
        choixDossier.rayon = rayon
        if (depart) choixDossier.currentFolder = depart
        choixDossier.open()
    }
    // La file de la dernière séance passe par les réglages sans rien changer à la lecture.
    Connections { target: reglages; function onRegle(cle) { if (cle !== "seance") fenetre.appliquerReglages() } }
    // La sortie du son se choisit dans Réglages et dans la mire de réglage : les deux écrivent le réglage,
    // et c'est ici seulement qu'il est appliqué (sans effet si la sortie est déjà la bonne).
    // Clé vide : tout a pu changer (restauration d'une sauvegarde).
    Connections { target: reglages; function onRegle(cle) { if (cle === "sortie_son" || cle === "") lecteur.choisirSortieSon(reglages.valeur("sortie_son")) } }
    // --- Plein écran : F11, double-clic sur l'image, bouton de la barre de lecture et de la barre d'outils, Échap pour en sortir ---
    readonly property bool enPleinEcran: visibility === Window.FullScreen
    // L'état d'avant (fenêtre ordinaire ou agrandie) : on y revient en sortant, une fenêtre agrandie ne rétrécit pas.
    property int avantPleinEcran: Window.Windowed
    function basculerPleinEcran() {
        if (enPleinEcran) { visibility = avantPleinEcran; return }
        avantPleinEcran = visibility === Window.Maximized ? Window.Maximized : Window.Windowed
        visibility = Window.FullScreen
        // Windows ne range sa barre des tâches que devant une fenêtre active qui couvre tout l'écran. Si le
        // passage se fait sans que la fenêtre soit au premier plan, la barre reste par-dessus et cache le bas
        // de la barre de lecture, bouton de sortie compris : on redemande donc le premier plan.
        Qt.callLater(function () { fenetre.raise(); fenetre.requestActivate() })
    }
    function suivant() {
        if (rangFile + 1 < file.length) { rangFile++; lancer() }
        else arreterLecture()
    }
    function precedent() {
        if (rangFile > 0) { rangFile--; lancer() }
    }
    // Les volets posés sur le film. Rend vrai si l'un d'eux était ouvert.
    function fermerVolets() {
        const ouvert = voletReglages.visible || voletSuite.visible
        voletReglages.visible = false
        voletSuite.ouvert = false
        return ouvert
    }
    function arreterLecture() {
        // Restés ouverts, ils couvraient le titre suivant. Sans vidéo, « À suivre » est posé sur la page : il y reste.
        if (videoOuverte) fermerVolets()
        retirerAnnonceEpisode()
        lecteur.arreter()
        chaineSuivie = ({})
        extraitsLus = []
        videoOuverte = false
        enCours = ({})
        // Arrêter soi-même la lecture retire la fin des programmes : elle ne doit pas surprendre au titre suivant.
        titresAvantFin = 0
    }
    // Ce qu'il reste à regarder, en secondes d'horloge : à vitesse 2, une heure de film dure trente minutes.
    function resteReel() { return (lecteur.duree - lecteur.position) / lecteur.vitesse }
    function heureDeFin() {
        // Avec plusieurs épisodes encore à voir, on compte les suivants à la durée de celui-ci : une estimation (« vers »).
        const fin = new Date(Date.now() + (resteReel() + Math.max(0, titresAvantFin - 1) * lecteur.duree / lecteur.vitesse) * 1000)
        return Jetons.heureDiteDe(fin)
    }

    // Note la position de reprise, puis laisse Qt défaire sa scène en se cachant : c'est le signal
    // qu'attend le lecteur pour rendre son contexte de dessin et arrêter mpv proprement (voir lecteur.py).
    onClosing: {
        // Une file vide ne remplace pas celle d'hier : tant qu'elle n'est ni reprise ni oubliée, elle reste proposée.
        if (aSuivre.length > 0) reglages.noterSeance(aSuivre, soiree)
        lecteur.arreter()
        lecteur.preparerFermeture()
    }

    // Sous l'animation d'ouverture (z 20) : au premier lancement, la mire se découvre quand elle finit.
    MireReglage { id: mireReglage; enabled: !depot.ouverte; parent: scene; z: 15; anchors.fill: parent; hote: fenetre; ouverte: fenetre.departOuvert; onFermer: fenetre.fermerDepart()
        onVisiter: { fenetre.fermerDepart(); fenetre.visiter("accueil") } }
    Visite { id: visite; parent: scene; z: 15; anchors.fill: parent; hote: fenetre; conduite: conduiteVisite; ouverte: fenetre.visiteOuverte; onFermer: conduiteVisite.quitter() }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.visiteOuverte && !fenetre.aideOuverte; onActivated: conduiteVisite.quitter() }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.departOuvert && !mireReglage.listeOuverte && !depot.ouverte && !fenetre.aideOuverte; onActivated: fenetre.fermerDepart() }
    QuiRegarde { id: quiRegarde; parent: scene; z: 16; anchors.fill: parent; hote: fenetre; ouvert: fenetre.quiRegardeOuvert
        onChoisi: identifiant => fenetre.changerProfil(identifiant); onFermer: fenetre.quiRegardeOuvert = false }
    // Au-dessus du tour de départ : y déposer un dossier est une façon de répondre à sa question.
    Depot { id: depot; parent: scene; z: 16; anchors.fill: parent; hote: fenetre }
    // Retour arrière sert aussi à corriger le code : il ne ferme que tant qu'on choisit encore.
    Shortcut { sequence: "Escape"; enabled: fenetre.quiRegardeOuvert && !fenetre.departOuvert && !fenetre.aideOuverte; onActivated: fenetre.changerProfil(fenetre.profil.id) }
    Shortcut { sequence: "Backspace"; enabled: fenetre.quiRegardeOuvert && quiRegarde.enAttente === null && !fenetre.departOuvert && !fenetre.aideOuverte; onActivated: fenetre.changerProfil(fenetre.profil.id) }
    FicheRaccourcis { parent: scene; z: 50; anchors.fill: parent; hote: fenetre; ouverte: fenetre.aideOuverte; onFermer: fenetre.aideOuverte = false }

    // --- Vidéo : dessinée sous toute l'interface ---
    // Racine de la scène : sert aussi aux captures d'essai (la fenêtre elle-même ne se capture pas depuis QML).
    Item {
        id: scene
        anchors.fill: parent
        // Hors lecture, Échap sort du plein écran quand personne d'autre n'en a voulu : une touche remonte jusqu'ici si
        // aucun panneau, champ ou raccourci ne l'a prise. Un Shortcut, lui, passerait devant eux. En Canapé, Échap est
        // la touche Retour de la télécommande : elle ne touche pas à la fenêtre.
        Keys.onEscapePressed: event => {
            if (fenetre.enPleinEcran && !Jetons.canape) fenetre.basculerPleinEcran()
            else event.accepted = false
        }
    }
    // Sans élément choisi, Qt donne les touches au fond de la fenêtre, au-dessus de la scène : elles n'y passeraient pas.
    Connections { target: fenetre; enabled: !Jetons.canape; function onActiveFocusItemChanged() { if (fenetre.activeFocusItem === fenetre.contentItem) scene.forceActiveFocus() } }
    // L'élément de la page qui avait le clavier en dernier : un panneau qui se ferme le lui rend.
    property Item dernierSurLaPage: null
    Connections {
        target: fenetre
        function onActiveFocusItemChanged() {
            for (let element = fenetre.activeFocusItem; element; element = element.parent)
                if (element === appli) { fenetre.dernierSurLaPage = fenetre.activeFocusItem; return }
        }
    }
    function reprendreSousVoile() {
        // Un autre panneau a pu s'ouvrir, une vidéo se lancer, ou le focus être déjà rendu.
        const actif = activeFocusItem
        if (!appli.enabled || !appli.visible || (actif && actif !== scene && actif !== contentItem && actif.visible)) return
        // En Canapé, la page a sa propre règle : elle rend la carte d'où l'on vient, même après avoir changé de vue.
        if (!Jetons.canape && dernierSurLaPage && dernierSurLaPage.visible) dernierSurLaPage.forceActiveFocus()
        else rendreFocusALaPage()
    }

    LecteurMpv {
        id: lecteur
        parent: scene
        z: 0
        objectName: "lecteur"
        anchors.fill: parent
        onFini: fenetre.finDeTitre()
        onAlerte: function (message) { fenetre.messageAlerte = message; effacerAlerte.restart() }
        onEchec: { fenetre.panneLecture = true; neigeZapping.couper() }
        onCheminChanged: { fenetre.panneLecture = false; if (lecteur.chemin === "") neigeZapping.couper() }
        onTitreCharge: neigeZapping.arriver()
        // L'image de la nouvelle chaîne roule avant de se caler (voir NeigeZapping.qml) ; en fin d'épisode, elle
        // recule en vignette (voir « recul »).
        transform: [
            Translate { y: neigeZapping.roulis },
            Scale { xScale: 1 - fenetre.recul * (1 - fenetre.partVignette); yScale: xScale },
            Translate { x: fenetre.recul * fenetre.marge; y: fenetre.recul * fenetre.height * (1 - fenetre.partVignette) / 2 }
        ]
    }
    // Au-dessus de la vidéo, sous l'habillage : le synthé de la chaîne reste lisible pendant la neige.
    NeigeZapping {
        id: neigeZapping
        parent: scene
        z: 1
        onActiveChanged: active ? lecteur.souffler() : lecteur.taireSouffle()
    }
    Timer { id: effacerAlerte; interval: 9000; onTriggered: fenetre.messageAlerte = "" }

    // --- Raccourcis : voir Raccourcis.qml (toute touche ajoutée là s'ajoute aussi à la liste de FicheRaccourcis.qml) ---
    Raccourcis { hote: fenetre; lecteurHabille: habillage; voletImage: voletReglages; champRecherche: outils.champ; reglagesPage: pageReglages
                 rayonPage: pageRayon; etiquettesVolet: voletEtiquettes; playlistsPage: vuePlaylists }
    // Carton de fin d'épisode en Canapé : les quatre flèches passent d'un bouton à l'autre (ils tiennent sur une ou deux
    // lignes selon la largeur, d'où un simple parcours dans l'ordre). Les sauts et la barre se taisent pendant ce temps.
    readonly property bool cartonEnMain: Jetons.canape && episodePropose !== "" && videoOuverte
    function focusCarton(pas) {
        const liste = habillage.boutonsCarton
        let i = liste.findIndex(b => b.activeFocus)
        i = i < 0 ? 0 : Math.max(0, Math.min(liste.length - 1, i + pas))
        liste[i].forceActiveFocus()
    }
    onCartonEnMainChanged: if (cartonEnMain) Qt.callLater(() => habillage.boutonsCarton[0].forceActiveFocus())
    // Panneau « Fin des programmes » en Canapé : haut et bas parcourent ses lignes, OK choisit, Retour le ferme
    // (retourLecteur). La barre se tait : Haut y menait à « Retour », et OK arrêtait l'épisode.
    readonly property bool choixFinEnMain: Jetons.canape && choixFinOuvert && videoOuverte && !cartonEnMain
    function focusChoixFin(pas) {
        const rang = choixDeFin.findIndex((_, i) => habillage.lignesFin.itemAt(i).activeFocus)
        const cible = rang < 0 ? choixDeFin.indexOf(titresAvantFin) : Math.max(0, Math.min(choixDeFin.length - 1, rang + pas))
        habillage.lignesFin.itemAt(cible).forceActiveFocus()
        habillage.montrer()
    }
    onChoixFinEnMainChanged: if (choixFinEnMain) Qt.callLater(focusChoixFin, 0)
    // Télécommande, dans le lecteur (mode canapé). La règle est dans AGENTS.md ; les fonctions sont plus haut.
    readonly property bool telecommandeSurBarre: Jetons.canape && habillage.barreEnMain && habillage.montre
    // Volet « À suivre » posé sur la page (pendant un morceau) : Échap et Retour arrière le ferment (audit 0.61, I9).
    // Les autres raccourcis de la page portent !suiteSurPage : deux raccourcis actifs sur une même touche s'annulent.
    readonly property bool suiteSurPage: voletSuite.visible && !videoOuverte
    // En Canapé, le focus était dans le volet : il revient au contenu de la page, sinon plus rien ne l'a.
    function fermerSuiteSurPage() {
        voletSuite.ouvert = false
        if (Jetons.canape) Qt.callLater(fenetre.entrerContenu)
    }
    // En passant en mode canapé, et au démarrage dans ce mode, le focus se pose sur la colonne : sans lui, aucune flèche ne mène nulle part.
    // Le mode est gardé d'un lancement à l'autre : une télécommande ne peut pas cliquer sur « Canapé ».
    Connections {
        target: Jetons
        function onCanapeChanged() {
            reglages.regler("canape", Jetons.canape ? "oui" : "non")
            // Pendant la mire de réglage, le focus reste chez elle (elle le reprend elle-même).
            if (Jetons.canape && !fenetre.voileOuvert) fenetre.focusRail()
        }
    }
    Timer { interval: 0; running: true; onTriggered: { if (reglages.valeur("canape") === "oui") Jetons.canape = true
        Jetons.episodesFlous = reglages.valeur("episodes_flous") === "oui" } }
    Binding { target: Jetons; property: "douzeHeures"; value: langues.douzeHeures }
    Connections { target: reglages; function onRegle(cle) { if (cle === "episodes_flous" || cle === "") Jetons.episodesFlous = reglages.valeur("episodes_flous") === "oui" } }

    FolderDialog {
        id: choixDossier
        property string rayon: "Films"
        title: Jetons.phrase(qsTr("Dossier à ajouter au rayon %1"), Jetons.nomDuRayon(rayon))
        onAccepted: bibliotheque.ajouterDossier(selectedFolder, rayon)
    }

    // Étiquettes de plusieurs vidéos à la fois (moments de la frise). Pour un seul titre : Cartouche.qml.
    VoletEtiquettes {
        id: voletEtiquettes
        // Au retour, le focus revient dans le contenu : sans cela la télécommande n'aurait plus rien sous la main.
        onClosed: if (Jetons.canape) Qt.callLater(fenetre.entrerContenu)
    }
    // Panneau « Ajouter une radio » : hors de la page, que son voile couvre et met en sommeil (voir « appli »). Une vidéo
    // lancée du téléphone le cache sans le fermer.
    Item {
        parent: scene
        z: 2
        visible: !fenetre.videoOuverte
        anchors.fill: parent
        Rectangle {
            visible: panneauRadio.visible
            anchors.fill: parent
            color: Jetons.voile
            MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onClicked: panneauRadio.fermer(); onWheel: molette => molette.accepted = true }
        }
        PanneauRadio {
            id: panneauRadio
            hote: fenetre
            // Au milieu de la page, colonne et barre de musique non comprises.
            anchors { centerIn: parent; horizontalCenterOffset: rail.width / 2; verticalCenterOffset: -pied.height / 2 }
            // En différé, comme rendreFocusALaPage : la rangée des radios vient peut-être d'en gagner une, et la tuile
            // « Ajouter une radio », qui a ouvert le panneau, n'est plus à la même place.
            onFerme: if (Jetons.canape) Qt.callLater(fenetre.quitterPanneauRadio)
        }
    }
    // ================= Interface de la bibliothèque =================
    Rectangle {
        id: appli
        parent: scene
        z: 1
        // Sous un voile, rien ne doit rester atteignable au clavier : Tab sortirait du panneau vers la page cachée.
        enabled: !fenetre.suspendue && !fenetre.voileSurTout && !panneauRadio.visible
        // En différé : le panneau qui se ferme rend parfois lui-même le focus.
        onEnabledChanged: if (enabled) Qt.callLater(fenetre.reprendreSousVoile)
        anchors.fill: parent
        color: Jetons.fond
        visible: !fenetre.videoOuverte

        // --- Rail des rayons ---
        Rail { id: rail; hote: fenetre; pied: pied }

        // --- Contenu ---
        Item {
            id: contenu
            anchors { left: rail.right; right: parent.right; top: parent.top; bottom: pied.top }
            clip: true

            // Pendant une radio, les barres battent avec le son : elles s'allongent dans la marge libre au-dessus des outils.
            Barres { id: bandeau; width: parent.width; height: 0.55 * Jetons.u; actif: fenetre.rangRayon; z: 1
                niveaux: fenetre.niveauxRadio; elan: fenetre.radioEnCours ? 0.8 * fenetre.margeV : 0 }

            BarreOutils {
                id: outils
                hote: fenetre; rayonPage: pageRayon
                z: 1        // au-dessus des pages : les bulles de ses boutons passaient sous « Ajouter un dossier »
                anchors { left: parent.left; right: parent.right; top: bandeau.bottom; leftMargin: 2.2 * Jetons.u; rightMargin: fenetre.marge; topMargin: fenetre.margeV }
            }

            // ---------- Accueil ----------
            PageAccueil { id: pageAccueil; hote: fenetre; barreOutils: outils; zoneContenu: contenu; boutonCanape: outils.boutonCanape }

            // ---------- Réglages ----------
            FicheTitre {
                id: ficheTitre
                Keys.onPressed: event => fenetre.toucheSpatiale(event, ficheTitre, fenetre.focusRail)
                visible: fenetre.ficheOuverte !== ""
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
                marge: fenetre.marge
                chemin: fenetre.ficheOuverte
                retour: fenetre.vueRayon ? fenetre.nomDuRetour : fenetre.vue === "recherche" ? Jetons.nomDuRayon("recherche") : rayon.nom
                // Le film ouvert par la rangée des titres liés peut ne pas être dans la grille affichée (recherche) : on le lit seul.
                onLire: position => { const liste = bibliotheque.cheminsRayon(), rang = liste.indexOf(fenetre.ficheOuverte)
                    if (rang >= 0) fenetre.lire(liste, rang, false, position); else fenetre.lire([fenetre.ficheOuverte], 0, false, position) }
                onOuvrir: chemin => fenetre.ficheOuverte = chemin
                // La version retenue prend la place de l'autre dans le rayon : la page suit.
                onVersionChoisie: chemin => { bibliotheque.choisirVersion(chemin); fenetre.ficheOuverte = chemin }
                onLireBonus: chemin => fenetre.lire([chemin], 0)
                onMenuBonus: (chemin, element) => fenetre.ouvrirCartouche(chemin, element)
                onCorriger: fenetre.corrigerTitre(fenetre.ficheOuverte)
                onFermer: fenetre.fermerFiche()
                onMenu: bouton => fenetre.ouvrirCartouche(fenetre.ficheOuverte, bouton, "playlists")
                onMarquer: vu => fenetre.basculerVu(fenetre.ficheOuverte, vu)
            }
            PageSansFiche {
                id: pageSansFiche
                rayon: fenetre.vue
                Keys.onPressed: event => fenetre.toucheSpatiale(event, pageSansFiche, fenetre.focusRail)
                onVisibleChanged: if (visible && Jetons.canape) Qt.callLater(() => fenetre.premierFocus(pageSansFiche))
                visible: fenetre.sansFicheOuverte
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
                marge: fenetre.marge
                onFermer: fenetre.sansFicheOuverte = false
            }
            PageChaines {
                id: pageChaines
                onSortirAGauche: if (Jetons.canape) fenetre.focusRail()
                visible: fenetre.vue === "chaines"
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
                marge: fenetre.marge
                onRegarder: (numero, debut, fin) => fenetre.ouvrirChaine(numero, debut, fin)
                onOuvrirGuide: fenetre.ouvrirGuide()
                niveaux: fenetre.niveauxRadio
                onEcouter: chemin => fenetre.lire([chemin], 0)
                onAjouterRadio: panneauRadio.ouvrir()
                onMenuRadio: (chemin, tuile) => fenetre.ouvrirCartouche(chemin, tuile)
            }

            PageReglages {
                id: pageReglages
                Keys.onPressed: event => fenetre.toucheSpatiale(event, pageReglages, fenetre.focusRail)
                visible: fenetre.vue === "reglages"
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
                marge: fenetre.marge
                onDemanderDossier: (rayon, depart) => fenetre.choisirDossier(rayon, depart)
                onDemanderDepart: fenetre.departOuvert = true
                onDemanderVisite: fenetre.visiter("reglages")
                onDemanderRaccourcis: fenetre.aideOuverte = true
            }

            // ---------- Rayon et recherche ----------
            PageRayon { id: pageRayon; hote: fenetre; barreOutils: outils; champRecherche: outils.champ; boutonCanape: outils.boutonCanape; voletDesEtiquettes: voletEtiquettes }

            // ---------- Playlists ----------
            PagePlaylists { id: vuePlaylists; hote: fenetre; barreOutils: outils }

            // ---------- Volet de dépôt : apparaît pendant qu'on glisse une carte ----------
            Rectangle {
                visible: Jetons.glisse
                z: 5
                anchors { right: parent.right; top: bandeau.bottom; bottom: parent.bottom }
                width: 20 * Jetons.u
                color: Jetons.surface
                border.width: 1
                border.color: Jetons.crete
                Column {
                    anchors { fill: parent; margins: 1.2 * Jetons.u }
                    spacing: 0.6 * Jetons.u
                    Titre { text: qsTr("Déposer dans une playlist") }
                    Repeater {
                        model: modelePlaylists
                        Rectangle {
                            id: cible
                            required property bool parRegles
                            visible: !parRegles
                            required property int identifiant
                            required property string nom
                            width: parent.width
                            height: 3.4 * Jetons.u
                            color: depotListe.containsDrag ? Jetons.rayon("playlists").encre : Jetons.surface2
                            Texte { anchors { verticalCenter: parent.verticalCenter; left: parent.left; right: parent.right; margins: 0.9 * Jetons.u }
                text: cible.nom; graisse: 600; color: depotListe.containsDrag ? Jetons.fond : Jetons.texte }
                            DropArea {
                                id: depotListe
                                anchors.fill: parent
                                onDropped: drop => { bibliotheque.ajouterAPlaylist(cible.identifiant, drop.text); drop.accept(); Jetons.glisse = false }
                            }
                        }
                    }
                    Rectangle {
                        width: parent.width
                        height: 3.4 * Jetons.u
                        color: depotNeuf.containsDrag ? Jetons.rayon("playlists").encre : "transparent"
                        border.width: 1
                        border.color: Jetons.trait
                        Texte { anchors { verticalCenter: parent.verticalCenter; left: parent.left; right: parent.right; margins: 0.9 * Jetons.u }
                text: qsTr("Nouvelle playlist"); color: depotNeuf.containsDrag ? Jetons.fond : Jetons.texte }
                        DropArea {
                            id: depotNeuf
                            anchors.fill: parent
                            onDropped: drop => { nomPlaylist.demander(drop.text); drop.accept(); Jetons.glisse = false }
                        }
                    }
                }
            }
        }

        // --- Barre de lecture : la seule grande surface claire, pour ce qui joue ---
        BarreMusique { id: pied; hote: fenetre; volet: voletSuite }
    }

    BandeauMarquage {
        id: bandeauMarquage
        enabled: !fenetre.voileSurTout
        parent: scene
        z: 2      // au-dessus de la bibliothèque (1), sous les demandes et les volets
        visible: phrase !== "" && !fenetre.videoOuverte
        anchors { left: parent.left; leftMargin: rail.width; right: parent.right; bottom: parent.bottom; bottomMargin: pied.height }
    }
    NomPlaylist { id: nomPlaylist; hote: fenetre; parent: scene; anchors.fill: parent; z: 3 }
    Cartouche { id: cartouche; hote: fenetre; enabled: !fenetre.visiteOuverte; parent: scene; anchors.fill: parent; z: 3 }
    Corriger { id: panneauCorriger; hote: fenetre; parent: scene; anchors.fill: parent; z: 3; onCorrige: (cible, nouvelle) => fenetre.suivreCorrection(cible, nouvelle) }

    // ================= Lecteur vidéo : habillage par-dessus l'image =================
    HabillageLecteur { id: habillage; hote: fenetre; parent: scene; voletReglages: voletReglages; voletSuite: voletSuite }

    // Volet « À suivre » : la file, à droite de l'image comme le volet Image et son (l'un ferme l'autre).
    VoletSuite { id: voletSuite; hote: fenetre; lecteurHabille: habillage; couche: scene; barreClaire: pied }
    // Volet Image et son : à droite de l'image, au-dessus de la barre de commandes.
    VoletImageSon {
        id: voletReglages
        Keys.onPressed: event => fenetre.toucheSpatiale(event, voletReglages, null)
        onVisibleChanged: if (visible && Jetons.canape) Qt.callLater(() => fenetre.premierFocus(voletReglages))
        parent: habillage
        visible: false
        chemin: fenetre.enCours.chemin || ""
        sortie: lecteur.sortieSon
        serie: fenetre.enCours.serie || ""
        enChaine: fenetre.enChaine
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom; rightMargin: fenetre.marge; topMargin: fenetre.margeV; bottomMargin: habillage.barreLecture.height + 0.8 * Jetons.u }
        onComparer: actif => { lecteur.comparer(actif); fenetre.compare = actif }
    }
    // Étiquettes de la comparaison : posées de part et d'autre du filet que dessine le lecteur au milieu de l'image.
    // Le Repeater vit dans un cadre rattaché à l'habillage : rattacher chaque étiquette une à une
    // le privait de ses voisines au moment de les empiler (avertissement « stackAfter » à chaque lancement).
    Item {
        parent: habillage
        anchors.fill: parent
        visible: fenetre.compare
        Repeater {
            model: [{ texte: qsTr("Réglée"), cote: -1 }, { texte: qsTr("D'origine"), cote: 1 }]
            Rectangle {
                required property var modelData
                x: parent.width / 2 + (modelData.cote < 0 ? -width - Jetons.u : Jetons.u)
                y: fenetre.margeV + 4 * Jetons.u
                width: etiquette.implicitWidth + 1.4 * Jetons.u; height: 2.2 * Jetons.u
                color: Jetons.fond; border.width: 1; border.color: Jetons.crete
                Texte { id: etiquette; anchors.centerIn: parent; text: parent.modelData.texte; color: Jetons.crete }
            }
        }
    }
    // Proposition : une image étroite (4/3) peut remplir l'écran. Le choix est retenu pour le dossier.
    Rectangle {
        id: proposition
        parent: habillage
        readonly property bool utile: {
            reglages.version
            // Pas pendant le carton de fin d'épisode : elle le recouvrirait, et l'image n'y est qu'une vignette.
            return fenetre.videoOuverte && fenetre.episodePropose === "" && lecteur.imageEtroite && !fenetre.propositionTraitee && reglages.valeur("proposer_format") === "proposer"
                && reglages.pour(fenetre.enCours.chemin || "", "format").niveau === "general"
        }
        function retenir(format) {
            reglages.reglerTitre(fenetre.enCours.chemin, "format", format)
            reglages.etendreAuDossier(fenetre.enCours.chemin, "format")
            fenetre.propositionTraitee = true
        }
        visible: utile && !voletReglages.visible   // volet ouvert : le format se règle là, inutile de proposer par-dessus
        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: fenetre.margeV + 4 * Jetons.u }
        width: contenuProposition.width + 2 * Jetons.u
        height: contenuProposition.height + 1.6 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.crete
        MouseArea { anchors.fill: parent }
        Column {
            id: contenuProposition
            anchors.centerIn: parent
            spacing: 0.5 * Jetons.u
            Row {
                spacing: 0.7 * Jetons.u
                Texte { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Cette vidéo est plus étroite que l'écran. La faire remplir l'écran ?") }
                Bouton { texte: qsTr("Remplir"); onClique: proposition.retenir("remplir") }
                Bouton { texte: qsTr("Garder les bandes"); onClique: proposition.retenir("original") }
            }
            Texte { color: Jetons.texte2; taille: 0.85 * Jetons.u; text: qsTr("Votre choix sera retenu pour ce dossier.") }
        }
    }

    // --- Mise à jour et blocage à distance (voir maj.py) ---
    // Suspendue : blocage décidé par l'éditeur, ou mise à jour déclarée obligatoire. Rien d'autre ne bloque.
    readonly property bool suspendue: veille.bloquee || veille.miseAJour.obligatoire === true
    property bool annonceFermee: false
    onSuspendueChanged: {
        if (!suspendue) Qt.callLater(ouvrirFichiers)
        else if (videoOuverte) arreterLecture()
    }

    // Annonce discrète d'une nouvelle version : jamais par-dessus un film.
    Rectangle {
        id: annonceVersion
        enabled: !fenetre.voileSurTout       // comme la page : hors d'atteinte de Tab sous un panneau
        parent: scene
        z: 3
        // Un téléchargement en cours garde l'annonce à l'écran, même par-dessus un film : Mire va se fermer.
        visible: veille.miseAJour.version !== undefined && !fenetre.suspendue && ((!fenetre.videoOuverte && !fenetre.annonceFermee) || veille.etatInstallation === "telechargement" || veille.etatInstallation === "lancement")
        // Un téléviseur rogne les bords : en Canapé, les marges sont celles de la page, au-dessus de la barre de musique.
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: Jetons.canape ? fenetre.marge : 1.5 * Jetons.u; bottomMargin: (Jetons.canape ? fenetre.margeV : 1.5 * Jetons.u) + pied.height }
        // En Canapé, l'annonce tient la télécommande : aucune flèche ne l'atteignait depuis la page.
        // Pendant le téléchargement elle n'a plus de bouton : la page reprend la télécommande, et la rend si l'envoi échoue.
        readonly property bool enMain: Jetons.canape && visible && !fenetre.videoOuverte && !choixAnnonce.occupe
        onEnMainChanged: Qt.callLater(fenetre.rendreFocusALaPage)
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true; onWheel: molette => { molette.accepted = true } }
        width: annonce.width + 2 * Jetons.u
        height: annonce.height + 1.6 * Jetons.u
        color: Jetons.surface
        border.width: 1
        border.color: Jetons.crete
        Column {
            id: annonce
            anchors.centerIn: parent
            spacing: 0.6 * Jetons.u
            Texte { graisse: 600; text: Jetons.phrase(qsTr("Mire %1 est disponible"), veille.miseAJour.version) }
            Texte { visible: text !== ""; width: Math.min(implicitWidth, 28 * Jetons.u); color: Jetons.texte2; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: { langues.code; return veille.miseAJour.notes || "" } }
            ActionsMiseAJour {
                id: choixAnnonce
                hote: fenetre
                libelleRefus: qsTr("Plus tard")
                onRefuse: fenetre.annonceFermee = true
                onTouche: event => { if (event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace) { refuse(); event.accepted = true } }
            }
        }
    }

    Decouverte {
        id: decouverte
        parent: scene
        z: 3
        hote: fenetre
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: Jetons.canape ? fenetre.marge : 1.5 * Jetons.u; bottomMargin: Jetons.canape ? fenetre.margeV : 1.5 * Jetons.u }
        // L'annonce d'une version tient la même place, et passe avant.
        permis: fenetre.vue === "accueil" && !fenetre.videoOuverte && !fenetre.voileSurTout && !fenetre.enEcoute && !fenetre.panneLecture
                && !fenetre.suspendue && !fenetre.profilEnfant && !annonceVersion.visible && !(amorce.ouverture && amorce.ouverture.enCours)
        onVisiter: fenetre.visiter("accueil")
        onRefuser: { ouvert = false; Qt.callLater(fenetre.rendreFocusALaPage) }
        // Noté dès qu'il se montre, et non à la réponse : une seule fois, même si on ferme Mire sans y répondre.
        Timer {
            interval: 600
            running: essai.decouvrir === true && decouverte.permis && !decouverte.ouvert
            onTriggered: if (reglages.valeur("decouvrir") !== "fait") { reglages.regler("decouvrir", "fait"); decouverte.ouvert = true }
        }
    }

    // Voile : recouvre toute l'appli, ne laisse que Quitter (et Télécharger pour une mise à jour obligatoire).
    Rectangle {
        parent: scene
        z: 10
        anchors.fill: parent
        visible: fenetre.suspendue
        color: Jetons.fond
        MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onWheel: function (molette) { molette.accepted = true } }
        MireService {
            anchors.fill: parent
            etat: "calme"; eclat: 0.3; marque: true; largeurCartouche: 40 * Jetons.u
            titre: veille.bloquee ? qsTr("Mire n'est pas disponible") : qsTr("Une mise à jour est nécessaire")
            phrase: veille.bloquee ? qsTr("L'utilisation de l'application est suspendue.")
                    : Jetons.phrase(qsTr("Cette version de Mire ne peut plus être utilisée. Installez la version %1 pour continuer. Votre bibliothèque et vos réglages sont conservés."), veille.miseAJour.version)
            ActionsMiseAJour { id: choixVoile; hote: fenetre; visible: !veille.bloquee; libelleRefus: qsTr("Quitter"); onRefuse: fenetre.close() }
            Bouton { id: quitterVoile; visible: veille.bloquee; texte: qsTr("Quitter"); onClique: fenetre.close() }
            // Rien d'autre ne se choisit sous le voile : son premier bouton prend le focus.
            id: colonneVoile
            readonly property bool enMain: fenetre.suspendue
            onEnMainChanged: Qt.callLater(enMain ? prendre : fenetre.rendreFocusALaPage)
            function prendre() { if (veille.bloquee) quitterVoile.forceActiveFocus(); else choixVoile.reprendreFocus() }
        }
    }

    // Fin des programmes : la mire ronde couvre tout, le temps de se raviser ; puis l'écran s'éteint.
    FinDesProgrammes { hote: fenetre; couche: scene }

    // Attente du rendez-vous du soir : entre la fin du programme et l'heure du film, la chaîne n'a rien à lire.
    // Les barres de la mire, l'horloge et le titre tiennent l'antenne ; à l'heure dite, le film du soir part tout seul.
    EcranAttente { hote: fenetre; parent: scene; z: 8; anchors.fill: parent }

    // Le Guide, chaîne 0 : par-dessus la page et le lecteur, sous la mire de fin des programmes.
    EnEcoute {
        id: enEcouteEcran
        parent: scene
        z: 7
        anchors.fill: parent
        visible: fenetre.enEcoute
        hote: fenetre
        onFermer: fenetre.fermerEnEcoute()
    }
    LeGuide {
        id: leGuide
        parent: scene
        z: 8
        anchors.fill: parent
        visible: fenetre.guideOuvert
        onRegarder: numero => fenetre.ouvrirChaine(numero, -1)
        onZapper: pas => fenetre.zapperDepuisGuide(pas)
        onQuitter: fenetre.fermerGuide()
    }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.guideOuvert && !fenetre.aideOuverte; onActivated: fenetre.fermerGuide() }
    // La touche 0 pendant une chaîne (ou l'attente du film du soir) mène au Guide, comme sur un téléviseur.
    // Seulement image à l'écran : pendant la chaîne Musique on reste sur les pages, où un 0 peut se taper dans un champ.
    Shortcut { sequence: "0"; enabled: ((fenetre.enChaine && fenetre.videoOuverte) || fenetre.enAttente) && !voletReglages.visible && !fenetre.aideOuverte; onActivated: fenetre.ouvrirGuide() }

    // Lecture impossible : « Pas de signal », sur l'image pendant une vidéo, sur la page pour un morceau ou une radio.
    MireService {
        id: panne
        parent: scene
        z: 8
        visible: fenetre.panneLecture
        readonly property real debutZone: fenetre.videoOuverte ? 0 : rail.width
        x: debutZone; width: parent.width - debutZone; height: parent.height
        etat: "panne"
        phrase: fenetre.radioEnCours ? qsTr("Cette radio ne répond pas. Elle est peut-être fermée, ou la connexion est coupée.")
            : qsTr("Ce fichier n'a pas pu être ouvert. Il est peut-être incomplet, ou le disque est injoignable.")
        function fermer() { fenetre.panneLecture = false; fenetre.arreterLecture() }
        // À la fermeture, hors vidéo et en Canapé, le focus retourne à la page : le bouton qui l'avait vient de disparaître,
        // et sans lui plus aucune flèche ne répondrait. (Pendant une vidéo, les raccourcis du lecteur suffisent.)
        onVisibleChanged: {
            if (visible) boutonReessayer.forceActiveFocus()
            else Qt.callLater(fenetre.rendreFocusALaPage)
        }
        function toucheRetour(event) { return event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace }
        // La mire couvre la page : un clic à côté du cartouche ne doit pas atteindre ce qui est dessous.
        MouseArea { parent: panne; anchors.fill: parent; z: -1; acceptedButtons: Qt.AllButtons }
        Bouton {
            id: boutonReessayer
            texte: qsTr("Réessayer"); principal: true
            onClique: { fenetre.panneLecture = false; lecteur.rouvrir() }
            Keys.onPressed: event => { if (panne.toucheRetour(event)) { panne.fermer(); event.accepted = true }
                                       else fenetre.toucheVoisins(event, { droite: boutonFermerPanne }) }
        }
        Bouton {
            id: boutonFermerPanne
            texte: qsTr("Fermer")
            onClique: panne.fermer()
            Keys.onPressed: event => { if (panne.toucheRetour(event)) { panne.fermer(); event.accepted = true }
                                       else fenetre.toucheVoisins(event, { gauche: boutonReessayer }) }
        }
    }

    // Message de l'appli : une piste qui ne peut pas être lue, une chaîne fermée.
    // Hors de l'habillage du lecteur : un morceau ou une radio en échec le montre aussi, par-dessus la bibliothèque.
    Rectangle {
        parent: scene
        z: 7
        visible: fenetre.messageAlerte !== ""
        // Pendant une vidéo, en haut et centré : la barre de lecture tient le bas. Dans la bibliothèque, en bas à gauche de la
        // page, où il ne couvre ni le titre ni les premières cartes.
        readonly property real debutZone: fenetre.videoOuverte ? 0 : rail.width
        readonly property real bordGauche: 2.2 * Jetons.u
        readonly property real bordDroit: Jetons.canape ? fenetre.marge : 1.5 * Jetons.u
        // L'annonce d'une version et « Découvrir Mire » tiennent le coin droit : le message s'arrête avant.
        readonly property real coinPris: annonceVersion.visible ? annonceVersion.width + Jetons.u : decouverte.visible ? decouverte.width + Jetons.u : 0
        readonly property real place: fenetre.videoOuverte ? parent.width * 0.8 : parent.width - debutZone - bordGauche - bordDroit - coinPris
        // Ce qui tient déjà le bas : la barre de musique, puis « Marqué comme vu », dont « Annuler » doit rester à portée.
        readonly property real basPris: pied.height + (bandeauMarquage.visible ? bandeauMarquage.height : 0)
        x: fenetre.videoOuverte ? (parent.width - width) / 2 : debutZone + bordGauche
        y: fenetre.videoOuverte ? fenetre.margeV + 4 * Jetons.u : parent.height - height - basPris - (Jetons.canape ? fenetre.margeV : 1.5 * Jetons.u)
        width: Math.min(mesureAlerte.advanceWidth + 2.2 * Jetons.u, 46 * Jetons.u, place)
        TextMetrics { id: mesureAlerte; font: texteAlerte.font; text: texteAlerte.text }
        height: texteAlerte.implicitHeight + 1.6 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.crete
        Texte { id: texteAlerte; anchors { fill: parent; margins: 0.8 * Jetons.u }
            wrapMode: Text.WordWrap; elide: Text.ElideNone; text: fenetre.messageAlerte }
    }

    // --- Essais automatiques (variables MIRE_*, voir lancer.py) ---
    Component.onCompleted: {
        // L'ouverture, déjà à l'écran : par-dessus tout, avec le clavier. Avant les voiles ouverts plus bas, qui le prennent.
        if (amorce.ouverture) amorce.ouverture.couvrir(scene)
        relireRail()
        relireSeance()
        // La sortie du son d'abord : le volume gardé est celui de cette sortie.
        lecteur.choisirSortieSon(reglages.valeur("sortie_son"))
        lecteur.reglerVolume(reglages.volumeSon(lecteur.sortieSon))
        // Premier lancement : pas encore de dossier, tour jamais fermé. Une bibliothèque déjà garnie ne le voit pas.
        // Ni un lancement par double-clic sur un fichier : on est venu le regarder.
        if (essai.depart > 0 || (reglages.valeur("depart") !== "fait" && bibliotheque.dossiers().length === 0 && !ouvreur.aOuvrir())) departOuvert = true
        if (essai.depart > 1) mireReglage.aller(essai.depart - 1)
        if (essai.visite > 0) visiter("accueil")
        if (essai.visite > 1) visite.aller(essai.visite - 1)
        // À plusieurs, Mire demande qui regarde avant de montrer les reprises de quelqu'un.
        relireProfils()
        if (profils.length > 1 && !departOuvert) quiRegardeOuvert = true
        // « fin » n'est pas une page : c'est la mire de fin des programmes, montrée telle quelle pour un essai d'écran.
        if (essai.vue === "fin") finAffichee = true
        else if (essai.vue === "guide") ouvrirGuide()      // « guide » non plus : c'est la chaîne 0, en plein écran
        else if (essai.vue) aller(essai.vue)
        if (essai.section) pageReglages.section = essai.section
    }
    Timer { interval: 4500; running: essai.volet; onTriggered: voletReglages.visible = true }
    Timer { interval: 3500; running: essai.chaine > 0; onTriggered: fenetre.ouvrirChaine(essai.chaine, -1) }
    // Essai : ouvre la page d'une saga du rayon affiché.
    Timer { interval: 3500; running: essai.saga > 0; onTriggered: fenetre.ouvrirCarte("saga:" + essai.saga, 0) }
    // Essai : ouvre la page d'un titre du rayon ; à 2, ouvre aussi le panneau « Corriger » et sa recherche.
    Timer { interval: 3500; running: essai.fiche > 0; onTriggered: {
        if (essai.fiche === 3) { fenetre.sansFicheOuverte = true; return }      // 3 : la page « Sans fiche »
        pageRayon.grille.currentIndex = essai.rang      // une carte de série n'est pas dans cheminsRayon : on la lit dans la grille
        fenetre.ouvrirCarte(bibliotheque.cheminsRayon()[essai.rang] || pageRayon.grille.currentItem.model.chemin, essai.rang); if (essai.fiche > 1) { fenetre.corrigerTitre(fenetre.ficheOuverte || "serie:" + fenetre.serieOuverte); panneauCorriger.chercherFiche() } } }
    Timer { interval: 5000; running: essai.lire && essai.lignee; onTriggered: fenetre.lancerLignee() }
    Timer { interval: 3500; running: essai.lire; onTriggered: {
        const chemins = bibliotheque.cheminsRayon()
        // Dans le rayon Séries, la première carte est une série, pas un fichier : on l'ouvre, puis on lit son premier épisode.
        if (chemins.length > 0 && chemins[0].startsWith("serie:")) { fenetre.ouvrirCarte(chemins[0], 0); fenetre.lire(bibliotheque.cheminsRayon(), 0) }
        else fenetre.lire(chemins, essai.rang) } }
    Timer {
        interval: essai.delaiCapture || (essai.lire ? 5500 : 8000)
        running: essai.capture !== ""
        // Un volet ou un menu ouvert vit au-dessus de la scène et n'est pas dans cette image : pour eux, le geste d'essai « photo ».
        onTriggered: scene.grabToImage(resultat => {
            resultat.saveToFile(essai.capture)
            if (essai.quitter) fenetre.close()
        }, Qt.size(fenetre.width, fenetre.height))
    }
}
