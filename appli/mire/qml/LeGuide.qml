// Le Guide, chaîne 0, en plein écran. En haut : le numéro et le nom, l'heure, puis le bloc « À l'antenne » qui
// présente une chaîne à la fois et passe à la suivante toutes les dix secondes. En bas : la grille de la soirée,
// une rangée par chaîne, qui monte lentement et reprend au début (par pages si le mouvement est réduit).
// Tout vient de chaines.leGuide() : les mêmes horaires que la page Chaînes, rien n'est recalculé ici.
// Fond sonore : la station « Détente » (bibliotheque.fondDuGuide), jouée par un mpv à part (lecteur.jouerFond).
// La fenêtre principale décide de ce que font les gestes : regarder, zapper, quitter.
import QtQuick
import Mire

Rectangle {
    id: guide

    signal regarder(int numero)     // OK : la chaîne présentée, prise en cours de route
    signal zapper(int pas)          // Chaîne + (1) ou Chaîne − (-1)
    signal quitter()                // Retour

    readonly property int periodePresentationMs: 10000     // chaque chaîne reste présentée dix secondes
    readonly property int rafraichirMs: 30000              // l'heure avance : rangées et présentations se relisent
    readonly property int periodePasMs: 4000                  // la grille monte d'une rangée toutes les quatre secondes
    readonly property int dureePasMs: 600                      // durée du glissement d'une rangée
    readonly property int pauseAuxBoutsMs: 3000            // la grille marque un temps en haut et en bas avant de repartir
    readonly property int periodePageMs: 10000             // mouvement réduit : une page de rangées toutes les dix secondes
    readonly property real hauteurRangee: (Jetons.canape ? 3.4 : 3) * Jetons.u
    readonly property real colonne: (Jetons.canape ? 14.5 : 17) * Jetons.u
    readonly property real marge: 2.2 * Jetons.u

    color: Jetons.fond
    property var donnees: ({ maintenant: 0, debut: 0, duree: 150, rangees: [], presentees: [] })
    property real minute: chaines.minute()
    property int rang: 0             // la chaîne présentée, dans « presentees »
    property int page: 0             // mouvement réduit : la page de rangées affichée
    property var morceaux: []           // le fond sonore : [{ chemin, titre, artiste }], vide si le Guide est muet
    readonly property var presentees: donnees.presentees || []
    readonly property var presentee: presentees.length > 0 ? presentees[Math.min(rang, presentees.length - 1)] : null
    readonly property var morceau: lecteur.fondRang >= 0 && lecteur.fondRang < morceaux.length ? morceaux[lecteur.fondRang] : null
    readonly property string affiche: presentee && presentee.chemin ? bibliotheque.fiche(presentee.chemin).vignette || "" : ""

    function part(m) { return Math.max(0, Math.min(1, (m - donnees.debut) / Math.max(1, donnees.duree))) }

    // Relue toutes les trente secondes et quand la grille change : on garde la chaîne présentée,
    // sinon l'écran sauterait à la première chaîne au milieu de sa lecture.
    function relire() {
        const numero = presentee ? presentee.numero : -1
        minute = chaines.minute()
        donnees = chaines.leGuide()
        const retrouve = presentees.findIndex(p => p.numero === numero)
        rang = retrouve >= 0 ? retrouve : 0
    }
    function presenter(pas) {
        if (presentees.length === 0) return
        rang = (rang + pas + presentees.length) % presentees.length
        minuteurPresentation.restart()
    }
    function ouvrirPresentee() { if (presentee) guide.regarder(presentee.numero) }

    onVisibleChanged: {
        if (!visible) { lecteur.taireFond(); return }
        rang = 0
        relire()
        liste.contentY = 0
        page = 0
        morceaux = bibliotheque.fondDuGuide()
        lecteur.jouerFond(morceaux.map(m => m.chemin))
        forceActiveFocus()
    }
    Connections { target: chaines; function onChange() { if (guide.visible) guide.relire() } }
    Timer { interval: 1000; repeat: true; running: guide.visible; onTriggered: guide.minute = chaines.minute() }
    Timer { interval: guide.rafraichirMs; repeat: true; running: guide.visible; onTriggered: guide.relire() }
    Timer { id: minuteurPresentation; interval: guide.periodePresentationMs; repeat: true; running: guide.visible; onTriggered: guide.presenter(1) }

    // Les gestes de la télécommande et du clavier. Gauche et droite font passer la présentation à la main.
    Keys.onPressed: event => {
        switch (event.key) {
        case Qt.Key_Escape: case Qt.Key_Back: case Qt.Key_Backspace: guide.quitter(); break
        case Qt.Key_Return: case Qt.Key_Enter: case Qt.Key_Select: guide.ouvrirPresentee(); break
        case Qt.Key_Up: case Qt.Key_PageUp: guide.zapper(1); break
        case Qt.Key_Down: case Qt.Key_PageDown: guide.zapper(-1); break
        case Qt.Key_Left: guide.presenter(-1); break
        case Qt.Key_Right: guide.presenter(1); break
        default: return
        }
        event.accepted = true
    }
    Accessible.role: Accessible.Pane
    Accessible.name: !presentee ? qsTr("Chaîne 0, le Guide. Aucune chaîne à l'antenne.")
        : Jetons.phrase(qsTr("Chaîne 0, le Guide. À l'antenne sur la %1, %2 : %3, fin à %4. Entrée pour regarder."),
                        presentee.numero, presentee.nom, presentee.titre, Jetons.heureDite(presentee.fin))
    // L'écran couvre la page : un clic ne doit pas atteindre ce qui est dessous.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }

    // Les sept encres de la mire, en filet sur toute la largeur.
    Row {
        id: filet
        anchors { left: parent.left; right: parent.right; top: parent.top }
        Repeater {
            model: Jetons.rayons
            Rectangle { required property var modelData; width: filet.width / Jetons.rayons.length; height: 0.35 * Jetons.u; color: modelData.encre }
        }
    }

    // --- En-tête : numéro, nom, heure ---
    Item {
        id: entete
        anchors { left: parent.left; right: parent.right; top: filet.bottom; margins: guide.marge }
        height: Math.max(nomGuide.height, horloge.height + jour.height)
        // À la souris seulement : la télécommande a sa touche Retour.
        BoutonPicto {
            id: retourGuide
            visible: !Jetons.canape
            anchors.verticalCenter: nomGuide.verticalCenter
            picto: "retour"; texte: qsTr("Retour"); calage: "gauche"; bulleDessous: true
            onClique: guide.quitter()
        }
        Rectangle {
            id: pastille
            x: retourGuide.visible ? retourGuide.width + 1.1 * Jetons.u : 0
            anchors.verticalCenter: nomGuide.verticalCenter
            width: 3 * Jetons.u; height: width; color: Jetons.crete
            Titre { anchors.centerIn: parent; text: "0"; color: Jetons.fond; taille: 1.8 * Jetons.u; graisse: 800 }
        }
        Titre { id: nomGuide; anchors { left: pastille.right; leftMargin: Jetons.u; verticalCenter: parent.verticalCenter } text: qsTr("Le Guide"); taille: 2 * Jetons.u; color: Jetons.crete }
        Titre { id: horloge; anchors { right: parent.right; top: parent.top } taille: 2.6 * Jetons.u; graisse: 800; color: Jetons.crete
            font.features: ({ "tnum": 1 }); text: Jetons.heureCourte(guide.minute) }
        Texte { id: jour; anchors { right: parent.right; top: horloge.bottom } color: Jetons.texte2; text: { guide.minute; langues.code; return chaines.jourDit() } }
    }

    // --- À l'antenne : une chaîne à la fois ---
    Rectangle {
        id: blocAntenne
        anchors { left: parent.left; right: parent.right; top: entete.bottom; leftMargin: guide.marge; rightMargin: guide.marge; topMargin: 1.2 * Jetons.u }
        height: Math.max(affiche.height, textesAntenne.height) + 2 * Jetons.u
        color: Jetons.surface
        border.width: 1
        border.color: Jetons.trait
        // Filet à l'encre de la chaîne présentée : il dit de quelle chaîne il s'agit sans un mot.
        Rectangle { width: 0.3 * Jetons.u; height: parent.height; color: guide.presentee ? Jetons.rayon(guide.presentee.encre).encre : Jetons.trait }
        // Cadre couché et fixe : le texte ne bouge pas d'une chaîne à l'autre. Une affiche dressée y est cadrée sur son
        // tiers haut, comme sur les tuiles « En ce moment ».
        Rectangle {
            id: affiche
            x: 1.2 * Jetons.u; anchors.verticalCenter: parent.verticalCenter
            width: 13.6 * Jetons.u; height: width * 9 / 16
            color: Jetons.surface2
            clip: true
            Row {
                anchors.fill: parent; opacity: 0.35
                visible: vignette.status !== Image.Ready
                Repeater { model: Jetons.rayons; Rectangle { required property var modelData; width: affiche.width / Jetons.rayons.length; height: affiche.height; color: modelData.encre } }
            }
            ImageCadree { id: vignette; source: guide.affiche; sourceSize.width: 640 }
        }
        Column {
            id: textesAntenne
            anchors { left: affiche.right; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 1.6 * Jetons.u; rightMargin: 1.6 * Jetons.u }
            spacing: 0.5 * Jetons.u
            Item {
                width: parent.width; height: surtitre.height
                Titre { id: surtitre; anchors { left: parent.left; right: parent.right } taille: 0.8 * Jetons.u; graisse: 600; color: Jetons.texte2
                    font.capitalization: Font.AllUppercase
                    text: guide.presentee ? Jetons.phrase(qsTr("À l'antenne · chaîne %1 · %2"), guide.presentee.numero, guide.presentee.nom) : qsTr("À l'antenne") }
            }
            Titre { width: parent.width; taille: 2.1 * Jetons.u; color: Jetons.crete
                text: guide.presentee ? guide.presentee.titre : qsTr("Aucune chaîne à l'antenne en ce moment") }
            Texte {
                width: parent.width
                visible: guide.presentee !== null
                text: !guide.presentee ? "" : guide.presentee.rayon === "attente" ? guide.presentee.precision
                    : Jetons.phrase(qsTr("%1 · commencé à %2 · fin à %3"), guide.presentee.precision, Jetons.heureDite(guide.presentee.debut), Jetons.heureDite(guide.presentee.fin))
            }
            Item {
                width: parent.width; height: Math.max(reste.height, compteur.height)
                visible: guide.presentee !== null
                Rectangle {
                    id: jauge
                    anchors { left: parent.left; verticalCenter: reste.verticalCenter }
                    width: parent.width * 0.55; height: 0.28 * Jetons.u; color: Jetons.surface2
                    // L'avancement suit l'horloge du Guide, pas seulement la relecture des données.
                    Rectangle { height: parent.height; color: Jetons.crete
                        width: !guide.presentee ? 0 : parent.width * Math.max(0, Math.min(1, (guide.minute - guide.presentee.debut) / Math.max(1, guide.presentee.fin - guide.presentee.debut))) }
                }
                Texte { id: reste; anchors { left: jauge.right; leftMargin: Jetons.u } color: Jetons.texte2; taille: 0.85 * Jetons.u
                    text: guide.presentee ? Jetons.resteDit(Math.max(1, guide.presentee.fin - guide.minute) * 60) : "" }
                // Où l'on en est dans les chaînes présentées. En Canapé, les chevrons du texte disent le geste (gauche, droite) ;
                // au Bureau, ce sont deux boutons.
                BoutonPicto {
                    id: chaineSuivante
                    visible: !Jetons.canape && guide.presentees.length > 1
                    anchors { right: parent.right; verticalCenter: reste.verticalCenter }
                    picto: "avancer"; texte: qsTr("Chaîne présentée suivante"); calage: "droite"
                    onClique: guide.presenter(1)
                }
                BoutonPicto {
                    visible: chaineSuivante.visible
                    anchors { right: compteur.left; rightMargin: 0.8 * Jetons.u; verticalCenter: reste.verticalCenter }
                    picto: "retour"; texte: qsTr("Chaîne présentée précédente"); calage: "droite"
                    onClique: guide.presenter(-1)
                }
                Titre {
                    id: compteur
                    anchors { right: chaineSuivante.visible ? chaineSuivante.left : parent.right; rightMargin: chaineSuivante.visible ? 0.8 * Jetons.u : 0; verticalCenter: reste.verticalCenter }
                    taille: 1.1 * Jetons.u; graisse: 600; color: Jetons.crete; font.features: ({ "tnum": 1 })
                    readonly property string rang: String(guide.rang + 1).padStart(2, "0") + " / " + String(guide.presentees.length).padStart(2, "0")
                    text: chaineSuivante.visible ? rang : "‹  " + rang + "  ›"
                }
            }
        }
        HoverHandler { cursorShape: guide.presentee ? Qt.PointingHandCursor : Qt.ArrowCursor }
        TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: guide.ouvrirPresentee() }      // saisie : voir Bouton.qml
    }

    // --- La grille de la soirée ---
    Rectangle {
        id: grille
        anchors { left: parent.left; right: parent.right; top: blocAntenne.bottom; bottom: pied.top; leftMargin: guide.marge; rightMargin: guide.marge; topMargin: 1.2 * Jetons.u; bottomMargin: 0.6 * Jetons.u }
        color: "transparent"
        border.width: 1
        border.color: Jetons.trait
        clip: true
        readonly property real largeurPiste: width - guide.colonne - 2

        // Échelle du temps, au-dessus des rangées qui défilent.
        Rectangle {
            id: heures
            z: 2
            x: 1; y: 1
            width: parent.width - 2
            height: 2.2 * Jetons.u
            color: Jetons.fond
            Repeater {
                model: Math.floor(guide.donnees.duree / 30)
                Texte { required property int index
                    // Sous le cartouche de l'heure, la graduation n'en laissait voir que deux chiffres.
                    visible: x + width < cartoucheHeure.x || x > cartoucheHeure.x + cartoucheHeure.width
                    x: guide.colonne + index * 30 / Math.max(1, guide.donnees.duree) * grille.largeurPiste + 0.4 * Jetons.u
                    anchors.verticalCenter: parent.verticalCenter
                    color: Jetons.texte2; taille: 0.85 * Jetons.u; font.features: ({ "tnum": 1 })
                    text: Jetons.heureCourte(guide.donnees.debut + index * 30) }
            }
            // Cartouche de l'heure : le blanc de crête, réservé au présent.
            Rectangle {
                id: cartoucheHeure
                x: guide.colonne + guide.part(guide.minute) * grille.largeurPiste - width / 2
                anchors.verticalCenter: parent.verticalCenter
                width: heureCartouche.implicitWidth + 0.8 * Jetons.u; height: parent.height - 0.6 * Jetons.u
                color: Jetons.crete
                Texte { id: heureCartouche; anchors.centerIn: parent; color: Jetons.fond; graisse: 700; taille: 0.8 * Jetons.u; font.features: ({ "tnum": 1 }); text: Jetons.heureCourte(guide.minute) }
            }
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
        }

        ListView {
            id: liste
            anchors { left: parent.left; right: parent.right; top: heures.bottom; margins: 1; topMargin: 0 }
            // Quand tout ne tient pas, la hauteur est un nombre entier de rangées : la grille avance rangée par
            // rangée et n'en montre jamais une coupée sous la règle des heures (audit designer 0.61, I7).
            readonly property real place: grille.height - heures.height - 2
            readonly property bool defile: count * guide.hauteurRangee > place
            height: defile ? Math.floor(place / guide.hauteurRangee) * guide.hauteurRangee : place
            clip: true
            interactive: false
            model: guide.donnees.rangees
            readonly property real course: Math.max(0, contentHeight - height)
            Behavior on contentY { enabled: liste.glisse; NumberAnimation { duration: guide.dureePasMs; easing.type: Easing.InOutQuad } }
            property bool glisse: false
            delegate: Item {
                id: rangee
                required property var modelData
                width: liste.width
                // Quand toutes les chaînes tiennent, les rangées se partagent la zone au lieu de laisser un grand vide
                // sous la grille (audit designer 0.61, I7) ; au plus deux fois leur hauteur, pour rester des rangées.
                height: liste.count * guide.hauteurRangee <= liste.height
                        ? Math.min(2 * guide.hauteurRangee, liste.height / Math.max(1, liste.count)) : guide.hauteurRangee
                Item {
                    width: guide.colonne; height: parent.height
                    Texte { id: numero; x: 0.9 * Jetons.u; width: 1.8 * Jetons.u; anchors.verticalCenter: parent.verticalCenter
                        horizontalAlignment: Text.AlignRight; color: Jetons.texte2; font.features: ({ "tnum": 1 }); text: rangee.modelData.numero }
                    Rectangle { id: encre; anchors { left: numero.right; leftMargin: 0.6 * Jetons.u; verticalCenter: parent.verticalCenter }
                        width: 0.7 * Jetons.u; height: width; color: Jetons.rayon(rangee.modelData.encre).encre }
                    Texte { anchors { left: encre.right; right: parent.right; leftMargin: 0.7 * Jetons.u; rightMargin: 0.5 * Jetons.u; verticalCenter: parent.verticalCenter }
                        graisse: 600; color: Jetons.crete; text: rangee.modelData.nom
                        wrapMode: Text.Wrap; maximumLineCount: 2; lineHeight: 0.95 }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: guide.regarder(rangee.modelData.numero) }      // saisie : voir Bouton.qml
                }
                Item {
                    x: guide.colonne
                    width: grille.largeurPiste
                    height: parent.height
                    clip: true
                    Repeater {
                        model: rangee.modelData.programmes
                        Rectangle {
                            id: bloc
                            required property var modelData
                            readonly property real gauche: guide.part(modelData.debut)
                            readonly property real droite: guide.part(modelData.fin)
                            visible: droite > gauche
                            x: gauche * parent.width
                            y: 0.25 * Jetons.u
                            width: Math.max(0, (droite - gauche) * parent.width - 3)
                            height: parent.height - 0.5 * Jetons.u
                            clip: true
                            opacity: modelData.passe ? 0.5 : 1
                            // L'émission en cours de chaque rangée : fond plus clair, filet et titre en gras.
                            color: modelData.enCours ? Jetons.surface2 : Jetons.surface
                            border.width: 1
                            border.color: modelData.enCours ? Jetons.texte2 : Jetons.trait
                            Texte { anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 0.6 * Jetons.u; rightMargin: 0.4 * Jetons.u }
                                visible: bloc.width > 2.4 * Jetons.u
                                taille: (Jetons.canape ? 0.95 : 0.87) * Jetons.u; graisse: bloc.modelData.enCours ? 700 : 400
                                color: bloc.modelData.enCours ? Jetons.crete : Jetons.texte
                                text: bloc.modelData.titre + (bloc.modelData.detail ? "\n" + bloc.modelData.detail : "")
                                wrapMode: Text.Wrap; maximumLineCount: bloc.width > 5 * Jetons.u ? 2 : 1; lineHeight: 0.92 }
                        }
                    }
                }
            }

            // La grille monte d'une rangée à la fois, marque un temps en bas, puis reprend au début.
            Timer {
                id: defilement
                interval: guide.periodePasMs; repeat: true
                running: guide.visible && !application.mouvementReduit && liste.course > 0
                property int attente: 0       // pas restants à attendre au bout, avant de repartir
                onRunningChanged: if (!running) { liste.glisse = false; liste.contentY = 0 }
                onTriggered: {
                    if (attente > 0) { attente--; return }
                    if (liste.contentY >= liste.course - 1) {
                        liste.glisse = false; liste.contentY = 0
                        attente = Math.ceil(guide.pauseAuxBoutsMs / guide.periodePasMs)
                        return
                    }
                    liste.glisse = true
                    liste.contentY = Math.min(liste.course, liste.contentY + guide.hauteurRangee)
                    if (liste.contentY >= liste.course - 1) attente = Math.ceil(guide.pauseAuxBoutsMs / guide.periodePasMs)
                }
            }
        }
        // Mouvement réduit : la grille change par pages entières, sans glisser.
        Timer {
            interval: guide.periodePageMs; repeat: true
            running: guide.visible && application.mouvementReduit && liste.course > 0
            onTriggered: {
                const parPage = Math.max(1, Math.floor(liste.height / guide.hauteurRangee))
                const pages = Math.ceil(liste.count / parPage)
                guide.page = (guide.page + 1) % Math.max(1, pages)
                liste.contentY = Math.min(liste.course, guide.page * parPage * guide.hauteurRangee)
            }
        }
        // Le trait de l'heure passe derrière les blocs : il ne barre plus les titres des émissions en cours.
        Rectangle {
            z: -1
            x: guide.colonne + guide.part(guide.minute) * grille.largeurPiste
            y: heures.y + heures.height / 2
            width: 2
            height: parent.height - y
            color: Jetons.crete
        }
        // Rien à l'antenne dans la fenêtre : la grille le dit plutôt que de rester vide.
        Texte { anchors.centerIn: parent; visible: liste.count === 0; color: Jetons.texte2; text: qsTr("Aucune chaîne n'émet ce soir.") }
    }
    // --- Pied : le morceau qu'on entend, et les commandes ---
    Item {
        id: pied
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: guide.marge; rightMargin: guide.marge; bottomMargin: 1.2 * Jetons.u }
        height: commandes.height
        Texte {
            anchors { left: parent.left; right: commandes.left; rightMargin: 2 * Jetons.u }
            visible: guide.morceau !== null
            color: Jetons.texte2; taille: 0.9 * Jetons.u
            text: guide.morceau ? [Jetons.nomDuRayon("Musique"), guide.morceau.titre, guide.morceau.artiste].filter(Boolean).join(" · ") : ""
        }
        Texte { id: commandes; anchors.right: parent.right; color: Jetons.texte2; taille: 0.9 * Jetons.u
            // La consigne parle de la télécommande en Canapé, de la souris au bureau.
            text: Jetons.canape ? qsTr("OK : regarder · Chaîne + / − : zapper · Retour : quitter")
                                : qsTr("Cliquez une chaîne pour la regarder · Échap : quitter") }
    }
}
