// Carte d'un média : jaquette (ou le titre en lettres, voir SansAffiche.qml), jauge de reprise, légende.
import QtQuick
import QtQuick.Effects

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
    // Épisode montré hors de la page de sa série (accueil, recherche) : le nom de la série et « S2 É4 ». Vides sinon.
    required property string serie
    required property string repere
    required property string titreEpisode    // vide quand le fichier ne donne pas de titre à l'épisode (voir modeles.py)
    required property string sousTitreCourt  // « 53 ép. », pour le Canapé
    required property bool aVersions         // un film en plusieurs versions : son sous-titre le dit
    // Pour les lecteurs d'écran : la carte se dit par son titre, sa précision et son état.
    // Bouton, pas élément de liste : le lecteur d'écran annonce ainsi qu'on peut l'ouvrir.
    Accessible.role: Accessible.Button
    Accessible.onPressAction: ouvrir()
    Accessible.name: [serie || titre, estSaga ? qsTr("saga") : "", serie !== "" ? repere : sousTitre, serie !== "" ? titreEpisode : "", reste, vu ? qsTr("vu") : ""].filter(Boolean).join(", ")

    // Le temps restant d'un titre commencé : écrit sous la carte, et dit par le lecteur d'écran.
    readonly property string reste: avance > 0 ? Jetons.resteDit(duree * (1 - avance)) : ""

    property bool paysage: false
    property bool titreSurDeux: false       // au Bureau aussi, le titre peut prendre deux lignes (page d'une saga)
    // Un épisode pas encore commencé, quand le réglage le demande : son image, tirée de la vidéo, peut en dire trop.
    // La carte d'une série entière porte une jaquette, pas une image d'épisode : elle reste nette.
    readonly property bool surprise: Jetons.episodesFlous && rayon === "Séries" && genre === "video" && !vu && avance === 0
    readonly property int flouMax: 48
    // Films, épisodes et séries entières se montrent en affiche (2/3) ; musique et radios en carré.
    readonly property bool enAffiche: genre === "video" || genre === "serie" || genre === "saga"
    readonly property bool estSaga: genre === "saga"
    // Sans image du tout, pas « image encore en chargement » : sinon la légende sauterait à l'arrivée de chaque affiche.
    readonly property bool sansImage: vignette === "" || image.status === Image.Error
    // Une vidéo sans affiche écrit son titre dans la case ; la légende ne garde alors que la précision.
    readonly property bool enLettres: sansImage && enAffiche
    // « 1982 » ou « 1982 · 3 versions » : l'année passe dans la case, le reste demeure dans la légende.
    readonly property var millesime: enLettres && genre === "video" ? /^(\d{4})(?: · |$)/.exec(sousTitre) : null
    readonly property string precision: millesime ? sousTitre.slice(millesime[0].length) : sousTitre
    readonly property real partMiniMire: 0.4       // part de la case occupée par la mini-mire d'un morceau sans pochette
    readonly property real opaciteMiniMire: 0.35   // atténuée : elle habille la case, elle ne nomme aucun rayon
    property real largeur: 10 * Jetons.u
    // Dans une rangée qui mêle les formats (affiche, 16/9, carré), hauteur de la case commune : l'image s'y cale
    // en bas, et les légendes de toute la rangée tombent sur la même ligne. 0 : la carte prend la hauteur de son image.
    property real hauteurCase: 0
    property bool montrerEncre: true     // inutile dans la grille d'un seul rayon
    property bool enFocus: activeFocus
    readonly property real videAuDessus: jaquette.y      // place laissée au-dessus de l'image dans une rangée mêlée
    signal ouvrir()
    signal menu()

    width: largeur
    height: jaquette.y + jaquette.height + legende.height + 0.5 * Jetons.u
    scale: enFocus || survol.hovered ? Jetons.agrandissementCarte : 1
    z: scale > 1 ? 2 : 0
    Behavior on scale { enabled: !application.mouvementReduit; NumberAnimation { duration: 120 } }

    // Une saga se montre comme une pile d'affiches : deux tranches dépassent au-dessus de la première.
    Repeater {
        model: carte.estSaga ? 2 : 0
        Rectangle {
            required property int index
            readonly property real retrait: (index + 1) * 0.45 * Jetons.u
            x: retrait; y: jaquette.y - (index + 1) * 0.3 * Jetons.u
            width: carte.width - 2 * retrait; height: 0.3 * Jetons.u
            color: index === 0 ? Jetons.texte2 : Jetons.trait
        }
    }
    Rectangle {
        id: jaquette
        y: Math.max(0, carte.hauteurCase - height)
        width: parent.width
        height: carte.paysage ? width * 9 / 16 : carte.enAffiche ? width * 1.5 : width
        color: Jetons.surface2
        clip: true

        ImageCadree {
            id: image
            source: carte.vignette
            sourceSize.width: 480
            layer.enabled: carte.surprise
            layer.effect: MultiEffect { blurEnabled: true; blur: 1; blurMax: carte.flouMax }
        }
        Texte {
            Accessible.ignored: true
            visible: carte.surprise && image.visible
            anchors { left: parent.left; bottom: parent.bottom; margins: 0.6 * Jetons.u }
            color: Jetons.crete; graisse: 600; taille: (Jetons.canape ? 0.8 : 0.85) * Jetons.u; text: qsTr("Pas encore vu")
        }
        // Un morceau sans pochette : une mini-mire atténuée et l'initiale. Le titre est déjà écrit dessous,
        // le répéter dans une case carrée ne laissait que deux mots coupés.
        Row {
            id: miniMire
            visible: carte.sansImage && !carte.enAffiche
            width: parent.width
            height: parent.height * carte.partMiniMire
            opacity: carte.opaciteMiniMire
            Repeater {
                model: Jetons.rayons
                Rectangle {
                    required property var modelData
                    width: miniMire.width / Jetons.rayons.length
                    height: miniMire.height
                    color: modelData.encre
                }
            }
        }
        Titre {
            Accessible.ignored: true
            visible: miniMire.visible
            anchors { left: parent.left; right: parent.right; top: miniMire.bottom; bottom: parent.bottom }
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            text: carte.titre.trim().charAt(0).toUpperCase()
            color: Jetons.crete
            taille: 2.6 * Jetons.u
        }
        SansAffiche {
            objectName: "sansAffiche"
            anchors.fill: parent
            visible: carte.enLettres
            titre: carte.serie || carte.titre
            mention: carte.serie !== "" ? carte.repere : carte.millesime ? carte.millesime[1] : ""
            encre: Jetons.rayon(carte.rayon).encre
            couchee: carte.paysage
        }
        // Bandeau clair : la carte ouvre une saga, pas un film.
        Rectangle {
            visible: carte.estSaga
            anchors { top: parent.top; left: parent.left }
            width: motSaga.implicitWidth + 0.9 * Jetons.u; height: 1.5 * Jetons.u
            color: Jetons.crete
            Texte { id: motSaga; Accessible.ignored: true; anchors.centerIn: parent; text: qsTr("SAGA"); color: Jetons.fond; taille: 0.75 * Jetons.u; graisse: 700; font.letterSpacing: 0.08 * Jetons.u }
        }
        Rectangle {
            visible: carte.vu
            anchors { top: parent.top; right: parent.right; margins: 0.4 * Jetons.u }
            width: marque.implicitWidth + 0.7 * Jetons.u; height: 1.5 * Jetons.u
            color: Jetons.fond
            Texte { id: marque; Accessible.ignored: true; anchors.centerIn: parent; text: qsTr("Vu"); taille: 0.8 * Jetons.u; graisse: 600 }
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
            height: carte.montrerEncre && !carte.enLettres ? 0.3 * Jetons.u : 0
            color: Jetons.rayon(carte.rayon).encre
        }
    }
    Column {
        id: legende
        anchors { top: jaquette.bottom; topMargin: 0.5 * Jetons.u }
        width: parent.width
        // En Canapé, deux lignes : à trois mètres, un titre coupé se lit comme une faute.
        Texte {
            objectName: "legendeTitre"
            Accessible.ignored: true
            visible: !carte.enLettres
            width: parent.width; text: carte.serie !== "" ? carte.serie : Jetons.sansOrphelin(carte.titre); taille: (Jetons.canape ? 1 : 0.9) * Jetons.u
            wrapMode: Jetons.canape || carte.titreSurDeux ? Text.WordWrap : Text.NoWrap
            maximumLineCount: Jetons.canape || carte.titreSurDeux ? 2 : 1
        }
        Texte {
            objectName: "legendePrecision"
            id: lignePrecise
            fontSizeMode: carte.genre === "serie" ? Text.HorizontalFit : Text.FixedSize; minimumPixelSize: 0.85 * taille
            // « 53 épisodes » s'abrège aussi quand la ligne entière ne tient pas sous la carte.
            TextMetrics { id: ligneEntiere; font: lignePrecise.font; text: carte.sousTitre }
            Accessible.ignored: true
            width: parent.width
            color: Jetons.texte2
            taille: (Jetons.canape ? 1 : 0.87) * Jetons.u
            text: carte.serie !== "" ? [carte.enLettres ? "" : carte.repere, carte.titreEpisode, carte.reste || (carte.duree > 0 ? Jetons.dureeDite(carte.duree) : "")].filter(Boolean).join(" · ")
                : carte.reste !== "" ? carte.reste
                // Un film à versions dit « 3 versions » sans durée : chaque version a la sienne, et la ligne se coupait.
                // Un album dit son artiste ; sa durée, en plus, faisait couper les deux. En Canapé, « 53 épisodes » s'abrège pour la même raison.
                : carte.genre === "album" ? carte.sousTitre
                : carte.genre === "serie" && (Jetons.canape || ligneEntiere.advanceWidth > width) ? carte.sousTitreCourt
                : carte.duree > 0 && !carte.aVersions ? [carte.precision, Jetons.dureeDite(carte.duree)].filter(Boolean).join(" · ")
                : carte.precision
        }
    }
    Rectangle {
        // Le contour de focus serre l'image et sa légende, pas le vide laissé au-dessus dans une rangée mêlée.
        anchors { fill: parent; margins: -Jetons.contourCarte; topMargin: jaquette.y - Jetons.contourCarte }
        color: "transparent"
        border.width: 0.2 * Jetons.u
        border.color: Jetons.crete
        visible: carte.enFocus
    }

    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
    // Appui long : le même cartouche que le clic droit, pour un écran tactile.
    TapHandler { onTapped: carte.ouvrir(); onLongPressed: carte.menu() }
    TapHandler { acceptedButtons: Qt.RightButton; onTapped: carte.menu() }

    // Glisser une carte vers une playlist : le volet des playlists apparaît pendant le geste.
    Drag.active: glisser.active
    Drag.dragType: Drag.Automatic
    Drag.supportedActions: Qt.CopyAction
    Drag.mimeData: ({ "text/plain": carte.chemin })
    Drag.onDragFinished: Jetons.glisse = false
    DragHandler {
        id: glisser
        // Une série entière, un album ou une station ne vont pas dans une playlist : les déposer créait une playlist vide.
        // Ni en profil enfant : glisser vers une playlist contournerait le menu, qui ne l'offre plus.
        enabled: !["serie", "saga", "album", "station"].includes(carte.genre) && !Jetons.lectureSeule
        target: null
        onActiveChanged: {
            if (active) carte.grabToImage(resultat => carte.Drag.imageSource = resultat.url, Qt.size(carte.width / 2, carte.height / 2))
            Jetons.glisse = active
        }
    }
}
