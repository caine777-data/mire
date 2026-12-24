// Fin des programmes : la mire ronde, le temps de se raviser, puis l'écran éteint ; sortie de Principal.qml.
// Les deux écrans se posent sur « couche » (la scène) à leurs propres hauteurs (mire 9, écran éteint 20) : la racine
// n'est qu'un porteur, sans taille. Elle attend dans « hote » la fenêtre principale (id « fenetre »).
import QtQuick
import QtQuick.Controls.Basic
import Mire

Item {
    id: fin
    required property var hote
    required property Item couche

    MireRonde {
        id: mireDeFin
        parent: fin.couche
        z: 9
        anchors.fill: parent
        visible: hote.finAffichee
        titre: qsTr("Fin des programmes")
        eclat: 0.35         // l'heure du coucher : des barres pleines éclaireraient la pièce
        property int reste: hote.delaiExtinctionS
        phrase: qsTr("L'écran s'éteint dans %n seconde(s). Bonne nuit.", "", reste)
        onVisibleChanged: if (visible) { reste = hote.delaiExtinctionS; boutonRester.forceActiveFocus() }
        Timer {
            interval: 1000; repeat: true; running: mireDeFin.visible
            onTriggered: { mireDeFin.reste--; if (mireDeFin.reste <= 0) hote.eteindre() }
        }
        function toucheRetour(event) { return event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace }
        // La mire couvre la page : un clic à côté du cartouche ne doit pas atteindre ce qui est dessous.
        MouseArea { parent: mireDeFin; anchors.fill: parent; z: -1; acceptedButtons: Qt.AllButtons }
        // Un fond plein sous le dessin atténué : sans lui la page se verrait au travers.
        Rectangle { parent: mireDeFin; anchors.fill: parent; z: -2; color: Jetons.fond }
        Bouton {
            id: boutonRester
            texte: qsTr("Rester encore"); principal: true
            onClique: hote.resterEncore()
            Keys.onPressed: event => { if (mireDeFin.toucheRetour(event)) { hote.resterEncore(); event.accepted = true }
                                       else hote.toucheVoisins(event, { droite: boutonEteindre }) }
        }
        Bouton {
            id: boutonEteindre
            texte: qsTr("Éteindre maintenant")
            onClique: hote.eteindre()
            Keys.onPressed: event => { if (mireDeFin.toucheRetour(event)) { hote.resterEncore(); event.accepted = true }
                                       else hote.toucheVoisins(event, { gauche: boutonRester }) }
        }
    }
    // Éteint : du noir, sans pointeur. Une touche ou un clic rallume sur l'accueil.
    Rectangle {
        id: ecranEteint
        parent: fin.couche
        z: 20
        anchors.fill: parent
        visible: hote.eteint
        color: "black"
        onVisibleChanged: if (visible) forceActiveFocus()
        Accessible.role: Accessible.Pane
        Accessible.name: qsTr("Fin des programmes. L'écran est éteint. Une touche pour rallumer.")
        Keys.onPressed: event => { hote.rallumer(); event.accepted = true }
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; cursorShape: Qt.BlankCursor; onPressed: hote.rallumer() }
        Texte {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 2 * Jetons.u }
            // À peine lisible, exprès : il ne doit pas éclairer la pièce.
            color: Jetons.trait
            text: qsTr("Une touche pour rallumer")
        }
    }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: hote.finAffichee && !hote.aideOuverte; onActivated: hote.resterEncore() }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: hote.eteint; onActivated: hote.rallumer() }
}
