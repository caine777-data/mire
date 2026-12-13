// Curseur horizontal : un libellé, une piste au filet, un repère carré.
// La valeur n'est transmise qu'au relâchement (ou à chaque appui de flèche), pour ne pas
// réécrire les réglages à chaque pixel parcouru.
import QtQuick

Item {
    id: curseur
    property string titre
    property real valeur: 0
    property real mini: -100
    property real maxi: 100
    property real pas: 5
    signal regle(real nouvelle)
    // Pour les lecteurs d'écran : un curseur, avec son libellé et sa valeur.
    Accessible.role: Accessible.Slider
    Accessible.name: titre
    Accessible.description: String(enCours)

    // Pendant le glissement, le repère suit la main ; la valeur réelle ne change qu'à la fin.
    property real enCours: valeur
    onValeurChanged: if (!zone.pressed) enCours = valeur
    readonly property real part: (enCours - mini) / (maxi - mini)
    function borner(v) { return Math.round(Math.max(mini, Math.min(maxi, v)) / pas) * pas }

    width: parent ? parent.width : 0
    height: 2.2 * Jetons.u
    activeFocusOnTab: true
    Keys.onLeftPressed: regle(borner(valeur - pas))
    Keys.onRightPressed: regle(borner(valeur + pas))

    Texte { id: libelle; width: 6.2 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; text: curseur.titre; taille: 0.9 * Jetons.u }
    Item {
        id: piste
        anchors { left: libelle.right; right: nombre.left; rightMargin: 0.6 * Jetons.u; verticalCenter: parent.verticalCenter }
        height: parent.height
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 1; color: Jetons.texte2 }
        // Repère du zéro quand le curseur va dans les deux sens.
        Rectangle { visible: curseur.mini < 0; x: parent.width * (-curseur.mini / (curseur.maxi - curseur.mini)); anchors.verticalCenter: parent.verticalCenter; width: 1; height: 0.6 * Jetons.u; color: Jetons.texte2 }
        Rectangle {
            x: curseur.part * (parent.width - width)
            anchors.verticalCenter: parent.verticalCenter
            width: 0.8 * Jetons.u; height: 1.2 * Jetons.u
            color: curseur.activeFocus || zone.pressed ? Jetons.crete : Jetons.texte
        }
        MouseArea {
            id: zone
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            function suivre(x) { curseur.enCours = curseur.borner(curseur.mini + Math.max(0, Math.min(1, x / width)) * (curseur.maxi - curseur.mini)) }
            onPressed: mouse => suivre(mouse.x)
            onPositionChanged: mouse => suivre(mouse.x)
            onReleased: curseur.regle(curseur.enCours)
        }
    }
    Texte { id: nombre; width: 2.6 * Jetons.u; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
        horizontalAlignment: Text.AlignRight; taille: 0.85 * Jetons.u; color: Jetons.texte2; font.features: ({ "tnum": 1 })
        text: (curseur.enCours > 0 && curseur.mini < 0 ? "+" : "") + Math.round(curseur.enCours) }
}
