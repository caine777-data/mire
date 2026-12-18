// Poignée d'une ligne qu'on range à la souris (audit designer 0.65, I12) : six points, et un glisser vertical.
// Elle ne range rien elle-même : elle dit où passe le pointeur (position dans la scène), la liste en déduit la place.
import QtQuick

Item {
    id: poignee
    signal glisse(point positionScene)
    signal lache()
    readonly property bool enCours: glisser.active
    width: 1.6 * Jetons.u
    height: 2.4 * Jetons.u
    Accessible.ignored: true      // au clavier et au lecteur d'écran, Monter et Descendre font le même travail

    Grid {
        anchors.centerIn: parent
        columns: 2; spacing: 0.22 * Jetons.u
        Repeater {
            model: 6
            Rectangle { width: 0.22 * Jetons.u; height: width; color: poignee.enCours ? Jetons.crete : Jetons.texte2 }
        }
    }
    HoverHandler { cursorShape: glisser.active ? Qt.ClosedHandCursor : Qt.OpenHandCursor }
    DragHandler {
        id: glisser
        target: null                       // la ligne ne suit pas le pointeur : c'est la liste qui la change de place
        xAxis.enabled: false
        onCentroidChanged: if (active) poignee.glisse(centroid.scenePosition)
        onActiveChanged: if (!active) poignee.lache()
    }
}
