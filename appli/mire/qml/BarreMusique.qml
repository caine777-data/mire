// Barre claire du bas : ce qui joue sans image (morceau, radio, chaîne Musique), sortie de Principal.qml.
// Fil, titre, boutons, durée ; serrée (Canapé, fenêtre étroite), les boutons passent sur une seconde ligne.
// Elle attend dans « hote » la fenêtre principale (id « fenetre ») : enCours, enChaine, file, aSuivre, lignée...
import QtQuick
import QtQuick.Controls.Basic
import Mire

Rectangle {
    required property var hote
    required property var volet       // volet « À suivre » : le bouton « À suivre (n) » l'ouvre et le ferme
    // La rangée des boutons : la télécommande de la fenêtre y déplace le focus (touchePied, toucheSpatiale).
    property alias boutons: boutonsPied
    anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
    // Serrée (Canapé, fenêtre étroite) : les boutons passent sur une seconde ligne, sous le titre et la durée.
    height: lecteur.chemin !== "" ? 4.6 * Jetons.u + (piedContenu.serre ? piedContenu.hauteurLigne : 0) + (Jetons.canape ? hote.margeV : 0) : 0
    visible: height > 0
    color: Jetons.crete
    // La musique s'arrête pendant que la télécommande est dans la barre : le focus revient au contenu.
    onVisibleChanged: {
        if (!visible && hote.piedEnMain) hote.sortirPied()
        if (!visible) hote.fermerEnEcoute()
    }

    Fil {
        id: filPied
        clair: true
        // Une radio n'a pas de fil à parcourir : on ne revient pas en arrière dans un direct.
        visible: hote.enCours.genre !== "radio"
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: Jetons.canape ? hote.marge : 1.2 * Jetons.u; rightMargin: Jetons.canape ? hote.marge : 1.2 * Jetons.u }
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
        readonly property real placeBoutons: width - origineEnCours.width - 0.8 * Jetons.u - 12 * Jetons.u - dureePied.implicitWidth - 2 * ecart - (volumePied.visible ? volumePied.width + ecart : 0)
        readonly property bool serre: boutonsPied.implicitWidth > placeBoutons
        height: serre ? 2 * hauteurLigne : hauteurLigne
        // Pastille à l'encre du rayon de ce qui joue.
        Battement { visible: hote.radioEnCours; anchors { left: parent.left; verticalCenter: colonneTitre.verticalCenter }
            // En canapé, on les voit de loin : presque toute la hauteur de la barre.
            width: (Jetons.canape ? 7 : 3.5) * Jetons.u; height: (Jetons.canape ? 3 : 2.2) * Jetons.u; niveaux: hote.niveauxRadio }
        Rectangle { id: origineEnCours; visible: !hote.radioEnCours; anchors.verticalCenter: colonneTitre.verticalCenter; width: hote.radioEnCours ? (Jetons.canape ? 7 : 3.5) * Jetons.u : 0.7 * Jetons.u; height: width; color: Jetons.rayon(hote.enCours.rayon || "accueil").encre; border.width: 1; border.color: "#66000000" }
        Column {
            id: colonneTitre
            anchors { left: origineEnCours.right; leftMargin: 0.8 * Jetons.u }
            y: (piedContenu.hauteurLigne - height) / 2
            // Seul : jusqu'à la durée ; à côté des boutons : jusqu'à eux.
            width: (piedContenu.serre ? dureePied.x - piedContenu.ecart : boutonsPied.x - piedContenu.ecart) - x
            Texte { width: parent.width; text: hote.enCours.titre || ""; color: Jetons.fond; graisse: 600 }
            // Sur une chaîne (la chaîne Musique passe ici, sans image) : son numéro et son nom d'abord, comme sur le bandeau vidéo.
            Texte { width: parent.width; color: Jetons.fond; opacity: 0.72; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u
                text: [hote.enChaine ? Jetons.phrase(qsTr("Chaîne %1 · %2"), hote.chaineSuivie.numero, hote.chaineSuivie.nom) : "", hote.enCours.sousTitre].filter(Boolean).join(" · ") }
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
            Keys.onPressed: event => hote.touchePied(event)
            // Une chaîne se prend en route : on n'y saute pas de morceau, on change de chaîne.
            Bouton { clair: true; texte: qsTr("Chaîne −"); visible: hote.enChaine; onClique: hote.zapper(-1) }
            Bouton { clair: true; texte: qsTr("Précédent"); visible: !hote.enChaine && hote.file.length > 1; onClique: hote.precedent() }
            Bouton { id: boutonPausePied; clair: true; principal: true; encre: Jetons.fond; surEncre: Jetons.crete; texte: lecteur.enPause ? qsTr("Lecture") : qsTr("Pause"); onClique: lecteur.basculerPause() }
            Bouton { clair: true; texte: qsTr("Suivant"); visible: !hote.enChaine && hote.file.length > 1; onClique: hote.suivant() }
            Bouton { clair: true; texte: qsTr("Chaîne +"); visible: hote.enChaine; onClique: hote.zapper(1) }
            Bouton { clair: true; texte: qsTr("Arrêter"); onClique: hote.arreterLecture() }
            // La lignée part d'un morceau : pas d'une radio, ni d'une chaîne (on n'y choisit pas ce qui passe), ni d'un extrait.
            Bouton {
                clair: true
                visible: hote.enCours.genre === "audio" && !hote.enChaine && hote.extraitsLus.length === 0
                // Estompé quand rien ne peut partir de ce morceau ; un clic dit alors pourquoi.
                opacity: hote.refusDeLignee !== "" ? 0.45 : 1
                texte: hote.refusMontre ? hote.refusDeLignee : qsTr("Dans la lignée")
                onClique: hote.lancerLignee()
            }
            // Sans image, la file n'avait pas de volet : elle en a un ici, comme dans le lecteur vidéo.
            Bouton {
                clair: true
                visible: !hote.videoOuverte && hote.aSuivre.length > 0
                texte: Jetons.phrase(qsTr("À suivre (%1)"), hote.aSuivre.length)
                onClique: volet.ouvert = !volet.ouvert
            }
        }
        // Réglette du volume, toujours dépliée. À la télécommande, on la trouve dans « En écoute » : ici, les flèches
        // gauche et droite passent d'un bouton à l'autre et ne pourraient pas la régler.
        Row {
            id: volumePied
            visible: !Jetons.canape
            width: visible ? implicitWidth : 0
            anchors.right: parent.right
            y: (piedContenu.hauteurLigne - height) / 2
            spacing: 0.7 * Jetons.u
            Picto {
                anchors.verticalCenter: parent.verticalCenter
                nom: lecteur.muet ? "muet" : "son"; width: 1.5 * Jetons.u; couleur: Jetons.fond
                Accessible.role: Accessible.Button
                Accessible.name: lecteur.muet ? qsTr("Remettre le son") : qsTr("Couper le son")
                Accessible.onPressAction: lecteur.basculerMuet()
                MouseArea { anchors { fill: parent; margins: -0.5 * Jetons.u } cursorShape: Qt.PointingHandCursor; onClicked: lecteur.basculerMuet() }
            }
            Fil {
                anchors.verticalCenter: parent.verticalCenter
                width: 6.5 * Jetons.u
                clair: true
                opacity: lecteur.muet ? 0.45 : 1
                part: lecteur.volume / 100
                tirable: true
                Accessible.name: qsTr("Volume")
                Accessible.description: Jetons.phrase(qsTr("%1 pour cent"), lecteur.volume)
                onChercher: part => { if (lecteur.muet) lecteur.basculerMuet(); lecteur.reglerVolume(Math.round(part * 100)) }
                WheelHandler { onWheel: molette => lecteur.changerVolume(molette.angleDelta.y > 0 ? hote.pasVolume : -hote.pasVolume) }
            }
        }
        Texte {
            id: dureePied
            anchors { right: volumePied.left; rightMargin: volumePied.visible ? piedContenu.ecart : 0 }
            y: (piedContenu.hauteurLigne - height) / 2
            color: Jetons.fond
            font.features: ({ "tnum": 1 })
            text: hote.enCours.genre === "radio" ? qsTr("En direct") : Jetons.minutage(lecteur.position, lecteur.duree) + " / " + Jetons.minutage(lecteur.duree, lecteur.duree) + " · " + Jetons.finDite(hote.heureDeFin())
        }
    }
}
