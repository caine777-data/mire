// Cartouche d'un titre (audit designer 0.65, I1 et P2) : tout ce qu'on peut faire d'une carte, au même endroit et dans
// le même ordre. Clic droit, appui long ou touche Menu. Au Bureau il se pose à côté de la carte ; en Canapé il prend un
// côté de l'écran, la carte restant éclairée. « Playlists » et « Étiquettes » s'y cochent sans le quitter.
// Il ne fait rien lui-même : il demande à la fenêtre (hote) et à la bibliothèque.
import QtQuick
import QtQuick.Controls.Basic

Item {
    id: cartouche
    required property var hote
    property bool ouverte: false
    property string chemin: ""              // un titre, « serie:… » ou « saga:… » ; vide pour un programme d'antenne
    property string titre: ""
    property string etat: ""
    property color encre: Jetons.texte2
    property var actions: []                // [{ mots, droite, faire, volet, quitte }]
    property string volet: ""               // "" : les actions ; "playlists" ou "etiquettes" : leurs cases à cocher
    property bool voletSeul: false          // ouvert directement sur un volet : Retour le ferme, il n'y a rien derrière
    property var cases: []                  // [{ nom, droite, cochee, basculer }]
    property string refus: ""
    property var cadre: Qt.rect(0, 0, 0, 0) // la carte, dans nos coordonnées
    property var rendre: null               // l'élément qui avait le focus, et sa carte choisie si c'est une liste
    property int rangARendre: -1
    property alias pave: pave               // encadré par la visite guidée
    readonly property int longueurMax: 60
    readonly property real largeurPave: (Jetons.canape ? 19.6 : 21.5) * Jetons.u
    readonly property real ecart: 0.8 * Jetons.u
    // Une carte qui déborde sur le tiers droit serait cachée : le pavé passe à gauche.
    readonly property bool aGauche: cadre.x + cadre.width + ecart + largeurPave > width && cadre.x - ecart - largeurPave >= 0
                                    || Jetons.canape && cadre.width < width / 2 && cadre.x + cadre.width > width - largeurPave

    visible: ouverte
    Accessible.role: Accessible.Dialog
    Accessible.name: [titre, etat].filter(Boolean).join(", ")

    onWidthChanged: fermer()          // la carte a bougé : le contour n'entourerait plus rien
    Connections { target: cartouche.hote; function onVideoOuverteChanged() { if (cartouche.hote.videoOuverte) cartouche.fermer(true) } }

    // --- Ouverture et fermeture ---
    // « ajouts » (facultatif), quand la carte est une ligne de playlist : { lire, actions, rendreFocus }. « lire » remplace la
    // lecture du titre seul, « actions » se rangent dessous, « rendreFocus » sert à la fermeture (la liste a pu être relue).
    property var ajouts: null
    function ouvrir(nouveauChemin, element, nouveauVolet, nouveauxAjouts) {
        ajouts = nouveauxAjouts || null
        const decrit = decrire(nouveauChemin)
        if (!decrit) return
        chemin = nouveauChemin
        montrer(decrit, element, nouveauVolet || "")
    }
    // Des actions fournies telles quelles, pour ce qui n'est pas un titre de la bibliothèque (un extrait).
    function ouvrirActions(decrit, element, rendreFocus) {
        chemin = ""
        ajouts = { rendreFocus: rendreFocus }
        montrer(decrit, element, "")
    }
    function ouvrirProgramme(programme, element) {
        chemin = ""
        ajouts = null
        const chaine = programme.numero
        montrer({ titre: programme.titre, etat: Jetons.phrase(qsTr("Chaîne %1 · %2"), chaine, programme.nom), encre: Jetons.rayon(programme.encre).encre, actions: [
            { mots: qsTr("Prendre en cours de route"), quitte: true, faire: () => hote.ouvrirChaine(chaine, -1) },
            { mots: qsTr("Depuis le début"), quitte: true, faire: () => hote.ouvrirChaine(chaine, programme.debut) }] }, element, "")
    }
    function montrer(decrit, element, nouveauVolet) {
        titre = decrit.titre; etat = decrit.etat; encre = decrit.encre; actions = decrit.actions
        rendre = hote.activeFocusItem
        rangARendre = rendre && rendre.currentIndex !== undefined ? rendre.currentIndex : -1
        cadre = cadrer(element)
        voletSeul = nouveauVolet !== ""
        ouverte = true
        montrerVolet(nouveauVolet, 0)
    }
    // Le centre ne bouge pas quand la carte survolée grossit : on part de lui, avec la taille au repos.
    function cadrer(element) {
        if (!element) return Qt.rect(width / 2, height / 3, 0, 0)
        const vide = element.videAuDessus || 0
        const centre = element.mapToItem(cartouche, element.width / 2, element.height / 2)
        return Qt.rect(centre.x - element.width / 2, centre.y - element.height / 2 + vide, element.width, element.height - vide)
    }
    function fermer(sansFocus) {
        if (!ouverte) return
        ouverte = false
        const element = rendre, rang = rangARendre
        // On quitte la page pour une autre : le focus y repasse d'abord, car c'est de lui que la fenêtre déduit où revenir.
        if (sansFocus) { if (element && element.visible) element.forceActiveFocus(); return }
        Qt.callLater(() => {
            if (hote.videoOuverte || hote.voileSurTout) return
            if (ajouts && ajouts.rendreFocus) { ajouts.rendreFocus(); return }
            if (!element || !element.visible) { hote.rendreFocusALaPage(); return }
            // Un geste sur toute une série relit la grille, qui oublie alors la carte choisie.
            if (rang >= 0 && element.count > 0) element.currentIndex = Math.min(rang, element.count - 1)
            element.forceActiveFocus()
        })
    }
    function choisir(action) {
        if (action.volet) { montrerVolet(action.volet, 0); return }
        fermer(action.quitte === true)
        action.faire()
    }
    function reculer() { if (volet !== "" && !voletSeul) montrerVolet("", rangDuVolet) ; else fermer() }
    property int rangDuVolet: 0

    // --- Ce que l'on peut faire d'un titre ---
    function decrire(c) {
        const etatVu = bibliotheque.etatVu(c)
        const marques = (marquer, remettre) => [
            etatVu.vus < etatVu.nombre ? { mots: marquer, faire: () => hote.basculerVu(c, true) } : null,
            etatVu.vus > 0 ? { mots: remettre, faire: () => hote.basculerVu(c, false) } : null]
        const corriger = possible => possible && !hote.profilEnfant ? { cle: "corriger", mots: qsTr("Corriger"), quitte: true, faire: () => hote.corrigerTitre(c) } : null
        const vus = etatVu.vus > 0 ? qsTr("%n vu(s)", "", etatVu.vus) : ""
        const propre = lignes => lignes.filter(Boolean)
        if (c.startsWith("serie:")) {
            const nom = c.slice(6), fiche = bibliotheque.ficheSerie(nom), suivant = bibliotheque.pageSerie(nom).suivant
            if (!suivant) return null
            return { titre: nom, encre: Jetons.rayon("Séries").encre,
                etat: [qsTr("%n saison(s)", "", Math.max(1, fiche.saisons)), qsTr("%n épisode(s)", "", Math.max(1, fiche.episodes)), vus].filter(Boolean).join(" · "),
                actions: propre([
                    { mots: suivant.libelleDuGeste, droite: suivant.repere, quitte: true, faire: () => hote.lire([suivant.chemin], 0) },
                    { mots: qsTr("Page de la série"), quitte: true, faire: () => ouvrirPage(c, "Séries") }, ...marques(qsTr("Marquer la série comme vue"), qsTr("Remettre la série à voir")), corriger(true)]) }
        }
        if (c.startsWith("saga:")) {
            const saga = bibliotheque.ficheSaga(parseInt(c.slice(5)))
            if (!saga.films) return null
            return { titre: saga.nom, encre: Jetons.rayon("Films").encre, etat: [qsTr("Saga"), qsTr("%n film(s)", "", saga.films), vus].filter(Boolean).join(" · "),
                actions: propre([
                    { mots: saga.vus === saga.films ? qsTr("Revoir") : saga.commencee ? qsTr("Lire la suite") : qsTr("Lire"), droite: saga.titreSuivant, quitte: true, faire: () => hote.lire([saga.cheminSuivant], 0) },
                    { mots: qsTr("Page de la saga"), quitte: true, faire: () => ouvrirPage(c, "Films") }, ...marques(qsTr("Marquer la saga comme vue"), qsTr("Remettre la saga à voir"))]) }
        }
        const infos = bibliotheque.infos(c)
        if (!infos.titre) return null        // un album, une station : pas un titre
        const radio = radios.estUneAdresse(c), video = infos.genre === "video"
        const duree = infos.duree > 0 ? Jetons.dureeDite(infos.duree) : ""
        const commence = video && infos.reprise > 0 && !infos.vu
        const avancement = !video ? "" : commence ? Jetons.resteDit(infos.duree - infos.reprise) : infos.vu ? qsTr("vu") : qsTr("jamais vu")
        const origine = infos.repere ? infos.serie + " · " + infos.repere : video ? (infos.annee > 0 ? String(infos.annee) : "") : infos.sousTitre
        const rangement = video ? bibliotheque.rangementDe(c) : ({})       // vide pour une vidéo perso
        const avecPage = Jetons.aFiches(infos.rayon) && video && hote.ficheOuverte !== c && rangement.forme !== "bonus"     // un bonus n'a pas de page
        const dansSaPage = infos.repere !== "" && hote.serieOuverte.toLowerCase() === infos.serie.toLowerCase()
        const playlists = radio ? [] : bibliotheque.playlistsDe(c).filter(p => p.dedans), poses = etiquettesPosees(c)
        return { titre: infos.titre, encre: Jetons.rayon(infos.rayon).encre, etat: [origine, infos.repere ? "" : duree, avancement].filter(Boolean).join(" · "),
            actions: propre([
                { mots: radio ? qsTr("Écouter") : commence ? qsTr("Reprendre") : qsTr("Lire"), droite: commence ? Jetons.phrase(qsTr("à %1"), Jetons.minutage(infos.reprise, infos.duree)) : "",
                  quitte: true, faire: ajouts && ajouts.lire ? ajouts.lire : () => hote.lire([c], 0) },
                ...(ajouts && ajouts.actions || []),
                avecPage ? { mots: qsTr("Page du film"), quitte: true, 
                    // Déjà dans ce rayon : la grille dessous garde ses filtres et sa place.
                    faire: () => { if (hote.vue !== infos.rayon) { hote.ouvrirFicheDe(c, infos.rayon); return } hote.rangFiche = Math.max(0, rangARendre); hote.ficheOuverte = c } } : null,
                infos.repere && !dansSaPage ? { mots: qsTr("Page de la série"), quitte: true, faire: () => hote.ouvrirRecent("serie:" + infos.serie) } : null,
                { mots: qsTr("Mettre à la suite"), faire: () => hote.mettreALaSuite(c) },
                ...marques(qsTr("Marquer comme vu"), qsTr("Remettre à voir")),
                hote.profilEnfant || radio ? null : { mots: qsTr("Playlists"), droite: playlists.length > 0 ? String(playlists.length) : qsTr("aucune", "playlist"), volet: "playlists" },
                hote.profilEnfant ? null : { mots: qsTr("Étiquettes"), droite: poses.length > 0 ? String(poses.length) : qsTr("aucune", "étiquette"), volet: "etiquettes" },
                corriger(rangement.cible !== undefined),
                radio && !hote.profilEnfant ? { mots: qsTr("Retirer cette radio"), faire: () => radios.retirer(c) } : null]) }
    }
    // Depuis le rayon lui-même, Retour doit retrouver la carte ; d'ailleurs, il revient à l'accueil (voir ouvrirRecent).
    function ouvrirPage(c, rayon) { if (hote.vue === rayon && !hote.sagaOuverte) hote.ouvrirCarte(c, Math.max(0, rangARendre)); else hote.ouvrirRecent(c) }
    function etiquettesPosees(c) { return bibliotheque.etiquettesDe([c]).filter(e => e.portee === "toutes") }

    // --- Playlists et étiquettes : des cases, et un champ pour en créer ---
    function montrerVolet(nouveau, rang) {
        if (nouveau !== "") rangDuVolet = Math.max(0, actions.findIndex(a => a.volet === nouveau))
        else if (chemin !== "") actions = decrire(chemin).actions       // les comptes « 1 › » ont pu changer
        volet = nouveau
        refus = ""
        champ.text = ""
        relireCases()
        defile.contentY = 0
        // Tout de suite dans le pavé : une touche tombée avant que les lignes existent ne doit pas agir sur la page dessous.
        pave.forceActiveFocus()
        Qt.callLater(() => { const e = elements(); if (e.length > 0) prendre(e[Math.min(rang, e.length - 1)]) })
    }
    function relireCases() {
        if (volet === "playlists") cases = bibliotheque.playlistsDe(chemin).map(p => ({ nom: p.nom, droite: String(p.nombre), cochee: p.dedans,
            basculer: () => p.dedans ? bibliotheque.retirerDePlaylist(p.identifiant, chemin) : bibliotheque.ajouterAPlaylist(p.identifiant, chemin) }))
        else if (volet === "etiquettes") cases = bibliotheque.etiquettesDe([chemin]).map(e => ({ nom: e.nom, droite: "", cochee: e.portee === "toutes",
            basculer: () => bibliotheque.etiqueter([chemin], e.nom, e.portee !== "toutes") }))
        else cases = []
    }
    function creer() {
        if (champ.text.trim() === "") return
        if (volet === "playlists") {
            refus = bibliotheque.refusDuNom(0, champ.text)
            if (refus !== "") return
            bibliotheque.ajouterAPlaylist(bibliotheque.creerPlaylist(champ.text), chemin)
        } else bibliotheque.etiqueter([chemin], champ.text, true)
        champ.text = ""
        relireCases()
        Qt.callLater(() => montrerLigne(champ))
    }

    // --- Clavier et télécommande : une colonne, haut et bas ---
    function elements() { return hote.atteignables(colonne, []) }
    function montrerLigne(e) {
        const haut = e.mapToItem(colonne, 0, 0).y
        if (haut < defile.contentY) defile.contentY = haut
        else if (haut + e.height > defile.contentY + defile.height) defile.contentY = haut + e.height - defile.height
    }
    function prendre(e) { e.forceActiveFocus(); montrerLigne(e) }
    Keys.onPressed: event => {
        const pas = event.key === Qt.Key_Down ? 1 : event.key === Qt.Key_Up ? -1 : 0
        event.accepted = true         // rien ne doit atteindre la page dessous
        if (pas !== 0) {
            const e = elements(), rang = e.indexOf(hote.activeFocusItem)
            if (e.length > 0) prendre(e[Math.max(0, Math.min(e.length - 1, rang + pas))])
        }
        else if ([Qt.Key_Escape, Qt.Key_Backspace, Qt.Key_Back].includes(event.key)) reculer()
        else if (event.key === Qt.Key_Left && !champ.activeFocus && volet !== "" && !voletSeul) reculer()
        else if ([Qt.Key_Menu, Qt.Key_M].includes(event.key)) fermer()
    }

    // --- Le voile : quatre bandes autour de la carte, qui reste éclairée. Au Bureau il est transparent. ---
    component Bande: Rectangle { color: Jetons.canape ? Jetons.voile : "transparent" }
    Bande { width: parent.width; height: Math.max(0, contour.y) }
    Bande { y: contour.y + contour.height; width: parent.width; height: Math.max(0, parent.height - y) }
    Bande { y: contour.y; width: Math.max(0, contour.x); height: contour.height }
    Bande { x: contour.x + contour.width; y: contour.y; width: Math.max(0, parent.width - x); height: contour.height }
    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onClicked: cartouche.fermer(); onWheel: molette => molette.accepted = true }
    Rectangle {
        id: contour
        visible: width > Jetons.u
        readonly property real marge: 0.35 * Jetons.u
        x: cartouche.cadre.x - marge; y: cartouche.cadre.y - marge
        width: cartouche.cadre.width + 2 * marge; height: cartouche.cadre.height + 2 * marge
        color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete
    }

    // --- Le pavé ---
    Rectangle {
        id: pave
        width: cartouche.largeurPave
        height: Jetons.canape ? parent.height : entete.height + defile.height + 1 * Jetons.u
        x: Jetons.canape ? (cartouche.aGauche ? 0 : parent.width - width)
                         : cartouche.aGauche ? cartouche.cadre.x - cartouche.ecart - width
                                             : Math.min(cartouche.cadre.x + cartouche.cadre.width + cartouche.ecart, parent.width - width - Jetons.u)
        y: Jetons.canape ? 0 : Math.max(Jetons.u, Math.min(contour.y, parent.height - height - Jetons.u))
        color: Jetons.fond; border.width: 1; border.color: Jetons.trait
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true }
        Rectangle { x: cartouche.aGauche && Jetons.canape ? parent.width - width : 0; width: 0.27 * Jetons.u; height: parent.height; color: cartouche.encre }
        Column {
            id: entete
            x: 1.1 * Jetons.u; width: parent.width - 2 * x
            topPadding: (Jetons.canape ? 1.6 : 1) * Jetons.u; bottomPadding: 0.9 * Jetons.u
            spacing: 0.3 * Jetons.u
            Titre {
                width: parent.width; taille: 1.15 * Jetons.u; wrapMode: Text.WordWrap; maximumLineCount: 2
                text: cartouche.volet === "playlists" ? qsTr("Playlists") : cartouche.volet === "etiquettes" ? qsTr("Étiquettes") : Jetons.sansOrphelin(cartouche.titre)
            }
            Texte { width: parent.width; taille: 0.87 * Jetons.u; color: Jetons.texte2; wrapMode: Text.WordWrap; maximumLineCount: 2
                text: cartouche.volet !== "" ? cartouche.titre : cartouche.etat }
        }
        Flickable {
            id: defile
            anchors.top: entete.bottom
            x: 0.27 * Jetons.u; width: parent.width - 2 * x
            height: Math.min(contentHeight, (Jetons.canape ? pave.height - 4 * Jetons.u : cartouche.height - 4 * Jetons.u) - entete.height)
            contentHeight: colonne.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: colonne
                width: defile.width
                Repeater {
                    model: cartouche.volet === "" ? cartouche.actions : []
                    Ligne {
                        required property var modelData
                        mots: modelData.mots
                        droite: (modelData.droite || "") + (modelData.volet ? "  ›" : "")
                        onChoisie: cartouche.choisir(modelData)
                    }
                }
                Repeater {
                    // Un nombre, pas la liste : cocher une case ne détruit pas la ligne, donc ne lui retire pas le focus.
                    model: cartouche.cases.length
                    Ligne {
                        required property int index
                        readonly property var decrite: cartouche.cases[index] || ({ nom: "", droite: "", cochee: false })
                        coche: true; cochee: decrite.cochee
                        mots: decrite.nom; droite: decrite.droite
                        onChoisie: { decrite.basculer(); cartouche.relireCases() }
                    }
                }
                Item {
                    visible: cartouche.volet !== ""
                    width: parent.width; height: 3.7 * Jetons.u
                    TextField {
                        id: champ
                        anchors { left: parent.left; right: parent.right; margins: 0.9 * Jetons.u; verticalCenter: parent.verticalCenter }
                        height: 2.6 * Jetons.u
                        activeFocusOnTab: true
                        placeholderText: cartouche.volet === "playlists" ? qsTr("Nouvelle playlist") : qsTr("Nouvelle étiquette")
                        placeholderTextColor: Jetons.texte2
                        maximumLength: cartouche.longueurMax
                        Accessible.name: placeholderText
                        font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                        color: Jetons.texte; leftPadding: 0.8 * Jetons.u
                        background: Rectangle { color: Jetons.surface; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.traitChamp }
                        onTextEdited: cartouche.refus = ""
                        // Un nom est proposé, déjà choisi : à la télécommande OK suffit, au clavier la première lettre le remplace.
                        property string propose: ""
                        onActiveFocusChanged: if (activeFocus && text === "" && cartouche.volet === "playlists") { propose = hote.nomDePlaylistPropose(); text = propose; selectAll() }
                        onAccepted: cartouche.creer()
                        // Retour arrière efface une lettre ; sur un champ déjà vide, il ne referme pas le cartouche par surprise.
                        // En Canapé c'est aussi le « Retour » de la télécommande : tant que rien n'est tapé, il renonce. Une touche
                        // tenue pour tout effacer s'arrête au champ vide.
                        Keys.onPressed: event => {
                            const rienTape = text === "" || (cartouche.volet === "playlists" && text === propose)
                            event.accepted = event.key === Qt.Key_Backspace && (Jetons.canape ? rienTape : text === "")
                            if (event.accepted && Jetons.canape && !event.isAutoRepeat) cartouche.reculer()
                        }
                    }
                }
                Texte { visible: cartouche.refus !== ""; x: 0.9 * Jetons.u; width: parent.width - 2 * x; bottomPadding: 0.8 * Jetons.u
                    color: Jetons.crete; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: cartouche.refus }
            }
        }
        Texte {
            visible: Jetons.canape
            anchors { left: parent.left; leftMargin: 1.1 * Jetons.u; bottom: parent.bottom; bottomMargin: 1.4 * Jetons.u }
            taille: 0.87 * Jetons.u; color: Jetons.texte2
            text: cartouche.volet !== "" && !cartouche.voletSeul ? qsTr("OK : choisir · Retour : revenir") : qsTr("OK : choisir · Retour : fermer")
        }
    }
    component Ligne: Rectangle {
        id: ligne
        property string mots
        property string droite
        property bool coche: false
        property bool cochee: false
        signal choisie()
        width: colonne.width; height: Math.max((Jetons.canape ? 2.9 : 2.7) * Jetons.u, motsLigne.height + 1.2 * Jetons.u)
        activeFocusOnTab: true
        color: activeFocus ? Jetons.crete : survol.hovered ? Jetons.surface2 : "transparent"
        Accessible.role: coche ? Accessible.CheckBox : Accessible.Button
        Accessible.name: [mots, droite.replace("›", "").trim()].filter(Boolean).join(", ")
        Accessible.checkable: coche
        Accessible.checked: cochee
        Accessible.onPressAction: choisie()
        Rectangle { width: parent.width; height: 1; color: Jetons.surface2 }
        Rectangle {
            id: boite
            visible: ligne.coche
            x: 0.9 * Jetons.u; anchors.verticalCenter: parent.verticalCenter
            width: Jetons.u; height: width
            readonly property color trace: ligne.activeFocus ? Jetons.fond : Jetons.texte
            color: ligne.cochee ? trace : "transparent"; border.width: 1; border.color: trace
        }
        Texte {
            id: motsLigne
            Accessible.ignored: true
            wrapMode: Text.WordWrap
            anchors { left: parent.left; leftMargin: (ligne.coche ? 2.7 : 0.9) * Jetons.u; right: suite.left; rightMargin: 0.6 * Jetons.u; verticalCenter: parent.verticalCenter }
            text: ligne.mots; graisse: ligne.activeFocus ? 700 : 500; color: ligne.activeFocus ? Jetons.fond : Jetons.texte
        }
        Texte {
            id: suite
            Accessible.ignored: true
            anchors { right: parent.right; rightMargin: 0.9 * Jetons.u; verticalCenter: parent.verticalCenter }
            width: Math.min(implicitWidth, ligne.width * 0.55)
            taille: 0.87 * Jetons.u; text: ligne.droite; color: ligne.activeFocus ? Jetons.fond : Jetons.texte2
        }
        HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
        TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: ligne.choisie() }      // saisie : voir Bouton.qml
        Keys.onReturnPressed: choisie()
        Keys.onEnterPressed: choisie()
        Keys.onSpacePressed: choisie()
        Keys.onRightPressed: event => { if (droite.endsWith("›")) choisie(); else event.accepted = false }
    }
}
