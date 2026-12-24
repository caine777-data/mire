// Bouton à angles vifs. « principal » le remplit de l'encre fournie ; « clair » l'adapte à la barre blanche.
import QtQuick

Rectangle {
    id: bouton
    property string texte
    // Pour les lecteurs d'écran (Narrateur, VoiceOver, Orca) : un bouton, avec son libellé.
    Accessible.role: Accessible.Button
    Accessible.name: texte
    Accessible.onPressAction: clique()
    property bool principal: false
    property bool retenu: false     // option choisie ou réglage en service : filet blanc de crête, comme dans Choix.qml
    // Deux aplats côte à côte, on ne sait plus lequel OK déclenche : quand le focus est sur un bouton voisin, le principal
    // se réduit à un filet. Un champ de texte voisin ne compte pas : Entrée y valide justement ce bouton.
    readonly property Item focusCourant: Window.activeFocusItem
    readonly property bool cede: principal && focusCourant !== null && focusCourant !== bouton && focusCourant.parent === parent
                                 && typeof focusCourant.clique === "function"
    readonly property bool plein: principal && !cede
    property bool clair: false
    property color encre: Jetons.crete
    property color surEncre: Jetons.fond
    property real largeurMax: 0     // au-delà, le libellé est coupé par des points de suspension ; 0 : pas de limite
    property bool surDeuxLignes: false      // avec « largeurMax » : un libellé trop long passe à la ligne au lieu d'être coupé
    readonly property bool passeALaLigne: surDeuxLignes && largeurMax > 0 && largeurLibelle + 2 * Jetons.u > largeurMax
    signal clique()

    // La largeur naturelle du libellé est mesurée à part : la lire sur le texte lui-même, dont la largeur
    // dépend de celle du bouton, faisait tourner la liaison en rond dès qu'une limite était posée.
    TextMetrics { id: mesure; font: libelle.font; text: bouton.texte }
    readonly property real largeurLibelle: Math.ceil(mesure.advanceWidth)
    implicitWidth: largeurMax > 0 ? Math.min(largeurLibelle + 2 * Jetons.u, largeurMax) : largeurLibelle + 2 * Jetons.u
    implicitHeight: (passeALaLigne ? 4.2 : 2.9) * Jetons.u
    activeFocusOnTab: true
    color: plein ? encre : retenu || survol.hovered ? (clair ? "#22000000" : Jetons.surface2) : "transparent"
    border.width: plein ? 0 : 1
    border.color: cede || retenu ? (clair ? Jetons.fond : Jetons.crete) : clair ? "#55000000" : Jetons.trait

    Texte {
        id: libelle
        // Le bouton porte déjà ce libellé : lu une seule fois.
        Accessible.ignored: true
        anchors.centerIn: parent
        width: Math.min(bouton.largeurLibelle, bouton.width - 2 * Jetons.u)
        text: bouton.texte
        wrapMode: bouton.passeALaLigne ? Text.WordWrap : Text.NoWrap
        maximumLineCount: bouton.passeALaLigne ? 2 : 1
        graisse: bouton.retenu ? 700 : 600
        color: bouton.plein ? bouton.surEncre : bouton.clair ? Jetons.fond : bouton.cede || bouton.retenu ? Jetons.crete : Jetons.texte
    }
    // Contour de focus : blanc de crête, ou noir sur la barre blanche.
    Rectangle {
        anchors.fill: parent
        anchors.margins: -0.3 * Jetons.u
        color: "transparent"
        border.width: 0.2 * Jetons.u
        border.color: bouton.clair ? Jetons.fond : Jetons.crete
        visible: bouton.activeFocus
    }
    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    // WithinBounds : l'appui est pris pour ce bouton seul. Sans cela, un TapHandler posé dessous (une tuile sous un panneau)
    // le reçoit aussi, même à travers une MouseArea : fermer le panneau des radios ouvrirait le Guide. À poser sur tout ce qui
    // peut se trouver dans un voile, un panneau ou un menu (contrôlé par essais/test_clics_traversants.py).
    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: bouton.clique() }
    Keys.onReturnPressed: bouton.clique()
    Keys.onEnterPressed: bouton.clique()
    Keys.onSpacePressed: bouton.clique()
}
