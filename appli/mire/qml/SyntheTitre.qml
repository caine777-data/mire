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
    width: texte.width + 1.3 * Jetons.u
    height: texte.height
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
        Rectangle { width: 0.3 * Jetons.u; height: parent.height; color: synthe.encre }
        Column {
            id: texte
            x: 1.3 * Jetons.u
            spacing: 0.3 * Jetons.u
            // Une ombre portée nette : le synthé se pose sur l'image, sans cartouche.
            Titre { text: synthe.titre; taille: 2 * Jetons.u; color: Jetons.crete; style: Text.Raised; styleColor: "#cc000000" }
            Texte { text: synthe.ligne; taille: 0.92 * Jetons.u; color: Jetons.crete; style: Text.Raised; styleColor: "#cc000000" }
        }
    }
}
