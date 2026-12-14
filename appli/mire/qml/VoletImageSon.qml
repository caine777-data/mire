// Volet « Image et son » du lecteur.
// Chaque réglage dit d'où vient sa valeur (général, dossier, titre). Y toucher le rend
// propre au titre ; deux liens permettent ensuite de l'étendre au dossier ou d'y renoncer.
import QtQuick

Rectangle {
    id: volet
    property string chemin
    property string sortie
    signal comparer(bool actif)   // tenu : montrer l'image sans son regard
    Accessible.role: Accessible.Pane
    Accessible.name: "Image et son"

    readonly property var blocs: [
        { cle: "image", titre: "Image", options: [{ v: "naturelle", t: "Naturelle" }, { v: "cinema", t: "Cinéma" }, { v: "vive", t: "Vive" }, { v: "vieux", t: "Vieux film" }, { v: "animation", t: "Animation" }] },
        { cle: "format", titre: "Format", options: [{ v: "original", t: "Original" }, { v: "remplir", t: "Remplir" }, { v: "etirer", t: "Étirer" }] },
        { cle: "dialogues", titre: "Dialogues", options: [{ v: "normal", t: "Normal" }, { v: "voix", t: "Voix renforcées" }, { v: "nuit", t: "Mode nuit" }] },
        { cle: "egaliseur", titre: "Égaliseur", options: [{ v: "neutre", t: "Neutre" }, { v: "graves", t: "Graves" }, { v: "voix", t: "Voix" }, { v: "classique", t: "Classique" }] }
    ]

    readonly property var curseurs: [
        { cle: "luminosite", t: "Luminosité", mini: -100 }, { cle: "contraste", t: "Contraste", mini: -100 }, { cle: "couleur", t: "Couleur", mini: -100 },
        { cle: "nettete", t: "Netteté", mini: 0 }, { cle: "grain", t: "Grain", mini: 0 }
    ]

    width: 27 * Jetons.u
    color: Jetons.fond
    border.width: 1
    border.color: Jetons.trait

    component Lien: Texte {
        id: lien
        signal clique()
        taille: 0.87 * Jetons.u
        font.underline: true
        activeFocusOnTab: true
        color: activeFocus ? Jetons.crete : Jetons.texte
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: lien.clique() }
        Keys.onReturnPressed: lien.clique()
    }
    component Decalage: Item {
        id: decalage
        property string titre
        property string portee
        property int valeur
        property int pas: 50   // millisecondes par appui
        signal regle(int millisecondes)
        width: parent.width; height: 3.4 * Jetons.u
        Column {
            anchors { left: parent.left; right: moins.left; rightMargin: 0.6 * Jetons.u; verticalCenter: parent.verticalCenter }
            Texte { width: parent.width; text: decalage.titre }
            Texte { width: parent.width; text: decalage.portee; color: Jetons.texte2; taille: 0.8 * Jetons.u }
        }
        Bouton { id: moins; anchors { right: nombre.left; verticalCenter: parent.verticalCenter }
            texte: "−"; onClique: decalage.regle(decalage.valeur - decalage.pas) }
        Texte { id: nombre; width: 5.2 * Jetons.u; horizontalAlignment: Text.AlignHCenter; anchors { right: plus.left; verticalCenter: parent.verticalCenter }
            text: (decalage.valeur > 0 ? "+ " : decalage.valeur < 0 ? "− " : "") + Math.abs(decalage.valeur) + " ms"; font.features: ({ "tnum": 1 }) }
        Bouton { id: plus; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            texte: "+"; onClique: decalage.regle(decalage.valeur + decalage.pas) }
    }

    // Un clic dans le volet ne doit pas atteindre l'image (qui mettrait en pause).
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onWheel: wheel => wheel.accepted = true }

    Flickable {
        anchors { fill: parent; margins: 1.2 * Jetons.u }
        contentHeight: colonne.height
        clip: true
        Column {
            id: colonne
            width: parent.width
            spacing: 0.5 * Jetons.u

            // Comparaison : l'image d'origine tant que le bouton est tenu.
            Rectangle {
                id: comparer
                width: parent.width; height: 2.9 * Jetons.u
                activeFocusOnTab: true
                color: tenir.pressed ? Jetons.surface2 : "transparent"
                border.width: activeFocus ? 0.2 * Jetons.u : 1
                border.color: tenir.pressed || activeFocus ? Jetons.crete : Jetons.trait
                Texte { anchors.centerIn: parent; graisse: 600; text: tenir.pressed ? "Réglée à gauche · d'origine à droite" : "Maintenir pour comparer avec l'origine" }
                HoverHandler { cursorShape: Qt.PointingHandCursor }
                TapHandler { id: tenir; gesturePolicy: TapHandler.WithinBounds; onPressedChanged: volet.comparer(pressed) }
                Keys.onSpacePressed: volet.comparer(true)
                Keys.onReleased: event => { if (event.key === Qt.Key_Space) volet.comparer(false) }
            }

            Repeater {
                model: volet.blocs
                Column {
                    id: bloc
                    required property var modelData
                    readonly property var etat: { reglages.version; return reglages.pour(volet.chemin, modelData.cle) }
                    readonly property bool estImage: modelData.cle === "image"
                    readonly property var affiner: { reglages.version; return estImage ? reglages.pour(volet.chemin, "affiner").valeur : ({}) }
                    readonly property bool affinerModifie: Object.keys(affiner).some(cle => affiner[cle] !== 0)
                    property bool affinerOuvert: false
                    function reglerCurseur(cle, v) {
                        const nouveau = Object.assign({}, affiner)
                        nouveau[cle] = v
                        // Le regard est fixé au même niveau que ses curseurs : les deux voyagent ensemble (dossier, général).
                        reglages.reglerTitre(volet.chemin, "image", etat.valeur)
                        reglages.reglerTitre(volet.chemin, "affiner", nouveau)
                    }
                    width: colonne.width
                    spacing: 0.45 * Jetons.u
                    topPadding: 0.7 * Jetons.u
                    Item {
                        width: parent.width; height: nomBloc.height
                        Titre { id: nomBloc; text: bloc.modelData.titre; taille: 0.9 * Jetons.u; graisse: 600 }
                        Texte {
                            anchors { right: parent.right; baseline: nomBloc.baseline }
                            taille: 0.82 * Jetons.u
                            // Blanc quand le réglage est particulier : c'est lui qui joue, pas le général.
                            color: bloc.etat.niveau === "general" ? Jetons.texte2 : Jetons.crete
                            text: bloc.etat.niveau === "titre" ? "Pour ce titre" : bloc.etat.niveau === "dossier" ? "Pour le dossier « " + bloc.etat.dossier + " »" : "Réglage général"
                        }
                    }
                    Choix {
                        width: parent.width
                        surVideo: true
                        options: bloc.modelData.options
                        valeur: bloc.etat.valeur
                        onChoisi: v => reglages.reglerTitre(volet.chemin, bloc.modelData.cle, v)
                    }
                    // Curseurs fins, repliés par défaut : ils s'ajoutent au regard choisi.
                    Lien {
                        visible: bloc.estImage
                        text: bloc.affinerOuvert ? "Fermer les curseurs" : bloc.affinerModifie ? "Affiner (modifié)" : "Affiner"
                        onClique: bloc.affinerOuvert = !bloc.affinerOuvert
                    }
                    Repeater {
                        model: bloc.estImage && bloc.affinerOuvert ? volet.curseurs : []
                        Curseur {
                            required property var modelData
                            width: bloc.width
                            titre: modelData.t; mini: modelData.mini; maxi: 100
                            valeur: bloc.affiner[modelData.cle] || 0
                            onRegle: v => bloc.reglerCurseur(modelData.cle, v)
                        }
                    }
                    Row {
                        visible: bloc.etat.niveau !== "general"
                        spacing: 1.2 * Jetons.u
                        Lien { visible: bloc.etat.niveau === "titre"; text: "Appliquer au dossier"
                            onClique: { reglages.etendreAuDossier(volet.chemin, bloc.modelData.cle); if (bloc.estImage) reglages.etendreAuDossier(volet.chemin, "affiner") } }
                        Lien { text: "Revenir au général"
                            onClique: { reglages.revenirAuGeneral(volet.chemin, bloc.modelData.cle); if (bloc.estImage) reglages.revenirAuGeneral(volet.chemin, "affiner") } }
                    }
                }
            }

            Titre { text: "Décalages"; taille: 0.9 * Jetons.u; graisse: 600; topPadding: 0.9 * Jetons.u }
            Decalage {
                titre: "Son"; portee: "Retenu pour cette sortie audio"
                valeur: { reglages.version; return reglages.decalageSon(volet.sortie) }
                onRegle: ms => reglages.reglerDecalageSon(volet.sortie, ms)
            }
            Decalage {
                titre: "Sous-titres"; portee: "Retenu pour ce fichier"
                valeur: { reglages.version; return reglages.decalageSousTitres(volet.chemin) }
                onRegle: ms => reglages.reglerDecalageSousTitres(volet.chemin, ms)
            }
            // Le format de la piste son n'est écrit qu'ici, en appoint : la barre de lecture dit la langue et les canaux.
            Texte {
                readonly property var piste: lecteur.pistesSon.find(p => p.choisie)
                visible: piste !== undefined && piste.codec !== ""
                width: parent.width
                topPadding: 0.9 * Jetons.u
                color: Jetons.texte2
                taille: 0.8 * Jetons.u
                wrapMode: Text.WordWrap
                text: piste ? "Piste son : " + piste.libelle + " · format " + piste.codec : ""
            }
        }
    }
}
