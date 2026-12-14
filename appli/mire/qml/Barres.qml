// Bandeau de sept barres ; la barre du rayon courant s'élargit.
// Avec « enTravail », une vague d'ombre parcourt les barres : Mire travaille en fond.
import QtQuick

Row {
    id: barres
    property int actif: -1          // rang du rayon courant, -1 pour des barres égales
    property real opaciteBarres: 1
    property bool enTravail: false
    // Pendant une radio : sept niveaux de son entre 0 et 1, et de combien une barre s'allonge vers le bas à plein niveau.
    property var niveaux: []
    property real elan: 0
    readonly property int pasVague: 110        // ms entre deux barres : la vague traverse le bandeau en moins d'une seconde
    readonly property real creuxVague: 0.22    // opacité d'une barre au creux de la vague
    readonly property real opaciteTravailFixe: 0.6   // sans vague : le travail de fond se dit par des barres atténuées
    readonly property real demiVague: 2.5      // demi-largeur de la vague, en barres
    readonly property int pasDuTour: 14        // un tour, en pas : la vague entre, traverse les sept barres, sort, puis un court repos
    property real phase: 0                     // position de la crête, en barres (elle part hors champ, à gauche)
    NumberAnimation on phase {
        // « Réduire les animations » du système : pas de vague, les barres s'atténuent seulement (voir plus bas).
        running: barres.enTravail && !application.mouvementReduit
        loops: Animation.Infinite
        from: 0; to: barres.pasDuTour
        duration: barres.pasDuTour * barres.pasVague
    }
    readonly property real parts: Jetons.rayons.length + (actif >= 0 ? 4 : 0)

    Repeater {
        model: Jetons.rayons
        Rectangle {
            required property var modelData
            required property int index
            height: barres.height + barres.elan * (barres.niveaux[index] || 0)
            Behavior on height { enabled: barres.elan > 0; NumberAnimation { duration: 90; easing.type: Easing.OutQuad } }
            width: barres.width * (index === barres.actif ? 5 : 1) / barres.parts
            color: modelData.encre
            // L'opacité se déduit de la distance à la crête de la vague : une seule animation pour tout le bandeau
            // (une animation par barre figeait l'appli au passage en mode canapé, pendant un travail de fond).
            opacity: barres.opaciteBarres * (!barres.enTravail ? 1 : application.mouvementReduit ? barres.opaciteTravailFixe
                : Math.min(1, barres.creuxVague + (1 - barres.creuxVague) * Math.abs(barres.phase - index - barres.demiVague) / barres.demiVague)
                )
            Behavior on width { enabled: !application.mouvementReduit; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
        }
    }
}
