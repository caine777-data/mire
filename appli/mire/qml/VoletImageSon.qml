// Volet de réglages du lecteur, en deux onglets : « Image et son », « Pistes et vitesse » (maquette validée le 2026-12-15).
// Chaque réglage dit d'où vient sa valeur (général, dossier, titre). Y toucher le rend
// propre au titre ; deux liens permettent ensuite de l'étendre au dossier ou d'y renoncer.
import QtQuick

Rectangle {
    id: volet
    property string chemin
    property string sortie
    property string serie               // nom de la série de l'épisode en cours ; vide pour un film
    property bool enChaine: false       // sur une chaîne, l'heure fait foi : pas de vitesse
    property string onglet: "image"     // « image » ou « pistes »
    readonly property var vitesses: [{ v: 0.75, t: "0,75" }, { v: 1, t: "1" }, { v: 1.25, t: "1,25" }, { v: 1.5, t: "1,5" }, { v: 2, t: "2" }]
    // Les pistes de sous-titres, précédées de « Aucun » (numéro 0 : mpv numérote les pistes à partir de 1).
    readonly property var choixSousTitres: [{ v: 0, t: qsTr("Aucun") }].concat(lecteur.sousTitres.map(p => ({ v: p.id, t: volet.nomDePiste(p.libelle) })))
    // Dans une phrase de la barre, une piste s'écrit « anglais, 5.1 » ; seule sur un bouton, « Anglais 5.1 ».
    function nomDePiste(libelle) { return (libelle.charAt(0).toUpperCase() + libelle.slice(1)).replace(", ", " ") }
    function numeroDe(pistes, marque) { const piste = pistes.find(p => p[marque]); return piste ? piste.id : 0 }
    signal comparer(bool actif)   // tenu : montrer l'image sans son regard
    Accessible.role: Accessible.Pane
    Accessible.name: qsTr("Image et son")

    readonly property var blocs: [
        { cle: "image", titre: qsTr("Image"), options: [{ v: "naturelle", t: qsTr("Naturelle") }, { v: "cinema", t: qsTr("Cinéma") }, { v: "vive", t: qsTr("Vive") }, { v: "vieux", t: qsTr("Vieux film") }, { v: "animation", t: qsTr("Animation") }] },
        { cle: "format", titre: qsTr("Format"), options: [{ v: "original", t: qsTr("Original") }, { v: "remplir", t: qsTr("Remplir") }, { v: "etirer", t: qsTr("Étirer") }] },
        { cle: "dialogues", titre: qsTr("Dialogues"), options: [{ v: "normal", t: qsTr("Normal") }, { v: "voix", t: qsTr("Voix renforcées") }, { v: "nuit", t: qsTr("Mode nuit") }] },
        { cle: "egaliseur", titre: qsTr("Égaliseur"), options: [{ v: "neutre", t: qsTr("Neutre") }, { v: "graves", t: qsTr("Graves") }, { v: "voix", t: qsTr("Voix") }, { v: "classique", t: qsTr("Classique") }] }
    ]

    readonly property var curseurs: [
        { cle: "luminosite", t: qsTr("Luminosité"), mini: -100 }, { cle: "contraste", t: qsTr("Contraste"), mini: -100 }, { cle: "couleur", t: qsTr("Couleur"), mini: -100 },
        { cle: "nettete", t: qsTr("Netteté"), mini: 0 }, { cle: "grain", t: qsTr("Grain"), mini: 0 }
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
        TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: lien.clique() }      // saisie : voir Bouton.qml
        Keys.onReturnPressed: lien.clique()
    }
    // En-tête d'un bloc : son nom, et à droite ce que vaut le choix (pour la série, pour ce titre).
    component Entete: Item {
        id: entete
        property string nom
        property string portee
        property bool particulier: false
        width: parent.width; height: nomEntete.height
        Titre { id: nomEntete; text: entete.nom; taille: 0.9 * Jetons.u; graisse: 600 }
        Texte { anchors { right: parent.right; baseline: nomEntete.baseline }
            taille: 0.82 * Jetons.u; color: entete.particulier ? Jetons.crete : Jetons.texte2; text: entete.portee }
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
            text: Jetons.phrase(qsTr("%1 ms"), (decalage.valeur > 0 ? "+ " : decalage.valeur < 0 ? "− " : "") + Math.abs(decalage.valeur)); font.features: ({ "tnum": 1 }) }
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

            Choix {
                width: parent.width
                surVideo: true
                etale: true
                options: [{ v: "image", t: qsTr("Image et son") }, { v: "pistes", t: qsTr("Pistes et vitesse") }]
                valeur: volet.onglet
                onChoisi: v => volet.onglet = v
            }

            // Comparaison : l'image d'origine tant que le bouton est tenu.
            Rectangle {
                id: comparer
                visible: volet.onglet === "image"
                width: parent.width; height: Math.max(2.9 * Jetons.u, motsComparer.height + 1.2 * Jetons.u)
                activeFocusOnTab: true
                color: tenir.pressed ? Jetons.surface2 : "transparent"
                border.width: activeFocus ? 0.2 * Jetons.u : 1
                border.color: tenir.pressed || activeFocus ? Jetons.crete : Jetons.trait
                Texte { id: motsComparer; anchors.centerIn: parent; width: parent.width - 1.2 * Jetons.u; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; graisse: 600; text: tenir.pressed ? qsTr("Réglée à gauche · d'origine à droite") : qsTr("Maintenir pour comparer avec l'origine") }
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
                    visible: volet.onglet === "image"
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
                            text: bloc.etat.niveau === "titre" ? qsTr("Pour ce titre") : bloc.etat.niveau === "dossier" ? Jetons.phrase(qsTr("Pour le dossier « %1 »"), bloc.etat.dossier) : qsTr("Réglage général")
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
                        text: bloc.affinerOuvert ? qsTr("Fermer les curseurs") : bloc.affinerModifie ? qsTr("Affiner (modifié)") : qsTr("Affiner")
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
                        Lien { visible: bloc.etat.niveau === "titre"; text: qsTr("Appliquer au dossier")
                            onClique: { reglages.etendreAuDossier(volet.chemin, bloc.modelData.cle); if (bloc.estImage) reglages.etendreAuDossier(volet.chemin, "affiner") } }
                        Lien { text: qsTr("Revenir au général")
                            onClique: { reglages.revenirAuGeneral(volet.chemin, bloc.modelData.cle); if (bloc.estImage) reglages.revenirAuGeneral(volet.chemin, "affiner") } }
                    }
                }
            }

            // ---------- Onglet « Pistes et vitesse » ----------
            Column {
                visible: volet.onglet === "pistes"
                width: parent.width
                spacing: 0.45 * Jetons.u
                topPadding: 0.7 * Jetons.u
                Entete { visible: choixSon.visible; nom: qsTr("Son"); particulier: volet.serie !== ""; portee: volet.serie ? qsTr("Retenu pour la série") : qsTr("Pour ce titre") }
                Choix {
                    id: choixSon
                    visible: lecteur.pistesSon.length > 1
                    width: parent.width; surVideo: true
                    options: lecteur.pistesSon.map(p => ({ v: p.id, t: volet.nomDePiste(p.libelle) }))
                    valeur: volet.numeroDe(lecteur.pistesSon, "choisie")
                    onChoisi: v => lecteur.choisirPisteSon(v)
                }
                Item { visible: choixSon.visible; width: 1; height: 0.5 * Jetons.u }
                Entete { visible: choixSt.visible; nom: qsTr("Sous-titres"); particulier: volet.serie !== ""; portee: volet.serie ? qsTr("Retenu pour la série") : qsTr("Pour ce titre") }
                Choix {
                    id: choixSt
                    visible: lecteur.sousTitres.length > 0
                    width: parent.width; surVideo: true
                    options: volet.choixSousTitres
                    valeur: volet.numeroDe(lecteur.sousTitres, "choisie")
                    onChoisi: v => lecteur.choisirSousTitres(v)
                }
                Item { visible: choixSt.visible; width: 1; height: 0.5 * Jetons.u }
                // Il faut au moins deux pistes pour en montrer deux.
                Entete { visible: choixSt2.visible; nom: qsTr("Deuxième sous-titre"); portee: qsTr("En haut de l'image") }
                Choix {
                    id: choixSt2
                    visible: lecteur.sousTitres.length > 1
                    width: parent.width; surVideo: true
                    options: volet.choixSousTitres
                    valeur: volet.numeroDe(lecteur.sousTitres, "seconde")
                    onChoisi: v => lecteur.choisirSecondSousTitre(v)
                }
                Item { visible: choixSt2.visible; width: 1; height: 0.5 * Jetons.u }
                Texte {
                    visible: !choixSon.visible && !choixSt.visible
                    width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideNone
                    color: Jetons.texte2; taille: 0.87 * Jetons.u; bottomPadding: 0.5 * Jetons.u
                    text: qsTr("Ce fichier n'a qu'une piste son et pas de sous-titres.")
                }
                Entete { visible: !volet.enChaine; nom: qsTr("Vitesse"); portee: qsTr("Revient à 1 au titre suivant") }
                // L'heure de fin affichée dans la barre suit la vitesse choisie.
                Choix {
                    visible: !volet.enChaine
                    width: parent.width; surVideo: true
                    options: volet.vitesses
                    valeur: lecteur.vitesse
                    onChoisi: v => lecteur.reglerVitesse(v)
                }
            }

            Titre { visible: volet.onglet === "pistes"; text: qsTr("Décalages"); taille: 0.9 * Jetons.u; graisse: 600; topPadding: 0.9 * Jetons.u }
            Decalage {
                visible: volet.onglet === "pistes"
                titre: qsTr("Son, ce titre"); portee: qsTr("Retenu pour ce fichier")
                valeur: { reglages.version; return reglages.decalageSonTitre(volet.chemin) }
                onRegle: ms => reglages.reglerDecalageSonTitre(volet.chemin, ms)
            }
            Decalage {
                visible: volet.onglet === "pistes"
                titre: qsTr("Son, cette sortie audio"); portee: qsTr("Retenu pour cette sortie")
                valeur: { reglages.version; return reglages.decalageSon(volet.sortie) }
                onRegle: ms => reglages.reglerDecalageSon(volet.sortie, ms)
            }
            Decalage {
                visible: volet.onglet === "pistes"
                titre: qsTr("Sous-titres"); portee: qsTr("Retenu pour ce fichier")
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
                text: piste ? Jetons.phrase(qsTr("Piste son : %1 · format %2"), piste.libelle, piste.codec) : ""
            }
        }
    }
}
