// Page des rayons et de la recherche, sortie de Principal.qml : titre, boutons du rayon (dossier, Grille/Frise), filtres,
// frise des vidéos perso, grille des cartes avec l'en-tête d'une série ouverte, et la mire de service d'un rayon vide.
// Elle attend dans « hote » la fenêtre principale (id « fenetre ») et les éléments de celle-ci qu'elle utilise (barre d'outils,
// champ de recherche, bouton « Canapé », volet d'étiquettes). Grille, boutons et filtres sont
// exposés par alias : la fenêtre y pose le focus de la télécommande et relit la frise.
import QtQuick
import QtQuick.Controls.Basic
import Mire

Item {
    required property var hote
    required property Item barreOutils
    required property var champRecherche
    required property var boutonCanape
    required property var voletDesEtiquettes
    property alias grille: grilleTitres
    property alias pageSerie: pageSerie
    property alias mireVide: mireRayon     // rayon vide : la télécommande entre dans la mire de service
    property alias boutonSansFiche: boutonNonReconnus
    property alias boutonDossier: boutonAjouter
    property alias barreFiltres: filtresDuRayon
    property alias frisePerso: laFrise
    property alias resultats: resultats   // recherche : une rangée par rayon
    id: pageRayon
    visible: (hote.vueRayon || hote.vue === "recherche") && hote.ficheOuverte === "" && !hote.sansFicheOuverte
    anchors { left: parent.left; right: parent.right; top: barreOutils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }

    // --- Une série, une saga ou un album ouverts : le retour au rayon est le même lien que sur la page d'un film (audit designer 0.65, C2) ---
    readonly property bool sousPage: hote.vueRayon && (hote.serieOuverte !== "" || hote.sagaOuverte !== 0 || hote.albumOuvert !== "")
    // Ce qu'on atteint en montant depuis le contenu.
    readonly property Item hautDePage: sousPage ? lienRayon : boutonAjouter
    // --- Onglets de famille des rayons Films et Séries (voir Onglets.qml) ---
    property alias onglets: ongletsDuRayon
    property alias aRanger: pageARanger
    readonly property bool enRangement: ongletsDuRayon.visible && ongletsDuRayon.ouvert === "ranger"
    readonly property Item sousLeTitre: ongletsDuRayon.visible ? ongletsDuRayon : titreRayon
    // --- L'en-tête qui s'efface, en Canapé (maquette du lot 5, P1) ---
    // Dès que la carte choisie quitte la première rangée, le titre, les boutons, les onglets et les filtres montent hors de
    // vue et la grille prend leur place : deux rangées d'affiches au lieu d'une. La barre d'outils ne bouge pas, et dit
    // alors où l'on est (voir BarreOutils.qml). Sur la première rangée rien ne change : Haut mène toujours aux filtres.
    readonly property bool enTeteRetire: Jetons.canape && hote.vueRayon && !sousPage && !enRangement
        && (hote.enFrise ? laFrise.descendue : grilleTitres.count > 0 && grilleTitres.rangee > 0)
    property real retrait: enTeteRetire ? 1 : 0       // de 0 (en place) à 1 (rangé)
    Behavior on retrait { enabled: !application.mouvementReduit; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
    // Où commence le contenu quand l'en-tête est en place.
    readonly property real hautDuContenu: (filtresDuRayon.visible ? filtresDuRayon.y + filtresDuRayon.height : sousLeTitre.y + sousLeTitre.height) + 1.2 * Jetons.u
    readonly property real montee: -retrait * hautDuContenu
    // Un élément de l'en-tête a disparu avant de toucher la barre d'outils : le plus haut s'efface donc le premier.
    function effacement(element) { return Math.max(0, 1 - retrait * hautDuContenu / Math.max(1, element.y + element.height)) }
    // Ce que dit la barre d'outils à la place de l'en-tête. L'onglet compte les titres ; filtrée, la grille montre moins que lui.
    readonly property string reperes: {
        if (hote.enFrise) return laFrise.anneeChoisie
        const onglet = ongletsDuRayon.liste.find(o => o.cle === ongletsDuRayon.ouvert)
        return String(onglet && filtresDuRayon.nombreActifs === 0 ? onglet.nombre : grilleTitres.count)
    }
    readonly property string lettreChoisie: !hote.enFrise && reglette.lettres.length > 2 ? reglette.courante : ""
    // D'un coup, sans glisser : on peut venir de très bas.
    function montrerLeDebut() {
        grilleTitres.currentIndex = 0
        grilleTitres.positionViewAtBeginning()
    }
    // Retour, en Canapé : d'abord le haut du rayon. Faux quand on y est déjà : la touche mène alors à la colonne.
    function remonterEnHaut() {
        if (!enTeteRetire || !(hote.enFrise ? laFrise.aLeFocus : grilleTitres.activeFocus)) return false
        if (hote.enFrise) laFrise.revenirAuDebut()
        else montrerLeDebut()
        return true
    }
    // En arrivant sur un rayon on lit d'abord son nom. La grille gardait le rang choisi dans le rayon d'avant : le 7e album
    // était choisi parce qu'on venait de la 7e série, et l'en-tête serait resté caché.
    Connections {
        target: hote
        function onVueChanged() {
            laFrise.descendue = false
            if (Jetons.canape && hote.vueRayon) montrerLeDebut()
        }
    }
    function choisirOnglet(cle) {
        bibliotheque.montrerOnglet(cle)
        montrerLeDebut()
    }
    // Télécommande, dans l'ordre de l'écran : boutons du haut, onglets, barre des filtres et du tri (quand elle se montre), contenu.
    // On entre dans la barre par sa ligne la plus proche : la première en descendant, la dernière en montant.
    function monterAuxBoutons() {
        const cible = [hautDePage, boutonNonReconnus, boutonCanape].find(element => element.visible)
        if (cible) cible.forceActiveFocus()
    }
    function monterAuxOnglets() { if (ongletsDuRayon.visible) ongletsDuRayon.entrer(); else monterAuxBoutons() }
    function monterDuContenu() { if (!filtresDuRayon.visible || !hote.premierFocus(filtresDuRayon, true)) monterAuxOnglets() }
    function descendreDesBoutons() { if (ongletsDuRayon.visible) ongletsDuRayon.entrer(); else descendreAuContenu() }
    function descendreAuContenu() { if (enTeteRetire || !filtresDuRayon.visible || !hote.premierFocus(filtresDuRayon)) hote.entrerContenu() }
    function descendreDesFiltres() {
        const musique = hote.enTeteMusiqueVisible()      // les stations, entre la barre et les albums
        if (musique) musique.forceActiveFocus()
        else hote.entrerContenu()
    }
    LienRetour {
        id: lienRayon
        visible: pageRayon.sousPage
        vers: hote.nomDuRetour; dit: Jetons.phrase(qsTr("Retour au rayon %1"), hote.nomDuRetour)
        onClique: hote.serieOuverte ? hote.aller("Séries") : hote.sagaOuverte ? hote.fermerSaga() : hote.fermerAlbum()
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, haut: boutonCanape, bas: [hote.boutonSerie(), hote.enTeteMusiqueVisible(), hote.entrerContenu] })
    }
    Titre {
        id: titreRayon
        opacity: pageRayon.effacement(titreRayon); transform: Translate { y: pageRayon.montee }
        y: pageRayon.sousPage ? lienRayon.height + 0.5 * Jetons.u : 0
        width: Math.min(implicitWidth, (boutonNonReconnus.visible ? boutonNonReconnus.x : boutonFrise.visible ? boutonFrise.x : boutonAjouter.visible ? boutonAjouter.x : parent.width) - 1.2 * Jetons.u)
        text: hote.vue === "recherche" ? (champRecherche.text.trim() ? Jetons.phrase(qsTr("« %1 »"), champRecherche.text) : qsTr("Recherche")) : hote.serieOuverte || (hote.sagaOuverte ? hote.sagaDecrite.nom || "" : hote.albumOuvert ? hote.albumDecrit.nom || "" : hote.rayonCourant.nom)
        taille: 2.6 * Jetons.u
        // En mode canapé les boutons de droite grossissent : le titre rétrécit plutôt que d'être coupé.
        fontSizeMode: Text.HorizontalFit
        minimumPixelSize: 1.5 * Jetons.u
    }
    // Tant que des jaquettes arrivent, on le dit : sinon les cartes semblent changer toutes seules.
    Texte {
        visible: hote.fichesRestantes > 0 && (Jetons.aFiches(hote.vue) || hote.vue === "Séries")
        opacity: titreRayon.opacity; transform: Translate { y: pageRayon.montee }
        anchors { left: titreRayon.right; leftMargin: 1.2 * Jetons.u; baseline: titreRayon.baseline }
        color: Jetons.texte2
        text: hote.fichesRestantes > 1 ? qsTr("Recherche des fiches : %n restante(s)", "", hote.fichesRestantes) : qsTr("Recherche des fiches : une restante")
    }
    Connections {
        target: fiches
        function onAvance() { hote.fichesRestantes = fiches.restant() }
        function onChange() { hote.fichesArrivees++; if (hote.serieOuverte) hote.serieDecrite = bibliotheque.ficheSerie(hote.serieOuverte) }
    }
    // Les titres d'une catégorie personnelle que TMDB n'a pas reconnus : une page pour les corriger à la chaîne.
    // Dans Films et Séries, ils sont dans l'onglet « À ranger ».
    Bouton {
        id: boutonNonReconnus
        enabled: !pageRayon.enTeteRetire; opacity: pageRayon.effacement(boutonNonReconnus); transform: Translate { y: pageRayon.montee }
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, droite: boutonAjouter, haut: boutonCanape, bas: pageRayon.descendreDesBoutons })
        visible: hote.nombreSansFiche > 0 && !hote.serieOuverte && !hote.sagaOuverte && (Jetons.aFiches(hote.vue) || hote.vue === "Séries")
        anchors { right: boutonAjouter.left; rightMargin: 0.6 * Jetons.u; verticalCenter: titreRayon.verticalCenter }
        texte: Jetons.phrase(qsTr("%1 sans fiche"), hote.nombreSansFiche)
        onClique: hote.sansFicheOuverte = true
    }
    Bouton {
        id: boutonAjouter
        enabled: !pageRayon.enTeteRetire; opacity: pageRayon.effacement(boutonAjouter); transform: Translate { y: pageRayon.montee }
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: [boutonGrille, boutonNonReconnus, hote.focusRail], haut: boutonCanape,
            bas: [hote.boutonSerie(), pageRayon.descendreDesBoutons] })
        // « Ajouter un dossier » n'est pas proposé à un profil enfant. Une série, une saga ou un album ouverts : le retour est le lien au-dessus du titre.
        visible: hote.vueRayon && (grilleTitres.count > 0 || pageRayon.enRangement) && !pageRayon.sousPage && !hote.profilEnfant
        anchors { right: parent.right; rightMargin: hote.marge; verticalCenter: titreRayon.verticalCenter }
        texte: qsTr("Ajouter un dossier")
        onClique: hote.choisirDossier(hote.vue, "")
    }
    // Vidéos perso : les deux affichages du rayon, côte à côte comme un seul sélecteur.
    Bouton {
        id: boutonGrille
        enabled: !pageRayon.enTeteRetire; opacity: pageRayon.effacement(boutonGrille); transform: Translate { y: pageRayon.montee }
        visible: boutonFrise.visible
        anchors { right: boutonAjouter.left; rightMargin: 0.6 * Jetons.u; verticalCenter: titreRayon.verticalCenter }
        texte: qsTr("Grille")
        retenu: hote.affichagePerso === "grille"; z: retenu ? 1 : 0
        onClique: hote.afficherPerso("grille")
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: boutonFrise, droite: boutonAjouter, haut: boutonCanape, bas: pageRayon.descendreAuContenu })
    }
    Bouton {
        id: boutonFrise
        enabled: !pageRayon.enTeteRetire; opacity: pageRayon.effacement(boutonFrise); transform: Translate { y: pageRayon.montee }
        visible: hote.vue === "Vidéos perso" && grilleTitres.count > 0
        anchors { right: boutonGrille.left; rightMargin: -1; verticalCenter: titreRayon.verticalCenter }
        texte: qsTr("Frise")
        retenu: hote.affichagePerso === "frise"; z: retenu ? 1 : 0
        onClique: hote.afficherPerso("frise")
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, droite: boutonGrille, haut: boutonCanape, bas: pageRayon.descendreAuContenu })
    }
    Onglets {
        id: ongletsDuRayon
        enabled: !pageRayon.enTeteRetire; opacity: pageRayon.effacement(ongletsDuRayon); transform: Translate { y: pageRayon.montee }
        visible: hote.vueRayon && !pageRayon.sousPage && liste.length > 0
        anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; topMargin: 0.9 * Jetons.u; rightMargin: hote.marge }
        encre: hote.rayonCourant.encre
        onChoisi: cle => pageRayon.choisirOnglet(cle)
        // La bibliothèque oublie les filtres en changeant d'onglet : la barre aussi.
        onOuvertChanged: filtresDuRayon.oublier()
        Keys.onPressed: event => hote.toucheSpatiale(event, ongletsDuRayon, hote.focusRail, pageRayon.monterAuxBoutons, pageRayon.descendreAuContenu)
    }
    // L'onglet « À ranger » : ce que Mire n'a pas su ranger, à la place de la grille.
    PageSansFiche {
        id: pageARanger
        enOnglet: true
        visible: pageRayon.enRangement
        rayon: hote.vueRayon ? hote.vue : ""
        encre: hote.rayonCourant.encre; surEncre: hote.rayonCourant.surEncre
        marge: hote.marge
        anchors { left: parent.left; right: parent.right; top: ongletsDuRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u }
        onCorrigerGroupe: groupe => hote.corrigerGroupe(groupe)
        onRegarder: chemin => hote.lire([chemin], 0)
        Keys.onPressed: event => hote.toucheSpatiale(event, pageARanger, hote.focusRail, pageRayon.monterAuxOnglets)
    }
    // Filtres du rayon, et pour une catégorie personnelle son nom et son retrait (voir BarreFiltres.qml).
    // Elle reste là quand un filtre ne laisse rien : c'est d'ici qu'on le retire.
    BarreFiltres {
        id: filtresDuRayon
        enabled: !pageRayon.enTeteRetire; opacity: pageRayon.effacement(filtresDuRayon); transform: Translate { y: pageRayon.montee }
        visible: hote.vueRayon && !hote.serieOuverte && !hote.sagaOuverte && !hote.albumOuvert && !hote.enFrise && (grilleTitres.count > 0 || nombreActifs > 0 || perso)
        anchors { left: parent.left; right: parent.right; top: pageRayon.sousLeTitre.bottom; topMargin: 0.9 * Jetons.u; rightMargin: hote.marge }
        rayon: hote.vueRayon ? hote.vue : ""
        perso: hote.rayonCourant.perso === true
        encre: hote.rayonCourant.encre; surEncre: hote.rayonCourant.surEncre
        onRenommer: nom => hote.renommerCategorie(nom)
        // Le bouton qui portait le focus disparaît avec la catégorie : la télécommande repart de la colonne.
        onRetirer: { const nom = hote.vue; hote.aller("Films"); bibliotheque.retirerCategorie(nom); if (Jetons.canape) Qt.callLater(hote.focusRail) }
        Keys.onPressed: event => hote.toucheSpatiale(event, filtresDuRayon, hote.focusRail, pageRayon.monterAuxOnglets, pageRayon.descendreDesFiltres)
    }
    FrisePerso {
        id: laFrise
        visible: hote.enFrise && grilleTitres.count > 0
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; topMargin: (1 - pageRayon.retrait) * pageRayon.hautDuContenu }
        marge: hote.marge; retrait: pageRayon.retrait
        onLire: (chemins, rang) => hote.lire(chemins, rang, chemins.length > 1)
        Keys.onPressed: event => hote.toucheSpatiale(event, laFrise, hote.focusRail, () => boutonFrise.forceActiveFocus())
        // Relue à l'arrivée sur le rayon, puis au fil des sondes : une durée ou une date vient d'être lue.
        function relire() {
            if (!visible) return
            filtres = bibliotheque.etiquettesPerso()
            // L'étiquette du filtre vient d'être retirée partout : on revient à tout, sinon la frise resterait vide sans raison visible.
            if (filtre !== "" && filtre !== sansEtiquette && !filtres.some(e => e.nom === filtre)) { filtre = ""; return }
            charger(bibliotheque.frisePerso(filtre))
        }
        sansEtiquette: bibliotheque.filtreSansEtiquette()
        onFiltreChanged: relire()
        onEtiqueter: (chemins, titre) => voletDesEtiquettes.ouvrir(chemins, titre)
        onVisibleChanged: relire()
        Timer { id: relectureFrise; interval: 1500; onTriggered: laFrise.relire() }
        Connections { target: bibliotheque; function onMediaMesure() { relectureFrise.start() } function onParcoursFini() { relectureFrise.start() }
                      function onEtiquettesChanged() { laFrise.relire() } }
    }
    // Série ouverte : sa page remplace la grille (saisons, une ligne par épisode).
    PageSerie {
        id: pageSerie
        hote: pageRayon.hote; boutonHaut: pageRayon.hautDePage
        visible: hote.serieOuverte !== "" && grilleTitres.count > 0
        anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u }
    }
    GridView {
        id: grilleTitres
        // Pour les lecteurs d'écran : la grille est la liste des titres du rayon affiché.
        Accessible.role: Accessible.List
        Accessible.name: titreRayon.text
        readonly property bool paysage: hote.vue === "Vidéos perso"
        readonly property real largeurCarte: (paysage ? 16 : 10) * Jetons.u
        readonly property real retraitCarte: Jetons.placeDuContour(largeurCarte)
        readonly property int parRangee: Math.max(1, Math.floor(width / cellWidth))
        readonly property int rangee: Math.floor(currentIndex / parRangee)      // celle de la carte choisie, 0 en haut
        // --- Dans un rayon en Canapé, la grille suit la carte choisie à notre façon : sur la première rangée on voit le haut
        // du rayon (stations comprises, dans Musique) ; au-delà, la rangée choisie se cale en haut, sans légendes coupées
        // au-dessus d'elle. Le calage de GridView (ApplyRange) ne convient pas : changer son étendue pendant un
        // déplacement l'annule, et la grille restait une rangée en arrière. ---
        readonly property bool suitLaRangee: Jetons.canape && hote.vueRayon && !pageRayon.sousPage
        highlightFollowsCurrentItem: !suitLaRangee
        onCurrentIndexChanged: if (suitLaRangee) Qt.callLater(caler)
        // Retour d'une série, d'un album ou d'une saga : la grille s'est refaite, mais le rang choisi peut être resté le même.
        onSuitLaRangeeChanged: Qt.callLater(caler, true)
        onMovementStarted: defilement.stop()      // la souris reprend la main
        function caler(sansGlisser) {
            if (!suitLaRangee || currentIndex < 0) return
            // La hauteur visée, pas celle du moment : l'en-tête est peut-être encore en train de partir ou de revenir.
            const hauteur = pageRayon.height - (pageRayon.enTeteRetire ? 0 : pageRayon.hautDuContenu)
            forceLayout()
            // Les rangées se comptent depuis la première, qui n'est pas toujours à zéro : GridView déplace son origine quand elle
            // se refait autour de la carte choisie (passage du Bureau au Canapé), et l'en-tête de Musique est au-dessus.
            const debut = originY + (headerItem ? headerItem.height : 0)
            const voulu = debut + (rangee > 0 ? rangee * cellHeight : cellHeight - hauteur)
            // La fin se compte en rangées : au retour d'une fiche, contentHeight date encore d'avant la mise en page.
            const fin = debut + Math.ceil(count / parRangee) * cellHeight
            const cible = Math.max(originY, Math.min(voulu, fin - hauteur))
            defilement.stop()
            if (sansGlisser === true || application.mouvementReduit) { contentY = cible; return }
            defilement.to = cible
            defilement.start()
        }
        function replacer() { if (suitLaRangee) caler(); else positionViewAtBeginning() }
        NumberAnimation { id: defilement; target: grilleTitres; property: "contentY"; duration: 200; easing.type: Easing.OutCubic }
        // La barre de musique arrive ou s'en va, la page revient à l'écran : la rangée reste calée.
        Connections { target: pageRayon; function onHeightChanged() { Qt.callLater(grilleTitres.caler) } function onVisibleChanged() { if (pageRayon.visible) grilleTitres.caler(true) } }
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; topMargin: (1 - pageRayon.retrait) * pageRayon.hautDuContenu
                  rightMargin: hote.marge - Jetons.u + (reglette.utile ? reglette.width + Jetons.u : 0)
                  // Chaque carte laisse à sa gauche la place de son cadre de focus : la grille recule d'autant, et le bord
                  // des cartes tombe sous celui du titre du rayon.
                  leftMargin: -grilleTitres.retraitCarte }
        // Pendant une recherche, la grille garde les cartes trouvées (lecture à la suite) mais ce sont les rangées qui se voient.
        readonly property bool montree: count > 0 && !hote.enFrise && hote.serieOuverte === "" && hote.vue !== "recherche"
        visible: montree
        clip: true
        // Album ouvert : une piste par ligne, sur toute la largeur (audit designer 0.61, P3).
        readonly property bool enPistes: hote.albumOuvert !== ""
        // Le focus sur un élément de l'en-tête (stations, boutons d'une série ou d'un album) : la grille, portée de focus,
        // l'a aussi ; sans ce test, la carte choisie se montrait sélectionnée en même temps.
        readonly property bool enTeteAFocus: { for (let e = hote.activeFocusItem; e; e = e.parent) if (e === headerItem) return true; return false }
        readonly property real hauteurPiste: (Jetons.canape ? 2.6 : 2.2) * Jetons.u
        cellWidth: enPistes ? width : largeurCarte + 1.1 * Jetons.u
        // En Canapé le titre d'une carte tient sur deux lignes : la case en gagne une.
        // Les films d'une saga commencent tous par le même nom : sur une ligne, ils étaient coupés au même endroit (audit designer 0.65, C4).
        readonly property bool titresSurDeux: hote.sagaOuverte !== 0
        cellHeight: enPistes ? hauteurPiste : (paysage ? 9 : hote.vue === "Musique" ? 10 : 15) * Jetons.u + (Jetons.canape ? 6.3 : grilleTitres.titresSurDeux ? 6.2 : 5) * Jetons.u
        model: modeleRayon
        activeFocusOnTab: true
        // L'en-tête change de hauteur avec le mode : sans ce retour en haut, la grille reste décalée dessous.
        Connections { target: Jetons; function onCanapeChanged() { Qt.callLater(grilleTitres.replacer) } }
        // Un film de la saga ouverte vient d'être vu, ou sa fiche d'arriver : son en-tête (compte des vus, film à lire) suit.
        Connections {
            target: modeleRayon
            enabled: hote.sagaOuverte !== 0
            function onDataChanged() { hote.sagaDecrite = bibliotheque.ficheSaga(hote.sagaOuverte) }
            function onNombreChanged() { hote.sagaDecrite = bibliotheque.ficheSaga(hote.sagaOuverte) }
        }
        Connections { target: bibliotheque; function onMarquageChanged() { if (hote.sagaOuverte !== 0) hote.sagaDecrite = bibliotheque.ficheSaga(hote.sagaOuverte) } }
        // En tête de la grille : la page d'une saga, ou les stations et l'album du rayon Musique. Défile avec elle.
        header: Item {
            property alias boutonLireSaga: boutonLireSaga          // atteint depuis la grille et le bouton « Tous les films »
            readonly property var saga: hote.sagaDecrite
            readonly property bool enSaga: hote.sagaOuverte !== 0 && !!saga.films
            id: enTete
            // L'en-tête change de hauteur après coup : la grille ne suit pas d'elle-même et son haut resterait caché.
            onHeightChanged: Qt.callLater(grilleTitres.replacer)
            width: grilleTitres.width
            readonly property bool enMusique: hote.vue === "Musique" && hote.vueRayon && stationsEtAlbum.utile
            property alias enTeteMusique: stationsEtAlbum      // sa rangée de stations est atteinte depuis la grille par Haut
            height: enSaga ? enTeteSaga.height + 1.6 * Jetons.u
                  : enMusique ? stationsEtAlbum.height + 0.8 * Jetons.u : 0
            visible: enSaga || enMusique
            EnTeteMusique { id: stationsEtAlbum; visible: enTete.enMusique; hote: pageRayon.hote; liste: grilleTitres }
            // --- Page d'une saga : ce qu'on en possède, et de quoi la lire à la suite ---
            Column {
                id: enTeteSaga
                visible: enTete.enSaga
                x: grilleTitres.retraitCarte
                width: grilleTitres.width - 2 * grilleTitres.retraitCarte
                spacing: 0.9 * Jetons.u
                Texte {
                    width: parent.width
                    color: Jetons.texte2
                    wrapMode: Text.WordWrap; elide: Text.ElideNone
                    text: enTete.enSaga ? [qsTr("Saga"), qsTr("%n film(s)", "", enTete.saga.films),
                        enTete.saga.debut > 0 ? (enTete.saga.fin > enTete.saga.debut ? Jetons.phrase(qsTr("%1 à %2", "années"), enTete.saga.debut, enTete.saga.fin) : String(enTete.saga.debut)) : "",
                        enTete.saga.vus > 0 ? qsTr("%n vu(s)", "", enTete.saga.vus) : ""].filter(Boolean).join(" · ") : ""
                }
                Row {
                spacing: 0.6 * Jetons.u
                Bouton {
                    id: boutonLireSaga
                    Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, droite: boutonVuSaga, haut: pageRayon.hautDePage, bas: hote.entrerContenu })
                    principal: true
                    encre: hote.rayonCourant.encre; surEncre: hote.rayonCourant.surEncre
                    largeurMax: enTeteSaga.width - boutonVuSaga.width - 0.6 * Jetons.u
                    // Tout vu : on repart du premier. Sinon le premier film pas encore vu.
                    texte: !enTete.enSaga ? "" : Jetons.phrase(enTete.saga.vus === enTete.saga.films ? qsTr("Revoir · %1") : enTete.saga.commencee ? qsTr("Lire la suite · %1") : qsTr("Lire · %1"), enTete.saga.titreSuivant)
                    onClique: hote.lireSaga()
                }
                Bouton {
                    id: boutonVuSaga
                    readonly property bool toutVu: enTete.enSaga && enTete.saga.vus === enTete.saga.films
                    Keys.onPressed: event => hote.toucheVoisins(event, { gauche: boutonLireSaga, haut: pageRayon.hautDePage, bas: hote.entrerContenu })
                    texte: toutVu ? qsTr("Tout remettre à voir") : qsTr("Tout marquer comme vu")
                    onClique: hote.basculerVu("saga:" + hote.sagaOuverte, !toutVu)
                }
                }
            }
        }
        delegate: Item {
            id: case_
            required property var model
            required property int index
            width: grilleTitres.cellWidth
            height: grilleTitres.cellHeight
            // Une piste de l'album ouvert : numéro, titre, durée ; celle qui joue porte le filet du rayon Musique.
            Rectangle {
                id: piste
                visible: grilleTitres.enPistes
                readonly property bool enFocus: case_.GridView.isCurrentItem && grilleTitres.activeFocus && !grilleTitres.enTeteAFocus
                readonly property bool joue: lecteur.chemin === case_.model.chemin
                x: grilleTitres.retraitCarte; width: parent.width - 2 * grilleTitres.retraitCarte; height: grilleTitres.hauteurPiste - 0.2 * Jetons.u
                color: enFocus ? Jetons.crete : joue || survolPiste.hovered ? Jetons.surface2 : "transparent"
                Accessible.role: Accessible.Button
                Accessible.name: (case_.index + 1) + ". " + case_.model.titre
                Accessible.onPressAction: hote.ouvrirCarte(case_.model.chemin, case_.index)
                Rectangle { visible: piste.joue; width: 0.25 * Jetons.u; height: parent.height; color: Jetons.rayon("Musique").encre }
                Texte { x: 0.8 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 2 * Jetons.u; color: piste.enFocus ? Jetons.fond : Jetons.texte2
                    text: case_.index + 1; font.features: ({ "tnum": 1 }) }
                Texte { x: 3.2 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 6 * Jetons.u; elide: Text.ElideRight
                    text: case_.model.titre; graisse: piste.joue ? 700 : 500; color: piste.enFocus ? Jetons.fond : piste.joue ? Jetons.crete : Jetons.texte }
                // Durée d'une piste en minutage (« 3:18 », choix de Cédric) : une colonne de chiffres se lit mieux alignée.
                Texte { anchors { right: parent.right; rightMargin: 0.8 * Jetons.u; verticalCenter: parent.verticalCenter }
                    color: piste.enFocus ? Jetons.fond : Jetons.texte2; font.features: ({ "tnum": 1 })
                    text: case_.model.duree > 0 ? Jetons.minutage(case_.model.duree, case_.model.duree) : "" }
                HoverHandler { id: survolPiste; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: hote.ouvrirCarte(case_.model.chemin, case_.index) }
                TapHandler { acceptedButtons: Qt.RightButton; onTapped: hote.ouvrirCartouche(case_.model.chemin, piste) }
            }
            function menu() { hote.ouvrirCartouche(model.chemin, grilleTitres.enPistes ? piste : carte) }      // touche Menu
            Carte {
                id: carte
                visible: !grilleTitres.enPistes
                x: grilleTitres.retraitCarte; y: Jetons.placeDuContour(height)
                chemin: case_.model.chemin; titre: case_.model.titre
                sousTitre: case_.model.sousTitre; serie: case_.model.serie; repere: case_.model.repere
                titreEpisode: case_.model.titreEpisode; sousTitreCourt: case_.model.sousTitreCourt; aVersions: case_.model.aVersions
                rayon: case_.model.rayon; genre: case_.model.genre; avance: case_.model.avance
                vu: case_.model.vu; vignette: case_.model.vignette; duree: case_.model.duree; index: case_.index
                paysage: grilleTitres.paysage; titreSurDeux: grilleTitres.titresSurDeux
                largeur: grilleTitres.largeurCarte
                montrerEncre: hote.vue === "recherche"
                enFocus: case_.GridView.isCurrentItem && grilleTitres.activeFocus && !grilleTitres.enTeteAFocus
                onOuvrir: hote.ouvrirCarte(chemin, case_.index)
                onMenu: hote.ouvrirCartouche(chemin, carte)
            }
        }
        Keys.onReturnPressed: if (currentItem) hote.ouvrirCarte(currentItem.model.chemin, currentIndex)
        // Télécommande : haut depuis la première ligne mène à ce qui est juste au-dessus (en-tête, barre des filtres, boutons).
        Keys.onUpPressed: event => {
            if (Jetons.canape && currentIndex < Math.max(1, Math.floor(width / cellWidth)))
                hote.toucheVoisins(event, { haut: [hote.boutonSerie(), hote.enTeteMusiqueVisible(), pageRayon.monterDuContenu] })
            else event.accepted = false
        }
        // Télécommande : bas depuis la dernière ligne mène à la barre de la musique, s'il y en a une.
        Keys.onDownPressed: event => {
            const parLigne = Math.max(1, Math.floor(width / cellWidth))
            if (!(Jetons.canape && Math.floor(currentIndex / parLigne) === Math.floor((count - 1) / parLigne) && hote.entrerPied()))
                event.accepted = false
        }
        // Télécommande : droite depuis la dernière colonne (ou la dernière carte) prend la réglette des lettres.
        Keys.onRightPressed: event => {
            const parLigne = Math.max(1, Math.floor(width / cellWidth))
            if (reglette.visible && (currentIndex % parLigne === parLigne - 1 || currentIndex === count - 1)) reglette.entrer()
            else event.accepted = false
        }
        // Télécommande : gauche depuis la première colonne ramène à la colonne des rayons.
        Keys.onLeftPressed: event => {
            if (Jetons.canape && currentIndex % Math.max(1, Math.floor(width / cellWidth)) === 0) hote.focusRail()
            else event.accepted = false
        }
    }
    // En-tête rangé : la rangée entamée s'éteint au bord au lieu d'être tranchée. Un voile ne mord jamais sur la carte choisie.
    component Voile: Rectangle {
        property real place                        // du bord de la grille à la carte choisie
        property bool enHaut: false
        visible: pageRayon.retrait > 0 && grilleTitres.visible
        anchors { left: grilleTitres.left; right: grilleTitres.right }
        height: Math.max(0, Math.min((enHaut ? 2 : 1.6) * Jetons.u, place))
        gradient: Gradient {
            GradientStop { position: enHaut ? 0.2 : 0; color: enHaut ? Jetons.fond : Qt.alpha(Jetons.fond, 0) }
            GradientStop { position: enHaut ? 1 : 0.75; color: enHaut ? Qt.alpha(Jetons.fond, 0) : Jetons.fond }
        }
    }
    readonly property bool finDeGrille: grilleTitres.contentY + grilleTitres.height >= grilleTitres.originY + grilleTitres.contentHeight - 1
    readonly property real hautDeLaCarte: grilleTitres.currentItem ? grilleTitres.currentItem.y - grilleTitres.contentY : 0
    Voile { enHaut: true; anchors.top: grilleTitres.top; place: pageRayon.hautDeLaCarte }
    Voile { opacity: pageRayon.finDeGrille ? 0 : 1; anchors.bottom: grilleTitres.bottom; place: grilleTitres.height - pageRayon.hautDeLaCarte - grilleTitres.cellHeight }
    ResultatsRecherche {
        id: resultats
        hote: pageRayon.hote
        boutonHaut: champRecherche
        visible: hote.vue === "recherche" && grilleTitres.count > 0
        anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u; leftMargin: -resultats.debord }
    }
    // À droite de la grille d'un rayon trié par titre : sauter à une lettre (voir RegletteLettres.qml).
    RegletteLettres {
        id: reglette
        grille: grilleTitres
        // Une ou deux lettres ne valent pas une réglette : la grille se parcourt alors d'un coup d'œil.
        // « utile » et non « visible » : cachée avec la page par la fiche d'un film, elle rendait sa largeur à la grille, qui se
        // refaisait et repartait du haut au retour.
        readonly property bool utile: grilleTitres.montree && hote.vueRayon && !grilleTitres.enPistes && hote.sagaOuverte === 0 && lettres.length > 2
        visible: utile
        anchors { right: parent.right; rightMargin: hote.marge - Jetons.u; top: grilleTitres.top; bottom: parent.bottom; bottomMargin: 1.2 * Jetons.u }
        onSortir: grilleTitres.forceActiveFocus()
        Connections { target: bibliotheque; function onLettresChanged() { reglette.lettres = bibliotheque.lettres() } }
    }
    // Rayon vide : la mire de service occupe le rayon, la barre du rayon domine.
    MireService {
        id: mireRayon
        Keys.onPressed: event => hote.toucheSpatiale(event, mireRayon, hote.focusRail, pageRayon.monterDuContenu)
        visible: grilleTitres.count === 0 && !pageRayon.enRangement
        anchors { left: parent.left; right: parent.right; top: pageRayon.sousLeTitre.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u; rightMargin: hote.marge; bottomMargin: 1.4 * Jetons.u }
        // Un rayon sans titre pendant que Mire parcourt les dossiers n'est pas vide : il se remplit.
        readonly property bool seRemplit: hote.vueRayon && hote.activite !== "" && filtresDuRayon.nombreActifs === 0
        rang: hote.rangRayon
        etat: seRemplit ? "attente" : "vide"
        titre: hote.vue === "recherche" ? qsTr("Recherche") : hote.rayonCourant.nom
        phrase: seRemplit ? hote.activite
            : hote.vue === "recherche" ? (champRecherche.text.trim().length >= 2 ? qsTr("Aucun titre ne correspond.")
                : champRecherche.text.trim() ? qsTr("Tapez au moins deux lettres.") : qsTr("Tapez un titre ou un nom de dossier dans le champ du haut."))
            : filtresDuRayon.nombreActifs > 0 ? qsTr("Aucun titre ne correspond à ces filtres. « Tout montrer », au-dessus, les retire.")
            : qsTr("Ce rayon est vide. Ajoutez un dossier de votre disque ou de votre NAS : les titres apparaîtront ici.")
        Bouton {
            visible: hote.vueRayon && !hote.profilEnfant
            texte: qsTr("Ajouter un dossier"); principal: true
            encre: hote.rayonCourant.encre; surEncre: hote.rayonCourant.surEncre
            onClique: hote.choisirDossier(hote.vue, "")
        }
    }
}
