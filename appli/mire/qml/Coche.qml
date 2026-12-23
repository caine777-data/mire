// Case à cocher avec son libellé, pour un choix qui s'ajoute à un autre dans un panneau.
import QtQuick

Item {
    id: coche
    property string texte
    property bool cochee: false
    signal bascule()
    implicitHeight: Math.max(carre.height, libelle.height)
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox
    Accessible.name: texte
    Accessible.checkable: true
    Accessible.checked: cochee
    Accessible.onPressAction: bascule()
    Rectangle {
        id: carre
        width: 1.35 * Jetons.u; height: width
        color: coche.cochee ? Jetons.crete : survol.hovered ? Jetons.surface2 : Jetons.fond
        border.width: 1; border.color: coche.cochee ? Jetons.crete : Jetons.traitChamp
        Picto { anchors.centerIn: parent; visible: coche.cochee; nom: "coche"; width: 0.95 * Jetons.u; couleur: Jetons.fond }
        Rectangle { anchors { fill: parent; margins: -0.3 * Jetons.u } visible: coche.activeFocus; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete }
    }
    Texte {
        id: libelle
        Accessible.ignored: true
        anchors { left: carre.right; leftMargin: 0.7 * Jetons.u; right: parent.right }
        text: coche.texte
        color: coche.activeFocus ? Jetons.crete : Jetons.texte
        wrapMode: Text.WordWrap; elide: Text.ElideNone
    }
    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: coche.bascule() }      // saisie : voir Bouton.qml
    Keys.onReturnPressed: bascule()
    Keys.onEnterPressed: bascule()
    Keys.onSpacePressed: bascule()
}
