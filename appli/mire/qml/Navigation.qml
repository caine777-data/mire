// Déplacement du focus à la télécommande (mode Canapé), sorti de Principal.qml : d'un bouton à ses voisins déclarés,
// ou à l'élément le plus proche dans le sens de la flèche, en faisant défiler la page au besoin. Rien d'ici ne connaît
// une page en particulier. Les autres composants n'appellent pas ce fichier : ils passent par « hote.toucheSpatiale »,
// « hote.premierFocus »..., relais gardés dans Principal.qml. La règle de focus est écrite dans AGENTS.md (lot B1).
import QtQuick
import Mire

QtObject {
    required property var hote              // la fenêtre principale (id « fenetre »)
    required property Item barreClaire      // la barre de la musique : Bas sans cible y mène, sauf si l'on y est déjà

    // Flèches d'un bouton vers ses voisins. « voisins » : { gauche, droite, haut, bas }, chacun un élément, une fonction,
    // ou une liste dont le premier élément visible l'emporte (un bouton masqué laisse passer au suivant).
    function toucheVoisins(event, voisins) {
        if (!Jetons.canape) return
        const sens = event.key === Qt.Key_Left ? "gauche" : event.key === Qt.Key_Right ? "droite"
                   : event.key === Qt.Key_Up ? "haut" : event.key === Qt.Key_Down ? "bas" : ""
        if (sens === "") return
        event.accepted = true
        for (const cible of [].concat(voisins[sens] || [])) {
            if (typeof cible === "function") { cible(); return }
            if (cible && cible.visible && cible.enabled) { cible.forceActiveFocus(); return }
        }
    }
    // Tous les boutons visibles sous un élément, dans l'ordre où ils sont déclarés.
    function boutonsDe(racine, trouves) {
        for (const enfant of racine.children) {
            if (!enfant.visible) continue
            if (enfant.texte !== undefined && enfant.clique !== undefined) trouves.push(enfant)
            else boutonsDe(enfant, trouves)
        }
        return trouves
    }
    // --- Télécommande : navigation par voisinage, pour les pages faites de boutons (fiche, « Sans fiche », Réglages,
    // Playlists, volet « Image et son »). La flèche mène à l'élément atteignable le plus proche dans sa direction. ---
    readonly property real poidsAvance: 13      // la distance dans le sens de la flèche pèse bien plus que l'écart de travers : on va d'abord à la ligne voisine
    function atteignables(racine, trouves) {
        for (const enfant of racine.children) {
            if (!enfant.visible || enfant.enabled === false) continue
            // Un élément atteignable n'est pas fouillé : une grille ou un bouton gère lui-même ce qu'il contient.
            if (enfant.activeFocusOnTab === true && enfant.width > 0 && enfant.height > 0) trouves.push(enfant)
            else atteignables(enfant, trouves)
        }
        return trouves
    }
    function centre(element) { return element.mapToItem(null, element.width / 2, element.height / 2) }
    function montrerEntier(element) {
        // Dans une page qui défile, l'élément qui reçoit le focus est ramené dans la partie visible.
        for (let parent = element.parent; parent; parent = parent.parent) {
            const defilant = parent.parent
            if (!defilant || defilant.contentItem !== parent || defilant.contentY === undefined) continue
            const haut = element.mapToItem(parent, 0, 0).y
            const marge = 2 * Jetons.u
            if (haut - marge < defilant.contentY) defilant.contentY = Math.max(0, haut - marge)
            else if (haut + element.height + marge > defilant.contentY + defilant.height) {
                // Pas au-delà de la fin : après la dernière ligne, le « Bas » suivant ne faisait que revenir de ce trop-plein.
                const fin = defilant.originY + defilant.contentHeight + defilant.bottomMargin - defilant.height
                defilant.contentY = Math.max(defilant.contentY, Math.min(fin, haut + element.height + marge - defilant.height))
            }
            return
        }
    }
    function prendreFocus(element) { element.forceActiveFocus(); montrerEntier(element) }
    // Part d'écran dont la page avance à chaque appui quand il n'y a plus rien à viser : assez pour lire sans perdre le fil.
    readonly property real partDefilement: 0.5
    function zoneDefilante(element) {
        // La zone qui défile (Flickable, liste) la plus proche autour d'un élément, ou null.
        for (let parent = element ? element.parent : null; parent; parent = parent.parent) {
            const defilant = parent.parent
            if (defilant && defilant.contentItem === parent && defilant.contentY !== undefined) return defilant
        }
        return null
    }
    function defilerSansCible(depart, sensVertical) {
        // Un texte placé sous le dernier bouton (ou au-dessus du premier) n'a pas de focus : la télécommande ne
        // pouvait pas l'amener à l'écran (note « Vie privée » en Canapé). Sans cible dans ce sens, la zone qui porte
        // le focus défile donc d'abord ; arrivée au bout, la touche reprend son effet habituel (rail, « En écoute »).
        const defilant = zoneDefilante(depart)
        if (!defilant) return false
        const fin = Math.max(0, defilant.contentHeight - defilant.height)
        const cible = Math.max(0, Math.min(fin, defilant.contentY + sensVertical * partDefilement * defilant.height))
        if (Math.abs(cible - defilant.contentY) < 1) return false
        defilant.contentY = cible
        return true
    }
    function premierFocus(racine, parLeBas) {
        // L'élément le plus haut (le plus bas quand on arrive par-dessous), puis le plus à gauche. Deux éléments d'une
        // même ligne n'ont pas toujours la même hauteur : à un pixel près, leurs centres comptent pour égaux.
        const trouves = atteignables(racine, [])
        if (trouves.length === 0) return false
        trouves.sort((a, b) => { const pa = centre(a), pb = centre(b); return Math.abs(pa.y - pb.y) > 1 ? (parLeBas ? pb.y - pa.y : pa.y - pb.y) : pa.x - pb.x })
        prendreFocus(trouves[0])
        return true
    }
    function toucheSpatiale(event, racine, sortieGauche, sortieHaut, sortieBas) {
        if (!Jetons.canape) return
        const sens = event.key === Qt.Key_Left ? [-1, 0] : event.key === Qt.Key_Right ? [1, 0]
                   : event.key === Qt.Key_Up ? [0, -1] : event.key === Qt.Key_Down ? [0, 1] : null
        if (!sens) return
        event.accepted = true
        const depart = hote.activeFocusItem
        const cadre = element => { const p = element.mapToItem(null, 0, 0); return { x: p.x, y: p.y, l: element.width, h: element.height } }
        const d = depart ? cadre(depart) : { x: 0, y: 0, l: 0, h: 0 }
        const horizontal = sens[0] !== 0
        let meilleur = null, cout = Infinity
        for (const candidat of atteignables(racine, [])) {
            if (candidat === depart) continue
            const c = cadre(candidat)
            // Distance entre les bords qui se font face : le candidat doit être franchement de ce côté-là.
            const avance = horizontal ? (sens[0] > 0 ? c.x - (d.x + d.l) : d.x - (c.x + c.l)) : (sens[1] > 0 ? c.y - (d.y + d.h) : d.y - (c.y + c.h))
            if (avance < -1) continue
            // Un candidat qui fait face au départ n'a aucun écart de travers ; de biais, l'écart se mesure entre les centres.
            const face = horizontal ? c.y < d.y + d.h && c.y + c.h > d.y : c.x < d.x + d.l && c.x + c.l > d.x
            const travers = face ? 0 : horizontal ? (c.y + c.h / 2) - (d.y + d.h / 2) : (c.x + c.l / 2) - (d.x + d.l / 2)
            const prix = poidsAvance * avance * avance + travers * travers
            if (prix < cout) { meilleur = candidat; cout = prix }
        }
        // Haut ou Bas sans cible dans la zone qui défile autour du départ : cette zone avance d'abord. Sans cela, le
        // focus sautait de biais dans une autre zone (le sommaire des réglages) et le texte du bas restait hors d'écran.
        const sortDeLaZone = !meilleur || zoneDefilante(meilleur) !== zoneDefilante(depart)
        if (sens[1] !== 0 && sortDeLaZone && defilerSansCible(depart, sens[1])) return
        if (meilleur) prendreFocus(meilleur)
        else if (sens[0] === -1 && sortieGauche) sortieGauche()
        else if (sens[1] === -1 && sortieHaut) sortieHaut()
        else if (sens[1] === 1 && sortieBas) sortieBas()
        else if (sens[1] === 1 && racine !== barreClaire.boutons) hote.entrerPied()
    }
}
