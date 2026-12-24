// Écran « En écoute », en mode Canapé seulement (audit designer 0.61, P1) : ce qui joue sans image, en plein cadre,
// pour la télévision. Pochette (sinon la mini-mire), les sept barres qui battent au son, titre, artiste, album, fil,
// heure de fin ; cinq commandes en pictogrammes ; la file « À suivre » à droite, avec la raison de la lignée.
// On y entre par Bas depuis le contenu quand un morceau joue (voir ouvrirEnEcoute) ; Retour revient à la page.
// Les flèches gauche et droite parcourent les commandes, haut entre dans la file, OK lit le titre choisi. Quand les
// commandes prennent deux lignes, haut et bas passent d'abord de l'une à l'autre.
import QtQuick

FocusScope {
    id: ecoute
    required property var hote
    readonly property var infos: hote.enCours.chemin ? hote.decrireTitre(hote.enCours.chemin) : ({})
    readonly property bool radio: hote.enCours.genre === "radio"

    signal fermer()
    function entrer() { boutonLecture.forceActiveFocus() }

    Rectangle { anchors.fill: parent; color: Jetons.fond }
    MouseArea { anchors.fill: parent }      // rien ne passe aux pages dessous

    Keys.onPressed: event => {
        if (event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace) { event.accepted = true; ecoute.fermer() }
        else if (file.activeFocus) return
        else if (event.key === Qt.Key_Left || event.key === Qt.Key_Right) { event.accepted = true; ecoute.versCommande(event.key === Qt.Key_Right ? 1 : -1) }
        else if (event.key === Qt.Key_Up && file.count > 0 && ecoute.surPremiereLigne()) { event.accepted = true; file.currentIndex = 0; file.forceActiveFocus() }
        else hote.toucheSpatiale(event, commandes, null)
    }
    // Gauche et Droite suivent l'ordre des commandes et non leur place : en bout de ligne, on passe à la ligne voisine.
    function versCommande(pas) {
        const boutons = hote.atteignables(commandes, [])
        const cible = boutons[boutons.indexOf(hote.activeFocusItem) + pas]
        if (cible) hote.prendreFocus(cible)
    }
    function surPremiereLigne() { return hote.activeFocusItem.mapToItem(commandes, 0, 0).y < 1 }

    Texte {
        x: hote.marge; y: hote.margeV
        text: ecoute.radio ? qsTr("En direct") : qsTr("En écoute")
        color: Jetons.rayon("Musique").encre; graisse: 700; taille: 1.0 * Jetons.u
    }
    Titre {
        anchors { right: parent.right; rightMargin: hote.marge; top: parent.top; topMargin: hote.margeV - 0.2 * Jetons.u }
        taille: 1.4 * Jetons.u
        text: Jetons.heureCourte(ecoute.minute)
    }
    property real minute: 0
    Timer { interval: 1000; repeat: true; triggeredOnStart: true; running: ecoute.visible; onTriggered: ecoute.minute = chaines.minute() }

    // --- À gauche : la pochette, ou la mini-mire et l'initiale ; dessous, les barres qui battent ---
    Item {
        id: pochette
        x: hote.marge; y: hote.margeV + 2.6 * Jetons.u
        width: Math.min(15 * Jetons.u, parent.height * 0.42); height: width
        Rectangle { anchors.fill: parent; color: Jetons.surface2 }
        Row {
            visible: image.status !== Image.Ready
            Repeater {
                model: Jetons.rayons
                Rectangle { required property var modelData; width: pochette.width / 7; height: pochette.height * 0.4; color: modelData.encre; opacity: 0.45 }
            }
        }
        Titre {
            visible: image.status !== Image.Ready
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: parent.height * 0.12 }
            taille: parent.height * 0.3
            text: (ecoute.infos.titre || "?").charAt(0).toUpperCase()
        }
        Image { id: image; anchors.fill: parent; source: ecoute.infos.vignette || ""; fillMode: Image.PreserveAspectCrop; asynchronous: true }
    }
    Battement {
        x: pochette.x; y: pochette.y + pochette.height + 1.2 * Jetons.u
        width: pochette.width; height: 4.5 * Jetons.u
        niveaux: hote.niveauxEcoute
    }

    // --- Au centre : le titre, ses étiquettes, le fil, les commandes ---
    Column {
        id: centre
        x: pochette.x + pochette.width + 2.2 * Jetons.u
        y: pochette.y + Jetons.u
        width: fileCote.x - x - 2.2 * Jetons.u
        spacing: 0.3 * Jetons.u
        Titre { width: parent.width; taille: 2.3 * Jetons.u; text: ecoute.infos.titre || ""; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
        Texte { width: parent.width; graisse: 600; taille: 1.25 * Jetons.u; visible: text !== ""; text: ecoute.radio ? "" : ecoute.infos.artiste || "" }
        Texte {
            width: parent.width; color: Jetons.texte2; taille: 1.05 * Jetons.u
            text: ecoute.radio ? (ecoute.infos.sousTitre || "")
                : [ecoute.infos.album || ecoute.infos.sousTitre || "", ecoute.infos.annee > 0 ? String(ecoute.infos.annee) : ""].filter(t => t !== "").join(" · ")
        }
        Item { width: 1; height: 1.6 * Jetons.u }
        Fil {
            visible: !ecoute.radio
            width: parent.width
            part: lecteur.duree > 0 ? lecteur.position / lecteur.duree : 0
            onChercher: part => lecteur.allerA(part * lecteur.duree)
        }
        Item {
            visible: !ecoute.radio
            width: parent.width; height: 1.6 * Jetons.u
            Texte { color: Jetons.texte2; font.features: ({ "tnum": 1 })
                text: Jetons.minutage(lecteur.position, lecteur.duree) + " / " + Jetons.minutage(lecteur.duree, lecteur.duree) }
            Texte { anchors.right: parent.right; color: Jetons.texte2; text: Jetons.finDite(ecoute.hote.heureDeFin()) }
        }
        Item { width: 1; height: 3.4 * Jetons.u }      // la place de la bulle du bouton qui a le focus
        // Flow : au-delà de la colonne, un bouton passait sous la file « À suivre » (le refus de la lignée, plus long
        // que son libellé, ou une fenêtre étroite). Une bulle du second rang s'ouvre dessous, sinon elle couvre le premier.
        Flow {
            id: commandes
            width: parent.width
            spacing: 0.7 * Jetons.u
            BoutonPicto { picto: "precedent"; texte: qsTr("Précédent"); cote: 3.2 * Jetons.u; visible: !ecoute.radio && ecoute.hote.file.length > 1; onClique: ecoute.hote.precedent() }
            BoutonPicto { id: boutonLecture; picto: lecteur.enPause ? "lecture" : "pause"; texte: lecteur.enPause ? qsTr("Lecture") : qsTr("Pause"); principal: true
                cote: 3.2 * Jetons.u; onClique: lecteur.basculerPause() }
            ReglageVolume { cote: 3.2 * Jetons.u }
            BoutonPicto { picto: "suivant"; bulleDessous: y > 0; texte: qsTr("Suivant"); cote: 3.2 * Jetons.u; visible: !ecoute.radio && ecoute.hote.file.length > 1; onClique: ecoute.hote.suivant() }
            BoutonPicto { picto: "arret"; bulleDessous: y > 0; texte: qsTr("Arrêter"); cote: 3.2 * Jetons.u; onClique: ecoute.hote.arreterLecture() }
            // En toutes lettres : le pictogramme de la lignée ne se comprenait que par sa bulle (audit designer 0.65, C13).
            Bouton {
                texte: ecoute.hote.refusMontre ? ecoute.hote.refusDeLignee : qsTr("Dans la lignée"); implicitHeight: 3.2 * Jetons.u
                visible: ecoute.hote.enCours.genre === "audio" && !ecoute.hote.enChaine && ecoute.hote.extraitsLus.length === 0
                retenu: ecoute.hote.ligneeEnRoute
                opacity: ecoute.hote.refusDeLignee !== "" ? 0.45 : 1
                onClique: ecoute.hote.lancerLignee()
            }
            BoutonPicto { picto: "fin_programmes"; bulleDessous: y > 0; texte: ecoute.hote.finDesProgrammes ? qsTr("Fin des programmes : après ce titre") : qsTr("Fin des programmes")
                cote: 3.2 * Jetons.u; actif: ecoute.hote.finDesProgrammes; visible: !ecoute.radio; onClique: ecoute.hote.demanderFin() }
        }
    }

    // --- À droite : la file « À suivre » ---
    Item {
        id: fileCote
        x: parent.width - hote.marge - width
        y: pochette.y
        width: Math.min(17 * Jetons.u, parent.width * 0.3)
        height: parent.height - y - hote.margeV - 3 * Jetons.u
        visible: !ecoute.radio
        Titre { id: titreFile; taille: 1.3 * Jetons.u; text: qsTr("À suivre") }
        Row {
            id: ligneeFile
            visible: ecoute.hote.ligneeEnRoute
            anchors { top: titreFile.bottom; topMargin: 0.6 * Jetons.u }
            spacing: 0.4 * Jetons.u
            Rectangle { width: 0.25 * Jetons.u; height: 1.0 * Jetons.u; color: Jetons.rayon("Musique").encre; anchors.verticalCenter: parent.verticalCenter }
            Texte { width: fileCote.width - 0.7 * Jetons.u; elide: Text.ElideRight; graisse: 600; taille: 0.95 * Jetons.u; text: Jetons.phrase(qsTr("Dans la lignée de %1"), ecoute.hote.ligneeTitre) }
        }
        Texte {
            visible: file.count === 0
            anchors { top: titreFile.bottom; topMargin: 0.8 * Jetons.u }
            width: parent.width; wrapMode: Text.WordWrap; color: Jetons.texte2
            text: qsTr("Rien à suivre. « Dans la lignée » remplit la file à partir de ce morceau.")
        }
        ListView {
            id: file
            anchors { top: ligneeFile.visible ? ligneeFile.bottom : titreFile.bottom; topMargin: 0.8 * Jetons.u; left: parent.left; right: parent.right }
            height: Math.min(contentHeight, parent.height - y)
            // Elle défile (audit designer 0.65, I12) : la ligne choisie aux flèches reste à l'écran, la molette la parcourt.
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            highlightMoveDuration: 0
            keyNavigationEnabled: false
            model: ecoute.hote.aSuivre
            delegate: Rectangle {
                id: ligne
                required property string modelData
                required property int index
                readonly property var infos: bibliotheque.infos(modelData)
                readonly property string raison: ecoute.hote.ligneeEnRoute ? (ecoute.hote.ligneeRaisons[modelData] || "") : ""
                width: ListView.view.width; height: 3.8 * Jetons.u
                color: ligne.ListView.isCurrentItem && file.activeFocus ? Jetons.crete : "transparent"
                Rectangle { width: parent.width; height: 1; color: Jetons.trait }
                Column {
                    x: 0.4 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 0.8 * Jetons.u
                    Texte { width: parent.width; elide: Text.ElideRight; graisse: 600; taille: 1.05 * Jetons.u
                        color: ligne.ListView.isCurrentItem && file.activeFocus ? Jetons.fond : Jetons.texte; text: ligne.infos.titre || "" }
                    Texte { width: parent.width; elide: Text.ElideRight; taille: 0.9 * Jetons.u
                        color: ligne.ListView.isCurrentItem && file.activeFocus ? Jetons.fond : Jetons.texte2
                        text: [ligne.infos.artiste || ligne.infos.sousTitre || "", ligne.raison].filter(t => t !== "").join(" · ") }
                }
                TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: ecoute.hote.lireDeLaSuite(ligne.index) }      // saisie : voir Bouton.qml
            }
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Down) { event.accepted = true; if (currentIndex < count - 1) currentIndex++ }
                else if (event.key === Qt.Key_Up) { event.accepted = true; if (currentIndex > 0) currentIndex--; else ecoute.entrer() }
                else if (event.key === Qt.Key_Left) { event.accepted = true; ecoute.entrer() }
                else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { event.accepted = true; ecoute.hote.lireDeLaSuite(currentIndex) }
            }
        }
    }

    Texte {
        x: hote.marge; anchors { bottom: parent.bottom; bottomMargin: hote.margeV }
        color: Jetons.texte2; taille: 0.95 * Jetons.u
        text: ecoute.radio ? qsTr("OK : choisir · Gauche, Droite : commandes · Retour : revenir à la page")
                           : file.count > 0 ? qsTr("OK : choisir · Gauche, Droite : commandes · Haut : la file · Retour : revenir à la page")
                           : qsTr("OK : choisir · Gauche, Droite : commandes · Retour : revenir à la page")
    }
}
