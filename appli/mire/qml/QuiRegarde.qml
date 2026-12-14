// « Qui regarde ? » : le choix du profil, au lancement (dès qu'il y a deux profils) et depuis le bas de la colonne.
// Chaque profil a ses reprises, ses « vus » et sa file (voir profils.py). Quitter un profil enfant pour un
// profil d'adulte demande le code parental, s'il y en a un.
// Elle attend dans « hote » la fenêtre principale (id « fenetre »), qui tient la liste des profils.
import QtQuick
import Mire

Rectangle {
    id: ecran
    required property var hote
    property bool ouvert: false
    property var enAttente: null      // profil choisi qui attend le code ; null : on choisit encore
    signal choisi(int identifiant)
    signal fermer()

    function demander(profil) {
        // D'un enfant vers un adulte seulement : un adulte ne tape pas son code pour rendre la main,
        // et deux enfants s'échangent la télécommande sans rien demander.
        if (hote.profilEnfant && !profil.enfant && bibliotheque.aUnCodeParental()) {
            enAttente = profil
            pave.vider()
            Qt.callLater(pave.prendreFocus)
        } else choisi(profil.id)
    }
    function prendreFocus() {
        if (!ouvert) return
        const rang = Math.max(0, hote.profils.findIndex(p => p.actif))
        const tuile = tuiles.itemAt(rang)
        if (tuile) tuile.forceActiveFocus()
    }
    onOuvertChanged: if (ouvert) { enAttente = null; Qt.callLater(prendreFocus) }

    visible: ouvert
    color: Jetons.fond
    Accessible.role: Accessible.Dialog
    Accessible.name: "Qui regarde ?"
    // Avale clics, survol et molette : ce qui est dessous ne doit pas réagir.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true; onWheel: wheel => wheel.accepted = true }

    Barres { anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; height: 0.55 * Jetons.u }

    // ---------- Le choix ----------
    Column {
        visible: ecran.enAttente === null
        anchors.centerIn: parent
        spacing: 2.4 * Jetons.u
        Titre { anchors.horizontalCenter: parent.horizontalCenter; text: "Qui regarde ?"; taille: 2.6 * Jetons.u }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 1.2 * Jetons.u
            Repeater {
                id: tuiles
                model: ecran.hote.profils
                Rectangle {
                    id: tuile
                    required property var modelData
                    required property int index
                    // Une encre de la mire par profil, dans l'ordre de création (le gris de l'accueil est laissé de côté).
                    readonly property var encre: Jetons.rayons[1 + index % (Jetons.rayons.length - 1)]
                    width: 9 * Jetons.u
                    height: 11.5 * Jetons.u
                    color: survol.hovered || activeFocus ? Jetons.surface2 : Jetons.surface
                    border.width: activeFocus ? 0.2 * Jetons.u : 1
                    border.color: activeFocus ? Jetons.crete : Jetons.trait
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.nom + (modelData.enfant ? ", profil enfant" : "") + (modelData.actif ? ", en cours" : "")
                    Accessible.onPressAction: ecran.demander(modelData)
                    Rectangle {
                        id: pastille
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 1.3 * Jetons.u }
                        width: 5.4 * Jetons.u; height: width
                        color: tuile.encre.encre
                        Titre { anchors.centerIn: parent; text: tuile.modelData.nom.charAt(0).toUpperCase(); color: tuile.encre.surEncre; taille: 2.6 * Jetons.u; Accessible.ignored: true }
                    }
                    Texte {
                        anchors { top: pastille.bottom; topMargin: 0.9 * Jetons.u; left: parent.left; right: parent.right; margins: 0.5 * Jetons.u }
                        horizontalAlignment: Text.AlignHCenter
                        text: tuile.modelData.nom; graisse: tuile.modelData.actif ? 700 : 500
                        Accessible.ignored: true
                    }
                    Texte {
                        anchors { bottom: parent.bottom; bottomMargin: 0.7 * Jetons.u; horizontalCenter: parent.horizontalCenter }
                        visible: text !== ""
                        color: Jetons.texte2; taille: 0.8 * Jetons.u
                        text: tuile.modelData.actif ? "En cours" : tuile.modelData.enfant ? "Enfant" : ""
                        Accessible.ignored: true
                    }
                    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: ecran.demander(tuile.modelData) }
                    Keys.onReturnPressed: ecran.demander(modelData)
                    Keys.onEnterPressed: ecran.demander(modelData)
                    Keys.onLeftPressed: if (index > 0) tuiles.itemAt(index - 1).forceActiveFocus()
                    Keys.onRightPressed: if (index < tuiles.count - 1) tuiles.itemAt(index + 1).forceActiveFocus()
                    // Haut et bas sont pris : le focus ne doit pas glisser vers l'interface restée dessous.
                    Keys.onUpPressed: {}
                    Keys.onDownPressed: {}
                }
            }
        }
        Texte {
            anchors.horizontalCenter: parent.horizontalCenter
            color: Jetons.texte2
            text: Jetons.canape ? "OK : choisir · Retour : rester sur le profil en cours" : "Entrée : choisir · Échap : rester sur le profil en cours"
        }
    }

    // ---------- Le code, pour quitter un profil enfant ----------
    PaveCode {
        id: pave
        visible: ecran.enAttente !== null
        anchors.centerIn: parent
        invite: ecran.enAttente ? "Code parental, pour passer à " + ecran.enAttente.nom : ""
        onComplet: code => {
            if (bibliotheque.codeParentalJuste(code)) ecran.choisi(ecran.enAttente.id)
            else refuser("Ce n'est pas le bon code.")
        }
        onAbandon: { ecran.enAttente = null; Qt.callLater(ecran.prendreFocus) }
    }
}
