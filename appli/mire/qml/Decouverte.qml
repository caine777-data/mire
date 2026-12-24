// Message « Découvrir Mire » : propose la visite guidée, une seule fois, à qui avait déjà Mire avant une mise à jour.
// Une première installation la propose déjà à la fin du tour de départ (MireReglage.qml). Même place et même forme que
// l'annonce d'une nouvelle version. En Canapé, il tient la télécommande : sinon aucune flèche ne l'atteindrait.
import QtQuick

Rectangle {
    id: message
    required property var hote          // la fenêtre principale : elle porte les règles de focus
    property bool permis: false         // l'accueil est à l'écran et rien ne le couvre
    property bool ouvert: false
    readonly property bool enMain: Jetons.canape && visible
    signal visiter()
    signal refuser()

    function reprendreFocus() { if (!plusTard.activeFocus) voir.forceActiveFocus() }
    function touche(event, voisins) {
        if (event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace) { refuser(); event.accepted = true }
        else hote.toucheVoisins(event, voisins)
    }

    visible: ouvert && permis
    // En différé : ce qui vient de rendre l'accueil à l'écran (fin d'un film, voile fermé) donne d'abord le focus à la page.
    onEnMainChanged: if (enMain) Qt.callLater(hote.rendreFocusALaPage)
    width: contenu.width + 2.4 * Jetons.u
    height: contenu.height + 2 * Jetons.u
    color: Jetons.surface
    border.width: 1
    border.color: Jetons.crete
    // Un clic sur le message n'atteint pas la carte qu'il couvre.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true; onWheel: molette => { molette.accepted = true } }

    Column {
        id: contenu
        anchors.centerIn: parent
        spacing: 0.7 * Jetons.u
        Texte { graisse: 600; text: qsTr("Découvrir Mire en 7 étapes") }
        Texte {
            width: 25 * Jetons.u; color: Jetons.texte2; wrapMode: Text.WordWrap; elide: Text.ElideNone
            text: qsTr("Ranger, corriger un titre, lire, regarder les chaînes, piloter depuis le téléphone. La visite reste ensuite dans Réglages, À propos.")
        }
        Row {
            spacing: 0.6 * Jetons.u
            Bouton { id: voir; texte: qsTr("Voir la visite"); principal: true; onClique: message.visiter(); Keys.onPressed: event => message.touche(event, { droite: plusTard }) }
            Bouton { id: plusTard; texte: qsTr("Plus tard"); onClique: message.refuser(); Keys.onPressed: event => message.touche(event, { gauche: voir }) }
        }
    }
}
