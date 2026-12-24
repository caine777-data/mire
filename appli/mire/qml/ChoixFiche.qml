// Chercher la fiche en ligne d'un film ou d'une série : corriger le titre, choisir parmi les propositions de TMDB, ou renoncer.
// Il cherche (fiches.proposer) et dit ce qui a été choisi ; c'est le panneau « Corriger » qui l'applique, à « Valider ».
import QtQuick
import QtQuick.Controls

Column {
    id: panneau
    property string cible: ""            // ce que « fiches » attend : « serie:Nom », ou le chemin d'un film
    readonly property bool estSerie: cible.startsWith("serie:")
    property bool attente: false
    property var propositions: []
    property string message: ""
    property string titreDepart: ""
    readonly property bool entamee: saisie.text !== titreDepart
    signal retenue(var proposition)      // { identifiant, titre, annee, resume }
    signal aucune()

    function ouvrir(titre) {
        titreDepart = titre
        saisie.text = titre
        demander()
        saisie.forceActiveFocus()
    }
    function demander() {
        attente = true
        propositions = []
        message = ""
        fiches.proposer(cible, saisie.text)
    }

    spacing: 0.6 * Jetons.u

    Connections {
        target: fiches
        function onPropositions(chemin, liste, message) {
            // La réponse d'une autre page (« Sans fiche ») passe par le même signal : on ne garde que la nôtre.
            if (chemin !== panneau.cible || !panneau.visible) return
            panneau.attente = false
            panneau.propositions = liste
            panneau.message = message
        }
    }

    Flow {
        width: parent.width
        spacing: 0.6 * Jetons.u
        TextField {
            id: saisie
            width: Math.min(20 * Jetons.u, panneau.width)
            height: 2.9 * Jetons.u
            placeholderText: panneau.estSerie ? qsTr("Le titre de la série") : qsTr("Le titre du film")
            font.family: Jetons.policeTexte
            font.pixelSize: Jetons.u
            color: Jetons.texte
            leftPadding: 0.9 * Jetons.u
            rightPadding: croix.visible ? croix.width : leftPadding
            Accessible.name: placeholderText
            CroixEffacer { id: croix; champ: saisie; nomAccessible: qsTr("Effacer le titre") }
            background: Rectangle { color: Jetons.fond; border.width: saisie.activeFocus ? 0.2 * Jetons.u : 1; border.color: saisie.activeFocus ? Jetons.crete : Jetons.traitChamp }
            onAccepted: panneau.demander()
        }
        Bouton { texte: qsTr("Chercher"); onClique: panneau.demander() }
        Bouton { texte: qsTr("Aucune fiche"); onClique: panneau.aucune() }
    }
    Texte { visible: text !== ""; width: parent.width; color: Jetons.texte2; text: panneau.attente ? qsTr("Recherche en cours.") : panneau.message }
    Repeater {
        model: panneau.propositions
        delegate: Proposition { onChoisie: panneau.retenue(modelData) }
    }
}
