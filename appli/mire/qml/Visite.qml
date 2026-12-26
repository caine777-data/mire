// Visite guidée : sept endroits de la vraie appli, encadrés l'un après l'autre, et ce qu'on y fait.
// Proposée à la fin de la mire de réglage (MireReglage.qml), puis à la demande depuis Réglages, « À propos ».
// Elle ne règle rien et ne touche à rien : l'interface dessous est en sommeil (voir Principal.qml) tant qu'elle est ouverte.
// Au premier lancement la bibliothèque est souvent vide : un endroit qui n'existe pas encore n'est pas encadré, et le
// panneau suffit. Il se remplit pendant qu'on lit : la place des endroits est donc relue sans cesse, jamais notée une fois.
import QtQuick

Item {
    id: visite
    required property var hote
    required property var conduite      // ControleurVisite.qml : la page de chaque étape, et la place de ce qu'on encadre
    property bool ouverte: false
    property int etape: 0
    signal fermer()

    readonly property int relectureMs: 300
    readonly property bool canape: Jetons.canape
    // Une étape : son « lieu » (voir Principal.lieuDeVisite), le nom de sa case, puis ce que dit le panneau, dans cet ordre :
    // intro, exemples de fichiers [nom, sens], lignes [touches ou nom, explication], notes.
    readonly property var etapes: [
        { lieu: "rayons", nom: qsTr("Rayons"), titre: qsTr("Un rayon, une couleur"),
          intro: [qsTr("Films, Séries, Vidéos perso et Musique se remplissent à partir de vos dossiers. Un épisode rangé avec les films rejoint les séries tout seul."),
                  qsTr("« + Catégorie » ajoute un rayon à vous : concerts, sport, dessins animés des enfants.")] },
        { lieu: "dossier", nom: qsTr("Fichiers"), titre: qsTr("Des noms que Mire comprend"),
          exemples: [["Abyss (1989).mkv", qsTr("Un film : son titre et son année")],
                     [qsTr("Yellowstone / Saison 2 / Yellowstone S02E05.mkv"), qsTr("Un épisode : la série, la saison, le numéro")]],
          notes: [qsTr("Rien à renommer d'avance : ajoutez vos dossiers comme ils sont, et reprenez seulement ce qui n'a pas trouvé son affiche. Un fichier ajouté plus tard dans le dossier arrive tout seul.")] },
        { lieu: "onglets", nom: qsTr("Onglets"), titre: qsTr("Les onglets d'un rayon"),
          intro: [qsTr("Mire sépare les films, l'animation et les documentaires d'après leur fiche en ligne. Un onglet n'apparaît que s'il a des titres."),
                  canape ? qsTr("« À ranger », à droite, garde ce que Mire n'a pas reconnu, dossier par dossier. OK suffit pour ranger tout un dossier.")
                         : qsTr("« À ranger », à droite, garde ce que Mire n'a pas reconnu, dossier par dossier. Un clic suffit pour ranger tout un dossier.")] },
        { lieu: "carte", nom: qsTr("Corriger"), titre: qsTr("Un titre mal reconnu"),
          intro: [canape ? qsTr("Touche Menu (ou M) sur l'affiche, puis « Corriger ». Vous choisissez la bonne fiche ou le bon onglet, ou vous rattachez le fichier à une série.")
                         : qsTr("Clic droit sur l'affiche, puis « Corriger ». Vous choisissez la bonne fiche ou le bon onglet, ou vous rattachez le fichier à une série."),
                  qsTr("Mire garde votre choix, même si elle relit le dossier.")] },
        { lieu: "", nom: qsTr("Lecture"), titre: qsTr("Pendant la lecture"),
          lignes: canape ? [["OK", qsTr("Pause, reprise")], ["←  →", qsTr("Reculer, avancer")], ["↑  ↓", qsTr("Afficher la barre : langue, sous-titres, image et son")], [qsTr("Retour"), qsTr("Revenir en arrière, puis arrêter")]]
                         : [[qsTr("Espace"), qsTr("Pause, reprise")], ["←  →", qsTr("Reculer, avancer")], [Jetons.toucheNative(qsTr("Ctrl + ↑  ↓")), qsTr("Volume, ou la molette sur l'image")], [Qt.platform.os === "osx" ? "ctrl ⌘ F" : "F11", qsTr("Plein écran")], [qsTr("Échap"), qsTr("Quitter le plein écran, puis arrêter")]],
          notes: canape ? [qsTr("Un film arrêté en route reprend où vous l'avez laissé."), qsTr("Sur un clavier, F1 montre tous les raccourcis.")]
                        : [qsTr("Bougez la souris pour afficher la barre : langue, sous-titres, réglages de l'image et du son. Un film arrêté en route reprend où vous l'avez laissé."), qsTr("F1 montre tous les raccourcis, à tout moment.")] },
        // En Canapé, les radios sont à droite du titre de la page : collé à gauche, le panneau les laisse voir.
        { lieu: "chaines", nom: qsTr("Chaînes"), titre: qsTr("Vos titres à l'antenne"), aGauche: canape,
          // Plus court en Canapé : le panneau doit tenir au-dessus de la grille, qu'il cacherait sinon.
          intro: [canape ? qsTr("Chaque chaîne enchaîne vos films, vos épisodes ou vos albums. Les radios en direct sont en haut de la même page.")
                         : qsTr("Chaque chaîne enchaîne vos films, vos épisodes ou vos albums, comme à la télévision.")],
          lignes: [["↑  ↓", qsTr("Changer de chaîne")], ["0", qsTr("Ouvrir le Guide, qui montre toute la soirée")]],
          notes: canape ? [] : [qsTr("Les radios en direct sont sur la même page.")] },
        { lieu: "distance", nom: qsTr("Au salon"), titre: qsTr("Au salon"),
          lignes: [canape ? [qsTr("Bureau"), qsTr("Ce bouton revient à l'affichage d'un ordinateur, à la souris.")] : [qsTr("Canapé"), qsTr("Ce bouton agrandit tout, pour regarder de loin avec une télécommande ou un clavier.")],
                   [qsTr("Téléphone"), qsTr("Il sert de télécommande, sans rien installer : Réglages, « Télécommande ».")],
                   [qsTr("Famille"), qsTr("À chacun son profil, ses reprises et ses « vus » : Réglages, « Famille ».")]],
          notes: [qsTr("Cette visite se rejoue depuis Réglages, « À propos ».")] }]
    readonly property var courante: etapes[etape]
    readonly property bool derniere: etape === etapes.length - 1

    // --- L'endroit encadré, dans nos coordonnées ; vide : rien à montrer, tout l'écran s'assombrit. ---
    property rect cadre: Qt.rect(0, 0, 0, 0)
    readonly property bool encadre: cadre.width > 0
    readonly property real zone: height - cases.height        // ce que les cases du bas laissent libre
    function relire() {
        const lieu = conduite.placeDe(courante.lieu)
        const marge = 0.4 * Jetons.u
        const x = lieu ? Math.max(0, lieu.x - marge) : 0, y = lieu ? Math.max(0, lieu.y - marge) : 0
        const bas = lieu ? Math.min(zone, lieu.y + lieu.height + marge) : 0
        // Entièrement sous les cases (petite fenêtre) : comme s'il n'était pas là.
        cadre = lieu && bas - y > Jetons.u ? Qt.rect(x, y, Math.min(width, lieu.x + lieu.width + marge) - x, bas - y) : Qt.rect(0, 0, 0, 0)
    }
    Timer { interval: visite.relectureMs; running: visite.ouverte; repeat: true; onTriggered: visite.relire() }

    function aller(rang) {
        etape = Math.max(0, Math.min(etapes.length - 1, rang))
        conduite.preparer(courante.lieu)
        relire()
        Qt.callLater(prendreFocus)
    }
    // Comme dans la mire de réglage, le focus va au bouton qui fait avancer : OK, OK, OK suffit à tout voir.
    function prendreFocus() { if (ouverte) suite.forceActiveFocus() }
    function deplacer(pas) {
        const boutons = [precedent, suite, quitter].filter(b => b.visible)
        const rang = boutons.indexOf(hote.activeFocusItem)
        if (rang < 0) prendreFocus()
        else boutons[Math.max(0, Math.min(boutons.length - 1, rang + pas))].forceActiveFocus()
    }
    onOuverteChanged: if (ouverte) aller(0)
    Connections {
        target: Jetons
        enabled: visite.ouverte
        function onCanapeChanged() { Qt.callLater(visite.prendreFocus) }
    }

    visible: ouverte
    Accessible.role: Accessible.Dialog
    Accessible.name: Jetons.phrase(qsTr("Visite de Mire, %1 sur %2 : %3"), etape + 1, etapes.length, courante.titre)
    // Avale clics, survol et molette : ce qui est dessous est montré, pas utilisé.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true; onWheel: molette => molette.accepted = true }
    // Tab fait de lui-même le tour des boutons : tout le reste est en sommeil. Retour et Échap sont des raccourcis de Principal.qml.
    Keys.onPressed: event => {
        const pas = [Qt.Key_Right, Qt.Key_Down].includes(event.key) ? 1 : [Qt.Key_Left, Qt.Key_Up].includes(event.key) ? -1 : 0
        if (pas === 0) return
        event.accepted = true
        deplacer(pas)
    }

    // --- Le voile : quatre bandes autour de l'endroit montré. ---
    component Glisse: Behavior { enabled: visite.ouverte && visite.encadre && !application.mouvementReduit; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
    component Bande: Rectangle { color: Jetons.voile }
    Item {
        id: fenetreClaire
        x: visite.cadre.x; y: visite.cadre.y; width: visite.cadre.width; height: visite.cadre.height
        Glisse on x {}
        Glisse on y {}
        Glisse on width {}
        Glisse on height {}
    }
    Bande { width: parent.width; height: fenetreClaire.y }
    Bande { y: fenetreClaire.y + fenetreClaire.height; width: parent.width; height: Math.max(0, parent.height - y) }
    Bande { y: fenetreClaire.y; width: fenetreClaire.x; height: fenetreClaire.height }
    Bande { x: fenetreClaire.x + fenetreClaire.width; y: fenetreClaire.y; width: Math.max(0, parent.width - x); height: fenetreClaire.height }
    Rectangle { visible: visite.encadre; anchors.fill: fenetreClaire; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete }

    CasesEtapes {
        id: cases
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        noms: visite.etapes.map(e => e.nom)
        etape: visite.etape
        cliquable: true
        onChoisie: rang => visite.aller(rang)
    }

    // --- Le panneau ---
    // Il se pose à côté de l'endroit montré, au premier côté où il tient en entier : dessous d'abord, à droite pour une colonne.
    // Rien d'encadré (la lecture, une bibliothèque vide) : au centre.
    readonly property real ecart: 1.2 * Jetons.u
    readonly property point place: {
        const c = cadre, l = panneau.width, h = panneau.height * panneau.scale
        const borner = (v, max) => Math.max(ecart, Math.min(v, max - ecart))
        // Aligné sur le bord de l'endroit le plus proche du bord de l'écran, pour ne pas s'en éloigner.
        const x = courante.aGauche ? ecart : borner(c.width > l ? c.x + (c.width - l) / 2 : c.x + c.width / 2 > width / 2 ? c.x + c.width - l : c.x, width - l)
        const y = borner(c.y + ecart, zone - h)
        if (encadre) {
            const dessous = c.y + c.height + 2 * ecart + h <= zone ? Qt.point(x, c.y + c.height + ecart) : null
            const dessus = c.y - 2 * ecart - h >= 0 ? Qt.point(x, c.y - ecart - h) : null
            const aDroite = c.x + c.width + 2 * ecart + l <= width ? Qt.point(c.x + c.width + ecart, y) : null
            const aGauche = c.x - 2 * ecart - l >= 0 ? Qt.point(c.x - ecart - l, y) : null
            const choix = c.height > c.width ? aDroite || aGauche || dessous || dessus : dessous || dessus || aDroite || aGauche
            if (choix) return choix
            // Trop grand pour tous les côtés : contre le bord opposé, il en cache le moins possible.
            return Qt.point(x, c.y + c.height / 2 < zone / 2 ? Math.max(0, zone - h - ecart) : Math.min(ecart, zone - h))
        }
        return Qt.point((width - l) / 2, Math.max(0, (zone - h) / 2))
    }
    Rectangle {
        id: panneau
        x: visite.place.x; y: visite.place.y
        // Il part et arrive avec le cadre : l'œil suit un seul mouvement.
        Glisse on x {}
        Glisse on y {}
        width: Math.min(34 * Jetons.u, visite.width - 2 * visite.ecart)
        height: contenu.height + 3.2 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.crete
        // Petit écran en Canapé : il rétrécit plutôt que de déborder.
        scale: Math.min(1, (visite.zone - 2 * Jetons.u) / height)
        transformOrigin: Item.TopLeft

        Column {
            id: contenu
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 1.9 * Jetons.u; rightMargin: 1.9 * Jetons.u }
            spacing: 0.9 * Jetons.u

            Texte { color: Jetons.texte2; taille: 0.87 * Jetons.u; text: Jetons.phrase(qsTr("Visite, %1 sur %2"), visite.etape + 1, visite.etapes.length) }
            Titre { width: parent.width; wrapMode: Text.WordWrap; text: visite.courante.titre; color: Jetons.crete; taille: 1.5 * Jetons.u }
            Repeater { model: visite.courante.intro || []; Note { required property string modelData; text: modelData } }
            Column {
                visible: visite.courante.exemples !== undefined
                width: parent.width
                spacing: 0.5 * Jetons.u
                Repeater {
                    model: visite.courante.exemples || []
                    Rectangle {
                        id: exemple
                        required property var modelData
                        width: parent.width
                        height: nomEtSens.height + 1.4 * Jetons.u
                        color: Jetons.surface
                        border.width: 1; border.color: Jetons.trait
                        Column {
                            id: nomEtSens
                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: Jetons.u }
                            Note { graisse: 600; color: Jetons.crete; text: exemple.modelData[0] }
                            Note { text: exemple.modelData[1] }
                        }
                    }
                }
            }
            Column {
                visible: visite.courante.lignes !== undefined
                width: parent.width
                spacing: 0.5 * Jetons.u
                Repeater {
                    model: visite.courante.lignes || []
                    Row {
                        id: ligne
                        required property var modelData
                        width: parent.width
                        Texte { width: 7 * Jetons.u; graisse: 600; text: ligne.modelData[0] }
                        Note { width: parent.width - 7 * Jetons.u; text: ligne.modelData[1] }
                    }
                }
            }
            Repeater { model: visite.courante.notes || []; Note { required property string modelData; text: modelData } }

            Rectangle { width: parent.width; height: 1; color: Jetons.trait }
            Item {
                width: parent.width
                height: suite.height
                Row {
                    spacing: 0.6 * Jetons.u
                    Bouton { id: precedent; visible: visite.etape > 0; texte: qsTr("Précédent"); onClique: visite.aller(visite.etape - 1) }
                    Bouton { id: suite; principal: true; texte: visite.derniere ? qsTr("Terminer") : qsTr("Continuer")
                        onClique: if (visite.derniere) visite.fermer(); else visite.aller(visite.etape + 1) }
                }
                Bouton { id: quitter; visible: !visite.derniere; anchors.right: parent.right; texte: qsTr("Quitter la visite"); onClique: visite.fermer() }
            }
        }
    }

    component Note: Texte { width: parent.width; color: Jetons.texte2; wrapMode: Text.Wrap; elide: Text.ElideNone }
}
