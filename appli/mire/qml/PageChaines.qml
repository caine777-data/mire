// Vue Chaînes : en tête, la rangée des radios en ligne (une tuile par radio rangée, voir radios.py) ; dessous,
// la grille d'antenne, calée sur l'horloge. Une ligne par chaîne, un bloc par
// programme (sa largeur dit sa durée), un trait pour « maintenant », et un panneau qui décrit
// le programme choisi. Les vidéos courtes voisines font un seul bloc (« 6 vidéos »), dont le panneau
// donne les titres et qui se lit d'un trait. Le calcul vient de chaines.py ; ici on ne fait que dessiner.
// Les instants sont en minutes depuis minuit.
import QtQuick

Item {
    id: page

    // debut négatif : prendre l'antenne en cours de route ; sinon le programme qui commence à cette minute, et tous
    // ceux qui le suivent jusqu'à fin quand un bloc en réunit plusieurs.
    signal regarder(int numero, real debut, real fin)
    signal sortirAGauche()      // télécommande : gauche depuis le bord, la fenêtre rend le focus à la colonne
    signal ouvrirGuide()        // la rangée « 0 · Le Guide », en tête de la grille
    signal ecouter(string chemin)       // une radio de la rangée
    signal ajouterRadio()
    signal menuRadio(string chemin, var tuile)     // clic droit ou touche Menu sur une radio
    property real marge: 2.2 * Jetons.u

    readonly property int pasGraduation: 30
    // Environ trois heures au bureau ; deux en canapé, où chaque bloc doit rester lisible à trois mètres.
    readonly property int fenetreMin: Jetons.canape ? 120 : 180
    readonly property real colonne: (Jetons.canape ? 11 : 15) * Jetons.u
    readonly property int rafraichirMs: 30000
    // Le plus petit bloc où « 6 vidéos » et son heure se lisent, puis ce qu'il dure à la largeur de la page. En minutes
    // entières : la grille n'est refaite que quelques fois pendant qu'on élargit la fenêtre, pas à chaque pixel.
    readonly property real largeurLisible: 5.6 * Jetons.u
    readonly property int lisibleMin: Math.min(fenetreMin, Math.ceil(largeurLisible * fenetreMin / Math.max(1, width - marge - colonne)))

    property real maintenant: 0
    // La fenêtre démarre à la demi-heure qui précède : le trait « maintenant » reste près du bord gauche.
    readonly property real debut: Math.floor(maintenant / pasGraduation) * pasGraduation
    property var lignes: []
    property var choix: null        // { numero, debut, fin } du bloc montré dans le panneau

    // --- Radios ---
    property var niveaux: []            // sept niveaux du son, donnés par la fenêtre pendant une radio
    property var radiosRangees: []      // [{ chemin, titre, genre }]
    // Un profil enfant ne range pas de radio : sans radio à écouter, la rangée n'a rien à lui montrer.
    readonly property bool rangeeVisible: radiosRangees.length > 0 || !Jetons.lectureSeule
    readonly property real largeurTuile: 15 * Jetons.u
    // Basse : la rangée ne doit prendre à la grille des chaînes que la hauteur d'une de ses lignes.
    readonly property real hauteurTuile: 4 * Jetons.u
    // Canapé, avec des radios à montrer : titre de la page et radios tiennent sur une seule ligne.
    readonly property bool enLigne: Jetons.canape && rangeeVisible
    readonly property real tiretPointille: 0.3 * Jetons.u
    function relireRadios() { radiosRangees = bibliotheque.radiosRangees() }
    Component.onCompleted: relireRadios()
    Connections { target: bibliotheque; function onRadiosChanged() { page.relireRadios() } }
    // Télécommande : pose le focus sur la tuile de ce rang ; au-delà de la dernière radio, sur « Ajouter une radio ».
    function focusRadio(rang) {
        if (rang < rangee.count) { rangee.positionViewAtIndex(rang, ListView.Contain); const tuile = rangee.itemAtIndex(rang); if (tuile) tuile.forceActiveFocus() }
        else if (rangee.footerItem) { rangee.positionViewAtEnd(); rangee.footerItem.tuile.forceActiveFocus() }
    }

    readonly property var ligneChoisie: choix ? lignes.find(l => l.numero === choix.numero) || null : null
    readonly property var programmeChoisi: ligneChoisie ? ligneChoisie.programmes.find(p => p.debut === choix.debut) || null : null

    function choisir(numero, programme) { choix = { numero: numero, debut: programme.debut, fin: programme.fin } }

    function part(minute) { return (Math.min(debut + fenetreMin, Math.max(debut, minute)) - debut) / fenetreMin }
    // Télécommande : depuis les boutons du panneau, la flèche bas pose le focus sur le programme montré.
    function entrerGrille() {
        // Sans chaîne à l'antenne, il reste les radios à atteindre.
        if (choix === null) { if (rangeeVisible) focusRadio(0); return }
        const rang = lignes.findIndex(l => l.numero === choix.numero)
        if (rang < 0) return
        liste.positionViewAtIndex(rang, ListView.Contain)
        const ligne = liste.itemAtIndex(rang)
        const bloc = ligne ? ligne.blocA(choix.debut) : null
        if (bloc) bloc.forceActiveFocus()
    }
    // Depuis le panneau, la flèche bas rencontre d'abord la rangée du Guide, en tête de la grille.
    function entrerParLeHaut() {
        if (liste.headerItem && liste.headerItem.visible) { liste.positionViewAtBeginning(); liste.headerItem.forceActiveFocus() }
        else entrerGrille()
    }
    // En français seulement : l'anglais garde la majuscule de « Monday », l'allemand celle de tous ses noms.
    function minuscule(t) { return langues.code === "fr" ? t.charAt(0).toLowerCase() + t.slice(1) : t }

    function grilleALeFocus() {
        for (let element = page.Window.activeFocusItem; element; element = element.parent) if (element === liste) return true
        return false
    }
    // La grille est remplacée d'un bloc. Elle se relit toute seule (la demi-heure change, des fiches arrivent pendant
    // la recherche en ligne) : sans précaution la liste remonterait en haut et le bloc tenu par la télécommande
    // disparaîtrait avec son focus, au milieu d'une lecture de la grille.
    function relire() {
        // Compté depuis le haut de la liste, qui n'est pas zéro : la rangée du Guide, son en-tête, est posée au-dessus.
        const defilement = liste.contentY - liste.originY, tenaitFocus = grilleALeFocus()
        maintenant = chaines.minute()
        lignes = chaines.antenneRegroupee(debut, fenetreMin, lisibleMin)
        // Un bloc réuni change quand la fenêtre avance : ses premières vidéos en sortent, son début n'est plus le même.
        // Le choix suit donc le bloc qui recouvre l'ancien, et ne compte pas sur un début inchangé.
        const reste = ligneChoisie ? ligneChoisie.programmes.find(p => p.debut < choix.fin && p.fin > choix.debut) : undefined
        if (reste) choisir(choix.numero, reste)
        else {
            // Un choix dont le programme est sorti de la fenêtre revient à ce qui passe sur la première chaîne à l'antenne.
            const premiere = lignes.find(l => l.relache === "")
            const enCours = premiere ? premiere.programmes.find(p => p.debut <= maintenant && maintenant < p.fin) : undefined
            if (enCours) choisir(premiere.numero, enCours)
            else choix = null
        }
        liste.forceLayout()
        liste.contentY = liste.originY + Math.max(0, Math.min(defilement, liste.contentHeight - liste.height))
        if (tenaitFocus) entrerGrille()
    }
    // Les radios se relisent aussi à l'ouverture : le profil a pu changer, ou une sauvegarde être relue.
    onVisibleChanged: if (visible) { relire(); relireRadios() }
    onFenetreMinChanged: if (visible) relire()
    onLisibleMinChanged: if (visible) relire()
    Connections { target: chaines; function onChange() { if (page.visible) page.relire() } }
    // L'heure avance : le trait suit.
    // On ne redemande la grille que lorsque la fenêtre change de demi-heure : la redessiner
    // ferait perdre le focus posé sur un bloc.
    function avancer() {
        const minute = chaines.minute()
        if (Math.floor(minute / pasGraduation) * pasGraduation !== debut) relire()
        else maintenant = minute
    }
    Timer { interval: page.rafraichirMs; repeat: true; running: page.visible; onTriggered: page.avancer() }

    // Une tuile de la rangée des radios : une radio rangée, ou « Ajouter une radio ».
    component TuileRadio: Rectangle {
        id: tuile
        property string nom: ""
        property string genre: ""
        property bool ecoute: false     // c'est elle qu'on entend
        property bool ajout: false      // la tuile « Ajouter une radio »
        signal active()
        signal menu()
        signal versGauche()
        signal versDroite()
        width: page.largeurTuile
        height: page.hauteurTuile
        activeFocusOnTab: true
        color: ecoute || survolTuile.hovered ? Jetons.surface2 : ajout ? "transparent" : Jetons.surface
        // La tuile d'ajout a un bord en pointillé (dessiné plus bas) : ce n'est pas encore une radio.
        border.width: activeFocus ? 0.25 * Jetons.u : ecoute ? 2 : ajout ? 0 : 1
        border.color: activeFocus || ecoute ? Jetons.crete : Jetons.trait
        Canvas {
            visible: tuile.ajout && !tuile.activeFocus
            anchors.fill: parent
            onPaint: {
                const trait = getContext("2d")
                trait.reset()
                trait.strokeStyle = Jetons.texte2
                trait.lineWidth = 1
                trait.setLineDash([page.tiretPointille, page.tiretPointille])
                trait.strokeRect(0.5, 0.5, width - 1, height - 1)
            }
        }
        Accessible.role: Accessible.Button
        Accessible.name: ajout ? qsTr("Ajouter une radio") : Jetons.phrase(ecoute ? qsTr("%1, à l'écoute") : qsTr("%1, radio"), nom)
        Accessible.onPressAction: active()

        // Les sept barres de la mire : elles battent pour la radio à l'écoute, restent couchées pour les autres.
        Battement { visible: tuile.ecoute; x: 0.8 * Jetons.u; y: 0.9 * Jetons.u; width: 2.8 * Jetons.u; height: 2.2 * Jetons.u; niveaux: page.niveaux }
        Row {
            visible: !tuile.ecoute && !tuile.ajout
            x: 0.8 * Jetons.u; y: 2.7 * Jetons.u
            Repeater { model: Jetons.rayons.length; Rectangle { width: 0.4 * Jetons.u; height: 0.4 * Jetons.u; color: index % 2 ? "transparent" : Jetons.trait } }
        }
        Titre { Accessible.ignored: true; visible: !tuile.ajout; x: 4.2 * Jetons.u; y: 0.6 * Jetons.u; width: parent.width - 4.9 * Jetons.u; color: Jetons.crete; taille: 0.95 * Jetons.u; text: tuile.nom }
        // Sous le nom : le genre, ou « À l'écoute » pour celle qu'on entend.
        Texte { Accessible.ignored: true; visible: !tuile.ajout; x: 4.2 * Jetons.u; y: 2.15 * Jetons.u; width: parent.width - 4.9 * Jetons.u
            color: tuile.ecoute ? Jetons.crete : Jetons.texte2; graisse: tuile.ecoute ? 600 : 400
            taille: (Jetons.canape ? 0.8 : 0.85) * Jetons.u; text: tuile.ecoute ? qsTr("À l'écoute") : tuile.genre }
        Texte { Accessible.ignored: true; visible: tuile.ajout; anchors.centerIn: parent; graisse: 600; text: qsTr("+  Ajouter une radio") }
        HoverHandler { id: survolTuile; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: tuile.active() }
        TapHandler { acceptedButtons: Qt.RightButton; onTapped: tuile.menu() }
        Keys.onReturnPressed: active()
        Keys.onEnterPressed: active()
        Keys.onSpacePressed: active()
        Keys.onMenuPressed: menu()
        Keys.onLeftPressed: versGauche()
        Keys.onRightPressed: versDroite()
        Keys.onDownPressed: if (panneau.visible) boutonPrincipal.forceActiveFocus()
    }

    // --- En-tête : titre, radios, explication, panneau du programme choisi ---
    Column {
        id: tete
        anchors { left: parent.left; right: parent.right; rightMargin: page.marge }
        spacing: 0.7 * Jetons.u

        // En Canapé tout est plus gros et la grille manque de hauteur : le titre de la page passe sur la ligne des radios
        // (voir « ligneRadios »), et les deux titres de partie se taisent.
        Titre { visible: !page.enLigne; text: qsTr("Chaînes"); taille: 2.6 * Jetons.u }

        Row {
            visible: page.rangeeVisible && !page.enLigne
            spacing: 1.2 * Jetons.u
            Titre { anchors.baseline: precisionRadios.baseline; text: qsTr("Radios") }
            Texte { id: precisionRadios; color: Jetons.texte2; text: qsTr("En direct, par Internet") }
        }
        Item {
          id: ligneRadios
          visible: page.rangeeVisible
          width: parent.width
          height: page.hauteurTuile
          Titre { id: titreEnLigne; visible: page.enLigne; anchors.verticalCenter: parent.verticalCenter; text: qsTr("Chaînes"); taille: 2.6 * Jetons.u }
          ListView {
            id: rangee
            anchors { left: page.enLigne ? titreEnLigne.right : parent.left; leftMargin: page.enLigne ? 1.6 * Jetons.u : 0; right: parent.right }
            height: page.hauteurTuile
            orientation: ListView.Horizontal
            spacing: 0.9 * Jetons.u
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: page.radiosRangees
            FonduDroit { liste: rangee }
            delegate: TuileRadio {
                required property var modelData
                required property int index
                nom: modelData.titre
                genre: modelData.genre || qsTr("En direct")
                ecoute: lecteur.chemin === modelData.chemin
                onActive: page.ecouter(modelData.chemin)
                id: tuileRadio
                onMenu: page.menuRadio(modelData.chemin, tuileRadio)
                onVersGauche: index === 0 ? page.sortirAGauche() : page.focusRadio(index - 1)
                onVersDroite: page.focusRadio(index + 1)
            }
            // « Ajouter une radio » ferme la rangée ; un profil enfant ne l'a pas.
            footer: Jetons.lectureSeule ? null : tuileAjout
            Component {
                id: tuileAjout
                Item {
                    readonly property alias tuile: ajout
                    readonly property real retrait: rangee.count > 0 ? rangee.spacing : 0
                    width: page.largeurTuile + retrait
                    height: page.hauteurTuile
                    TuileRadio {
                        id: ajout
                        x: parent.retrait
                        ajout: true
                        onActive: page.ajouterRadio()
                        onVersGauche: rangee.count > 0 ? page.focusRadio(rangee.count - 1) : page.sortirAGauche()
                    }
                }
            }
          }
        }
        // Avec les radios au-dessus, la grille a besoin de son nom.
        Titre { visible: page.rangeeVisible && page.lignes.length > 0 && !page.enLigne; topPadding: 0.5 * Jetons.u; text: qsTr("Chaînes de la maison") }

        // Pas de chaîne : la mire de service le dit, comme pour tous les autres vides.
        MireService {
            id: mireVide
            visible: page.lignes.length === 0
            width: parent.width
            height: visible ? Math.max(14 * Jetons.u, page.height - y - 1.4 * Jetons.u) : 0
            titre: qsTr("Pas encore de chaîne")
            phrase: qsTr("Une chaîne apparaît dès qu'un rayon a de quoi la tenir : six titres, ou quatre heures. Ajoutez un dossier à un rayon, et laissez à Mire le temps de mesurer la durée des fichiers.")
        }

        Rectangle {
            id: panneau
            visible: page.programmeChoisi !== null
            width: parent.width
            // En Canapé les boutons passent sous le texte : à côté, ils ne lui laissaient qu'une colonne où tout était coupé.
            readonly property bool empile: Jetons.canape || width < actions.width + 32 * Jetons.u      // ou petite fenêtre
            height: empile ? description.height + actions.height + 2.4 * Jetons.u : Math.max(7.2 * Jetons.u, description.height + 1.8 * Jetons.u)
            color: Jetons.surface
            border.width: 1
            border.color: Jetons.trait
            readonly property var p: page.programmeChoisi || ({ debut: 0, fin: 0, titre: "", precision: "", rayon: "accueil" })
            readonly property var ligne: page.ligneChoisie || ({ numero: 0, nom: "", origine: "", encre: "accueil", perso: false })
            readonly property bool enCours: p.debut <= page.maintenant && page.maintenant < p.fin
            // Un programme en cours se prend en cours de route, comme à la télévision, avec le début
            // en second choix ; un programme à venir s'annonce et peut se lancer tout de suite.
            readonly property string annonce: enCours
                ? Jetons.phrase(qsTr("En cours depuis %1 · reste %2 · fin à %3"), Jetons.heureDite(p.debut), Jetons.dureeDite(Math.max(1, p.fin - page.maintenant) * 60), Jetons.heureDite(p.fin))
                : p.debut > page.maintenant
                    ? Jetons.phrase(qsTr("Commence à %1, dans %2 · durée %3"), Jetons.heureDite(p.debut), Jetons.dureeDite(Math.max(1, p.debut - page.maintenant) * 60), Jetons.dureeDite(Math.max(1, p.fin - p.debut) * 60))
                    : Jetons.phrase(qsTr("Terminé à %1 · durée %2"), Jetons.heureDite(p.fin), Jetons.dureeDite(Math.max(1, p.fin - p.debut) * 60))

            Column {
                id: description
                anchors { left: parent.left; right: panneau.empile ? parent.right : actions.left; leftMargin: 1.1 * Jetons.u; rightMargin: panneau.empile ? 1.1 * Jetons.u : 1.6 * Jetons.u }
                y: panneau.empile ? 0.9 * Jetons.u : (parent.height - height) / 2
                spacing: 0.25 * Jetons.u
                Row {
                    width: parent.width
                    spacing: 0.6 * Jetons.u
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; color: Jetons.rayon(panneau.ligne.encre).encre }
                    Texte {
                        width: parent.width - 1.3 * Jetons.u
                        color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.88) * Jetons.u
                        wrapMode: Text.WordWrap; maximumLineCount: 3
                        text: Jetons.phrase(panneau.ligne.origine ? qsTr("Chaîne %1 · %2 · %3 : %4") : qsTr("Chaîne %1 · %2 · %3"), panneau.ligne.numero, panneau.ligne.nom,
                                            panneau.ligne.perso ? qsTr("chaîne perso") : qsTr("thème automatique"), page.minuscule(panneau.ligne.origine || ""))
                    }
                }
                Texte { width: parent.width; taille: 1.3 * Jetons.u; graisse: 700; text: panneau.p.titre
                    wrapMode: Jetons.canape ? Text.WordWrap : Text.NoWrap; maximumLineCount: Jetons.canape ? 2 : 1 }
                // En Canapé la ligne est trop longue pour sa place : deux lignes plutôt que « En cours d… ».
                // Un bloc réuni donne ses titres, après l'horaire : s'il y en a trop, ce sont les derniers qui manquent.
                Texte { width: parent.width; color: Jetons.texte2
                    text: panneau.p.titres ? panneau.annonce + " · " + panneau.p.titres.join(" · ") : panneau.p.precision + " · " + panneau.annonce
                    wrapMode: Text.WordWrap; maximumLineCount: Jetons.canape ? 2 : 3 }
            }
            Row {
                id: actions
                x: panneau.empile ? 1.1 * Jetons.u : parent.width - width - 1.1 * Jetons.u
                y: panneau.empile ? parent.height - height - 0.9 * Jetons.u : (parent.height - height) / 2
                spacing: 0.6 * Jetons.u
                // Blanc de crête quelle que soit la chaîne : à l'encre d'une chaîne grise, il semblait désactivé.
                Bouton {
                    id: boutonPrincipal
                    principal: true
                    texte: panneau.enCours ? qsTr("Prendre en cours de route") : qsTr("Regarder maintenant")
                    onClique: page.regarder(page.choix.numero, panneau.enCours ? -1 : page.choix.debut, page.choix.fin)
                    Keys.onDownPressed: page.entrerParLeHaut()
                    Keys.onUpPressed: if (page.rangeeVisible) page.focusRadio(0)
                    Keys.onRightPressed: if (boutonDebut.visible) boutonDebut.forceActiveFocus()
                    Keys.onLeftPressed: page.sortirAGauche()
                }
                Bouton {
                    id: boutonDebut
                    // L'attente du film du soir est « en cours », mais rien n'y a commencé.
                    readonly property bool utile: panneau.enCours && panneau.p.rayon !== "attente"
                    visible: utile; texte: qsTr("Depuis le début"); onClique: page.regarder(page.choix.numero, page.choix.debut, page.choix.fin)
                    // Le programme finit pendant que la télécommande est sur ce bouton : un élément caché garde le focus
                    // de Qt, sans que rien ne le montre. Il passe au bouton qui reste.
                    onUtileChanged: if (!utile && activeFocus) boutonPrincipal.forceActiveFocus()
                    Keys.onDownPressed: page.entrerParLeHaut()
                    Keys.onUpPressed: if (page.rangeeVisible) page.focusRadio(0)
                    Keys.onLeftPressed: boutonPrincipal.forceActiveFocus()
                }
            }
        }
    }

    property alias antenne: zoneAntenne      // encadrée par la visite guidée
    // Hauteur de la grille jusqu'au bas de cette chaîne : la visite n'en coupe aucune en deux.
    function hauteurJusqua(rang) {
        const chaine = liste.itemAtIndex(Math.min(rang, liste.count - 1))
        return chaine ? liste.y + chaine.y + chaine.height - liste.contentY : zoneAntenne.height
    }
    // --- Grille ---
    Rectangle {
        id: zoneAntenne
        visible: page.lignes.length > 0
        anchors { left: parent.left; right: parent.right; top: tete.bottom; bottom: parent.bottom; rightMargin: page.marge; topMargin: 1.1 * Jetons.u; bottomMargin: 1.2 * Jetons.u }
        color: "transparent"
        border.width: 1
        border.color: Jetons.trait
        clip: true

        // Échelle du temps : elle reste en haut pendant que les chaînes défilent.
        Rectangle {
            id: heures
            z: 2
            x: 1; y: 1
            width: parent.width - 2
            height: 2.3 * Jetons.u
            color: Jetons.fond
            Rectangle {
                width: page.colonne; height: parent.height; color: Jetons.surface
                Texte { anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 0.9 * Jetons.u; rightMargin: 0.5 * Jetons.u }
                    color: Jetons.texte2; taille: 0.85 * Jetons.u; text: { page.maintenant; langues.code; return chaines.jourDit() } }
            }
            Item {
                id: echelle
                x: page.colonne
                width: parent.width - page.colonne
                height: parent.height
                // Largeur d'un libellé d'heure, en minutes de la fenêtre : sert à taire la graduation que le cartouche couvrirait.
                readonly property real minutesParLibelle: page.fenetreMin * 3.4 * Jetons.u / Math.max(1, width)
                Repeater {
                    model: page.fenetreMin / page.pasGraduation
                    Item {
                        required property int index
                        readonly property real minute: page.debut + index * page.pasGraduation
                        readonly property bool masquee: page.maintenant - minute > -echelle.minutesParLibelle / 2 && page.maintenant - minute < echelle.minutesParLibelle * 1.3
                        x: index * echelle.width / (page.fenetreMin / page.pasGraduation)
                        height: echelle.height
                        Rectangle { width: 1; height: parent.height; color: Jetons.trait }
                        Texte { x: 0.5 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; visible: !parent.masquee
                            color: Jetons.texte2; taille: 0.85 * Jetons.u; font.features: ({ "tnum": 1 }); text: Jetons.heureCourte(parent.minute) }
                    }
                }
                // Cartouche de l'heure courante : le blanc de crête, réservé au présent.
                Rectangle {
                    x: Math.max(0, Math.min(echelle.width - width, page.part(page.maintenant) * echelle.width - width / 2))
                    y: 0.35 * Jetons.u
                    width: heureCourante.implicitWidth + 0.8 * Jetons.u
                    height: parent.height - 0.7 * Jetons.u
                    color: Jetons.crete
                    Texte { id: heureCourante; anchors.centerIn: parent; color: Jetons.fond; graisse: 700; taille: 0.8 * Jetons.u; font.features: ({ "tnum": 1 }); text: Jetons.heureCourte(page.maintenant) }
                }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
        }

        FondusVerticaux { defilant: liste; z: 1 }
        ListView {
            id: liste
            anchors { left: parent.left; right: parent.right; top: heures.bottom; bottom: parent.bottom; margins: 1; topMargin: 0 }
            clip: true
            model: page.lignes
            boundsBehavior: Flickable.StopAtBounds
            // L'en-tête grandit quand on passe en Canapé, même grille affichée : une liste qui montrait son haut le montre encore.
            property real hautConnu: 0
            onOriginYChanged: { if (Math.abs(contentY - hautConnu) < 1) contentY = originY; hautConnu = originY }
            // Les titres d'un bloc réuni donnent une ligne de plus au panneau, que la grille perd en hauteur : la ligne que
            // tient la télécommande, si elle était la dernière montrée, passerait sous le bord.
            onHeightChanged: if (page.choix !== null && page.grilleALeFocus() && !headerItem.activeFocus) positionViewAtIndex(page.lignes.findIndex(l => l.numero === page.choix.numero), ListView.Contain)

            // Chaîne 0, le Guide : toute la soirée, chaîne par chaîne. Elle n'a pas de programme, seulement un accès.
            header: Rectangle {
                id: rangeeGuide
                z: 2        // au-dessus du trait « maintenant », qui ne concerne que les vraies chaînes
                width: liste.width
                height: 3.9 * Jetons.u
                color: activeFocus || survolGuide.hovered ? Jetons.surface2 : Jetons.fond
                border.width: activeFocus ? 0.2 * Jetons.u : 0
                border.color: Jetons.crete
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: qsTr("Chaîne 0, le Guide : toute la soirée, chaîne par chaîne")
                Accessible.onPressAction: page.ouvrirGuide()
                Texte { Accessible.ignored: true; id: numeroGuide; x: 0.9 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 1.7 * Jetons.u
                    color: Jetons.texte2; font.features: ({ "tnum": 1 }); text: "0" }
                Rectangle { id: carreGuide; anchors { left: numeroGuide.right; leftMargin: 0.5 * Jetons.u; verticalCenter: parent.verticalCenter }
                    width: 0.7 * Jetons.u; height: width; color: Jetons.crete }
                Texte { Accessible.ignored: true; anchors { left: carreGuide.right; leftMargin: 0.7 * Jetons.u; verticalCenter: parent.verticalCenter }
                    width: page.colonne - x - 0.6 * Jetons.u; graisse: 700; color: Jetons.crete; text: qsTr("Le Guide"); fontSizeMode: Text.HorizontalFit; minimumPixelSize: 0.8 * Jetons.u }
                Texte { Accessible.ignored: true; x: page.colonne + 0.6 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - Jetons.u
                    color: Jetons.texte2; taille: 0.9 * Jetons.u; text: qsTr("Toute la soirée, chaîne par chaîne") }
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                HoverHandler { id: survolGuide; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: page.ouvrirGuide() }
                Keys.onReturnPressed: page.ouvrirGuide()
                Keys.onEnterPressed: page.ouvrirGuide()
                Keys.onUpPressed: { if (boutonPrincipal.visible) boutonPrincipal.forceActiveFocus(); else if (page.rangeeVisible) page.focusRadio(0) }
                Keys.onDownPressed: page.entrerGrille()
                Keys.onLeftPressed: page.sortirAGauche()
            }

            // Trait « maintenant » : derrière les blocs, pour ne pas barrer leur titre ; dans le programme
            // en cours, c'est la fin de la jauge qui marque l'instant.
            Rectangle {
                parent: liste.contentItem
                z: 0
                x: page.colonne + page.part(page.maintenant) * (liste.width - page.colonne) - 1
                width: 2
                height: liste.contentHeight
                color: Jetons.crete
            }

            delegate: Item {
                id: ligne
                required property var modelData
                required property int index
                // Chaîne aux contenus mêlés : chaque bloc porte l'encre du rayon d'où vient son titre.
                readonly property bool melee: modelData.encre === "accueil" || modelData.encre === "playlists"
                z: 1
                width: liste.width
                height: Math.max(3.9 * Jetons.u, nomChaine.height + 0.8 * Jetons.u)

                // Bloc de cette ligne qui couvre la minute donnée : sert aux flèches haut et bas.
                function blocA(minute) {
                    for (let i = 0; i < blocs.count; i++) {
                        const bloc = blocs.itemAt(i)
                        if (bloc && bloc.visible && bloc.modelData.debut <= minute && minute < bloc.modelData.fin) return bloc
                    }
                    return null
                }

                Rectangle {
                    id: caseChaine
                    // Ce qui passe sur cette chaîne à l'instant ; rien pour une chaîne en relâche ou fermée à cette heure.
                    readonly property var aLAntenne: ligne.modelData.programmes.find(p => p.debut <= page.maintenant && page.maintenant < p.fin) || null
                    width: page.colonne; height: parent.height
                    color: survolChaine.hovered ? Jetons.surface2 : Jetons.surface
                    // À la souris, la case de la chaîne vaut son programme en cours : elle le montre dans le panneau,
                    // prêt à être regardé. La télécommande, elle, passe par les blocs de la grille.
                    HoverHandler { id: survolChaine; enabled: caseChaine.aLAntenne !== null; cursorShape: Qt.PointingHandCursor }
                    TapHandler {
                        enabled: caseChaine.aLAntenne !== null
                        onTapped: { page.choisir(ligne.modelData.numero, caseChaine.aLAntenne); boutonPrincipal.forceActiveFocus() }
                    }
                    Texte { id: numero; x: 0.9 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 1.7 * Jetons.u
                        color: Jetons.texte2; font.features: ({ "tnum": 1 }); text: ligne.modelData.numero }
                    Rectangle { id: encreChaine; anchors { left: numero.right; leftMargin: 0.5 * Jetons.u; verticalCenter: parent.verticalCenter }
                        width: 0.7 * Jetons.u; height: width; color: Jetons.rayon(ligne.modelData.encre).encre }
                    Column {
                        id: nomChaine
                        anchors { left: encreChaine.right; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 0.7 * Jetons.u; rightMargin: 0.2 * Jetons.u }
                        // Deux lignes : un nom coupé se lit comme une faute, et ceux de Mire s'allongent d'une langue à l'autre.
                        Texte { width: parent.width; text: ligne.modelData.nom
                            wrapMode: Text.WordWrap; maximumLineCount: 2 }
                        // En canapé la colonne se resserre : l'origine de la chaîne se lit dans le panneau.
                        Texte { width: parent.width; visible: !Jetons.canape; color: Jetons.texte2; taille: 0.8 * Jetons.u
                            wrapMode: Text.WordWrap; elide: Text.ElideNone; text: ligne.modelData.origine }
                    }
                    Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Jetons.trait }
                }

                Item {
                    id: piste
                    x: page.colonne
                    width: parent.width - page.colonne
                    height: parent.height
                    clip: true

                    // Jour de relâche : la mire, comme à l'antenne quand il n'y a rien à diffuser.
                    Item {
                        visible: ligne.modelData.relache !== ""
                        anchors { fill: parent; topMargin: 0.3 * Jetons.u; bottomMargin: 0.3 * Jetons.u }
                        Barres { anchors.fill: parent; opaciteBarres: 0.3 }
                        Rectangle {
                            x: 0.6 * Jetons.u
                            anchors.verticalCenter: parent.verticalCenter
                            width: texteRelache.implicitWidth + 1.2 * Jetons.u
                            height: texteRelache.implicitHeight + 0.4 * Jetons.u
                            color: Jetons.fond; border.width: 1; border.color: Jetons.trait
                            Texte { id: texteRelache; anchors.centerIn: parent; taille: 0.85 * Jetons.u; text: ligne.modelData.relache }
                        }
                    }

                    Repeater {
                        id: blocs
                        model: ligne.modelData.programmes
                        Rectangle {
                            id: bloc
                            required property var modelData
                            required property int index
                            readonly property real gauche: page.part(modelData.debut)
                            readonly property real droite: page.part(modelData.fin)
                            readonly property bool passe: modelData.fin <= page.maintenant
                            readonly property bool enCours: !passe && modelData.debut <= page.maintenant
                            readonly property bool choisi: page.choix !== null && page.choix.numero === ligne.modelData.numero && page.choix.debut === modelData.debut
                            function choisir() { page.choisir(ligne.modelData.numero, modelData) }
                            // Pour les lecteurs d'écran : la chaîne, le programme, ses heures, s'il passe en ce moment, et ce qu'un bloc réunit.
                            Accessible.role: Accessible.Button
                            Accessible.name: Jetons.phrase(enCours ? qsTr("%1 : %2, de %3 à %4, en ce moment") : qsTr("%1 : %2, de %3 à %4"), ligne.modelData.nom, modelData.titre, Jetons.heureDite(modelData.debut), Jetons.heureDite(modelData.fin))
                                + (modelData.titres ? " : " + modelData.titres.join(", ") : "")
                            Accessible.onPressAction: choisir()
                            // Vers la ligne voisine : le bloc qui passe au même moment (au milieu de la partie visible de celui-ci).
                            function allerLigne(pas) {
                                const milieu = (Math.max(page.debut, modelData.debut) + Math.min(page.debut + page.fenetreMin, modelData.fin)) / 2
                                // Une chaîne en relâche n'a aucun bloc : on l'enjambe, sinon les flèches restent
                                // bloquées devant elle et les chaînes suivantes sont hors d'atteinte.
                                // On cherche dans les données, sans toucher à la vue : une ligne hors de l'écran
                                // n'existe pas encore, et la liste ne doit bouger que si l'on a où aller.
                                for (let rang = ligne.index + pas; rang >= 0 && rang < liste.count; rang += pas) {
                                    const programmes = page.lignes[rang].programmes
                                    if (!programmes.some(p => p.debut <= milieu && milieu < p.fin)) continue
                                    liste.positionViewAtIndex(rang, ListView.Contain)
                                    const voisine = liste.itemAtIndex(rang)
                                    const cible = voisine ? voisine.blocA(milieu) : null
                                    if (cible) cible.forceActiveFocus()
                                    return
                                }
                                // Rien au-dessus : la rangée du Guide, puis les boutons du panneau, d'où l'on est entré dans la grille.
                                if (pas < 0 && liste.headerItem && liste.headerItem.visible) { liste.positionViewAtBeginning(); liste.headerItem.forceActiveFocus() }
                                else if (pas < 0) boutonPrincipal.forceActiveFocus()
                            }

                            visible: droite > gauche
                            x: gauche * piste.width
                            y: 0.3 * Jetons.u
                            width: Math.max(0, (droite - gauche) * piste.width - 2)
                            height: piste.height - 0.6 * Jetons.u
                            activeFocusOnTab: true
                            clip: true
                            opacity: passe ? 0.5 : 1
                            color: enCours || survol.hovered ? Jetons.surface2 : Jetons.surface
                            border.width: activeFocus ? 0.2 * Jetons.u : 1
                            border.color: activeFocus ? Jetons.crete : choisi ? Jetons.texte : enCours ? Jetons.texte2 : Jetons.trait

                            Rectangle { visible: ligne.melee; x: 1; y: 1; width: 0.3 * Jetons.u; height: parent.height - 2; color: Jetons.rayon(bloc.modelData.rayon).encre }
                            // Un bloc trop étroit pour être lu ne garde que ce qui tient ; le titre reste dans le panneau.
                            Column {
                                visible: bloc.width > 2.4 * Jetons.u
                                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: (ligne.melee ? 0.9 : 0.6) * Jetons.u; rightMargin: 0.4 * Jetons.u }
                                // Le nom d'une séance finit par son année : plutôt que de la couper, il passe à la ligne et prend la place de l'heure.
                                Texte { id: titreBloc; Accessible.ignored: true; width: parent.width; taille: (Jetons.canape ? 1 : 0.9) * Jetons.u; graisse: bloc.enCours ? 700 : 400; text: bloc.modelData.titre
                                    wrapMode: bloc.modelData.clips > 1 ? Text.WordWrap : Text.NoWrap; maximumLineCount: bloc.modelData.clips > 1 ? 2 : 1 }
                                Texte { Accessible.ignored: true; width: parent.width; visible: bloc.width > 4.4 * Jetons.u && titreBloc.lineCount === 1; color: Jetons.texte2; taille: 0.8 * Jetons.u
                                    font.features: ({ "tnum": 1 }); text: Jetons.heureCourte(bloc.modelData.debut)
                                        // Une séance de souvenirs dit aussi combien de clips elle réunit.
                                        + (bloc.modelData.clips > 1 && bloc.width > 8.5 * Jetons.u ? " · " + qsTr("%n clip(s)", "", bloc.modelData.clips) : "") }
                            }
                            // Temps écoulé du programme en cours : la jauge s'arrête sous le trait « maintenant ».
                            Rectangle {
                                visible: bloc.enCours
                                anchors.bottom: parent.bottom
                                width: (page.part(page.maintenant) - bloc.gauche) * piste.width
                                height: 0.28 * Jetons.u
                                color: Jetons.crete
                            }

                            HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
                            // Le focus suffit à renseigner le panneau (télécommande) ; le clic amène en plus
                            // le focus sur le bouton principal, pour valider d'une touche.
                            onActiveFocusChanged: if (activeFocus) choisir()
                            TapHandler { onTapped: { bloc.choisir(); boutonPrincipal.forceActiveFocus() } }
                            Keys.onReturnPressed: { choisir(); boutonPrincipal.clique() }
                            Keys.onEnterPressed: { choisir(); boutonPrincipal.clique() }
                            Keys.onLeftPressed: { const voisin = blocs.itemAt(index - 1); if (voisin && voisin.visible) voisin.forceActiveFocus(); else page.sortirAGauche() }
                            Keys.onRightPressed: { const voisin = blocs.itemAt(index + 1); if (voisin && voisin.visible) voisin.forceActiveFocus() }
                            Keys.onUpPressed: allerLigne(-1)
                            Keys.onDownPressed: allerLigne(1)
                        }
                    }
                }
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
            }
        }
    }
}
