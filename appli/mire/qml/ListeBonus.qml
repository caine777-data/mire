// Les bonus d'un film ou d'une série, au bas de sa page : coulisses, scènes coupées, bande-annonce (voir bonus.py et rangement.py).
import QtQuick

Column {
    id: liste
    property var bonus: []               // ce que rend bibliotheque.bonusDe : [{ chemin, titre, duree }]
    signal lire(string chemin)
    signal menu(string chemin, var element)
    visible: bonus.length > 0
    spacing: 0.8 * Jetons.u
    Titre { text: qsTr("Bonus"); taille: 1.1 * Jetons.u }
    Flow {
        width: parent.width
        spacing: 0.9 * Jetons.u
        Repeater {
            model: liste.bonus
            Rectangle {
                id: unBonus
                required property var modelData
                function menu() { liste.menu(modelData.chemin, unBonus) }      // touche Menu : de quoi corriger un bonus mal rangé
                width: (Jetons.canape ? 13 : 14.5) * Jetons.u
                height: 3.4 * Jetons.u
                activeFocusOnTab: true
                color: survolBonus.hovered ? Jetons.surface2 : Jetons.surface
                border.width: activeFocus ? 0.2 * Jetons.u : 1
                border.color: activeFocus ? Jetons.crete : Jetons.trait
                Accessible.role: Accessible.Button
                Accessible.name: Jetons.phrase(qsTr("Bonus : %1"), modelData.titre) + (modelData.duree > 0 ? ", " + Jetons.dureeDite(modelData.duree) : "")
                Accessible.onPressAction: liste.lire(modelData.chemin)
                Keys.onReturnPressed: liste.lire(modelData.chemin)
                Keys.onEnterPressed: liste.lire(modelData.chemin)
                Texte { Accessible.ignored: true; x: 0.9 * Jetons.u; y: 0.4 * Jetons.u; width: parent.width - 1.8 * Jetons.u; graisse: 600; text: unBonus.modelData.titre }
                Texte { Accessible.ignored: true; x: 0.9 * Jetons.u; y: 1.8 * Jetons.u; width: parent.width - 1.8 * Jetons.u; visible: unBonus.modelData.duree > 0
                    color: Jetons.texte2; taille: 0.87 * Jetons.u; text: Jetons.dureeDite(unBonus.modelData.duree) }
                HoverHandler { id: survolBonus; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: liste.lire(unBonus.modelData.chemin); onLongPressed: unBonus.menu() }
                TapHandler { acceptedButtons: Qt.RightButton; onTapped: unBonus.menu() }
            }
        }
    }
}
