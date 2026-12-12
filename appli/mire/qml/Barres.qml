// Bandeau de sept barres ; la barre du rayon courant s'élargit.
import QtQuick

Row {
    id: barres
    property int actif: -1          // rang du rayon courant, -1 pour des barres égales
    property real opaciteBarres: 1
    readonly property real parts: Jetons.rayons.length + (actif >= 0 ? 4 : 0)

    Repeater {
        model: Jetons.rayons
        Rectangle {
            required property var modelData
            required property int index
            height: barres.height
            width: barres.width * (index === barres.actif ? 5 : 1) / barres.parts
            color: modelData.encre
            opacity: barres.opaciteBarres
            Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
        }
    }
}
