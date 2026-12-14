// Page d'accueil de Mire, sortie de Principal.qml : file de la dernière séance, rangées « Reprendre » et « Ajoutés récemment »,
// puis la mire d'attente quand la bibliothèque est vide.
// Elle attend dans « hote » la fenêtre principale (id « fenetre »), plus la zone de contenu, le bouton « Canapé » de la barre
// d'outils et le menu des cartes. Les deux rangées sont exposées par alias : la télécommande de la fenêtre y pose le focus.
import QtQuick
import QtQuick.Controls.Basic
import Mire

Flickable {
    required property var hote
    required property Item barreOutils
    required property var zoneContenu
    required property var boutonCanape
    required property var menuDeCarte
    property alias listeReprendre: listeReprendre
    property alias listeRecents: listeRecents
    id: pageAccueil
    visible: hote.vue === "accueil"
    anchors { left: parent.left; right: parent.right; top: barreOutils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }
    contentHeight: accueil.height + 2 * Jetons.u
    clip: true
    Column {
        id: accueil
        width: parent.width
        spacing: 1.2 * Jetons.u

        // La file laissée à la dernière fermeture : on la reprend d'un geste, ou on l'oublie.
        Row {
            id: bandeauFile
            visible: hote.fileDHier.length > 0
            spacing: Jetons.u
            topPadding: 0.4 * Jetons.u
            Texte {
                anchors.verticalCenter: boutonReprendreFile.verticalCenter
                text: "Votre file de la dernière séance : " + hote.fileDHier.length + (hote.fileDHier.length > 1 ? " titres" : " titre") + (hote.soireeDHier ? ", en mode Soirée" : "")
            }
            Bouton {
                id: boutonReprendreFile
                principal: true; texte: "Reprendre la file"
                onClique: hote.reprendreFileDHier()
                Keys.onRightPressed: boutonOublierFile.forceActiveFocus()
                Keys.onLeftPressed: event => { if (Jetons.canape) hote.focusRail(); else event.accepted = false }
                Keys.onUpPressed: event => { if (Jetons.canape) boutonCanape.forceActiveFocus(); else event.accepted = false }
                Keys.onDownPressed: hote.focusSousBandeau()
            }
            Bouton {
                id: boutonOublierFile
                texte: "L'oublier"
                // Le bandeau disparaît avec la file : le focus retombe sur la rangée du dessous.
                onClique: { hote.oublierFileDHier(); hote.focusSousBandeau() }
                Keys.onLeftPressed: boutonReprendreFile.forceActiveFocus()
                Keys.onUpPressed: event => { if (Jetons.canape) boutonCanape.forceActiveFocus(); else event.accepted = false }
                Keys.onDownPressed: hote.focusSousBandeau()
            }
        }
        Titre { visible: listeReprendre.count > 0; text: "Reprendre"; taille: 2.6 * Jetons.u }
        ListView {
            id: listeReprendre
            visible: count > 0
            width: parent.width
            height: 19 * Jetons.u * 9 / 16 + 4.2 * Jetons.u
            orientation: ListView.Horizontal
            spacing: Jetons.u
            model: modeleReprendre
            delegate: Carte {
                paysage: true
                // En canapé, trois vignettes entières tiennent dans la zone sûre.
                largeur: Jetons.canape ? (listeReprendre.width - hote.marge - 2 * Jetons.u) / 3 : 19 * Jetons.u
                y: 0.6 * Jetons.u
                enFocus: ListView.isCurrentItem && listeReprendre.activeFocus
                onOuvrir: hote.lire([chemin], 0)
                onMenu: { menuDeCarte.chemin = chemin; menuDeCarte.popup() }
            }
            activeFocusOnTab: true
            Keys.onReturnPressed: if (currentItem) currentItem.ouvrir()
            Keys.onLeftPressed: event => { if (Jetons.canape && currentIndex <= 0) hote.focusRail(); else event.accepted = false }
            Keys.onDownPressed: event => { if (Jetons.canape && listeRecents.count > 0) listeRecents.forceActiveFocus(); else event.accepted = false }
            Keys.onUpPressed: event => { if (!Jetons.canape) event.accepted = false; else if (bandeauFile.visible) boutonReprendreFile.forceActiveFocus(); else boutonCanape.forceActiveFocus() }
        }

        Titre { visible: listeRecents.count > 0; text: "Ajoutés récemment"; taille: (listeReprendre.count > 0 ? 1.05 : 2.6) * Jetons.u }
        ListView {
            id: listeRecents
            visible: count > 0
            width: parent.width
            height: 15 * Jetons.u + 4.2 * Jetons.u
            orientation: ListView.Horizontal
            spacing: Jetons.u
            model: modeleRecents
            delegate: Carte {
                y: 0.6 * Jetons.u
                enFocus: ListView.isCurrentItem && listeRecents.activeFocus
                onOuvrir: hote.ouvrirRecent(chemin)
                onMenu: { menuDeCarte.chemin = chemin; menuDeCarte.popup() }
            }
            activeFocusOnTab: true
            Keys.onReturnPressed: if (currentItem) currentItem.ouvrir()
            Keys.onLeftPressed: event => { if (Jetons.canape && currentIndex <= 0) hote.focusRail(); else event.accepted = false }
            Keys.onUpPressed: event => { if (!Jetons.canape) event.accepted = false; else if (listeReprendre.count > 0) listeReprendre.forceActiveFocus(); else if (bandeauFile.visible) boutonReprendreFile.forceActiveFocus(); else boutonCanape.forceActiveFocus() }
        }

        // Bibliothèque vide : la mire d'attente dit quoi faire.
        Item {
            visible: listeRecents.count === 0
            width: parent.width - hote.marge
            height: zoneContenu.height - 12 * Jetons.u
            Barres { anchors.fill: parent }
            Rectangle {
                anchors.centerIn: parent
                width: Math.min(32 * Jetons.u, parent.width * 0.8)
                height: accueilVide.height + 3 * Jetons.u
                color: Jetons.fond
                border.width: 1
                border.color: Jetons.crete
                Column {
                    id: accueilVide
                    anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 1.8 * Jetons.u }
                    spacing: 0.9 * Jetons.u
                    Titre { text: "Mire"; color: Jetons.crete; taille: 1.5 * Jetons.u }
                    Texte { width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: "Votre bibliothèque est vide. Ouvrez un rayon, puis ajoutez un dossier de votre disque ou de votre NAS." }
                    Row {
                        visible: !hote.profilEnfant     // ajouter des dossiers n'est pas l'affaire d'un profil enfant
                        spacing: 0.6 * Jetons.u
                        Bouton { texte: "Ouvrir le rayon Films"; principal: true; onClique: hote.aller("Films") }
                        Bouton { texte: "Réglages de départ"; onClique: hote.departOuvert = true }
                    }
                }
            }
        }
    }
}
