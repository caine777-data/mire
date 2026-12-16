// Fenêtre principale de Mire : rail des rayons, vues (accueil, rayon, playlists, recherche),
// barre de lecture, lecteur vidéo plein cadre. La vidéo mpv est dessinée sous l'interface.
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import Mire

ApplicationWindow {
    id: fenetre
    width: 1440
    height: 900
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
            else if (action === "son_moins") lecteur.changerVolume(-fenetre.pasVolume)
            else if (action === "son_plus") lecteur.changerVolume(fenetre.pasVolume)
            else if (action === "muet") lecteur.basculerMuet()
            else if (action === "piste_son") lecteur.pisteSonSuivante()
            else if (action === "sous_titres") lecteur.sousTitresSuivants()
            else if (action === "generique" && fenetre.dansGenerique) fenetre.passerGenerique()
            // Les Chaînes sont cachées au profil enfant : le téléphone ne les ouvre pas non plus.
            else if (action === "chaine") { if (!fenetre.profilEnfant) fenetre.ouvrirChaine(parseInt(valeur) || 0, -1) }
            else if (action === "soiree") fenetre.soiree = !fenetre.soiree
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
            position: lecteur.position, duree: lecteur.duree, dansGenerique: dansGenerique, muet: lecteur.muet, volume: lecteur.volume, chaine: chaineSuivie.numero || 0, soiree: soiree, aSuivre: aSuivre.length,
            pisteSon: son ? son.libelle : "", sousTitres: texte ? texte.libelle : lecteur.sousTitres.length > 0 ? "Sous-titres : aucun" : ""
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
        return reste > 0 ? "Fiches en ligne : encore " + reste + (reste > 1 ? " titres" : " titre") : ""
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
    function boutonDuRayon() { return pageRayon.boutonDossier }
    // Lit la saga ouverte à partir du premier film pas encore vu ; les suivants s'enchaînent.
    function lireSaga() { lire(bibliotheque.cheminsRayon(), sagaDecrite.rangSuivant || 0) }
    property string ficheOuverte: ""     // chemin du film dont on regarde la page (voir FicheTitre.qml)
    property int fichesRestantes: fiches.restant()      // fiches en ligne encore à chercher (voir fiches.py)
    property int rangFiche: 0            // sa place dans le rayon, pour que la lecture enchaîne sur les suivants
    property bool sansFicheOuverte: false               // page des titres non reconnus (voir PageSansFiche.qml)
    property int nombreSansFiche: bibliotheque.titresSansFiche().length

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
        else if (cle === "recherche") bibliotheque.chercher(saisie.text)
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
    function lire(chemins, rang, traite) {
        if (!chemins.length) return
        dUneTraite = traite === true
        // Ouvrir un titre par les voies ordinaires fait quitter la chaîne suivie.
        chaineSuivie = ({})
        extraitsLus = []
        file = chemins
        rangFile = rang
        lancer()
    }
    // position : où prendre le titre, en secondes ; sans elle, le réglage « Reprise » décide.
    function lancer(position) {
        retirerAnnonceEpisode()
        attente = ({})      // tout titre lancé, d'où qu'il vienne, met fin à l'attente du rendez-vous
        guideOuvert = false     // et au Guide (un titre lancé du téléphone ne joue pas dessous)
        // Et rallume l'écran : un titre lancé du téléphone ne doit pas jouer sous la mire de fin ou dans le noir.
        finAffichee = false
        eteint = false
        enCours = bibliotheque.infos(file[rangFile])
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
        lecteur.garderTrace(chaineSuivie.enDirect !== true && !extrait)
        habillage.montrer()
    }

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
        if (debutExtrait < 0) {
            debutExtrait = lecteur.position
            dire("Début de l'extrait noté à " + Jetons.minutage(debutExtrait, lecteur.duree) + ". Avancez jusqu'à sa fin, puis marquez-la.")
            return
        }
        if (bibliotheque.noterExtrait(enCours.chemin, debutExtrait, lecteur.position))
            dire("Extrait noté de " + Jetons.minutage(debutExtrait, lecteur.duree) + " à " + Jetons.minutage(lecteur.position, lecteur.duree) + ". Vous le retrouvez dans Playlists, sous « Extraits ».")
        else dire("Extrait refusé : la fin doit venir après le début. Recommencez par le début.")
        debutExtrait = -1
    }
    Connections {
        target: lecteur
        function onPositionChanged() {
            const extrait = fenetre.extraitEnCours()
            if (!extrait || lecteur.chemin !== extrait.chemin) return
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
            dire(trouveParLeSon ? "Générique oublié pour cet épisode." : "Repère du générique oublié pour cette saison.")
        } else if (debutMarque < 0) {
            debutMarque = lecteur.position
            dire("Début du générique noté à " + Jetons.minutage(debutMarque, lecteur.duree) + ". Avancez jusqu'à sa fin, puis marquez-la.")
        } else {
            if (bibliotheque.marquerGenerique(enCours.chemin, debutMarque, lecteur.position)) {
                repereSaison = bibliotheque.generique(enCours.chemin)
                repereEpisode = bibliotheque.generiqueEpisode(enCours.chemin)
                dire("Générique noté de " + Jetons.minutage(repereSaison.debut, lecteur.duree) + " à " + Jetons.minutage(repereSaison.fin, lecteur.duree) + ", pour toute la saison " + enCours.saison + ".")
            } else dire("Repère refusé : un générique dure entre 15 secondes et 4 minutes. Recommencez par le début.")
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
    function ouvrirChaine(numero, debut) {
        const description = chaines.lecture(numero, debut)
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
        if (Jetons.canape) Qt.callLater(entrerContenu)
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
        if (Jetons.canape) Qt.callLater(entrerContenu)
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
    readonly property int ligneeRestante: ligneeDe === "" ? 0 : aSuivre.filter(chemin => ligneeRaisons[chemin] !== undefined).length
    // Une file vidée (profil changé, tout retiré, tout lu) arrête la lignée d'elle-même.
    readonly property bool ligneeEnRoute: ligneeRestante > 0
    // Pourquoi aucune lignée ne part du morceau en cours ; "" tant qu'on n'a pas essayé. Calculé au clic seulement :
    // composer une fournée lit tout le rayon (250 ms à 80 000 morceaux), à ne pas refaire à chaque morceau (audit 0.61, I4).
    property string refusDeLignee: ""
    function ajouterALaLignee() { recevoirFournee(bibliotheque.lignee(ligneeDe, ligneeDeja)) }
    function recevoirFournee(fournee) {
        if (fournee.length === 0) { ligneeEpuisee = true; return }
        const raisons = Object.assign({}, ligneeRaisons)
        for (const morceau of fournee) raisons[morceau.chemin] = morceau.raison
        ligneeRaisons = raisons
        ligneeDeja = ligneeDeja.concat(fournee.map(morceau => morceau.chemin))
        aSuivre = aSuivre.concat(fournee.map(morceau => morceau.chemin))
    }
    property bool refusMontre: false
    onEnCoursChanged: { refusMontre = false; refusDeLignee = "" }
    Timer { interval: 4000; running: fenetre.refusMontre; onTriggered: fenetre.refusMontre = false }
    function montrerLaSuite() { voletReglages.visible = false; voletSuite.ouvert = true }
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
        if (ligneeEnRoute && !ligneeEpuisee && ligneeRestante <= ligneeSeuil) ajouterALaLignee()
    }
    function arreterLignee() {
        const raisons = ligneeRaisons
        ligneeDe = ""
        aSuivre = aSuivre.filter(chemin => raisons[chemin] === undefined)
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
    function choisirFin(titres) { titresAvantFin = titres; choixFinOuvert = false }
    property bool finAffichee: false        // la mire de fin, pendant le compte à rebours
    property bool eteint: false             // l'écran noir qui la suit
    // Une minute : le temps de regarder la mire et de se raviser sans se presser (allongé à la demande de Cédric).
    readonly property int delaiExtinctionS: 60
    readonly property string motDeFin: titresAvantFin > 1 ? "fin des programmes dans " + titresAvantFin + " épisodes, vers"
                                     : finDesProgrammes ? "fin des programmes à" : "fin à"
    // Le journal des lectures note d'où vient un titre (voir seances.py).
    onChaineSuivieChanged: seances.situer(chaineSuivie.numero !== undefined ? "Chaîne " + chaineSuivie.numero + " · " + chaineSuivie.nom : "")
    function resterEncore() {
        finAffichee = false
        if (Jetons.canape) Qt.callLater(entrerContenu)
    }
    function eteindre() { finAffichee = false; eteint = true }
    function rallumer() {
        eteint = false
        aller("accueil")
        if (Jetons.canape) Qt.callLater(entrerContenu)
    }
    function finDeTitre() {
        // La fin des programmes passe avant la file et l'enchaînement : on a demandé que tout s'arrête.
        // Un album sur une chaîne va d'abord jusqu'à son dernier morceau.
        if (finDesProgrammes && !(enChaine && rangFile + 1 < file.length)) {
            // Encore des épisodes demandés : le suivant part tout de suite, quel que soit le réglage « Enchaîner »
            // (on vient de dire combien on en voulait). S'il n'y en a plus, la série est finie : fin des programmes.
            const apres = titresAvantFin > 1 ? (rangFile + 1 < file.length ? file[rangFile + 1] : bibliotheque.episodeSuivant(enCours.chemin)) : ""
            if (apres !== "") {
                titresAvantFin--
                if (rangFile + 1 < file.length) suivant(); else lire([apres], 0)
                return
            }
            arreterLecture()
            finAffichee = true
            return
        }
        // La file « À suivre » passe avant tout : on a demandé ces titres exprès, même pendant une chaîne.
        if (aSuivre.length > 0) {
            completerLignee()
            const prochain = aSuivre[0]
            aSuivre = aSuivre.slice(1)
            lire([prochain], 0)
            return
        }
        // Des extraits se lisent l'un après l'autre, puis la lecture s'arrête : le film ne reprend pas derrière.
        if (extraitsLus.length > 0) {
            if (rangFile + 1 < file.length) { rangFile++; lancer() }
            else arreterLecture()
            return
        }
        if (enChaine) {
            // Un album passe morceau après morceau ; après le dernier, ou après un film, on revient à l'antenne.
            if (rangFile + 1 < file.length) { rangFile++; lancer(0) }
            else ouvrirChaine(chaineSuivie.numero, -1)
            return
        }
        // La musique s'enchaîne toujours ; pour la vidéo, c'est le réglage « Enchaîner » qui décide.
        const regle = reglages.valeur("enchainer")
        // L'épisode d'après, même quand la file ne le contient pas : un épisode lancé depuis « Reprendre » est seul dans la sienne.
        const episodeApres = enCours.rayon === "Séries" ? bibliotheque.episodeSuivant(enCours.chemin) : ""
        if (dUneTraite && rangFile + 1 >= file.length) arreterLecture()
        else if (dUneTraite || enCours.genre !== "video" || regle === "toujours" || (regle === "series" && enCours.rayon === "Séries")) {
            if (rangFile + 1 >= file.length && episodeApres !== "") lire([episodeApres], 0)
            else suivant()
        }
        else if (regle === "proposer" && episodeApres !== "") annoncerEpisode(episodeApres)
        else arreterLecture()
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
    readonly property bool voileOuvert: departOuvert || quiRegardeOuvert || enAttente || guideOuvert || finAffichee || eteint || enEcoute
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
        departOuvert = false
        aller("accueil")
        if (Jetons.canape) focusRail()
    }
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
    function ouvrirCarte(chemin, rang) {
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
        else if (Jetons.aFiches(vue)) { rangFiche = rang; ficheOuverte = chemin }
        // La grille porte aussi des cartes qui ne sont pas des titres (stations) : on retrouve le titre par son chemin.
        else { const chemins = bibliotheque.cheminsRayon(); lire(chemins, Math.max(0, chemins.indexOf(chemin))) }
    }
    // --- Télécommande (mode canapé seulement) : la colonne de gauche, le passage au contenu, la touche Retour. ---
    // La règle complète est dans AGENTS.md (« B1, règle de focus »). En mode bureau, ces fonctions ne font rien.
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
        courante.forceActiveFocus()
    }
    function toucheRail(event, entree) {
        if (!Jetons.canape) return
        const entrees = entreesRail()
        const rang = entrees.indexOf(entree)
        if (event.key === Qt.Key_Up && rang > 0) entrees[rang - 1].forceActiveFocus()
        else if (event.key === Qt.Key_Down && rang < entrees.length - 1) entrees[rang + 1].forceActiveFocus()
        else if (event.key === Qt.Key_Right) entrerContenu()
        else if (event.key !== Qt.Key_Up && event.key !== Qt.Key_Down) return
        // Haut sur la première entrée, bas sur la dernière : la touche est prise quand même, le focus ne s'échappe pas.
        event.accepted = true
    }
    function entrerContenu() {
        if (vue === "chaines") { pageChaines.entrerGrille(); return }
        if (enFrise) { pageRayon.frisePerso.entrer(); return }
        if (vue === "reglages") { premierFocus(pageReglages); return }
        if (vue === "playlists") { premierFocus(vuePlaylists); return }
        const cible = vue !== "accueil" ? (pageRayon.grille.visible ? pageRayon.grille : null) : pageAccueil.premiereRangee()
        // Page vide : ses seuls gestes sont les boutons de la mire de service (« Ajouter un dossier »…).
        // Sans cela la télécommande n'y entrait pas, et un rayon vide ne pouvait pas être rempli depuis le canapé.
        if (!cible || cible.count === 0) { premierFocus(vue !== "accueil" ? pageRayon.mireVide : pageAccueil.mireVide); return }
        // Une vue qui n'a encore rien de sélectionné avalerait le premier appui sans rien montrer.
        // De même une sélection restée au-delà de la fin, après un rechargement.
        if (cible.currentIndex < 0 || cible.currentIndex >= cible.count) cible.currentIndex = 0
        cible.forceActiveFocus()
    }
    // Flèches d'un bouton vers ses voisins. « voisins » : { gauche, droite, haut, bas }, chacun un élément, une fonction,
    // ou une liste dont le premier élément visible l'emporte (un bouton masqué laisse passer au suivant).
    function toucheVoisins(event, voisins) {
        if (!Jetons.canape) return
        const sens = event.key === Qt.Key_Left ? "gauche" : event.key === Qt.Key_Right ? "droite"
                   : event.key === Qt.Key_Up ? "haut" : event.key === Qt.Key_Down ? "bas" : ""
        if (sens === "") return
        event.accepted = true
        for (const cible of [].concat(voisins[sens] || [])) {
            if (typeof cible === "function") { cible(); return }
            if (cible && cible.visible && cible.enabled) { cible.forceActiveFocus(); return }
        }
    }
    // --- Télécommande, dans le lecteur. « barreEnMain » : la barre a été appelée par une touche, les flèches la parcourent. ---
    function boutonsDe(racine, trouves) {
        for (const enfant of racine.children) {
            if (!enfant.visible) continue
            if (enfant.texte !== undefined && enfant.clique !== undefined) trouves.push(enfant)
            else boutonsDe(enfant, trouves)
        }
        return trouves
    }
    // Dans l'ordre de l'écran : retour, déplacements, lecture ou pause, réglages.
    function boutonsBarre() { return boutonsDe(habillage.commandesDroite, boutonsDe(habillage.commandesGauche, [habillage.retour]).concat([habillage.boutonLecture])) }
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
    // --- Télécommande : navigation par voisinage, pour les pages faites de boutons (fiche, « Sans fiche », Réglages,
    // Playlists, volet « Image et son »). La flèche mène à l'élément atteignable le plus proche dans sa direction. ---
    readonly property real poidsAvance: 13      // la distance dans le sens de la flèche pèse bien plus que l'écart de travers : on va d'abord à la ligne voisine
    function atteignables(racine, trouves) {
        for (const enfant of racine.children) {
            if (!enfant.visible || enfant.enabled === false) continue
            // Un élément atteignable n'est pas fouillé : une grille ou un bouton gère lui-même ce qu'il contient.
            if (enfant.activeFocusOnTab === true && enfant.width > 0 && enfant.height > 0) trouves.push(enfant)
            else atteignables(enfant, trouves)
        }
        return trouves
    }
    function centre(element) { return element.mapToItem(null, element.width / 2, element.height / 2) }
    function montrerEntier(element) {
        // Dans une page qui défile, l'élément qui reçoit le focus est ramené dans la partie visible.
        for (let parent = element.parent; parent; parent = parent.parent) {
            const defilant = parent.parent
            if (!defilant || defilant.contentItem !== parent || defilant.contentY === undefined) continue
            const haut = element.mapToItem(parent, 0, 0).y
            const marge = 2 * Jetons.u
            if (haut - marge < defilant.contentY) defilant.contentY = Math.max(0, haut - marge)
            else if (haut + element.height + marge > defilant.contentY + defilant.height) defilant.contentY = haut + element.height + marge - defilant.height
            return
        }
    }
    function prendreFocus(element) { element.forceActiveFocus(); montrerEntier(element) }
    function premierFocus(racine) {
        // L'élément le plus haut, puis le plus à gauche.
        const trouves = atteignables(racine, [])
        if (trouves.length === 0) return false
        trouves.sort((a, b) => { const pa = centre(a), pb = centre(b); return pa.y - pb.y || pa.x - pb.x })
        prendreFocus(trouves[0])
        return true
    }
    function toucheSpatiale(event, racine, sortieGauche, sortieHaut) {
        if (!Jetons.canape) return
        const sens = event.key === Qt.Key_Left ? [-1, 0] : event.key === Qt.Key_Right ? [1, 0]
                   : event.key === Qt.Key_Up ? [0, -1] : event.key === Qt.Key_Down ? [0, 1] : null
        if (!sens) return
        event.accepted = true
        const depart = fenetre.activeFocusItem
        const cadre = element => { const p = element.mapToItem(null, 0, 0); return { x: p.x, y: p.y, l: element.width, h: element.height } }
        const d = depart ? cadre(depart) : { x: 0, y: 0, l: 0, h: 0 }
        const horizontal = sens[0] !== 0
        let meilleur = null, cout = Infinity
        for (const candidat of atteignables(racine, [])) {
            if (candidat === depart) continue
            const c = cadre(candidat)
            // Distance entre les bords qui se font face : le candidat doit être franchement de ce côté-là.
            const avance = horizontal ? (sens[0] > 0 ? c.x - (d.x + d.l) : d.x - (c.x + c.l)) : (sens[1] > 0 ? c.y - (d.y + d.h) : d.y - (c.y + c.h))
            if (avance < -1) continue
            // Un candidat qui fait face au départ n'a aucun écart de travers ; de biais, l'écart se mesure entre les centres.
            const face = horizontal ? c.y < d.y + d.h && c.y + c.h > d.y : c.x < d.x + d.l && c.x + c.l > d.x
            const travers = face ? 0 : horizontal ? (c.y + c.h / 2) - (d.y + d.h / 2) : (c.x + c.l / 2) - (d.x + d.l / 2)
            const prix = poidsAvance * avance * avance + travers * travers
            if (prix < cout) { meilleur = candidat; cout = prix }
        }
        if (meilleur) prendreFocus(meilleur)
        else if (sens[0] === -1 && sortieGauche) sortieGauche()
        else if (sens[1] === -1 && sortieHaut) sortieHaut()
        else if (sens[1] === 1 && racine !== boutonsPied) entrerPied()
    }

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
    onVideoOuverteChanged: if (videoOuverte) enEcoute = false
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
        else toucheSpatiale(event, boutonsPied, null)
    }

    // Le bouton de l'en-tête d'une série. Hors série, l'en-tête existe encore, replié : son bouton prendrait le focus sans se voir.
    function boutonSerie() {
        const enTete = pageRayon.grille.headerItem
        if (!enTete) return null
        return serieOuverte !== "" ? enTete.boutonAutreSerie : sagaOuverte ? enTete.boutonLireSaga : null
    }
    function remonter() {
        if (piedEnMain) { sortirPied(); return }
        // Un cran à la fois : de la page d'une série à la liste des séries, puis du contenu à la colonne.
        // La grille se recharge : la première carte n'est sélectionnable qu'au tour suivant.
        // On retrouve la série que l'on vient de quitter, pas la première de la liste.
        if ((serieOuverte || sagaOuverte) && retourAccueil) revenirAccueil()
        else if (serieOuverte) { aller("Séries"); Qt.callLater(() => { pageRayon.grille.currentIndex = Math.min(rangSerieOuverte, pageRayon.grille.count - 1); entrerContenu() }) }
        else if (sagaOuverte) fermerSaga()
        else if (albumOuvert) fermerAlbum()
        else focusRail()
    }

    function fermerFiche() {
        ficheOuverte = ""
        pageRayon.grille.forceActiveFocus()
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
    // --- Plein écran : F11, double-clic sur l'image, bouton de la barre de lecture ---
    // L'état d'avant (fenêtre ordinaire ou agrandie) : on y revient en sortant, une fenêtre agrandie ne rétrécit pas.
    property int avantPleinEcran: Window.Windowed
    function basculerPleinEcran() {
        if (visibility === Window.FullScreen) { visibility = avantPleinEcran; return }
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
    function arreterLecture() {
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
    MireReglage { id: mireReglage; parent: scene; z: 15; anchors.fill: parent; hote: fenetre; ouverte: fenetre.departOuvert; onFermer: fenetre.fermerDepart() }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.departOuvert && !fenetre.aideOuverte; onActivated: fenetre.fermerDepart() }
    QuiRegarde { id: quiRegarde; parent: scene; z: 16; anchors.fill: parent; hote: fenetre; ouvert: fenetre.quiRegardeOuvert
        onChoisi: identifiant => fenetre.changerProfil(identifiant); onFermer: fenetre.quiRegardeOuvert = false }
    // Retour arrière sert aussi à corriger le code : il ne ferme que tant qu'on choisit encore.
    Shortcut { sequence: "Escape"; enabled: fenetre.quiRegardeOuvert && !fenetre.departOuvert && !fenetre.aideOuverte; onActivated: fenetre.changerProfil(fenetre.profil.id) }
    Shortcut { sequence: "Backspace"; enabled: fenetre.quiRegardeOuvert && quiRegarde.enAttente === null && !fenetre.departOuvert && !fenetre.aideOuverte; onActivated: fenetre.changerProfil(fenetre.profil.id) }
    FicheRaccourcis { parent: scene; z: 50; anchors.fill: parent; ouverte: fenetre.aideOuverte; onFermer: fenetre.aideOuverte = false }

    // --- Vidéo : dessinée sous toute l'interface ---
    // Racine de la scène : sert aussi aux captures d'essai (la fenêtre elle-même ne se capture pas depuis QML).
    Item { id: scene; anchors.fill: parent }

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

    // --- Raccourcis --- (toute touche ajoutée ici s'ajoute aussi à la liste de FicheRaccourcis.qml)
    // Ceux du lecteur et le Retour de la bibliothèque se taisent pendant « Pas de signal » (panneLecture) :
    // un raccourci passe avant la touche d'un bouton, et la mire n'aurait jamais reçu OK, Retour ni les flèches.
    Shortcut { sequence: "F1"; onActivated: fenetre.aideOuverte = !fenetre.aideOuverte }
    // « ? » reste une lettre dans un champ de saisie.
    Shortcut { sequence: "?"; enabled: !(fenetre.activeFocusItem && fenetre.activeFocusItem.cursorPosition !== undefined); onActivated: fenetre.aideOuverte = !fenetre.aideOuverte }
    // Fiche ouverte, Échap et Retour ne font que la fermer : les autres raccourcis de ces touches se taisent (voir leur « enabled »).
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.aideOuverte; onActivated: fenetre.aideOuverte = false }
    // En Bureau, Entrée lance l'épisode annoncé. En Canapé, c'est le bouton du carton qui a le focus qui répond (cartonEnMain).
    Shortcut { sequences: ["Return", "Enter"]; enabled: fenetre.episodePropose !== "" && !fenetre.aideOuverte && !fenetre.cartonEnMain; onActivated: fenetre.lancerEpisodePropose() }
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
    Shortcut { sequences: ["Left", "Up"]; enabled: fenetre.cartonEnMain && !fenetre.aideOuverte; onActivated: fenetre.focusCarton(-1) }
    Shortcut { sequences: ["Right", "Down"]; enabled: fenetre.cartonEnMain && !fenetre.aideOuverte; onActivated: fenetre.focusCarton(1) }
    Shortcut { sequence: "Space"; enabled: lecteur.chemin !== "" && !saisie.activeFocus && !fenetre.panneLecture; onActivated: lecteur.basculerPause() }
    Shortcut { sequence: "Left"; enabled: !fenetre.panneLecture && fenetre.videoOuverte && !fenetre.telecommandeSurBarre && !fenetre.cartonEnMain && !(Jetons.canape && voletReglages.visible); onActivated: { lecteur.sauter(-fenetre.sautArriere); habillage.montrer() } }
    Shortcut { sequence: "Right"; enabled: !fenetre.panneLecture && fenetre.videoOuverte && !fenetre.telecommandeSurBarre && !fenetre.cartonEnMain && !(Jetons.canape && voletReglages.visible); onActivated: { lecteur.sauter(fenetre.sautAvant); habillage.montrer() } }
    Shortcut { sequence: "Escape"; enabled: !fenetre.aideOuverte && !fenetre.panneLecture && (fenetre.videoOuverte && !Jetons.canape)
        // En plein écran, Échap en sort d'abord et la vidéo continue ; un second appui arrête la lecture.
        // Le panneau « fin après N épisodes » ouvert, Échap le referme seulement (audit 0.61, C5).
        onActivated: fenetre.choixFinOuvert ? fenetre.choixFinOuvert = false
                   : fenetre.visibility === Window.FullScreen ? fenetre.basculerPleinEcran() : fenetre.arreterLecture() }
    // Télécommande, dans le lecteur (mode canapé). La règle est dans AGENTS.md ; les fonctions sont plus haut.
    readonly property bool telecommandeSurBarre: Jetons.canape && habillage.barreEnMain && habillage.montre
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: !fenetre.aideOuverte && !fenetre.panneLecture && (fenetre.videoOuverte && Jetons.canape); onActivated: fenetre.retourLecteur() }
    Shortcut { sequence: "Left"; enabled: !fenetre.panneLecture && fenetre.videoOuverte && fenetre.telecommandeSurBarre && !voletReglages.visible; onActivated: fenetre.focusBarre(-1) }
    Shortcut { sequence: "Right"; enabled: !fenetre.panneLecture && fenetre.videoOuverte && fenetre.telecommandeSurBarre && !voletReglages.visible; onActivated: fenetre.focusBarre(1) }
    Shortcut { sequence: "Up"; enabled: !fenetre.panneLecture && fenetre.videoOuverte && fenetre.telecommandeSurBarre && !voletReglages.visible; onActivated: fenetre.prendreBarre(habillage.retour) }
    Shortcut { sequence: "Down"; enabled: !fenetre.panneLecture && fenetre.videoOuverte && fenetre.telecommandeSurBarre && !voletReglages.visible; onActivated: fenetre.prendreBarre(null) }
    // Barre rangée, hors chaîne (où haut et bas zappent) : haut ou bas l'appellent, Entrée met en pause ou relance.
    Shortcut { sequences: ["Up", "Down"]; enabled: !fenetre.panneLecture && fenetre.videoOuverte && Jetons.canape && !fenetre.telecommandeSurBarre && !fenetre.cartonEnMain && !fenetre.enChaine && !voletReglages.visible; onActivated: fenetre.prendreBarre(null) }
    Shortcut { sequences: ["Return", "Enter"]; enabled: !fenetre.panneLecture && fenetre.videoOuverte && Jetons.canape && !fenetre.telecommandeSurBarre && !fenetre.dansGenerique && !voletReglages.visible && fenetre.episodePropose === ""
        onActivated: { lecteur.basculerPause(); habillage.montrer() } }
    // Volet « À suivre » posé sur la page (pendant un morceau) : Échap et Retour arrière le ferment (audit 0.61, I9).
    // Les autres raccourcis de la page portent !suiteSurPage : deux raccourcis actifs sur une même touche s'annulent.
    readonly property bool suiteSurPage: voletSuite.visible && !videoOuverte
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.suiteSurPage && !fenetre.aideOuverte && !fenetre.voileOuvert && !saisie.activeFocus
        onActivated: fenetre.fermerSuiteSurPage() }
    // En Canapé, le focus était dans le volet : il revient au contenu de la page, sinon plus rien ne l'a.
    function fermerSuiteSurPage() {
        voletSuite.ouvert = false
        if (Jetons.canape) Qt.callLater(fenetre.entrerContenu)
    }
    // « Fichiers à vérifier » : Échap (et Retour arrière en Canapé) rend la page des réglages.
    Shortcut { sequences: Jetons.canape ? ["Escape", "Backspace"] : ["Escape"]
        enabled: pageReglages.visible && pageReglages.aVerifierOuvert && !fenetre.suiteSurPage && !fenetre.aideOuverte && !fenetre.voileOuvert
        onActivated: pageReglages.aVerifierOuvert = false }
    Shortcut { sequence: "Escape"; enabled: !fenetre.aideOuverte && !fenetre.suiteSurPage && (!fenetre.videoOuverte && fenetre.ficheOuverte !== ""); onActivated: fenetre.fermerFiche() }
    Shortcut { sequence: "Backspace"; enabled: !fenetre.aideOuverte && !fenetre.suiteSurPage && (Jetons.canape && !fenetre.videoOuverte && fenetre.ficheOuverte !== ""); onActivated: fenetre.fermerFiche() }
    Shortcut { sequence: "Backspace"; enabled: !fenetre.aideOuverte && !fenetre.suiteSurPage && (Jetons.canape && !fenetre.videoOuverte && fenetre.ficheOuverte === "" && fenetre.sansFicheOuverte)
        onActivated: { fenetre.sansFicheOuverte = false; Qt.callLater(fenetre.entrerContenu) } }
    // Touche Menu (ou M) : le menu de la carte qui a le focus, pour l'ajouter à une playlist sans souris.
    Shortcut { sequences: ["Menu", "M"]; enabled: Jetons.canape && pageRayon.grille.activeFocus && pageRayon.grille.currentItem !== null
        onActivated: { menuCarte.chemin = pageRayon.grille.currentItem.model.chemin; menuCarte.popup(pageRayon.grille.currentItem, Jetons.u, Jetons.u) } }
    // Télécommande : Retour remonte d'un cran dans la bibliothèque (voir retour()). Un champ de saisie garde son Retour arrière.
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: !fenetre.aideOuverte && !fenetre.voileOuvert && !fenetre.panneLecture && !fenetre.suiteSurPage && !(pageReglages.visible && pageReglages.aVerifierOuvert) && (Jetons.canape && !fenetre.videoOuverte && fenetre.ficheOuverte === "" && !fenetre.sansFicheOuverte && !saisie.activeFocus && !voletEtiquettes.visible && !vuePlaylists.menuRegle.visible); onActivated: fenetre.remonter() }
    // Un menu ouvert se referme à Retour, comme à Échap.
    Shortcut { sequence: "Backspace"; enabled: !fenetre.aideOuverte && (Jetons.canape && vuePlaylists.menuRegle.visible); onActivated: vuePlaylists.menuRegle.close() }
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
    Connections { target: reglages; function onRegle(cle) { if (cle === "episodes_flous" || cle === "") Jetons.episodesFlous = reglages.valeur("episodes_flous") === "oui" } }
    Shortcut { sequence: "Escape"; enabled: !fenetre.aideOuverte && !fenetre.suiteSurPage && (!fenetre.videoOuverte && fenetre.sansFicheOuverte); onActivated: fenetre.sansFicheOuverte = false }
    // Au bureau, Échap referme la page d'une saga et rend le rayon (en Canapé, c'est « remonter » qui s'en charge).
    Shortcut { sequence: "Escape"; enabled: !fenetre.aideOuverte && !fenetre.voileOuvert && !fenetre.suiteSurPage && !Jetons.canape && !fenetre.videoOuverte && fenetre.sagaOuverte !== 0
                   && fenetre.ficheOuverte === "" && !fenetre.sansFicheOuverte && !saisie.activeFocus && !voletEtiquettes.visible; onActivated: fenetre.fermerSaga() }
    // De même pour un album ouvert.
    Shortcut { sequence: "Escape"; enabled: !fenetre.aideOuverte && !fenetre.voileOuvert && !fenetre.suiteSurPage && !Jetons.canape && !fenetre.videoOuverte && fenetre.albumOuvert !== ""
                   && !saisie.activeFocus && !voletEtiquettes.visible; onActivated: fenetre.fermerAlbum() }
    // Volet ouvert, les flèches gardent leur rôle habituel : on doit pouvoir parcourir ses réglages.
    Shortcut { sequence: "Up"; enabled: fenetre.videoOuverte && fenetre.enChaine && !voletReglages.visible && !fenetre.telecommandeSurBarre; onActivated: fenetre.zapper(1) }
    // Page précédente et page suivante : les touches « chaîne + / − » des télécommandes. Elles valent aussi pour la
    // chaîne Musique, qui joue pendant qu'on parcourt la bibliothèque : là, haut et bas servent à se déplacer.
    Shortcut { sequence: "PgUp"; enabled: fenetre.enChaine && !voletReglages.visible; onActivated: fenetre.zapper(1) }
    Shortcut { sequence: "PgDown"; enabled: fenetre.enChaine && !voletReglages.visible; onActivated: fenetre.zapper(-1) }
    Shortcut { sequence: "Down"; enabled: fenetre.videoOuverte && fenetre.enChaine && !voletReglages.visible && !fenetre.telecommandeSurBarre; onActivated: fenetre.zapper(-1) }
    // Entrée (OK de la télécommande) passe le générique tant que le bouton est à l'écran.
    Shortcut { sequences: ["Return", "Enter"]; enabled: fenetre.dansGenerique && !voletReglages.visible && !fenetre.telecommandeSurBarre; onActivated: fenetre.passerGenerique() }
    Shortcut { sequence: "F11"; onActivated: fenetre.basculerPleinEcran() }

    FolderDialog {
        id: choixDossier
        property string rayon: "Films"
        title: "Dossier à ajouter au rayon " + rayon
        onAccepted: bibliotheque.ajouterDossier(selectedFolder, rayon)
    }

    // Menu d'une carte : même service que le glisser-déposer, au clavier ou au clic droit.
    VoletEtiquettes {
        id: voletEtiquettes
        // Au retour, le focus revient dans le contenu : sans cela la télécommande n'aurait plus rien sous la main.
        onClosed: if (Jetons.canape) Qt.callLater(fenetre.entrerContenu)
    }
    Menu {
        id: menuCarte
        property string chemin: ""
        // Profil enfant : seul « Mettre à la suite » reste. Les autres lignes modifient la bibliothèque de toute
        // la maison (playlists, étiquettes), et une radio retirée ne se retrouve pas depuis ce profil.
        // La carte d'une station n'est pas un titre : rien de ce menu ne s'y applique.
        onAboutToShow: if (chemin.startsWith("station:")) Qt.callLater(close)
        Instantiator {
            model: modelePlaylists
            delegate: MenuItem {
                required property int identifiant
                required property string nom
                required property bool parRegles
                // Une playlist par règles choisit seule ses titres : on ne peut rien y ajouter à la main.
                visible: !parRegles && !fenetre.profilEnfant
                height: visible ? implicitHeight : 0
                text: "Ajouter à « " + nom + " »"
                onTriggered: bibliotheque.ajouterAPlaylist(identifiant, menuCarte.chemin)
            }
            onObjectAdded: (rang, objet) => menuCarte.insertItem(rang, objet)
            onObjectRemoved: (rang, objet) => menuCarte.removeItem(objet)
        }
        MenuItem {
            text: "Mettre à la suite"
            onTriggered: fenetre.mettreALaSuite(menuCarte.chemin)
        }
        MenuItem {
            visible: !fenetre.profilEnfant
            height: visible ? implicitHeight : 0
            text: "Étiquettes…"
            onTriggered: voletEtiquettes.ouvrir([menuCarte.chemin], bibliotheque.infos(menuCarte.chemin).titre || "")
        }
        MenuItem {
            // Seule une radio se retire d'ici : un fichier se retire en retirant son dossier, dans les réglages.
            visible: radios.estUneAdresse(menuCarte.chemin) && !fenetre.profilEnfant
            height: visible ? implicitHeight : 0
            text: "Retirer cette radio"
            onTriggered: radios.retirer(menuCarte.chemin)
        }
        MenuItem {
            visible: !fenetre.profilEnfant
            height: visible ? implicitHeight : 0
            text: "Nouvelle playlist avec ce titre"
            onTriggered: bibliotheque.ajouterAPlaylist(bibliotheque.creerPlaylist("Nouvelle playlist"), menuCarte.chemin)
        }
    }

    // ================= Interface de la bibliothèque =================
    Rectangle {
        id: appli
        parent: scene
        z: 1
        enabled: !fenetre.suspendue     // sous le voile, rien ne doit rester atteignable au clavier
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

            // Barre d'outils : recherche, mode d'affichage.
            Row {
                id: outils
                anchors { left: parent.left; right: parent.right; top: bandeau.bottom; leftMargin: 2.2 * Jetons.u; rightMargin: fenetre.marge; topMargin: fenetre.margeV }
                spacing: 0.6 * Jetons.u
                TextField {
                    id: saisie
                    width: Math.min(32 * Jetons.u, parent.width - 22 * Jetons.u)
                    height: 2.9 * Jetons.u
                    placeholderText: "Un titre ou un dossier"
                    Accessible.name: "Rechercher un titre ou un dossier"
                    font.family: Jetons.policeTexte
                    font.pixelSize: Jetons.u
                    color: Jetons.texte
                    leftPadding: 0.9 * Jetons.u
                    background: Rectangle { color: Jetons.surface; border.width: saisie.activeFocus ? 0.2 * Jetons.u : 1; border.color: saisie.activeFocus ? Jetons.crete : Jetons.trait }
                    onTextEdited: fenetre.aller("recherche")
                }
                Item { width: parent.width - saisie.width - modeCanape.width - 2 * parent.spacing; height: 1 }
                // Un seul bouton pour les deux modes (voir BoutonBascule.qml). Il garde le nom « modeCanape » : les pages y renvoient le focus.
                BoutonBascule { id: modeCanape; onClique: Jetons.canape = !Jetons.canape
                    Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: fenetre.focusRail, bas: [pageRayon.boutonDossier, pageRayon.boutonSansFiche, fenetre.entrerContenu] }) }
            }

            // ---------- Accueil ----------
            PageAccueil { id: pageAccueil; hote: fenetre; barreOutils: outils; zoneContenu: contenu; boutonCanape: modeCanape; menuDeCarte: menuCarte }

            // ---------- Réglages ----------
            FicheTitre {
                id: ficheTitre
                Keys.onPressed: event => fenetre.toucheSpatiale(event, ficheTitre, fenetre.focusRail)
                visible: fenetre.ficheOuverte !== ""
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
                marge: fenetre.marge
                chemin: fenetre.ficheOuverte
                // Le film ouvert par la rangée des titres liés peut ne pas être dans la grille affichée (recherche) : on le lit seul.
                onLire: { const liste = bibliotheque.cheminsRayon(), rang = liste.indexOf(fenetre.ficheOuverte)
                    if (rang >= 0) fenetre.lire(liste, rang); else fenetre.lire([fenetre.ficheOuverte], 0) }
                onOuvrir: chemin => fenetre.ficheOuverte = chemin
                // La version retenue prend la place de l'autre dans le rayon : la page suit.
                onVersionChoisie: chemin => { bibliotheque.choisirVersion(chemin); fenetre.ficheOuverte = chemin }
                onLireBonus: chemin => fenetre.lire([chemin], 0)
                onFermer: fenetre.fermerFiche()
                onMenu: { menuCarte.chemin = fenetre.ficheOuverte; menuCarte.popup() }
            }
            PageSansFiche {
                id: pageSansFiche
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
                onRegarder: (numero, debut) => fenetre.ouvrirChaine(numero, debut)
                onOuvrirGuide: fenetre.ouvrirGuide()
                niveaux: fenetre.niveauxRadio
                onEcouter: chemin => fenetre.lire([chemin], 0)
                onAjouterRadio: panneauRadio.ouvrir()
                onMenuRadio: chemin => { menuCarte.chemin = chemin; menuCarte.popup() }
            }

            PageReglages {
                id: pageReglages
                Keys.onPressed: event => fenetre.toucheSpatiale(event, pageReglages, fenetre.focusRail)
                visible: fenetre.vue === "reglages"
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
                marge: fenetre.marge
                onDemanderDossier: (rayon, depart) => fenetre.choisirDossier(rayon, depart)
                onDemanderDepart: fenetre.departOuvert = true
            }

            // ---------- Rayon et recherche ----------
            PageRayon { id: pageRayon; hote: fenetre; barreOutils: outils; champRecherche: saisie; boutonCanape: modeCanape; voletDesEtiquettes: voletEtiquettes; menuDeCarte: menuCarte }

            // ---------- Playlists ----------
            PagePlaylists { id: vuePlaylists; hote: fenetre; barreOutils: outils }

            PanneauRadio { id: panneauRadio; z: 6; anchors.centerIn: parent }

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
                    Titre { text: "Déposer dans une playlist" }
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
                            color: depot.containsDrag ? Jetons.rayon("playlists").encre : Jetons.surface2
                            Texte { anchors { verticalCenter: parent.verticalCenter; left: parent.left; right: parent.right; margins: 0.9 * Jetons.u }
                text: cible.nom; graisse: 600; color: depot.containsDrag ? Jetons.fond : Jetons.texte }
                            DropArea {
                                id: depot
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
                text: "Nouvelle playlist"; color: depotNeuf.containsDrag ? Jetons.fond : Jetons.texte }
                        DropArea {
                            id: depotNeuf
                            anchors.fill: parent
                            onDropped: drop => { bibliotheque.ajouterAPlaylist(bibliotheque.creerPlaylist("Nouvelle playlist"), drop.text); drop.accept(); Jetons.glisse = false }
                        }
                    }
                }
            }
        }

        // --- Barre de lecture : la seule grande surface claire, pour ce qui joue ---
        Rectangle {
            id: pied
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            // Serrée (Canapé, fenêtre étroite) : les boutons passent sur une seconde ligne, sous le titre et la durée.
            height: lecteur.chemin !== "" ? 4.6 * Jetons.u + (piedContenu.serre ? piedContenu.hauteurLigne : 0) + (Jetons.canape ? fenetre.margeV : 0) : 0
            visible: height > 0
            color: Jetons.crete
            // La musique s'arrête pendant que la télécommande est dans la barre : le focus revient au contenu.
            onVisibleChanged: {
                if (!visible && fenetre.piedEnMain) fenetre.sortirPied()
                if (!visible) fenetre.fermerEnEcoute()
            }

            Fil {
                id: filPied
                clair: true
                // Une radio n'a pas de fil à parcourir : on ne revient pas en arrière dans un direct.
                visible: fenetre.enCours.genre !== "radio"
                anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: Jetons.canape ? fenetre.marge : 1.2 * Jetons.u; rightMargin: Jetons.canape ? fenetre.marge : 1.2 * Jetons.u }
                part: lecteur.duree > 0 ? lecteur.position / lecteur.duree : 0
                onChercher: part => lecteur.allerA(part * lecteur.duree)
            }
            Item {
                id: piedContenu
                anchors { left: filPied.left; right: filPied.right; top: filPied.bottom }
                readonly property real hauteurLigne: 3.2 * Jetons.u
                readonly property real ecart: 1.2 * Jetons.u
                // Place laissée aux boutons entre le titre (au moins 12 u) et la durée ; s'ils n'y tiennent pas, seconde ligne
                // (audit designer 0.61, B1 : centrés sur toute la barre, ils recouvraient titre et durée en Canapé).
                readonly property real placeBoutons: width - origineEnCours.width - 0.8 * Jetons.u - 12 * Jetons.u - dureePied.implicitWidth - 2 * ecart
                readonly property bool serre: boutonsPied.implicitWidth > placeBoutons
                height: serre ? 2 * hauteurLigne : hauteurLigne
                // Pastille à l'encre du rayon de ce qui joue.
                Battement { visible: fenetre.radioEnCours; anchors { left: parent.left; verticalCenter: colonneTitre.verticalCenter }
                    // En canapé, on les voit de loin : presque toute la hauteur de la barre.
                    width: (Jetons.canape ? 7 : 3.5) * Jetons.u; height: (Jetons.canape ? 3 : 2.2) * Jetons.u; niveaux: fenetre.niveauxRadio }
                Rectangle { id: origineEnCours; visible: !fenetre.radioEnCours; anchors.verticalCenter: colonneTitre.verticalCenter; width: fenetre.radioEnCours ? (Jetons.canape ? 7 : 3.5) * Jetons.u : 0.7 * Jetons.u; height: width; color: Jetons.rayon(fenetre.enCours.rayon || "accueil").encre; border.width: 1; border.color: "#66000000" }
                Column {
                    id: colonneTitre
                    anchors { left: origineEnCours.right; leftMargin: 0.8 * Jetons.u }
                    y: (piedContenu.hauteurLigne - height) / 2
                    // Seul : jusqu'à la durée ; à côté des boutons : jusqu'à eux.
                    width: (piedContenu.serre ? dureePied.x - piedContenu.ecart : boutonsPied.x - piedContenu.ecart) - x
                    Texte { width: parent.width; text: fenetre.enCours.titre || ""; color: Jetons.fond; graisse: 600 }
                    // Sur une chaîne (la chaîne Musique passe ici, sans image) : son numéro et son nom d'abord, comme sur le bandeau vidéo.
                    Texte { width: parent.width; color: Jetons.fond; opacity: 0.72; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u
                        text: (fenetre.enChaine ? "Chaîne " + fenetre.chaineSuivie.numero + " · " + fenetre.chaineSuivie.nom + " · " : "") + (fenetre.enCours.sousTitre || "") }
                }
                Row {
                    id: boutonsPied
                    // Au centre de la barre quand la place le permet, sinon au plus près du centre sans toucher le titre
                    // ni la durée ; serrée, au centre de la seconde ligne.
                    readonly property real gauche: colonneTitre.x + 12 * Jetons.u + piedContenu.ecart
                    readonly property real droite: dureePied.x - piedContenu.ecart
                    x: piedContenu.serre ? (parent.width - width) / 2
                       : Math.max(gauche, Math.min((parent.width - width) / 2, droite - width))
                    y: (piedContenu.serre ? piedContenu.hauteurLigne : 0) + (piedContenu.hauteurLigne - height) / 2
                    spacing: 0.4 * Jetons.u
                    Keys.onPressed: event => fenetre.touchePied(event)
                    // Une chaîne se prend en route : on n'y saute pas de morceau, on change de chaîne.
                    Bouton { clair: true; texte: "Chaîne −"; visible: fenetre.enChaine; onClique: fenetre.zapper(-1) }
                    Bouton { clair: true; texte: "Précédent"; visible: !fenetre.enChaine && fenetre.file.length > 1; onClique: fenetre.precedent() }
                    Bouton { id: boutonPausePied; clair: true; principal: true; encre: Jetons.fond; surEncre: Jetons.crete; texte: lecteur.enPause ? "Lecture" : "Pause"; onClique: lecteur.basculerPause() }
                    Bouton { clair: true; texte: "Suivant"; visible: !fenetre.enChaine && fenetre.file.length > 1; onClique: fenetre.suivant() }
                    Bouton { clair: true; texte: "Chaîne +"; visible: fenetre.enChaine; onClique: fenetre.zapper(1) }
                    Bouton { clair: true; texte: "Arrêter"; onClique: fenetre.arreterLecture() }
                    // La lignée part d'un morceau : pas d'une radio, ni d'une chaîne (on n'y choisit pas ce qui passe), ni d'un extrait.
                    Bouton {
                        clair: true
                        visible: fenetre.enCours.genre === "audio" && !fenetre.enChaine && fenetre.extraitsLus.length === 0
                        // Estompé quand rien ne peut partir de ce morceau ; un clic dit alors pourquoi.
                        opacity: fenetre.refusDeLignee !== "" ? 0.45 : 1
                        texte: fenetre.refusMontre ? fenetre.refusDeLignee : "Dans la lignée"
                        onClique: fenetre.lancerLignee()
                    }
                    // Sans image, la file n'avait pas de volet : elle en a un ici, comme dans le lecteur vidéo.
                    Bouton {
                        clair: true
                        visible: !fenetre.videoOuverte && fenetre.aSuivre.length > 0
                        texte: "À suivre (" + fenetre.aSuivre.length + ")"
                        onClique: voletSuite.ouvert = !voletSuite.ouvert
                    }
                }
                Texte {
                    id: dureePied
                    anchors.right: parent.right
                    y: (piedContenu.hauteurLigne - height) / 2
                    color: Jetons.fond
                    font.features: ({ "tnum": 1 })
                    text: fenetre.enCours.genre === "radio" ? "En direct" : Jetons.minutage(lecteur.position, lecteur.duree) + " / " + Jetons.minutage(lecteur.duree, lecteur.duree) + " · fin à " + fenetre.heureDeFin()
                }
            }
        }
    }

    // ================= Lecteur vidéo : habillage par-dessus l'image =================
    HabillageLecteur { id: habillage; hote: fenetre; parent: scene; voletReglages: voletReglages; voletSuite: voletSuite; ficheTitre: ficheTitre }

    // Volet « À suivre » : la file, à droite de l'image comme le volet Image et son (l'un ferme l'autre).
    Rectangle {
        id: voletSuite
        property bool ouvert: false
        // Au-delà, le volet dit combien il en reste : une lignée en apporte vingt-cinq d'un coup, plus que la hauteur de l'écran.
        readonly property int lignesMax: 8
        // Pendant un film, dans l'habillage du lecteur ; pendant un morceau, sur la page, au-dessus de la barre claire.
        parent: fenetre.videoOuverte ? habillage : scene
        // Sur la page, il passe devant l'interface (z 1) ; les voiles (mire de réglage, profils, aide) restent devant lui.
        z: fenetre.videoOuverte ? 0 : 4
        // Une file vidée (dernier titre retiré ou lu) referme le volet : il n'aurait plus rien à montrer.
        visible: ouvert && fenetre.aSuivre.length > 0
        onVisibleChanged: {
            if (!visible) ouvert = false
            else if (Jetons.canape) Qt.callLater(() => fenetre.premierFocus(voletSuite))
        }
        Keys.onPressed: event => fenetre.toucheSpatiale(event, voletSuite, null)
        anchors { right: parent.right; top: parent.top; rightMargin: fenetre.marge; topMargin: fenetre.margeV }
        width: 26 * Jetons.u
        height: Math.min(contenuSuite.implicitHeight + 2 * Jetons.u, parent.height - fenetre.margeV - (fenetre.videoOuverte ? habillage.barreLecture.height : pied.height) - 0.8 * Jetons.u)
        color: Jetons.fond; border.width: 1; border.color: Jetons.trait
        clip: true
        MouseArea { anchors.fill: parent }      // un clic entre deux lignes ne traverse pas jusqu'à la page ou à l'image
        Column {
            id: contenuSuite
            anchors { fill: parent; margins: Jetons.u }
            spacing: 0.5 * Jetons.u
            Item {
                width: contenuSuite.width; height: Math.max(titreSuite.height, fermerSuite.height)
                Titre { id: titreSuite; anchors.verticalCenter: parent.verticalCenter; text: "À suivre"; bottomPadding: 0.2 * Jetons.u }
                // Sur la page, rien d'autre ne referme le volet que ce bouton, Échap ou un second appui sur « À suivre ».
                Bouton { id: fermerSuite; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                         texte: "Fermer"
                         onClique: fenetre.videoOuverte ? voletSuite.ouvert = false : fenetre.fermerSuiteSurPage() }
            }
            Row {
                visible: fenetre.ligneeEnRoute
                spacing: 0.5 * Jetons.u
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 0.25 * Jetons.u; height: Jetons.u; color: Jetons.rayon(fenetre.ligneeRayon).encre }
                Texte { width: contenuSuite.width - 0.75 * Jetons.u; elide: Text.ElideRight; graisse: 700; text: "Dans la lignée de " + fenetre.ligneeTitre }
            }
            Repeater {
                model: fenetre.aSuivre.slice(0, voletSuite.lignesMax)
                Row {
                    id: ligneSuite
                    required property string modelData
                    required property int index
                    readonly property var infos: bibliotheque.infos(modelData)
                    // Un titre de la lignée dit pourquoi il est là ; un titre mis de côté à la main n'a rien à justifier.
                    readonly property string raison: fenetre.ligneeEnRoute ? (fenetre.ligneeRaisons[modelData] || "") : ""
                    spacing: 0.4 * Jetons.u
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        width: contenuSuite.width - commandesSuite.width - ligneSuite.spacing
                        Texte { width: parent.width; elide: Text.ElideRight; text: (ligneSuite.index + 1) + ". " + (ligneSuite.infos.titre || "") }
                        Texte {
                            visible: ligneSuite.raison !== ""
                            width: parent.width; elide: Text.ElideRight
                            color: Jetons.texte2; taille: 0.8 * Jetons.u
                            text: ligneSuite.raison + (ligneSuite.infos.sousTitre ? " · " + ligneSuite.infos.sousTitre : "")
                        }
                    }
                    Row {
                        id: commandesSuite
                        spacing: 0.4 * Jetons.u
                        Bouton { texte: "Monter"; enabled: ligneSuite.index > 0; opacity: enabled ? 1 : 0.35; onClique: fenetre.monterDansLaSuite(ligneSuite.index) }
                        Bouton { texte: "Retirer"; onClique: fenetre.retirerDeLaSuite(ligneSuite.index) }
                    }
                }
            }
            Texte {
                visible: fenetre.aSuivre.length > voletSuite.lignesMax
                color: Jetons.texte2
                text: "et " + (fenetre.aSuivre.length - voletSuite.lignesMax) + (fenetre.aSuivre.length - voletSuite.lignesMax > 1 ? " autres" : " autre")
            }
            Bouton { visible: fenetre.ligneeEnRoute; texte: "Arrêter la lignée"; onClique: fenetre.arreterLignee() }
        }
    }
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
            model: [{ texte: "Réglée", cote: -1 }, { texte: "D'origine", cote: 1 }]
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
                Texte { anchors.verticalCenter: parent.verticalCenter; text: "Cette vidéo est plus étroite que l'écran. La faire remplir l'écran ?" }
                Bouton { texte: "Remplir"; onClique: proposition.retenir("remplir") }
                Bouton { texte: "Garder les bandes"; onClique: proposition.retenir("original") }
            }
            Texte { color: Jetons.texte2; taille: 0.85 * Jetons.u; text: "Votre choix sera retenu pour ce dossier." }
        }
    }

    // --- Mise à jour et blocage à distance (voir maj.py) ---
    // Suspendue : blocage décidé par l'éditeur, ou mise à jour déclarée obligatoire. Rien d'autre ne bloque.
    readonly property bool suspendue: veille.bloquee || veille.miseAJour.obligatoire === true
    property bool annonceFermee: false
    onSuspendueChanged: if (suspendue && videoOuverte) arreterLecture()

    // Annonce discrète d'une nouvelle version : jamais par-dessus un film.
    Rectangle {
        parent: scene
        z: 3
        // Un téléchargement en cours garde l'annonce à l'écran, même par-dessus un film : Mire va se fermer.
        visible: veille.miseAJour.version !== undefined && !fenetre.suspendue && ((!fenetre.videoOuverte && !fenetre.annonceFermee) || veille.etatInstallation === "telechargement" || veille.etatInstallation === "lancement")
        anchors { right: parent.right; bottom: parent.bottom; margins: 1.5 * Jetons.u }
        width: annonce.width + 2 * Jetons.u
        height: annonce.height + 1.6 * Jetons.u
        color: Jetons.surface
        border.width: 1
        border.color: Jetons.crete
        Column {
            id: annonce
            anchors.centerIn: parent
            spacing: 0.6 * Jetons.u
            Texte { graisse: 600; text: "Mire " + (veille.miseAJour.version || "") + " est disponible" }
            Texte { visible: text !== ""; width: Math.min(implicitWidth, 28 * Jetons.u); color: Jetons.texte2; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: veille.miseAJour.notes || "" }
            ActionsMiseAJour { libelleRefus: "Plus tard"; onRefuse: fenetre.annonceFermee = true }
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
        Column {
            anchors.centerIn: parent
            width: Math.min(parent.width - 4 * Jetons.u, 44 * Jetons.u)
            spacing: 1.2 * Jetons.u
            Titre { width: parent.width; taille: 2.2 * Jetons.u; wrapMode: Text.WordWrap; text: veille.bloquee ? "Mire n'est pas disponible" : "Une mise à jour est nécessaire" }
            Texte {
                width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone; color: Jetons.texte2
                text: veille.bloquee ? "L'utilisation de l'application est suspendue."
                    : "Cette version de Mire ne peut plus être utilisée. Installez la version " + (veille.miseAJour.version || "") + " pour continuer. Votre bibliothèque et vos réglages sont conservés."
            }
            ActionsMiseAJour { visible: !veille.bloquee; libelleRefus: "Quitter"; onRefuse: fenetre.close() }
            Bouton { visible: veille.bloquee; texte: "Quitter"; onClique: fenetre.close() }
        }
    }

    // Fin des programmes : la mire ronde couvre tout, le temps de se raviser ; puis l'écran s'éteint.
    MireRonde {
        id: mireDeFin
        parent: scene
        z: 9
        anchors.fill: parent
        visible: fenetre.finAffichee
        titre: "Fin des programmes"
        eclat: 0.35         // l'heure du coucher : des barres pleines éclaireraient la pièce
        property int reste: fenetre.delaiExtinctionS
        phrase: "L'écran s'éteint dans " + reste + (reste > 1 ? " secondes" : " seconde") + ". Bonne nuit."
        onVisibleChanged: if (visible) { reste = fenetre.delaiExtinctionS; boutonRester.forceActiveFocus() }
        Timer {
            interval: 1000; repeat: true; running: mireDeFin.visible
            onTriggered: { mireDeFin.reste--; if (mireDeFin.reste <= 0) fenetre.eteindre() }
        }
        function toucheRetour(event) { return event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace }
        // La mire couvre la page : un clic à côté du cartouche ne doit pas atteindre ce qui est dessous.
        MouseArea { parent: mireDeFin; anchors.fill: parent; z: -1; acceptedButtons: Qt.AllButtons }
        // Un fond plein sous le dessin atténué : sans lui la page se verrait au travers.
        Rectangle { parent: mireDeFin; anchors.fill: parent; z: -2; color: Jetons.fond }
        Bouton {
            id: boutonRester
            texte: "Rester encore"; principal: true
            onClique: fenetre.resterEncore()
            Keys.onPressed: event => { if (mireDeFin.toucheRetour(event)) { fenetre.resterEncore(); event.accepted = true }
                                       else fenetre.toucheVoisins(event, { droite: boutonEteindre }) }
        }
        Bouton {
            id: boutonEteindre
            texte: "Éteindre maintenant"
            onClique: fenetre.eteindre()
            Keys.onPressed: event => { if (mireDeFin.toucheRetour(event)) { fenetre.resterEncore(); event.accepted = true }
                                       else fenetre.toucheVoisins(event, { gauche: boutonRester }) }
        }
    }
    // Éteint : du noir, sans pointeur. Une touche ou un clic rallume sur l'accueil.
    Rectangle {
        id: ecranEteint
        parent: scene
        z: 20
        anchors.fill: parent
        visible: fenetre.eteint
        color: "black"
        onVisibleChanged: if (visible) forceActiveFocus()
        Accessible.role: Accessible.Pane
        Accessible.name: "Fin des programmes. L'écran est éteint. Une touche pour rallumer."
        Keys.onPressed: event => { fenetre.rallumer(); event.accepted = true }
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; cursorShape: Qt.BlankCursor; onPressed: fenetre.rallumer() }
        Texte {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 2 * Jetons.u }
            // À peine lisible, exprès : il ne doit pas éclairer la pièce.
            color: Jetons.trait
            text: "Une touche pour rallumer"
        }
    }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.finAffichee && !fenetre.aideOuverte; onActivated: fenetre.resterEncore() }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.eteint; onActivated: fenetre.rallumer() }

    // Attente du rendez-vous du soir : entre la fin du programme et l'heure du film, la chaîne n'a rien à lire.
    // Les barres de la mire, l'horloge et le titre tiennent l'antenne ; à l'heure dite, le film du soir part tout seul.
    Rectangle {
        id: ecranAttente
        parent: scene
        z: 8
        anchors.fill: parent
        visible: fenetre.enAttente
        color: Jetons.fond
        readonly property real opaciteBarres: 0.22      // un fond, pas une mire : le cartouche doit rester seul lisible
        readonly property real tailleHorloge: 5 * Jetons.u
        readonly property real partAfficheMax: 0.34     // largeur de l'affiche, en part de la hauteur de l'écran
        readonly property int lignesResumeMax: 5         // au-delà, le résumé pousserait l'horloge hors du cartouche
        // La fiche du film du soir (affiche, résumé), lue dans la bibliothèque : aucun appel en ligne pendant l'attente.
        readonly property var fiche: fenetre.enAttente && fenetre.attente.chemin ? bibliotheque.fiche(fenetre.attente.chemin) : ({})
        readonly property bool aFiche: (fiche.vignette || "") !== "" || (fiche.resume || "") !== ""
        readonly property var demain: fenetre.attente.demain || ({})
        property real minute: chaines.minute()
        readonly property real reste: Math.max(0, (fenetre.attente.fin || 0) - minute)
        readonly property real part: Math.max(0, Math.min(1, (minute - (fenetre.attente.debut || 0)) / Math.max(0.01, (fenetre.attente.fin || 0) - (fenetre.attente.debut || 0))))
        onVisibleChanged: if (visible) { minute = chaines.minute(); forceActiveFocus() }
        // Les mêmes gestes que les raccourcis posés plus bas, pour les touches qui n'y passent pas : celles de la
        // télécommande sur téléphone arrivent comme des événements ordinaires, que les raccourcis ne voient pas.
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace) fenetre.fermerAttente()
            else if (event.key === Qt.Key_Up || event.key === Qt.Key_PageUp) fenetre.zapperDepuisAttente(1)
            else if (event.key === Qt.Key_Down || event.key === Qt.Key_PageDown) fenetre.zapperDepuisAttente(-1)
            event.accepted = true
        }
        Accessible.role: Accessible.Pane
        Accessible.name: "Chaîne " + (fenetre.attente.chaine || "") + ", " + (fenetre.attente.nom || "") + ". " + (fenetre.attente.titre || "") + ", le film du soir, commence à " + (fenetre.attente.heure || "")
            + (aFiche ? ". " + (fenetre.attente.detail || "") + ". " + (fiche.resume || "") : "")
            + (demain.titre !== undefined ? " Demain à " + demain.heure + " : " + demain.titre + "." : "")
        Timer {
            interval: 1000; repeat: true; running: ecranAttente.visible
            onTriggered: {
                ecranAttente.minute = chaines.minute()
                // L'heure est venue (ou le jour a changé) : on reprend l'antenne, qui lance le film du soir.
                if (ecranAttente.minute >= fenetre.attente.fin || ecranAttente.minute < fenetre.attente.debut) fenetre.ouvrirChaine(fenetre.attente.chaine, -1)
            }
        }
        // L'écran couvre la page : un clic ne doit pas atteindre ce qui est dessous.
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
        Row {
            anchors.fill: parent
            opacity: ecranAttente.opaciteBarres
            Repeater {
                model: Jetons.rayons
                Rectangle { required property var modelData; width: ecranAttente.width / Jetons.rayons.length; height: ecranAttente.height; color: modelData.encre }
            }
        }
        Titre {
            id: nomChaineAttente
            x: fenetre.marge; y: fenetre.marge
            text: (fenetre.attente.chaine || "") + " · " + (fenetre.attente.nom || "")
            color: Jetons.crete
        }
        Column {
            anchors { right: parent.right; top: parent.top; margins: fenetre.marge }
            Titre { anchors.right: parent.right; taille: 2.2 * Jetons.u; graisse: 800; color: Jetons.crete; font.features: ({ "tnum": 1 })
                text: Jetons.heureCourte(ecranAttente.minute); Accessible.ignored: true }
        }
        Rectangle {
            id: cartoucheAttente
            anchors.horizontalCenter: parent.horizontalCenter
            // Centré avec le bandeau « Demain » rangé dessous ; dans une petite fenêtre, il reste sous le nom de la chaîne.
            readonly property real hauteurEnsemble: height + (bandeauDemain.visible ? bandeauDemain.height + bandeauDemain.ecart : 0)
            y: Math.max(nomChaineAttente.y + nomChaineAttente.height + Jetons.u, (parent.height - hauteurEnsemble) / 2)
            width: Math.min((ecranAttente.aFiche ? 62 : 46) * Jetons.u, parent.width * 0.86)
            height: Math.max(affiche.visible ? affiche.height : 0, textesAttente.height) + 4 * Jetons.u
            color: Jetons.fond
            border.width: 1
            border.color: Jetons.trait
            // L'affiche du film, au format des cartes du rayon Films (2/3) et sous le même filet.
            Image {
                id: affiche
                visible: source.toString() !== ""
                x: 2 * Jetons.u
                anchors.verticalCenter: parent.verticalCenter
                // Bornée par la hauteur de l'écran : dans une petite fenêtre, le cartouche ne doit pas couvrir le nom de la chaîne.
                width: Math.min(13 * Jetons.u, ecranAttente.height * ecranAttente.partAfficheMax); height: 1.5 * width
                source: ecranAttente.fiche.vignette || ""
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                sourceSize.width: 480
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 0.25 * Jetons.u; color: Jetons.rayon("Films").encre }
            }
            Column {
                id: textesAttente
                // Avec une fiche, les textes se lisent à gauche, comme une page ; sans elle, l'horloge reste au centre.
                readonly property int cote: ecranAttente.aFiche ? Text.AlignLeft : Text.AlignHCenter
                anchors { left: affiche.visible ? affiche.right : parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 2 * Jetons.u }
                spacing: 0.7 * Jetons.u
                // En grand, l'heure du film et non l'heure qu'il est : « 20:47 » se lisait comme l'heure de début
                // (audit designer 0.61, I8). L'heure courante est en petit, en haut à droite.
                Titre {
                    width: parent.width; horizontalAlignment: textesAttente.cote
                    taille: (ecranAttente.aFiche ? 0.8 : 1) * ecranAttente.tailleHorloge; graisse: 800; color: Jetons.crete; font.features: ({ "tnum": 1 })
                    text: Jetons.heureDite(fenetre.attente.fin || 0)
                    Accessible.ignored: true
                }
                Titre {
                    width: parent.width; horizontalAlignment: textesAttente.cote
                    taille: 1.1 * Jetons.u; graisse: 600; color: Jetons.texte2
                    text: ecranAttente.reste < 1 ? "Dans moins d'une minute" : "Dans " + Math.ceil(ecranAttente.reste) + (Math.ceil(ecranAttente.reste) > 1 ? " minutes" : " minute")
                }
                Titre { width: parent.width; horizontalAlignment: textesAttente.cote; elide: Text.ElideRight; taille: 1.6 * Jetons.u; color: Jetons.crete; text: fenetre.attente.titre || "" }
                Texte {
                    width: parent.width; horizontalAlignment: textesAttente.cote
                    text: ecranAttente.aFiche ? fenetre.attente.detail || "" : "Le film du soir commence à " + (fenetre.attente.heure || "")
                }
                Texte {
                    visible: text !== ""
                    width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideRight; maximumLineCount: ecranAttente.lignesResumeMax
                    color: Jetons.texte2
                    text: ecranAttente.fiche.resume || ""
                }
                Item { width: 1; height: 0.6 * Jetons.u }
                // Le filet avance jusqu'à l'heure du film, à l'encre des Films.
                Rectangle {
                    width: parent.width * (ecranAttente.aFiche ? 1 : 0.8); height: 0.2 * Jetons.u; color: Jetons.surface2
                    x: (parent.width - width) / 2
                    Rectangle { width: parent.width * ecranAttente.part; height: parent.height; color: Jetons.rayon("Films").encre }
                }
                Item { width: 1; height: 0.3 * Jetons.u }
                Texte {
                    width: parent.width; horizontalAlignment: textesAttente.cote; color: Jetons.texte2
                    wrapMode: Text.WordWrap; elide: Text.ElideNone
                    taille: (Jetons.canape ? 1 : 0.85) * Jetons.u
                    text: "Flèches haut et bas : changer de chaîne · " + (Jetons.canape ? "Retour" : "Échap") + " : quitter"
                }
            }
        }
        // Le film de demain : une prévision (voir chaines._film_de_demain), absente quand il ne reste rien à voir.
        Rectangle {
            id: bandeauDemain
            readonly property real ecart: 1.5 * Jetons.u
            visible: ecranAttente.demain.titre !== undefined
            anchors { top: cartoucheAttente.bottom; topMargin: ecart; horizontalCenter: cartoucheAttente.horizontalCenter }
            width: cartoucheAttente.width
            height: 2.8 * Jetons.u
            color: Jetons.fond
            Rectangle { width: 0.3 * Jetons.u; height: parent.height; color: Jetons.rayon("Films").encre }
            Titre {
                id: surtitreDemain
                x: 1.3 * Jetons.u
                anchors.verticalCenter: parent.verticalCenter
                taille: 0.72 * Jetons.u; graisse: 600; color: Jetons.texte2
                text: "DEMAIN À " + (ecranAttente.demain.heure || "").toUpperCase()
            }
            Texte {
                anchors { left: surtitreDemain.right; leftMargin: 1.5 * Jetons.u; right: parent.right; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                text: (ecranAttente.demain.titre || "") + " · " + (ecranAttente.demain.detail || "")
            }
        }
    }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.enAttente && !fenetre.aideOuverte; onActivated: fenetre.fermerAttente() }
    Shortcut { sequences: ["Up", "PgUp"]; enabled: fenetre.enAttente && !fenetre.aideOuverte; onActivated: fenetre.zapperDepuisAttente(1) }
    Shortcut { sequences: ["Down", "PgDown"]; enabled: fenetre.enAttente && !fenetre.aideOuverte; onActivated: fenetre.zapperDepuisAttente(-1) }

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
        phrase: fenetre.radioEnCours ? "Cette radio ne répond pas. Elle est peut-être fermée, ou la connexion est coupée."
            : "Ce fichier n'a pas pu être ouvert. Il est peut-être incomplet, ou le disque est injoignable."
        function fermer() { fenetre.panneLecture = false; fenetre.arreterLecture() }
        // À la fermeture, hors vidéo et en Canapé, le focus retourne à la page : le bouton qui l'avait vient de disparaître,
        // et sans lui plus aucune flèche ne répondrait. (Pendant une vidéo, les raccourcis du lecteur suffisent.)
        onVisibleChanged: {
            if (visible) boutonReessayer.forceActiveFocus()
            else if (Jetons.canape && !fenetre.videoOuverte) Qt.callLater(fenetre.entrerContenu)
        }
        function toucheRetour(event) { return event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace }
        // La mire couvre la page : un clic à côté du cartouche ne doit pas atteindre ce qui est dessous.
        MouseArea { parent: panne; anchors.fill: parent; z: -1; acceptedButtons: Qt.AllButtons }
        Bouton {
            id: boutonReessayer
            texte: "Réessayer"; principal: true
            onClique: { fenetre.panneLecture = false; lecteur.ouvrir(lecteur.chemin, 0) }
            Keys.onPressed: event => { if (panne.toucheRetour(event)) { panne.fermer(); event.accepted = true }
                                       else fenetre.toucheVoisins(event, { droite: boutonFermerPanne }) }
        }
        Bouton {
            id: boutonFermerPanne
            texte: "Fermer"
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
        // Centré sur l'image pendant une vidéo, sur la page (à droite du rail) dans la bibliothèque.
        readonly property real debutZone: fenetre.videoOuverte ? 0 : rail.width
        x: debutZone + (parent.width - debutZone - width) / 2
        anchors { top: parent.top; topMargin: fenetre.margeV + 4 * Jetons.u }
        width: Math.min(46 * Jetons.u, (parent.width - debutZone) * 0.8)
        height: texteAlerte.implicitHeight + 1.6 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.crete
        Texte { id: texteAlerte; anchors { fill: parent; margins: 0.8 * Jetons.u }
            wrapMode: Text.WordWrap; elide: Text.ElideNone; text: fenetre.messageAlerte }
    }

    // --- Ouverture : l'allumage du poste, par-dessus tout, une fois au lancement ---
    Ouverture { parent: scene; z: 20; mode: application.ouverture }

    // --- Essais automatiques (variables MIRE_*, voir lancer.py) ---
    Component.onCompleted: {
        relireRail()
        relireSeance()
        // La sortie du son d'abord : le volume gardé est celui de cette sortie.
        lecteur.choisirSortieSon(reglages.valeur("sortie_son"))
        lecteur.reglerVolume(reglages.volumeSon(lecteur.sortieSon))
        // Premier lancement : pas encore de dossier, tour jamais fermé. Une bibliothèque déjà garnie ne le voit pas.
        if (essai.depart > 0 || (reglages.valeur("depart") !== "fait" && bibliotheque.dossiers().length === 0)) departOuvert = true
        if (essai.depart > 1) mireReglage.aller(essai.depart - 1)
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
    // Essai : ouvre la page du premier film du rayon ; à 2, ouvre aussi « Ce n'est pas le bon film ».
    Timer { interval: 3500; running: essai.fiche > 0; onTriggered: {
        if (essai.fiche === 3) { fenetre.sansFicheOuverte = true; return }      // 3 : la page « Sans fiche »
        fenetre.ouvrirCarte(bibliotheque.cheminsRayon()[essai.rang], essai.rang); if (essai.fiche > 1) ficheTitre.ouvrirChoix() } }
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
