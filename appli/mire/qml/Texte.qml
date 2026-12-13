// Texte courant : Schibsted Grotesk.
import QtQuick

Text {
    property int graisse: 400
    color: Jetons.texte
    font.family: Jetons.policeTexte
    // « taille » plutôt que font.pixelSize : l'interlettrage en dépend sans boucle de liaison.
    property real taille: Jetons.u
    font.pixelSize: taille
    font.weight: graisse
    font.variableAxes: ({ "wght": graisse })
    elide: Text.ElideRight
    // Pour les lecteurs d'écran (Narrateur, VoiceOver, Orca) : sans cela, un texte de l'interface n'est pas lu.
    Accessible.role: Accessible.StaticText
    Accessible.name: text
}
