// Banc d'essai vidéo : mpv en fond, interface animée par-dessus.
// Les propriétés banc, cheminVideo et dossierJaquettes viennent de banc_video.py.

import QtQuick
import QtQuick.Window
import Banc

Window {
    id: fenetre
    visible: true
    visibility: Window.Maximized
    color: "black"
    title: "Banc d'essai vidéo QML"

    readonly property int dureeMesureMs: 15000
    property var intervalles: []
    property bool mesureActive: false

    LecteurMpv {
        id: video
        objectName: "lecteur"
        anchors.fill: parent
        Component.onCompleted: lire(cheminVideo)
    }

    // Bandeau « à suivre » qui défile en continu sur la vidéo.
    ListView {
        id: bandeau
        anchors { left: parent.left; right: parent.right; bottom: barre.top; bottomMargin: 16 }
        height: 240
        orientation: ListView.Horizontal
        spacing: 12
        model: 60
        opacity: 0.92
        delegate: Image {
            width: 150; height: 225
            source: dossierJaquettes + "/jaquette_" + index + ".jpg"
            asynchronous: true
            sourceSize.width: 150
        }
        NumberAnimation on contentX {
            from: 0; to: 60 * 162 - fenetre.width
            duration: fenetre.dureeMesureMs; loops: Animation.Infinite
        }
    }

    // Barre de commandes qui monte et descend, comme au survol de la souris.
    Rectangle {
        id: barre
        anchors { left: parent.left; right: parent.right }
        height: 90
        y: fenetre.height - height
        color: "#c0101014"
        SequentialAnimation on y {
            loops: Animation.Infinite
            PauseAnimation { duration: 1200 }
            NumberAnimation { to: fenetre.height; duration: 300; easing.type: Easing.InCubic }
            PauseAnimation { duration: 600 }
            NumberAnimation { to: fenetre.height - 90; duration: 300; easing.type: Easing.OutCubic }
        }
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 24 }
            height: 6; radius: 3; color: "#40ffffff"
            Rectangle {
                height: parent.height; radius: 3; color: "#e8e8f0"
                NumberAnimation on width { from: 0; to: fenetre.width - 48; duration: fenetre.dureeMesureMs }
            }
        }
        Text {
            anchors { left: parent.left; bottom: parent.bottom; margins: 24 }
            text: "Lecture : essai 4K à 60 images par seconde"
            color: "#e8e8f0"; font.pixelSize: 18
        }
    }

    FrameAnimation {
        running: true
        onTriggered: if (fenetre.mesureActive) fenetre.intervalles.push(frameTime * 1000)
    }

    // Deux secondes de mise en route, puis mesure, capture à mi-course, bilan.
    SequentialAnimation {
        running: true
        PauseAnimation { duration: 2000 }
        ScriptAction { script: fenetre.mesureActive = true }
        PauseAnimation { duration: fenetre.dureeMesureMs / 2 }
        // Capture réduite, rendue en différé : rien n'attend le fil de rendu.
        ScriptAction {
            script: fenetre.contentItem.grabToImage(
                function (resultat) { resultat.saveToFile(cheminCapture) },
                Qt.size(largeurCapture, Math.round(largeurCapture * fenetre.height / fenetre.width)))
        }
        PauseAnimation { duration: fenetre.dureeMesureMs / 2 }
        ScriptAction { script: banc.terminer(fenetre.intervalles) }
    }
}
