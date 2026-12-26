// Le nom d'une touche, dans la fiche des raccourcis et dans la visite guidée. Un texte ordinaire, sauf « ← → » : ces deux
// signes manquent aux polices de Mire. Une police de secours les dessinait plus maigres que « ↑ ↓ », ou en carrés vides sur
// un poste qui n'en a pas. On couche donc la flèche du haut, qui y est.
import QtQuick

Texte {
    id: nom
    property string mots
    readonly property bool deCote: mots.includes("←")
    text: deCote ? "" : mots
    graisse: 600
    // Sans texte, la ligne garde sa hauteur.
    height: deCote ? fleches.height : implicitHeight
    Accessible.name: mots
    component Fleche: Texte { text: "↑"; graisse: nom.graisse; taille: nom.taille; color: nom.color; Accessible.ignored: true }
    Row {
        id: fleches
        visible: nom.deCote
        spacing: 0.5 * Jetons.u
        Fleche { rotation: -90 }
        Fleche { rotation: 90 }
    }
}
