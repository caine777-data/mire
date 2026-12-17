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
    // Au-delà, le volet dit combien il en reste : une lignée en apporte vingt-cinq d'un coup, plus que la hauteur de l'écran.
    readonly property int lignesMax: 8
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
            Titre { id: titreSuite; anchors.verticalCenter: parent.verticalCenter; text: "À suivre"; bottomPadding: 0.2 * Jetons.u }
            // Sur la page, rien d'autre ne referme le volet que ce bouton, Échap ou un second appui sur « À suivre ».
            Bouton { id: fermerSuite; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                     texte: "Fermer"
                     onClique: hote.videoOuverte ? voletSuite.ouvert = false : hote.fermerSuiteSurPage() }
        }
        Row {
            visible: hote.ligneeEnRoute
            spacing: 0.5 * Jetons.u
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 0.25 * Jetons.u; height: Jetons.u; color: Jetons.rayon(hote.ligneeRayon).encre }
            Texte { width: contenuSuite.width - 0.75 * Jetons.u; elide: Text.ElideRight; graisse: 700; text: "Dans la lignée de " + hote.ligneeTitre }
        }
        Repeater {
            model: hote.aSuivre.slice(0, voletSuite.lignesMax)
            Row {
                id: ligneSuite
                required property string modelData
                required property int index
                readonly property var infos: bibliotheque.infos(modelData)
                // Un titre de la lignée dit pourquoi il est là ; un titre mis de côté à la main n'a rien à justifier.
                readonly property string raison: hote.ligneeEnRoute ? (hote.ligneeRaisons[modelData] || "") : ""
                readonly property string serie: infos.repere ? infos.serie + " · " + infos.repere : ""
                spacing: 0.4 * Jetons.u
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    width: contenuSuite.width - commandesSuite.width - ligneSuite.spacing
                    Texte { width: parent.width; elide: Text.ElideRight; text: (ligneSuite.index + 1) + ". " + (ligneSuite.infos.titre || "") }
                    Texte {
                        visible: ligneSuite.raison !== "" || ligneSuite.serie !== ""
                        width: parent.width; elide: Text.ElideRight
                        color: Jetons.texte2; taille: 0.8 * Jetons.u
                        text: ligneSuite.raison === "" ? ligneSuite.serie : ligneSuite.raison + (ligneSuite.infos.sousTitre ? " · " + ligneSuite.infos.sousTitre : "")
                    }
                }
                Row {
                    id: commandesSuite
                    spacing: 0.4 * Jetons.u
                    Bouton { texte: "Monter"; enabled: ligneSuite.index > 0; opacity: enabled ? 1 : 0.35; onClique: hote.monterDansLaSuite(ligneSuite.index) }
                    Bouton { texte: "Retirer"; onClique: hote.retirerDeLaSuite(ligneSuite.index) }
                }
            }
        }
        Texte {
            visible: hote.aSuivre.length > voletSuite.lignesMax
            color: Jetons.texte2
            text: "et " + (hote.aSuivre.length - voletSuite.lignesMax) + (hote.aSuivre.length - voletSuite.lignesMax > 1 ? " autres" : " autre")
        }
        Bouton { visible: hote.ligneeEnRoute; texte: "Arrêter la lignée"; onClique: hote.arreterLignee() }
    }
}
