// Une ligne de la page Réglages : ce que le réglage fait, à gauche ; ses valeurs possibles, à droite.
// Lit et écrit directement le réglage général nommé par « cle ».
import QtQuick

Item {
    id: ligne
    property string titre
    property string aide
    property string cle
    property var options: []
    // Remplace l'écriture simple du réglage quand le changement demande plus (la langue).
    property var enregistrer: v => reglages.regler(cle, v)
    property color encre: "transparent"   // carré de rayon devant le titre, s'il y en a un
    // Pour les lecteurs d'écran : le réglage se dit par son titre et son aide, avant ses valeurs.
    Accessible.role: Accessible.Grouping
    Accessible.name: titre
    Accessible.description: aide

    // Ligne étroite (mode Canapé, où tout est plus gros, ou petite fenêtre) : les valeurs passent sous le texte.
    // Côte à côte, elles ne laisseraient au libellé que la place d'un mot par ligne.
    readonly property real largeurMinCoteACote: 44 * Jetons.u
    readonly property real ecartEmpile: 0.6 * Jetons.u
    // Même chose quand les valeurs sont nombreuses (une par langue livrée) : elles finiraient par passer sur le libellé.
    readonly property real largeurMinLibelle: 10 * Jetons.u
    readonly property bool empile: width < largeurMinCoteACote || width - choix.largeurNaturelle - Jetons.u < largeurMinLibelle

    width: parent ? parent.width : 0
    height: (empile ? textes.height + ecartEmpile + choix.height : Math.max(textes.height, choix.height)) + 1.4 * Jetons.u

    Rectangle {
        id: carre
        visible: ligne.encre.a > 0
        width: visible ? 0.7 * Jetons.u : 0; height: 0.7 * Jetons.u
        y: textes.y + 0.35 * Jetons.u      // à hauteur de la première ligne du titre, que la ligne soit empilée ou non
        color: ligne.encre
    }
    Column {
        id: textes
        anchors { left: carre.right; leftMargin: carre.visible ? 0.7 * Jetons.u : 0; right: ligne.empile ? parent.right : choix.left; rightMargin: ligne.empile ? 0 : Jetons.u }
        y: ligne.empile ? 0.7 * Jetons.u : (ligne.height - height) / 2
        spacing: 0.15 * Jetons.u
        Texte { Accessible.ignored: true; width: parent.width; text: ligne.titre; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        Texte { width: parent.width; visible: ligne.aide !== ""; text: ligne.aide; color: Jetons.texte2; taille: 0.87 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone }
    }
    Choix {
        id: choix
        x: ligne.empile ? textes.x : ligne.width - width
        // Empilé (Canapé, colonne étroite), le choix a la largeur de la ligne et passe à la ligne au lieu de déborder.
        width: ligne.empile ? ligne.width - textes.x : undefined
        y: ligne.empile ? textes.y + textes.height + ligne.ecartEmpile : (ligne.height - height) / 2
        options: ligne.options
        // « version » change à chaque écriture : la valeur affichée se relit alors d'elle-même.
        valeur: { reglages.version; return reglages.valeur(ligne.cle) }
        onChoisi: v => ligne.enregistrer(v)
    }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
}
