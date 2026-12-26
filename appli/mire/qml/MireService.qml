// Mire de service : la même voix pour tout ce qui est vide, en attente ou en panne.
// Les sept barres (celle du rayon élargie), une échelle de gris dessous comme sur les mires réelles, et un cartouche
// noir qui dit quoi faire. Quatre états :
//   « vide »    : les barres pleines ;
//   « attente » : la barre du rayon se règle, un balayage la remplit de gauche à droite ;
//   « panne »   : les barres perdent leur couleur et le cartouche s'ouvre sur « Pas de signal ». Aucune couleur
//                 d'alerte : c'est l'absence de couleur qui dit la panne (les encres nomment les rayons, jamais un état).
//                 Avec un titre, il le montre à la place de « Pas de signal » ;
//   « calme »   : les barres pleines, sans mouvement, derrière un message qui couvre toute l'appli.
// Les boutons se déclarent en enfants : ils se rangent sous la phrase.
import QtQuick

Item {
    id: mire
    property int rang: -1               // rang du rayon dans Jetons.rayons ; -1 : barres égales
    property string etat: "vide"        // « vide », « attente », « panne » ou « calme »
    property string titre
    property bool marque: false         // le nom de l'appli en tête du cartouche, quand la mire couvre tout l'écran
    property real largeurCartouche: 32 * Jetons.u
    property string phrase
    default property alias actions: rangeeActions.data
    // Part de leur éclat que gardent les barres et l'échelle de gris : la mire de fin des programmes les baisse.
    property real eclat: 1

    readonly property string motDePanne: qsTr("Pas de signal")
    readonly property int paliersDeGris: 11
    readonly property real opaciteCanape: 0.7       // à trois mètres, le soir, des barres pleines éblouissent
    readonly property real opaciteAvantReglage: 0.3 // la barre du rayon, avant le passage du balayage
    readonly property int dureeBalayageMs: 1600
    readonly property real couleurGardeeEnPanne: 0.25
    readonly property real parts: Jetons.rayons.length + (rang >= 0 ? 4 : 0)

    // Une encre vidée de sa couleur et assombrie : ce qu'il reste d'une barre quand le signal manque.
    function eteinte(encre) {
        return Qt.hsla(encre.hslHue, encre.hslSaturation * couleurGardeeEnPanne, encre.hslLightness * 0.8, 1)
    }

    // Opaque sous les barres adoucies : posée sur la page (panne d'un morceau ou d'une radio, en Canapé), la mire laissait
    // lire les titres au travers.
    Rectangle { anchors.fill: parent; color: Jetons.fond }
    Row {
        id: barres
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: echelle.top }
        opacity: (Jetons.canape ? mire.opaciteCanape : 1) * mire.eclat
        Repeater {
            model: Jetons.rayons
            Item {
                id: barre
                required property var modelData
                required property int index
                readonly property color encre: modelData.encre
                readonly property bool seRegle: mire.etat === "attente" && index === mire.rang
                width: barres.width * (index === mire.rang ? 5 : 1) / mire.parts
                height: barres.height
                Rectangle {
                    anchors.fill: parent
                    color: mire.etat === "panne" ? mire.eteinte(barre.encre) : barre.encre
                    opacity: barre.seRegle && !application.mouvementReduit ? mire.opaciteAvantReglage : 1
                }
                // Le balayage : la barre se remplit de sa pleine couleur, puis recommence.
                Rectangle {
                    visible: barre.seRegle && !application.mouvementReduit
                    height: parent.height
                    color: barre.encre
                    NumberAnimation on width {
                        running: barre.seRegle && !application.mouvementReduit && mire.visible
                        loops: Animation.Infinite
                        from: 0; to: barre.width
                        duration: mire.dureeBalayageMs
                    }
                }
            }
        }
    }
    // Échelle de gris : du noir d'antenne au blanc de crête.
    Row {
        id: echelle
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        opacity: mire.eclat
        height: 0.9 * Jetons.u
        Repeater {
            model: mire.paliersDeGris
            Rectangle {
                required property int index
                readonly property real part: index / (mire.paliersDeGris - 1)
                width: echelle.width / mire.paliersDeGris
                height: echelle.height
                color: Qt.rgba(Jetons.fond.r + (Jetons.crete.r - Jetons.fond.r) * part,
                               Jetons.fond.g + (Jetons.crete.g - Jetons.fond.g) * part,
                               Jetons.fond.b + (Jetons.crete.b - Jetons.fond.b) * part, 1)
            }
        }
    }
    Rectangle {
        anchors.centerIn: parent
        width: Math.min(mire.largeurCartouche, parent.width * 0.8)
        height: contenu.height + 3 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.crete
        // Pour les lecteurs d'écran : le cartouche est une région, nommée par son titre.
        Accessible.role: Accessible.Grouping
        Accessible.name: titreCartouche.text
        Column {
            id: contenu
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 1.8 * Jetons.u }
            spacing: 0.9 * Jetons.u
            Column {
                visible: mire.marque
                spacing: 0.35 * Jetons.u
                bottomPadding: 0.7 * Jetons.u
                Titre { text: "Mire"; graisse: 800; taille: 1.45 * Jetons.u; Accessible.ignored: true }
                Barres { width: 4.6 * Jetons.u; height: 0.3 * Jetons.u }
            }
            Titre {
                id: titreCartouche
                width: parent.width
                text: mire.titre !== "" ? mire.titre : mire.motDePanne
                color: Jetons.crete; taille: 1.5 * Jetons.u; wrapMode: Text.WordWrap
            }
            Texte { width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: mire.phrase }
            Flow {
                id: rangeeActions
                width: parent.width
                spacing: 0.6 * Jetons.u
            }
        }
    }
}
