// Boutons d'une mise à jour annoncée, partagés par le bandeau discret et par le voile d'une mise à jour obligatoire.
// Sur l'appli Windows installée, « Mettre à jour » télécharge l'installeur, le lance et ferme Mire (voir maj.py) ;
// ailleurs, le bouton ouvre la page de téléchargement.
import QtQuick

Column {
    id: actions
    property string libelleRefus: ""      // « Plus tard », « Quitter » ; vide : pas de second bouton
    signal refuse()

    // Les mêmes valeurs que ETAT_* dans maj.py.
    readonly property bool enTelechargement: veille.etatInstallation === "telechargement"
    readonly property bool enLancement: veille.etatInstallation === "lancement"
    readonly property bool occupe: enTelechargement || enLancement
    spacing: 0.6 * Jetons.u

    Texte {
        visible: text !== ""
        width: Math.min(implicitWidth, 28 * Jetons.u); wrapMode: Text.WordWrap; elide: Text.ElideNone
        color: veille.etatInstallation === "erreur" ? Jetons.texte : Jetons.texte2
        text: actions.enTelechargement ? Jetons.phrase(qsTr("Téléchargement : %1 %"), Math.round(veille.avancement * 100))
            : actions.enLancement ? qsTr("Installation lancée. Mire va se fermer.")
            : veille.erreurInstallation
    }
    // Jauge du téléchargement : un filet qui se remplit, aux couleurs de la mire.
    Rectangle {
        visible: actions.enTelechargement
        width: 16 * Jetons.u; height: 0.25 * Jetons.u
        color: Jetons.trait
        Rectangle { width: parent.width * veille.avancement; height: parent.height; color: Jetons.crete }
    }
    Row {
        visible: !actions.occupe
        spacing: 0.6 * Jetons.u
        Bouton {
            principal: true
            texte: !veille.installable ? qsTr("Télécharger") : veille.etatInstallation === "erreur" ? qsTr("Réessayer") : qsTr("Mettre à jour")
            onClique: veille.installable ? veille.installer() : veille.telecharger()
        }
        // Après un échec, la page de téléchargement reste une issue.
        Bouton { visible: veille.installable && veille.etatInstallation === "erreur"; texte: qsTr("Page de téléchargement"); onClique: veille.telecharger() }
        Bouton { visible: actions.libelleRefus !== ""; texte: actions.libelleRefus; onClique: actions.refuse() }
    }
}
