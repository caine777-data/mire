// Page des rayons et de la recherche, sortie de Principal.qml : titre, boutons du rayon (dossier, Grille/Frise), filtres,
// frise des vidéos perso, grille des cartes avec l'en-tête d'une série ouverte, et la mire de service d'un rayon vide.
// Elle attend dans « hote » la fenêtre principale (id « fenetre ») et les éléments de celle-ci qu'elle utilise (barre d'outils,
// champ de recherche, bouton « Canapé », volet d'étiquettes, menu des cartes). Grille, boutons et filtres sont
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
    required property var menuDeCarte
    property alias grille: grille
    property alias mireVide: mireRayon     // rayon vide : la télécommande entre dans la mire de service
    property alias boutonSansFiche: boutonSansFiche
    property alias boutonDossier: boutonDossier
    property alias barreFiltres: barreFiltres
    property alias frisePerso: frisePerso
    id: pageRayon
    visible: (hote.vueRayon || hote.vue === "recherche") && hote.ficheOuverte === "" && !hote.sansFicheOuverte
    anchors { left: parent.left; right: parent.right; top: barreOutils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u; topMargin: 1.2 * Jetons.u }

    Titre {
        id: titreRayon
        width: Math.min(implicitWidth, (boutonSansFiche.visible ? boutonSansFiche.x : boutonFrise.visible ? boutonFrise.x : boutonDossier.visible ? boutonDossier.x : parent.width) - 1.2 * Jetons.u)
        text: hote.vue === "recherche" ? (champRecherche.text.trim() ? "« " + champRecherche.text + " »" : "Recherche") : hote.serieOuverte || (hote.sagaOuverte ? hote.sagaDecrite.nom || "" : hote.albumOuvert ? hote.albumDecrit.nom || "" : hote.rayonCourant.nom)
        taille: 2.6 * Jetons.u
        // En mode canapé les boutons de droite grossissent : le titre rétrécit plutôt que d'être coupé.
        fontSizeMode: Text.HorizontalFit
        minimumPixelSize: 1.5 * Jetons.u
    }
    // Tant que des jaquettes arrivent, on le dit : sinon les cartes semblent changer toutes seules.
    Texte {
        visible: hote.fichesRestantes > 0 && (Jetons.aFiches(hote.vue) || hote.vue === "Séries")
        anchors { left: titreRayon.right; leftMargin: 1.2 * Jetons.u; baseline: titreRayon.baseline }
        color: Jetons.texte2
        text: hote.fichesRestantes > 1 ? "Recherche des fiches : " + hote.fichesRestantes + " restantes" : "Recherche des fiches : une restante"
    }
    Connections {
        target: fiches
        function onAvance() { hote.fichesRestantes = fiches.restant() }
        function onChange() { hote.nombreSansFiche = bibliotheque.titresSansFiche().length; if (hote.serieOuverte) hote.serieDecrite = bibliotheque.ficheSerie(hote.serieOuverte) }
    }
    // Les titres que TMDB n'a pas reconnus : une page pour les corriger à la chaîne.
    Bouton {
        id: boutonSansFiche
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, droite: boutonDossier, haut: boutonCanape, bas: hote.entrerContenu })
        visible: hote.nombreSansFiche > 0 && !hote.serieOuverte && !hote.sagaOuverte && (Jetons.aFiches(hote.vue) || hote.vue === "Séries")
        anchors { right: boutonDossier.left; rightMargin: 0.6 * Jetons.u; verticalCenter: titreRayon.verticalCenter }
        texte: hote.nombreSansFiche + " sans fiche"
        onClique: hote.sansFicheOuverte = true
    }
    Bouton {
        id: boutonDossier
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: [boutonGrille, boutonSansFiche, hote.focusRail], haut: boutonCanape,
            bas: [hote.boutonSerie(), hote.entrerContenu] })
        // « Ajouter un dossier » n'est pas proposé à un profil enfant ; « Toutes les séries », si.
        visible: hote.vueRayon && grille.count > 0 && (hote.serieOuverte || hote.sagaOuverte || hote.albumOuvert || !hote.profilEnfant)
        anchors { right: parent.right; rightMargin: hote.marge; verticalCenter: titreRayon.verticalCenter }
        texte: hote.serieOuverte ? "Toutes les séries" : hote.sagaOuverte ? (hote.vue === "Films" ? "Tous les films" : "Tout le rayon")
             : hote.albumOuvert ? "Tous les albums" : "Ajouter un dossier"
        onClique: hote.serieOuverte ? hote.aller("Séries") : hote.sagaOuverte ? hote.fermerSaga() : hote.albumOuvert ? hote.fermerAlbum() : hote.choisirDossier(hote.vue, "")
    }
    // Vidéos perso : les deux affichages du rayon, côte à côte comme un seul sélecteur.
    Bouton {
        id: boutonGrille
        visible: boutonFrise.visible
        anchors { right: boutonDossier.left; rightMargin: 0.6 * Jetons.u; verticalCenter: titreRayon.verticalCenter }
        texte: "Grille"
        principal: hote.affichagePerso === "grille"; encre: hote.rayonCourant.encre
        onClique: hote.afficherPerso("grille")
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: boutonFrise, droite: boutonDossier, haut: boutonCanape, bas: hote.entrerContenu })
    }
    Bouton {
        id: boutonFrise
        visible: hote.vue === "Vidéos perso" && grille.count > 0
        anchors { right: boutonGrille.left; verticalCenter: titreRayon.verticalCenter }
        texte: "Frise"
        principal: hote.affichagePerso === "frise"; encre: hote.rayonCourant.encre
        onClique: hote.afficherPerso("frise")
        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, droite: boutonGrille, haut: boutonCanape, bas: hote.entrerContenu })
    }
    // Filtres du rayon, et pour une catégorie personnelle son nom et son retrait (voir BarreFiltres.qml).
    // Elle reste là quand un filtre ne laisse rien : c'est d'ici qu'on le retire.
    BarreFiltres {
        id: barreFiltres
        visible: hote.vueRayon && !hote.serieOuverte && !hote.sagaOuverte && !hote.albumOuvert && !hote.enFrise && (grille.count > 0 || nombreActifs > 0 || perso)
        anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; topMargin: 0.9 * Jetons.u; rightMargin: hote.marge }
        rayon: hote.vueRayon ? hote.vue : ""
        perso: hote.rayonCourant.perso === true
        encre: hote.rayonCourant.encre; surEncre: hote.rayonCourant.surEncre
        onRenommer: nom => hote.renommerCategorie(nom)
        onRetirer: { const nom = hote.vue; hote.aller("Films"); bibliotheque.retirerCategorie(nom) }
        Keys.onPressed: event => hote.toucheSpatiale(event, barreFiltres, hote.focusRail, () => boutonDossier.forceActiveFocus())
    }
    FrisePerso {
        id: frisePerso
        visible: hote.enFrise && grille.count > 0
        anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u }
        marge: hote.marge
        onLire: (chemins, rang) => hote.lire(chemins, rang, chemins.length > 1)
        Keys.onPressed: event => hote.toucheSpatiale(event, frisePerso, hote.focusRail, () => boutonFrise.forceActiveFocus())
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
        Timer { id: relectureFrise; interval: 1500; onTriggered: frisePerso.relire() }
        Connections { target: bibliotheque; function onMediaMesure() { relectureFrise.start() } function onParcoursFini() { relectureFrise.start() }
                      function onEtiquettesChanged() { frisePerso.relire() } }
    }
    GridView {
        id: grille
        // Pour les lecteurs d'écran : la grille est la liste des titres du rayon affiché.
        Accessible.role: Accessible.List
        Accessible.name: titreRayon.text
        readonly property bool paysage: hote.vue === "Vidéos perso"
        readonly property real largeurCarte: (paysage ? 16 : 10) * Jetons.u
        readonly property real retraitCarte: 0.5 * Jetons.u
        anchors { left: parent.left; right: parent.right; top: barreFiltres.visible ? barreFiltres.bottom : titreRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u; rightMargin: hote.marge - Jetons.u
                  // Chaque carte laisse 0,5 u à sa gauche pour son cadre de focus : la grille recule d'autant, et le bord
                  // des cartes tombe sous celui du titre du rayon.
                  leftMargin: -grille.retraitCarte }
        visible: count > 0 && !hote.enFrise
        clip: true
        // Album ouvert : une piste par ligne, sur toute la largeur (audit designer 0.61, P3).
        readonly property bool enPistes: hote.albumOuvert !== ""
        // Le focus sur un élément de l'en-tête (stations, boutons d'une série ou d'un album) : la grille, portée de focus,
        // l'a aussi ; sans ce test, la carte choisie se montrait sélectionnée en même temps.
        readonly property bool enTeteAFocus: { for (let e = hote.activeFocusItem; e; e = e.parent) if (e === headerItem) return true; return false }
        readonly property real hauteurPiste: (Jetons.canape ? 2.6 : 2.2) * Jetons.u
        cellWidth: enPistes ? width : largeurCarte + 1.1 * Jetons.u
        // En Canapé le titre d'une carte tient sur deux lignes : la case en gagne une.
        cellHeight: enPistes ? hauteurPiste : (paysage ? 9 : hote.vue === "Musique" ? 10 : 15) * Jetons.u + (Jetons.canape ? 6.3 : 5) * Jetons.u
        model: modeleRayon
        activeFocusOnTab: true
        // L'en-tête change de hauteur avec le mode : sans ce retour en haut, la grille reste décalée dessous.
        Connections { target: Jetons; function onCanapeChanged() { Qt.callLater(grille.positionViewAtBeginning) } }
        // Un film de la saga ouverte vient d'être vu, ou sa fiche d'arriver : son en-tête (compte des vus, film à lire) suit.
        Connections {
            target: modeleRayon
            enabled: hote.sagaOuverte !== 0
            function onDataChanged() { hote.sagaDecrite = bibliotheque.ficheSaga(hote.sagaOuverte) }
            function onNombreChanged() { hote.sagaDecrite = bibliotheque.ficheSaga(hote.sagaOuverte) }
        }
        Connections { target: bibliotheque; function onMarquageChanged() { if (hote.sagaOuverte !== 0) hote.sagaDecrite = bibliotheque.ficheSaga(hote.sagaOuverte) } }
        // En tête des épisodes d'une série : sa jaquette, ses genres et son résumé. Défile avec la grille.
        header: Item {
            readonly property var serie: hote.serieDecrite
            // États de la fiche en ligne : les mêmes valeurs que FICHE_* dans bibliotheque.py.
            readonly property int etatACherche: 0
            readonly property int etatTrouvee: 1
            readonly property int etatChoisie: 3
            property alias boutonAutreSerie: boutonAutreSerie      // atteint depuis la grille et le bouton « Toutes les séries »
            property alias boutonVuSerie: boutonVuSerie            // atteint quand la série n'a pas de bouton de fiche
            property alias boutonLireSaga: boutonLireSaga          // de même, dans la page d'une saga
            readonly property var saga: hote.sagaDecrite
            readonly property bool enSaga: hote.sagaOuverte !== 0 && !!saga.films
            readonly property bool aUneFiche: serie.ficheEtat === etatTrouvee || serie.ficheEtat === etatChoisie
            // Relu à chaque changement de la série : le réglage « Jaquettes et résumés en ligne » a pu bouger.
            readonly property bool enLigne: { hote.serieDecrite; return fiches.actives() }
            // Avec les fiches en ligne, l'en-tête sert aussi à en chercher une pour une série qui n'en a pas.
            readonly property bool utile: hote.serieOuverte !== "" && (!!serie.resume || !!serie.genres || !!serie.vignette || enLigne)
            id: enTete
            Connections { target: hote; function onSerieOuverteChanged() { choixSerie.visible = false } }
            // L'en-tête grandit après coup (ligne de la fiche, panneau, propositions) : la grille ne suit pas
            // d'elle-même et le haut de l'en-tête resterait caché. Tout se passe en haut de page : on y revient.
            onHeightChanged: Qt.callLater(grille.positionViewAtBeginning)
            width: grille.width
            readonly property bool enMusique: hote.vue === "Musique" && hote.vueRayon && enTeteMusique.utile
            property alias enTeteMusique: enTeteMusique      // sa rangée de stations est atteinte depuis la grille par Haut
            height: utile ? enTeteSerie.height + 1.6 * Jetons.u : enSaga ? enTeteSaga.height + 1.6 * Jetons.u
                  : enMusique ? enTeteMusique.height + 0.8 * Jetons.u : 0
            visible: utile || enSaga || enMusique
            EnTeteMusique { id: enTeteMusique; visible: enTete.enMusique; hote: pageRayon.hote; liste: grille }
            // --- Page d'une saga : ce qu'on en possède, et de quoi la lire à la suite ---
            Column {
                id: enTeteSaga
                visible: enTete.enSaga
                x: 0.5 * Jetons.u
                width: grille.width - Jetons.u
                spacing: 0.9 * Jetons.u
                Texte {
                    width: parent.width
                    color: Jetons.texte2
                    wrapMode: Text.WordWrap; elide: Text.ElideNone
                    text: enTete.enSaga ? ["Saga", enTete.saga.films + " films",
                        enTete.saga.debut > 0 ? (enTete.saga.fin > enTete.saga.debut ? enTete.saga.debut + " à " + enTete.saga.fin : String(enTete.saga.debut)) : "",
                        enTete.saga.vus > 1 ? enTete.saga.vus + " vus" : enTete.saga.vus === 1 ? "1 vu" : ""].filter(Boolean).join(" · ") : ""
                }
                Row {
                spacing: 0.6 * Jetons.u
                Bouton {
                    id: boutonLireSaga
                    Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, droite: boutonVuSaga, haut: boutonDossier, bas: hote.entrerContenu })
                    principal: true
                    encre: hote.rayonCourant.encre; surEncre: hote.rayonCourant.surEncre
                    largeurMax: enTeteSaga.width - boutonVuSaga.width - 0.6 * Jetons.u
                    // Tout vu : on repart du premier. Sinon le premier film pas encore vu.
                    texte: !enTete.enSaga ? "" : (enTete.saga.vus === enTete.saga.films ? "Revoir · " : enTete.saga.commencee ? "Lire la suite · " : "Lire · ") + enTete.saga.titreSuivant
                    onClique: hote.lireSaga()
                }
                Bouton {
                    id: boutonVuSaga
                    readonly property bool toutVu: enTete.enSaga && enTete.saga.vus === enTete.saga.films
                    Keys.onPressed: event => hote.toucheVoisins(event, { gauche: boutonLireSaga, haut: boutonDossier, bas: hote.entrerContenu })
                    texte: toutVu ? "Tout remettre à voir" : "Tout marquer comme vu"
                    onClique: hote.basculerVu("saga:" + hote.sagaOuverte, !toutVu)
                }
                }
            }
            Row {
                visible: enTete.utile
                id: enTeteSerie
                x: 0.5 * Jetons.u
                spacing: 1.6 * Jetons.u
                Rectangle {
                    visible: jaquetteSerie.status === Image.Ready
                    width: 9 * Jetons.u; height: width * 1.5
                    color: Jetons.surface2
                    Image { id: jaquetteSerie; anchors.fill: parent; source: serie.vignette || ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 480 }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 0.3 * Jetons.u; color: hote.rayonCourant.encre }
                }
                Column {
                    width: Math.min(44 * Jetons.u, grille.width - 13 * Jetons.u)
                    spacing: 0.7 * Jetons.u
                    Texte {
                        width: parent.width
                        color: Jetons.texte2
                        wrapMode: Text.WordWrap; elide: Text.ElideNone
                        text: [serie.saisons > 1 ? serie.saisons + " saisons" : "1 saison", serie.episodes > 1 ? serie.episodes + " épisodes" : "1 épisode", serie.genres || ""].filter(Boolean).join(" · ")
                    }
                    Texte {
                        visible: text !== ""
                        width: parent.width
                        color: Jetons.texte2
                        text: serie.resume || ""
                        wrapMode: Text.WordWrap
                        maximumLineCount: Jetons.canape ? 4 : 7
                        lineHeight: 1.45
                    }
                    Bouton {
                        id: boutonVuSerie
                        property var etat: ({ nombre: 0, vus: 0 })
                        function relire() { etat = hote.serieOuverte !== "" ? bibliotheque.etatVu("serie:" + hote.serieOuverte) : ({ nombre: 0, vus: 0 }) }
                        readonly property bool toutVu: etat.vus === etat.nombre
                        Component.onCompleted: relire()
                        Connections { target: hote; function onSerieOuverteChanged() { boutonVuSerie.relire() } function onVideoOuverteChanged() { boutonVuSerie.relire() } }
                        Connections { target: bibliotheque; function onMarquageChanged() { boutonVuSerie.relire() } }
                        visible: etat.nombre > 0
                        Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, haut: boutonDossier, bas: [boutonAutreSerie, hote.entrerContenu] })
                        texte: toutVu ? "Tout remettre à voir" : "Tout marquer comme vu"
                        onClique: hote.basculerVu("serie:" + hote.serieOuverte, !toutVu)
                    }
                    // --- Fiche en ligne : d'où elle vient, et de quoi la corriger (« Ce n'est pas la bonne série ») ---
                    Flow {
                        visible: enTete.enLigne
                        width: parent.width
                        spacing: 0.9 * Jetons.u
                        Texte {
                            height: 2.9 * Jetons.u      // celle du bouton, qu'il soit montré ou non : la ligne ne saute pas
                            verticalAlignment: Text.AlignVCenter
                            width: Math.min(implicitWidth, parent.width)
                            color: Jetons.texte2
                            text: enTete.aUneFiche ? "Fournie par TMDB."
                                : enTete.serie.ficheEtat === enTete.etatACherche ? "Recherche en cours." : "Aucune fiche pour cette série."
                        }
                        Bouton {
                            id: boutonAutreSerie
                            Keys.onPressed: event => hote.toucheVoisins(event, { gauche: hote.focusRail, haut: [boutonVuSerie, boutonDossier], bas: hote.entrerContenu })
                            visible: !choixSerie.visible && enTete.serie.ficheEtat !== enTete.etatACherche
                            texte: enTete.aUneFiche ? "Ce n'est pas la bonne série" : "Chercher une fiche"
                            onClique: { choixSerie.visible = true; choixSerie.ouvrir(hote.serieOuverte) }
                        }
                    }
                    ChoixFiche {
                        id: choixSerie
                        visible: false
                        width: parent.width
                        cible: "serie:" + hote.serieOuverte
                        aUneFiche: enTete.aUneFiche
                        onFerme: visible = false
                    }
                }
            }
        }
        delegate: Item {
            id: case_
            required property var model
            required property int index
            width: grille.cellWidth
            height: grille.cellHeight
            // Une piste de l'album ouvert : numéro, titre, durée ; celle qui joue porte le filet du rayon Musique.
            Rectangle {
                id: piste
                visible: grille.enPistes
                readonly property bool enFocus: case_.GridView.isCurrentItem && grille.activeFocus && !grille.enTeteAFocus
                readonly property bool joue: lecteur.chemin === case_.model.chemin
                x: grille.retraitCarte; width: parent.width - 2 * grille.retraitCarte; height: grille.hauteurPiste - 0.2 * Jetons.u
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
                TapHandler { acceptedButtons: Qt.RightButton; onTapped: { menuDeCarte.chemin = case_.model.chemin; menuDeCarte.popup() } }
            }
            Carte {
                visible: !grille.enPistes
                x: grille.retraitCarte; y: 0.7 * Jetons.u
                chemin: case_.model.chemin; titre: case_.model.titre
                // Dans la page d'une série, son nom est déjà en titre : on ne le répète pas sous chaque épisode.
                sousTitre: hote.serieOuverte ? "" : case_.model.sousTitre
                rayon: case_.model.rayon; genre: case_.model.genre; avance: case_.model.avance
                vu: case_.model.vu; vignette: case_.model.vignette; duree: case_.model.duree; index: case_.index
                paysage: grille.paysage
                largeur: grille.largeurCarte
                montrerEncre: hote.vue === "recherche"
                enFocus: case_.GridView.isCurrentItem && grille.activeFocus && !grille.enTeteAFocus
                onOuvrir: hote.ouvrirCarte(chemin, case_.index)
                // Le menu d'une série ou d'une saga n'a que ses lignes « vu » : ce n'est pas un titre.
                onMenu: if (!chemin.startsWith("album:")) { menuDeCarte.chemin = chemin; menuDeCarte.popup() }
            }
        }
        Keys.onReturnPressed: if (currentItem) hote.ouvrirCarte(currentItem.model.chemin, currentIndex)
        // Télécommande : haut depuis la première ligne mène aux boutons au-dessus de la grille.
        Keys.onUpPressed: event => {
            if (Jetons.canape && currentIndex < Math.max(1, Math.floor(width / cellWidth)))
                hote.toucheVoisins(event, { haut: [hote.boutonSerie(), hote.enTeteMusiqueVisible(), boutonDossier, boutonSansFiche, boutonCanape] })
            else event.accepted = false
        }
        // Télécommande : bas depuis la dernière ligne mène à la barre de la musique, s'il y en a une.
        Keys.onDownPressed: event => {
            const parLigne = Math.max(1, Math.floor(width / cellWidth))
            if (!(Jetons.canape && Math.floor(currentIndex / parLigne) === Math.floor((count - 1) / parLigne) && hote.entrerPied()))
                event.accepted = false
        }
        // Télécommande : gauche depuis la première colonne ramène à la colonne des rayons.
        Keys.onLeftPressed: event => {
            if (Jetons.canape && currentIndex % Math.max(1, Math.floor(width / cellWidth)) === 0) hote.focusRail()
            else event.accepted = false
        }
    }
    // Rayon vide : la mire de service occupe le rayon, la barre du rayon domine.
    MireService {
        id: mireRayon
        Keys.onPressed: event => hote.toucheSpatiale(event, mireRayon, hote.focusRail)
        visible: grille.count === 0
        anchors { left: parent.left; right: parent.right; top: titreRayon.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u; rightMargin: hote.marge; bottomMargin: 1.4 * Jetons.u }
        // Un rayon sans titre pendant que Mire parcourt les dossiers n'est pas vide : il se remplit.
        readonly property bool seRemplit: hote.vueRayon && hote.activite !== "" && barreFiltres.nombreActifs === 0
        rang: hote.rangRayon
        etat: seRemplit ? "attente" : "vide"
        titre: hote.vue === "recherche" ? "Recherche" : hote.rayonCourant.nom
        phrase: seRemplit ? hote.activite
            : hote.vue === "recherche" ? (champRecherche.text.trim() ? "Aucun titre ne correspond." : "Tapez un titre ou un nom de dossier dans le champ du haut.")
            : barreFiltres.nombreActifs > 0 ? "Aucun titre ne correspond à ces filtres. « Tout montrer », au-dessus, les retire."
            : "Ce rayon est vide. Ajoutez un dossier de votre disque ou de votre NAS : les titres apparaîtront ici."
        Bouton {
            visible: hote.vueRayon && !hote.profilEnfant
            texte: "Ajouter un dossier"; principal: true
            encre: hote.rayonCourant.encre; surEncre: hote.rayonCourant.surEncre
            onClique: hote.choisirDossier(hote.vue, "")
        }
    }
}
