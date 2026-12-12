// Banc d'essai : grille de jaquettes qui défile toute seule.
// Les propriétés banc, nbJaquettes et dossierJaquettes viennent de banc.py.

import QtQuick
import QtQuick.Window

Window {
    id: fenetre
    visible: true
    visibility: Window.Maximized
    color: "#101014"
    title: "Banc d'essai QML"

    readonly property int largeurCible: 220
    readonly property int dureePasseMs: 8000

    GridView {
        id: grille
        anchors.fill: parent
        anchors.margins: 24
        cellWidth: Math.floor(width / Math.max(2, Math.floor(width / fenetre.largeurCible)))
        cellHeight: Math.round(cellWidth * 1.5) + 44
        model: nbJaquettes
        // Deux rangées préparées hors écran, comme le ferait la vraie appli.
        cacheBuffer: cellHeight * 2
        // Recyclage : les cartes sorties de l'écran resservent au lieu
        // d'être détruites puis recréées à chaque rangée.
        reuseItems: recyclageActif

        delegate: Item {
            width: grille.cellWidth
            height: grille.cellHeight

            Rectangle {
                id: carte
                anchors.fill: parent
                anchors.margins: 10
                radius: 10
                color: "#1c1c24"
                scale: survol.hovered ? 1.06 : 1.0
                Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }

                Image {
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 6 }
                    height: width * 1.5
                    source: dossierJaquettes + "/jaquette_" + index + ".jpg"
                    // Chargement hors du fil d'interface : le défilement
                    // ne doit jamais attendre le décodage d'une image.
                    asynchronous: true
                    sourceSize.width: grille.cellWidth
                    fillMode: Image.PreserveAspectCrop
                }

                Text {
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 8 }
                    text: "Titre du film " + (index + 1)
                    color: "#e8e8f0"
                    font.pixelSize: 14
                    elide: Text.ElideRight
                }

                HoverHandler { id: survol }
            }
        }
    }

    // Témoin toujours en mouvement : oblige Qt à dessiner chaque image.
    // Sans lui, une scène presque immobile n'est pas redessinée et la
    // mesure prendrait ces pauses normales pour des accrocs.
    Rectangle {
        width: 12; height: 12; color: "#40ffffff"
        anchors { right: parent.right; bottom: parent.bottom; margins: 6 }
        RotationAnimation on rotation { from: 0; to: 360; duration: 1000; loops: Animation.Infinite }
    }

    // Seconde mesure, prise par Qt lui-même sans passer par Python :
    // sert à vérifier que les accrocs relevés ne viennent pas de l'outil de mesure.
    property var intervallesQml: []
    FrameAnimation {
        running: true
        onTriggered: fenetre.intervallesQml.push(frameTime * 1000)
    }

    // Scénario : aller (images jamais vues), retour (images en partie en cache).
    SequentialAnimation {
        running: true
        PauseAnimation { duration: 1500 }
        ScriptAction { script: { fenetre.intervallesQml = []; banc.debuterPasse("aller") } }
        NumberAnimation {
            target: grille; property: "contentY"
            to: defilementActif ? grille.contentHeight - grille.height : 0
            duration: fenetre.dureePasseMs; easing.type: Easing.InOutQuad
        }
        ScriptAction { script: { banc.recevoirIntervallesQml(fenetre.intervallesQml); banc.terminerPasse() } }
        PauseAnimation { duration: 500 }
        ScriptAction { script: { fenetre.intervallesQml = []; banc.debuterPasse("retour") } }
        NumberAnimation {
            target: grille; property: "contentY"
            to: 0
            duration: fenetre.dureePasseMs; easing.type: Easing.InOutQuad
        }
        ScriptAction { script: { banc.recevoirIntervallesQml(fenetre.intervallesQml); banc.terminerPasse() } }
        ScriptAction { script: banc.terminer() }
    }
}
