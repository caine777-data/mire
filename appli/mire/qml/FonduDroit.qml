// Fondu au bord droit d'une liste horizontale : il dit qu'il reste des cartes, au lieu de trancher la dernière.
import QtQuick

Rectangle {
    required property ListView liste
    // Enfant déclaré d'une ListView, il serait rangé dans son contenu et défilerait avec les cartes :
    // on le rattache à la liste elle-même pour qu'il reste collé au bord visible.
    parent: liste
    z: 3
    visible: liste.contentWidth > liste.width && !liste.atXEnd
    anchors { right: parent.right; top: parent.top; bottom: parent.bottom }
    width: 3 * Jetons.u
    gradient: Gradient {
        orientation: Gradient.Horizontal
        GradientStop { position: 0; color: "transparent" }
        GradientStop { position: 1; color: Jetons.fond }
    }
}
