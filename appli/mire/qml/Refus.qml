// Un refus ou une alerte, dit sans couleur : un filet blanc de crête, puis le message en gras.
// Les encres de la mire nomment les rayons ; elles ne servent jamais de feu rouge ou vert.
import QtQuick

Item {
    id: refus
    property string text
    property real taille: 0.9 * Jetons.u
    visible: text !== ""
    implicitWidth: filet.width + message.anchors.leftMargin + message.implicitWidth
    implicitHeight: message.implicitHeight
    height: visible ? implicitHeight : 0
    Accessible.role: Accessible.AlertMessage
    Accessible.name: text

    Rectangle { id: filet; width: 0.2 * Jetons.u; height: parent.height; color: Jetons.crete }
    Texte {
        id: message
        anchors { left: filet.right; leftMargin: 0.5 * Jetons.u; right: parent.right }
        text: refus.text; taille: refus.taille; graisse: 700; color: Jetons.texte
        wrapMode: Text.WordWrap; elide: Text.ElideNone
        Accessible.ignored: true
    }
}
