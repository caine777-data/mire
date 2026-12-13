// Titre : Unbounded, la voix d'habillage.
import QtQuick

Text {
    property int graisse: 700
    color: Jetons.texte
    font.family: Jetons.policeTitre
    // « taille » plutôt que font.pixelSize : l'interlettrage en dépend sans boucle de liaison.
    property real taille: 1.05 * Jetons.u
    font.pixelSize: taille
    font.weight: graisse
    font.variableAxes: ({ "wght": graisse })
    font.letterSpacing: -0.02 * taille
    elide: Text.ElideRight
    // Pour les lecteurs d'écran : un titre, par lequel on saute d'une partie de la page à l'autre.
    Accessible.role: Accessible.Heading
    Accessible.name: text
}
