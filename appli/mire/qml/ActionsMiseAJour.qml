// Boutons d'une mise à jour annoncée, partagés par le bandeau discret et par le voile d'une mise à jour obligatoire.
// Sur l'appli Windows installée, « Mettre à jour » télécharge l'installeur, le lance et ferme Mire (voir maj.py) ;
// ailleurs, le bouton ouvre la page de téléchargement.
import QtQuick

Column {
    id: actions
    property string libelleRefus: ""      // « Plus tard », « Quitter » ; vide : pas de second bouton
    signal refuse()
    property var hote: null               // la fenêtre principale : elle porte les règles de focus de la télécommande
    signal touche(var event)              // Retour, avant les voisins
    function reprendreFocus() { if (!pageWeb.activeFocus && !refus.activeFocus) agir.forceActiveFocus() }
    function versLesVoisins(event, voisins) {
        touche(event)
        if (!event.accepted && hote) hote.toucheVoisins(event, voisins)
    }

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
            id: agir
            Keys.onPressed: event => actions.versLesVoisins(event, { droite: pageWeb.visible ? pageWeb : refus })
            principal: true
            texte: !veille.installable ? qsTr("Télécharger") : veille.etatInstallation === "erreur" ? qsTr("Réessayer") : qsTr("Mettre à jour")
            onClique: veille.installable ? veille.installer() : veille.telecharger()
        }
        // Après un échec, la page de téléchargement reste une issue.
        Bouton { id: pageWeb; Keys.onPressed: event => actions.versLesVoisins(event, { gauche: agir, droite: refus }); visible: veille.installable && veille.etatInstallation === "erreur"; texte: qsTr("Page de téléchargement"); onClique: veille.telecharger() }
        Bouton { id: refus; Keys.onPressed: event => actions.versLesVoisins(event, { gauche: pageWeb.visible ? pageWeb : agir }); visible: actions.libelleRefus !== ""; texte: actions.libelleRefus; onClique: actions.refuse() }
    }
}
