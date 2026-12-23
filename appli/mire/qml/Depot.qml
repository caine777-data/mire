// Déposer dans la fenêtre depuis l'Explorateur ou le Finder : un fichier se lit, comme s'il avait été double-cliqué ;
// un dossier demande dans quel rayon le ranger. Pendant le geste, un cadre dit ce qui va se passer.
// Le tri des fichiers et des dossiers se fait hors du fil d'interface (voir ouvrir_fichier.py) : un NAS endormi figerait la fenêtre.
import QtQuick

Item {
    id: depot
    required property var hote
    property bool ouverte: false        // la question du rayon est posée
    property var dossiers: []           // [{ nom, adresse }]
    property var rendre: null           // l'élément à qui rendre le focus

    function demander(deposes) {
        if (hote.profilEnfant) { hote.dire("Le profil « " + hote.profil.nom + " » ne peut pas ajouter de dossier."); return }
        if (hote.videoOuverte) { hote.dire("Arrêtez la lecture, puis déposez le dossier pour l'ajouter à Mire."); return }
        if (hote.visiteOuverte) hote.quitterVisite()
        if (!ouverte) rendre = hote.activeFocusItem
        dossiers = deposes
        ouverte = true
        // Au Bureau, le blanc du focus sur le premier rayon le ferait croire choisi : Tab y mène.
        if (Jetons.canape) rayons.itemAt(0).forceActiveFocus(); else forceActiveFocus()
    }
    function ranger(rayon) {
        for (const d of dossiers) bibliotheque.ajouterDossier(d.adresse, rayon)
        hote.dire((dossiers.length > 1 ? dossiers.length + " dossiers ajoutés" : "« " + dossiers[0].nom + " » ajouté") + " au rayon " + rayon + ". Les titres arrivent.")
        fermer()
    }
    function fermer() {
        ouverte = false
        Qt.callLater(() => { if (rendre && rendre.visible) rendre.forceActiveFocus(); else hote.rendreFocusALaPage() })
    }
    Connections { target: ouvreur; function onDossiersDeposes(deposes) { depot.demander(deposes) } }
    Connections { target: depot.hote; function onVideoOuverteChanged() { if (depot.hote.videoOuverte) depot.ouverte = false } }

    DropArea {
        id: zone
        property bool aLire: false
        anchors.fill: parent
        // Ni pendant le choix du profil, ni quand c'est une carte de Mire qui glisse vers une playlist.
        enabled: !depot.hote.suspendue && !depot.hote.quiRegardeOuvert && !depot.ouverte && !Jetons.glisse
        onEntered: drag => {
            drag.accepted = drag.hasUrls
            if (drag.hasUrls) aLire = ouvreur.seLisent(drag.urls)
        }
        onDropped: drop => {
            // Copie, jamais déplacement : l'Explorateur effacerait le fichier d'origine.
            drop.accept(Qt.CopyAction)
            ouvreur.deposer(drop.urls)
        }
    }
    Rectangle {
        visible: zone.containsDrag
        anchors.fill: parent
        color: "#800c0c0c"
        Rectangle { anchors.fill: parent; anchors.margins: 0.8 * Jetons.u; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete }
        Rectangle {
            anchors.centerIn: parent
            width: annonce.implicitWidth + 3.6 * Jetons.u; height: annonce.implicitHeight + 2 * Jetons.u
            color: Jetons.fond; border.width: 1; border.color: Jetons.crete
            Titre { id: annonce; anchors.centerIn: parent; text: zone.aLire ? "Déposez pour lire" : "Déposez dans Mire"; color: Jetons.crete; taille: 1.5 * Jetons.u }
        }
    }

    // --- Un dossier : dans quel rayon ? ---
    Accessible.role: Accessible.Dialog
    Accessible.name: "Ajouter un dossier"
    Accessible.ignored: !ouverte
    Keys.onPressed: event => {
        if (!ouverte) return
        if (event.key === Qt.Key_Escape || event.key === Qt.Key_Backspace || event.key === Qt.Key_Back) { event.accepted = true; fermer(); return }
        hote.toucheSpatiale(event, contenu, () => {}, () => {}, () => {})
    }
    Rectangle {
        visible: depot.ouverte
        anchors.fill: parent
        color: "#b80c0c0c"
        MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onClicked: depot.fermer(); onWheel: molette => molette.accepted = true }
        Rectangle {
            anchors.centerIn: parent
            width: Math.min(34 * Jetons.u, parent.width - 4 * Jetons.u)
            height: contenu.height + 3 * Jetons.u
            color: Jetons.surface
            border.width: 1
            border.color: Jetons.traitChamp
            MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
            Column {
                id: contenu
                x: 1.5 * Jetons.u; y: 1.5 * Jetons.u
                width: parent.width - 3 * Jetons.u
                spacing: Jetons.u
                Titre {
                    width: parent.width; taille: 1.3 * Jetons.u
                    text: depot.dossiers.length > 1 ? "Ajouter " + depot.dossiers.length + " dossiers" : "Ajouter « " + (depot.dossiers[0]?.nom || "") + " »"
                }
                Texte { width: parent.width; color: Jetons.texte2; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: "Dans quel rayon ? Vos fichiers restent où ils sont." }
                Flow {
                    width: parent.width
                    spacing: 0.6 * Jetons.u
                    Repeater {
                        id: rayons
                        model: ["Films", "Séries", "Vidéos perso", "Musique"].concat(Jetons.personnels.map(c => c.nom))
                        Bouton { required property string modelData; largeurMax: contenu.width; texte: modelData; onClique: depot.ranger(modelData) }
                    }
                }
                Bouton { texte: "Annuler"; onClique: depot.fermer() }
            }
        }
    }
}
