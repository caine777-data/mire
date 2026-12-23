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
    signal retenue(var proposition)      // { identifiant, titre, annee, resume }
    signal aucune()

    function ouvrir(titre) {
        champ.text = titre
        demander()
        champ.forceActiveFocus()
    }
    function demander() {
        attente = true
        propositions = []
        message = ""
        fiches.proposer(cible, champ.text)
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
            id: champ
            width: Math.min(20 * Jetons.u, panneau.width)
            height: 2.9 * Jetons.u
            placeholderText: panneau.estSerie ? "Le titre de la série" : "Le titre du film"
            font.family: Jetons.policeTexte
            font.pixelSize: Jetons.u
            color: Jetons.texte
            leftPadding: 0.9 * Jetons.u
            background: Rectangle { color: Jetons.fond; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.traitChamp }
            onAccepted: panneau.demander()
        }
        Bouton { texte: "Chercher"; onClique: panneau.demander() }
        Bouton { texte: "Aucune fiche"; onClique: panneau.aucune() }
    }
    Texte { visible: text !== ""; width: parent.width; color: Jetons.texte2; text: panneau.attente ? "Recherche en cours." : panneau.message }
    Repeater {
        model: panneau.propositions
        delegate: Proposition { onChoisie: panneau.retenue(modelData) }
    }
}
