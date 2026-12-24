// Barre d'outils en tête de la bibliothèque, sortie de Principal.qml : la recherche et le mode d'affichage.
import QtQuick
import QtQuick.Controls.Basic
import Mire

Row {
    id: outils
    required property var hote              // la fenêtre : aller(), entrerContenu(), focusRail(), toucheVoisins()
    required property Item rayonPage
    property alias champ: saisie
    property alias boutonCanape: bascule
    spacing: 0.6 * Jetons.u

    TextField {
        id: saisie
        width: Math.min(32 * Jetons.u, parent.width - 22 * Jetons.u)
        height: 2.9 * Jetons.u
        placeholderText: qsTr("Un titre ou un dossier")
        Accessible.name: qsTr("Rechercher un titre ou un dossier")
        font.family: Jetons.policeTexte
        font.pixelSize: Jetons.u
        color: Jetons.texte
        leftPadding: 0.9 * Jetons.u
        rightPadding: croixRecherche.visible ? croixRecherche.width : leftPadding
        background: Rectangle { color: Jetons.surface; border.width: saisie.activeFocus ? 0.2 * Jetons.u : 1; border.color: saisie.activeFocus ? Jetons.crete : Jetons.traitChamp }
        // La recherche part 250 ms après la dernière lettre, pas à chaque lettre : à 90 000 titres, chacune
        // coûtait jusqu'à 0,4 s et figeait la frappe (audit de rapidité 0.65, I2). Entrée la lance tout de suite.
        onTextEdited: rechercheDifferee.restart()
        onAccepted: if (rechercheDifferee.running) { rechercheDifferee.stop(); outils.hote.aller("recherche") }
        // Télécommande : Bas descend dans les résultats (le champ n'avait aucune sortie vers le bas).
        Keys.onDownPressed: event => { if (Jetons.canape && outils.hote.vue === "recherche") outils.hote.entrerContenu(); else event.accepted = false }
        CroixEffacer {
            id: croixRecherche
            champ: saisie; nomAccessible: qsTr("Effacer la recherche")
            // Ailleurs que dans les résultats, vider le champ ne change pas de page.
            onEfface: { rechercheDifferee.stop(); if (outils.hote.vue === "recherche") outils.hote.aller("recherche") }
        }
        Timer { id: rechercheDifferee; interval: 250; onTriggered: outils.hote.aller("recherche") }
    }
    Item { width: parent.width - saisie.width - bascule.width - 2 * parent.spacing; height: 1 }
    // Un seul bouton pour les deux modes (voir BoutonBascule.qml). Les pages y renvoient le focus par « boutonCanape ».
    BoutonBascule {
        id: bascule
        onClique: Jetons.canape = !Jetons.canape
        Keys.onPressed: event => outils.hote.toucheVoisins(event, { gauche: outils.hote.focusRail,
            bas: [outils.rayonPage.hautDePage, outils.rayonPage.boutonSansFiche, outils.rayonPage.descendreAuContenu] })
    }
}
