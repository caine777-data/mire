// « Nouvelle playlist » : le nom est demandé tout de suite, avec une proposition déjà sélectionnée. À la télécommande,
// OK suffit ; au clavier, la première lettre la remplace. Demandé depuis le menu d'une carte ou en y déposant un titre.
import QtQuick
import QtQuick.Controls.Basic
import Mire

Rectangle {
    id: demande
    required property var hote
    property bool ouverte: false
    property string chemin: ""      // le titre à ranger dans la nouvelle playlist
    property string refus: ""

    function demander(titre) {
        chemin = titre
        refus = ""
        champ.text = proposition()
        ouverte = true
        champ.forceActiveFocus()
        champ.selectAll()
    }
    function proposition() {
        const jour = new Date().toLocaleDateString(Qt.locale("fr_FR"), "d MMMM")
        let nom = Jetons.phrase(qsTr("Soirée du %1"), jour)
        for (let rang = 2; bibliotheque.refusDuNom(0, nom) !== ""; rang++) nom = Jetons.phrase(qsTr("Soirée du %1 (%2)"), jour, rang)
        return nom
    }
    function creer() {
        refus = bibliotheque.refusDuNom(0, champ.text)
        if (refus !== "") { champ.forceActiveFocus(); return }
        bibliotheque.ajouterAPlaylist(bibliotheque.creerPlaylist(champ.text), chemin)
        fermer()
    }
    function fermer() { ouverte = false; Qt.callLater(hote.rendreFocusALaPage) }

    visible: ouverte
    color: "#b30c0c0c"
    Accessible.role: Accessible.Dialog
    Accessible.name: qsTr("Nouvelle playlist")
    MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: demande.fermer(); onWheel: molette => molette.accepted = true }
    Keys.onPressed: event => {
        if (event.key !== Qt.Key_Escape && event.key !== Qt.Key_Backspace && event.key !== Qt.Key_Back) return
        event.accepted = true
        demande.fermer()
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(30 * Jetons.u, parent.width - 4 * Jetons.u)
        height: contenu.height + 3 * Jetons.u
        color: Jetons.surface
        border.width: 1
        border.color: Jetons.traitChamp
        MouseArea { anchors.fill: parent }
        Column {
            id: contenu
            x: 1.5 * Jetons.u; y: 1.5 * Jetons.u
            width: parent.width - 3 * Jetons.u
            spacing: 0.8 * Jetons.u
            Titre { text: qsTr("Nouvelle playlist"); taille: 1.3 * Jetons.u }
            Texte { width: parent.width; color: Jetons.texte2; text: demande.ouverte ? Jetons.phrase(qsTr("Avec « %1 »"), bibliotheque.infos(demande.chemin).titre) : "" }
            TextField {
                id: champ
                width: parent.width; height: 2.9 * Jetons.u
                Accessible.name: qsTr("Nom de la playlist")
                font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                color: Jetons.texte; leftPadding: 0.9 * Jetons.u
                background: Rectangle { color: Jetons.surface; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.traitChamp }
                onAccepted: demande.creer()
                Keys.onDownPressed: boutonCreer.forceActiveFocus()
                // Retour arrière efface une lettre ; sur un champ déjà vide, il ne referme pas la demande par surprise.
                Keys.onPressed: event => { if (event.key === Qt.Key_Backspace && text === "") event.accepted = true }
            }
            Texte { visible: demande.refus !== ""; width: parent.width; color: Jetons.crete; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: demande.refus }
            Row {
                spacing: 0.6 * Jetons.u
                Keys.onUpPressed: champ.forceActiveFocus()
                Bouton {
                    id: boutonCreer
                    texte: qsTr("Créer"); principal: true; encre: Jetons.rayon("playlists").encre; surEncre: Jetons.rayon("playlists").surEncre
                    onClique: demande.creer()
                    Keys.onRightPressed: boutonAnnuler.forceActiveFocus()
                }
                Bouton { id: boutonAnnuler; texte: qsTr("Annuler"); onClique: demande.fermer(); Keys.onLeftPressed: boutonCreer.forceActiveFocus() }
            }
        }
    }
}
