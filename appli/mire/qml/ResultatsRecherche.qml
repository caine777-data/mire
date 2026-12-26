// Résultats d'une recherche, une rangée par rayon (audit designer 0.65, I11) : la plus fournie d'abord, chacune au
// format de son rayon (affiche, 16/9, carré), avec en tête ce qui regroupe (saga, série, album). Le rangement est fait
// par la bibliothèque (recherche.py) ; ici on ne fait que dessiner et circuler.
// Gestes : un clic ou OK ouvre la carte, Menu ouvre son cartouche ; en Canapé, Haut et Bas changent de rangée,
// Gauche depuis la première carte rend la colonne des rayons.
import QtQuick
import QtQuick.Controls.Basic

Flickable {
    id: resultats
    required property var hote
    required property var boutonHaut          // au-dessus de la première rangée : le champ de recherche
    property var rangees: []
    // La page déborde à gauche de la place du contour de la plus large de ses cartes : elle rogne ce qui en sort.
    readonly property real largeurAffiche: 10 * Jetons.u
    readonly property real largeurPaysage: 16 * Jetons.u
    readonly property real reculDesCartes: 0.5 * Jetons.u        // comme les rangées de l'accueil
    readonly property real debord: Jetons.placeDuContour(largeurPaysage)
    contentHeight: colonne.height + 2 * Jetons.u
    clip: true
    boundsBehavior: Flickable.StopAtBounds

    function relire() { rangees = bibliotheque.resultatsParRayon() }
    Connections { target: modeleRayon; enabled: resultats.visible; function onNombreChanged() { resultats.relire() } }
    onVisibleChanged: if (visible) relire()

    // Les listes des rangées affichées, de haut en bas (le Repeater ne les expose pas autrement).
    function listes() {
        const trouvees = []
        for (let i = 0; i < repeteur.count; ++i) { const r = repeteur.itemAt(i); if (r) trouvees.push(r.liste) }
        return trouvees
    }
    function entrer() {
        const premiere = listes()[0]
        if (premiere) entrerDans(premiere)
    }
    function entrerDans(liste) {
        if (liste.currentIndex < 0 || liste.currentIndex >= liste.count) liste.currentIndex = 0
        liste.forceActiveFocus()
        // La rangée qui prend le focus se montre entière : la page défile d'elle-même.
        const haut = liste.parent.y, bas = haut + liste.parent.height
        if (haut < contentY) contentY = haut
        else if (bas > contentY + height) contentY = Math.min(bas - height, contentHeight - height)
    }
    function voisine(liste, pas) {
        const toutes = listes()
        const cible = toutes[toutes.indexOf(liste) + pas]
        if (cible) entrerDans(cible)
        else if (pas < 0) boutonHaut.forceActiveFocus()
        else hote.entrerPied()
    }
    // Une saga, une série ou un album s'ouvrent dans leur rayon, comme depuis l'accueil ; un titre se lit ou s'ouvre
    // comme dans son rayon : un film trouvé montre sa page (ouvrirCarte, qui enchaîne sur les titres trouvés).
    function ouvrir(chemin, rayon) {
        if (/^(saga|serie|album):/.test(chemin)) hote.ouvrirRecent(chemin)
        else {
            const chemins = bibliotheque.cheminsRayon()
            quittee = { chemin: chemin, defilement: contentY }
            hote.ouvrirCarte(chemin, chemins.indexOf(chemin), rayon)
        }
    }
    // Page d'un film refermée : la carte qui l'avait ouverte. Les rangées ont été refaites entre-temps, d'où le chemin.
    property var quittee: null
    function reprendre() {
        const place = quittee ? rangees.findIndex(r => r.cartes.some(c => c.chemin === quittee.chemin)) : -1
        if (place < 0) { entrer(); return }
        const liste = listes()[place]
        liste.currentIndex = rangees[place].cartes.findIndex(c => c.chemin === quittee.chemin)
        contentY = quittee.defilement
        entrerDans(liste)
    }

    Column {
        id: colonne
        x: resultats.debord - resultats.reculDesCartes
        width: resultats.width - x
        spacing: 1.4 * Jetons.u
        Repeater {
            id: repeteur
            model: resultats.rangees
            Column {
                id: rangee
                required property var modelData
                property alias liste: rangeeDeCartes
                readonly property string format: modelData.format
                width: colonne.width
                spacing: 0.7 * Jetons.u
                Rectangle { width: parent.width - hote.marge; height: 1; color: Jetons.trait }
                Row {
                    spacing: 0.8 * Jetons.u
                    Titre { text: Jetons.nomDuRayon(rangee.modelData.rayon); taille: 1.05 * Jetons.u }
                    Texte { text: rangee.modelData.detail; color: Jetons.texte2; anchors.baseline: parent.children[0].baseline }
                }
                ListView {
                    id: rangeeDeCartes
                    Accessible.role: Accessible.List
                    Accessible.name: Jetons.nomDuRayon(rangee.modelData.rayon)
                    readonly property real largeurCarte: rangee.format === "paysage" ? resultats.largeurPaysage : resultats.largeurAffiche
                    readonly property real hauteurImage: rangee.format === "paysage" ? largeurCarte * 9 / 16
                                                       : rangee.format === "carre" ? largeurCarte : largeurCarte * 1.5
                    width: parent.width
                    height: hauteurImage + (Jetons.canape ? 5.5 : 4.2) * Jetons.u
                    orientation: ListView.Horizontal
                    spacing: Jetons.u
                    leftMargin: resultats.reculDesCartes
                    model: rangee.modelData.cartes
                    activeFocusOnTab: true
                    delegate: Carte {
                        id: carte
                        required property var modelData
                        chemin: modelData.chemin; titre: modelData.titre; sousTitre: modelData.sousTitre
                        rayon: modelData.rayon; genre: modelData.genre; avance: modelData.avance; vu: modelData.vu
                        vignette: modelData.vignette; duree: modelData.duree; serie: modelData.serie; repere: modelData.repere
                        titreEpisode: modelData.titreEpisode; sousTitreCourt: modelData.sousTitreCourt; aVersions: modelData.aVersions
                        paysage: rangee.format === "paysage"
                        largeur: rangeeDeCartes.largeurCarte
                        montrerEncre: false        // la rangée dit déjà le rayon
                        y: 0.6 * Jetons.u
                        enFocus: ListView.isCurrentItem && rangeeDeCartes.activeFocus
                        onOuvrir: resultats.ouvrir(chemin, rangee.modelData.rayon)
                        onMenu: if (!/^(album|station):/.test(chemin)) hote.ouvrirCartouche(chemin, carte)
                    }
                    Keys.onReturnPressed: if (currentItem) resultats.ouvrir(currentItem.chemin, rangee.modelData.rayon)
                    Keys.onLeftPressed: event => { if (Jetons.canape && currentIndex <= 0) hote.focusRail(); else event.accepted = false }
                    Keys.onUpPressed: event => { if (Jetons.canape) resultats.voisine(rangeeDeCartes, -1); else event.accepted = false }
                    Keys.onDownPressed: event => { if (Jetons.canape) resultats.voisine(rangeeDeCartes, 1); else event.accepted = false }
                    FonduDroit { liste: rangeeDeCartes }
                }
            }
        }
    }
}
