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
    property var possibles: ({ genres: [], decennies: [] })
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
    function vider() { genre = ""; decennie = 0; nonVus = false; appliquer() }
    // La bibliothèque oublie les filtres en changeant de rayon : la barre fait de même, sans la rappeler.
    onRayonChanged: { genre = ""; decennie = 0; nonVus = false; ouvert = false; renommage = false; refus = ""; relire()
                      ordre = rayon !== "" ? reglages.valeur("tri@" + rayon) : "titre" }
    function trier(v) { ordre = v; reglages.regler("tri@" + rayon, v); bibliotheque.retrier() }

    Row {
        spacing: 0.6 * Jetons.u
        Bouton {
            texte: barre.nombreActifs > 0 ? "Filtres (" + barre.nombreActifs + ")" : "Filtres"
            retenu: barre.ouvert || barre.nombreActifs > 0
            onClique: { barre.ouvert = !barre.ouvert; if (barre.ouvert) barre.relire() }
        }
        Bouton { visible: barre.nombreActifs > 0; texte: "Tout montrer"; onClique: barre.vider() }
        // Trier, à côté des filtres (audit designer 0.65, I10). Écarté d'eux par une marge : ce n'est pas un filtre.
        Item { visible: barre.triable && !barre.renommage; width: 0.8 * Jetons.u; height: 1 }
        Texte { visible: barre.triable && !barre.renommage; text: "Trier"; color: Jetons.texte2; anchors.verticalCenter: parent.verticalCenter }
        Choix {
            visible: barre.triable && !barre.renommage
            anchors.verticalCenter: parent.verticalCenter
            // Une série n'a pas de durée à elle : l'ordre par durée n'y voudrait rien dire.
            options: [{ v: "titre", t: "Titre" }, { v: "ajout", t: "Ajout" }, { v: "annee", t: "Année" }]
                     .concat(barre.rayon === "Séries" ? [] : [{ v: "duree", t: "Durée" }])
            valeur: barre.ordre
            onChoisi: v => barre.trier(v)
        }
        Bouton { visible: barre.perso && !barre.renommage; texte: "Renommer"; onClique: { barre.renommage = true; nouveauNom.text = barre.rayon; nouveauNom.forceActiveFocus(); nouveauNom.selectAll() } }
        TextField {
            id: nouveauNom
            visible: barre.renommage
            width: 16 * Jetons.u; height: 2.9 * Jetons.u
            Accessible.name: "Nouveau nom de la catégorie"
            font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
            color: Jetons.texte; leftPadding: 0.9 * Jetons.u
            background: Rectangle { color: Jetons.surface; border.width: nouveauNom.activeFocus ? 0.2 * Jetons.u : 1; border.color: nouveauNom.activeFocus ? Jetons.crete : Jetons.traitChamp }
            onAccepted: barre.renommer(text)
            Keys.onEscapePressed: { barre.renommage = false; barre.refus = "" }
        }
        Bouton { visible: barre.renommage; texte: "Valider"; principal: true; encre: barre.encre; surEncre: barre.surEncre; onClique: barre.renommer(nouveauNom.text) }
        Bouton { visible: barre.renommage; texte: "Annuler"; onClique: { barre.renommage = false; barre.refus = "" } }
        // Retirer demande un second appui : un clic de trop ne doit pas défaire un rangement.
        Bouton {
            id: boutonRetirer
            property bool aConfirmer: false
            visible: barre.perso && !barre.renommage
            texte: aConfirmer ? "Confirmer : ses titres iront dans Films" : "Retirer la catégorie"
            onClique: { if (aConfirmer) { aConfirmer = false; barre.retirer() } else { aConfirmer = true; oubli.restart() } }
            Timer { id: oubli; interval: barre.delaiConfirmationMs; onTriggered: boutonRetirer.aConfirmer = false }
        }
    }
    Texte { visible: barre.refus !== ""; text: barre.refus; color: Jetons.crete }

    Row {
        visible: barre.ouvert && barre.possibles.genres.length > 0
        spacing: Jetons.u
        Texte { width: barre.largeurLibelle; text: "Genre"; color: Jetons.texte2; topPadding: 0.7 * Jetons.u }
        Choix {
            width: barre.width - barre.largeurLibelle - Jetons.u
            options: [{ v: "", t: "Tous" }].concat(barre.possibles.genres.map(g => ({ v: g, t: g })))
            valeur: barre.genre
            onChoisi: v => { barre.genre = v; barre.appliquer() }
        }
    }
    Row {
        visible: barre.ouvert && barre.possibles.decennies.length > 0
        spacing: Jetons.u
        Texte { width: barre.largeurLibelle; text: "Années"; color: Jetons.texte2; topPadding: 0.7 * Jetons.u }
        Choix {
            width: barre.width - barre.largeurLibelle - Jetons.u
            options: [{ v: 0, t: "Toutes" }].concat(barre.possibles.decennies.map(d => ({ v: d, t: String(d) })))
            valeur: barre.decennie
            onChoisi: v => { barre.decennie = v; barre.appliquer() }
        }
    }
    Row {
        visible: barre.ouvert
        spacing: Jetons.u
        Texte { width: barre.largeurLibelle; text: "Vus"; color: Jetons.texte2; topPadding: 0.7 * Jetons.u }
        Choix {
            options: [{ v: false, t: "Tous" }, { v: true, t: "Pas encore vus" }]
            valeur: barre.nonVus
            onChoisi: v => { barre.nonVus = v; barre.appliquer() }
        }
    }
}
