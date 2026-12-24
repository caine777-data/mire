// Bandeau du bas après « Marquer comme vu » ou « Remettre à voir » : ce qui vient d'être fait, et de quoi l'annuler.
// À la télécommande, le focus n'y va pas : il quitterait la page pour six secondes. Un second appui sur le même
// bouton annule (voir basculerVu dans Principal.qml).
import QtQuick

Rectangle {
    id: bandeau
    property string phrase: ""
    readonly property int delaiMs: 6000

    height: 3.6 * Jetons.u
    color: Jetons.crete
    Accessible.role: Accessible.AlertMessage
    Accessible.name: phrase
    Connections {
        target: bibliotheque
        function onMarquageChanged() {
            bandeau.phrase = bibliotheque.marquageDit()
            if (bandeau.phrase !== "") delai.restart()
            else delai.stop()
        }
    }
    Timer { id: delai; interval: bandeau.delaiMs; onTriggered: bibliotheque.oublierMarquage() }
    MouseArea { anchors.fill: parent }

    Texte {
        anchors { left: parent.left; leftMargin: 1.4 * Jetons.u; right: annuler.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
        Accessible.ignored: true
        color: Jetons.fond; graisse: 600; text: bandeau.phrase
    }
    Bouton {
        id: annuler
        anchors { right: parent.right; rightMargin: 0.6 * Jetons.u; verticalCenter: parent.verticalCenter }
        clair: true
        texte: qsTr("Annuler")
        onClique: bibliotheque.annulerMarquage()
    }
}
