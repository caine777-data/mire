// Une ligne de la page Réglages : ce que le réglage fait, à gauche ; ses valeurs possibles, à droite.
// Lit et écrit directement le réglage général nommé par « cle ».
import QtQuick

Item {
    id: ligne
    property string titre
    property string aide
    property string cle
    property var options: []
    property color encre: "transparent"   // carré de rayon devant le titre, s'il y en a un
    // Pour les lecteurs d'écran : le réglage se dit par son titre et son aide, avant ses valeurs.
    Accessible.role: Accessible.Grouping
    Accessible.name: titre
    Accessible.description: aide

    width: parent ? parent.width : 0
    height: Math.max(textes.height, choix.height) + 1.4 * Jetons.u

    Rectangle {
        id: carre
        visible: ligne.encre.a > 0
        width: visible ? 0.7 * Jetons.u : 0; height: 0.7 * Jetons.u
        anchors.verticalCenter: parent.verticalCenter
        color: ligne.encre
    }
    Column {
        id: textes
        anchors { left: carre.right; leftMargin: carre.visible ? 0.7 * Jetons.u : 0; right: choix.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
        spacing: 0.15 * Jetons.u
        Texte { width: parent.width; text: ligne.titre; wrapMode: Text.WordWrap; elide: Text.ElideNone }
        Texte { width: parent.width; visible: ligne.aide !== ""; text: ligne.aide; color: Jetons.texte2; taille: 0.87 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone }
    }
    Choix {
        id: choix
        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
        options: ligne.options
        // « version » change à chaque écriture : la valeur affichée se relit alors d'elle-même.
        valeur: { reglages.version; return reglages.valeur(ligne.cle) }
        onChoisi: v => reglages.regler(ligne.cle, v)
    }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
}
