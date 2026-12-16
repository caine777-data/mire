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
    // Texte brut : titres, artistes, noms de radio viennent de fichiers et d'annuaires. Interprétés en HTML,
    // un « <img src=…> » glissé dedans ferait partir une requête vers un tiers (audit 0.61, B1).
    textFormat: Text.PlainText
    // Pour les lecteurs d'écran (Narrateur, VoiceOver, Orca) : sans cela, un texte de l'interface n'est pas lu.
    Accessible.role: Accessible.StaticText
    Accessible.name: text
}
