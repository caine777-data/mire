// Les sept barres de mire en égaliseur : chacune monte avec le niveau de sa bande de son, des graves (à gauche)
// aux aigus. Sert pendant une radio, où il n'y a ni fil de lecture ni pochette à montrer.
import QtQuick

Item {
    id: battement
    property var niveaux: []                 // sept hauteurs entre 0 et 1, données par le lecteur
    readonly property real repos: 0.12       // part de la hauteur gardée au silence : les barres restent visibles
    readonly property int lissage: 90        // ms ; le lecteur envoie une mesure toutes les 50 ms environ
    readonly property real pas: width / Jetons.rayons.length

    Repeater {
        model: Jetons.rayons
        Rectangle {
            required property var modelData
            required property int index
            x: index * battement.pas
            width: Math.ceil(battement.pas)
            anchors.bottom: parent.bottom
            height: battement.height * (battement.repos + (1 - battement.repos) * (battement.niveaux[index] || 0))
            color: modelData.encre
            Behavior on height { NumberAnimation { duration: battement.lissage; easing.type: Easing.OutQuad } }
        }
    }
}
