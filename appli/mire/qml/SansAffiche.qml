// La case d'une vidéo sans affiche : son titre en grand tient lieu d'affiche, sous un filet à l'encre du rayon.
// La carte ne répète donc pas ce titre dans sa légende (maquette 0.75, piste B, choisie par Cédric).
// Sert aux bibliothèques sans fiches en ligne, où toutes les cartes sont ainsi.
import QtQuick

Item {
    id: affiche
    property string titre
    property string mention          // l'année d'un film, « S2 É4 » d'un épisode ; vide s'il n'y en a pas
    property color encre
    property bool couchee: false    // case 16/9 : moins haute, elle tient moins de lignes

    // Le corps se réduit jusqu'au minimum pour qu'un titre long ou un mot large (« Transatlantique ») tienne entier.
    readonly property real tailleMax: 1.3 * Jetons.u
    property real tailleMin: 0.8 * Jetons.u      // abaissé par la page d'un film, dont les cases sont plus étroites
    readonly property real marge: 0.7 * Jetons.u

    // En tête, pas au pied : le pied est pris par la jauge de reprise.
    Rectangle { width: parent.width; height: 0.3 * Jetons.u; color: affiche.encre }
    Texte {
        id: ligneMention
        objectName: "mention"
        Accessible.ignored: true
        anchors { left: parent.left; top: parent.top; margins: affiche.marge; topMargin: 0.9 * Jetons.u }
        text: affiche.mention
        color: Jetons.texte2; graisse: 600; taille: (Jetons.canape ? 1 : 0.95) * Jetons.u
    }
    Titre {
        objectName: "titreAffiche"
        Accessible.ignored: true
        anchors { left: parent.left; right: parent.right; top: ligneMention.bottom; bottom: parent.bottom; margins: affiche.marge; topMargin: 0.3 * Jetons.u; bottomMargin: Jetons.u }
        verticalAlignment: Text.AlignBottom
        text: Jetons.sansOrphelin(affiche.titre)
        wrapMode: Text.WordWrap
        lineHeight: 1.08
        maximumLineCount: affiche.couchee ? 5 : 7
        taille: affiche.tailleMax
        fontSizeMode: Text.Fit
        minimumPixelSize: affiche.tailleMin
    }
}
