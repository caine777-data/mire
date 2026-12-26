// Fiche des raccourcis : tout ce que le clavier et la télécommande savent faire, sur un seul écran (F1 ou « ? »).
// La liste « groupes » est la seule référence : le tour guidé pourra la reprendre plutôt que d'en tenir une seconde.
// Les raccourcis eux-mêmes sont déclarés dans Principal.qml ; une touche ajoutée là-bas s'ajoute aussi ici.
import QtQuick

Rectangle {
    id: fiche
    property bool ouverte: false
    required property var hote               // la fenêtre : activeFocusItem, rendreFocusALaPage()
    signal fermer()
    // Elle s'ouvre par-dessus tout (page, lecteur, Guide, autre panneau) : elle prend le clavier et avale les touches, au lieu
    // d'éteindre chacun d'eux. Celles qui la ferment et la font défiler sont des raccourcis, servis avant.
    property Item quitte: null
    onOuverteChanged: {
        if (ouverte) { quitte = hote.activeFocusItem; forceActiveFocus(); return }
        Qt.callLater(() => {
            if (!activeFocus) return
            if (quitte && quitte.visible) quitte.forceActiveFocus(); else hote.rendreFocusALaPage()
        })
    }
    Keys.onPressed: event => event.accepted = true

    readonly property var groupes: [
        { titre: qsTr("Lecture"), lignes: [
            [qsTr("Espace"), qsTr("Pause, reprise")],
            ["←  →", qsTr("Reculer, avancer (durées dans Réglages, Lecture)")],
            ["Tab", qsTr("Montrer la barre du lecteur, puis passer d'un bouton à l'autre")],
            [qsTr("Entrée"), qsTr("Passer le générique ; lancer tout de suite l'épisode annoncé")],
            [qsTr("Échap"), qsTr("Quitter le plein écran, puis arrêter la lecture")],
            [Jetons.toucheNative(qsTr("Ctrl + ↑  ↓")), qsTr("Volume ; la molette aussi, sur l'image")],
            [qsTr("Ctrl + M"), qsTr("Couper ou remettre le son")],
            [Qt.platform.os === "osx" ? "ctrl ⌘ F" : "F11", qsTr("Plein écran")]] },
        { titre: qsTr("Chaînes"), lignes: [
            ["↑  ↓", qsTr("Chaîne suivante, chaîne précédente")],
            [qsTr("Page préc.  Page suiv."), qsTr("Changer de chaîne, même depuis la bibliothèque")],
            ["0", qsTr("Le Guide : ce qui passe sur chaque chaîne, et la soirée")]] },
        { titre: qsTr("Bibliothèque"), lignes: [
            [Jetons.toucheNative(qsTr("Ctrl + F")), qsTr("Aller au champ de recherche")],
            [qsTr("Clic droit, touche Menu, appui long"), qsTr("Ce qu'on peut faire d'une carte")],
            [Jetons.toucheNative(qsTr("Ctrl + ↑  ↓")), qsTr("Déplacer l'entrée de la colonne qui a le focus")],
            [qsTr("Échap"), qsTr("Fermer la page d'un film ou d'une série")],
            ["F1  ?", qsTr("Ouvrir ou fermer cette fiche")]] },
        { titre: qsTr("Canapé, à la télécommande"), lignes: [
            [qsTr("Flèches"), qsTr("Se déplacer")],
            ["OK", qsTr("Ouvrir ; pendant la lecture : pause, ou le bouton choisi")],
            [qsTr("Retour"), qsTr("Remonter d'un cran ; pendant la lecture : la barre, puis arrêter")],
            [qsTr("Menu  M"), qsTr("Ce qu'on peut faire de la carte")],
            [qsTr("OK sur le volume"), qsTr("Haut et bas règlent le son, OK le coupe")]] }
    ]

    visible: ouverte
    color: Jetons.fond
    Accessible.role: Accessible.Dialog
    Accessible.name: qsTr("Raccourcis du clavier et de la télécommande")
    // Un clic n'importe où referme : la fiche se consulte, elle ne se manipule pas.
    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: fiche.fermer() }      // saisie : voir Bouton.qml
    // Avale la molette et le survol : ce qui est dessous ne doit pas réagir pendant qu'on lit.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.NoButton; hoverEnabled: true; onWheel: wheel => wheel.accepted = true }

    // Centrée quand elle tient ; sinon elle défile au lieu de sortir par le haut et par le bas.
    Flickable {
        id: defilement
        readonly property bool deborde: contentHeight > height
        anchors { fill: parent; topMargin: 1.4 * Jetons.u; bottomMargin: 1.4 * Jetons.u }
        contentHeight: toute.height
        // Inerte quand tout tient : la fiche redevient une image fixe.
        interactive: deborde
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        onVisibleChanged: contentY = 0
        // La zone qui défile garde l'appui pour elle : le clic qui referme se redit ici.
        TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: fiche.fermer() }
        function avancer(sens) { contentY = Math.max(0, Math.min(contentHeight - height, contentY + sens * 6 * Jetons.u)) }
        Column {
            id: toute
            x: Math.round((parent.width - width) / 2); y: Math.max(0, Math.round((defilement.height - height) / 2))      // au pixel, comme anchors.centerIn
            width: Math.min(defilement.width - 6 * Jetons.u, 70 * Jetons.u)
            spacing: 1.6 * Jetons.u
            Titre { text: qsTr("Raccourcis"); taille: 2.6 * Jetons.u }
            Grid {
                id: deuxColonnes
                width: parent.width
                columns: 2
                columnSpacing: 3 * Jetons.u
                rowSpacing: 2 * Jetons.u
                Repeater {
                    model: fiche.groupes
                    Column {
                        id: groupe
                        required property var modelData
                        width: (deuxColonnes.width - deuxColonnes.columnSpacing) / 2
                        spacing: 0.5 * Jetons.u
                        Titre { text: groupe.modelData.titre }
                        Rectangle { width: parent.width; height: 1; color: Jetons.trait }
                        Repeater {
                            model: groupe.modelData.lignes
                            Row {
                                id: ligne
                                required property var modelData
                                width: groupe.width
                                spacing: Jetons.u
                                NomDeTouche { width: 11 * Jetons.u; wrapMode: Text.WordWrap; mots: ligne.modelData[0] }
                                Texte { width: parent.width - 12 * Jetons.u; color: Jetons.texte2; wrapMode: Text.WordWrap; text: ligne.modelData[1]; Accessible.name: text }
                            }
                        }
                    }
                }
            }
            Texte { color: Jetons.texte2; text: qsTr("Échap, F1 ou un clic pour revenir.") }
        }
    }
    Shortcut { sequences: ["Down", "PgDown"]; enabled: fiche.ouverte && defilement.deborde; onActivated: defilement.avancer(1) }
    Shortcut { sequences: ["Up", "PgUp"]; enabled: fiche.ouverte && defilement.deborde; onActivated: defilement.avancer(-1) }
    FondusVerticaux { defilant: defilement }
}
