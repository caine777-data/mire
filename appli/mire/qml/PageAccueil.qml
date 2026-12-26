// Page d'accueil de Mire, sortie de Principal.qml. Elle se présente comme une antenne : l'horloge tient lieu de
// titre d'écran, puis viennent « En ce moment » (ce que chaque chaîne diffuse), « Reprendre » (titres commencés et épisodes
// suivants), « Ajoutés récemment » et une rangée par rayon. Bibliothèque vide : la mire de service dit quoi faire.
// Elle attend dans « hote » la fenêtre principale (id « fenetre »), plus la zone de contenu, le bouton « Canapé » de la barre
// d'outils. La fenêtre pose le focus par premiereRangee().
import QtQuick
import QtQuick.Controls.Basic
import Mire

Flickable {
    required property var hote
    required property Item barreOutils
    required property var zoneContenu
    required property var boutonCanape
    id: pageAccueil
    visible: hote.vue === "accueil"
    anchors { left: parent.left; right: parent.right; top: barreOutils.bottom; bottom: parent.bottom; leftMargin: 2.2 * Jetons.u - debord; topMargin: 1.2 * Jetons.u }
    // La page rogne ce qui la dépasse : elle commence donc un peu avant son contenu, pour laisser entier le contour
    // de la première carte d'une rangée, grossie au focus.
    readonly property real debord: 1.2 * Jetons.u
    contentHeight: accueil.height + 2 * Jetons.u
    clip: true

    // --- Heure d'antenne : celle des chaînes, pour que l'horloge et les tuiles ne se contredisent jamais ---
    property real minute: chaines.minute()
    // Relu à chaque minute (il change à minuit) et quand la langue change.
    readonly property string jourDit: { minute; langues.code; return chaines.jourDit() }
    // Le film du soir (voir chaines.rendezVous) ; vide hors de ses heures et les jours sans rendez-vous.
    property var rendezVous: ({})
    property var enCeMoment: []
    // Vrai une fois l'antenne lue. Une bibliothèque sans chaîne garde une rangée vide : c'est une réponse, pas une
    // lecture manquée, et la redemander à chaque battement de l'horloge ne servirait à rien.
    property bool antenneLue: false
    property bool deuxPointsAllumes: true
    // Tuiles vides montrées pendant que les chaînes se composent en fond (grande bibliothèque, au lancement).
    readonly property int tuilesEnAttente: 4
    readonly property real debutAnnonceMin: 18 * 60     // comme chaines.DEBUT_ANNONCE_S : le film du soir s'annonce dès 18 h
    readonly property int periodeHorlogeMs: 500      // un battement des deux-points par seconde
    // Le modèle est remplacé d'un bloc : sans précaution, la tuile choisie et le défilement reviendraient
    // au début à chaque minute, et un OK pressé à cet instant ouvrirait une autre chaîne que celle visée.
    function relireAntenne() {
        antenneLue = true
        const rang = listeAntenne.currentIndex, defilement = listeAntenne.contentX
        // En tête, le Guide (chaîne 0) : il n'a pas de programme, il mène à tous les autres. Sans chaîne à l'antenne, rien.
        // Chaînes pas encore composées : la rangée garde sa place avec des tuiles vides, remplies sans rien déplacer
        // quand la composition finit (signal chaines.change). Plus rien n'y est à prendre, le focus n'y entre pas.
        const prete = chaines.antennePrete()
        const enCours = prete ? chaines.enCeMoment() : []
        if (!prete) enCeMoment = Array.from({ length: tuilesEnAttente }, () => ({ vide: true, numero: -1, nom: "", titre: "", debut: 0, fin: 0, encre: "accueil", chemin: "" }))
        else enCeMoment = enCours.length > 0 ? [{ guide: true, numero: 0, nom: qsTr("Le Guide"), titre: "", debut: 0, fin: 0, encre: "accueil", chemin: "" }].concat(enCours) : []
        // Le rendez-vous du soir suit la même horloge. S'il s'efface (film fini) alors qu'il tenait le focus,
        // la télécommande retombe sur la première rangée : sans cela plus aucune flèche ne répondrait.
        const tenaitFocus = annonceSoir.activeFocus
        rendezVous = hote.profilEnfant ? ({}) : chaines.rendezVous()
        if (tenaitFocus && !annonceSoir.visible) hote.focusSousBandeau()
        if (rang >= 0 && rang < listeAntenne.count) listeAntenne.currentIndex = rang
        listeAntenne.contentX = Math.max(0, Math.min(defilement, listeAntenne.contentWidth - listeAntenne.width))
    }
    Timer {
        interval: pageAccueil.periodeHorlogeMs
        repeat: true
        // Page cachée (lecture en cours, autre rayon) : rien ne tourne.
        running: pageAccueil.visible
        triggeredOnStart: true
        onTriggered: {
            const avant = Math.floor(pageAccueil.minute)
            pageAccueil.minute = chaines.minute()
            pageAccueil.deuxPointsAllumes = application.mouvementReduit || !pageAccueil.deuxPointsAllumes
            // Les tuiles ne changent qu'à la minute : un programme finit, un autre commence.
            if (Math.floor(pageAccueil.minute) !== avant || !pageAccueil.antenneLue) pageAccueil.relireAntenne()
        }
    }
    // Page cachée : la relecture attend son retour à l'écran, que l'horloge annonce dès son premier battement.
    Connections { target: chaines; function onChange() { if (pageAccueil.visible) pageAccueil.relireAntenne(); else pageAccueil.antenneLue = false } }

    // --- Focus au clavier et à la télécommande : les rangées visibles, de haut en bas ---
    readonly property bool antenneEnAttente: enCeMoment.length > 0 && enCeMoment[0].vide === true
    function rangees() {
        return [listeAntenne, listeReprendre, listeRecents, listeFilms, listeSeries, listePerso]
            .filter(r => r.visible && r.count > 0 && !(r === listeAntenne && antenneEnAttente))
    }
    // Bibliothèque vide : la télécommande entre dans la mire de service, seul contenu de la page.
    readonly property Item mireVide: mireAccueil
    function premiereRangee() { return rangees()[0] || null }
    // La rangée et la carte choisies en dernier : une lecture, un passage par la colonne ou une autre page y ramènent.
    property Item rangeeTenue: null
    property string carteTenue: ""
    function retenir(rangee) {
        // Page cachée, la rangée garde le focus et se recharge : sa sélection d'alors n'est plus celle de l'utilisateur.
        if (!Jetons.canape || !rangee.activeFocus || !pageAccueil.visible || hote.videoOuverte) return
        rangeeTenue = rangee
        carteTenue = rangee.currentItem && rangee.currentItem.chemin !== undefined ? rangee.currentItem.chemin : ""
    }
    function rangeeARendre() {
        if (!rangees().includes(rangeeTenue)) return premiereRangee()
        // Un film qu'on vient de voir change la rangée : on retrouve sa carte où qu'elle soit passée. Partie, sa voisine.
        const rang = carteTenue !== "" ? rangeeTenue.model.rangDe(carteTenue) : -1
        if (rang >= 0) rangeeTenue.currentIndex = rang
        return rangeeTenue
    }
    function entrer(rangee) {
        if (rangee.currentIndex < 0 || rangee.currentIndex >= rangee.count) rangee.currentIndex = 0
        hote.prendreFocus(rangee)
    }
    function voisine(rangee, pas) {
        const toutes = rangees()
        const cible = toutes[toutes.indexOf(rangee) + pas]
        if (cible) entrer(cible)
        else if (pas < 0) monterDepuisLesRangees()
        else hote.entrerPied()      // sous la dernière rangée : la barre de la musique, s'il y en a une
    }
    // Au-dessus des rangées, de bas en haut : le bandeau de la file, l'annonce du soir, puis la barre d'outils.
    function monterDepuisLesRangees() {
        if (bandeauFile.visible) boutonReprendreFile.forceActiveFocus()
        else monterDepuisLeBandeau()
    }
    function monterDepuisLeBandeau() {
        if (annonceSoir.visible) annonceSoir.forceActiveFocus()
        else boutonCanape.forceActiveFocus()
    }

    // Titre d'une rangée : toujours le même, un filet au-dessus. Aucune rangée ne prend la taille d'un titre d'écran.
    component EnTete: Column {
        property alias text: libelle.text
        width: parent.width
        spacing: 0.7 * Jetons.u
        Rectangle { width: parent.width - hote.marge; height: 1; color: Jetons.trait }
        Titre { id: libelle }
    }
    // Une rangée qui déborde le dit : ses dernières cartes s'effacent dans le fond, comme les bords du rail.
    // Rangée de cartes : mêmes gestes pour toutes, seuls le modèle, le format et l'ouverture changent.
    component Rangee: ListView {
        id: rangee
        property bool paysage: false
        // Rangée qui mêle les rayons : chaque carte garde le format de son rayon au lieu d'être rognée en affiche.
        property bool melee: false
        readonly property real hauteurAffiche: 15 * Jetons.u
        readonly property real largeurAffiche: 10 * Jetons.u
        readonly property real largeurPaysageMelee: 16 * Jetons.u     // comme dans la grille du rayon Vidéos perso
        signal ouverte(string chemin)
        // Pour les lecteurs d'écran : une liste qui porte le nom de son en-tête, au lieu de cartes sans contexte.
        property string nom: ""
        Accessible.role: Accessible.List
        Accessible.name: nom
        visible: count > 0
        width: parent.width
        // En Canapé le titre d'une carte tient sur deux lignes : la rangée en gagne une.
        // En canapé, trois vignettes entières tiennent dans la zone sûre : leur largeur suit donc celle de la rangée.
        readonly property real largeurPaysage: Jetons.canape ? (width - hote.marge - 2 * Jetons.u) / 3 : 19 * Jetons.u
        height: (paysage ? largeurPaysage * 9 / 16 : hauteurAffiche) + (Jetons.canape ? 5.5 : 4.2) * Jetons.u
        orientation: ListView.Horizontal
        spacing: Jetons.u
        // Même recul que la grille d'un rayon (PageRayon.retraitCarte).
        leftMargin: 0.5 * Jetons.u
        delegate: Carte {
            readonly property bool paysageMelee: rangee.melee && rayon === "Vidéos perso"
            paysage: rangee.paysage || paysageMelee
            hauteurCase: rangee.melee ? rangee.hauteurAffiche : 0
            largeur: paysageMelee ? rangee.largeurPaysageMelee : !rangee.paysage ? rangee.largeurAffiche : rangee.largeurPaysage
            // Pas de « y » ici : la liste ramène ses cartes à 0, et seule la première reprenait le décalage au passage en Canapé.
            enFocus: ListView.isCurrentItem && rangee.activeFocus
            onOuvrir: rangee.ouverte(chemin)
            id: carteRangee
            onMenu: hote.ouvrirCartouche(chemin, carteRangee)
        }
        activeFocusOnTab: true
        onActiveFocusChanged: pageAccueil.retenir(rangee)
        onCurrentItemChanged: pageAccueil.retenir(rangee)
        Keys.onReturnPressed: if (currentItem) currentItem.ouvrir()
        Keys.onLeftPressed: event => { if (Jetons.canape && currentIndex <= 0) hote.focusRail(); else event.accepted = false }
        Keys.onUpPressed: event => { if (Jetons.canape) pageAccueil.voisine(rangee, -1); else event.accepted = false }
        Keys.onDownPressed: event => { if (Jetons.canape) pageAccueil.voisine(rangee, 1); else event.accepted = false }
        FonduDroit { liste: rangee }
    }

    Column {
        id: accueil
        x: pageAccueil.debord
        width: parent.width - x
        spacing: 1.2 * Jetons.u

        // L'horloge d'antenne : le seul titre de l'écran. À sa droite, le soir, l'annonce du film du soir.
        Item {
            width: parent.width - hote.marge
            // La marge laisse au contour de focus de l'annonce la place de se dessiner : la page rogne ce qui dépasse.
            readonly property real margeContour: 0.5 * Jetons.u
            // Le soir, tant que les chaînes se composent, la place de l'annonce est gardée : elle arrive avec elles,
            // et la page ne descend pas d'un cran à ce moment-là (sauf jour sans film du soir).
            readonly property bool garderPlace: pageAccueil.antenneEnAttente && !hote.profilEnfant && pageAccueil.minute >= pageAccueil.debutAnnonceMin
            height: Math.max(blocHorloge.height, annonceSoir.visible || garderPlace ? annonceSoir.height + 2 * margeContour : 0)
        Column {
            id: blocHorloge
            anchors.verticalCenter: parent.verticalCenter
            spacing: 0.3 * Jetons.u
            Accessible.role: Accessible.Heading
            Accessible.name: Jetons.phrase(qsTr("Il est %1, %2"), Jetons.heureDite(pageAccueil.minute), pageAccueil.jourDit)
            Row {
                readonly property real taille: (Jetons.canape ? 3 : 3.4) * Jetons.u
                id: horloge
                // Chiffres de largeur fixe : l'heure ne bouge pas d'un pixel quand un 1 remplace un 8.
                Titre { text: Jetons.heureCourte(pageAccueil.minute).split(":")[0]; taille: horloge.taille; graisse: 800; color: Jetons.crete; font.features: ({ "tnum": 1 }); Accessible.ignored: true }
                Titre { text: ":"; taille: horloge.taille; graisse: 800; color: Jetons.crete; opacity: pageAccueil.deuxPointsAllumes ? 1 : 0.3; Accessible.ignored: true }
                Titre { text: Jetons.heureCourte(pageAccueil.minute).split(":")[1]; taille: horloge.taille; graisse: 800; color: Jetons.crete; font.features: ({ "tnum": 1 }); Accessible.ignored: true }
            }
            Texte { text: pageAccueil.jourDit; color: Jetons.texte2; taille: 0.92 * Jetons.u; Accessible.ignored: true }
        }
        // Avant l'heure, Entrée ouvre la fiche du film ; une fois le film commencé, elle prend la chaîne en route.
        Rectangle {
            id: annonceSoir
            readonly property var rdv: pageAccueil.rendezVous
            readonly property real largeurMax: 36 * Jetons.u
            readonly property real ecartHorloge: 3 * Jetons.u
            visible: rdv.titre !== undefined
            anchors { left: blocHorloge.right; leftMargin: ecartHorloge; verticalCenter: parent.verticalCenter }
            width: Math.min(largeurMax, parent.width - blocHorloge.width - ecartHorloge)
            height: textesSoir.height + 1.4 * Jetons.u
            color: Jetons.surface
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: (rdv.surtitre || "") + " : " + (rdv.titre || "") + ". " + (rdv.detail || "")
            Accessible.onPressAction: ouvrir()
            function ouvrir() {
                if (rdv.commence) hote.ouvrirChaine(rdv.numero, -1)
                else hote.ouvrirFicheDe(rdv.chemin, rdv.rayon)
            }
            // Filet à l'encre des Films : le rendez-vous est toujours un film.
            Rectangle { width: 0.3 * Jetons.u; height: parent.height; color: Jetons.rayon("Films").encre }
            Rectangle {
                visible: annonceSoir.activeFocus
                anchors { fill: parent; margins: -0.35 * Jetons.u }
                color: "transparent"
                border.width: 0.2 * Jetons.u
                border.color: Jetons.crete
            }
            Column {
                id: textesSoir
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 1.3 * Jetons.u; rightMargin: Jetons.u }
                spacing: 0.25 * Jetons.u
                Titre { Accessible.ignored: true; width: parent.width; elide: Text.ElideRight; text: (annonceSoir.rdv.surtitre || "").toUpperCase(); taille: 0.72 * Jetons.u; graisse: 600; color: Jetons.texte2 }
                Titre { Accessible.ignored: true; width: parent.width; elide: Text.ElideRight; text: annonceSoir.rdv.titre || ""; taille: 1.4 * Jetons.u; color: Jetons.crete }
                Texte { Accessible.ignored: true; width: parent.width; text: annonceSoir.rdv.detail || "" }
            }
            TapHandler { onTapped: annonceSoir.ouvrir() }
            HoverHandler { cursorShape: Qt.PointingHandCursor }
            Keys.onReturnPressed: ouvrir()
            Keys.onEnterPressed: ouvrir()
            Keys.onLeftPressed: event => { if (Jetons.canape) hote.focusRail(); else event.accepted = false }
            Keys.onUpPressed: event => { if (Jetons.canape) boutonCanape.forceActiveFocus(); else event.accepted = false }
            Keys.onDownPressed: event => {
                if (!Jetons.canape) { event.accepted = false; return }
                if (bandeauFile.visible) boutonReprendreFile.forceActiveFocus()
                else hote.focusSousBandeau()
            }
        }
        }

        // La file laissée à la dernière fermeture : on la reprend d'un geste, ou on l'oublie.
        Row {
            id: bandeauFile
            visible: hote.fileDHier.length > 0
            spacing: Jetons.u
            topPadding: 0.4 * Jetons.u
            Texte {
                anchors.verticalCenter: boutonReprendreFile.verticalCenter
                text: hote.soireeDHier ? qsTr("Votre file de la dernière séance : %n titre(s), en mode Soirée", "", hote.fileDHier.length)
                                       : qsTr("Votre file de la dernière séance : %n titre(s)", "", hote.fileDHier.length)
            }
            Bouton {
                id: boutonReprendreFile
                principal: true; texte: qsTr("Reprendre la file")
                onClique: hote.reprendreFileDHier()
                Keys.onRightPressed: boutonOublierFile.forceActiveFocus()
                Keys.onLeftPressed: event => { if (Jetons.canape) hote.focusRail(); else event.accepted = false }
                Keys.onUpPressed: event => { if (Jetons.canape) pageAccueil.monterDepuisLeBandeau(); else event.accepted = false }
                Keys.onDownPressed: hote.focusSousBandeau()
            }
            Bouton {
                id: boutonOublierFile
                texte: qsTr("L'oublier")
                // Le bandeau disparaît avec la file : le focus retombe sur la rangée du dessous.
                onClique: { hote.oublierFileDHier(); hote.focusSousBandeau() }
                Keys.onLeftPressed: boutonReprendreFile.forceActiveFocus()
                Keys.onUpPressed: event => { if (Jetons.canape) pageAccueil.monterDepuisLeBandeau(); else event.accepted = false }
                Keys.onDownPressed: hote.focusSousBandeau()
            }
        }

        // Ce que chaque chaîne diffuse à cet instant. Entrée ou clic : on prend le programme en cours de route.
        EnTete { visible: listeAntenne.visible; text: qsTr("En ce moment") }
        ListView {
            id: listeAntenne
            // Les chaînes sont fermées à un profil enfant (rail, télécommande du téléphone) : l'accueil ne les rouvre pas.
            visible: count > 0 && !hote.profilEnfant
            width: parent.width
            height: 9 * Jetons.u + 1.4 * Jetons.u
            orientation: ListView.Horizontal
            spacing: Jetons.u
            // La place du contour de focus au-dessus des tuiles. Par une marge de la liste et non par le « y » de chaque
            // tuile : relues à la minute, les tuiles recréées perdaient ce décalage et ne s'alignaient plus sur la première.
            topMargin: 0.6 * Jetons.u
            leftMargin: 0.5 * Jetons.u
            model: pageAccueil.enCeMoment
            delegate: TuileAntenne {
                required property var modelData
                required property int index
                programme: modelData
                minute: pageAccueil.minute
                enFocus: ListView.isCurrentItem && listeAntenne.activeFocus
                onOuvrir: { if (programme.vide) return; if (programme.guide) hote.ouvrirGuide(); else hote.ouvrirChaine(programme.numero, -1) }
                // Le Guide n'a ni début ni cours de route : pas de menu.
                id: tuileAntenne
                onMenu: if (!programme.guide && !programme.vide) hote.ouvrirCartoucheAntenne(programme, tuileAntenne)
            }
            activeFocusOnTab: true
            onActiveFocusChanged: pageAccueil.retenir(listeAntenne)
            Keys.onReturnPressed: if (currentItem) currentItem.ouvrir()
            Keys.onMenuPressed: if (currentItem) currentItem.menu()
            Keys.onLeftPressed: event => { if (Jetons.canape && currentIndex <= 0) hote.focusRail(); else event.accepted = false }
            Keys.onUpPressed: event => { if (Jetons.canape) pageAccueil.voisine(listeAntenne, -1); else event.accepted = false }
            Keys.onDownPressed: event => { if (Jetons.canape) pageAccueil.voisine(listeAntenne, 1); else event.accepted = false }
            FonduDroit { liste: listeAntenne }
        }

        EnTete { visible: listeReprendre.count > 0; text: qsTr("Reprendre") }
        Rangee { id: listeReprendre; nom: qsTr("Reprendre"); paysage: true; model: modeleReprendre; onOuverte: chemin => hote.lire([chemin], 0) }

        EnTete { visible: listeRecents.count > 0; text: qsTr("Ajoutés récemment") }
        Rangee { id: listeRecents; nom: qsTr("Ajoutés récemment"); melee: true; model: modeleRecents; onOuverte: chemin => hote.ouvrirRecent(chemin) }

        EnTete { visible: listeFilms.count > 0; text: Jetons.nomDuRayon("Films") }
        Rangee { id: listeFilms; nom: Jetons.nomDuRayon("Films"); model: modeleFilms; onOuverte: chemin => hote.ouvrirRecent(chemin) }

        EnTete { visible: listeSeries.count > 0; text: Jetons.nomDuRayon("Séries") }
        Rangee { id: listeSeries; nom: Jetons.nomDuRayon("Séries"); model: modeleSeries; onOuverte: chemin => hote.ouvrirRecent(chemin) }

        EnTete { visible: listePerso.count > 0; text: Jetons.nomDuRayon("Vidéos perso") }
        Rangee { id: listePerso; nom: Jetons.nomDuRayon("Vidéos perso"); paysage: true; model: modelePerso; onOuverte: chemin => hote.ouvrirRecent(chemin) }

        // Bibliothèque vide : la mire de service dit quoi faire.
        MireService {
            id: mireAccueil
            Keys.onPressed: event => hote.toucheSpatiale(event, mireAccueil, hote.focusRail)
            visible: listeRecents.count === 0
            width: parent.width - hote.marge
            height: zoneContenu.height - 18 * Jetons.u
            titre: "Mire"
            phrase: hote.profilEnfant ? qsTr("Il n'y a encore rien à regarder ici.") : qsTr("Votre bibliothèque est vide. Montrez à Mire un dossier de films, sur votre disque ou votre NAS ; les autres rayons s'ajoutent de la même façon, chacun depuis sa page.")
            // Ajouter des dossiers n'est pas l'affaire d'un profil enfant. Le dossier se choisit d'ici : passer par le rayon était un détour.
            Bouton { visible: !hote.profilEnfant; texte: qsTr("Ajouter un dossier de films"); principal: true; onClique: hote.choisirDossier("Films", "") }
            Bouton { visible: !hote.profilEnfant; texte: qsTr("Réglages de départ"); onClique: hote.departOuvert = true }
        }
    }
}
