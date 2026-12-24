// Fil de lecture : piste, partie lue, et l'anneau « vous êtes ici », seule courbe de l'habillage.
import QtQuick

Item {
    id: fil
    property real part: 0            // entre 0 et 1
    property bool clair: false       // vrai sur la barre blanche du bas
    property bool tirable: false     // vrai pour un volume : le réglage suit la souris. Sur un film, chaque pas rechargerait l'image
    signal chercher(real part)
    implicitHeight: 1.2 * Jetons.u
    // Pour les lecteurs d'écran : un curseur, dont la valeur est la part du titre déjà lue.
    Accessible.role: Accessible.Slider
    Accessible.name: qsTr("Position dans le titre")
    Accessible.description: Jetons.phrase(qsTr("%1 pour cent"), Math.round(part * 100))

    readonly property color plein: clair ? Jetons.fond : Jetons.crete
    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 0.22 * Jetons.u; color: fil.plein; opacity: 0.25 }
    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width * fil.part; height: 0.22 * Jetons.u; color: fil.plein }
    Rectangle {
        x: parent.width * fil.part - width / 2
        anchors.verticalCenter: parent.verticalCenter
        width: 1.1 * Jetons.u; height: width; radius: width / 2
        color: fil.clair ? Jetons.crete : Jetons.fond
        border.width: 0.24 * Jetons.u
        border.color: fil.plein
    }
    MouseArea {
        anchors.fill: parent
        anchors.margins: -0.5 * Jetons.u
        cursorShape: Qt.PointingHandCursor
        function aller(x) { fil.chercher(Math.max(0, Math.min(1, (x - 0.5 * Jetons.u) / fil.width))) }
        onClicked: mouse => aller(mouse.x)
        onPositionChanged: mouse => { if (fil.tirable) aller(mouse.x) }
    }
}
