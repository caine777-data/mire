// Volet d'étiquetage : poser ou retirer des étiquettes libres sur une ou plusieurs vidéos (un clip, un moment entier).
// Les étiquettes déjà connues se cochent d'un appui ; le champ en crée une nouvelle. Tout est écrit aussitôt : pas de bouton « Valider ».
import QtQuick
import QtQuick.Controls

Popup {
    id: volet
    property var chemins: []            // les vidéos concernées
    property string titre: ""           // ce qu'elles sont, en clair (« 12 août 2024 · 6 vidéos »)
    property var etiquettes: []         // [{ nom, portee: "toutes" | "partie" | "aucune" }]
    readonly property real largeurVolet: 34 * Jetons.u
    readonly property int longueurMax: 40       // même borne que etiquettes.py

    function ouvrir(nouveauxChemins, nouveauTitre) {
        chemins = nouveauxChemins
        titre = nouveauTitre
        relire()
        open()
    }
    property string aReprendre: ""      // l'étiquette qu'on vient de cocher : la liste est refaite, le focus doit la retrouver
    function relire() {
        etiquettes = bibliotheque.etiquettesDe(chemins)
        if (aReprendre === "") return
        const rang = etiquettes.findIndex(e => e.nom === aReprendre)
        aReprendre = ""
        // Retirée de sa dernière vidéo, elle a disparu de la liste : on se replie sur la première, sinon sur le champ.
        Qt.callLater(() => (puces.itemAt(Math.max(0, rang)) || nouvelle).forceActiveFocus())
    }
    function ajouter() {
        if (nouvelle.text.trim() === "") return
        bibliotheque.etiqueter(chemins, nouvelle.text, true)
        nouvelle.text = ""
    }
    Connections { target: bibliotheque; enabled: volet.opened; function onEtiquettesChanged() { volet.relire() } }

    modal: true
    focus: true
    anchors.centerIn: Overlay.overlay
    width: Math.min(largeurVolet, Overlay.overlay ? Overlay.overlay.width - 4 * Jetons.u : largeurVolet)
    padding: 1.6 * Jetons.u
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    background: Rectangle { color: Jetons.surface; border.width: 1; border.color: Jetons.trait }
    Overlay.modal: Rectangle { color: Qt.rgba(0, 0, 0, 0.6) }
    // Souris et clavier : le champ d'abord, on vient le plus souvent pour écrire. Télécommande : les étiquettes à cocher.
    onOpened: (Jetons.canape && puces.count > 0 ? puces.itemAt(0) : nouvelle).forceActiveFocus()

    contentItem: Column {
        id: contenu
        spacing: 1.1 * Jetons.u
        // Mode canapé : les flèches vont d'un élément à son voisin, Retour ferme (dans le champ, il efface).
        Keys.onPressed: event => {
            if (Jetons.canape && event.key === Qt.Key_Backspace && !nouvelle.activeFocus) { volet.close(); event.accepted = true; return }
            fenetre.toucheSpatiale(event, contenu, null, null)
        }
        Column {
            width: parent.width
            spacing: 0.2 * Jetons.u
            Titre { text: qsTr("Étiquettes"); taille: 1.4 * Jetons.u }
            Texte { width: parent.width; color: Jetons.texte2; text: volet.titre }
        }
        Flow {
            width: parent.width
            spacing: 0.5 * Jetons.u
            visible: puces.count > 0
            Repeater {
                id: puces
                model: volet.etiquettes
                Bouton {
                    required property var modelData
                    readonly property bool surToutes: modelData.portee === "toutes"
                    // Cernée de blanc : toutes les vidéos la portent. « (une partie) » : certaines seulement ; un appui la pose alors sur toutes.
                    retenu: surToutes
                    texte: Jetons.phrase(modelData.portee === "partie" ? qsTr("%1  (une partie)") : "%1", modelData.nom)
                    onClique: { volet.aReprendre = modelData.nom; bibliotheque.etiqueter(volet.chemins, modelData.nom, !surToutes) }
                }
            }
        }
        Texte {
            width: parent.width; visible: puces.count === 0; color: Jetons.texte2; wrapMode: Text.WordWrap; elide: Text.ElideNone
            text: qsTr("Aucune étiquette pour l'instant. Écrivez un prénom, un lieu ou une occasion : vous retrouverez ces vidéos par ce mot.")
        }
        Row {
            width: parent.width
            spacing: 0.6 * Jetons.u
            TextField {
                id: nouvelle
                width: parent.width - boutonAjouter.width - parent.spacing
                height: 2.9 * Jetons.u
                placeholderText: qsTr("Nouvelle étiquette")
                maximumLength: volet.longueurMax
                font.family: Jetons.policeTexte
                font.pixelSize: Jetons.u
                color: Jetons.texte
                leftPadding: 0.8 * Jetons.u
                background: Rectangle { color: Jetons.fond; border.width: nouvelle.activeFocus ? 0.2 * Jetons.u : 1; border.color: nouvelle.activeFocus ? Jetons.crete : Jetons.traitChamp }
                onAccepted: volet.ajouter()
            }
            Bouton { id: boutonAjouter; texte: qsTr("Ajouter"); onClique: volet.ajouter() }
        }
        Bouton { anchors.right: parent.right; texte: qsTr("Fermer"); onClique: volet.close() }
    }
}
