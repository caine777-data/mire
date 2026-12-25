// En-tête de la grille du rayon Musique (audit designer 0.61, P3). À la racine du rayon : la rangée des stations
// maison, en tuiles basses comme les radios de la page Chaînes, puis le titre « Albums ». Dans un album ouvert :
// sa pochette, son artiste, son année, le nombre et la durée de ses morceaux, « Lire l'album » et « Mélanger ».
import QtQuick

Column {
    id: enTete
    required property var hote
    required property Item liste
    readonly property bool enAlbum: hote.albumOuvert !== ""
    readonly property var album: hote.albumDecrit
    property var stations: []
    property alias rangee: rangee                  // atteinte depuis la grille par Haut
    property alias boutonLireAlbum: boutonLireAlbum
    readonly property bool enMusique: hote.vue === "Musique"
    // L'en-tête existe dans tous les rayons, caché : sans cette garde, ouvrir Films composait les stations (0,4 s à 92 000 titres).
    function relire() { if (enMusique) stations = enAlbum ? [] : bibliotheque.stationsMusique() }
    // Au lancement aucun rayon n'est ouvert : composer les stations lirait tous les morceaux pour rien, au moment le
    // plus chargé. Le premier rayon ouvert change « nombre » et les fait composer.
    Component.onCompleted: if (modeleRayon.nombre > 0) relire()
    Connections { target: modeleRayon; function onNombreChanged() { enTete.relire() } }
    onEnAlbumChanged: relire()
    onEnMusiqueChanged: relire()         // deux rayons du même compte de titres ne changeraient pas « nombre »
    readonly property bool utile: enAlbum || stations.length > 0
    spacing: 0.6 * Jetons.u
    width: liste.width

    // --- Racine du rayon : les stations ---
    Titre { visible: !enTete.enAlbum && enTete.stations.length > 0; x: liste.retraitCarte; taille: 1.05 * Jetons.u; text: qsTr("Stations") }
    ListView {
        id: rangee
        visible: !enTete.enAlbum && enTete.stations.length > 0
        width: parent.width; height: 4.6 * Jetons.u
        orientation: ListView.Horizontal
        spacing: 0.8 * Jetons.u
        leftMargin: liste.retraitCarte
        clip: true
        keyNavigationEnabled: false
        model: enTete.stations
        delegate: Rectangle {
            id: tuile
            required property var modelData
            required property int index
            readonly property bool enFocus: ListView.isCurrentItem && rangee.activeFocus
            y: 0.3 * Jetons.u
            width: 15 * Jetons.u; height: 4 * Jetons.u
            color: enFocus ? Jetons.crete : survol.hovered ? Jetons.surface2 : Jetons.surface
            border.width: 1; border.color: enFocus ? Jetons.crete : Jetons.trait
            Accessible.role: Accessible.Button
            Accessible.name: Jetons.phrase(qsTr("Station %1, %2"), modelData.titre, modelData.ligne)
            Accessible.onPressAction: enTete.hote.ouvrirCarte(modelData.chemin, index)
            // Les barres de la station, au repos : la station ne joue pas encore.
            Row {
                x: 0.6 * Jetons.u; anchors.verticalCenter: parent.verticalCenter
                Repeater {
                    model: Jetons.rayons
                    Rectangle {
                        required property var modelData
                        required property int index
                        anchors.bottom: parent.bottom
                        width: 0.32 * Jetons.u; height: (0.8 + 0.25 * ((index + tuile.index * 3) % 5)) * Jetons.u
                        color: modelData.encre
                    }
                }
            }
            Column {
                x: 3.4 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 0.6 * Jetons.u
                Texte { width: parent.width; elide: Text.ElideRight; graisse: 600; text: tuile.modelData.titre; color: tuile.enFocus ? Jetons.fond : Jetons.texte }
                Texte { width: parent.width; elide: Text.ElideRight; taille: 0.8 * Jetons.u; text: tuile.modelData.ligne; color: tuile.enFocus ? Jetons.fond : Jetons.texte2 }
            }
            HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: enTete.hote.ouvrirCarte(tuile.modelData.chemin, tuile.index) }
        }
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Right) { event.accepted = true; if (currentIndex < count - 1) { currentIndex++; positionViewAtIndex(currentIndex, ListView.Contain) } }
            else if (event.key === Qt.Key_Left) { event.accepted = true; if (currentIndex > 0) { currentIndex--; positionViewAtIndex(currentIndex, ListView.Contain) } else enTete.hote.focusRail() }
            else if (event.key === Qt.Key_Down) { event.accepted = true; enTete.liste.currentIndex = Math.max(0, enTete.liste.currentIndex); rangee.focus = false; enTete.liste.forceActiveFocus() }
            else if (event.key === Qt.Key_Up) { event.accepted = true; enTete.hote.toucheVoisins(event, { haut: enTete.hote.monterDuContenu }) }
            else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { event.accepted = true; enTete.hote.ouvrirCarte(enTete.stations[currentIndex].chemin, currentIndex) }
        }
    }
    Titre { visible: !enTete.enAlbum && enTete.stations.length > 0 && liste.count > 0; x: liste.retraitCarte; topPadding: 0.6 * Jetons.u; taille: 1.05 * Jetons.u; text: qsTr("Albums") }

    // --- Album ouvert ---
    Row {
        visible: enTete.enAlbum
        x: liste.retraitCarte
        spacing: 1.6 * Jetons.u
        bottomPadding: 0.8 * Jetons.u
        Item {
            width: 9 * Jetons.u; height: width
            Rectangle { anchors.fill: parent; color: Jetons.surface2; visible: pochette.status !== Image.Ready }
            Titre { anchors.centerIn: parent; visible: pochette.status !== Image.Ready; taille: 3 * Jetons.u; text: (enTete.album.nom || "?").charAt(0).toUpperCase() }
            Image { id: pochette; anchors.fill: parent; source: enTete.album.vignette || ""; fillMode: Image.PreserveAspectCrop; asynchronous: true }
        }
        Column {
            spacing: 0.5 * Jetons.u
            Texte {
                color: Jetons.texte2
                text: [enTete.album.artiste || "", enTete.album.annee > 0 ? String(enTete.album.annee) : "",
                       enTete.album.nombre ? qsTr("%n morceau(x)", "", enTete.album.nombre) : "",
                       enTete.album.duree > 0 ? Jetons.dureeDite(enTete.album.duree) : ""].filter(t => t !== "").join(" · ")
            }
            Item { width: 1; height: 0.6 * Jetons.u }
            Row {
                spacing: 0.6 * Jetons.u
                Bouton { id: boutonLireAlbum; principal: true; encre: Jetons.rayon("Musique").encre; surEncre: Jetons.rayon("Musique").surEncre
                    texte: qsTr("Lire l'album"); onClique: enTete.hote.lireAlbum(false)
                    Keys.onPressed: event => enTete.hote.toucheVoisins(event, { droite: boutonMelanger, bas: enTete.hote.entrerContenu, haut: enTete.hote.monterDuContenu, gauche: enTete.hote.focusRail }) }
                Bouton { id: boutonMelanger; texte: qsTr("Mélanger"); onClique: enTete.hote.lireAlbum(true)
                    Keys.onPressed: event => enTete.hote.toucheVoisins(event, { gauche: boutonLireAlbum, bas: enTete.hote.entrerContenu, haut: enTete.hote.monterDuContenu }) }
            }
        }
    }
}
