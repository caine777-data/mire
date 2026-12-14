// Tuile de la rangée « En ce moment » de l'accueil : ce qu'une chaîne diffuse à cet instant.
// L'image est celle du titre en cours ; le cartouche noir du bas porte le numéro et le nom de la chaîne (filet
// à son encre), le titre, l'heure de fin, et une jauge du temps écoulé en blanc de crête, réservé au présent.
// « programme » est une entrée de chaines.enCeMoment() ; « minute » l'heure d'antenne, en minutes depuis minuit.
import QtQuick
import Mire

Item {
    id: tuile
    required property var programme
    required property real minute
    property bool enFocus: activeFocus
    readonly property string image: bibliotheque.fiche(programme.chemin).vignette || ""
    readonly property real ecoule: Math.max(0, Math.min(1, (minute - programme.debut) / Math.max(1, programme.fin - programme.debut)))
    signal ouvrir()
    signal menu()
    width: 16 * Jetons.u
    height: 9 * Jetons.u
    scale: enFocus || survol.hovered ? 1.04 : 1
    Behavior on scale { enabled: !application.mouvementReduit; NumberAnimation { duration: 120 } }
    Accessible.role: Accessible.ListItem
    Accessible.name: "Chaîne " + programme.numero + ", " + programme.nom + " : " + programme.titre + ", fin à " + heureDite(programme.fin)

    function heureDite(m) { return (Math.floor(m / 60) % 24) + " h " + String(Math.floor(m % 60)).padStart(2, "0") }

    Rectangle {
        anchors.fill: parent
        color: Jetons.surface2
        clip: true
        Image {
            anchors.fill: parent
            source: tuile.image
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            sourceSize.width: 640
            visible: status === Image.Ready
        }
        Rectangle {
            id: cartouche
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: textes.height + 1.1 * Jetons.u
            color: Jetons.fond
            // Filet à l'encre de la chaîne : c'est lui qui dit, sans un mot, de quelle chaîne il s'agit.
            Rectangle { width: 0.3 * Jetons.u; height: parent.height; color: Jetons.rayon(tuile.programme.encre).encre }
            Column {
                id: textes
                anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 0.9 * Jetons.u; rightMargin: 0.6 * Jetons.u; topMargin: 0.4 * Jetons.u }
                spacing: 0.1 * Jetons.u
                Titre { width: parent.width; text: tuile.programme.numero + " · " + tuile.programme.nom; taille: 0.78 * Jetons.u; graisse: 500 }
                Item {
                    width: parent.width
                    height: titre.height
                    Texte {
                        id: titre
                        anchors { left: parent.left; right: fin.left; rightMargin: 0.5 * Jetons.u }
                        text: tuile.programme.titre
                        color: Jetons.crete
                    }
                    Texte { id: fin; anchors.right: parent.right; anchors.baseline: titre.baseline; text: "fin à " + tuile.heureDite(tuile.programme.fin); color: Jetons.texte2; taille: 0.85 * Jetons.u }
                }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width * tuile.ecoule; height: 0.28 * Jetons.u; color: Jetons.crete }
        }
    }
    // Même cadre de focus que les cartes.
    Rectangle {
        anchors.fill: parent
        anchors.margins: -0.35 * Jetons.u
        color: "transparent"
        border.width: 0.2 * Jetons.u
        border.color: Jetons.crete
        visible: tuile.enFocus
    }
    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: tuile.ouvrir() }
    TapHandler { acceptedButtons: Qt.RightButton; onTapped: tuile.menu() }
}
