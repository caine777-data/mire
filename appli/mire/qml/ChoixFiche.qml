// Panneau « Ce n'est pas la bonne série » : corriger le titre, choisir parmi les propositions de TMDB, ou renoncer.
// Il ne fait que demander à « fiches » (proposer, retenir, refuser) ; la cible est « serie:Nom » ou le chemin d'un film.
// Sert à l'en-tête d'une série. La page d'un film (FicheTitre) a encore son propre panneau, écrit avant celui-ci.
import QtQuick
import QtQuick.Controls

Column {
    id: panneau
    property string cible: ""            // ce que « fiches » attend : « serie:Nom », ou le chemin d'un film
    property bool estSerie: true
    property bool aUneFiche: false       // sans fiche, il n'y a rien à retirer : la sortie « Aucune fiche » se tait
    property bool attente: false
    property var propositions: []
    property string message: ""
    readonly property string nom: estSerie ? "cette série" : "ce film"
    signal ferme()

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
    topPadding: 0.6 * Jetons.u

    Connections {
        target: fiches
        function onPropositions(chemin, liste, message) {
            // La réponse d'une autre page (film, « Sans fiche ») passe par le même signal : on ne garde que la nôtre.
            if (chemin !== panneau.cible || !panneau.visible) return
            panneau.attente = false
            panneau.propositions = liste
            panneau.message = message
        }
    }

    Titre { text: panneau.estSerie ? "Quelle série est-ce ?" : "Quel film est-ce ?" }
    Row {
        spacing: 0.6 * Jetons.u
        TextField {
            id: champ
            width: Math.min(24 * Jetons.u, panneau.width - boutonChercher.width - parent.spacing)
            height: 2.9 * Jetons.u
            placeholderText: panneau.estSerie ? "Le titre de la série" : "Le titre du film"
            font.family: Jetons.policeTexte
            font.pixelSize: Jetons.u
            color: Jetons.texte
            leftPadding: 0.9 * Jetons.u
            background: Rectangle { color: Jetons.surface; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.trait }
            onAccepted: panneau.demander()
        }
        Bouton { id: boutonChercher; texte: "Chercher"; onClique: panneau.demander() }
    }
    // Au-dessus de la liste : sous huit résultats, ces deux sorties seraient hors de l'écran.
    Row {
        spacing: 0.6 * Jetons.u
        Bouton {
            visible: panneau.aUneFiche
            texte: "Aucune fiche pour " + panneau.nom
            onClique: { panneau.ferme(); fiches.refuser(panneau.cible) }
        }
        Bouton { texte: "Annuler"; onClique: panneau.ferme() }
    }
    Texte { visible: text !== ""; width: parent.width; color: Jetons.texte2; text: panneau.attente ? "Recherche en cours." : panneau.message }
    Repeater {
        model: panneau.propositions
        delegate: Proposition {
            onChoisie: {
                panneau.ferme()
                fiches.retenir(panneau.cible, modelData.identifiant)
            }
        }
    }
}
