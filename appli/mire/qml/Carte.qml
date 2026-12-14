// Carte d'un média : jaquette (ou aplat avec le titre), jauge de reprise, légende.
import QtQuick

Item {
    id: carte
    required property string chemin
    required property string titre
    required property string sousTitre
    required property string rayon
    required property string genre
    required property real avance
    required property bool vu
    required property string vignette
    required property real duree
    required property int index
    // Pour les lecteurs d'écran : la carte se dit par son titre, sa précision et son état.
    // Bouton, pas élément de liste : le lecteur d'écran annonce ainsi qu'on peut l'ouvrir.
    Accessible.role: Accessible.Button
    Accessible.onPressAction: ouvrir()
    Accessible.name: [titre, sousTitre, vu ? "vu" : ""].filter(Boolean).join(", ")

    property bool paysage: false
    property real largeur: 10 * Jetons.u
    property bool montrerEncre: true     // inutile dans la grille d'un seul rayon
    property bool enFocus: activeFocus
    signal ouvrir()
    signal menu()

    width: largeur
    height: jaquette.height + legende.height + 0.5 * Jetons.u
    scale: enFocus || survol.hovered ? 1.05 : 1
    z: scale > 1 ? 2 : 0
    Behavior on scale { enabled: !application.mouvementReduit; NumberAnimation { duration: 120 } }

    Rectangle {
        id: jaquette
        width: parent.width
        height: carte.paysage ? width * 9 / 16 : carte.genre !== "video" ? width : width * 1.5
        color: Jetons.surface2
        clip: true

        Image {
            id: image
            anchors.fill: parent
            source: carte.vignette
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            sourceSize.width: 480
            visible: status === Image.Ready
        }
        // Sans image, le titre tient lieu de jaquette.
        Titre {
            visible: !image.visible
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 0.7 * Jetons.u; bottomMargin: 1.1 * Jetons.u }
            text: carte.titre
            wrapMode: Text.WordWrap
            maximumLineCount: 4
            taille: 0.95 * Jetons.u
        }
        Rectangle {
            visible: carte.vu
            anchors { top: parent.top; right: parent.right; margins: 0.4 * Jetons.u }
            width: marque.implicitWidth + 0.7 * Jetons.u; height: 1.5 * Jetons.u
            color: Jetons.fond
            Texte { id: marque; anchors.centerIn: parent; text: "Vu"; taille: 0.8 * Jetons.u; graisse: 600 }
        }
        // Jauge de reprise : blanc de crête, sur sa propre piste sombre.
        Rectangle {
            visible: carte.avance > 0
            anchors { left: parent.left; right: parent.right; bottom: encre.top }
            height: 0.3 * Jetons.u
            color: "#99000000"
            Rectangle { width: parent.width * carte.avance; height: parent.height; color: Jetons.crete }
        }
        Rectangle {
            id: encre
            anchors.bottom: parent.bottom
            width: parent.width
            height: carte.montrerEncre ? 0.3 * Jetons.u : 0
            color: Jetons.rayon(carte.rayon).encre
        }
    }
    Column {
        id: legende
        anchors { top: jaquette.bottom; topMargin: 0.5 * Jetons.u }
        width: parent.width
        // En Canapé, deux lignes : à trois mètres, un titre coupé se lit comme une faute.
        Texte {
            width: parent.width; text: carte.titre; taille: (Jetons.canape ? 1 : 0.9) * Jetons.u
            wrapMode: Jetons.canape ? Text.WordWrap : Text.NoWrap
            maximumLineCount: Jetons.canape ? 2 : 1
        }
        Texte {
            width: parent.width
            color: Jetons.texte2
            taille: (Jetons.canape ? 1 : 0.87) * Jetons.u
            text: carte.avance > 0 ? "reste " + Jetons.duree(carte.duree * (1 - carte.avance))
                : carte.duree > 0 ? [carte.sousTitre, Jetons.duree(carte.duree)].filter(Boolean).join(" · ") : carte.sousTitre
        }
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: -0.35 * Jetons.u
        color: "transparent"
        border.width: 0.2 * Jetons.u
        border.color: Jetons.crete
        visible: carte.enFocus
    }

    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: carte.ouvrir() }
    TapHandler { acceptedButtons: Qt.RightButton; onTapped: carte.menu() }

    // Glisser une carte vers une playlist : le volet des playlists apparaît pendant le geste.
    Drag.active: glisser.active
    Drag.dragType: Drag.Automatic
    Drag.supportedActions: Qt.CopyAction
    Drag.mimeData: ({ "text/plain": carte.chemin })
    Drag.onDragFinished: Jetons.glisse = false
    DragHandler {
        id: glisser
        target: null
        onActiveChanged: {
            if (active) carte.grabToImage(resultat => carte.Drag.imageSource = resultat.url, Qt.size(carte.width / 2, carte.height / 2))
            Jetons.glisse = active
        }
    }
}
