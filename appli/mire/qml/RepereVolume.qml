// Repère du volume, en haut à droite de l'image : il paraît quand on règle le son sans ouvrir la barre (molette,
// Ctrl+Haut et Ctrl+Bas), puis s'efface. « Son coupé » reste tant que le son est coupé : sinon, on croirait à une panne.
import QtQuick

Rectangle {
    id: repere
    readonly property alias enCours: minuterie.running
    readonly property int dureeMs: 1500
    function montrer() { minuterie.restart() }

    width: ligne.width + 2 * Jetons.u
    height: 2.8 * Jetons.u
    color: "#dd0c0c0c"
    Accessible.role: Accessible.StaticText
    Accessible.name: lecteur.muet ? qsTr("Son coupé") : Jetons.phrase(qsTr("Volume : %1"), lecteur.volume)
    Timer { id: minuterie; interval: repere.dureeMs }

    Row {
        id: ligne
        anchors.centerIn: parent
        spacing: 0.9 * Jetons.u
        Picto { anchors.verticalCenter: parent.verticalCenter; nom: lecteur.muet ? "muet" : "son"; width: 1.5 * Jetons.u; couleur: Jetons.crete }
        Rectangle {
            visible: !lecteur.muet
            anchors.verticalCenter: parent.verticalCenter
            width: 11 * Jetons.u; height: 0.28 * Jetons.u; color: Jetons.trait
            Rectangle { height: parent.height; width: parent.width * lecteur.volume / 100; color: Jetons.crete }
        }
        Texte {
            anchors.verticalCenter: parent.verticalCenter
            Accessible.ignored: true
            width: (lecteur.muet ? 5.5 : 2) * Jetons.u      // largeurs fixes : « 5 » et « 100 » tiennent la même place
            graisse: 600; color: Jetons.crete; font.features: ({ "tnum": 1 })
            text: lecteur.muet ? qsTr("Son coupé") : lecteur.volume
        }
    }
}
