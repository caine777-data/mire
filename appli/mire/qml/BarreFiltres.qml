// Sous le titre d'un rayon : les filtres (genre, décennie, pas encore vus) et, pour une catégorie
// personnelle, de quoi la renommer ou la retirer. Les filtres restent repliés tant qu'on ne les demande pas :
// une vingtaine de genres ouverts en permanence mangeraient la place des jaquettes.
import QtQuick
import QtQuick.Controls

Column {
    id: barre
    property string rayon: ""
    property bool perso: false                // une catégorie personnelle : elle seule se renomme et se retire
    property color encre: Jetons.crete
    property color surEncre: Jetons.fond
    property var possibles: ({ genres: [], genresDits: [], decennies: [] })
    property string genre: ""
    property int decennie: 0
    property bool nonVus: false
    // Ordre de la grille, retenu par rayon dans les réglages (« tri@Films ») ; le rayon Musique garde ses albums par artiste.
    property string ordre: "titre"
    readonly property bool triable: rayon !== "" && rayon !== "Musique"
    property bool ouvert: false
    property bool renommage: false
    property string refus: ""                 // pourquoi le nouveau nom est refusé, dit par la bibliothèque
    readonly property int nombreActifs: (genre !== "" ? 1 : 0) + (decennie !== 0 ? 1 : 0) + (nonVus ? 1 : 0)
    // Un rayon sans genre ni année connus (fiches pas encore arrivées) garde tout de même « pas encore vus ».
    readonly property real largeurLibelle: 5.5 * Jetons.u
    readonly property int delaiConfirmationMs: 4000
    signal renommer(string nom)
    signal retirer()
    spacing: 0.6 * Jetons.u

    function relire() { possibles = bibliotheque.filtresPossibles(rayon) }
    function appliquer() { bibliotheque.filtrer(genre, decennie, nonVus) }
    function vider() {
        // « Tout montrer » s'efface en servant : le focus passe à « Filtres », sinon la télécommande n'a plus rien en main.
        const avaitLeFocus = boutonToutMontrer.activeFocus
        genre = ""; decennie = 0; nonVus = false
        if (avaitLeFocus) boutonFiltres.forceActiveFocus()
        appliquer()
    }
    function annulerRenommage() { renommage = false; refus = ""; boutonRenommer.forceActiveFocus() }
    // La bibliothèque oublie les filtres en changeant de rayon : la barre fait de même, sans la rappeler.
    function oublier() { genre = ""; decennie = 0; nonVus = false; relire() }
    onRayonChanged: { oublier(); ouvert = false; renommage = false; refus = ""
                      ordre = rayon !== "" ? reglages.valeur("tri@" + rayon) : "titre" }
    function trier(v) { ordre = v; reglages.regler("tri@" + rayon, v); bibliotheque.retrier() }

    // Passe à la ligne au lieu de sortir de l'écran : fenêtre étroite, filtre posé, catégorie personnelle en Canapé.
    Flow {
        id: commandes
        width: barre.width
        spacing: 0.6 * Jetons.u
        Bouton {
            id: boutonFiltres
            texte: barre.nombreActifs > 0 ? Jetons.phrase(qsTr("Filtres (%1)"), barre.nombreActifs) : qsTr("Filtres")
            retenu: barre.ouvert || barre.nombreActifs > 0
            onClique: { barre.ouvert = !barre.ouvert; if (barre.ouvert) barre.relire() }
        }
        Bouton { id: boutonToutMontrer; visible: barre.nombreActifs > 0; texte: qsTr("Tout montrer"); onClique: barre.vider() }
        // Trier, à côté des filtres (audit designer 0.65, I10) : le mot et ses choix passent à la ligne ensemble.
        Item {
            id: groupeTrier
            // Écarté des filtres par une marge, ce n'en est pas un ; en début de ligne, la marge n'a plus rien à séparer.
            // Calculé sur les largeurs, pas sur la place obtenue : la place dépend de cette marge, la liaison tournerait en rond.
            readonly property real avant: boutonFiltres.width + (boutonToutMontrer.visible ? boutonToutMontrer.width + commandes.spacing : 0) + commandes.spacing
            readonly property real marge: avant + 0.8 * Jetons.u + contenuTrier.implicitWidth <= commandes.width ? 0.8 * Jetons.u : 0
            visible: barre.triable && !barre.renommage
            width: marge + contenuTrier.implicitWidth; height: boutonFiltres.height
            Row {
                id: contenuTrier
                x: groupeTrier.marge
                anchors.verticalCenter: parent.verticalCenter
                spacing: 0.6 * Jetons.u
                Texte { text: qsTr("Trier"); color: Jetons.texte2; anchors.verticalCenter: parent.verticalCenter }
                Choix {
                    anchors.verticalCenter: parent.verticalCenter
                    // Une série n'a pas de durée à elle : l'ordre par durée n'y voudrait rien dire.
                    options: [{ v: "titre", t: qsTr("Titre") }, { v: "ajout", t: qsTr("Ajout") }, { v: "annee", t: qsTr("Année") }]
                             .concat(barre.rayon === "Séries" ? [] : [{ v: "duree", t: qsTr("Durée") }])
                    valeur: barre.ordre
                    onChoisi: v => barre.trier(v)
                }
            }
        }
        Bouton { id: boutonRenommer; visible: barre.perso && !barre.renommage; texte: qsTr("Renommer"); onClique: { barre.renommage = true; nouveauNom.text = barre.rayon; nouveauNom.forceActiveFocus(); nouveauNom.selectAll() } }
        TextField {
            id: nouveauNom
            visible: barre.renommage
            width: 16 * Jetons.u; height: 2.9 * Jetons.u
            Accessible.name: qsTr("Nouveau nom de la catégorie")
            font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
            color: Jetons.texte; leftPadding: 0.9 * Jetons.u
            background: Rectangle { color: Jetons.surface; border.width: nouveauNom.activeFocus ? 0.2 * Jetons.u : 1; border.color: nouveauNom.activeFocus ? Jetons.crete : Jetons.traitChamp }
            onAccepted: barre.renommer(text)
            Keys.onEscapePressed: barre.annulerRenommage()
        }
        Bouton { visible: barre.renommage; texte: qsTr("Valider"); principal: true; encre: barre.encre; surEncre: barre.surEncre; onClique: barre.renommer(nouveauNom.text) }
        Bouton { visible: barre.renommage; texte: qsTr("Annuler"); onClique: barre.annulerRenommage() }
        // Retirer demande un second appui : un clic de trop ne doit pas défaire un rangement.
        Item {
            id: placeRetirer
            // La place se compte toujours sur « Retirer la catégorie » : si elle suivait la demande de confirmation, plus
            // longue, le bouton passerait à la ligne entre les deux appuis et le second tomberait à côté.
            visible: barre.perso && !barre.renommage
            width: mesureRetirer.implicitWidth; height: boutonRetirer.height
            Bouton { id: mesureRetirer; visible: false; texte: qsTr("Retirer la catégorie") }
            Bouton { id: mesureDemande; visible: false; texte: qsTr("Confirmer : ses titres iront dans Films") }
            Bouton {
                id: boutonRetirer
                // Dernier de la ligne : la demande entière déborde à sa droite quand il y a la place, sinon elle s'écrit dessous.
                readonly property bool demandeTient: placeRetirer.x + mesureDemande.implicitWidth <= commandes.width
                property bool aConfirmer: false
                texte: !aConfirmer ? mesureRetirer.texte : demandeTient ? mesureDemande.texte : qsTr("Confirmer")
                onClique: { if (aConfirmer) { aConfirmer = false; barre.retirer() } else { aConfirmer = true; oubli.restart() } }
                Timer { id: oubli; interval: barre.delaiConfirmationMs; onTriggered: boutonRetirer.aConfirmer = false }
            }
        }
    }
    Texte { visible: boutonRetirer.aConfirmer && !boutonRetirer.demandeTient; text: qsTr("Si vous confirmez, ses titres iront dans Films.") }
    Texte { visible: barre.refus !== ""; text: barre.refus; color: Jetons.crete }

    Row {
        visible: barre.ouvert && barre.possibles.genres.length > 0
        spacing: Jetons.u
        Texte { width: barre.largeurLibelle; text: qsTr("Genre"); color: Jetons.texte2; topPadding: 0.7 * Jetons.u }
        Choix {
            width: barre.width - barre.largeurLibelle - Jetons.u
            options: [{ v: "", t: qsTr("Tous") }].concat(barre.possibles.genres.map((g, rang) => ({ v: g, t: barre.possibles.genresDits[rang] })))
            valeur: barre.genre
            onChoisi: v => { barre.genre = v; barre.appliquer() }
        }
    }
    Row {
        visible: barre.ouvert && barre.possibles.decennies.length > 0
        spacing: Jetons.u
        Texte { width: barre.largeurLibelle; text: qsTr("Années"); color: Jetons.texte2; topPadding: 0.7 * Jetons.u }
        Choix {
            width: barre.width - barre.largeurLibelle - Jetons.u
            options: [{ v: 0, t: qsTr("Toutes") }].concat(barre.possibles.decennies.map(d => ({ v: d, t: String(d) })))
            valeur: barre.decennie
            onChoisi: v => { barre.decennie = v; barre.appliquer() }
        }
    }
    Row {
        visible: barre.ouvert
        spacing: Jetons.u
        Texte { width: barre.largeurLibelle; text: qsTr("Vus"); color: Jetons.texte2; topPadding: 0.7 * Jetons.u }
        Choix {
            options: [{ v: false, t: qsTr("Tous") }, { v: true, t: qsTr("Pas encore vus") }]
            valeur: barre.nonVus
            onChoisi: v => { barre.nonVus = v; barre.appliquer() }
        }
    }
}
