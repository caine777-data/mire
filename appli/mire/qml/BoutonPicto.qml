// Bouton carré du lecteur : un pictogramme, et son libellé dans une bulle au survol et au focus.
// « texte » reste le nom du libellé, comme dans Bouton.qml : la télécommande reconnaît ainsi les boutons de la barre
// (voir boutonsDe, dans Principal.qml), et le lecteur d'écran le lit.
import QtQuick

Rectangle {
    id: bouton
    property string picto
    property string texte
    property string nombre: ""           // écrit au centre du pictogramme : les secondes d'un saut
    property string mot: ""              // un mot court, à côté du chevron : « CH »
    property real motDecale: 0           // sa place, en part du bouton : au-dessus du centre s'il est négatif
    property bool principal: false       // lecture et pause : le seul aplat blanc de la barre
    // Comme dans Bouton.qml : l'aplat cède quand le focus est sur un autre bouton, ici du même parent ou de « groupe ».
    property Item groupe: null
    readonly property Item focusCourant: Window.activeFocusItem
    readonly property bool cede: principal && focusCourant !== null && focusCourant !== bouton && typeof focusCourant.clique === "function"
                                 && (focusCourant.parent === parent || dansLeGroupe(focusCourant))
    readonly property bool plein: principal && !cede
    function dansLeGroupe(element) {
        for (let e = element.parent; e; e = e.parent) if (e === groupe) return true
        return false
    }
    property bool actif: false           // réglage en service (soirée, volet ouvert) : filet blanc, sans aplat
    property real cote: 2.9 * Jetons.u
    property string calage: "centre"     // où la bulle se cale sur le bouton : « gauche », « centre » ou « droite »
    property bool bulleDessous: false    // pour un bouton du haut de l'écran
    property bool sansBulle: false
    property real ecartBulle: 0.7 * Jetons.u   // entre le bouton et sa bulle ; la barre l'agrandit pour dégager le fil et les temps
    signal clique()
    Accessible.role: Accessible.Button
    Accessible.name: texte
    Accessible.onPressAction: clique()

    width: cote; height: cote
    activeFocusOnTab: true
    color: plein ? Jetons.crete : actif || survol.hovered ? Jetons.surface2 : "#b30c0c0c"
    border.width: plein ? 0 : 1
    border.color: actif || cede ? Jetons.crete : Jetons.trait

    Picto {
        id: dessin
        anchors.centerIn: parent
        nom: bouton.picto
        plein: bouton.principal
        width: (bouton.principal ? 0.45 : 0.52) * bouton.cote
        couleur: bouton.plein ? Jetons.fond : bouton.actif || bouton.cede ? Jetons.crete : Jetons.texte
    }
    Texte {
        visible: bouton.mot !== ""
        anchors.centerIn: parent
        anchors.verticalCenterOffset: bouton.motDecale * bouton.cote
        Accessible.ignored: true
        text: bouton.mot; taille: 0.27 * bouton.cote; graisse: 700; color: dessin.couleur
    }
    Texte {
        visible: bouton.nombre !== ""
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 0.03 * bouton.cote
        Accessible.ignored: true
        text: bouton.nombre
        taille: 0.2 * bouton.cote
        graisse: 700
        color: dessin.couleur
    }
    // Contour de focus, comme les autres boutons.
    Rectangle {
        anchors.fill: parent
        anchors.margins: -0.3 * Jetons.u
        color: "transparent"
        border.width: 0.2 * Jetons.u
        border.color: Jetons.crete
        visible: bouton.activeFocus
    }
    Rectangle {
        visible: bouton.texte !== "" && !bouton.sansBulle && (survol.hovered || bouton.activeFocus)
        z: 10
        x: bouton.calage === "gauche" ? 0 : bouton.calage === "droite" ? bouton.width - width : (bouton.width - width) / 2
        y: bouton.bulleDessous ? bouton.height + bouton.ecartBulle : -height - bouton.ecartBulle
        width: bulle.implicitWidth + 1.2 * Jetons.u
        height: bulle.implicitHeight + 0.7 * Jetons.u
        color: Jetons.surface
        border.width: 1
        border.color: Jetons.trait
        Texte { id: bulle; anchors.centerIn: parent; Accessible.ignored: true; text: bouton.texte; taille: (Jetons.canape ? 1 : 0.87) * Jetons.u }
    }
    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: bouton.clique() }      // saisie : voir Bouton.qml
    Keys.onReturnPressed: bouton.clique()
    Keys.onEnterPressed: bouton.clique()
    Keys.onSpacePressed: bouton.clique()
}
