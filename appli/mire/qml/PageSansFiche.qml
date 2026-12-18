// Page « Sans fiche » : les films et les séries que TMDB n'a pas reconnus, à corriger à la chaîne.
// Une seule ligne est ouverte à la fois : ses propositions sont déjà cherchées, un clic sur la bonne suffit,
// et la ligne suivante s'ouvre d'elle-même. Elle ne fait que demander à « fiches » (proposer, retenir, refuser).
import QtQuick
import QtQuick.Controls

Item {
    id: page
    property real marge: 0
    property string rayon: ""            // le rayon d'où l'on vient, pour le lien de retour
    signal fermer()

    property var lignes: []              // ce que rend bibliotheque.titresSansFiche, moins ce qui vient d'être traité
    property var traitees: ({})          // cibles réglées dans cette visite : la réponse de TMDB arrive après le clic
    property string ouverte: ""          // cible de la ligne dépliée
    property bool attente: false
    property var propositions: []
    property string message: ""

    function relire() {
        lignes = bibliotheque.titresSansFiche().filter(l => !traitees[l.cible])
        if (!lignes.some(l => l.cible === ouverte)) ouvrir(lignes.length > 0 ? lignes[0] : null)
    }
    // Déplie une ligne et lance sa recherche avec le titre lu dans le nom du fichier.
    function ouvrir(ligne) {
        ouverte = ligne ? ligne.cible : ""
        propositions = []
        message = ""
        attente = false
        if (ligne) demander(ligne.titre)
    }
    function demander(titre) {
        attente = true
        propositions = []
        message = ""
        fiches.proposer(ouverte, titre)
    }
    // La ligne est réglée (fiche choisie, ou déclarée sans fiche) : on passe à la suivante.
    function regler(cible) {
        const rang = lignes.findIndex(l => l.cible === cible)
        traitees[cible] = true
        lignes = lignes.filter(l => l.cible !== cible)
        ouvrir(lignes.length > 0 ? lignes[Math.min(rang, lignes.length - 1)] : null)
    }
    onVisibleChanged: if (visible) { traitees = ({}); ouverte = ""; relire() }
    Connections {
        target: fiches
        enabled: page.visible
        function onPropositions(cible, liste, message) {
            if (cible !== page.ouverte) return
            page.attente = false
            page.propositions = liste
            page.message = message
        }
    }

    Column {
        id: entete
        width: parent.width - page.marge
        spacing: 0.8 * Jetons.u
        LienRetour { vers: page.rayon; dit: "Retour au rayon " + page.rayon; onClique: page.fermer() }
        Titre { text: "Sans fiche"; taille: 2.6 * Jetons.u }
        Texte {
            width: Math.min(parent.width, 52 * Jetons.u)
            color: Jetons.texte2
            wrapMode: Text.WordWrap
            elide: Text.ElideNone
            text: page.lignes.length === 0 ? "Tous vos films et vos séries ont une fiche, ou vous avez dit qu'ils n'en ont pas."
                : (page.lignes.length > 1 ? page.lignes.length + " titres n'ont pas été reconnus." : "Un titre n'a pas été reconnu.")
                  + " Choisissez la bonne fiche dans la liste, ou corrigez le titre et cherchez à nouveau."
        }
    }

    ListView {
        id: liste
        anchors { left: parent.left; right: parent.right; top: entete.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u; rightMargin: page.marge }
        clip: true
        spacing: 0.5 * Jetons.u
        model: page.lignes
        boundsBehavior: Flickable.StopAtBounds

        delegate: Rectangle {
            id: ligne
            required property var modelData
            readonly property bool depliee: page.ouverte === modelData.cible
            width: Math.min(liste.width, 52 * Jetons.u)
            height: corps.height + 1.6 * Jetons.u
            color: depliee ? Jetons.surface : "transparent"
            border.width: 1
            border.color: Jetons.trait

            Column {
                id: corps
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 0.8 * Jetons.u }
                spacing: 0.7 * Jetons.u

                // --- Ce que Mire a lu, et d'où ---
                Item {
                    width: parent.width
                    height: Math.max(identite.height, 2.9 * Jetons.u)
                    Column {
                        id: identite
                        anchors { left: parent.left; right: boutonOuvrir.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                        Texte {
                            width: parent.width
                            graisse: 600
                            text: ligne.modelData.titre + (ligne.modelData.annee > 0 ? " (" + ligne.modelData.annee + ")" : "") + (ligne.modelData.serie ? " · série" : "")
                        }
                        Texte { width: parent.width; color: Jetons.texte2; taille: 0.85 * Jetons.u; elide: Text.ElideMiddle; text: ligne.modelData.fichier }
                    }
                    Bouton {
                        id: boutonOuvrir
                        visible: !ligne.depliee
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        texte: "Chercher"
                        onClique: page.ouvrir(ligne.modelData)
                    }
                }

                // --- Ligne dépliée : corriger le titre, ou renoncer ; puis les propositions ---
                Flow {
                    visible: ligne.depliee
                    width: parent.width
                    spacing: 0.6 * Jetons.u
                    TextField {
                        id: champ
                        width: Math.min(24 * Jetons.u, parent.width)
                        height: 2.9 * Jetons.u
                        text: ligne.modelData.titre
                        placeholderText: ligne.modelData.serie ? "Le titre de la série" : "Le titre du film"
                        font.family: Jetons.policeTexte
                        font.pixelSize: Jetons.u
                        color: Jetons.texte
                        leftPadding: 0.9 * Jetons.u
                        background: Rectangle { color: Jetons.fond; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.traitChamp }
                        onAccepted: page.demander(text)
                    }
                    Bouton { texte: "Chercher"; onClique: page.demander(champ.text) }
                    Bouton {
                        texte: ligne.modelData.serie ? "Aucune fiche pour cette série" : "Aucune fiche pour ce film"
                        onClique: { const cible = ligne.modelData.cible; fiches.refuser(cible); page.regler(cible) }
                    }
                }
                Texte {
                    visible: ligne.depliee && text !== ""
                    width: parent.width
                    color: Jetons.texte2
                    text: page.attente ? "Recherche en cours." : page.message
                }
                Repeater {
                    model: ligne.depliee ? page.propositions : []
                    delegate: Proposition {
                        onChoisie: { const cible = ligne.modelData.cible; fiches.retenir(cible, modelData.identifiant); page.regler(cible) }
                    }
                }
            }
        }
    }
}
