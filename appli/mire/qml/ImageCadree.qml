// Image qui remplit un cadre couché. Une affiche, dressée, n'y laisse voir qu'une bande : centrée, elle coupait les fronts
// et perdait le titre. La bande visible se cale donc au tiers haut de l'affiche ; une image couchée garde tout le cadre.
// Le parent doit rogner (clip).
import QtQuick

Image {
    property real bande: parent.height          // hauteur réellement visible, si quelque chose couvre le bas du cadre
    readonly property real partHaute: 1 / 3     // hauteur de l'affiche sur laquelle la bande se centre
    readonly property bool dressee: implicitHeight > implicitWidth && implicitWidth > 0 && parent.width > parent.height
    width: parent.width
    height: dressee ? width * implicitHeight / implicitWidth : parent.height
    y: dressee ? -Math.max(0, Math.min(height - parent.height, height * partHaute - bande / 2)) : 0
    fillMode: Image.PreserveAspectCrop
    asynchronous: true
    visible: status === Image.Ready
}
