// Conduite de la visite guidée, sortie de Principal.qml : quelle page montrer à chaque étape, où se trouve ce qu'on encadre,
// et le vrai menu de carte ouvert pour l'étape « Corriger ». Le panneau et ses textes sont dans Visite.qml. La visite montre
// la vraie appli, page après page, puis ramène d'où l'on vient.
import QtQuick
import Mire

QtObject {
    required property var hote              // la fenêtre : aller(), focusRail(), l'élément qui a le focus
    required property Item racine           // les places sont données dans son repère
    required property Item panneau          // Visite.qml
    required property Item colonne          // le rail des rayons
    required property Item rayonPage
    required property Item chainesPage
    required property Item menu             // Cartouche.qml
    required property Item boutonCanape

    property bool ouverte: false
    property string vueDAvant: "accueil"
    property bool menuOuvert: false         // le menu de carte ouvert l'a été pour la visite
    property Item carteMontree: null        // et cette carte

    function ouvrir(retour) {
        vueDAvant = retour
        ouverte = true
    }
    function quitter() {
        fermerMenu()
        ouverte = false
        hote.aller(vueDAvant)
        if (Jetons.canape && !hote.videoOuverte) hote.focusRail()
    }
    function fermerMenu() {
        const bouton = hote.activeFocusItem
        if (menuOuvert) menu.fermer(true)
        if (bouton && bouton.visible) bouton.forceActiveFocus()
        menuOuvert = false
        carteMontree = null
    }
    // La page où se trouve un endroit de la visite. Les onglets et les affiches se montrent dans Séries si Films est vide.
    function preparer(lieu) {
        fermerMenu()
        hote.aller(lieu === "chaines" ? "chaines" : "Films")
        if (["onglets", "carte"].includes(lieu) && rayonPage.grille.count === 0) {
            hote.aller("Séries")
            if (rayonPage.grille.count === 0) hote.aller("Films")
        }
        if (hote.vueRayon && rayonPage.enRangement) rayonPage.choisirOnglet(rayonPage.onglets.liste[0].cle)
        rayonPage.montrerLeDebut()      // en Canapé, plus bas, les endroits de l'en-tête seraient hors de vue
    }
    // Où il est à l'écran ; null tant qu'il n'y est pas. Relu plusieurs fois par seconde par la visite.
    function placeDe(lieu) {
        const place = (e, hauteurMax) => {
            if (!e || !e.visible || e.width <= 0) return null
            const coin = e.mapToItem(racine, 0, 0)
            return Qt.rect(coin.x, coin.y, e.width, hauteurMax ? Math.min(hauteurMax, e.height) : e.height)
        }
        if (lieu === "rayons") {
            const haut = place(colonne.rayonsRail.itemAt(0)), bas = place(colonne.entreeCategorie.visible ? colonne.entreeCategorie : colonne.entreeChaines)
            return haut && bas ? Qt.rect(haut.x, haut.y, haut.width, bas.y + bas.height - haut.y) : null
        }
        if (lieu === "dossier") return place(rayonPage.boutonDossier)
        if (lieu === "onglets") return place(rayonPage.onglets)
        if (lieu === "chaines") return place(chainesPage.antenne, chainesPage.hauteurJusqua(Jetons.canape ? 0 : 1))      // les heures, le Guide, une ou deux chaînes : le reste se ressemble
        if (lieu === "distance") return place(boutonCanape)
        if (lieu === "carte") {
            // Des titres arrivent, la grille se décale ou se refait : le menu suit sa carte.
            const ici = carteMontree ? menu.cadrer(carteMontree) : null
            if (menuOuvert && (!ici || Math.abs(ici.x - menu.cadre.x) + Math.abs(ici.y - menu.cadre.y) > 1)) fermerMenu()
            ouvrirMenu()
            if (!menuOuvert || !menu.ouverte) return null
            const pave = place(menu.pave), carte = menu.cadre
            // En Bureau, l'affiche touche son menu : on montre les deux. En Canapé il est au bord de l'écran, et la carte reste cernée.
            if (Jetons.canape) return pave
            const x = Math.min(pave.x, carte.x), y = Math.min(pave.y, carte.y)
            return Qt.rect(x, y, Math.max(pave.x + pave.width, carte.x + carte.width) - x, Math.max(pave.y + pave.height, carte.y + carte.height) - y)
        }
        return null
    }
    // Le vrai menu d'une vraie carte, en sommeil. Une saga ou un album n'ont pas « Corriger » : on cherche la première carte qui l'a.
    function ouvrirMenu() {
        if (menu.ouverte) return
        const grille = rayonPage.grille, milieu = Math.floor(grille.width / grille.cellWidth / 2)
        for (let pas = 0; pas < 2 * milieu; pas++) {
            const carte = grille.itemAtIndex((milieu + pas) % (2 * milieu))
            const decrit = carte ? menu.decrire(carte.model.chemin) : null
            if (!decrit || !decrit.actions.some(a => a.cle === "corriger")) continue
            menuOuvert = true
            carteMontree = carte
            // Le menu prend le focus en s'ouvrant, tout de suite puis en différé : on le rend au bouton de la visite après lui.
            const bouton = hote.activeFocusItem
            menu.ouvrir(carte.model.chemin, carte)
            Qt.callLater(() => { if (ouverte && bouton && bouton.visible) bouton.forceActiveFocus(); else panneau.prendreFocus() })
            return
        }
    }
}
