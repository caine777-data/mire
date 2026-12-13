// Bouton à angles vifs. « principal » le remplit de l'encre fournie ; « clair » l'adapte à la barre blanche.
import QtQuick

Rectangle {
    id: bouton
    property string texte
    // Pour les lecteurs d'écran (Narrateur, VoiceOver, Orca) : un bouton, avec son libellé.
    Accessible.role: Accessible.Button
    Accessible.name: texte
    Accessible.onPressAction: clique()
    property bool principal: false
    property bool clair: false
    property color encre: Jetons.crete
    property color surEncre: Jetons.fond
    property real largeurMax: 0     // au-delà, le libellé est coupé par des points de suspension ; 0 : pas de limite
    signal clique()

    // La largeur naturelle du libellé est mesurée à part : la lire sur le texte lui-même, dont la largeur
    // dépend de celle du bouton, faisait tourner la liaison en rond dès qu'une limite était posée.
    TextMetrics { id: mesure; font: libelle.font; text: bouton.texte }
    readonly property real largeurLibelle: Math.ceil(mesure.advanceWidth)
    implicitWidth: largeurMax > 0 ? Math.min(largeurLibelle + 2 * Jetons.u, largeurMax) : largeurLibelle + 2 * Jetons.u
    implicitHeight: 2.9 * Jetons.u
    activeFocusOnTab: true
    color: principal ? encre : survol.hovered ? (clair ? "#22000000" : Jetons.surface2) : "transparent"
    border.width: principal ? 0 : 1
    border.color: clair ? "#55000000" : Jetons.trait

    Texte {
        id: libelle
        // Le bouton porte déjà ce libellé : lu une seule fois.
        Accessible.ignored: true
        anchors.centerIn: parent
        width: Math.min(bouton.largeurLibelle, bouton.width - 2 * Jetons.u)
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
