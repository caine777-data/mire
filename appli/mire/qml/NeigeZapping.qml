// La neige du zapping : en changeant de chaîne, l'image décroche, l'écran se couvre de neige,
// puis la nouvelle chaîne s'accroche en roulant, comme sur un poste à tube.
//
// Trois temps : « decroche » (la neige monte sur l'image qui part), « pleine » (neige seule, tenue
// jusqu'à ce que la nouvelle chaîne ait une image), « accroche » (la neige se retire, l'image roule
// jusqu'à sa place). La neige pleine couvre le noir du chargement : sa durée suit donc le fichier,
// avec un minimum pour être vue et un maximum pour ne jamais rester bloquée.
// Le composant ne joue pas de son et ne touche pas à la vidéo : il publie « active » et « roulis »,
// et Principal.qml en fait le souffle et le décalage de l'image.
import QtQuick
import "logique.js" as Logique

Item {
    id: neige

    // "" (au repos), "decroche", "pleine" ou "accroche".
    property string phase: ""
    readonly property bool active: phase !== ""
    // Décalage vertical à donner à la vidéo, en points : l'image qui roule avant de se caler.
    property real roulis: 0
    // La nouvelle chaîne a une image : la neige pleine peut se retirer dès sa tenue minimale passée.
    property bool imageArrivee: false

    readonly property int dureeDecroche: 150
    readonly property int tenueMinimale: 200
    readonly property int dureeAccroche: 150
    // Fichier lent (disque réseau endormi) ou muet : la neige se retire quand même.
    readonly property int tenueMaximale: 2500
    readonly property real opaciteDecroche: 0.55
    readonly property real opaciteAccroche: 0.45
    // Part de la hauteur dont l'image est décalée au début de l'accroche.
    readonly property real partRoulis: 0.12
    // Un point de la texture couvre ce nombre de points d'écran : une neige fine ne se voit pas d'un canapé.
    readonly property int grosseur: 3
    readonly property int coteTexture: 256
    readonly property int periodeGrain: 40

    anchors.fill: parent
    opacity: 0
    visible: opacity > 0
    clip: true

    // Lancée à chaque changement de chaîne. En zappant vite, la neige déjà là reste pleine :
    // elle ne redescend pas pour remonter aussitôt.
    function partir() {
        imageArrivee = false
        garde.restart()
        const suite = Logique.neigeAuDepart(phase)      // règle essayée par essais/test_logique_qml.py
        if (suite === "tenir") { tenue.restart(); return }
        if (suite === "rien") return
        retrait.stop()
        roulis = 0
        phase = "decroche"
        montee.restart()
    }
    function arriver() {
        imageArrivee = true
        if (Logique.neigeAccrocheALArrivee(phase, tenue.running)) accrocher()
    }
    // Arrêt net : la lecture s'arrête ou le titre ne s'ouvre pas, il n'y a plus d'image à attendre.
    function couper() {
        montee.stop(); retrait.stop(); tenue.stop(); garde.stop()
        opacity = 0
        roulis = 0
        phase = ""
    }
    function accrocher() {
        if (phase !== "pleine") return
        garde.stop()
        phase = "accroche"
        retrait.restart()
    }

    SequentialAnimation {
        id: montee
        NumberAnimation { target: neige; property: "opacity"; to: neige.opaciteDecroche; duration: neige.dureeDecroche }
        ScriptAction { script: { neige.opacity = 1; neige.phase = "pleine"; tenue.restart() } }
    }
    Timer { id: tenue; interval: neige.tenueMinimale; onTriggered: if (neige.imageArrivee) neige.accrocher() }
    Timer { id: garde; interval: neige.tenueMaximale; onTriggered: { tenue.stop(); neige.accrocher() } }
    SequentialAnimation {
        id: retrait
        ParallelAnimation {
            NumberAnimation { target: neige; property: "opacity"; from: neige.opaciteAccroche; to: 0; duration: neige.dureeAccroche }
            NumberAnimation { target: neige; property: "roulis"; from: -neige.partRoulis * neige.height; to: 0; duration: neige.dureeAccroche; easing.type: Easing.OutCubic }
        }
        ScriptAction { script: neige.phase = "" }
    }

    // Le grain : une petite texture répétée et grossie, déplacée au hasard plusieurs fois par seconde.
    // Le déplacement suffit à la faire grouiller, sans redessiner un seul point.
    Image {
        id: grain
        source: "../icone/neige.png"
        fillMode: Image.Tile
        smooth: false
        width: neige.width / neige.grosseur + neige.coteTexture
        height: neige.height / neige.grosseur + neige.coteTexture
        scale: neige.grosseur
        transformOrigin: Item.TopLeft
    }
    Timer {
        interval: neige.periodeGrain; repeat: true; running: neige.visible
        onTriggered: {
            grain.x = -Math.floor(Math.random() * neige.coteTexture) * neige.grosseur
            grain.y = -Math.floor(Math.random() * neige.coteTexture) * neige.grosseur
        }
    }
}
