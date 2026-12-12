// Page d'un titre : jaquette, résumé et genres, lecture, et de quoi corriger une fiche en ligne erronée.
// Elle ne lit rien elle-même : elle demande à la fenêtre (signaux lire, fermer, menu).
import QtQuick
import QtQuick.Controls

Item {
    id: page
    property string chemin: ""
    property real marge: 0
    signal lire()
    signal fermer()
    signal menu()

    // États de la fiche en ligne : les mêmes valeurs que FICHE_* dans bibliotheque.py.
    readonly property int etatACherche: 0
    readonly property int etatTrouvee: 1
    readonly property int etatChoisie: 3

    readonly property int lignesResumeCanape: 4
    readonly property int lignesResumeBureau: 12
    property var f: ({})                 // ce que rend bibliotheque.fiche
    property bool enLigne: false         // la fiche de ce titre peut venir de TMDB
    property bool choix: false           // panneau « Ce n'est pas le bon film » ouvert
    property bool attente: false
    property var propositions: []
    property string message: ""
    readonly property var rayon: Jetons.rayon(f.rayon || "Films")
    readonly property bool aUneFiche: f.ficheEtat === etatTrouvee || f.ficheEtat === etatChoisie
    readonly property string meta: [f.annee > 0 ? String(f.annee) : "", f.duree > 0 ? Jetons.duree(f.duree) : "", f.genres || "",
                                    f.reprise > 0 ? "Vu à " + Math.round(f.avance * 100) + " %" : f.vu ? "Vu" : ""].filter(Boolean).join(" · ")

    function relire() {
        f = chemin ? bibliotheque.fiche(chemin) : ({})
        enLigne = f.rayon === "Films" && fiches.actives()
    }
    function ouvrirChoix() {
        choix = true
        champ.text = f.titre
        demander()
    }
    function demander() {
        attente = true
        propositions = []
        message = ""
        fiches.proposer(chemin, champ.text)
    }
    onCheminChanged: {
        choix = false
        relire()
        if (chemin) boutonLire.forceActiveFocus()
    }
    // Au retour du lecteur, l'avancement a changé.
    onVisibleChanged: if (visible) relire()
    Connections {
        target: fiches
        function onChange() { page.relire() }
        function onPropositions(chemin, liste, message) {
            if (chemin !== page.chemin) return
            page.attente = false
            page.propositions = liste
            page.message = message
        }
    }

    // Une proposition de TMDB : titre, année, début du résumé.
    component Proposition: Rectangle {
        id: ligne
        required property var modelData
        signal choisie()
        width: parent.width
        height: 3.8 * Jetons.u
        activeFocusOnTab: true
        color: survol.hovered || activeFocus ? Jetons.surface2 : Jetons.surface
        border.width: activeFocus ? 0.2 * Jetons.u : 1
        border.color: activeFocus ? Jetons.crete : Jetons.trait
        Column {
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 0.9 * Jetons.u }
            Texte { width: parent.width; graisse: 600; text: ligne.modelData.titre + (ligne.modelData.annee ? " (" + ligne.modelData.annee + ")" : "") }
            Texte { width: parent.width; color: Jetons.texte2; taille: 0.85 * Jetons.u; text: ligne.modelData.resume || "Sans résumé." }
        }
        HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: ligne.choisie() }
        Keys.onReturnPressed: ligne.choisie()
        Keys.onEnterPressed: ligne.choisie()
    }

    Flickable {
        anchors.fill: parent
        anchors.rightMargin: page.marge
        contentHeight: contenu.height + 2 * Jetons.u
        clip: true

        Column {
            id: contenu
            width: parent.width
            spacing: 1.4 * Jetons.u

            Bouton { texte: "Retour au rayon"; onClique: page.fermer() }

            Row {
                width: parent.width
                spacing: 2.2 * Jetons.u

                Rectangle {
                    id: jaquette
                    // Plus étroite en canapé : les caractères y sont plus gros et le texte a besoin de la place.
                    width: (Jetons.canape ? 12 : 15) * Jetons.u
                    height: width * 1.5
                    color: Jetons.surface2
                    clip: true
                    Image {
                        id: image
                        anchors.fill: parent
                        source: page.f.vignette || ""
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        sourceSize.width: 720
                        visible: status === Image.Ready
                    }
                    // Sans image, le titre tient lieu de jaquette, comme sur les cartes.
                    Titre {
                        visible: !image.visible
                        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: Jetons.u; bottomMargin: 1.4 * Jetons.u }
                        text: page.f.titre || ""
                        wrapMode: Text.WordWrap
                        maximumLineCount: 5
                        taille: 1.3 * Jetons.u
                    }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 0.3 * Jetons.u; color: page.rayon.encre }
                }

                Column {
                    width: parent.width - jaquette.width - parent.spacing
                    spacing: 0.9 * Jetons.u

                    Titre { width: parent.width; text: page.f.titre || ""; taille: 2.6 * Jetons.u; wrapMode: Text.WordWrap; maximumLineCount: 3 }
                    Texte { width: parent.width; visible: text !== ""; color: Jetons.texte2; text: page.meta; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                    Texte {
                        visible: text !== ""
                        width: Math.min(parent.width, 44 * Jetons.u)
                        text: page.f.resume || ""
                        color: Jetons.texte2
                        wrapMode: Text.WordWrap
                        // En canapé, le résumé est coupé pour que « Lire » reste à l'écran sans défilement.
                        maximumLineCount: Jetons.canape ? page.lignesResumeCanape : page.lignesResumeBureau
                        lineHeight: 1.45
                    }
                    Row {
                        spacing: 0.6 * Jetons.u
                        topPadding: 0.4 * Jetons.u
                        bottomPadding: 0.8 * Jetons.u
                        Bouton {
                            id: boutonLire
                            principal: true
                            encre: page.rayon.encre; surEncre: page.rayon.surEncre
                            texte: page.f.reprise > 0 ? "Reprendre à " + Jetons.duree(page.f.reprise) : page.f.vu ? "Revoir" : "Lire"
                            onClique: page.lire()
                        }
                        Bouton { texte: "Ajouter à une playlist"; onClique: page.menu() }
                    }

                    Grid {
                        columns: 2
                        columnSpacing: 1.2 * Jetons.u
                        rowSpacing: 0.7 * Jetons.u
                        width: parent.width
                        Texte { color: Jetons.texte2; text: "Emplacement" }
                        Texte { width: parent.width - 11 * Jetons.u; text: page.f.dossier || ""; elide: Text.ElideMiddle }
                        // Même hauteur que le bouton voisin, pour que le libellé reste sur sa ligne.
                        Texte { visible: page.enLigne; color: Jetons.texte2; text: "Fiche en ligne"; height: 2.9 * Jetons.u; verticalAlignment: Text.AlignVCenter }
                        // Flow : en canapé, le bouton passe sous la phrase au lieu de sortir de l'écran.
                        Flow {
                            visible: page.enLigne
                            width: parent.width - 11 * Jetons.u
                            spacing: 0.9 * Jetons.u
                            Texte {
                                height: 2.9 * Jetons.u      // celle du bouton, qu'il soit montré ou non : la ligne ne saute pas
                                verticalAlignment: Text.AlignVCenter
                                width: Math.min(implicitWidth, parent.width)
                                text: page.aUneFiche ? "Fournie par TMDB."
                                    : page.f.ficheEtat === page.etatACherche ? "Recherche en cours." : "Aucune fiche pour ce film."
                            }
                            Bouton {
                                visible: !page.choix && page.f.ficheEtat !== page.etatACherche
                                texte: page.aUneFiche ? "Ce n'est pas le bon film" : "Chercher une fiche"
                                onClique: page.ouvrirChoix()
                            }
                        }
                    }

                    // --- Choisir une autre fiche ---
                    Column {
                        visible: page.choix
                        width: Math.min(parent.width, 44 * Jetons.u)
                        spacing: 0.6 * Jetons.u
                        topPadding: 0.6 * Jetons.u
                        Titre { text: "Quel film est-ce ?" }
                        Row {
                            spacing: 0.6 * Jetons.u
                            TextField {
                                id: champ
                                width: 24 * Jetons.u
                                height: 2.9 * Jetons.u
                                placeholderText: "Le titre du film"
                                font.family: Jetons.policeTexte
                                font.pixelSize: Jetons.u
                                color: Jetons.texte
                                leftPadding: 0.9 * Jetons.u
                                background: Rectangle { color: Jetons.surface; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.trait }
                                onAccepted: page.demander()
                            }
                            Bouton { texte: "Chercher"; onClique: page.demander() }
                        }
                        // Au-dessus de la liste : sous huit résultats, ces deux sorties seraient hors de l'écran.
                        Row {
                            spacing: 0.6 * Jetons.u
                            Bouton {
                                visible: page.aUneFiche
                                texte: "Aucune fiche pour ce film"
                                onClique: { page.choix = false; fiches.refuser(page.chemin) }
                            }
                            Bouton { texte: "Annuler"; onClique: { page.choix = false; boutonLire.forceActiveFocus() } }
                        }
                        Texte { visible: text !== ""; width: parent.width; color: Jetons.texte2; text: page.attente ? "Recherche en cours." : page.message }
                        Repeater {
                            model: page.propositions
                            delegate: Proposition {
                                onChoisie: {
                                    page.choix = false
                                    fiches.retenir(page.chemin, modelData.identifiant)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
