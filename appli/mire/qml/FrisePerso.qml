// Frise du rayon Vidéos perso : les années, leurs mois le long d'un filet, et les clips d'un même jour
// réunis en un « moment » qui se lit d'une traite. Les données viennent de moments.py (bibliotheque.frisePerso).
// Un moment de plusieurs clips s'ouvre sous son mois ; un clip seul se lit au clic.
import QtQuick

Item {
    id: frise
    property var donnees: ({ lignes: [], ceJour: ({}) })
    property real marge: 0
    property string ouvert: ""          // clé (AAAA-MM-JJ) du moment ouvert, vide si aucun
    property Item dernierFocus: null    // où reposer le focus au retour d'une lecture
    readonly property bool aLeFocus: dernierFocus !== null && dernierFocus.activeFocus
    // L'en-tête du rayon s'efface en Canapé quand on descend (voir PageRayon.enTeteRetire), et les filtres avec lui.
    // « descendue » suit la carte choisie, pas le défilement : la frise s'agrandit quand l'en-tête part, donc défile
    // moins, et un seuil sur le défilement ferait battre l'en-tête.
    property real retrait: 0
    property bool descendue: false
    property string anneeChoisie: ""
    onDernierFocusChanged: {
        if (!dernierFocus) return
        const y = dernierFocus.mapToItem(liste.contentItem, 0, 0).y
        // Au-dessus d'une hauteur d'image, il n'y a que « Ce jour-là » ou la première rangée de la première année.
        descendue = y - liste.originY > largeurMoment * 9 / 16
        let rang = liste.indexAt(liste.width / 2, y)
        while (rang > 0 && donnees.lignes[rang].type !== "annee") rang--
        anneeChoisie = rang >= 0 ? donnees.lignes[rang].titre : ""
    }
    function revenirAuDebut() {
        dernierFocus = null
        liste.positionViewAtBeginning()
        entrer()
    }
    readonly property color encre: Jetons.rayon("Vidéos perso").encre
    readonly property real largeurMoment: (Jetons.canape ? 15 : 13) * Jetons.u
    readonly property real largeurClip: (Jetons.canape ? 11 : 9) * Jetons.u
    readonly property real largeurMois: (Jetons.canape ? 6 : 7) * Jetons.u
    readonly property real petit: (Jetons.canape ? 0.95 : 0.85) * Jetons.u
    readonly property int imagesMosaique: 3
    signal lire(var chemins, int rang)
    // Étiquettes : les filtres au-dessus de la frise, et la demande d'étiqueter des vidéos (le volet est à la fenêtre).
    property var filtres: []            // [{ nom, nombre }] : les étiquettes en usage dans le rayon
    property string filtre: ""          // "" : tout ; sinon un nom d'étiquette, ou la valeur « sans étiquette »
    property string sansEtiquette: ""   // la valeur de filtre « sans étiquette », donnée par la bibliothèque
    signal etiqueter(var chemins, string titre)
    function titreDe(moment) { return moment.date + " · " + nombreDit(moment.clips.length) }
    // Touche Menu (ou M) et clic droit : étiqueter ce qui est sous la main, y compris un moment d'une seule vidéo, qui ne s'ouvre pas.
    function toucheMenu(event, chemins, titre) {
        if (event.key !== Qt.Key_Menu && event.key !== Qt.Key_M) return
        etiqueter(chemins, titre)
        event.accepted = true
    }

    function chemins(moment) { return moment.clips.map(c => c.chemin) }
    function nombreDit(n) { return qsTr("%n vidéo(s)", "", n) }
    // Nouvelles données : la liste repart de zéro, on la remet donc où elle était (en haut, bandeau compris, la première fois).
    function charger(nouvelles) {
        const descente = liste.contentY - liste.originY
        donnees = nouvelles
        Qt.callLater(() => { if (descente > 0) liste.contentY = liste.originY + descente; else liste.positionViewAtBeginning() })
    }
    function activer(moment) {
        if (moment.clips.length === 1) lire(chemins(moment), 0)
        else ouvert = ouvert === moment.cle ? "" : moment.cle
    }
    // Télécommande : le focus revient où il était, sinon sur « Ce jour-là » ou le premier moment.
    function entrer() {
        if (dernierFocus && dernierFocus.visible) { dernierFocus.forceActiveFocus(); return }
        if (liste.headerItem && liste.headerItem.boutonCeJour.visible) liste.headerItem.boutonCeJour.forceActiveFocus()
        else if (liste.count > 0) { liste.positionViewAtBeginning(); Qt.callLater(() => { if (liste.premiereCarte) liste.premiereCarte.forceActiveFocus() }) }
    }

    // Image d'un clip, ou aplat tant que la sonde ne l'a pas saisie.
    component Vignette: Rectangle {
        property string source
        color: Jetons.surface2
        clip: true
        Image { anchors.fill: parent; source: parent.source; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 480; visible: status === Image.Ready }
    }
    // Cadre de focus commun aux cartes de la frise.
    component Cadre: Rectangle {
        anchors.fill: parent
        anchors.margins: -0.3 * Jetons.u
        color: "transparent"
        border.width: 0.2 * Jetons.u
        border.color: Jetons.crete
    }

    // Filtres par étiquette : absents tant qu'aucune étiquette n'existe, pour ne pas montrer une barre vide.
    ListView {
        id: barreFiltres
        readonly property var choix: [{ nom: qsTr("Toutes"), valeur: "" }].concat(frise.filtres.map(e => ({ nom: e.nom, valeur: e.nom })),
                                                                             [{ nom: qsTr("Sans étiquette"), valeur: frise.sansEtiquette }])
        visible: frise.filtres.length > 0
        enabled: frise.retrait === 0
        opacity: Math.max(0, 1 - 1.6 * frise.retrait); transform: Translate { y: -frise.retrait * (barreFiltres.height + Jetons.u) }
        anchors { left: parent.left; right: parent.right; top: parent.top; rightMargin: frise.marge }
        height: visible ? 2.9 * Jetons.u : 0
        orientation: ListView.Horizontal
        spacing: 0.5 * Jetons.u
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        keyNavigationEnabled: false
        model: choix
        delegate: Bouton {
            required property var modelData
            required property int index
            retenu: frise.filtre === modelData.valeur
            texte: modelData.nom
            onClique: frise.filtre = modelData.valeur
            onActiveFocusChanged: if (activeFocus) barreFiltres.positionViewAtIndex(index, ListView.Contain)
        }
    }
    Texte {
        visible: frise.filtre !== "" && frise.donnees.lignes.length === 0
        anchors { top: barreFiltres.bottom; topMargin: 1.5 * Jetons.u }
        color: Jetons.texte2
        text: qsTr("Aucune vidéo ne correspond à ce filtre.")
    }

    ListView {
        id: liste
        property Item premiereCarte: null
        anchors { fill: parent; topMargin: barreFiltres.visible ? (1 - frise.retrait) * (barreFiltres.height + Jetons.u) : 0 }
        clip: true
        // Assez de marge hors écran pour que les flèches trouvent la ligne voisine déjà construite.
        cacheBuffer: Math.max(0, height * 2)
        model: frise.donnees.lignes
        boundsBehavior: Flickable.StopAtBounds
        // Les flèches sont menées par la fenêtre, de carte en carte : sans cela la liste les prend pour passer de ligne en ligne.
        keyNavigationEnabled: false

        // « Ce jour-là » : le moment d'une année passée le plus proche de la date du jour. L'anneau blanc est celui de la barre de lecture.
        header: Item {
            readonly property var moment: frise.donnees.ceJour
            readonly property bool present: moment.cle !== undefined
            property alias boutonCeJour: boutonCeJour
            width: liste.width
            height: present ? bandeau.height + 1.2 * Jetons.u : 0
            Rectangle {
                id: bandeau
                visible: parent.present
                width: parent.width - frise.marge
                height: frise.largeurClip * 9 / 16 + 2 * Jetons.u
                color: "transparent"
                border.width: 1
                border.color: Jetons.trait
                Rectangle {
                    id: anneau
                    anchors { left: parent.left; leftMargin: 1.2 * Jetons.u; verticalCenter: parent.verticalCenter }
                    width: 1.3 * Jetons.u; height: width; radius: width / 2
                    color: "transparent"
                    border.width: 0.25 * Jetons.u
                    border.color: Jetons.crete
                }
                Vignette {
                    id: imageCeJour
                    anchors { left: anneau.right; leftMargin: 1.2 * Jetons.u; verticalCenter: parent.verticalCenter }
                    width: frise.largeurClip; height: width * 9 / 16
                    source: parent.parent.present ? parent.parent.moment.clips[0].vignette : ""
                }
                Column {
                    anchors { left: imageCeJour.right; right: boutonCeJour.left; margins: 1.2 * Jetons.u; verticalCenter: parent.verticalCenter }
                    spacing: 0.2 * Jetons.u
                    Texte { width: parent.width; text: bandeau.parent.moment.phrase || ""; graisse: 600 }
                    Texte {
                        width: parent.width; color: Jetons.texte2; taille: frise.petit
                        text: bandeau.parent.present ? bandeau.parent.moment.date + " · " + frise.nombreDit(bandeau.parent.moment.clips.length)
                                                       + " · " + Jetons.dureeDite(bandeau.parent.moment.duree) : ""
                    }
                }
                Bouton {
                    id: boutonCeJour
                    anchors { right: parent.right; rightMargin: 1.2 * Jetons.u; verticalCenter: parent.verticalCenter }
                    principal: true; encre: frise.encre
                    texte: qsTr("Lire")
                    onClique: frise.lire(frise.chemins(bandeau.parent.moment), 0)
                    onActiveFocusChanged: if (activeFocus) frise.dernierFocus = boutonCeJour
                }
            }
        }

        delegate: Item {
            id: ligne
            required property var modelData
            required property int index
            readonly property bool estAnnee: modelData.type === "annee"
            width: liste.width
            height: estAnnee ? annee.height + 1.2 * Jetons.u : mois.height

            // --- Une année : son nom, le compte et la durée de ses vidéos ---
            Row {
                id: annee
                visible: ligne.estAnnee
                spacing: Jetons.u
                topPadding: 0.6 * Jetons.u
                Titre { id: titreAnnee; text: ligne.estAnnee ? ligne.modelData.titre : ""; taille: 1.6 * Jetons.u }
                Texte {
                    anchors.baseline: titreAnnee.baseline; color: Jetons.texte2; taille: frise.petit
                    text: ligne.estAnnee ? frise.nombreDit(ligne.modelData.nombre) + " · " + Jetons.dureeDite(ligne.modelData.duree) : ""
                }
            }

            // --- Un mois : son nom à gauche du filet, ses moments à droite, puis le moment ouvert ---
            Item {
                id: mois
                visible: !ligne.estAnnee
                width: parent.width - frise.marge
                height: contenu.height + 2 * Jetons.u
                readonly property var moments: ligne.estAnnee ? [] : ligne.modelData.moments
                readonly property var momentOuvert: moments.find(m => m.cle === frise.ouvert && frise.ouvert !== "") || null
                Titre { width: frise.largeurMois - Jetons.u; text: ligne.estAnnee ? "" : ligne.modelData.nom; taille: 0.78 * Jetons.u; graisse: 600; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 0.55 * Jetons.u; topPadding: 0.1 * Jetons.u }
                Rectangle { id: filet; x: frise.largeurMois; width: 1; height: parent.height; color: Jetons.trait }
                // Le carré à l'encre du rayon marque le mois sur le filet.
                Rectangle { x: filet.x - width / 2; y: 0.3 * Jetons.u; width: 0.62 * Jetons.u; height: width; color: frise.encre }
                Column {
                    id: contenu
                    x: frise.largeurMois + 1.6 * Jetons.u
                    width: parent.width - x
                    spacing: 1.2 * Jetons.u
                    Flow {
                        width: parent.width
                        spacing: Jetons.u
                        Repeater {
                            model: mois.moments
                            // Un moment : la mosaïque de ses premiers clips et leur nombre ; un clip seul garde une image simple.
                            Item {
                                id: carte
                                required property var modelData
                                required property int index
                                readonly property var clips: modelData.clips
                                // Pour les lecteurs d'écran : le jour du moment et son nombre de vidéos.
                                Accessible.role: Accessible.Button
                                Accessible.name: frise.titreDe(modelData)
                                Accessible.onPressAction: frise.activer(modelData)
                                readonly property bool plusieurs: clips.length > 1
                                readonly property bool estOuvert: frise.ouvert === modelData.cle && plusieurs
                                width: frise.largeurMoment
                                height: mosaique.height + legende.height + 0.5 * Jetons.u
                                activeFocusOnTab: true
                                Component.onCompleted: if (ligne.index <= 1 && index === 0) liste.premiereCarte = carte
                                onActiveFocusChanged: if (activeFocus) frise.dernierFocus = carte
                                Keys.onReturnPressed: frise.activer(modelData)
                                Keys.onEnterPressed: frise.activer(modelData)
                                Keys.onPressed: event => frise.toucheMenu(event, frise.chemins(modelData), frise.titreDe(modelData))
                                Item {
                                    id: mosaique
                                    width: parent.width
                                    height: width * 9 / 16
                                    readonly property real ecart: 2
                                    readonly property real grande: carte.plusieurs ? Math.round(width * 2 / 3) : width
                                    Vignette { width: mosaique.grande; height: parent.height; source: carte.clips[0].vignette }
                                    Vignette {
                                        visible: carte.plusieurs
                                        x: mosaique.grande + mosaique.ecart; width: parent.width - x
                                        height: carte.clips.length >= frise.imagesMosaique ? (parent.height - mosaique.ecart) / 2 : parent.height
                                        source: carte.plusieurs ? carte.clips[1].vignette : ""
                                    }
                                    Vignette {
                                        visible: carte.clips.length >= frise.imagesMosaique
                                        x: mosaique.grande + mosaique.ecart; width: parent.width - x
                                        y: (parent.height + mosaique.ecart) / 2; height: (parent.height - mosaique.ecart) / 2
                                        source: visible ? carte.clips[2].vignette : ""
                                    }
                                    Rectangle {
                                        visible: carte.plusieurs
                                        anchors { left: parent.left; bottom: parent.bottom }
                                        width: compte.implicitWidth + Jetons.u; height: compte.implicitHeight + 0.3 * Jetons.u
                                        color: frise.encre
                                        Texte { Accessible.ignored: true; id: compte; anchors.centerIn: parent; text: frise.nombreDit(carte.clips.length); color: Jetons.fond; graisse: 700; taille: frise.petit }
                                    }
                                    Cadre { visible: carte.activeFocus || carte.estOuvert }
                                }
                                Column {
                                    id: legende
                                    anchors { top: mosaique.bottom; topMargin: 0.5 * Jetons.u }
                                    width: parent.width
                                    Texte { Accessible.ignored: true; width: parent.width; text: carte.modelData.jour; graisse: 600 }
                                    Texte { Accessible.ignored: true; width: parent.width; color: Jetons.texte2; taille: frise.petit; text: Jetons.dureeDite(carte.modelData.duree) + (carte.modelData.etiquettes.length ? " · " + carte.modelData.etiquettes.join(", ") : "") }
                                }
                                HoverHandler { cursorShape: Qt.PointingHandCursor }
                                TapHandler { onTapped: frise.activer(carte.modelData) }
                                TapHandler { acceptedButtons: Qt.RightButton; onTapped: frise.etiqueter(frise.chemins(carte.modelData), frise.titreDe(carte.modelData)) }
                            }
                        }
                    }
                    // Le moment ouvert : sur toute la largeur du mois, la frise reste sous les yeux.
                    Rectangle {
                        id: detail
                        visible: mois.momentOuvert !== null
                        width: parent.width
                        height: visible ? interieur.height + 2 * Jetons.u : 0
                        color: "transparent"
                        border.width: 1
                        border.color: Jetons.trait
                        Rectangle { width: 0.3 * Jetons.u; height: parent.height; color: frise.encre }
                        Column {
                            id: interieur
                            x: 1.5 * Jetons.u; y: Jetons.u
                            width: parent.width - 2.7 * Jetons.u
                            spacing: Jetons.u
                            Item {
                                width: parent.width
                                height: boutonTraite.height
                                Column {
                                    anchors { left: parent.left; right: boutonEtiquettes.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                                    Texte { width: parent.width; graisse: 600; text: detail.visible ? mois.momentOuvert.date : "" }
                                    Texte {
                                        width: parent.width; color: Jetons.texte2; taille: frise.petit
                                        text: detail.visible ? Jetons.phrase(qsTr("de %1 à %2"), mois.momentOuvert.debut, mois.momentOuvert.fin) + " · " + frise.nombreDit(mois.momentOuvert.clips.length)
                                              + (mois.momentOuvert.etiquettes.length ? " · " + mois.momentOuvert.etiquettes.join(", ") : "") : ""
                                    }
                                }
                                Bouton {
                                    id: boutonEtiquettes
                                    anchors { right: boutonTraite.left; rightMargin: 0.6 * Jetons.u }
                                    texte: qsTr("Étiquettes")
                                    onClique: frise.etiqueter(frise.chemins(mois.momentOuvert), frise.titreDe(mois.momentOuvert))
                                    onActiveFocusChanged: if (activeFocus) frise.dernierFocus = boutonEtiquettes
                                }
                                Bouton {
                                    id: boutonTraite
                                    anchors.right: parent.right
                                    principal: true; encre: frise.encre
                                    texte: detail.visible ? Jetons.phrase(qsTr("Lire d'une traite · %1"), Jetons.dureeDite(mois.momentOuvert.duree)) : ""
                                    onClique: frise.lire(frise.chemins(mois.momentOuvert), 0)
                                    onActiveFocusChanged: if (activeFocus) frise.dernierFocus = boutonTraite
                                }
                            }
                            Flow {
                                width: parent.width
                                spacing: Jetons.u
                                Repeater {
                                    model: detail.visible ? mois.momentOuvert.clips : []
                                    // Un clip du moment : son heure de tournage. La lecture part de lui et va au bout du moment.
                                    Item {
                                        id: unClip
                                        required property var modelData
                                        required property int index
                                        width: frise.largeurClip
                                        height: imageClip.height + legendeClip.height + 0.4 * Jetons.u
                                        activeFocusOnTab: true
                                        function lancer() { frise.lire(frise.chemins(mois.momentOuvert), index) }
                                        Accessible.role: Accessible.Button
                                        Accessible.name: titreClip
                                        Accessible.onPressAction: lancer()
                                        onActiveFocusChanged: if (activeFocus) frise.dernierFocus = unClip
                                        Keys.onReturnPressed: lancer()
                                        Keys.onEnterPressed: lancer()
                                        readonly property string titreClip: mois.momentOuvert ? mois.momentOuvert.date + (modelData.heure ? ", " + modelData.heure : "") : ""
                                        Keys.onPressed: event => frise.toucheMenu(event, [modelData.chemin], titreClip)
                                        Vignette { id: imageClip; width: parent.width; height: width * 9 / 16; source: unClip.modelData.vignette }
                                        // Hors de la vignette, qui rogne ce qui dépasse d'elle.
                                        Item { anchors.fill: imageClip; Cadre { visible: unClip.activeFocus } }
                                        Column {
                                            id: legendeClip
                                            anchors { top: imageClip.bottom; topMargin: 0.4 * Jetons.u }
                                            width: parent.width
                                            Texte { Accessible.ignored: true; width: parent.width; text: unClip.modelData.heure || unClip.modelData.titre; graisse: 600 }
                                            Texte { Accessible.ignored: true; width: parent.width; color: Jetons.texte2; taille: frise.petit; text: Jetons.dureeDite(unClip.modelData.duree) + (unClip.modelData.etiquettes.length ? " · " + unClip.modelData.etiquettes.join(", ") : "") }
                                        }
                                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                                        TapHandler { onTapped: unClip.lancer() }
                                        TapHandler { acceptedButtons: Qt.RightButton; onTapped: frise.etiqueter([unClip.modelData.chemin], unClip.titreClip) }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
