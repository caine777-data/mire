// Synthé d'ouverture : le titre qui commence, annoncé quelques secondes en bas de l'image, comme sur une chaîne.
// Un filet à l'encre du rayon, le titre, une ligne de précisions. Il entre par un court glissement et s'efface seul ;
// avec « Réduire les animations », il paraît et disparaît sans mouvement.
import QtQuick

Item {
    id: synthe
    property string titre
    property string ligne
    property color encre: Jetons.crete
    readonly property int tenueMs: 4000
    readonly property real glissement: Jetons.u
    property real largeurMax: 60 * Jetons.u
    readonly property real retrait: 1.5 * Jetons.u          // du filet au texte
    readonly property real largeurTexteMax: largeurMax - retrait - Jetons.u
    width: texte.width + retrait + Jetons.u
    height: texte.height + 1.6 * Jetons.u
    opacity: 0
    visible: opacity > 0
    Accessible.ignored: true            // le titre est déjà annoncé à l'ouverture du lecteur

    function annoncer() {
        animation.stop(); tenue.stop()
        if (application.mouvementReduit) { decalage.x = 0; opacity = 1; tenue.restart() }
        else animation.restart()
    }
    function retirer() { animation.stop(); tenue.stop(); opacity = 0 }

    Timer { id: tenue; interval: synthe.tenueMs; onTriggered: synthe.opacity = 0 }
    SequentialAnimation {
        id: animation
        ParallelAnimation {
            NumberAnimation { target: decalage; property: "x"; from: -synthe.glissement; to: 0; duration: 300; easing.type: Easing.OutCubic }
            NumberAnimation { target: synthe; property: "opacity"; from: 0; to: 1; duration: 300 }
        }
        PauseAnimation { duration: synthe.tenueMs }
        NumberAnimation { target: synthe; property: "opacity"; to: 0; duration: 250 }
    }
    Item {
        id: decalage
        width: parent.width; height: parent.height
        // Le cartouche du bandeau de chaîne : sans lui, le texte blanc ne se lisait plus sur une image claire.
        Rectangle { anchors.fill: parent; color: Jetons.fond; border.width: 1; border.color: Jetons.trait }
        Rectangle { width: 0.5 * Jetons.u; height: parent.height; color: synthe.encre }
        Column {
            id: texte
            x: synthe.retrait; anchors.verticalCenter: parent.verticalCenter
            spacing: 0.3 * Jetons.u
            Titre { width: Math.min(implicitWidth, synthe.largeurTexteMax); text: synthe.titre; taille: 2 * Jetons.u; color: Jetons.crete }
            Texte { width: Math.min(implicitWidth, synthe.largeurTexteMax); text: synthe.ligne; taille: 0.92 * Jetons.u; color: Jetons.crete }
        }
    }
}
