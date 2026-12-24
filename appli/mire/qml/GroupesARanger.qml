// Les vidéos du rayon Séries que rien ne rattache à une série, réunies par réponse probable (voir rangement.a_ranger).
// Un groupe par question : quelques images, ce que Mire propose et pourquoi, et « Autre chose » pour répondre soi-même.
import QtQuick

Column {
    id: page
    property var groupes: []
    property color encre: Jetons.crete
    property color surEncre: Jetons.fond
    signal accepter(var groupe)
    signal corriger(var groupe)
    signal regarder(string chemin)

    // Télécommande : un groupe rangé disparaît avec le bouton qui avait le focus ; celui qui prend sa place le reçoit.
    // Par rang, pas par position : les groupes viennent d'être refaits, rien n'est encore placé.
    function rangDe(element) { for (let e = element; e; e = e.parent) if (e.parent === page && e.modelData) return e.index; return -1 }
    function entrer(rang) {
        const groupe = liste.itemAt(Math.min(rang, liste.count - 1))
        if (groupe) navigation.prendreFocus(navigation.boutonsDe(groupe, [])[0])
        return groupe !== null
    }

    Repeater {
        id: liste
        model: page.groupes
        Item {
            id: groupe
            required property var modelData
            required property int index
            readonly property int autres: modelData.chemins.length - modelData.videos.length
            width: page.width
            height: contenu.height + 2.6 * Jetons.u
            Accessible.role: Accessible.Grouping
            Accessible.name: modelData.nom + ", " + modelData.detail

            Rectangle { width: parent.width; height: 1; color: Jetons.trait }
            Column {
                id: contenu
                y: 1.3 * Jetons.u
                width: parent.width
                spacing: 0.9 * Jetons.u
                // Le nom et la réponse sur une ligne ; en fenêtre étroite, la réponse passe dessous.
                Flow {
                    id: tete
                    width: parent.width
                    spacing: 0.6 * Jetons.u
                    readonly property real placeDuNom: width - reponse.width - spacing
                    Column {
                        width: tete.placeDuNom >= 14 * Jetons.u ? tete.placeDuNom : tete.width
                        spacing: 0.2 * Jetons.u
                        Titre { width: parent.width; text: groupe.modelData.nom }
                        Texte { width: parent.width; color: Jetons.texte2; taille: 0.93 * Jetons.u; text: groupe.modelData.detail }
                    }
                    // D'un seul tenant tant qu'elle tient ; plus large que la page (Canapé, longue raison), elle passe à la ligne.
                    Flow {
                        id: reponse
                        spacing: 0.6 * Jetons.u
                        readonly property real naturelle: { let somme = -spacing; for (const e of children) if (e.visible) somme += e.width + spacing; return somme }
                        width: Math.min(naturelle, tete.width)
                        Texte {
                            visible: text !== ""
                            width: Math.min(implicitWidth, tete.width)
                            height: autre.height
                            verticalAlignment: Text.AlignVCenter
                            rightPadding: 0.5 * Jetons.u
                            color: Jetons.texte2; taille: 0.93 * Jetons.u
                            text: groupe.modelData.raison
                        }
                        Bouton {
                            visible: groupe.modelData.proposition !== ""
                            principal: true; encre: page.encre; surEncre: page.surEncre
                            texte: groupe.modelData.bouton
                            onClique: page.accepter(groupe.modelData)
                        }
                        Bouton {
                            id: autre
                            texte: groupe.modelData.proposition !== "" ? qsTr("Autre chose") : qsTr("Dire ce que c'est")
                            onClique: page.corriger(groupe.modelData)
                        }
                    }
                }
                Row {
                    spacing: 0.8 * Jetons.u
                    Repeater {
                        model: groupe.modelData.videos
                        // Un clic regarde la vidéo : le meilleur moyen de savoir ce qu'elle est.
                        Item {
                            id: video
                            required property var modelData
                            width: Math.min(11.5 * Jetons.u, (page.width - 9 * Jetons.u) / 3)
                            height: image.height + nomDuFichier.height + 0.35 * Jetons.u
                            activeFocusOnTab: true
                            Accessible.role: Accessible.Button
                            Accessible.name: Jetons.phrase(qsTr("Regarder %1"), modelData.nom)
                            Accessible.onPressAction: page.regarder(modelData.chemin)
                            Rectangle {
                                id: image
                                width: parent.width; height: width * 9 / 16
                                color: Jetons.surface2
                                Image { anchors.fill: parent; source: video.modelData.vignette; fillMode: Image.PreserveAspectCrop; asynchronous: true
                                        sourceSize.width: 25 * Jetons.u }
                                Rectangle { anchors.fill: parent; visible: video.activeFocus || survol.hovered; color: "transparent"
                                            border.width: 0.2 * Jetons.u; border.color: Jetons.crete }
                            }
                            Texte { id: nomDuFichier; anchors { top: image.bottom; topMargin: 0.35 * Jetons.u } width: parent.width
                                    color: video.activeFocus ? Jetons.crete : Jetons.texte2; taille: 0.87 * Jetons.u; text: video.modelData.nom }
                            HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
                            TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: page.regarder(video.modelData.chemin) }
                            Keys.onReturnPressed: page.regarder(modelData.chemin)
                            Keys.onEnterPressed: page.regarder(modelData.chemin)
                        }
                    }
                    Texte {
                        visible: groupe.autres > 0
                        anchors.verticalCenter: parent.verticalCenter
                        color: Jetons.texte2
                        text: groupe.autres > 1 ? qsTr("et %n autre(s)", "", groupe.autres) : qsTr("et une autre")
                    }
                }
            }
        }
    }
}
