// Pictogramme au trait, à bouts carrés : un écran d'ordinateur (pied et socle) ou une télévision (deux pieds).
// Dessiné en rectangles plutôt qu'en image : il suit l'unité de l'interface et sa couleur se lie comme un texte.
import QtQuick

Item {
    id: picto
    property bool television: false
    property color couleur: Jetons.texte
    readonly property real trait: Math.max(1.7, 0.11 * Jetons.u)
    width: 1.6 * Jetons.u
    height: 1.4 * Jetons.u

    Rectangle {
        id: dalle
        width: parent.width
        height: (picto.television ? 1.05 : 0.95) * Jetons.u
        color: "transparent"
        border.width: picto.trait
        border.color: picto.couleur
    }
    // Télévision : deux pieds écartés, posés sous la dalle.
    Repeater {
        model: picto.television ? [0.2, 0.8] : []
        Rectangle {
            required property real modelData
            x: picto.width * modelData - width / 2
            y: dalle.height + 0.12 * Jetons.u
            width: 0.36 * Jetons.u
            height: picto.trait
            color: picto.couleur
        }
    }
    // Écran de bureau : un pied au centre, et son socle.
    Rectangle {
        visible: !picto.television
        anchors.horizontalCenter: parent.horizontalCenter
        y: dalle.height
        width: picto.trait
        height: 0.28 * Jetons.u
        color: picto.couleur
    }
    Rectangle {
        visible: !picto.television
        anchors.horizontalCenter: parent.horizontalCenter
        y: dalle.height + 0.28 * Jetons.u
        width: 0.8 * Jetons.u
        height: picto.trait
        color: picto.couleur
    }
}
