// Fiche des raccourcis : tout ce que le clavier et la télécommande savent faire, sur un seul écran (F1 ou « ? »).
// La liste « groupes » est la seule référence : le tour guidé pourra la reprendre plutôt que d'en tenir une seconde.
// Les raccourcis eux-mêmes sont déclarés dans Principal.qml ; une touche ajoutée là-bas s'ajoute aussi ici.
import QtQuick

Rectangle {
    id: fiche
    property bool ouverte: false
    signal fermer()

    readonly property var groupes: [
        { titre: "Lecture", lignes: [
            ["Espace", "Pause, reprise"],
            ["←  →", "Reculer, avancer (durées dans Réglages, Lecture)"],
            ["Entrée", "Passer le générique ; lancer tout de suite l'épisode annoncé"],
            ["Échap", "Quitter le plein écran, puis arrêter la lecture"],
            ["Ctrl + ↑  ↓", "Volume ; la molette aussi, sur l'image"],
            ["Ctrl + M", "Couper ou remettre le son"],
            ["F11", "Plein écran"]] },
        { titre: "Chaînes", lignes: [
            ["↑  ↓", "Chaîne suivante, chaîne précédente"],
            ["Page préc.  Page suiv.", "Changer de chaîne, même depuis la bibliothèque"],
            ["0", "Le Guide : ce qui passe sur chaque chaîne, et la soirée"]] },
        { titre: "Bibliothèque", lignes: [
            ["Clic droit, appui long", "Ce qu'on peut faire d'une carte"],
            ["Ctrl + ↑  ↓", "Déplacer l'entrée de la colonne qui a le focus"],
            ["Échap", "Fermer la page d'un film ou d'une série"],
            ["F1  ?", "Ouvrir ou fermer cette fiche"]] },
        { titre: "Canapé, à la télécommande", lignes: [
            ["Flèches", "Se déplacer"],
            ["OK", "Ouvrir ; pendant la lecture : pause, ou le bouton choisi"],
            ["Retour", "Remonter d'un cran ; pendant la lecture : la barre, puis arrêter"],
            ["Menu  M", "Ce qu'on peut faire de la carte"],
            ["OK sur le volume", "Haut et bas règlent le son, OK le coupe"]] }
    ]

    visible: ouverte
    color: Jetons.fond
    Accessible.role: Accessible.Dialog
    Accessible.name: "Raccourcis du clavier et de la télécommande"
    // Un clic n'importe où referme : la fiche se consulte, elle ne se manipule pas.
    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: fiche.fermer() }      // saisie : voir Bouton.qml
    // Avale la molette et le survol : ce qui est dessous ne doit pas réagir pendant qu'on lit.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.NoButton; hoverEnabled: true; onWheel: wheel => wheel.accepted = true }

    Column {
        anchors.centerIn: parent
        width: Math.min(parent.width - 6 * Jetons.u, 70 * Jetons.u)
        spacing: 1.6 * Jetons.u
        Titre { text: "Raccourcis"; taille: 2.6 * Jetons.u }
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
                            Texte { width: 11 * Jetons.u; graisse: 600; text: ligne.modelData[0]; Accessible.name: text }
                            Texte { width: parent.width - 12 * Jetons.u; color: Jetons.texte2; wrapMode: Text.WordWrap; text: ligne.modelData[1]; Accessible.name: text }
                        }
                    }
                }
            }
        }
        Texte { color: Jetons.texte2; text: "Échap, F1 ou un clic pour revenir." }
    }
}
