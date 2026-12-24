// Bas de mire : une case par étape d'un tour, avec son nom. En cours, le blanc de crête ; faite, le filet blanc.
// Pas d'encre ici : les encres nomment les rayons, jamais un état.
// Commun à la mire de réglage (MireReglage.qml) et à la visite guidée (Visite.qml), qui se suivent au premier lancement.
import QtQuick

Row {
    id: cases
    required property var noms          // le nom de chaque étape, dans l'ordre
    required property int etape
    property bool cliquable: false      // la visite se parcourt dans tous les sens, le réglage étape par étape
    signal choisie(int rang)
    height: 3 * Jetons.u

    Repeater {
        model: cases.noms
        Rectangle {
            id: caseEtape
            required property int index
            required property string modelData
            readonly property bool enCours: index === cases.etape
            readonly property bool faite: index < cases.etape
            width: cases.width / cases.noms.length
            height: cases.height
            color: enCours ? Jetons.crete : faite || survol.hovered ? Jetons.surface2 : Jetons.surface
            border.width: 1
            border.color: enCours ? Jetons.crete : Jetons.fond
            // Un lecteur d'écran n'a que faire d'une case qu'on ne peut pas choisir : le tour dit déjà où l'on en est.
            Accessible.ignored: !cases.cliquable
            Accessible.role: Accessible.Button
            Accessible.name: Jetons.phrase(enCours ? qsTr("Étape %1 : %2, en cours") : qsTr("Étape %1 : %2"), index + 1, modelData)
            Accessible.onPressAction: cases.choisie(index)
            // Le filet de l'étape faite est posé en retrait : le bord extérieur reste le joint noir entre les cases.
            Rectangle {
                visible: caseEtape.faite
                anchors.fill: parent
                anchors.margins: 1
                color: "transparent"
                border.width: 1
                border.color: Jetons.crete
            }
            Texte {
                // Déjà dit par la case, ou par le nom accessible du tour.
                Accessible.ignored: true
                anchors.centerIn: parent
                width: parent.width - Jetons.u
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: caseEtape.modelData
                taille: 0.87 * Jetons.u
                graisse: caseEtape.enCours ? 700 : 400
                color: caseEtape.enCours ? Jetons.fond : Jetons.texte2
            }
            HoverHandler { id: survol; enabled: cases.cliquable; cursorShape: Qt.PointingHandCursor }
            TapHandler { enabled: cases.cliquable; gesturePolicy: TapHandler.WithinBounds; onTapped: cases.choisie(caseEtape.index) }     // saisie : voir Bouton.qml
        }
    }
}
