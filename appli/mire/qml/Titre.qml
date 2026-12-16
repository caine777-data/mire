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
    // Texte brut : titres, artistes, noms de radio viennent de fichiers et d'annuaires. Interprétés en HTML,
    // un « <img src=…> » glissé dedans ferait partir une requête vers un tiers (audit 0.61, B1).
    textFormat: Text.PlainText
    // Pour les lecteurs d'écran : un titre, par lequel on saute d'une partie de la page à l'autre.
    Accessible.role: Accessible.Heading
    Accessible.name: text
}
