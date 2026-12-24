// Lien de retour : « ‹ Films ». La seule forme du retour dans les pages (audit designer 0.65, C2) : discret, en haut à gauche,
// au-dessus du titre. Ce n'est pas un bouton : Échap et Retour arrière restent les vrais chemins.
import QtQuick

Texte {
    id: lien
    property string vers            // où l'on revient, tel qu'on l'écrit : « Films », « Réglages »
    property string dit: Jetons.phrase(qsTr("Retour : %1"), vers)     // pour un lecteur d'écran
    signal clique()

    text: "\u2039 " + vers
    taille: 0.87 * Jetons.u
    color: activeFocus || survol.hovered ? Jetons.crete : Jetons.texte2
    font.underline: activeFocus
    activeFocusOnTab: true
    Accessible.role: Accessible.Link
    Accessible.name: dit
    Accessible.onPressAction: clique()
    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: lien.clique() }      // saisie : voir Bouton.qml
    Keys.onReturnPressed: clique()
    Keys.onEnterPressed: clique()
}
