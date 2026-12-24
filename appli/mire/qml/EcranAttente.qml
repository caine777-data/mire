// Attente du rendez-vous du soir, sortie de Principal.qml : entre la fin du programme et l'heure du film, la chaîne
// n'a rien à lire. Les barres de la mire, l'horloge et le titre tiennent l'antenne ; à l'heure dite, le film part seul.
// Il attend dans « hote » la fenêtre principale (id « fenetre ») : attente, enAttente, ouvrirChaine(), zapperDepuisAttente()...
import QtQuick
import QtQuick.Controls.Basic
import Mire

Rectangle {
    id: ecranAttente
    required property var hote
    visible: hote.enAttente
    color: Jetons.fond
    readonly property real opaciteBarres: 0.22      // un fond, pas une mire : le cartouche doit rester seul lisible
    readonly property real tailleHorloge: 5 * Jetons.u
    readonly property real partAfficheMax: 0.34     // largeur de l'affiche, en part de la hauteur de l'écran
    readonly property int lignesResumeMax: 5         // au-delà, le résumé pousserait l'horloge hors du cartouche
    // La fiche du film du soir (affiche, résumé), lue dans la bibliothèque : aucun appel en ligne pendant l'attente.
    readonly property var fiche: hote.enAttente && hote.attente.chemin ? bibliotheque.fiche(hote.attente.chemin) : ({})
    readonly property bool aFiche: (fiche.vignette || "") !== "" || (fiche.resume || "") !== ""
    readonly property var demain: hote.attente.demain || ({})
    property real minute: chaines.minute()
    readonly property real reste: Math.max(0, (hote.attente.fin || 0) - minute)
    readonly property real part: Math.max(0, Math.min(1, (minute - (hote.attente.debut || 0)) / Math.max(0.01, (hote.attente.fin || 0) - (hote.attente.debut || 0))))
    onVisibleChanged: if (visible) { minute = chaines.minute(); forceActiveFocus() }
    // Les mêmes gestes que les raccourcis posés plus bas, pour les touches qui n'y passent pas : celles de la
    // télécommande sur téléphone arrivent comme des événements ordinaires, que les raccourcis ne voient pas.
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Escape || event.key === Qt.Key_Back || event.key === Qt.Key_Backspace) hote.fermerAttente()
        else if (event.key === Qt.Key_Up || event.key === Qt.Key_PageUp) hote.zapperDepuisAttente(1)
        else if (event.key === Qt.Key_Down || event.key === Qt.Key_PageDown) hote.zapperDepuisAttente(-1)
        event.accepted = true
    }
    Accessible.role: Accessible.Pane
    Accessible.name: Jetons.phrase(qsTr("Chaîne %1, %2. %3, le film du soir, commence à %4"), hote.attente.chaine, hote.attente.nom, hote.attente.titre, hote.attente.heure)
        + (aFiche ? ". " + (hote.attente.detail || "") + ". " + (fiche.resume || "") : "")
        + (demain.titre !== undefined ? " " + Jetons.phrase(qsTr("Demain à %1 : %2."), demain.heure, demain.titre) : "")
    Timer {
        interval: 1000; repeat: true; running: ecranAttente.visible
        onTriggered: {
            ecranAttente.minute = chaines.minute()
            // L'heure est venue (ou le jour a changé) : on reprend l'antenne, qui lance le film du soir.
            if (ecranAttente.minute >= hote.attente.fin || ecranAttente.minute < hote.attente.debut) hote.ouvrirChaine(hote.attente.chaine, -1)
        }
    }
    // L'écran couvre la page : un clic ne doit pas atteindre ce qui est dessous.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    Row {
        anchors.fill: parent
        opacity: ecranAttente.opaciteBarres
        Repeater {
            model: Jetons.rayons
            Rectangle { required property var modelData; width: ecranAttente.width / Jetons.rayons.length; height: ecranAttente.height; color: modelData.encre }
        }
    }
    Titre {
        id: nomChaineAttente
        x: hote.marge; y: hote.marge
        text: (hote.attente.chaine || "") + " · " + (hote.attente.nom || "")
        color: Jetons.crete
    }
    Column {
        anchors { right: parent.right; top: parent.top; margins: hote.marge }
        Titre { anchors.right: parent.right; taille: 2.2 * Jetons.u; graisse: 800; color: Jetons.crete; font.features: ({ "tnum": 1 })
            text: Jetons.heureCourte(ecranAttente.minute); Accessible.ignored: true }
    }
    Rectangle {
        id: cartoucheAttente
        anchors.horizontalCenter: parent.horizontalCenter
        // Centré avec le bandeau « Demain » rangé dessous ; dans une petite fenêtre, il reste sous le nom de la chaîne.
        readonly property real hauteurEnsemble: height + (bandeauDemain.visible ? bandeauDemain.height + bandeauDemain.ecart : 0)
        y: Math.max(nomChaineAttente.y + nomChaineAttente.height + Jetons.u, (parent.height - hauteurEnsemble) / 2)
        width: Math.min((ecranAttente.aFiche ? 62 : 46) * Jetons.u, parent.width * 0.86)
        height: Math.max(affiche.visible ? affiche.height : 0, textesAttente.height) + 4 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.trait
        // L'affiche du film, au format des cartes du rayon Films (2/3) et sous le même filet.
        Image {
            id: affiche
            visible: source.toString() !== ""
            x: 2 * Jetons.u
            anchors.verticalCenter: parent.verticalCenter
            // Bornée par la hauteur de l'écran : dans une petite fenêtre, le cartouche ne doit pas couvrir le nom de la chaîne.
            width: Math.min(13 * Jetons.u, ecranAttente.height * ecranAttente.partAfficheMax); height: 1.5 * width
            source: ecranAttente.fiche.vignette || ""
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            sourceSize.width: 480
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 0.25 * Jetons.u; color: Jetons.rayon("Films").encre }
        }
        Column {
            id: textesAttente
            // Avec une fiche, les textes se lisent à gauche, comme une page ; sans elle, l'horloge reste au centre.
            readonly property int cote: ecranAttente.aFiche ? Text.AlignLeft : Text.AlignHCenter
            anchors { left: affiche.visible ? affiche.right : parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 2 * Jetons.u }
            spacing: 0.7 * Jetons.u
            // En grand, l'heure du film et non l'heure qu'il est : « 20:47 » se lisait comme l'heure de début
            // (audit designer 0.61, I8). L'heure courante est en petit, en haut à droite.
            Titre {
                width: parent.width; horizontalAlignment: textesAttente.cote
                taille: (ecranAttente.aFiche ? 0.8 : 1) * ecranAttente.tailleHorloge; graisse: 800; color: Jetons.crete; font.features: ({ "tnum": 1 })
                text: Jetons.heureDite(hote.attente.fin || 0)
                Accessible.ignored: true
            }
            Titre {
                width: parent.width; horizontalAlignment: textesAttente.cote
                taille: 1.1 * Jetons.u; graisse: 600; color: Jetons.texte2
                text: ecranAttente.reste < 1 ? qsTr("Dans moins d'une minute") : qsTr("Dans %n minute(s)", "", Math.ceil(ecranAttente.reste))
            }
            Titre { width: parent.width; horizontalAlignment: textesAttente.cote; elide: Text.ElideRight; taille: 1.6 * Jetons.u; color: Jetons.crete; text: hote.attente.titre || "" }
            Texte {
                width: parent.width; horizontalAlignment: textesAttente.cote
                text: ecranAttente.aFiche ? hote.attente.detail || "" : Jetons.phrase(qsTr("Le film du soir commence à %1"), hote.attente.heure)
            }
            Texte {
                visible: text !== ""
                width: parent.width; wrapMode: Text.WordWrap; elide: Text.ElideRight; maximumLineCount: ecranAttente.lignesResumeMax
                color: Jetons.texte2
                text: ecranAttente.fiche.resume || ""
            }
            Item { width: 1; height: 0.6 * Jetons.u }
            // Le filet avance jusqu'à l'heure du film, à l'encre des Films.
            Rectangle {
                width: parent.width * (ecranAttente.aFiche ? 1 : 0.8); height: 0.2 * Jetons.u; color: Jetons.surface2
                x: (parent.width - width) / 2
                Rectangle { width: parent.width * ecranAttente.part; height: parent.height; color: Jetons.rayon("Films").encre }
            }
            Item { width: 1; height: 0.3 * Jetons.u }
            Texte {
                width: parent.width; horizontalAlignment: textesAttente.cote; color: Jetons.texte2
                wrapMode: Text.WordWrap; elide: Text.ElideNone
                taille: (Jetons.canape ? 1 : 0.85) * Jetons.u
                text: Jetons.canape ? qsTr("Flèches haut et bas : changer de chaîne · Retour : quitter") : qsTr("Flèches haut et bas : changer de chaîne · Échap : quitter")
            }
        }
    }
    // Le film de demain : une prévision (voir chaines._film_de_demain), absente quand il ne reste rien à voir.
    Rectangle {
        id: bandeauDemain
        readonly property real ecart: 1.5 * Jetons.u
        visible: ecranAttente.demain.titre !== undefined
        anchors { top: cartoucheAttente.bottom; topMargin: ecart; horizontalCenter: cartoucheAttente.horizontalCenter }
        width: cartoucheAttente.width
        height: 2.8 * Jetons.u
        color: Jetons.fond
        Rectangle { width: 0.3 * Jetons.u; height: parent.height; color: Jetons.rayon("Films").encre }
        Titre {
            id: surtitreDemain
            x: 1.3 * Jetons.u
            anchors.verticalCenter: parent.verticalCenter
            taille: 0.72 * Jetons.u; graisse: 600; color: Jetons.texte2
            text: Jetons.phrase(qsTr("DEMAIN À %1"), (ecranAttente.demain.heure || "").toUpperCase())
        }
        Texte {
            anchors { left: surtitreDemain.right; leftMargin: 1.5 * Jetons.u; right: parent.right; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
            text: (ecranAttente.demain.titre || "") + " · " + (ecranAttente.demain.detail || "")
        }
    }
    // Raccourcis de l'écran d'attente (les touches du téléphone passent par Keys, plus haut).
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: hote.enAttente && !hote.aideOuverte; onActivated: hote.fermerAttente() }
    Shortcut { sequences: ["Up", "PgUp"]; enabled: hote.enAttente && !hote.aideOuverte; onActivated: hote.zapperDepuisAttente(1) }
    Shortcut { sequences: ["Down", "PgDown"]; enabled: hote.enAttente && !hote.aideOuverte; onActivated: hote.zapperDepuisAttente(-1) }
}
