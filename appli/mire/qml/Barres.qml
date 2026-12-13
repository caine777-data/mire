// Bandeau de sept barres ; la barre du rayon courant s'élargit.
// Avec « enTravail », une vague d'ombre parcourt les barres : Mire travaille en fond.
import QtQuick

Row {
    id: barres
    property int actif: -1          // rang du rayon courant, -1 pour des barres égales
    property real opaciteBarres: 1
    property bool enTravail: false
    readonly property int pasVague: 110        // ms entre deux barres : la vague traverse le bandeau en moins d'une seconde
    readonly property real creuxVague: 0.22    // opacité d'une barre au creux de la vague
    readonly property real parts: Jetons.rayons.length + (actif >= 0 ? 4 : 0)

    Repeater {
        model: Jetons.rayons
        Rectangle {
            required property var modelData
            required property int index
            height: barres.height
            width: barres.width * (index === barres.actif ? 5 : 1) / barres.parts
            color: modelData.encre
            // « pouls » à part de l'opacité : la liaison avec opaciteBarres survit à l'animation.
            property real pouls: 1
            opacity: barres.opaciteBarres * pouls
            SequentialAnimation on pouls {
                running: barres.enTravail
                loops: Animation.Infinite
                onRunningChanged: if (!running) pouls = 1
                PauseAnimation { duration: index * barres.pasVague }
                NumberAnimation { to: barres.creuxVague; duration: 2 * barres.pasVague; easing.type: Easing.InOutSine }
                NumberAnimation { to: 1; duration: 3 * barres.pasVague; easing.type: Easing.InOutSine }
                PauseAnimation { duration: (Jetons.rayons.length - index + 2) * barres.pasVague }
            }
            Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
        }
    }
}
