// Croix au bout d'un champ de saisie : vide le champ d'un clic et y laisse le curseur. N'existe que s'il y a un texte.
// Pour la souris : au clavier, le champ se vide déjà (tout sélectionner, Suppr.), la croix n'allonge donc pas le parcours de Tab.
import QtQuick

MouseArea {
    id: croix
    required property Item champ
    property string nomAccessible: qsTr("Effacer")
    signal efface()
    visible: champ.text !== ""
    anchors { right: champ.right; top: champ.top; bottom: champ.bottom }
    width: height                       // toute la hauteur du champ : le trait seul serait trop petit à viser
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    Accessible.role: Accessible.Button
    Accessible.name: nomAccessible
    Accessible.onPressAction: vider()
    onClicked: vider()
    function vider() { champ.clear(); champ.forceActiveFocus(); efface() }
    Picto { anchors.centerIn: parent; width: 1.3 * Jetons.u; nom: "retirer"; couleur: croix.containsMouse ? Jetons.crete : Jetons.texte2 }
}
