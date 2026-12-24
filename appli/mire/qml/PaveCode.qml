// Pavé de saisie du code parental : quatre chiffres, à la souris, au clavier ou à la télécommande.
// Le pavé ne sait pas si le code est bon : il annonce « complet » et celui qui l'emploie décide,
// puis appelle « refuser » pour vider la saisie et le dire.
import QtQuick
import Mire

Column {
    id: pave
    property string invite: qsTr("Code parental")
    property string saisi: ""
    property string refus: ""
    readonly property int longueur: 4      // même valeur que profils.CHIFFRES_DU_CODE
    signal complet(string code)
    signal abandon()

    function vider() { saisi = ""; refus = "" }
    function refuser(message) { saisi = ""; refus = message; if (!application.mouvementReduit) secousse.restart() }
    function ajouter(chiffre) {
        if (saisi.length >= longueur) return
        refus = ""
        saisi += chiffre
        if (saisi.length === longueur) complet(saisi)
    }
    function prendreFocus() { touches.itemAt(4).forceActiveFocus() }      // le 5, au centre : tout est à une flèche

    spacing: 0.9 * Jetons.u
    Accessible.role: Accessible.Grouping
    Accessible.name: invite
    // Les chiffres tapés au clavier valent ceux du pavé ; Retour arrière efface le dernier.
    Keys.onPressed: event => {
        if (event.key >= Qt.Key_0 && event.key <= Qt.Key_9) { ajouter(String(event.key - Qt.Key_0)); event.accepted = true }
        else if (event.key === Qt.Key_Backspace && saisi.length > 0) { saisi = saisi.slice(0, -1); event.accepted = true }
    }

    Texte { text: pave.invite }
    // Quatre cases : pleines à mesure qu'on tape. Le code lui-même n'est jamais montré.
    Row {
        id: cases
        spacing: 0.6 * Jetons.u
        // Un code refusé : les cases tremblent une fois, comme une tête qui dit non. Rien en mouvement réduit.
        transform: Translate { id: decalage }
        SequentialAnimation {
            id: secousse
            readonly property real ampleur: 0.3 * Jetons.u
            NumberAnimation { target: decalage; property: "x"; to: -secousse.ampleur; duration: 50 }
            NumberAnimation { target: decalage; property: "x"; to: secousse.ampleur; duration: 90 }
            NumberAnimation { target: decalage; property: "x"; to: 0; duration: 50 }
        }
        Repeater {
            model: pave.longueur
            Rectangle {
                required property int index
                width: 1.4 * Jetons.u; height: width
                color: index < pave.saisi.length ? Jetons.crete : "transparent"
                border.width: 1
                border.color: Jetons.texte2
            }
        }
    }
    Refus { text: pave.refus; taille: Jetons.u }
    Grid {
        id: grille
        columns: 3
        spacing: 0.4 * Jetons.u
        Repeater {
            id: touches
            model: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "annuler", "0", "effacer"]
            Bouton {
                id: touche
                required property string modelData
                required property int index
                width: 6.8 * Jetons.u
                texte: modelData === "annuler" ? qsTr("Annuler") : modelData === "effacer" ? qsTr("Effacer") : modelData
                onClique: {
                    if (modelData === "annuler") pave.abandon()
                    else if (modelData === "effacer") pave.saisi = pave.saisi.slice(0, -1)
                    else pave.ajouter(modelData)
                }
                // Flèches : on se déplace dans la grille de trois colonnes, sans en sortir.
                Keys.onLeftPressed: if (index % 3 > 0) touches.itemAt(index - 1).forceActiveFocus()
                Keys.onRightPressed: if (index % 3 < 2) touches.itemAt(index + 1).forceActiveFocus()
                Keys.onUpPressed: if (index >= 3) touches.itemAt(index - 3).forceActiveFocus()
                Keys.onDownPressed: if (index + 3 < touches.count) touches.itemAt(index + 3).forceActiveFocus()
            }
        }
    }
}
