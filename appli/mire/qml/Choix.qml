// Choix entre quelques valeurs, toutes visibles : un geste suffit, sans liste à dérouler.
// La valeur choisie est cernée d'un filet blanc de crête, partout : la remplir du gris de l'accueil détournait une
// encre de rayon et la faisait passer pour un bouton plein. Le blanc plein est réservé au focus.
import QtQuick

Flow {
    id: choix
    property var options: []          // [{ v: valeur, t: "Libellé" }]
    property var valeur
    property bool surVideo: false
    property bool etale: false        // les options se partagent toute la largeur (des onglets)
    signal choisi(var v)
    // La place que prennent les options sur une seule ligne, quelle que soit la largeur accordée au choix.
    readonly property real largeurNaturelle: {
        let total = -spacing
        for (let i = 0; i < lesOptions.count; i++) total += (lesOptions.itemAt(i)?.width ?? 0) + spacing
        return total
    }
    spacing: -1                       // les filets voisins se recouvrent : un seul trait entre deux options

    Repeater {
        id: lesOptions
        model: choix.options
        Rectangle {
            id: option
            required property var modelData
            readonly property bool actif: modelData.v === choix.valeur
            // Pour les lecteurs d'écran : un choix parmi plusieurs, coché ou non.
            Accessible.role: Accessible.RadioButton
            Accessible.name: modelData.t
            Accessible.checkable: true
            Accessible.checked: actif
            Accessible.onPressAction: choix.choisi(modelData.v)
            // Étalées : parts égales, en comptant le filet que deux voisines mettent en commun.
            width: choix.etale ? (choix.width - choix.spacing * (choix.options.length - 1)) / choix.options.length
                               : libelle.implicitWidth + 1.6 * Jetons.u
            height: 2.6 * Jetons.u
            z: actif || activeFocus ? 1 : 0
            activeFocusOnTab: true
            color: activeFocus ? Jetons.crete : actif || survol.hovered ? Jetons.surface2 : "transparent"
            border.width: 1
            border.color: activeFocus || actif ? Jetons.crete : Jetons.trait
            Texte {
                id: libelle
                Accessible.ignored: true
                anchors.centerIn: parent
                text: option.modelData.t
                graisse: option.actif ? 700 : 500
                color: option.activeFocus ? Jetons.fond : option.actif ? Jetons.crete : Jetons.texte
            }
            HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
            TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: choix.choisi(option.modelData.v) }      // saisie : voir Bouton.qml
            Keys.onReturnPressed: choix.choisi(modelData.v)
            Keys.onEnterPressed: choix.choisi(modelData.v)
            Keys.onSpacePressed: choix.choisi(modelData.v)
        }
    }
}
