// Bouton du volume (lecteur et « En écoute ») : un haut-parleur qui déplie une réglette verticale au-dessus de lui.
// À la souris, on tire la réglette ou on fait tourner la molette ; le haut-parleur barré, en bas, coupe le son.
// À la télécommande : haut et bas règlent, OK coupe ou remet le son, Retour referme.
import QtQuick

BoutonPicto {
    id: volume
    property bool ouvert: false
    readonly property int pas: 5
    readonly property string etat: lecteur.muet ? qsTr("Son coupé") : Jetons.phrase(qsTr("Volume : %1"), lecteur.volume)
    signal touche()     // le volume vient de changer : le lecteur garde sa barre à l'écran

    picto: lecteur.muet ? "muet" : "son"
    texte: etat
    sansBulle: ouvert
    onClique: ouvert ? refermer() : ouvrir()
    onVisibleChanged: if (!visible) ouvert = false

    function ouvrir() { ouvert = true; prise.forceActiveFocus() }
    function refermer() {
        const avaitLeFocus = prise.activeFocus
        ouvert = false
        if (avaitLeFocus) volume.forceActiveFocus()
    }
    function changer(points) { lecteur.changerVolume(points); touche() }
    function couper() { lecteur.basculerMuet(); touche() }

    Rectangle {
        id: reglette
        visible: volume.ouvert
        z: 20
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.top; bottomMargin: 0.4 * Jetons.u }
        width: 4.2 * Jetons.u
        height: contenu.height + 1.8 * Jetons.u
        color: Jetons.surface
        border.width: prise.activeFocus ? Math.max(1, 0.12 * Jetons.u) : 1
        border.color: Jetons.crete
        // Les clics et la molette sur le panneau n'atteignent pas l'image dessous.
        MouseArea { anchors.fill: parent; onWheel: molette => { molette.accepted = true; volume.changer(molette.angleDelta.y > 0 ? volume.pas : -volume.pas) } }

        Item {
            id: prise
            anchors.fill: parent
            Accessible.role: Accessible.Slider
            Accessible.name: volume.etat
            // Quitter la réglette d'un clic ailleurs la referme.
            onActiveFocusChanged: if (!activeFocus) volume.ouvert = false
            // Les raccourcis de la fenêtre passent avant les touches d'un élément, sauf s'il les réclame : sans cela,
            // haut et bas zapperaient et Retour arrêterait le film.
            readonly property var touches: [Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space,
                                            Qt.Key_Escape, Qt.Key_Backspace, Qt.Key_Back]
            Keys.onShortcutOverride: event => event.accepted = touches.includes(event.key) && event.modifiers === Qt.NoModifier
            Keys.onPressed: event => {
                if (!touches.includes(event.key)) return
                event.accepted = true
                if (event.key === Qt.Key_Up) volume.changer(volume.pas)
                else if (event.key === Qt.Key_Down) volume.changer(-volume.pas)
                else if (event.key === Qt.Key_Left || event.key === Qt.Key_Right) return     // sans effet, comme dans les autres panneaux
                else if (event.key === Qt.Key_Escape || event.key === Qt.Key_Backspace || event.key === Qt.Key_Back) volume.refermer()
                else if (!event.isAutoRepeat) volume.couper()
            }
        }
        Column {
            id: contenu
            anchors.centerIn: parent
            spacing: 0.6 * Jetons.u
            Texte { anchors.horizontalCenter: parent.horizontalCenter; Accessible.ignored: true; graisse: 600; color: Jetons.crete; font.features: ({ "tnum": 1 }); text: lecteur.volume }
            Item {
                id: course
                anchors.horizontalCenter: parent.horizontalCenter
                width: 2.4 * Jetons.u; height: 8 * Jetons.u
                opacity: lecteur.muet ? 0.45 : 1
                Rectangle { anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; bottom: parent.bottom } width: 0.28 * Jetons.u; color: Jetons.trait }
                Rectangle { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom } width: 0.28 * Jetons.u; height: parent.height * lecteur.volume / 100; color: Jetons.crete }
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: 1.1 * Jetons.u; height: 0.6 * Jetons.u; color: Jetons.crete
                    y: (course.height - height) * (1 - lecteur.volume / 100) }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    preventStealing: true
                    function poser(y) { lecteur.reglerVolume(Math.round(100 * (1 - Math.max(0, Math.min(1, y / height))))); volume.touche() }
                    // Toucher la réglette remet le son, comme monter le volume.
                    onPressed: souris => { if (lecteur.muet) lecteur.basculerMuet(); poser(souris.y) }
                    onPositionChanged: souris => poser(souris.y)
                    onWheel: molette => { molette.accepted = true; volume.changer(molette.angleDelta.y > 0 ? volume.pas : -volume.pas) }
                }
            }
            Picto {
                anchors.horizontalCenter: parent.horizontalCenter
                nom: "muet"; width: 1.5 * Jetons.u
                couleur: lecteur.muet ? Jetons.crete : Jetons.texte2
                MouseArea { anchors { fill: parent; margins: -0.5 * Jetons.u } cursorShape: Qt.PointingHandCursor; onClicked: volume.couper() }
            }
        }
    }
}
