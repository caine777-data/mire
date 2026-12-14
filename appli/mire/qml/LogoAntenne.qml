// Le M de Mire en sept barres, sans fond : le logo d'antenne, posé dans un coin de l'image.
import QtQuick

Row {
    id: logo
    property real hauteur: 2.2 * Jetons.u
    // Hauteur de chaque barre, en part de la hauteur du logo : le dessin de l'icône (icone/mire.svg).
    readonly property var parts: [1, 0.75, 0.54, 0.375, 0.54, 0.75, 1]
    readonly property real largeurBarre: hauteur / 8
    height: hauteur
    spacing: largeurBarre / 6
    Repeater {
        model: Jetons.rayons
        Rectangle {
            required property var modelData
            required property int index
            anchors.bottom: parent.bottom
            width: logo.largeurBarre
            height: logo.hauteur * logo.parts[index]
            color: modelData.encre
        }
    }
}
