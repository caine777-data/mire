// Barre d'outils en tête de la bibliothèque, sortie de Principal.qml : la recherche, le mode d'affichage et le plein écran.
import QtQuick
import QtQuick.Controls.Basic
import Mire

Row {
    id: outils
    required property var hote              // la fenêtre : aller(), entrerContenu(), focusRail(), toucheVoisins()
    required property Item rayonPage
    property alias champ: saisie
    property alias boutonCanape: bascule
    // Où mène Bas, depuis les deux boutons : le premier de ces éléments qui est à l'écran.
    readonly property var sousLaBarre: [rayonPage.hautDePage, rayonPage.boutonSansFiche, rayonPage.descendreAuContenu]
    spacing: 0.6 * Jetons.u
    // Le texte présent est choisi : la première lettre tapée le remplace.
    function prendreChamp() { saisie.forceActiveFocus(); saisie.selectAll() }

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
        // Télécommande : Bas descend dans la page ou les résultats, Gauche et Droite sortent aux deux bouts du texte, Retour
        // sur le champ vide rend la colonne.
        Keys.onDownPressed: event => { if (Jetons.canape) outils.hote.entrerContenu(); else event.accepted = false }
        Keys.onLeftPressed: event => { if (Jetons.canape && cursorPosition === 0) outils.hote.focusRail(); else event.accepted = false }
        Keys.onRightPressed: event => { if (Jetons.canape && cursorPosition === length) bascule.forceActiveFocus(); else event.accepted = false }
        Keys.onPressed: event => {
            event.accepted = Jetons.canape && event.key === Qt.Key_Backspace && text === ""
            if (event.accepted && !event.isAutoRepeat) outils.hote.focusRail()
        }
        CroixEffacer {
            id: croixRecherche
            champ: saisie; nomAccessible: qsTr("Effacer la recherche")
            // Ailleurs que dans les résultats, vider le champ ne change pas de page.
            onEfface: { rechercheDifferee.stop(); if (outils.hote.vue === "recherche") outils.hote.aller("recherche") }
        }
        Timer { id: rechercheDifferee; interval: 250; onTriggered: outils.hote.aller("recherche") }
    }
    Item { width: parent.width - saisie.width - bascule.width - boutonEcran.width - 3 * parent.spacing; height: 1 }
    // Un seul bouton pour les deux modes (voir BoutonBascule.qml). Les pages y renvoient le focus par « boutonCanape ».
    BoutonBascule {
        id: bascule
        onClique: Jetons.canape = !Jetons.canape
        Keys.onPressed: event => outils.hote.toucheVoisins(event, { gauche: outils.prendreChamp, droite: boutonEcran, bas: outils.sousLaBarre })
    }
    // Hors lecture, seule la touche F11 sortait du plein écran : il faut un bouton, sur toutes les pages.
    BoutonPicto {
        id: boutonEcran
        cote: bascule.height
        calage: "droite"
        bulleDessous: true
        picto: outils.hote.enPleinEcran ? "quitter_plein_ecran" : "plein_ecran"
        texte: outils.hote.enPleinEcran ? qsTr("Quitter le plein écran") : qsTr("Plein écran")
        onClique: outils.hote.basculerPleinEcran()
        Keys.onPressed: event => outils.hote.toucheVoisins(event, { gauche: bascule, bas: outils.sousLaBarre })
    }
}
