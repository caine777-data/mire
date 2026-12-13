// Choix entre quelques valeurs, toutes visibles : un geste suffit, sans liste à dérouler.
// Dans la bibliothèque, la valeur choisie est remplie de l'encre neutre ; sur la vidéo,
// elle est cernée de blanc, parce qu'elle agit sur ce qui joue.
import QtQuick

Flow {
    id: choix
    property var options: []          // [{ v: valeur, t: "Libellé" }]
    property var valeur
    property bool surVideo: false
    signal choisi(var v)
    spacing: -1                       // les filets voisins se recouvrent : un seul trait entre deux options

    Repeater {
        model: choix.options
        Rectangle {
            id: option
            required property var modelData
            readonly property bool actif: modelData.v === choix.valeur
            // Pour les lecteurs d'écran : un choix parmi plusieurs, coché ou non.
            Accessible.role: Accessible.RadioButton
            Accessible.name: modelData.t
            Accessible.checkable: true
            Accessible.checked: actif
            Accessible.onPressAction: choix.choisi(modelData.v)
            width: libelle.implicitWidth + 1.6 * Jetons.u
            height: 2.6 * Jetons.u
            z: actif || activeFocus ? 1 : 0
            activeFocusOnTab: true
            color: actif ? (choix.surVideo ? Jetons.surface2 : Jetons.rayons[0].encre) : survol.hovered ? Jetons.surface2 : "transparent"
            border.width: activeFocus ? 0.2 * Jetons.u : 1
            border.color: activeFocus || (actif && choix.surVideo) ? Jetons.crete : Jetons.trait
            Texte {
                id: libelle
                anchors.centerIn: parent
                text: option.modelData.t
                graisse: option.actif ? 700 : 500
                color: !option.actif ? Jetons.texte : choix.surVideo ? Jetons.crete : Jetons.fond
            }
            HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: choix.choisi(option.modelData.v) }
            Keys.onReturnPressed: choix.choisi(modelData.v)
            Keys.onEnterPressed: choix.choisi(modelData.v)
            Keys.onSpacePressed: choix.choisi(modelData.v)
        }
    }
}
