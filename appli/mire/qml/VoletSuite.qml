// Volet « À suivre » : la file, à droite de l'image comme le volet Image et son, sortie de Principal.qml.
// Pendant un film il se pose dans l'habillage du lecteur ; pendant un morceau, sur la page, au-dessus de la barre claire.
// Il attend dans « hote » la fenêtre principale (id « fenetre ») : aSuivre, lignée, monterDansLaSuite()...
import QtQuick
import QtQuick.Controls.Basic
import Mire

Rectangle {
    id: voletSuite
    required property var hote
    required property Item lecteurHabille  // l'habillage du lecteur : le volet s'y pose pendant un film
    required property Item couche          // la scène : le volet s'y pose pendant un morceau
    required property Item barreClaire     // la barre de la musique : le volet s'arrête au-dessus
    property bool ouvert: false
    // Pendant un film, dans l'habillage du lecteur ; pendant un morceau, sur la page, au-dessus de la barre claire.
    parent: hote.videoOuverte ? lecteurHabille : couche
    // Sur la page, il passe devant l'interface (z 1) ; les voiles (mire de réglage, profils, aide) restent devant lui.
    z: hote.videoOuverte ? 0 : 4
    // Une file vidée (dernier titre retiré ou lu) referme le volet : il n'aurait plus rien à montrer.
    visible: ouvert && hote.aSuivre.length > 0
    onVisibleChanged: {
        if (!visible) ouvert = false
        else if (Jetons.canape) Qt.callLater(() => hote.premierFocus(voletSuite))
    }
    Keys.onPressed: event => hote.toucheSpatiale(event, voletSuite, null)
    anchors { right: parent.right; top: parent.top; rightMargin: hote.marge; topMargin: hote.margeV }
    width: 26 * Jetons.u
    height: Math.min(contenuSuite.implicitHeight + 2 * Jetons.u, parent.height - hote.margeV - (hote.videoOuverte ? lecteurHabille.barreLecture.height : barreClaire.height) - 0.8 * Jetons.u)
    color: Jetons.fond; border.width: 1; border.color: Jetons.trait
    clip: true
    MouseArea { anchors.fill: parent }      // un clic entre deux lignes ne traverse pas jusqu'à la page ou à l'image
    Column {
        id: contenuSuite
        anchors { fill: parent; margins: Jetons.u }
        spacing: 0.5 * Jetons.u
        Item {
            width: contenuSuite.width; height: Math.max(titreSuite.height, fermerSuite.height)
            Titre { id: titreSuite; anchors.verticalCenter: parent.verticalCenter; text: qsTr("À suivre"); bottomPadding: 0.2 * Jetons.u }
            // Sur la page, rien d'autre ne referme le volet que ce bouton, Échap ou un second appui sur « À suivre ».
            Bouton { id: fermerSuite; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                     texte: qsTr("Fermer")
                     onClique: hote.videoOuverte ? voletSuite.ouvert = false : hote.fermerSuiteSurPage() }
        }
        Row {
            visible: hote.ligneeEnRoute
            spacing: 0.5 * Jetons.u
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 0.25 * Jetons.u; height: Jetons.u; color: Jetons.rayon(hote.ligneeRayon).encre }
            Texte { width: contenuSuite.width - 0.75 * Jetons.u; elide: Text.ElideRight; graisse: 700; text: Jetons.phrase(qsTr("Dans la lignée de %1"), hote.ligneeTitre) }
        }
        // La file défile (audit designer 0.65, I12) : une lignée en apporte vingt-cinq d'un coup, plus que la hauteur
        // de l'écran ; avant, le volet s'arrêtait à huit titres et disait « et 17 autres », sans moyen de les voir.
        ListView {
            id: listeSuite
            width: contenuSuite.width
            height: Math.min(contentHeight, voletSuite.parent.height - hote.margeV - (hote.videoOuverte ? lecteurHabille.barreLecture.height : barreClaire.height)
                             - 0.8 * Jetons.u - 2 * Jetons.u - y - (arreterLignee.visible ? arreterLignee.height + contenuSuite.spacing : 0))
            clip: true
            spacing: 0.3 * Jetons.u
            keyNavigationEnabled: false
            boundsBehavior: Flickable.StopAtBounds
            model: hote.aSuivre
            delegate: Item {
                id: ligneSuite
                required property string modelData
                required property int index
                width: listeSuite.width
                height: Math.max(textesSuite.implicitHeight, 2.6 * Jetons.u)
                // Les pictogrammes se montrent au survol ou au focus de la ligne, comme dans une playlist.
                readonly property bool gestes: survolSuite.hovered || commandesSuite.aLeFocus
                readonly property var infos: bibliotheque.infos(modelData)
                // Un titre de la lignée dit pourquoi il est là ; un titre mis de côté à la main n'a rien à justifier.
                readonly property string raison: hote.ligneeEnRoute ? (hote.ligneeRaisons[modelData] || "") : ""
                readonly property string serie: infos.repere ? infos.serie + " · " + infos.repere : ""
                HoverHandler { id: survolSuite }
                Column {
                    id: textesSuite
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - commandesSuite.width - 0.4 * Jetons.u
                    Texte { width: parent.width; elide: Text.ElideRight; text: (ligneSuite.index + 1) + ". " + (ligneSuite.infos.titre || "") }
                    Texte {
                        visible: ligneSuite.raison !== "" || ligneSuite.serie !== ""
                        width: parent.width; elide: Text.ElideRight
                        color: Jetons.texte2; taille: 0.8 * Jetons.u
                        text: ligneSuite.raison === "" ? ligneSuite.serie : ligneSuite.raison + (ligneSuite.infos.sousTitre ? " · " + ligneSuite.infos.sousTitre : "")
                    }
                }
                // Toujours là en Canapé (pas de survol à la télécommande) ; au Bureau, au survol seulement.
                ActionsLigne {
                    id: commandesSuite
                    // Retrait : le contour de focus déborde du bouton, la liste le rognerait.
                    anchors { right: parent.right; rightMargin: 0.4 * Jetons.u; verticalCenter: parent.verticalCenter }
                    visible: Jetons.canape || ligneSuite.gestes
                    montrerDescendre: false
                    peutMonter: ligneSuite.index > 0
                    bulleDessous: ligneSuite.index === 0
                    onMonter: hote.monterDansLaSuite(ligneSuite.index)
                    onRetirer: hote.retirerDeLaSuite(ligneSuite.index)
                }
            }
        }
        Bouton { id: arreterLignee; visible: hote.ligneeEnRoute; texte: qsTr("Arrêter la lignée"); onClique: hote.arreterLignee() }
    }
}
