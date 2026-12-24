// Bascule entre l'interface de bureau et celle de salon, en un seul bouton carré.
// C'est un réglage de distance, pas une action du moment : il n'a ni aplat blanc ni deux cases en tête de chaque écran.
// Le pictogramme montre le mode où l'on va. En Bureau, son libellé paraît au survol et au focus ; en Canapé il est
// écrit à côté, parce qu'un pictogramme seul ne se lit pas à trois mètres.
import QtQuick

Rectangle {
    id: bascule
    readonly property string libelle: Jetons.canape ? qsTr("Bureau") : qsTr("Canapé")
    readonly property string action: Jetons.canape ? qsTr("Passer en mode Bureau") : qsTr("Passer en mode Canapé")
    signal clique()
    Accessible.role: Accessible.Button
    Accessible.name: action
    Accessible.onPressAction: clique()
    implicitHeight: 2.9 * Jetons.u
    implicitWidth: Jetons.canape ? contenu.width + 2 * Jetons.u : implicitHeight
    activeFocusOnTab: true
    color: survol.hovered ? Jetons.surface2 : "transparent"
    border.width: 1
    border.color: Jetons.trait

    Row {
        id: contenu
        anchors.centerIn: parent
        spacing: 0.7 * Jetons.u
        PictoEcran { anchors.verticalCenter: parent.verticalCenter; television: !Jetons.canape }
        Texte { visible: Jetons.canape; anchors.verticalCenter: parent.verticalCenter; text: bascule.libelle; graisse: 600; Accessible.ignored: true }
    }
    // Même contour de focus que les boutons.
    Rectangle {
        anchors.fill: parent
        anchors.margins: -0.3 * Jetons.u
        color: "transparent"
        border.width: 0.2 * Jetons.u
        border.color: Jetons.crete
        visible: bascule.activeFocus
    }
    // Bulle du libellé, sous le bouton et calée à droite : il est au bord de la fenêtre.
    Rectangle {
        visible: !Jetons.canape && (survol.hovered || bascule.activeFocus)
        anchors { top: parent.bottom; topMargin: 0.5 * Jetons.u; right: parent.right }
        z: 10
        width: bulle.implicitWidth + 1.2 * Jetons.u
        height: bulle.implicitHeight + 0.7 * Jetons.u
        color: Jetons.surface
        border.width: 1
        border.color: Jetons.trait
        Texte { id: bulle; anchors.centerIn: parent; text: bascule.action; taille: 0.87 * Jetons.u; Accessible.ignored: true }
    }
    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: bascule.clique() }      // saisie : voir Bouton.qml
    Keys.onReturnPressed: bascule.clique()
    Keys.onEnterPressed: bascule.clique()
    Keys.onSpacePressed: bascule.clique()
}
