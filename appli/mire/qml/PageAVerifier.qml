// Page « Fichiers à vérifier » : les fichiers qui clochent (vides, illisibles, sans son, sans image, arrêtés avant
// la fin, en double), rangés par raison. Ouverte depuis les Réglages, section Sources.
// Elle ne fait que demander à « bibliotheque » (fichiersAVerifier, reverifier, ignorerConstat, ouvrirDossierDe) :
// Mire ne supprime ni ne déplace aucun fichier, elle montre le dossier.
import QtQuick
import QtQuick.Controls

Item {
    id: page
    property real marge: 0
    property var lignes: []              // ce que rend bibliotheque.fichiersAVerifier, déjà trié par raison
    signal fermer()

    function relire() { lignes = bibliotheque.fichiersAVerifier() }
    function nombreDans(groupe) { return lignes.filter(l => l.groupe === groupe).length }
    onVisibleChanged: if (visible) relire()
    Component.onCompleted: if (visible) relire()
    // La sonde rend ses constats un par un, en fil de fond : la liste se met à jour sous les yeux.
    Connections { target: bibliotheque; enabled: page.visible; function onConstatsChanged() { page.relire() } }

    Column {
        id: entete
        width: Math.min(parent.width - page.marge, 68 * Jetons.u)
        spacing: 0.8 * Jetons.u
        LienRetour { vers: qsTr("Réglages"); dit: qsTr("Retour aux réglages"); onClique: page.fermer() }
        Item {
            width: parent.width; height: titre.height
            Titre { id: titre; text: qsTr("Fichiers à vérifier"); taille: 2.6 * Jetons.u }
            Bouton { anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                visible: page.lignes.length > 0; texte: qsTr("Tout revérifier"); onClique: bibliotheque.toutReverifier() }
        }
        Texte {
            width: parent.width
            color: Jetons.texte2
            wrapMode: Text.WordWrap
            elide: Text.ElideNone
            text: page.lignes.length === 0 ? qsTr("Rien à signaler : tous les fichiers que Mire a pu atteindre s'ouvrent, avec leur image et leur son.")
                : qsTr("Mire ne supprime et ne déplace rien : ouvrez le dossier, puis décidez. « Ignorer » retire la ligne tant que le fichier ne change pas.")
        }
    }

    ListView {
        id: liste
        anchors { left: parent.left; top: entete.bottom; topMargin: 1.2 * Jetons.u; bottom: parent.bottom }
        width: entete.width
        clip: true
        model: page.lignes
        spacing: 0.4 * Jetons.u
        delegate: Column {
            id: ligne
            required property var modelData
            required property int index
            // Le nom du groupe coiffe sa première ligne : la liste arrive triée par raison.
            readonly property bool premierDuGroupe: index === 0 || page.lignes[index - 1].groupe !== modelData.groupe
            width: liste.width
            Titre {
                visible: ligne.premierDuGroupe
                topPadding: ligne.index === 0 ? 0 : 1.2 * Jetons.u; bottomPadding: 0.5 * Jetons.u
                taille: 0.8 * Jetons.u; graisse: 600; color: Jetons.texte2
                text: ligne.modelData.groupe.toUpperCase() + " · " + page.nombreDans(ligne.modelData.groupe)
            }
            Rectangle {
                width: parent.width; height: 3.6 * Jetons.u
                color: Jetons.surface
                border.width: 1; border.color: Jetons.trait
                Column {
                    id: fichier
                    anchors { left: parent.left; leftMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                    width: 0.32 * parent.width
                    Texte { width: parent.width; text: ligne.modelData.nom; graisse: 600
                        // Sur deux lignes avant d'être coupé : couper au milieu cachait l'année ou la version (audit designer 0.61, I10).
                        wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight }
                    Texte { width: parent.width; text: Jetons.cheminNatif(ligne.modelData.dossier); color: Jetons.texte2; taille: 0.82 * Jetons.u; elide: Text.ElideMiddle }
                }
                Texte {
                    anchors { left: fichier.right; leftMargin: Jetons.u; right: gestes.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                    text: ligne.modelData.phrase
                    elide: Text.ElideMiddle        // la phrase d'un double finit par un dossier : c'est sa fin qui compte
                }
                Row {
                    id: gestes
                    anchors { right: parent.right; rightMargin: 0.6 * Jetons.u; verticalCenter: parent.verticalCenter }
                    spacing: 0.5 * Jetons.u
                    Bouton { texte: qsTr("Ouvrir le dossier"); onClique: bibliotheque.ouvrirDossierDe(ligne.modelData.chemin) }
                    Bouton { texte: qsTr("Revérifier"); onClique: bibliotheque.reverifier(ligne.modelData.chemin) }
                    Bouton { texte: qsTr("Ignorer"); onClique: bibliotheque.ignorerConstat(ligne.modelData.chemin, ligne.modelData.code) }
                }
            }
        }
    }
}
