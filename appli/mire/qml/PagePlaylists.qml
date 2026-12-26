// Page des playlists, sortie de Principal.qml : la colonne des playlists (et des extraits), puis à droite la playlist choisie
// (phrase d'une playlist par règles, actions, liste des titres ou des extraits).
// Elle attend dans « hote » la fenêtre principale (id « fenetre ») et la barre d'outils, sous laquelle elle se place. Le menu des
// choix d'une règle est exposé par alias : la fenêtre le ferme au retour de la télécommande et le teste dans ses raccourcis.
import QtQuick
import QtQuick.Controls.Basic
import Mire

Item {
    required property var hote
    required property Item barreOutils
    property alias menuRegle: menuRegle
    id: vuePlaylists
    Keys.onPressed: event => hote.toucheSpatiale(event, vuePlaylists, hote.focusRail)
    property int choisie: 0
    property string nomChoisie: ""
    // Playlist par règles : sa phrase, morceau par morceau ; vide pour une playlist manuelle.
    property var phrase: []
    property string critereEnMain: ""
    readonly property bool parRegles: phrase.length > 0
    // Un profil enfant lit les playlists sans y toucher ; une playlist par règles choisit seule ses titres.
    readonly property bool modifiable: !parRegles && !Jetons.lectureSeule
    // Les extraits se rangent ici, sous une ligne à part : ce ne sont pas des titres, on ne les mêle pas aux playlists.
    readonly property int cleExtraits: -1
    readonly property bool surExtraits: choisie === cleExtraits
    property var extraits: bibliotheque.extraits()
    function relireExtraits() { extraits = bibliotheque.extraits(); if (surExtraits && extraits.length === 0) choisie = 0 }
    Connections { target: bibliotheque; function onExtraitsChanged() { vuePlaylists.relireExtraits() } function onParcoursFini() { vuePlaylists.relireExtraits() } }
    function relirePhrase() { phrase = choisie > 0 ? bibliotheque.phrasePlaylist(choisie) : [] }
    onChoisieChanged: { renommage = false; refus = ""; aConfirmer = false; relirePhrase(); Qt.callLater(montrerLaChoisie) }
    Connections { target: bibliotheque; function onPlaylistChanged() { vuePlaylists.relirePhrase() } function onEtiquettesChanged() { vuePlaylists.relirePhrase() } }
    // Ni playlist ni extrait : pas de colonne, la mire porte le champ du nom et les deux créations
    // (audit designer 0.61, I11 : le même mot trois fois et la même action deux fois).
    readonly property bool vide: listePlaylists.count === 0 && extraits.length === 0
    function creer(parRegles) {
        const champ = vide ? nomDansLaMire : nomPlaylist
        const nom = champ.text.trim() || qsTr("Nouvelle playlist")
        choisie = parRegles ? bibliotheque.creerPlaylistParRegles(nom) : bibliotheque.creerPlaylist(nom)
        nomChoisie = nom
        champ.text = ""
    }
    // --- Renommer, supprimer ---
    property bool renommage: false
    property string refus: ""
    property bool aConfirmer: false     // « Supprimer » attend un second appui
    readonly property int delaiConfirmationMs: 6000     // comme pour retirer une source, dans les réglages
    Timer { id: finConfirmation; interval: vuePlaylists.delaiConfirmationMs; onTriggered: vuePlaylists.aConfirmer = false }
    onVisibleChanged: if (!visible) { renommage = false; aConfirmer = false } else Qt.callLater(ouvrirLaPremiere)
    // Une playlist créée se range à sa place dans l'ordre des noms, peut-être hors de la partie visible de la colonne.
    function montrerLaChoisie() {
        lignesColonne.forceLayout()     // une ligne neuve n'a sa place qu'à l'image suivante
        for (let rang = 0; rang < listePlaylists.count; rang++) {
            const ligne = listePlaylists.itemAt(rang)
            if (ligne && ligne.identifiant === choisie) { hote.montrerEntier(ligne); return }
        }
    }
    // La page s'ouvrait sur une moitié vide : la première ligne de la colonne s'ouvre avec elle.
    function ouvrirLaPremiere() {
        if (!visible || choisie !== 0) return
        if (listePlaylists.count > 0) listePlaylists.itemAt(0).ouvrir(); else if (extraits.length > 0) ligneExtraits.ouvrir()
    }
    function finirRenommage() { renommage = false; refus = ""; boutonRenommer.forceActiveFocus() }
    function renommer() {
        refus = bibliotheque.renommerPlaylist(choisie, champNom.text)
        if (refus !== "") { champNom.forceActiveFocus(); return }
        nomChoisie = champNom.text.trim().replace(/\s+/g, " ")
        finirRenommage()
    }
    function supprimer() {
        if (!aConfirmer) { aConfirmer = true; finConfirmation.restart(); return }
        const retiree = choisie
        aConfirmer = false
        choisie = 0
        bibliotheque.supprimerPlaylist(retiree)
        Qt.callLater(hote.rendreFocusALaPage)
    }
    // --- Lignes en Canapé : pas de boutons (ils cachaient les titres). OK lit à partir de la ligne, Menu ouvre son cartouche. ---
    function focusLigne(liste, rang) {
        if (liste.count === 0) { hote.rendreFocusALaPage(); return }
        const place = Math.max(0, Math.min(rang, liste.count - 1))
        liste.positionViewAtIndex(place, ListView.Contain)
        const ligne = liste.itemAtIndex(place)
        if (ligne) ligne.forceActiveFocus(); else hote.rendreFocusALaPage()
    }
    function lireDepuis(rang) { hote.lire(bibliotheque.cheminsPlaylist(), rang) }
    // Déplacer : la ligne prise en main suit haut et bas ; rien n'est écrit avant OK, Retour la rend à sa place.
    property int rangEnMain: -1
    property int rangDeDepart: -1
    readonly property bool enDeplacement: rangEnMain >= 0
    // La liste relue entre-temps (synchronisation, fichier arrivé) : il n'y a plus rien en main, sinon Retour resterait pris.
    Connections { target: modeleElements; function onModelReset() { vuePlaylists.rangEnMain = -1 } }
    function prendreEnMain(rang) { focusLigne(listeElements, rang); rangDeDepart = rang; rangEnMain = rang }
    function deplacerEnMain(pas) {
        const vers = rangEnMain + pas
        if (vers < 0 || vers >= listeElements.count) return
        const depuis = rangEnMain
        rangEnMain = vers
        bibliotheque.glisserElement(depuis, vers)
        listeElements.positionViewAtIndex(vers, ListView.Contain)
    }
    function poser() {
        const rang = rangEnMain, bouge = rang !== rangDeDepart
        rangEnMain = -1
        if (bouge) bibliotheque.poserElements()
        Qt.callLater(focusLigne, listeElements, rang)
    }
    // Au Bureau, un clic sur un pictogramme de la ligne ne doit pas la lire aussi : les deux TapHandler voient le même appui.
    function surActions(actions, ligne, point) {
        if (!actions.visible) return false
        const ici = actions.mapFromItem(ligne, point.position.x, point.position.y)
        return actions.contains(ici)
    }
    // Ranger à la souris par la poignée : la ligne suit le pointeur dans la liste seulement, la base n'est écrite qu'au lâcher.
    property int rangGlisse: -1
    property bool glisseABouge: false
    function glisserVers(rang, positionScene) {
        if (rangGlisse < 0) { rangGlisse = rang; glisseABouge = false }
        const ici = listeElements.mapFromItem(null, positionScene.x, positionScene.y)
        const vers = listeElements.indexAt(Jetons.u, ici.y + listeElements.contentY)
        if (vers < 0 || vers === rangGlisse) return
        bibliotheque.glisserElement(rangGlisse, vers)
        rangGlisse = vers; glisseABouge = true
    }
    function lacher() {
        if (glisseABouge) bibliotheque.poserElements()
        rangGlisse = -1; glisseABouge = false
    }
    function annulerDeplacement() {
        const rang = rangDeDepart
        rangEnMain = -1
        bibliotheque.annulerGlissement()
        Qt.callLater(focusLigne, listeElements, rang)
    }
    function menuElement(ligne) {
        const rang = ligne.index
        hote.ouvrirCartouche(ligne.chemin, ligne, "", {
            lire: () => lireDepuis(rang),
            actions: !modifiable ? [] : [
                { mots: qsTr("Déplacer"), quitte: true, faire: () => prendreEnMain(rang) },
                { mots: qsTr("Retirer de la playlist"), quitte: true, faire: () => { bibliotheque.retirerElement(rang); Qt.callLater(focusLigne, listeElements, rang) } }],
            rendreFocus: () => focusLigne(listeElements, rang) })
    }
    function menuExtrait(ligne) {
        const rang = ligne.index, donnees = ligne.modelData
        hote.ouvrirCartoucheActions({ titre: donnees.titre, etat: ligne.bornes, encre: Jetons.rayon(donnees.rayon).encre, actions: [
            { mots: qsTr("Lire"), quitte: true, faire: () => hote.lireExtraits([donnees], 0) },
            ...(Jetons.lectureSeule ? [] : [{ mots: qsTr("Retirer"), quitte: true, faire: () => { bibliotheque.retirerExtrait(donnees.identifiant); Qt.callLater(focusLigne, listeExtraits, rang) } }])] },
            ligne, () => focusLigne(listeExtraits, rang))
    }
    visible: hote.vue === "playlists"
    anchors { left: parent.left; right: parent.right; top: barreOutils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; rightMargin: hote.marge; topMargin: 1.2 * Jetons.u }

    Item {
        id: colonnePlaylists
        visible: !vuePlaylists.vide
        width: visible ? 17 * Jetons.u : 0
        // En Canapé, les boutons restent dans la partie que le téléviseur ne rogne pas.
        anchors { top: parent.top; bottom: parent.bottom; bottomMargin: Jetons.canape ? hote.margeV : 1.5 * Jetons.u }
        Titre { id: titreColonne; text: qsTr("Playlists"); taille: 1.05 * Jetons.u; bottomPadding: 0.9 * Jetons.u }
        FondusVerticaux { defilant: defileColonne; z: 1 }
        // La création suit la liste tant que tout tient, puis reste en bas pendant que la liste défile : à douze playlists
        // (cinq en Canapé), elle sortait de l'écran avec les dernières.
        Flickable {
            id: defileColonne
            anchors { left: parent.left; right: parent.right; top: titreColonne.bottom }
            height: Math.min(contentHeight, parent.height - titreColonne.height - creation.height - 0.5 * Jetons.u)
            contentHeight: lignesColonne.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: lignesColonne
                width: parent.width
                spacing: 0.5 * Jetons.u
                Rectangle {
                    id: ligneExtraits
                    visible: vuePlaylists.extraits.length > 0
                    width: parent.width
                    height: 3.2 * Jetons.u
                    color: vuePlaylists.surExtraits ? Jetons.surface2 : "transparent"
                    activeFocusOnTab: true
                    border.width: activeFocus ? 0.2 * Jetons.u : 1
                    border.color: activeFocus ? Jetons.crete : Jetons.trait
                    function ouvrir() { vuePlaylists.choisie = vuePlaylists.cleExtraits; vuePlaylists.nomChoisie = qsTr("Extraits") }
                    Keys.onReturnPressed: ouvrir()
                    Keys.onEnterPressed: ouvrir()
                    Texte { x: 0.8 * Jetons.u; y: 0.4 * Jetons.u; width: parent.width - 1.6 * Jetons.u; text: qsTr("Extraits"); graisse: 600 }
                    Texte { x: 0.8 * Jetons.u; y: 1.7 * Jetons.u; text: qsTr("%n extrait(s)", "", vuePlaylists.extraits.length); color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: ligneExtraits.ouvrir() }
                }
                Repeater {
                    id: listePlaylists
                    model: modelePlaylists
                    Rectangle {
                        id: lignePlaylist
                        required property int identifiant
                        required property string nom
                        required property int nombre
                        required property bool parRegles
                        readonly property bool actif: vuePlaylists.choisie === identifiant
                        width: parent.width
                        height: 3.2 * Jetons.u
                        color: actif ? Jetons.surface2 : "transparent"
                        activeFocusOnTab: true
                        border.width: activeFocus ? 0.2 * Jetons.u : 1
                        border.color: activeFocus ? Jetons.crete : Jetons.trait
                        function ouvrir() { vuePlaylists.choisie = identifiant; vuePlaylists.nomChoisie = nom; bibliotheque.ouvrirPlaylist(identifiant) }
                        Keys.onReturnPressed: ouvrir()
                        Keys.onEnterPressed: ouvrir()
                        Texte { x: 0.8 * Jetons.u; y: 0.4 * Jetons.u; width: parent.width - 1.6 * Jetons.u; text: lignePlaylist.nom; graisse: 600 }
                        Texte { x: 0.8 * Jetons.u; y: 1.7 * Jetons.u; text: lignePlaylist.parRegles ? qsTr("Par règles · %n élément(s)", "", lignePlaylist.nombre) : qsTr("%n élément(s)", "", lignePlaylist.nombre); color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u }
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: { vuePlaylists.choisie = lignePlaylist.identifiant; vuePlaylists.nomChoisie = lignePlaylist.nom; bibliotheque.ouvrirPlaylist(lignePlaylist.identifiant) } }
                    }
                }
            }
        }
        Column {
            id: creation
            anchors { left: parent.left; right: parent.right; top: defileColonne.bottom; topMargin: 0.5 * Jetons.u }
            spacing: 0.5 * Jetons.u
            TextField {
                id: nomPlaylist
                width: parent.width
                height: 2.9 * Jetons.u
                placeholderText: qsTr("Nouvelle playlist")
                font.family: Jetons.policeTexte
                font.pixelSize: Jetons.u
                color: Jetons.texte
                leftPadding: 0.8 * Jetons.u
                background: Rectangle { color: Jetons.surface; border.width: 1; border.color: nomPlaylist.activeFocus ? Jetons.crete : Jetons.traitChamp }
                onAccepted: creer.clique()
            }
            Bouton {
                id: creer
                texte: qsTr("Créer la playlist")
                onClique: vuePlaylists.creer(false)
            }
            Bouton { texte: qsTr("Créer une playlist par règles"); largeurMax: colonnePlaylists.width; surDeuxLignes: true; onClique: vuePlaylists.creer(true) }
        }
    }

    Item {
        anchors { left: colonnePlaylists.right; leftMargin: vuePlaylists.vide ? 0 : 2.2 * Jetons.u; right: parent.right; top: parent.top; bottom: parent.bottom }
        // Flow : en Canapé, les boutons passent sous le champ.
        Flow {
            id: zoneRenommage
            visible: vuePlaylists.renommage
            width: parent.width
            z: 1
            spacing: 0.6 * Jetons.u
            TextField {
                id: champNom
                width: Math.min(20 * Jetons.u, parent.width); height: 2.9 * Jetons.u
                Accessible.name: qsTr("Nouveau nom de la playlist")
                font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                color: Jetons.texte; leftPadding: 0.9 * Jetons.u
                background: Rectangle { color: Jetons.surface; border.width: champNom.activeFocus ? 0.2 * Jetons.u : 1; border.color: champNom.activeFocus ? Jetons.crete : Jetons.traitChamp }
                onAccepted: vuePlaylists.renommer()
                // Sans cela, le raccourci Échap du Canapé quitterait la page.
                Keys.onShortcutOverride: event => { if (event.key === Qt.Key_Escape) event.accepted = true }
                Keys.onEscapePressed: vuePlaylists.finirRenommage()
            }
            Bouton { texte: qsTr("Garder ce nom"); principal: true; onClique: vuePlaylists.renommer() }
            Bouton { texte: qsTr("Annuler"); onClique: vuePlaylists.finirRenommage() }
        }
        Titre { id: titrePlaylist; opacity: vuePlaylists.renommage ? 0 : 1; height: vuePlaylists.renommage ? zoneRenommage.height : implicitHeight; text: vuePlaylists.choisie ? vuePlaylists.nomChoisie : listePlaylists.count ? qsTr("Choisissez une playlist") : qsTr("Playlists"); taille: 2.6 * Jetons.u
            // Un nom long rétrécit, puis se coupe : il sortait de l'écran en Canapé.
            width: parent.width; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 1.5 * Jetons.u }
        Texte {
            id: aidePlaylists
            visible: !vuePlaylists.choisie && listePlaylists.count === 0
            anchors { top: titrePlaylist.bottom; topMargin: 0.8 * Jetons.u }
            width: Math.min(parent.width, 38 * Jetons.u); wrapMode: Text.WordWrap; elide: Text.ElideNone; color: Jetons.texte2
            text: qsTr("Une playlist range des titres de tous les rayons dans l'ordre que vous voulez : on y ajoute un titre par un clic droit sur sa carte, ou en la glissant ici. Une playlist par règles se remplit toute seule : les films d'un genre, les titres jamais vus, les derniers ajoutés.")
        }
        // Aucune playlist : l'écran garde son titre, la mire de service dit le reste.
        MireService {
            visible: aidePlaylists.visible
            anchors { left: parent.left; right: parent.right; top: aidePlaylists.bottom; bottom: parent.bottom; topMargin: 1.4 * Jetons.u; rightMargin: hote.marge; bottomMargin: 1.4 * Jetons.u }
            rang: Jetons.rayons.findIndex(r => r.cle === hote.vue)
            titre: qsTr("Votre première playlist")
            phrase: qsTr("Aucune playlist pour l'instant. Donnez-lui un nom, puis choisissez comment la remplir.")
            TextField {
                id: nomDansLaMire
                width: parent.width
                height: 2.9 * Jetons.u
                placeholderText: qsTr("Nom de la playlist")
                font.family: Jetons.policeTexte
                font.pixelSize: Jetons.u
                color: Jetons.texte
                leftPadding: 0.8 * Jetons.u
                background: Rectangle { color: Jetons.surface; border.width: 1; border.color: nomDansLaMire.activeFocus ? Jetons.crete : Jetons.traitChamp }
                onAccepted: vuePlaylists.creer(false)
            }
            Bouton { texte: qsTr("Créer la playlist"); principal: true; encre: hote.rayonCourant.encre; surEncre: hote.rayonCourant.surEncre; onClique: vuePlaylists.creer(false) }
            Bouton { texte: qsTr("Créer une playlist par règles"); onClique: vuePlaylists.creer(true) }
        }
        // La règle se lit comme une phrase ; chaque partie encadrée ouvre le menu de ses choix.
        Menu {
            id: menuRegle
            property string critere: ""
            property var choix: []          // [{ code, mots, choisi }]
            // Genres et séries peuvent être nombreux : le menu défile plutôt que de sortir de la fenêtre.
            height: Math.min(implicitHeight, hote.height * 0.6)
            Instantiator {
                model: menuRegle.choix
                delegate: MenuItem {
                    required property var modelData
                    text: modelData.mots
                    font.bold: modelData.choisi
                    // À la taille du reste de l'interface : celle par défaut est illisible du canapé.
                    font.family: Jetons.policeTexte
                    font.pixelSize: Jetons.u
                    onTriggered: {
                        if (Jetons.canape) vuePlaylists.critereEnMain = menuRegle.critere
                        bibliotheque.reglerPlaylist(vuePlaylists.choisie, menuRegle.critere, modelData.code)
                    }
                }
                onObjectAdded: (rang, objet) => menuRegle.insertItem(rang, objet)
                onObjectRemoved: (rang, objet) => menuRegle.removeItem(objet)
            }
        }
        Flow {
            id: phraseRegle
            visible: vuePlaylists.parRegles
            anchors { top: titrePlaylist.bottom; topMargin: Jetons.u; left: parent.left; right: parent.right }
            height: visible ? implicitHeight : 0
            spacing: 0.5 * Jetons.u
            Repeater {
                model: vuePlaylists.phrase
                Row {
                    id: morceau
                    required property var modelData
                    required property int index
                    spacing: 0.5 * Jetons.u
                    Texte { anchors.verticalCenter: parent.verticalCenter; color: Jetons.texte2; text: morceau.modelData.avant }
                    Bouton {
                        id: partie
                        texte: morceau.modelData.mots
                        // La liste est refaite à chaque appui : le focus revient sur la partie qu'on vient de changer.
                        Component.onCompleted: if (vuePlaylists.critereEnMain === morceau.modelData.critere) { vuePlaylists.critereEnMain = ""; forceActiveFocus() }
                        onClique: {
                            menuRegle.critere = morceau.modelData.critere
                            menuRegle.choix = bibliotheque.choixRegle(vuePlaylists.choisie, morceau.modelData.critere)
                            menuRegle.popup(partie, 0, partie.height)
                        }
                    }
                }
            }
        }
        Flow {
            id: actionsPlaylist
            anchors { top: phraseRegle.visible ? phraseRegle.bottom : titrePlaylist.bottom; topMargin: Jetons.u; left: parent.left; right: parent.right }
            spacing: 0.6 * Jetons.u
            visible: vuePlaylists.choisie > 0
            Texte {
                visible: vuePlaylists.renommage
                height: 2.9 * Jetons.u; verticalAlignment: Text.AlignVCenter
                color: vuePlaylists.refus !== "" ? Jetons.crete : Jetons.texte2
                text: vuePlaylists.refus !== "" ? vuePlaylists.refus : qsTr("Entrée garde, Échap annule.")
            }
            Bouton { visible: listeElements.count > 0 && !vuePlaylists.renommage; texte: qsTr("Lire"); principal: true; encre: hote.rayonCourant.encre; onClique: hote.lire(bibliotheque.cheminsPlaylist(), 0) }
            Bouton { id: boutonRenommer; visible: !Jetons.lectureSeule && !vuePlaylists.renommage; texte: qsTr("Renommer")
                onClique: { vuePlaylists.aConfirmer = false; champNom.text = vuePlaylists.nomChoisie; vuePlaylists.renommage = true; champNom.forceActiveFocus(); champNom.selectAll() } }
            Bouton { visible: !Jetons.lectureSeule && !vuePlaylists.renommage; principal: vuePlaylists.aConfirmer
                texte: vuePlaylists.aConfirmer ? qsTr("Supprimer pour de bon") : qsTr("Supprimer"); onClique: vuePlaylists.supprimer() }
            Texte {
                visible: vuePlaylists.aConfirmer
                height: 2.9 * Jetons.u; verticalAlignment: Text.AlignVCenter
                color: Jetons.texte2
                text: qsTr("Ses titres restent dans Mire.")
            }
        }
        Row {
            id: actionsExtraits
            anchors { top: titrePlaylist.bottom; topMargin: Jetons.u }
            visible: vuePlaylists.surExtraits
            Bouton { texte: qsTr("Tout lire"); principal: true; encre: hote.rayonCourant.encre; onClique: hote.lireExtraits(vuePlaylists.extraits, 0) }
        }
        ListView {
            id: listeExtraits
            visible: vuePlaylists.surExtraits
            anchors { left: parent.left; right: parent.right; top: actionsExtraits.bottom; bottom: consigne.visible ? consigne.top : parent.bottom; topMargin: Jetons.u }
            clip: true
            keyNavigationEnabled: false      // en Canapé, les flèches suivent la règle de la page (toucheSpatiale)
            model: vuePlaylists.extraits
            delegate: Rectangle {
                id: extrait
                required property var modelData
                required property int index
                width: ListView.view.width
                height: 3.4 * Jetons.u
                readonly property string bornes: Jetons.phrase(qsTr("de %1 à %2 · dure %3"), Jetons.minutage(modelData.debut), Jetons.minutage(modelData.fin), Jetons.dureeDite(modelData.fin - modelData.debut))
                color: survolExtrait.hovered || activeFocus ? Jetons.surface : "transparent"
                activeFocusOnTab: true          // au Bureau aussi : ses pictogrammes ne paraissent qu'au survol ou au focus
                function ouvrir() { hote.lireExtraits([modelData], 0) }
                function menu() { vuePlaylists.menuExtrait(extrait) }
                Accessible.role: Accessible.Button
                Accessible.name: modelData.titre + ", " + bornes
                Accessible.onPressAction: ouvrir()
                Keys.onReturnPressed: ouvrir()
                Keys.onEnterPressed: ouvrir()
                // Un clic sur la ligne la lit, au Bureau comme en Canapé (audit designer 0.65, I12) ; pas sur ses pictogrammes.
                TapHandler { onTapped: (point) => { if (!vuePlaylists.surActions(actionsExtrait, extrait, point)) extrait.ouvrir() }
                             onLongPressed: extrait.menu() }
                TapHandler { acceptedButtons: Qt.RightButton; onTapped: extrait.menu() }
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                Rectangle { id: origineExtrait; x: 0.6 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; color: Jetons.rayon(extrait.modelData.rayon).encre }
                Texte { anchors { left: origineExtrait.right; leftMargin: 0.9 * Jetons.u; right: actionsExtrait.visible ? actionsExtrait.left : parent.right; rightMargin: Jetons.u }
                    y: 0.45 * Jetons.u; text: extrait.modelData.titre + (extrait.modelData.rayon === "Séries" ? " · " + extrait.modelData.sousTitre : "") }
                Texte {
                    anchors { left: origineExtrait.right; leftMargin: 0.9 * Jetons.u; right: actionsExtrait.visible ? actionsExtrait.left : parent.right; rightMargin: Jetons.u }
                    y: 1.8 * Jetons.u; color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u; font.features: ({ "tnum": 1 })
                    text: extrait.bornes
                }
                ActionsLigne {
                    id: actionsExtrait
                    visible: !Jetons.canape && !Jetons.lectureSeule && (survolExtrait.hovered || extrait.activeFocus || actionsExtrait.aLeFocus)
                    anchors { right: parent.right; rightMargin: 0.5 * Jetons.u; verticalCenter: parent.verticalCenter }
                    montrerMonter: false; montrerDescendre: false
                    bulleDessous: extrait.index === 0
                    onRetirer: bibliotheque.retirerExtrait(extrait.modelData.identifiant)
                }
                HoverHandler { id: survolExtrait }
                CadreDeFocus { ligne: extrait }
            }
        }
        Texte {
            visible: vuePlaylists.choisie > 0 && listeElements.count === 0
            anchors { top: actionsPlaylist.bottom; topMargin: Jetons.u; left: parent.left; right: parent.right }
            wrapMode: Text.WordWrap; elide: Text.ElideNone; color: Jetons.texte2
            text: vuePlaylists.parRegles ? qsTr("Aucun titre ne répond à cette phrase pour l'instant. La playlist se remplira seule dès qu'un titre y répondra.")
                // Un profil enfant ne voit que ses rayons et ne remplit pas les playlists : la consigne ne vaut pas pour lui.
                : Jetons.lectureSeule ? qsTr("Rien à lire ici avec ce profil.")
                : qsTr("Cette playlist est vide. Dans un rayon, faites glisser un titre vers le volet qui apparaît à droite, ou faites un clic droit sur le titre.")
        }
        ListView {
            id: listeElements
            // Vide, elle ne montre rien mais prendrait les clics : elle est posée sur la mire de la première playlist.
            visible: !vuePlaylists.surExtraits && count > 0
            anchors { left: parent.left; right: parent.right; top: actionsPlaylist.bottom; bottom: consigne.visible ? consigne.top : parent.bottom; topMargin: Jetons.u }
            clip: true
            keyNavigationEnabled: false
            model: modeleElements
            delegate: Rectangle {
                id: element
                required property string chemin
                required property string titre
                required property string sousTitre
                required property string rayon
                required property real duree
                required property int index
                required property string serie
                required property string repere
                width: ListView.view.width
                height: 3.4 * Jetons.u
                readonly property bool enMain: vuePlaylists.rangEnMain === index
                readonly property string precision: (serie !== "" ? serie + " · " + repere : Jetons.nomDuRayon(rayon)) + (duree > 0 ? " · " + Jetons.dureeDite(duree) : "")
                color: enMain ? Jetons.crete : survolElement.hovered || activeFocus ? Jetons.surface : "transparent"
                activeFocusOnTab: true          // au Bureau aussi : ses pictogrammes ne paraissent qu'au survol ou au focus
                function ouvrir() { if (enMain) vuePlaylists.poser(); else vuePlaylists.lireDepuis(index) }
                function menu() { if (!enMain) vuePlaylists.menuElement(element) }
                // Le focus est parti ailleurs (un film lancé du téléphone) : le titre lâché revient à sa place.
                // La liste rend d'elle-même le focus à son élément courant quand une ligne change de place : qu'ils ne fassent qu'un.
                onActiveFocusChanged: {
                    if (activeFocus) ListView.view.currentIndex = index
                    else if (enMain) { vuePlaylists.rangEnMain = -1; Qt.callLater(bibliotheque.annulerGlissement) }
                }
                Accessible.role: Accessible.Button
                Accessible.name: Jetons.phrase(enMain ? qsTr("%1, %2, en déplacement, place %3 sur %4") : "%1, %2", titre, precision, index + 1, listeElements.count)
                Accessible.onPressAction: ouvrir()
                Keys.onReturnPressed: ouvrir()
                Keys.onEnterPressed: ouvrir()
                Keys.onPressed: event => {
                    if (!enMain) return          // la page déplace le focus
                    event.accepted = [Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right].includes(event.key)
                    if (event.key === Qt.Key_Up) vuePlaylists.deplacerEnMain(-1)
                    else if (event.key === Qt.Key_Down) vuePlaylists.deplacerEnMain(1)
                }
                // Un clic sur la ligne lit la playlist à partir d'elle, au Bureau comme en Canapé (audit designer 0.65, I12).
                TapHandler { onTapped: (point) => { if (!vuePlaylists.surActions(actionsElement, element, point)) element.ouvrir() }
                             onLongPressed: element.menu() }
                TapHandler { acceptedButtons: Qt.RightButton; onTapped: element.menu() }
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                readonly property bool gestesVisibles: !Jetons.canape && vuePlaylists.modifiable && (survolElement.hovered || activeFocus || poignee.enCours || actionsElement.aLeFocus)
                // Pastille à l'encre du rayon d'origine : une playlist mêle les rayons. Au survol, la poignée prend sa place.
                Rectangle { id: origine; x: 0.6 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width
                            color: Jetons.rayon(element.rayon).encre; opacity: element.gestesVisibles ? 0 : 1 }
                Poignee {
                    id: poignee
                    visible: element.gestesVisibles
                    anchors { horizontalCenter: origine.horizontalCenter; verticalCenter: parent.verticalCenter }
                    onGlisse: position => vuePlaylists.glisserVers(element.index, position)
                    onLache: vuePlaylists.lacher()
                }
                Texte { anchors { left: origine.right; leftMargin: 0.9 * Jetons.u; right: actionsElement.visible ? actionsElement.left : parent.right; rightMargin: element.enMain ? 4 * Jetons.u : Jetons.u }
                    Accessible.ignored: true
                    y: 0.45 * Jetons.u; text: element.titre; color: element.enMain ? Jetons.fond : Jetons.texte }
                Texte {
                    anchors { left: origine.right; leftMargin: 0.9 * Jetons.u; right: actionsElement.visible ? actionsElement.left : parent.right; rightMargin: element.enMain ? 4 * Jetons.u : Jetons.u }
                    Accessible.ignored: true
                    y: 1.8 * Jetons.u; color: element.enMain ? Jetons.fond : Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u
                    text: element.precision
                }
                ActionsLigne {
                    id: actionsElement
                    visible: element.gestesVisibles
                    anchors { right: parent.right; rightMargin: 0.5 * Jetons.u; verticalCenter: parent.verticalCenter }
                    peutMonter: element.index > 0
                    peutDescendre: element.index < listeElements.count - 1
                    bulleDessous: element.index === 0
                    onMonter: bibliotheque.deplacerElement(element.index, element.index - 1)
                    onDescendre: bibliotheque.deplacerElement(element.index, element.index + 1)
                    onRetirer: bibliotheque.retirerElement(element.index)
                }
                HoverHandler { id: survolElement }
                Texte { id: fleches; visible: element.enMain; Accessible.ignored: true; anchors { right: parent.right; rightMargin: 0.8 * Jetons.u; verticalCenter: parent.verticalCenter }
                    text: "▲ ▼"; color: Jetons.fond }
                CadreDeFocus { ligne: element }
            }
        }
        Texte {
            id: consigne
            visible: Jetons.canape && vuePlaylists.choisie !== 0 && (vuePlaylists.surExtraits ? listeExtraits.count > 0 : listeElements.count > 0)
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; bottomMargin: 1.4 * Jetons.u }
            topPadding: 0.8 * Jetons.u
            taille: 0.87 * Jetons.u; color: Jetons.texte2
            text: vuePlaylists.enDeplacement ? qsTr("▲ ▼ : déplacer · OK : poser · Retour : annuler")
                : vuePlaylists.surExtraits ? qsTr("OK : lire · Menu : autres gestes") : qsTr("OK : lire à partir d'ici · Menu : autres gestes")
        }
    }
    // Dans la ligne et non autour : la liste rogne ce qui dépasse.
    component CadreDeFocus: Rectangle {
        required property Item ligne
        anchors.fill: parent
        visible: ligne.activeFocus
        color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete
    }
}
