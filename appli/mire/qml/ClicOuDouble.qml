// Zone de souris où un clic et un double-clic font deux choses différentes (pause, plein écran).
// Qt annonce le premier clic d'un double-clic comme un clic ordinaire : le film se mettait en pause avant de passer en
// plein écran. Le clic attend donc un court instant, le temps de voir si un second arrive.
import QtQuick

MouseArea {
    id: zone
    // Attendre tout le délai du double-clic (500 ms sous Windows) ferait traîner la pause. On agit au bout de ce temps,
    // et un second clic plus tardif défait l'action (clicAnnule) : un double-clic lent ne laisse pas le film en pause.
    readonly property int attenteMs: 250
    property real agiLe: 0              // instant du dernier clic simple ; 0 : rien à défaire
    signal clicSimple()
    signal clicAnnule()
    signal clicDouble()

    onClicked: attente.restart()
    onDoubleClicked: {
        if (attente.running) attente.stop()
        // Au-delà du délai, ce clic simple n'est pas la première moitié de ce double-clic : on n'y touche pas.
        else if (Date.now() - agiLe <= Qt.styleHints.mouseDoubleClickInterval) clicAnnule()
        agiLe = 0
        clicDouble()
    }
    Timer { id: attente; interval: zone.attenteMs; onTriggered: { zone.agiLe = Date.now(); zone.clicSimple() } }
}
