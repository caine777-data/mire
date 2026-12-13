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
            else if (action === "chaine") fenetre.ouvrirChaine(parseInt(valeur) || 0, -1)
            else if (action === "soiree") fenetre.soiree = !fenetre.soiree
            else if (action === "suite") fenetre.mettreALaSuite(valeur)
            else if (action === "suite_monter") fenetre.monterDansLaSuite(parseInt(valeur))
            else if (action === "suite_retirer") fenetre.retirerDeLaSuite(parseInt(valeur))
            // Le téléphone renvoie l'identifiant reçu de la recherche : on ne lit que ce que la bibliothèque connaît.
            else if (action === "lire" && bibliotheque.infos(valeur).chemin !== undefined) fenetre.lire([valeur], 0)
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
    function afficherPerso(mode) { affichagePerso = mode; reglages.regler("affichage_perso", mode); frisePerso.relire() }
    readonly property bool vueRayon: ["Films", "Séries", "Vidéos perso", "Musique"].includes(vue) || rayonCourant.perso === true

    // --- Catégories personnelles et ordre de la colonne de gauche (voir categories.py) ---
    property string cibleDepot: ""       // pendant qu'on glisse une entrée : la clé de celle devant laquelle elle tomberait
    readonly property string finDuRail: "fin"
    function relireRail() { Jetons.personnels = bibliotheque.categories(); Jetons.ordre = bibliotheque.ordreRail() }
    Connections { target: bibliotheque; function onCategoriesChanged() { fenetre.relireRail() } }
    // Où tomberait l'entrée glissée : devant la première entrée dont le milieu est plus bas que le sien.
    function entreeSousLaGlissee(glissee) {
        for (let i = 0; i < rayonsRail.count; i++) {
            const autre = rayonsRail.itemAt(i)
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
        Qt.callLater(() => { const entree = rayonsRail.itemAt(cible); if (entree) entree.forceActiveFocus() })
    }
    property string refusCategorie: ""   // pourquoi le nom proposé est refusé
    function creerCategorie(nom) {
        refusCategorie = bibliotheque.creerCategorie(nom)
        if (refusCategorie !== "") return
        saisieCategorie.text = ""
        // Refermé au tour suivant : la touche Entrée remonte encore jusqu'à l'entrée « + Catégorie », qui rouvrirait le champ.
        Qt.callLater(() => entreeCategorie.saisieOuverte = false)
        aller(nom.trim().split(/\s+/).join(" "))
    }
    function renommerCategorie(nom) {
        barreFiltres.refus = bibliotheque.renommerCategorie(vue, nom)
        if (barreFiltres.refus !== "") return
        barreFiltres.renommage = false
        aller(nom.trim().split(/\s+/).join(" "))
    }
    readonly property real marge: Jetons.canape ? width * 0.05 : 2.2 * Jetons.u   // zone sûre de 5 % sur une télé
    readonly property real margeV: Jetons.canape ? height * 0.05 : 1.4 * Jetons.u

    property int rangSerieOuverte: 0     // place de cette série dans la liste des séries : Retour y ramène le focus
    property string serieOuverte: ""     // série dont on regarde les épisodes, dans le rayon Séries
    // Ce que l'en-tête de la série ouverte affiche (voir bibliotheque.ficheSerie) ; relu quand une fiche en ligne arrive.
    property var serieDecrite: ({})
    onSerieOuverteChanged: serieDecrite = serieOuverte ? bibliotheque.ficheSerie(serieOuverte) : ({})
    property string ficheOuverte: ""     // chemin du film dont on regarde la page (voir FicheTitre.qml)
    property int fichesRestantes: fiches.restant()      // fiches en ligne encore à chercher (voir fiches.py)
    property int rangFiche: 0            // sa place dans le rayon, pour que la lecture enchaîne sur les suivants
    property bool sansFicheOuverte: false               // page des titres non reconnus (voir PageSansFiche.qml)
    property int nombreSansFiche: bibliotheque.titresSansFiche().length

    function aller(cle) {
        vue = cle
        serieOuverte = ""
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
            dire("Début de l'extrait noté à " + Jetons.duree(debutExtrait) + ". Avancez jusqu'à sa fin, puis marquez-la.")
            return
        }
        if (bibliotheque.noterExtrait(enCours.chemin, debutExtrait, lecteur.position))
            dire("Extrait noté de " + Jetons.duree(debutExtrait) + " à " + Jetons.duree(lecteur.position) + ". Vous le retrouvez dans Playlists, sous « Extraits ».")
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
            dire("Début du générique noté à " + Jetons.duree(debutMarque) + ". Avancez jusqu'à sa fin, puis marquez-la.")
        } else {
            if (bibliotheque.marquerGenerique(enCours.chemin, debutMarque, lecteur.position)) {
                repereSaison = bibliotheque.generique(enCours.chemin)
                repereEpisode = bibliotheque.generiqueEpisode(enCours.chemin)
                dire("Générique noté de " + Jetons.duree(repereSaison.debut) + " à " + Jetons.duree(repereSaison.fin) + ", pour toute la saison " + enCours.saison + ".")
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
    onRadioEnCoursChanged: lecteur.mesurerNiveaux(radioEnCours)
    // debut négatif : on prend l'antenne en cours de route ; sinon le programme qui commence à cette minute, depuis le début.
    function ouvrirChaine(numero, debut) {
        const description = chaines.lecture(numero, debut)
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
    }
    // Haut et bas changent de chaîne, comme sur une télécommande.
    function zapper(pas) {
        const numero = chaines.voisine(chaineSuivie.numero, pas)
        if (numero > 0 && numero !== chaineSuivie.numero) ouvrirChaine(numero, -1)
        habillage.montrer()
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
        if (bibliotheque.infos(chemin).chemin === undefined) return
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
    function retirerDeLaSuite(rang) {
        if (rang >= 0 && rang < aSuivre.length) aSuivre = aSuivre.filter((_, i) => i !== rang)
    }
    function finDeTitre() {
        // La file « À suivre » passe avant tout : on a demandé ces titres exprès, même pendant une chaîne.
        if (aSuivre.length > 0) {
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
    property int decompte: 0
    function annoncerEpisode(chemin) {
        titreEpisodePropose = bibliotheque.infos(chemin).titre || ""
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
    // --- Fiche des raccourcis (F1 ou « ? ») : voir FicheRaccourcis.qml. ---
    property bool aideOuverte: false
    function focusSousBandeau() {
        if (listeReprendre.count > 0) listeReprendre.forceActiveFocus()
        else if (listeRecents.count > 0) listeRecents.forceActiveFocus()
    }
    function ouvrirRecent(chemin) {
        // Une saison arrivée d'un coup tient en une carte : elle mène à la série, dans son rayon.
        if (chemin.startsWith("serie:")) { aller("Séries"); ouvrirCarte(chemin, 0) }
        else lire([chemin], 0)
    }
    function ouvrirCarte(chemin, rang) {
        if (chemin.startsWith("serie:")) {
            rangSerieOuverte = Math.max(0, rang)
            serieOuverte = chemin.slice(6); bibliotheque.montrerSerie(serieOuverte)
            // Télécommande : le focus se pose sur le premier épisode de la grille qui vient de se recharger.
            if (Jetons.canape) Qt.callLater(entrerContenu)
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
        for (let i = 0; i < rayonsRail.count; i++) entrees.push(rayonsRail.itemAt(i))
        entrees.push(entreeChaines, entreeCategorie, entreeReglages)
        return entrees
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
        if (enFrise) { frisePerso.entrer(); return }
        if (vue === "reglages") { premierFocus(pageReglages); return }
        if (vue === "playlists") { premierFocus(vuePlaylists); return }
        const cible = vue !== "accueil" ? (grille.visible ? grille : null) : listeReprendre.count > 0 ? listeReprendre : listeRecents
        if (!cible || cible.count === 0) return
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
    function boutonsBarre() { return boutonsDe(commandesDroite, boutonsDe(commandesGauche, [retour])) }
    function prendreBarre(cible) {
        habillage.barreEnMain = true
        habillage.montrer()
        // Sans cible, le premier bouton de la barre : lecture ou pause.
        const boutons = boutonsBarre()
        ;(cible || boutons[1] || retour).forceActiveFocus()
    }
    function focusBarre(pas) {
        habillage.montrer()
        const boutons = boutonsBarre()
        const rang = boutons.indexOf(fenetre.activeFocusItem)
        boutons[rang < 0 ? Math.min(1, boutons.length - 1) : Math.max(0, Math.min(boutons.length - 1, rang + pas))].forceActiveFocus()
    }
    function retourLecteur() {
        if (episodePropose !== "") { arreterLecture(); return }
        if (voletReglages.visible) { voletReglages.visible = false; prendreBarre(boutonImageSon); return }
        if (voletSuite.visible) { voletSuite.ouvert = false; prendreBarre(boutonSoiree); return }
        // Premier appui : la barre vient, focus sur « Retour ». Un second appui, focus resté là, arrête la lecture.
        // Ailleurs dans la barre, Retour ne fait que la ranger : un appui malheureux ne coupe pas le film.
        if (!habillage.montre || !habillage.barreEnMain) prendreBarre(retour)
        else if (retour.activeFocus) arreterLecture()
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
    }

    // Le bouton de l'en-tête d'une série. Hors série, l'en-tête existe encore, replié : son bouton prendrait le focus sans se voir.
    function boutonSerie() { return serieOuverte !== "" && grille.headerItem ? grille.headerItem.boutonAutreSerie : null }
    function remonter() {
        // Un cran à la fois : de la page d'une série à la liste des séries, puis du contenu à la colonne.
        // La grille se recharge : la première carte n'est sélectionnable qu'au tour suivant.
        // On retrouve la série que l'on vient de quitter, pas la première de la liste.
        if (serieOuverte) { aller("Séries"); Qt.callLater(() => { grille.currentIndex = Math.min(rangSerieOuverte, grille.count - 1); entrerContenu() }) }
        else focusRail()
    }

    function fermerFiche() {
        ficheOuverte = ""
        grille.forceActiveFocus()
    }
    function choisirDossier(rayon, depart) {
        choixDossier.rayon = rayon
        if (depart) choixDossier.currentFolder = depart
        choixDossier.open()
    }
    Connections { target: reglages; function onChange() { fenetre.appliquerReglages() } }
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
    }
    function heureDeFin() {
        const fin = new Date(Date.now() + (lecteur.duree - lecteur.position) * 1000)
        return String(fin.getHours()).padStart(2, "0") + ":" + String(fin.getMinutes()).padStart(2, "0")
    }

    // Note la position de reprise, puis laisse Qt défaire sa scène en se cachant : c'est le signal
    // qu'attend le lecteur pour rendre son contexte de dessin et arrêter mpv proprement (voir lecteur.py).
    onClosing: {
        // Une file vide ne remplace pas celle d'hier : tant qu'elle n'est ni reprise ni oubliée, elle reste proposée.
        if (aSuivre.length > 0) reglages.noterSeance(aSuivre, soiree)
        lecteur.arreter()
        lecteur.preparerFermeture()
    }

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
    }
    Timer { id: effacerAlerte; interval: 9000; onTriggered: fenetre.messageAlerte = "" }

    // --- Raccourcis --- (toute touche ajoutée ici s'ajoute aussi à la liste de FicheRaccourcis.qml)
    Shortcut { sequence: "F1"; onActivated: fenetre.aideOuverte = !fenetre.aideOuverte }
    // « ? » reste une lettre dans un champ de saisie.
    Shortcut { sequence: "?"; enabled: !(fenetre.activeFocusItem && fenetre.activeFocusItem.cursorPosition !== undefined); onActivated: fenetre.aideOuverte = !fenetre.aideOuverte }
    // Fiche ouverte, Échap et Retour ne font que la fermer : les autres raccourcis de ces touches se taisent (voir leur « enabled »).
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: fenetre.aideOuverte; onActivated: fenetre.aideOuverte = false }
    Shortcut { sequences: ["Return", "Enter"]; enabled: fenetre.episodePropose !== "" && !fenetre.aideOuverte; onActivated: fenetre.lancerEpisodePropose() }
    Shortcut { sequence: "Space"; enabled: lecteur.chemin !== "" && !saisie.activeFocus; onActivated: lecteur.basculerPause() }
    Shortcut { sequence: "Left"; enabled: fenetre.videoOuverte && !fenetre.telecommandeSurBarre && !(Jetons.canape && voletReglages.visible); onActivated: { lecteur.sauter(-fenetre.sautArriere); habillage.montrer() } }
    Shortcut { sequence: "Right"; enabled: fenetre.videoOuverte && !fenetre.telecommandeSurBarre && !(Jetons.canape && voletReglages.visible); onActivated: { lecteur.sauter(fenetre.sautAvant); habillage.montrer() } }
    Shortcut { sequence: "Escape"; enabled: !fenetre.aideOuverte && (fenetre.videoOuverte && !Jetons.canape); onActivated: fenetre.arreterLecture() }
    // Télécommande, dans le lecteur (mode canapé). La règle est dans AGENTS.md ; les fonctions sont plus haut.
    readonly property bool telecommandeSurBarre: Jetons.canape && habillage.barreEnMain && habillage.montre
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: !fenetre.aideOuverte && (fenetre.videoOuverte && Jetons.canape); onActivated: fenetre.retourLecteur() }
    Shortcut { sequence: "Left"; enabled: fenetre.videoOuverte && fenetre.telecommandeSurBarre && !voletReglages.visible; onActivated: fenetre.focusBarre(-1) }
    Shortcut { sequence: "Right"; enabled: fenetre.videoOuverte && fenetre.telecommandeSurBarre && !voletReglages.visible; onActivated: fenetre.focusBarre(1) }
    Shortcut { sequence: "Up"; enabled: fenetre.videoOuverte && fenetre.telecommandeSurBarre && !voletReglages.visible; onActivated: fenetre.prendreBarre(retour) }
    Shortcut { sequence: "Down"; enabled: fenetre.videoOuverte && fenetre.telecommandeSurBarre && !voletReglages.visible; onActivated: fenetre.prendreBarre(null) }
    // Barre rangée, hors chaîne (où haut et bas zappent) : haut ou bas l'appellent, Entrée met en pause ou relance.
    Shortcut { sequences: ["Up", "Down"]; enabled: fenetre.videoOuverte && Jetons.canape && !fenetre.telecommandeSurBarre && !fenetre.enChaine && !voletReglages.visible; onActivated: fenetre.prendreBarre(null) }
    Shortcut { sequences: ["Return", "Enter"]; enabled: fenetre.videoOuverte && Jetons.canape && !fenetre.telecommandeSurBarre && !fenetre.dansGenerique && !voletReglages.visible && fenetre.episodePropose === ""
        onActivated: { lecteur.basculerPause(); habillage.montrer() } }
    Shortcut { sequence: "Escape"; enabled: !fenetre.aideOuverte && (!fenetre.videoOuverte && fenetre.ficheOuverte !== ""); onActivated: fenetre.fermerFiche() }
    Shortcut { sequence: "Backspace"; enabled: !fenetre.aideOuverte && (Jetons.canape && !fenetre.videoOuverte && fenetre.ficheOuverte !== ""); onActivated: fenetre.fermerFiche() }
    Shortcut { sequence: "Backspace"; enabled: !fenetre.aideOuverte && (Jetons.canape && !fenetre.videoOuverte && fenetre.ficheOuverte === "" && fenetre.sansFicheOuverte)
        onActivated: { fenetre.sansFicheOuverte = false; Qt.callLater(fenetre.entrerContenu) } }
    // Touche Menu (ou M) : le menu de la carte qui a le focus, pour l'ajouter à une playlist sans souris.
    Shortcut { sequences: ["Menu", "M"]; enabled: Jetons.canape && grille.activeFocus && grille.currentItem !== null
        onActivated: { menuCarte.chemin = grille.currentItem.model.chemin; menuCarte.popup(grille.currentItem, Jetons.u, Jetons.u) } }
    // Télécommande : Retour remonte d'un cran dans la bibliothèque (voir retour()). Un champ de saisie garde son Retour arrière.
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: !fenetre.aideOuverte && (Jetons.canape && !fenetre.videoOuverte && fenetre.ficheOuverte === "" && !fenetre.sansFicheOuverte && !saisie.activeFocus && !voletEtiquettes.visible && !menuRegle.visible); onActivated: fenetre.remonter() }
    // Un menu ouvert se referme à Retour, comme à Échap.
    Shortcut { sequence: "Backspace"; enabled: !fenetre.aideOuverte && (Jetons.canape && menuRegle.visible); onActivated: menuRegle.close() }
    // En passant en mode canapé, et au démarrage dans ce mode, le focus se pose sur la colonne : sans lui, aucune flèche ne mène nulle part.
    // Le mode est gardé d'un lancement à l'autre : une télécommande ne peut pas cliquer sur « Canapé ».
    Connections {
        target: Jetons
        function onCanapeChanged() {
            reglages.regler("canape", Jetons.canape ? "oui" : "non")
            if (Jetons.canape) fenetre.focusRail()
        }
    }
    Timer { interval: 0; running: true; onTriggered: if (reglages.valeur("canape") === "oui") Jetons.canape = true }
    Shortcut { sequence: "Escape"; enabled: !fenetre.aideOuverte && (!fenetre.videoOuverte && fenetre.sansFicheOuverte); onActivated: fenetre.sansFicheOuverte = false }
    // Volet ouvert, les flèches gardent leur rôle habituel : on doit pouvoir parcourir ses réglages.
    Shortcut { sequence: "Up"; enabled: fenetre.videoOuverte && fenetre.enChaine && !voletReglages.visible && !fenetre.telecommandeSurBarre; onActivated: fenetre.zapper(1) }
    // Page précédente et page suivante : les touches « chaîne + / − » des télécommandes. Elles valent aussi pour la
    // chaîne Musique, qui joue pendant qu'on parcourt la bibliothèque : là, haut et bas servent à se déplacer.
    Shortcut { sequence: "PgUp"; enabled: fenetre.enChaine && !voletReglages.visible; onActivated: fenetre.zapper(1) }
    Shortcut { sequence: "PgDown"; enabled: fenetre.enChaine && !voletReglages.visible; onActivated: fenetre.zapper(-1) }
    Shortcut { sequence: "Down"; enabled: fenetre.videoOuverte && fenetre.enChaine && !voletReglages.visible && !fenetre.telecommandeSurBarre; onActivated: fenetre.zapper(-1) }
    // Entrée (OK de la télécommande) passe le générique tant que le bouton est à l'écran.
    Shortcut { sequences: ["Return", "Enter"]; enabled: fenetre.dansGenerique && !voletReglages.visible && !fenetre.telecommandeSurBarre; onActivated: fenetre.passerGenerique() }
    Shortcut { sequence: "F11"; onActivated: fenetre.visibility = fenetre.visibility === Window.FullScreen ? Window.Windowed : Window.FullScreen }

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
        // La carte d'une station n'est pas un titre : rien de ce menu ne s'y applique.
        onAboutToShow: if (chemin.startsWith("station:")) Qt.callLater(close)
        Instantiator {
            model: modelePlaylists
            delegate: MenuItem {
                required property int identifiant
                required property string nom
                required property bool parRegles
                // Une playlist par règles choisit seule ses titres : on ne peut rien y ajouter à la main.
                visible: !parRegles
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
            text: "Étiquettes…"
            onTriggered: voletEtiquettes.ouvrir([menuCarte.chemin], bibliotheque.infos(menuCarte.chemin).titre || "")
        }
        MenuItem {
            // Seule une radio se retire d'ici : un fichier se retire en retirant son dossier, dans les réglages.
            visible: radios.estUneAdresse(menuCarte.chemin)
            height: visible ? implicitHeight : 0
            text: "Retirer cette radio"
            onTriggered: radios.retirer(menuCarte.chemin)
        }
        MenuItem {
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
        Rectangle {
            id: rail
            z: 3
            width: 12.5 * Jetons.u + (Jetons.canape ? fenetre.marge : 0)
            anchors { left: parent.left; top: parent.top; bottom: pied.top }
            color: Jetons.surface

            Column {
                anchors { fill: parent; leftMargin: Jetons.canape ? fenetre.marge : 0.6 * Jetons.u; rightMargin: 0.6 * Jetons.u; topMargin: fenetre.margeV }
                spacing: 0.25 * Jetons.u
                Titre { text: "Mire"; graisse: 800; taille: 1.45 * Jetons.u; leftPadding: 0.6 * Jetons.u }
                // Les barres s'animent tant que Mire travaille en fond ; le survol (ou un clic) dit à quoi.
                // Un Item autour des barres : « Barres » est une rangée, elle alignerait la zone de survol et l'étiquette.
                Item {
                    id: barresTitre
                    width: 5 * Jetons.u; height: 0.3 * Jetons.u; x: 0.6 * Jetons.u
                    z: 1
                    readonly property bool enTravail: fenetre.activite !== ""
                    property bool detailMontre: false
                    onEnTravailChanged: if (!enTravail) detailMontre = false
                    Barres { anchors.fill: parent; enTravail: barresTitre.enTravail }
                    // Zone plus haute que les barres (3 px) et qui couvre le titre : facile à viser.
                    Item {
                        y: -2 * Jetons.u; width: parent.width; height: 2.8 * Jetons.u
                        HoverHandler { id: survolBarres }
                        TapHandler { onTapped: barresTitre.detailMontre = !barresTitre.detailMontre }
                    }
                    Rectangle {
                        visible: barresTitre.enTravail && (survolBarres.hovered || barresTitre.detailMontre)
                        y: parent.height + 0.4 * Jetons.u
                        width: detailActivite.implicitWidth + 1.2 * Jetons.u; height: detailActivite.implicitHeight + 0.6 * Jetons.u
                        color: Jetons.surface; border { width: 1; color: Jetons.trait }
                        Texte { id: detailActivite; anchors.centerIn: parent; text: fenetre.activite; taille: 0.87 * Jetons.u; color: Jetons.texte2; elide: Text.ElideNone }
                    }
                }
                Item { width: 1; height: 0.9 * Jetons.u }
                Repeater {
                    id: rayonsRail
                    model: Jetons.rail
                    Rectangle {
                        id: entree
                        required property var modelData
                        readonly property bool actif: fenetre.vue === modelData.cle
                        Accessible.role: Accessible.PageTab
                        Accessible.name: modelData.nom
                        Accessible.selected: actif
                        width: parent.width
                        height: 2.6 * Jetons.u
                        activeFocusOnTab: true
                        color: actif ? modelData.encre : survolEntree.hovered || glisseEntree.active ? Jetons.surface2 : "transparent"
                        z: glisseEntree.active ? 2 : 0
                        // Une catégorie reprend l'encre d'un rayon : sa pastille est cernée, celle du rayon est pleine.
                        Rectangle {
                            id: pastille
                            readonly property color teinte: entree.actif ? entree.modelData.surEncre : entree.modelData.encre
                            x: 0.7 * Jetons.u
                            anchors.verticalCenter: parent.verticalCenter
                            width: 0.7 * Jetons.u; height: width
                            color: entree.modelData.perso ? "transparent" : teinte
                            border.width: entree.modelData.perso ? 0.15 * Jetons.u : 0
                            border.color: teinte
                        }
                        // Trait d'insertion : l'entrée qu'on glisse tomberait juste au-dessus de celle-ci.
                        Rectangle { visible: fenetre.cibleDepot === entree.modelData.cle; y: -0.2 * Jetons.u; width: parent.width; height: 0.15 * Jetons.u; color: Jetons.crete }
                        // Glisser une entrée vers le haut ou le bas la change de place ; l'ordre est gardé (voir deposerEntree).
                        DragHandler {
                            id: glisseEntree
                            target: entree
                            xAxis.enabled: false
                            onTranslationChanged: fenetre.cibleDepot = fenetre.entreeSousLaGlissee(entree)
                            onActiveChanged: if (!active) fenetre.deposerEntree(entree.modelData.cle, fenetre.entreeSousLaGlissee(entree))
                        }
                        Texte {
                            anchors { left: pastille.right; leftMargin: 0.7 * Jetons.u; right: parent.right; verticalCenter: parent.verticalCenter }
                            text: entree.modelData.nom
                            graisse: entree.actif ? 700 : 500
                            color: entree.actif ? entree.modelData.surEncre : Jetons.texte
                        }
                        Rectangle { anchors.fill: parent; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete; visible: entree.activeFocus }
                        HoverHandler { id: survolEntree; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: fenetre.aller(entree.modelData.cle) }
                        Keys.onReturnPressed: fenetre.aller(modelData.cle)
                        Keys.onPressed: event => {
                            const pas = event.key === Qt.Key_Up ? -1 : event.key === Qt.Key_Down ? 1 : 0
                            if (pas !== 0 && (event.modifiers & Qt.ControlModifier)) { fenetre.deplacerEntree(modelData.cle, pas); event.accepted = true }
                            else fenetre.toucheRail(event, entree)
                        }
                    }
                }
                // Chaînes n'est pas un rayon : aucune des sept encres ne lui revient. Sa pastille est une mire entière.
                Rectangle {
                    id: entreeChaines
                    readonly property bool actif: fenetre.vue === "chaines"
                    Accessible.role: Accessible.PageTab
                    Accessible.name: "Chaînes"
                    Accessible.selected: actif
                    width: parent.width
                    height: 2.6 * Jetons.u
                    activeFocusOnTab: true
                    color: actif || survolChaines.hovered ? Jetons.surface2 : "transparent"
                    Barres { id: pastilleChaines; x: 0.7 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width }
                    Texte { anchors { left: pastilleChaines.right; leftMargin: 0.7 * Jetons.u; right: parent.right; verticalCenter: parent.verticalCenter }
                        text: "Chaînes"; graisse: entreeChaines.actif ? 700 : 500 }
                    Rectangle { anchors.fill: parent; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete; visible: entreeChaines.activeFocus }
                    HoverHandler { id: survolChaines; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: fenetre.aller("chaines") }
                    Keys.onReturnPressed: fenetre.aller("chaines")
                    Keys.onPressed: event => fenetre.toucheRail(event, entreeChaines)
                    Rectangle { visible: fenetre.cibleDepot === fenetre.finDuRail; y: -0.2 * Jetons.u; width: parent.width; height: 0.15 * Jetons.u; color: Jetons.crete }
                }
                // Créer une catégorie : le nom se tape ici même, dans la colonne où elle va apparaître.
                Rectangle {
                    id: entreeCategorie
                    property bool saisieOuverte: false
                    readonly property bool actif: false
                    function ouvrirSaisie() { saisieOuverte = true; fenetre.refusCategorie = ""; saisieCategorie.forceActiveFocus() }
                    Accessible.role: Accessible.Button
                    Accessible.name: "Créer une catégorie"
                    Accessible.onPressAction: ouvrirSaisie()
                    width: parent.width
                    height: 2.6 * Jetons.u
                    activeFocusOnTab: !saisieOuverte
                    color: survolCategorie.hovered && !saisieOuverte ? Jetons.surface2 : "transparent"
                    Texte { visible: !entreeCategorie.saisieOuverte; x: 0.7 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; text: "+  Catégorie"; color: Jetons.texte2 }
                    TextField {
                        id: saisieCategorie
                        visible: entreeCategorie.saisieOuverte
                        anchors.fill: parent
                        placeholderText: "Son nom"
                        Accessible.name: "Nom de la nouvelle catégorie"
                        font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                        color: Jetons.texte; leftPadding: 0.7 * Jetons.u
                        background: Rectangle { color: Jetons.fond; border.width: saisieCategorie.activeFocus ? 0.2 * Jetons.u : 1; border.color: saisieCategorie.activeFocus ? Jetons.crete : Jetons.trait }
                        onAccepted: fenetre.creerCategorie(text)
                        Keys.onEscapePressed: { entreeCategorie.saisieOuverte = false; fenetre.refusCategorie = "" }
                        // Cliquer ailleurs sans rien avoir tapé referme le champ : il ne doit pas rester ouvert pour rien.
                        onActiveFocusChanged: if (!activeFocus && text.trim() === "") { entreeCategorie.saisieOuverte = false; fenetre.refusCategorie = "" }
                    }
                    Rectangle { anchors.fill: parent; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete; visible: entreeCategorie.activeFocus }
                    HoverHandler { id: survolCategorie; cursorShape: Qt.PointingHandCursor }
                    TapHandler { enabled: !entreeCategorie.saisieOuverte; onTapped: entreeCategorie.ouvrirSaisie() }
                    Keys.onReturnPressed: if (!saisieOuverte) ouvrirSaisie()
                    Keys.onPressed: event => fenetre.toucheRail(event, entreeCategorie)
                }
                Texte { visible: fenetre.refusCategorie !== ""; width: parent.width; leftPadding: 0.7 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone
                    text: fenetre.refusCategorie; color: Jetons.crete; taille: 0.87 * Jetons.u }
            }
            // Réglages : en bas du rail, carré au filet (ce n'est pas un rayon, il n'a pas d'encre).
            Rectangle {
                id: entreeReglages
                readonly property bool actif: fenetre.vue === "reglages"
                Accessible.role: Accessible.PageTab
                Accessible.name: "Réglages"
                Accessible.selected: actif
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: Jetons.canape ? fenetre.marge : 0.6 * Jetons.u; rightMargin: 0.6 * Jetons.u; bottomMargin: 0.8 * Jetons.u }
                height: 2.6 * Jetons.u
                activeFocusOnTab: true
                color: actif || survolReglages.hovered ? Jetons.surface2 : "transparent"
                border.width: activeFocus ? 0.2 * Jetons.u : 0
                border.color: Jetons.crete
                Rectangle { id: carreReglages; x: 0.7 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; color: "transparent"; border.width: 1; border.color: Jetons.texte2 }
                Texte { anchors { left: carreReglages.right; leftMargin: 0.7 * Jetons.u; verticalCenter: parent.verticalCenter }
                    text: "Réglages"; graisse: entreeReglages.actif ? 700 : 500 }
                HoverHandler { id: survolReglages; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: fenetre.aller("reglages") }
                Keys.onReturnPressed: fenetre.aller("reglages")
                Keys.onPressed: event => fenetre.toucheRail(event, entreeReglages)
            }
        }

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
                Item { width: parent.width - saisie.width - modeBureau.width - modeCanape.width - 3 * parent.spacing; height: 1 }
                Bouton { id: modeBureau; texte: "Bureau"; principal: !Jetons.canape; onClique: Jetons.canape = false
                    Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: fenetre.focusRail, droite: modeCanape, bas: [boutonSansFiche, boutonDossier, fenetre.entrerContenu] }) }
                Bouton { id: modeCanape; texte: "Canapé"; principal: Jetons.canape; onClique: Jetons.canape = true
                    Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: modeBureau, bas: [boutonDossier, boutonSansFiche, fenetre.entrerContenu] }) }
            }

            // ---------- Accueil ----------
            Flickable {
                visible: fenetre.vue === "accueil"
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
                contentHeight: accueil.height + 2 * Jetons.u
                clip: true
                Column {
                    id: accueil
                    width: parent.width
                    spacing: 1.2 * Jetons.u

                    // La file laissée à la dernière fermeture : on la reprend d'un geste, ou on l'oublie.
                    Row {
                        id: bandeauFile
                        visible: fenetre.fileDHier.length > 0
                        spacing: Jetons.u
                        topPadding: 0.4 * Jetons.u
                        Texte {
                            anchors.verticalCenter: boutonReprendreFile.verticalCenter
                            text: "Votre file de la dernière séance : " + fenetre.fileDHier.length + (fenetre.fileDHier.length > 1 ? " titres" : " titre") + (fenetre.soireeDHier ? ", en mode Soirée" : "")
                        }
                        Bouton {
                            id: boutonReprendreFile
                            principal: true; texte: "Reprendre la file"
                            onClique: fenetre.reprendreFileDHier()
                            Keys.onRightPressed: boutonOublierFile.forceActiveFocus()
                            Keys.onLeftPressed: event => { if (Jetons.canape) fenetre.focusRail(); else event.accepted = false }
                            Keys.onUpPressed: event => { if (Jetons.canape) modeCanape.forceActiveFocus(); else event.accepted = false }
                            Keys.onDownPressed: fenetre.focusSousBandeau()
                        }
                        Bouton {
                            id: boutonOublierFile
                            texte: "L'oublier"
                            // Le bandeau disparaît avec la file : le focus retombe sur la rangée du dessous.
                            onClique: { fenetre.oublierFileDHier(); fenetre.focusSousBandeau() }
                            Keys.onLeftPressed: boutonReprendreFile.forceActiveFocus()
                            Keys.onUpPressed: event => { if (Jetons.canape) modeCanape.forceActiveFocus(); else event.accepted = false }
                            Keys.onDownPressed: fenetre.focusSousBandeau()
                        }
                    }
                    Titre { visible: listeReprendre.count > 0; text: "Reprendre"; taille: 2.6 * Jetons.u }
                    ListView {
                        id: listeReprendre
                        visible: count > 0
                        width: parent.width
                        height: 19 * Jetons.u * 9 / 16 + 4.2 * Jetons.u
                        orientation: ListView.Horizontal
                        spacing: Jetons.u
                        model: modeleReprendre
                        delegate: Carte {
                            paysage: true
                            // En canapé, trois vignettes entières tiennent dans la zone sûre.
                            largeur: Jetons.canape ? (listeReprendre.width - fenetre.marge - 2 * Jetons.u) / 3 : 19 * Jetons.u
                            y: 0.6 * Jetons.u
                            enFocus: ListView.isCurrentItem && listeReprendre.activeFocus
                            onOuvrir: fenetre.lire([chemin], 0)
                            onMenu: { menuCarte.chemin = chemin; menuCarte.popup() }
                        }
                        activeFocusOnTab: true
                        Keys.onReturnPressed: if (currentItem) currentItem.ouvrir()
                        Keys.onLeftPressed: event => { if (Jetons.canape && currentIndex <= 0) fenetre.focusRail(); else event.accepted = false }
                        Keys.onDownPressed: event => { if (Jetons.canape && listeRecents.count > 0) listeRecents.forceActiveFocus(); else event.accepted = false }
                        Keys.onUpPressed: event => { if (!Jetons.canape) event.accepted = false; else if (bandeauFile.visible) boutonReprendreFile.forceActiveFocus(); else modeCanape.forceActiveFocus() }
                    }

                    Titre { visible: listeRecents.count > 0; text: "Ajoutés récemment"; taille: (listeReprendre.count > 0 ? 1.05 : 2.6) * Jetons.u }
                    ListView {
                        id: listeRecents
                        visible: count > 0
                        width: parent.width
                        height: 15 * Jetons.u + 4.2 * Jetons.u
                        orientation: ListView.Horizontal
                        spacing: Jetons.u
                        model: modeleRecents
                        delegate: Carte {
                            y: 0.6 * Jetons.u
                            enFocus: ListView.isCurrentItem && listeRecents.activeFocus
                            onOuvrir: fenetre.ouvrirRecent(chemin)
                            onMenu: { menuCarte.chemin = chemin; menuCarte.popup() }
                        }
                        activeFocusOnTab: true
                        Keys.onReturnPressed: if (currentItem) currentItem.ouvrir()
                        Keys.onLeftPressed: event => { if (Jetons.canape && currentIndex <= 0) fenetre.focusRail(); else event.accepted = false }
                        Keys.onUpPressed: event => { if (!Jetons.canape) event.accepted = false; else if (listeReprendre.count > 0) listeReprendre.forceActiveFocus(); else if (bandeauFile.visible) boutonReprendreFile.forceActiveFocus(); else modeCanape.forceActiveFocus() }
                    }

                    // Bibliothèque vide : la mire d'attente dit quoi faire.
                    Item {
                        visible: listeRecents.count === 0
                        width: parent.width - fenetre.marge
                        height: contenu.height - 12 * Jetons.u
                        Barres { anchors.fill: parent }
                        Rectangle {
                            anchors.centerIn: parent
                            width: Math.min(32 * Jetons.u, parent.width * 0.8)
                            height: accueilVide.height + 3 * Jetons.u
                            color: Jetons.fond
                            border.width: 1
                            border.color: Jetons.crete
                            Column {
                                id: accueilVide
                                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 1.8 * Jetons.u }
                                spacing: 0.9 * Jetons.u
                                Titre { text: "Mire"; color: Jetons.crete; taille: 1.5 * Jetons.u }
                                Texte { width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: "Votre bibliothèque est vide. Ouvrez un rayon, puis ajoutez un dossier de votre disque ou de votre NAS." }
                                Bouton { texte: "Ouvrir le rayon Films"; principal: true; onClique: fenetre.aller("Films") }
                            }
                        }
                    }
                }
            }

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
            }

            PageReglages {
                id: pageReglages
                Keys.onPressed: event => fenetre.toucheSpatiale(event, pageReglages, fenetre.focusRail)
                visible: fenetre.vue === "reglages"
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
                marge: fenetre.marge
                onDemanderDossier: (rayon, depart) => fenetre.choisirDossier(rayon, depart)
            }

            // ---------- Rayon et recherche ----------
            Item {
                visible: (fenetre.vueRayon || fenetre.vue === "recherche") && fenetre.ficheOuverte === "" && !fenetre.sansFicheOuverte
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }

                Titre {
                    id: titreRayon
                    width: Math.min(implicitWidth, (boutonSansFiche.visible ? boutonSansFiche.x : boutonFrise.visible ? boutonFrise.x : boutonDossier.visible ? boutonDossier.x : parent.width) - 1.2 * Jetons.u)
                    text: fenetre.vue === "recherche" ? (saisie.text.trim() ? "« " + saisie.text + " »" : "Recherche") : fenetre.serieOuverte || fenetre.rayonCourant.nom
                    taille: 2.6 * Jetons.u
                    // En mode canapé les boutons de droite grossissent : le titre rétrécit plutôt que d'être coupé.
                    fontSizeMode: Text.HorizontalFit
                    minimumPixelSize: 1.5 * Jetons.u
                }
                // Tant que des jaquettes arrivent, on le dit : sinon les cartes semblent changer toutes seules.
                Texte {
                    visible: fenetre.fichesRestantes > 0 && (Jetons.aFiches(fenetre.vue) || fenetre.vue === "Séries")
                    anchors { left: titreRayon.right; leftMargin: 1.2 * Jetons.u; baseline: titreRayon.baseline }
                    color: Jetons.texte2
                    text: fenetre.fichesRestantes > 1 ? "Recherche des fiches : " + fenetre.fichesRestantes + " restantes" : "Recherche des fiches : une restante"
                }
                Connections {
                    target: fiches
                    function onAvance() { fenetre.fichesRestantes = fiches.restant() }
                    function onChange() { fenetre.nombreSansFiche = bibliotheque.titresSansFiche().length; if (fenetre.serieOuverte) fenetre.serieDecrite = bibliotheque.ficheSerie(fenetre.serieOuverte) }
                }
                // Les titres que TMDB n'a pas reconnus : une page pour les corriger à la chaîne.
                Bouton {
                    id: boutonSansFiche
                    Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: fenetre.focusRail, droite: boutonDossier, haut: modeCanape, bas: fenetre.entrerContenu })
                    visible: fenetre.nombreSansFiche > 0 && !fenetre.serieOuverte && (Jetons.aFiches(fenetre.vue) || fenetre.vue === "Séries")
                    anchors { right: boutonDossier.left; rightMargin: 0.6 * Jetons.u; verticalCenter: titreRayon.verticalCenter }
                    texte: fenetre.nombreSansFiche + " sans fiche"
                    onClique: fenetre.sansFicheOuverte = true
                }
                Bouton {
                    id: boutonRadio
                    visible: fenetre.vue === "Musique"
                    anchors { right: boutonDossier.visible ? boutonDossier.left : parent.right; rightMargin: boutonDossier.visible ? 0.6 * Jetons.u : fenetre.marge; verticalCenter: titreRayon.verticalCenter }
                    texte: "Ajouter une radio"
                    onClique: panneauRadio.ouvrir()
                    Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: fenetre.focusRail, droite: boutonDossier, haut: modeCanape, bas: fenetre.entrerContenu })
                }
                Bouton {
                    id: boutonDossier
                    Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: [boutonGrille, boutonSansFiche, boutonRadio, fenetre.focusRail], haut: modeCanape,
                        bas: [fenetre.boutonSerie(), fenetre.entrerContenu] })
                    visible: fenetre.vueRayon && grille.count > 0
                    anchors { right: parent.right; rightMargin: fenetre.marge; verticalCenter: titreRayon.verticalCenter }
                    texte: fenetre.serieOuverte ? "Toutes les séries" : "Ajouter un dossier"
                    onClique: fenetre.serieOuverte ? fenetre.aller("Séries") : fenetre.choisirDossier(fenetre.vue, "")
                }
                // Vidéos perso : les deux affichages du rayon, côte à côte comme un seul sélecteur.
                Bouton {
                    id: boutonGrille
                    visible: boutonFrise.visible
                    anchors { right: boutonDossier.left; rightMargin: 0.6 * Jetons.u; verticalCenter: titreRayon.verticalCenter }
                    texte: "Grille"
                    principal: fenetre.affichagePerso === "grille"; encre: fenetre.rayonCourant.encre
                    onClique: fenetre.afficherPerso("grille")
                    Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: boutonFrise, droite: boutonDossier, haut: modeCanape, bas: fenetre.entrerContenu })
                }
                Bouton {
                    id: boutonFrise
                    visible: fenetre.vue === "Vidéos perso" && grille.count > 0
                    anchors { right: boutonGrille.left; verticalCenter: titreRayon.verticalCenter }
                    texte: "Frise"
                    principal: fenetre.affichagePerso === "frise"; encre: fenetre.rayonCourant.encre
                    onClique: fenetre.afficherPerso("frise")
                    Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: fenetre.focusRail, droite: boutonGrille, haut: modeCanape, bas: fenetre.entrerContenu })
                }
                // Filtres du rayon, et pour une catégorie personnelle son nom et son retrait (voir BarreFiltres.qml).
                // Elle reste là quand un filtre ne laisse rien : c'est d'ici qu'on le retire.
                BarreFiltres {
                    id: barreFiltres
                    visible: fenetre.vueRayon && !fenetre.serieOuverte && !fenetre.enFrise && (grille.count > 0 || nombreActifs > 0 || perso)
                    anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; topMargin: 0.9 * Jetons.u; rightMargin: fenetre.marge }
                    rayon: fenetre.vueRayon ? fenetre.vue : ""
                    perso: fenetre.rayonCourant.perso === true
                    encre: fenetre.rayonCourant.encre; surEncre: fenetre.rayonCourant.surEncre
                    onRenommer: nom => fenetre.renommerCategorie(nom)
                    onRetirer: { const nom = fenetre.vue; fenetre.aller("Films"); bibliotheque.retirerCategorie(nom) }
                    Keys.onPressed: event => fenetre.toucheSpatiale(event, barreFiltres, fenetre.focusRail, () => boutonDossier.forceActiveFocus())
                }
                FrisePerso {
                    id: frisePerso
                    visible: fenetre.enFrise && grille.count > 0
                    anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u }
                    marge: fenetre.marge
                    onLire: (chemins, rang) => fenetre.lire(chemins, rang, chemins.length > 1)
                    Keys.onPressed: event => fenetre.toucheSpatiale(event, frisePerso, fenetre.focusRail, () => boutonFrise.forceActiveFocus())
                    // Relue à l'arrivée sur le rayon, puis au fil des sondes : une durée ou une date vient d'être lue.
                    function relire() {
                        if (!visible) return
                        filtres = bibliotheque.etiquettesPerso()
                        // L'étiquette du filtre vient d'être retirée partout : on revient à tout, sinon la frise resterait vide sans raison visible.
                        if (filtre !== "" && filtre !== sansEtiquette && !filtres.some(e => e.nom === filtre)) { filtre = ""; return }
                        charger(bibliotheque.frisePerso(filtre))
                    }
                    sansEtiquette: bibliotheque.filtreSansEtiquette()
                    onFiltreChanged: relire()
                    onEtiqueter: (chemins, titre) => voletEtiquettes.ouvrir(chemins, titre)
                    onVisibleChanged: relire()
                    Timer { id: relectureFrise; interval: 1500; onTriggered: frisePerso.relire() }
                    Connections { target: bibliotheque; function onMediaMesure() { relectureFrise.start() } function onParcoursFini() { relectureFrise.start() }
                                  function onEtiquettesChanged() { frisePerso.relire() } }
                }
                GridView {
                    id: grille
                    readonly property bool paysage: fenetre.vue === "Vidéos perso"
                    readonly property real largeurCarte: (paysage ? 16 : 10) * Jetons.u
                    anchors { left: parent.left; right: parent.right; top: barreFiltres.visible ? barreFiltres.bottom : titreRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u; rightMargin: fenetre.marge - Jetons.u }
                    visible: count > 0 && !fenetre.enFrise
                    clip: true
                    cellWidth: largeurCarte + 1.1 * Jetons.u
                    cellHeight: (paysage ? 9 : fenetre.vue === "Musique" ? 10 : 15) * Jetons.u + 5 * Jetons.u
                    model: modeleRayon
                    activeFocusOnTab: true
                    // L'en-tête change de hauteur avec le mode : sans ce retour en haut, la grille reste décalée dessous.
                    Connections { target: Jetons; function onCanapeChanged() { Qt.callLater(grille.positionViewAtBeginning) } }
                    // En tête des épisodes d'une série : sa jaquette, ses genres et son résumé. Défile avec la grille.
                    header: Item {
                        readonly property var serie: fenetre.serieDecrite
                        // États de la fiche en ligne : les mêmes valeurs que FICHE_* dans bibliotheque.py.
                        readonly property int etatACherche: 0
                        readonly property int etatTrouvee: 1
                        readonly property int etatChoisie: 3
                        property alias boutonAutreSerie: boutonAutreSerie      // atteint depuis la grille et le bouton « Toutes les séries »
                        readonly property bool aUneFiche: serie.ficheEtat === etatTrouvee || serie.ficheEtat === etatChoisie
                        // Relu à chaque changement de la série : le réglage « Jaquettes et résumés en ligne » a pu bouger.
                        readonly property bool enLigne: { fenetre.serieDecrite; return fiches.actives() }
                        // Avec les fiches en ligne, l'en-tête sert aussi à en chercher une pour une série qui n'en a pas.
                        readonly property bool utile: fenetre.serieOuverte !== "" && (!!serie.resume || !!serie.genres || !!serie.vignette || enLigne)
                        id: enTete
                        Connections { target: fenetre; function onSerieOuverteChanged() { choixSerie.visible = false } }
                        // L'en-tête grandit après coup (ligne de la fiche, panneau, propositions) : la grille ne suit pas
                        // d'elle-même et le haut de l'en-tête resterait caché. Tout se passe en haut de page : on y revient.
                        onHeightChanged: Qt.callLater(grille.positionViewAtBeginning)
                        width: grille.width
                        height: utile ? enTeteSerie.height + 1.6 * Jetons.u : 0
                        visible: utile
                        Row {
                            id: enTeteSerie
                            x: 0.5 * Jetons.u
                            spacing: 1.6 * Jetons.u
                            Rectangle {
                                visible: jaquetteSerie.status === Image.Ready
                                width: 9 * Jetons.u; height: width * 1.5
                                color: Jetons.surface2
                                Image { id: jaquetteSerie; anchors.fill: parent; source: serie.vignette || ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 480 }
                                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 0.3 * Jetons.u; color: fenetre.rayonCourant.encre }
                            }
                            Column {
                                width: Math.min(44 * Jetons.u, grille.width - 13 * Jetons.u)
                                spacing: 0.7 * Jetons.u
                                Texte {
                                    width: parent.width
                                    color: Jetons.texte2
                                    wrapMode: Text.WordWrap; elide: Text.ElideNone
                                    text: [serie.saisons > 1 ? serie.saisons + " saisons" : "1 saison", serie.episodes > 1 ? serie.episodes + " épisodes" : "1 épisode", serie.genres || ""].filter(Boolean).join(" · ")
                                }
                                Texte {
                                    visible: text !== ""
                                    width: parent.width
                                    color: Jetons.texte2
                                    text: serie.resume || ""
                                    wrapMode: Text.WordWrap
                                    maximumLineCount: Jetons.canape ? 4 : 7
                                    lineHeight: 1.45
                                }
                                // --- Fiche en ligne : d'où elle vient, et de quoi la corriger (« Ce n'est pas la bonne série ») ---
                                Flow {
                                    visible: enTete.enLigne
                                    width: parent.width
                                    spacing: 0.9 * Jetons.u
                                    Texte {
                                        height: 2.9 * Jetons.u      // celle du bouton, qu'il soit montré ou non : la ligne ne saute pas
                                        verticalAlignment: Text.AlignVCenter
                                        width: Math.min(implicitWidth, parent.width)
                                        color: Jetons.texte2
                                        text: enTete.aUneFiche ? "Fournie par TMDB."
                                            : enTete.serie.ficheEtat === enTete.etatACherche ? "Recherche en cours." : "Aucune fiche pour cette série."
                                    }
                                    Bouton {
                                        id: boutonAutreSerie
                                        Keys.onPressed: event => fenetre.toucheVoisins(event, { gauche: fenetre.focusRail, haut: boutonDossier, bas: fenetre.entrerContenu })
                                        visible: !choixSerie.visible && enTete.serie.ficheEtat !== enTete.etatACherche
                                        texte: enTete.aUneFiche ? "Ce n'est pas la bonne série" : "Chercher une fiche"
                                        onClique: { choixSerie.visible = true; choixSerie.ouvrir(fenetre.serieOuverte) }
                                    }
                                }
                                ChoixFiche {
                                    id: choixSerie
                                    visible: false
                                    width: parent.width
                                    cible: "serie:" + fenetre.serieOuverte
                                    aUneFiche: enTete.aUneFiche
                                    onFerme: visible = false
                                }
                            }
                        }
                    }
                    delegate: Item {
                        id: case_
                        required property var model
                        required property int index
                        width: grille.cellWidth
                        height: grille.cellHeight
                        Carte {
                            x: 0.5 * Jetons.u; y: 0.7 * Jetons.u
                            chemin: case_.model.chemin; titre: case_.model.titre
                            // Dans la page d'une série, son nom est déjà en titre : on ne le répète pas sous chaque épisode.
                            sousTitre: fenetre.serieOuverte ? "" : case_.model.sousTitre
                            rayon: case_.model.rayon; genre: case_.model.genre; avance: case_.model.avance
                            vu: case_.model.vu; vignette: case_.model.vignette; duree: case_.model.duree; index: case_.index
                            paysage: grille.paysage
                            largeur: grille.largeurCarte
                            montrerEncre: fenetre.vue === "recherche"
                            enFocus: case_.GridView.isCurrentItem && grille.activeFocus
                            onOuvrir: fenetre.ouvrirCarte(chemin, case_.index)
                            onMenu: { menuCarte.chemin = chemin; menuCarte.popup() }
                        }
                    }
                    Keys.onReturnPressed: if (currentItem) fenetre.ouvrirCarte(currentItem.model.chemin, currentIndex)
                    // Télécommande : haut depuis la première ligne mène aux boutons au-dessus de la grille.
                    Keys.onUpPressed: event => {
                        if (Jetons.canape && currentIndex < Math.max(1, Math.floor(width / cellWidth)))
                            fenetre.toucheVoisins(event, { haut: [fenetre.boutonSerie(), boutonDossier, boutonSansFiche, modeCanape] })
                        else event.accepted = false
                    }
                    // Télécommande : gauche depuis la première colonne ramène à la colonne des rayons.
                    Keys.onLeftPressed: event => {
                        if (Jetons.canape && currentIndex % Math.max(1, Math.floor(width / cellWidth)) === 0) fenetre.focusRail()
                        else event.accepted = false
                    }
                }
                // Rayon vide : la mire d'attente occupe le rayon, la barre du rayon domine.
                Item {
                    visible: grille.count === 0
                    anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u; rightMargin: fenetre.marge; bottomMargin: 1.4 * Jetons.u }
                    Barres { anchors.fill: parent; actif: fenetre.rangRayon }
                    Rectangle {
                        anchors.centerIn: parent
                        width: Math.min(30 * Jetons.u, parent.width * 0.8)
                        height: rayonVide.height + 3 * Jetons.u
                        color: Jetons.fond
                        border.width: 1
                        border.color: Jetons.crete
                        Column {
                            id: rayonVide
                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 1.8 * Jetons.u }
                            spacing: 0.9 * Jetons.u
                            Titre { text: fenetre.vue === "recherche" ? "Recherche" : fenetre.rayonCourant.nom; color: Jetons.crete; taille: 1.5 * Jetons.u }
                            Texte {
                                width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone
                                text: fenetre.vue === "recherche" ? (saisie.text.trim() ? "Aucun titre ne correspond." : "Tapez un titre ou un nom de dossier dans le champ du haut.") : barreFiltres.nombreActifs > 0 ? "Aucun titre ne correspond à ces filtres. « Tout montrer », au-dessus, les retire." : "Ce rayon est vide. Ajoutez un dossier de votre disque ou de votre NAS : les titres apparaîtront ici."
                            }
                            Bouton {
                                visible: fenetre.vueRayon
                                texte: "Ajouter un dossier"; principal: true
                                encre: fenetre.rayonCourant.encre; surEncre: fenetre.rayonCourant.surEncre
                                onClique: fenetre.choisirDossier(fenetre.vue, "")
                            }
                        }
                    }
                }
            }

            // ---------- Playlists ----------
            Item {
                id: vuePlaylists
                Keys.onPressed: event => fenetre.toucheSpatiale(event, vuePlaylists, fenetre.focusRail)
                property int choisie: 0
                property string nomChoisie: ""
                // Playlist par règles : sa phrase, morceau par morceau ; vide pour une playlist manuelle.
                property var phrase: []
                property string critereEnMain: ""
                readonly property bool parRegles: phrase.length > 0
                // Les extraits se rangent ici, sous une ligne à part : ce ne sont pas des titres, on ne les mêle pas aux playlists.
                readonly property int cleExtraits: -1
                readonly property bool surExtraits: choisie === cleExtraits
                property var extraits: bibliotheque.extraits()
                function relireExtraits() { extraits = bibliotheque.extraits(); if (surExtraits && extraits.length === 0) choisie = 0 }
                Connections { target: bibliotheque; function onExtraitsChanged() { vuePlaylists.relireExtraits() } function onParcoursFini() { vuePlaylists.relireExtraits() } }
                function relirePhrase() { phrase = choisie > 0 ? bibliotheque.phrasePlaylist(choisie) : [] }
                onChoisieChanged: relirePhrase()
                Connections { target: bibliotheque; function onPlaylistChanged() { vuePlaylists.relirePhrase() } function onEtiquettesChanged() { vuePlaylists.relirePhrase() } }
                function creer(parRegles) {
                    const nom = nomPlaylist.text.trim() || "Nouvelle playlist"
                    choisie = parRegles ? bibliotheque.creerPlaylistParRegles(nom) : bibliotheque.creerPlaylist(nom)
                    nomChoisie = nom
                    nomPlaylist.text = ""
                }
                visible: fenetre.vue === "playlists"
                anchors { left: parent.left; right: parent.right; top: outils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; rightMargin: fenetre.marge; topMargin: 1.2 * Jetons.u }

                Column {
                    id: colonnePlaylists
                    width: 17 * Jetons.u
                    spacing: 0.5 * Jetons.u
                    Titre { text: "Playlists"; taille: 1.05 * Jetons.u; bottomPadding: 0.4 * Jetons.u }
                    Rectangle {
                        id: ligneExtraits
                        visible: vuePlaylists.extraits.length > 0
                        width: parent.width
                        height: 3.2 * Jetons.u
                        color: vuePlaylists.surExtraits ? Jetons.surface2 : "transparent"
                        activeFocusOnTab: true
                        border.width: activeFocus ? 0.2 * Jetons.u : 1
                        border.color: activeFocus ? Jetons.crete : Jetons.trait
                        function ouvrir() { vuePlaylists.choisie = vuePlaylists.cleExtraits; vuePlaylists.nomChoisie = "Extraits" }
                        Keys.onReturnPressed: ouvrir()
                        Keys.onEnterPressed: ouvrir()
                        Texte { x: 0.8 * Jetons.u; y: 0.4 * Jetons.u; width: parent.width - 1.6 * Jetons.u; text: "Extraits"; graisse: 600 }
                        Texte { x: 0.8 * Jetons.u; y: 1.7 * Jetons.u; text: vuePlaylists.extraits.length + (vuePlaylists.extraits.length > 1 ? " extraits" : " extrait"); color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u }
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: ligneExtraits.ouvrir() }
                    }
                    Repeater {
                        id: listePlaylists
                        model: modelePlaylists
                        Rectangle {
                            id: lignePlaylist
                            required property int identifiant
                            required property string nom
                            required property int nombre
                            required property bool parRegles
                            readonly property bool actif: vuePlaylists.choisie === identifiant
                            width: parent.width
                            height: 3.2 * Jetons.u
                            color: actif ? Jetons.surface2 : "transparent"
                            activeFocusOnTab: true
                            border.width: activeFocus ? 0.2 * Jetons.u : 1
                            border.color: activeFocus ? Jetons.crete : Jetons.trait
                            function ouvrir() { vuePlaylists.choisie = identifiant; vuePlaylists.nomChoisie = nom; bibliotheque.ouvrirPlaylist(identifiant) }
                            Keys.onReturnPressed: ouvrir()
                            Keys.onEnterPressed: ouvrir()
                            Texte { x: 0.8 * Jetons.u; y: 0.4 * Jetons.u; width: parent.width - 1.6 * Jetons.u; text: lignePlaylist.nom; graisse: 600 }
                            Texte { x: 0.8 * Jetons.u; y: 1.7 * Jetons.u; text: (lignePlaylist.parRegles ? "Par règles · " : "") + lignePlaylist.nombre + (lignePlaylist.nombre > 1 ? " éléments" : " élément"); color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u }
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: { vuePlaylists.choisie = lignePlaylist.identifiant; vuePlaylists.nomChoisie = lignePlaylist.nom; bibliotheque.ouvrirPlaylist(lignePlaylist.identifiant) } }
                        }
                    }
                    TextField {
                        id: nomPlaylist
                        width: parent.width
                        height: 2.9 * Jetons.u
                        placeholderText: "Nom d'une nouvelle playlist"
                        font.family: Jetons.policeTexte
                        font.pixelSize: Jetons.u
                        color: Jetons.texte
                        leftPadding: 0.8 * Jetons.u
                        background: Rectangle { color: Jetons.surface; border.width: 1; border.color: nomPlaylist.activeFocus ? Jetons.crete : Jetons.trait }
                        onAccepted: creer.clique()
                    }
                    Bouton {
                        id: creer
                        texte: "Créer la playlist"
                        onClique: vuePlaylists.creer(false)
                    }
                    Bouton { texte: "Créer une playlist par règles"; onClique: vuePlaylists.creer(true) }
                }

                Item {
                    anchors { left: colonnePlaylists.right; leftMargin: 2.2 * Jetons.u; right: parent.right; top: parent.top; bottom: parent.bottom }
                    Titre { id: titrePlaylist; text: vuePlaylists.choisie ? vuePlaylists.nomChoisie : listePlaylists.count ? "Choisissez une playlist" : "Aucune playlist pour l'instant"; taille: 2.6 * Jetons.u }
                    Texte {
                        visible: !vuePlaylists.choisie && listePlaylists.count === 0
                        anchors { top: titrePlaylist.bottom; topMargin: 0.8 * Jetons.u }
                        width: Math.min(parent.width, 38 * Jetons.u); wrapMode: Text.WordWrap; elide: Text.ElideNone; color: Jetons.texte2
                        text: "Une playlist range des titres de tous les rayons dans l'ordre que vous voulez. Donnez-lui un nom à gauche, puis ajoutez-y des titres par un clic droit sur une carte, ou en la glissant ici. Une playlist par règles se remplit toute seule : les films d'un genre, les titres jamais vus, les derniers ajoutés."
                    }
                    // La règle se lit comme une phrase ; chaque partie encadrée ouvre le menu de ses choix.
                    Menu {
                        id: menuRegle
                        property string critere: ""
                        property var choix: []          // [{ code, mots, choisi }]
                        // Genres et séries peuvent être nombreux : le menu défile plutôt que de sortir de la fenêtre.
                        height: Math.min(implicitHeight, fenetre.height * 0.6)
                        Instantiator {
                            model: menuRegle.choix
                            delegate: MenuItem {
                                required property var modelData
                                text: modelData.mots
                                font.bold: modelData.choisi
                                // À la taille du reste de l'interface : celle par défaut est illisible du canapé.
                                font.family: Jetons.policeTexte
                                font.pixelSize: Jetons.u
                                onTriggered: {
                                    if (Jetons.canape) vuePlaylists.critereEnMain = menuRegle.critere
                                    bibliotheque.reglerPlaylist(vuePlaylists.choisie, menuRegle.critere, modelData.code)
                                }
                            }
                            onObjectAdded: (rang, objet) => menuRegle.insertItem(rang, objet)
                            onObjectRemoved: (rang, objet) => menuRegle.removeItem(objet)
                        }
                    }
                    Flow {
                        id: phraseRegle
                        visible: vuePlaylists.parRegles
                        anchors { top: titrePlaylist.bottom; topMargin: Jetons.u; left: parent.left; right: parent.right }
                        height: visible ? implicitHeight : 0
                        spacing: 0.5 * Jetons.u
                        Repeater {
                            model: vuePlaylists.phrase
                            Row {
                                id: morceau
                                required property var modelData
                                required property int index
                                spacing: 0.5 * Jetons.u
                                Texte { anchors.verticalCenter: parent.verticalCenter; color: Jetons.texte2; text: morceau.modelData.avant }
                                Bouton {
                                    id: partie
                                    texte: morceau.modelData.mots
                                    // La liste est refaite à chaque appui : le focus revient sur la partie qu'on vient de changer.
                                    Component.onCompleted: if (vuePlaylists.critereEnMain === morceau.modelData.critere) { vuePlaylists.critereEnMain = ""; forceActiveFocus() }
                                    onClique: {
                                        menuRegle.critere = morceau.modelData.critere
                                        menuRegle.choix = bibliotheque.choixRegle(vuePlaylists.choisie, morceau.modelData.critere)
                                        menuRegle.popup(partie, 0, partie.height)
                                    }
                                }
                            }
                        }
                    }
                    Row {
                        id: actionsPlaylist
                        anchors { top: phraseRegle.visible ? phraseRegle.bottom : titrePlaylist.bottom; topMargin: Jetons.u }
                        spacing: 0.6 * Jetons.u
                        visible: listeElements.count > 0 && !vuePlaylists.surExtraits
                        Bouton { texte: "Lire"; principal: true; encre: fenetre.rayonCourant.encre; onClique: fenetre.lire(bibliotheque.cheminsPlaylist(), 0) }
                    }
                    Row {
                        id: actionsExtraits
                        anchors { top: titrePlaylist.bottom; topMargin: Jetons.u }
                        visible: vuePlaylists.surExtraits
                        Bouton { texte: "Tout lire"; principal: true; encre: fenetre.rayonCourant.encre; onClique: fenetre.lireExtraits(vuePlaylists.extraits, 0) }
                    }
                    ListView {
                        id: listeExtraits
                        visible: vuePlaylists.surExtraits
                        anchors { left: parent.left; right: parent.right; top: actionsExtraits.bottom; bottom: parent.bottom; topMargin: Jetons.u }
                        clip: true
                        model: vuePlaylists.extraits
                        delegate: Rectangle {
                            id: extrait
                            required property var modelData
                            required property int index
                            width: ListView.view.width
                            height: 3.4 * Jetons.u
                            color: survolExtrait.hovered ? Jetons.surface : "transparent"
                            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                            Rectangle { id: origineExtrait; x: 0.6 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; color: Jetons.rayon(extrait.modelData.rayon).encre }
                            Texte { anchors { left: origineExtrait.right; leftMargin: 0.9 * Jetons.u; right: boutonsExtrait.left; rightMargin: Jetons.u }
                                y: 0.45 * Jetons.u; text: extrait.modelData.titre + (extrait.modelData.rayon === "Séries" ? " · " + extrait.modelData.sousTitre : "") }
                            Texte {
                                anchors { left: origineExtrait.right; leftMargin: 0.9 * Jetons.u; right: boutonsExtrait.left; rightMargin: Jetons.u }
                                y: 1.8 * Jetons.u; color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u; font.features: ({ "tnum": 1 })
                                text: "de " + Jetons.duree(extrait.modelData.debut) + " à " + Jetons.duree(extrait.modelData.fin) + " · dure " + Jetons.duree(extrait.modelData.fin - extrait.modelData.debut)
                            }
                            Row {
                                id: boutonsExtrait
                                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                                spacing: 0.3 * Jetons.u
                                Bouton { texte: "Lire"; implicitHeight: 2.4 * Jetons.u; onClique: fenetre.lireExtraits([extrait.modelData], 0) }
                                Bouton { texte: "Retirer"; implicitHeight: 2.4 * Jetons.u; onClique: bibliotheque.retirerExtrait(extrait.modelData.identifiant) }
                            }
                            HoverHandler { id: survolExtrait }
                        }
                    }
                    Texte {
                        visible: vuePlaylists.choisie > 0 && listeElements.count === 0
                        anchors { top: phraseRegle.visible ? phraseRegle.bottom : titrePlaylist.bottom; topMargin: Jetons.u; left: parent.left; right: parent.right }
                        wrapMode: Text.WordWrap; elide: Text.ElideNone; color: Jetons.texte2
                        text: vuePlaylists.parRegles ? "Aucun titre ne répond à cette phrase pour l'instant. La playlist se remplira seule dès qu'un titre y répondra." : "Cette playlist est vide. Dans un rayon, faites glisser un titre vers le volet qui apparaît à droite, ou faites un clic droit sur le titre."
                    }
                    ListView {
                        id: listeElements
                        visible: !vuePlaylists.surExtraits
                        anchors { left: parent.left; right: parent.right; top: actionsPlaylist.bottom; bottom: parent.bottom; topMargin: Jetons.u }
                        clip: true
                        model: modeleElements
                        delegate: Rectangle {
                            id: element
                            required property string chemin
                            required property string titre
                            required property string sousTitre
                            required property string rayon
                            required property real duree
                            required property int index
                            width: ListView.view.width
                            height: 3.4 * Jetons.u
                            color: survolElement.hovered ? Jetons.surface : "transparent"
                            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                            // Pastille à l'encre du rayon d'origine : une playlist mêle les rayons.
                            Rectangle { id: origine; x: 0.6 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; color: Jetons.rayon(element.rayon).encre }
                            Texte { anchors { left: origine.right; leftMargin: 0.9 * Jetons.u; right: boutonsElement.left; rightMargin: Jetons.u }
                y: 0.45 * Jetons.u; text: element.titre }
                            Texte {
                                anchors { left: origine.right; leftMargin: 0.9 * Jetons.u; right: boutonsElement.left; rightMargin: Jetons.u }
                                y: 1.8 * Jetons.u; color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u
                                text: element.rayon + (element.duree > 0 ? " · " + Jetons.duree(element.duree) : "")
                            }
                            Row {
                                id: boutonsElement
                                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                                spacing: 0.3 * Jetons.u
                                Bouton { texte: "Lire"; implicitHeight: 2.4 * Jetons.u; onClique: fenetre.lire(bibliotheque.cheminsPlaylist(), element.index) }
                                Bouton { visible: !vuePlaylists.parRegles; texte: "Monter"; implicitHeight: 2.4 * Jetons.u; onClique: bibliotheque.deplacerElement(element.index, element.index - 1) }
                                Bouton { visible: !vuePlaylists.parRegles; texte: "Descendre"; implicitHeight: 2.4 * Jetons.u; onClique: bibliotheque.deplacerElement(element.index, element.index + 1) }
                                Bouton { visible: !vuePlaylists.parRegles; texte: "Retirer"; implicitHeight: 2.4 * Jetons.u; onClique: bibliotheque.retirerElement(element.index) }
                            }
                            HoverHandler { id: survolElement }
                        }
                    }
                }
            }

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
            height: lecteur.chemin !== "" ? 4.6 * Jetons.u + (Jetons.canape ? fenetre.margeV : 0) : 0
            visible: height > 0
            color: Jetons.crete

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
                anchors { left: filPied.left; right: filPied.right; top: filPied.bottom }
                height: 3.2 * Jetons.u
                // Pastille à l'encre du rayon de ce qui joue.
                Battement { visible: fenetre.radioEnCours; anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                    // En canapé, on les voit de loin : presque toute la hauteur de la barre.
                    width: (Jetons.canape ? 7 : 3.5) * Jetons.u; height: (Jetons.canape ? 3 : 2.2) * Jetons.u; niveaux: fenetre.niveauxRadio }
                Rectangle { id: origineEnCours; visible: !fenetre.radioEnCours; anchors.verticalCenter: parent.verticalCenter; width: fenetre.radioEnCours ? (Jetons.canape ? 7 : 3.5) * Jetons.u : 0.7 * Jetons.u; height: width; color: Jetons.rayon(fenetre.enCours.rayon || "accueil").encre; border.width: 1; border.color: "#66000000" }
                Column {
                    anchors { left: origineEnCours.right; leftMargin: 0.8 * Jetons.u; verticalCenter: parent.verticalCenter }
                    width: parent.width / 3
                    Texte { width: parent.width; text: fenetre.enCours.titre || ""; color: Jetons.fond; graisse: 600 }
                    // Sur une chaîne (la chaîne Musique passe ici, sans image) : son numéro et son nom d'abord, comme sur le bandeau vidéo.
                    Texte { width: parent.width; color: Jetons.fond; opacity: 0.72; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u
                        text: (fenetre.enChaine ? "Chaîne " + fenetre.chaineSuivie.numero + " · " + fenetre.chaineSuivie.nom + " · " : "") + (fenetre.enCours.sousTitre || "") }
                }
                Row {
                    anchors.centerIn: parent
                    spacing: 0.4 * Jetons.u
                    // Une chaîne se prend en route : on n'y saute pas de morceau, on change de chaîne.
                    Bouton { clair: true; texte: "Chaîne −"; visible: fenetre.enChaine; onClique: fenetre.zapper(-1) }
                    Bouton { clair: true; texte: "Précédent"; visible: !fenetre.enChaine && fenetre.file.length > 1; onClique: fenetre.precedent() }
                    Bouton { principal: true; encre: Jetons.fond; surEncre: Jetons.crete; texte: lecteur.enPause ? "Lecture" : "Pause"; onClique: lecteur.basculerPause() }
                    Bouton { clair: true; texte: "Suivant"; visible: !fenetre.enChaine && fenetre.file.length > 1; onClique: fenetre.suivant() }
                    Bouton { clair: true; texte: "Chaîne +"; visible: fenetre.enChaine; onClique: fenetre.zapper(1) }
                    Bouton { clair: true; texte: "Arrêter"; onClique: fenetre.arreterLecture() }
                }
                Texte {
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    color: Jetons.fond
                    font.features: ({ "tnum": 1 })
                    text: fenetre.enCours.genre === "radio" ? "En direct" : Jetons.duree(lecteur.position) + " / " + Jetons.duree(lecteur.duree) + " · fin à " + fenetre.heureDeFin()
                }
            }
        }
    }

    // ================= Lecteur vidéo : habillage par-dessus l'image =================
    Item {
        id: habillage
        parent: scene
        z: 2
        anchors.fill: parent
        visible: fenetre.videoOuverte
        property bool montre: true
        property bool barreEnMain: false       // la barre a été appelée à la télécommande : les flèches la parcourent
        onMontreChanged: if (!montre) barreEnMain = false
        onVisibleChanged: {
            barreEnMain = false
            // Lecture finie ou arrêtée : le focus retourne à la bibliothèque, sinon plus aucune flèche ne répond.
            if (!visible && Jetons.canape) Qt.callLater(fenetre.ficheOuverte === "" ? fenetre.entrerContenu : ficheTitre.reprendreFocus)
        }
        function montrer() { montre = true; cacher.restart() }
        // L'habillage s'efface après trois secondes sans geste, pour laisser l'image seule.
        Timer { id: cacher; interval: habillage.barreEnMain ? 8000 : 3000; onTriggered: if (!lecteur.enPause && !voletReglages.visible) habillage.montre = false }

        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: habillage.montre ? Qt.ArrowCursor : Qt.BlankCursor
            onPositionChanged: habillage.montrer()
            onClicked: { lecteur.basculerPause(); habillage.montrer() }
            onDoubleClicked: fenetre.visibility = fenetre.visibility === Window.FullScreen ? Window.Windowed : Window.FullScreen
        }

        // Haut : retour et titre, dans un cartouche opaque.
        Row {
            visible: habillage.montre
            x: fenetre.marge; y: fenetre.margeV
            spacing: 0
            Rectangle {
                width: retour.width; height: retour.height; color: Jetons.fond
                Bouton { id: retour; texte: "Retour"; onClique: fenetre.arreterLecture() }
            }
            Rectangle {
                height: retour.height
                width: titreVideo.implicitWidth + 2.2 * Jetons.u
                color: Jetons.fond
                Rectangle { id: encreVideo; x: 0.8 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; color: Jetons.rayon(fenetre.enCours.rayon || "accueil").encre }
                Titre { id: titreVideo; anchors { left: encreVideo.right; leftMargin: 0.7 * Jetons.u; verticalCenter: parent.verticalCenter }
                text: fenetre.enChaine ? fenetre.chaineSuivie.titre + "  ·  Chaîne " + fenetre.chaineSuivie.numero + " · " + fenetre.chaineSuivie.nom : (fenetre.extraitsLus.length > 0 ? "Extrait · " : "") + (fenetre.enCours.titre || "") }
            }
        }

        // Bandeau de la chaîne suivie : s'efface au repos avec le reste de l'habillage.
        Rectangle {
            id: bandeauChaine
            visible: habillage.montre && fenetre.enChaine
            x: fenetre.marge
            anchors { bottom: parent.bottom; bottomMargin: barreLecture.height + Jetons.u }
            width: Math.min(27 * Jetons.u, parent.width - 2 * fenetre.marge)
            height: texteBandeau.height + 1.6 * Jetons.u
            color: Jetons.fond
            border.width: 1
            border.color: Jetons.trait
            readonly property var c: fenetre.chaineSuivie
            function heureDite(m) { return (Math.floor(m / 60) % 24) + " h " + String(Math.floor(m % 60)).padStart(2, "0") }
            MouseArea { anchors.fill: parent }      // un clic sur le bandeau ne met pas en pause
            Rectangle { width: 0.5 * Jetons.u; height: parent.height; color: Jetons.rayon(bandeauChaine.c.encre || "accueil").encre }
            Column {
                id: texteBandeau
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 1.5 * Jetons.u; rightMargin: Jetons.u }
                spacing: 0.2 * Jetons.u
                Texte { width: parent.width; font.features: ({ "tnum": 1 }); text: (bandeauChaine.c.numero || "") + "  " + (bandeauChaine.c.nom || "") }
                Texte { width: parent.width; taille: 1.3 * Jetons.u; graisse: 700; color: Jetons.crete; text: bandeauChaine.c.titre || "" }
                Texte { width: parent.width; text: bandeauChaine.c.enDirect ? "Pris en cours de route · fin à " + bandeauChaine.heureDite(bandeauChaine.c.fin || 0) : "Depuis le début" }
                // Hors direct, on a quitté l'horaire de la chaîne : la suite annoncée est le retour à l'antenne.
                Texte {
                    width: parent.width
                    readonly property var ensuite: bandeauChaine.c.ensuite || ({})
                    text: ensuite.titre !== undefined ? "Ensuite : " + ensuite.titre + ", à " + bandeauChaine.heureDite(ensuite.debut) : "Ensuite : retour sur la chaîne"
                }
                Item { width: 1; height: 0.3 * Jetons.u }
                Texte { width: parent.width; color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u; text: "Flèches haut et bas : changer de chaîne" }
            }
        }

        // Passer le générique : reste à l'écran même quand l'habillage s'est effacé, le temps du générique.
        Rectangle {
            visible: fenetre.dansGenerique && !voletReglages.visible
            anchors { right: parent.right; bottom: parent.bottom; rightMargin: fenetre.marge; bottomMargin: barreLecture.height + Jetons.u }
            width: boutonGenerique.width; height: boutonGenerique.height
            color: Jetons.fond
            Bouton { id: boutonGenerique; principal: true; texte: "Passer le générique"; onClique: fenetre.passerGenerique() }
        }

        // Épisode suivant : annoncé en fin d'épisode (voir annoncerEpisode), au même endroit que « Passer le générique ».
        Rectangle {
            visible: fenetre.episodePropose !== ""
            anchors { right: parent.right; bottom: parent.bottom; rightMargin: fenetre.marge; bottomMargin: barreLecture.height + Jetons.u }
            width: annonceEpisode.width + 2 * Jetons.u; height: annonceEpisode.height + 2 * Jetons.u
            color: Jetons.fond
            border.width: 1; border.color: Jetons.trait
            Accessible.role: Accessible.AlertMessage
            Accessible.name: "Épisode suivant dans " + fenetre.decompte + " secondes : " + fenetre.titreEpisodePropose
            Column {
                id: annonceEpisode
                x: Jetons.u; y: Jetons.u
                spacing: 0.6 * Jetons.u
                Texte { color: Jetons.texte2; text: "Épisode suivant dans " + fenetre.decompte + " s" }
                Titre { width: Math.min(implicitWidth, 28 * Jetons.u); taille: 1.4 * Jetons.u; text: fenetre.titreEpisodePropose }
                Row {
                    spacing: 0.6 * Jetons.u
                    Bouton { principal: true; texte: "Lire maintenant"; onClique: fenetre.lancerEpisodePropose() }
                    Bouton { texte: "Arrêter"; onClique: fenetre.arreterLecture() }
                }
                Texte { color: Jetons.texte2; taille: 0.8 * Jetons.u; text: Jetons.canape ? "OK : lire maintenant · Retour : arrêter" : "Entrée : lire maintenant · Échap : arrêter" }
            }
        }

        // Bas : fil de lecture, temps, commandes.
        Rectangle {
            id: barreLecture
            visible: habillage.montre
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            // Fenêtre étroite ou mode canapé : les commandes de droite passent sur une seconde ligne plutôt que de recouvrir celles de gauche.
            readonly property bool serree: filVideo.width - commandesGauche.width - commandesDroite.fixes - 2 * Jetons.u < 14 * Jetons.u
            height: (serree ? 10.9 : 7.4) * Jetons.u + fenetre.margeV
            color: "#e60c0c0c"
            Fil {
                id: filVideo
                anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: fenetre.marge; rightMargin: fenetre.marge; topMargin: 0.9 * Jetons.u }
                part: lecteur.duree > 0 ? lecteur.position / lecteur.duree : 0
                onChercher: part => lecteur.allerA(part * lecteur.duree)
            }
            Texte { anchors { left: filVideo.left; top: filVideo.bottom; topMargin: 0.2 * Jetons.u }
                text: Jetons.duree(lecteur.position); font.features: ({ "tnum": 1 }) }
            Texte {
                anchors { right: filVideo.right; top: filVideo.bottom; topMargin: 0.2 * Jetons.u }
                font.features: ({ "tnum": 1 })
                text: "reste " + Jetons.duree(lecteur.duree - lecteur.position) + " · fin à " + fenetre.heureDeFin()
            }
            Row {
                id: commandesGauche
                anchors { left: filVideo.left; top: filVideo.bottom; topMargin: 2 * Jetons.u }
                spacing: 0.4 * Jetons.u
                Bouton { principal: true; texte: lecteur.enPause ? "Lecture" : "Pause"; onClique: lecteur.basculerPause() }
                Bouton { texte: "− " + fenetre.sautArriere + " s"; onClique: lecteur.sauter(-fenetre.sautArriere) }
                Bouton { texte: "+ " + fenetre.sautAvant + " s"; onClique: lecteur.sauter(fenetre.sautAvant) }
                Bouton { texte: "Précédent"; visible: fenetre.file.length > 1; onClique: fenetre.precedent() }
                Bouton { texte: "Suivant"; visible: fenetre.file.length > 1; onClique: fenetre.suivant() }
            }
            Row {
                id: commandesDroite
                anchors { right: filVideo.right; top: filVideo.bottom; topMargin: (barreLecture.serree ? 5.5 : 2) * Jetons.u }
                spacing: 0.4 * Jetons.u
                // Les libellés de pistes viennent des fichiers et peuvent être très longs : « Son » et « Sous-titres » se partagent
                // ce qui reste de la barre une fois comptés les autres boutons, pour ne jamais recouvrir les commandes de gauche.
                readonly property real fixes: (boutonGenerique2.visible ? boutonGenerique2.width + spacing : 0) + boutonImageSon.width + boutonPleinEcran.width + boutonSoiree.width + (boutonSuite.visible ? boutonSuite.width + spacing : 0) + (boutonExtrait.visible ? boutonExtrait.width + spacing : 0) + 4 * spacing
                readonly property real placePistes: filVideo.width - fixes - (barreLecture.serree ? 0 : commandesGauche.width + 2 * Jetons.u)
                Bouton {
                    readonly property var choisie: lecteur.pistesSon.find(p => p.choisie)
                    visible: lecteur.pistesSon.length > 0
                    largeurMax: commandesDroite.placePistes / 2
                    texte: "Son : " + (choisie ? choisie.libelle : "coupé") + (lecteur.pistesSon.length > 1 ? "  (" + lecteur.pistesSon.length + " pistes)" : "")
                    onClique: lecteur.pisteSonSuivante()
                }
                Bouton {
                    readonly property var choisis: lecteur.sousTitres.find(p => p.choisie)
                    visible: lecteur.sousTitres.length > 0
                    largeurMax: commandesDroite.placePistes / 2
                    texte: "Sous-titres : " + (choisis ? choisis.libelle : "aucun")
                    onClique: lecteur.sousTitresSuivants()
                }
                Bouton {
                    id: boutonGenerique2
                    visible: fenetre.estEpisode
                    texte: fenetre.aUnRepere ? "Oublier le générique" : fenetre.debutMarque < 0 ? "Générique : début" : "Générique : fin"
                    onClique: fenetre.marquerGenerique()
                }
                // Hors chaîne (on n'y choisit pas ce qui passe) et hors lecture d'extraits (un extrait d'extrait n'aurait pas de sens).
                Bouton {
                    id: boutonExtrait
                    visible: !fenetre.enChaine && fenetre.extraitsLus.length === 0
                    texte: fenetre.debutExtrait < 0 ? "Extrait : début" : "Extrait : fin"
                    principal: fenetre.debutExtrait >= 0
                    onClique: fenetre.marquerExtrait()
                }
                // La file n'a de bouton que lorsqu'elle contient quelque chose : la barre est déjà chargée.
                Bouton {
                    id: boutonSuite
                    visible: fenetre.aSuivre.length > 0
                    texte: "À suivre (" + fenetre.aSuivre.length + ")"
                    principal: voletSuite.visible
                    onClique: { voletReglages.visible = false; voletSuite.ouvert = !voletSuite.ouvert }
                }
                Bouton { id: boutonSoiree; texte: "Soirée"; principal: fenetre.soiree; onClique: fenetre.soiree = !fenetre.soiree }
                Bouton { id: boutonImageSon; texte: "Image et son"; principal: voletReglages.visible; onClique: { voletSuite.ouvert = false; voletReglages.visible = !voletReglages.visible } }
                Bouton { id: boutonPleinEcran; texte: "Plein écran"; onClique: fenetre.visibility = fenetre.visibility === Window.FullScreen ? Window.Windowed : Window.FullScreen }
            }
        }
    }

    // Volet « À suivre » : la file, à droite de l'image comme le volet Image et son (l'un ferme l'autre).
    Rectangle {
        id: voletSuite
        property bool ouvert: false
        parent: habillage
        // Une file vidée (dernier titre retiré ou lu) referme le volet : il n'aurait plus rien à montrer.
        visible: ouvert && fenetre.aSuivre.length > 0
        onVisibleChanged: {
            if (!visible) ouvert = false
            else if (Jetons.canape) Qt.callLater(() => fenetre.premierFocus(voletSuite))
        }
        Keys.onPressed: event => fenetre.toucheSpatiale(event, voletSuite, null)
        anchors { right: parent.right; top: parent.top; rightMargin: fenetre.marge; topMargin: fenetre.margeV }
        width: 26 * Jetons.u
        height: Math.min(contenuSuite.implicitHeight + 2 * Jetons.u, parent.height - fenetre.margeV - barreLecture.height - 0.8 * Jetons.u)
        color: Jetons.fond; border.width: 1; border.color: Jetons.trait
        clip: true
        Column {
            id: contenuSuite
            anchors { fill: parent; margins: Jetons.u }
            spacing: 0.5 * Jetons.u
            Titre { text: "À suivre"; bottomPadding: 0.2 * Jetons.u }
            Repeater {
                model: fenetre.aSuivre
                Row {
                    id: ligneSuite
                    required property string modelData
                    required property int index
                    spacing: 0.4 * Jetons.u
                    Texte {
                        anchors.verticalCenter: parent.verticalCenter
                        width: contenuSuite.width - commandesSuite.width - ligneSuite.spacing
                        elide: Text.ElideRight
                        text: (ligneSuite.index + 1) + ". " + (bibliotheque.infos(ligneSuite.modelData).titre || "")
                    }
                    Row {
                        id: commandesSuite
                        spacing: 0.4 * Jetons.u
                        Bouton { texte: "Monter"; enabled: ligneSuite.index > 0; opacity: enabled ? 1 : 0.35; onClique: fenetre.monterDansLaSuite(ligneSuite.index) }
                        Bouton { texte: "Retirer"; onClique: fenetre.retirerDeLaSuite(ligneSuite.index) }
                    }
                }
            }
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
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom; rightMargin: fenetre.marge; topMargin: fenetre.margeV; bottomMargin: barreLecture.height + 0.8 * Jetons.u }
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
            return fenetre.videoOuverte && lecteur.imageEtroite && !fenetre.propositionTraitee && reglages.valeur("proposer_format") === "proposer"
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

    // Message de l'appli : une piste qui ne peut pas être lue, un fichier qui ne s'ouvre pas, une chaîne fermée.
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
        lecteur.reglerVolume(reglages.volumeSon(lecteur.sortieSon))
        if (essai.vue) aller(essai.vue)
        if (essai.section) pageReglages.section = essai.section
    }
    Timer { interval: 4500; running: essai.volet; onTriggered: voletReglages.visible = true }
    Timer { interval: 3500; running: essai.chaine > 0; onTriggered: fenetre.ouvrirChaine(essai.chaine, -1) }
    // Essai : ouvre la page du premier film du rayon ; à 2, ouvre aussi « Ce n'est pas le bon film ».
    Timer { interval: 3500; running: essai.fiche > 0; onTriggered: {
        if (essai.fiche === 3) { fenetre.sansFicheOuverte = true; return }      // 3 : la page « Sans fiche »
        fenetre.ouvrirCarte(bibliotheque.cheminsRayon()[essai.rang], essai.rang); if (essai.fiche > 1) ficheTitre.ouvrirChoix() } }
    Timer { interval: 3500; running: essai.lire; onTriggered: fenetre.lire(bibliotheque.cheminsRayon(), 0) }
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
