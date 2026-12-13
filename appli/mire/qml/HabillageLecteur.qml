// Habillage du lecteur vidéo, sorti de Principal.qml : retour et titre, bandeau de chaîne, « Passer le générique »,
// annonce de l'épisode suivant et barre de lecture (fil, temps, commandes). Il se pose par-dessus l'image.
// Il attend dans « hote » la fenêtre principale (id « fenetre ») et les volets qu'elle porte ; les boutons de la barre
// sont exposés par alias, car la télécommande de la fenêtre y déplace le focus (boutonsBarre, prendreBarre).
import QtQuick
import QtQuick.Controls.Basic
import Mire

Item {
    required property var hote
    required property var voletReglages   // volet Image et son : un volet ouvert empêche l'effacement de l'habillage
    required property var voletSuite      // volet « À suivre »
    required property var ficheTitre      // à la fin de la lecture, la télécommande y reprend le focus
    property alias retour: retour
    property alias commandesGauche: commandesGauche
    property alias commandesDroite: commandesDroite
    property alias barreLecture: barreLecture
    property alias boutonSoiree: boutonSoiree
    property alias boutonImageSon: boutonImageSon
    id: habillage
    z: 2
    anchors.fill: parent
    visible: hote.videoOuverte
    property bool montre: true
    property bool barreEnMain: false       // la barre a été appelée à la télécommande : les flèches la parcourent
    onMontreChanged: if (!montre) barreEnMain = false
    onVisibleChanged: {
        barreEnMain = false
        // Lecture finie ou arrêtée : le focus retourne à la bibliothèque, sinon plus aucune flèche ne répond.
        if (!visible && Jetons.canape) Qt.callLater(hote.ficheOuverte === "" ? hote.entrerContenu : ficheTitre.reprendreFocus)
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
        onDoubleClicked: hote.visibility = hote.visibility === Window.FullScreen ? Window.Windowed : Window.FullScreen
    }

    // Haut : retour et titre, dans un cartouche opaque.
    Row {
        visible: habillage.montre
        x: hote.marge; y: hote.margeV
        spacing: 0
        Rectangle {
            width: retour.width; height: retour.height; color: Jetons.fond
            Bouton { id: retour; texte: "Retour"; onClique: hote.arreterLecture() }
        }
        Rectangle {
            height: retour.height
            width: titreVideo.implicitWidth + 2.2 * Jetons.u
            color: Jetons.fond
            Rectangle { id: encreVideo; x: 0.8 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; color: Jetons.rayon(hote.enCours.rayon || "accueil").encre }
            Titre { id: titreVideo; anchors { left: encreVideo.right; leftMargin: 0.7 * Jetons.u; verticalCenter: parent.verticalCenter }
            text: hote.enChaine ? hote.chaineSuivie.titre + "  ·  Chaîne " + hote.chaineSuivie.numero + " · " + hote.chaineSuivie.nom : (hote.extraitsLus.length > 0 ? "Extrait · " : "") + (hote.enCours.titre || "") }
        }
    }

    // Bandeau de la chaîne suivie : s'efface au repos avec le reste de l'habillage.
    Rectangle {
        id: bandeauChaine
        visible: habillage.montre && hote.enChaine
        x: hote.marge
        anchors { bottom: parent.bottom; bottomMargin: barreLecture.height + Jetons.u }
        width: Math.min(27 * Jetons.u, parent.width - 2 * hote.marge)
        height: texteBandeau.height + 1.6 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.trait
        readonly property var c: hote.chaineSuivie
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
        visible: hote.dansGenerique && !voletReglages.visible
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: hote.marge; bottomMargin: barreLecture.height + Jetons.u }
        width: boutonGenerique.width; height: boutonGenerique.height
        color: Jetons.fond
        Bouton { id: boutonGenerique; principal: true; texte: "Passer le générique"; onClique: hote.passerGenerique() }
    }

    // Épisode suivant : annoncé en fin d'épisode (voir annoncerEpisode), au même endroit que « Passer le générique ».
    Rectangle {
        visible: hote.episodePropose !== ""
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: hote.marge; bottomMargin: barreLecture.height + Jetons.u }
        width: annonceEpisode.width + 2 * Jetons.u; height: annonceEpisode.height + 2 * Jetons.u
        color: Jetons.fond
        border.width: 1; border.color: Jetons.trait
        Accessible.role: Accessible.AlertMessage
        Accessible.name: "Épisode suivant dans " + hote.decompte + " secondes : " + hote.titreEpisodePropose
        Column {
            id: annonceEpisode
            x: Jetons.u; y: Jetons.u
            spacing: 0.6 * Jetons.u
            Texte { color: Jetons.texte2; text: "Épisode suivant dans " + hote.decompte + " s" }
            Titre { width: Math.min(implicitWidth, 28 * Jetons.u); taille: 1.4 * Jetons.u; text: hote.titreEpisodePropose }
            Row {
                spacing: 0.6 * Jetons.u
                Bouton { principal: true; texte: "Lire maintenant"; onClique: hote.lancerEpisodePropose() }
                Bouton { texte: "Arrêter"; onClique: hote.arreterLecture() }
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
        height: (serree ? 10.9 : 7.4) * Jetons.u + hote.margeV
        color: "#e60c0c0c"
        Fil {
            id: filVideo
            anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: hote.marge; rightMargin: hote.marge; topMargin: 0.9 * Jetons.u }
            part: lecteur.duree > 0 ? lecteur.position / lecteur.duree : 0
            onChercher: part => lecteur.allerA(part * lecteur.duree)
        }
        Texte { anchors { left: filVideo.left; top: filVideo.bottom; topMargin: 0.2 * Jetons.u }
            text: Jetons.duree(lecteur.position); font.features: ({ "tnum": 1 }) }
        Texte {
            anchors { right: filVideo.right; top: filVideo.bottom; topMargin: 0.2 * Jetons.u }
            font.features: ({ "tnum": 1 })
            text: "reste " + Jetons.duree(lecteur.duree - lecteur.position) + " · fin à " + hote.heureDeFin()
        }
        Row {
            id: commandesGauche
            anchors { left: filVideo.left; top: filVideo.bottom; topMargin: 2 * Jetons.u }
            spacing: 0.4 * Jetons.u
            Bouton { principal: true; texte: lecteur.enPause ? "Lecture" : "Pause"; onClique: lecteur.basculerPause() }
            Bouton { texte: "− " + hote.sautArriere + " s"; onClique: lecteur.sauter(-hote.sautArriere) }
            Bouton { texte: "+ " + hote.sautAvant + " s"; onClique: lecteur.sauter(hote.sautAvant) }
            Bouton { texte: "Précédent"; visible: hote.file.length > 1; onClique: hote.precedent() }
            Bouton { texte: "Suivant"; visible: hote.file.length > 1; onClique: hote.suivant() }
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
                visible: hote.estEpisode
                texte: hote.aUnRepere ? "Oublier le générique" : hote.debutMarque < 0 ? "Générique : début" : "Générique : fin"
                onClique: hote.marquerGenerique()
            }
            // Hors chaîne (on n'y choisit pas ce qui passe) et hors lecture d'extraits (un extrait d'extrait n'aurait pas de sens).
            Bouton {
                id: boutonExtrait
                visible: !hote.enChaine && hote.extraitsLus.length === 0
                texte: hote.debutExtrait < 0 ? "Extrait : début" : "Extrait : fin"
                principal: hote.debutExtrait >= 0
                onClique: hote.marquerExtrait()
            }
            // La file n'a de bouton que lorsqu'elle contient quelque chose : la barre est déjà chargée.
            Bouton {
                id: boutonSuite
                visible: hote.aSuivre.length > 0
                texte: "À suivre (" + hote.aSuivre.length + ")"
                principal: voletSuite.visible
                onClique: { voletReglages.visible = false; voletSuite.ouvert = !voletSuite.ouvert }
            }
            Bouton { id: boutonSoiree; texte: "Soirée"; principal: hote.soiree; onClique: hote.soiree = !hote.soiree }
            Bouton { id: boutonImageSon; texte: "Image et son"; principal: voletReglages.visible; onClique: { voletSuite.ouvert = false; voletReglages.visible = !voletReglages.visible } }
            Bouton { id: boutonPleinEcran; texte: "Plein écran"; onClique: hote.visibility = hote.visibility === Window.FullScreen ? Window.Windowed : Window.FullScreen }
        }
    }
}
