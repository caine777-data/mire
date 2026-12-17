// Tuile de la rangée « En ce moment » de l'accueil : ce qu'une chaîne diffuse à cet instant.
// L'image est celle du titre en cours ; le cartouche noir du bas porte le numéro et le nom de la chaîne (filet
// à son encre), le titre, l'heure de fin, et une jauge du temps écoulé en blanc de crête, réservé au présent.
// « programme » est une entrée de chaines.enCeMoment() ; « minute » l'heure d'antenne, en minutes depuis minuit.
// Une tuile « vide » (programme.vide) garde la place de la rangée le temps que les chaînes se composent : aplat seul,
// ni clic ni focus, pour que rien ne se déplace quand les vraies tuiles arrivent.
import QtQuick
import Mire

Item {
    id: tuile
    required property var programme
    required property real minute
    property bool enFocus: activeFocus
    // La tuile du Guide (chaîne 0) n'a pas de programme : ni image, ni jauge, seulement de quoi y entrer.
    readonly property bool estGuide: programme.guide === true
    readonly property bool estVide: programme.vide === true
    readonly property string image: estGuide || estVide ? "" : bibliotheque.fiche(programme.chemin).vignette || ""
    readonly property real ecoule: estGuide || estVide ? 0 : Math.max(0, Math.min(1, (minute - programme.debut) / Math.max(1, programme.fin - programme.debut)))
    readonly property real partHaute: 1 / 3      // hauteur de l'affiche sur laquelle la tuile se cadre
    signal ouvrir()
    signal menu()
    // La phrase de la tuile du Guide suit l'heure d'antenne et ne pose pas de question : « Que regarder ce soir ? »
    // s'affichait à 7 h du matin (audit designer 0.61, C2).
    function phraseDuGuide() {
        if (minute >= 18 * 60) return "Toutes les chaînes, ce soir"
        if (minute < 5 * 60) return "Toutes les chaînes, cette nuit"
        return "Toutes les chaînes, maintenant"
    }
    width: 16 * Jetons.u
    height: 9 * Jetons.u
    scale: !estVide && (enFocus || survol.hovered) ? 1.04 : 1
    Behavior on scale { enabled: !application.mouvementReduit; NumberAnimation { duration: 120 } }
    Accessible.role: Accessible.ListItem
    Accessible.name: estVide ? "Chaînes en préparation" : estGuide ? "Chaîne 0, le Guide : " + phraseDuGuide().toLowerCase()
        : "Chaîne " + programme.numero + ", " + programme.nom + " : " + programme.titre + ", fin à " + Jetons.heureDite(programme.fin)


    Rectangle {
        anchors.fill: parent
        color: Jetons.surface2
        clip: true
        Image {
            // Une affiche, dressée, ne laisse voir qu'une bande : centrée, elle coupait les fronts et perdait le titre. La bande
            // visible, au-dessus du cartouche, se cale au tiers haut de l'affiche ; une image couchée garde tout le cadre.
            readonly property bool dressee: implicitHeight > implicitWidth && implicitWidth > 0
            readonly property real bande: parent.height - cartouche.height
            width: parent.width
            height: dressee ? width * implicitHeight / implicitWidth : parent.height
            y: dressee ? -Math.max(0, Math.min(height - parent.height, height * tuile.partHaute - bande / 2)) : 0
            source: tuile.image
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            sourceSize.width: 640
            visible: status === Image.Ready
        }
        // Le Guide : les sept encres en filet, puis son nom ; c'est la seule tuile sans image.
        Rectangle {
            visible: tuile.estGuide
            anchors.fill: parent
            color: Jetons.surface
            border.width: 1
            border.color: Jetons.trait
            Row {
                id: filetGuide
                anchors { left: parent.left; right: parent.right; top: parent.top }
                Repeater {
                    model: Jetons.rayons
                    Rectangle { required property var modelData; width: filetGuide.width / Jetons.rayons.length; height: 0.35 * Jetons.u; color: modelData.encre }
                }
            }
            Column {
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 0.9 * Jetons.u; rightMargin: 0.6 * Jetons.u }
                spacing: 0.25 * Jetons.u
                Titre { Accessible.ignored: true; width: parent.width; text: "Chaîne 0"; taille: 0.75 * Jetons.u; graisse: 600; color: Jetons.texte2; font.capitalization: Font.AllUppercase }
                Titre { Accessible.ignored: true; width: parent.width; text: "Le Guide"; taille: 1.5 * Jetons.u; color: Jetons.crete }
                Texte { Accessible.ignored: true; width: parent.width; text: tuile.phraseDuGuide(); color: Jetons.texte2; taille: 0.9 * Jetons.u }
            }
        }
        Rectangle {
            id: cartouche
            visible: !tuile.estGuide && !tuile.estVide
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: textes.height + 1.1 * Jetons.u
            color: Jetons.fond
            // Filet à l'encre de la chaîne : c'est lui qui dit, sans un mot, de quelle chaîne il s'agit.
            Rectangle { width: 0.3 * Jetons.u; height: parent.height; color: Jetons.rayon(tuile.programme.encre).encre }
            Column {
                id: textes
                anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 0.9 * Jetons.u; rightMargin: 0.6 * Jetons.u; topMargin: 0.4 * Jetons.u }
                spacing: 0.1 * Jetons.u
                Titre { Accessible.ignored: true; width: parent.width; text: tuile.programme.numero + " · " + tuile.programme.nom; taille: 0.78 * Jetons.u; graisse: 500 }
                Item {
                    width: parent.width
                    height: titre.height
                    Texte {
                        Accessible.ignored: true
                        id: titre
                        anchors { left: parent.left; right: fin.left; rightMargin: 0.5 * Jetons.u }
                        text: tuile.programme.titre
                        color: Jetons.crete
                    }
                    Texte { Accessible.ignored: true; id: fin; anchors.right: parent.right; anchors.baseline: titre.baseline; text: "fin à " + Jetons.heureDite(tuile.programme.fin); color: Jetons.texte2; taille: 0.85 * Jetons.u }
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
        visible: tuile.enFocus && !tuile.estVide
    }
    HoverHandler { id: survol; enabled: !tuile.estVide; cursorShape: Qt.PointingHandCursor }
    TapHandler { enabled: !tuile.estVide; onTapped: tuile.ouvrir() }
    TapHandler { enabled: !tuile.estVide; acceptedButtons: Qt.RightButton; onTapped: tuile.menu() }
}
