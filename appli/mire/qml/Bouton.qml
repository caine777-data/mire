// Bouton à angles vifs. « principal » le remplit de l'encre fournie ; « clair » l'adapte à la barre blanche.
import QtQuick

Rectangle {
    id: bouton
    property string texte
    property bool principal: false
    property bool clair: false
    property color encre: Jetons.crete
    property color surEncre: Jetons.fond
    property real largeurMax: 0     // au-delà, le libellé est coupé par des points de suspension ; 0 : pas de limite
    signal clique()

    implicitWidth: largeurMax > 0 ? Math.min(libelle.implicitWidth + 2 * Jetons.u, largeurMax) : libelle.implicitWidth + 2 * Jetons.u
    implicitHeight: 2.9 * Jetons.u
    activeFocusOnTab: true
    color: principal ? encre : survol.hovered ? (clair ? "#22000000" : Jetons.surface2) : "transparent"
    border.width: principal ? 0 : 1
    border.color: clair ? "#55000000" : Jetons.trait

    Texte {
        id: libelle
        anchors.centerIn: parent
        width: Math.min(implicitWidth, bouton.width - 2 * Jetons.u)
        text: bouton.texte
        graisse: 600
        color: bouton.principal ? bouton.surEncre : bouton.clair ? Jetons.fond : Jetons.texte
    }
    // Contour de focus : blanc de crête, ou noir sur la barre blanche.
    Rectangle {
        anchors.fill: parent
        anchors.margins: -0.3 * Jetons.u
        color: "transparent"
        border.width: 0.2 * Jetons.u
        border.color: bouton.clair ? Jetons.fond : Jetons.crete
        visible: bouton.activeFocus
    }
    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: bouton.clique() }
    Keys.onReturnPressed: bouton.clique()
    Keys.onEnterPressed: bouton.clique()
    Keys.onSpacePressed: bouton.clique()
}
