// Une proposition de TMDB : titre, année, début du résumé. Sert à la page d'un titre et à la page « Sans fiche ».
import QtQuick

Rectangle {
    id: ligne
    required property var modelData      // { identifiant, titre, annee, resume } (voir Fiches.proposer)
    signal choisie()
    width: parent.width
    height: 3.8 * Jetons.u
    activeFocusOnTab: true
    color: survol.hovered || activeFocus ? Jetons.surface2 : Jetons.surface
    border.width: activeFocus ? 0.2 * Jetons.u : 1
    border.color: activeFocus ? Jetons.crete : Jetons.trait
    Column {
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 0.9 * Jetons.u }
        Texte { width: parent.width; graisse: 600; text: ligne.modelData.titre + (ligne.modelData.annee ? " (" + ligne.modelData.annee + ")" : "") }
        Texte { width: parent.width; color: Jetons.texte2; taille: 0.85 * Jetons.u; text: ligne.modelData.resume || qsTr("Sans résumé.") }
    }
    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: ligne.choisie() }      // saisie : voir Bouton.qml
    Keys.onReturnPressed: ligne.choisie()
    Keys.onEnterPressed: ligne.choisie()
}
