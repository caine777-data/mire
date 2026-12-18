// Rail des rayons : la colonne de gauche (rayons, Chaînes, + Catégorie, Réglages), sortie de Principal.qml.
// Il attend dans « hote » la fenêtre principale (id « fenetre ») : vue, marge, cibleDepot, aller(), toucheRail()...
// Les entrées sont exposées par alias, car la fenêtre y pose le focus de la télécommande (entreesRail, focusRail).
import QtQuick
import QtQuick.Controls.Basic
import Mire

Rectangle {
    required property var hote
    required property Item pied   // la barre de lecture du bas : le rail s'arrête à son bord supérieur
    readonly property real hauteurFondu: 2.2 * Jetons.u
    property alias rayonsRail: rayonsRail
    property alias entreeChaines: entreeChaines
    property alias entreeCategorie: entreeCategorie
    property alias entreeReglages: entreeReglages
    property alias entreeProfil: entreeProfil
    property alias saisieCategorie: saisieCategorie
    z: 3
    width: 12.5 * Jetons.u + (Jetons.canape ? hote.marge : 0)
    anchors { left: parent.left; top: parent.top; bottom: pied.top }
    color: Jetons.surface

    // Les entrées défilent quand elles dépassent la hauteur de la colonne (plusieurs catégories, mode Canapé) :
    // « Réglages » reste fixe en bas. Pas de glissé à la souris ici, il est pris par le rangement des entrées :
    // la molette fait défiler, et l'entrée qui prend le focus se montre d'elle-même.
    Flickable {
        id: defile
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: entreeReglages.top; leftMargin: Jetons.canape ? hote.marge : 0.6 * Jetons.u; rightMargin: 0.6 * Jetons.u; topMargin: hote.margeV; bottomMargin: 0.4 * Jetons.u }
        clip: true
        interactive: false
        contentHeight: entrees.implicitHeight
        readonly property real pasMolette: 2.6 * Jetons.u     // une entrée par cran
        function borner(y) { return Math.max(0, Math.min(y, contentHeight - height)) }
        function montrer(entree) {
            const haut = entree.mapToItem(entrees, 0, 0).y
            // L'entrée se place hors des fondus : sous eux, elle serait à moitié effacée alors qu'elle a le focus.
            const marge = hauteurFondu
            if (haut - marge < contentY) contentY = borner(haut - marge)
            else if (haut + entree.height + marge > contentY + height) contentY = borner(haut + entree.height + marge - height)
        }
        onHeightChanged: contentY = borner(contentY)
        onContentHeightChanged: contentY = borner(contentY)
        WheelHandler { onWheel: event => defile.contentY = defile.borner(defile.contentY - event.angleDelta.y / 120 * defile.pasMolette) }
        Column {
            id: entrees
            width: defile.width
            spacing: 0.25 * Jetons.u
            Titre { text: "Mire"; graisse: 800; taille: 1.45 * Jetons.u; leftPadding: 0.6 * Jetons.u }
            // Les barres s'animent tant que Mire travaille en fond ; le survol (ou un clic) dit à quoi.
            // Un Item autour des barres : « Barres » est une rangée, elle alignerait la zone de survol et l'étiquette.
            Item {
                id: barresTitre
                width: 5 * Jetons.u; height: 0.3 * Jetons.u; x: 0.6 * Jetons.u
                z: 1
                readonly property bool enTravail: hote.activite !== ""
                property bool detailMontre: false
                onEnTravailChanged: if (!enTravail) detailMontre = false
                Barres { anchors.fill: parent; enTravail: barresTitre.enTravail }
                // Zone plus haute que les barres (3 px) et qui couvre le titre : facile à viser.
                Item {
                    y: -2 * Jetons.u; width: parent.width; height: 2.8 * Jetons.u
                    HoverHandler { id: survolBarres }
                    TapHandler { onTapped: barresTitre.detailMontre = !barresTitre.detailMontre }
                }
                Rectangle {
                    visible: barresTitre.enTravail && (survolBarres.hovered || barresTitre.detailMontre)
                    y: parent.height + 0.4 * Jetons.u
                    width: detailActivite.implicitWidth + 1.2 * Jetons.u; height: detailActivite.implicitHeight + 0.6 * Jetons.u
                    color: Jetons.surface; border { width: 1; color: Jetons.trait }
                    Texte { id: detailActivite; anchors.centerIn: parent; text: hote.activite; taille: 0.87 * Jetons.u; color: Jetons.texte2; elide: Text.ElideNone }
                }
            }
            Item { width: 1; height: 0.9 * Jetons.u }
            Repeater {
                id: rayonsRail
                model: Jetons.rail
                Rectangle {
                    id: entree
                    required property var modelData
                    readonly property bool actif: hote.vue === modelData.cle
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData.nom
                    Accessible.selected: actif
                    width: parent.width
                    height: 2.6 * Jetons.u
                    activeFocusOnTab: true
                    onActiveFocusChanged: if (activeFocus) defile.montrer(entree)
                    color: actif ? modelData.encre : survolEntree.hovered || glisseEntree.active ? Jetons.surface2 : "transparent"
                    z: glisseEntree.active ? 2 : 0
                    // Une catégorie reprend l'encre d'un rayon : sa pastille est cernée, celle du rayon est pleine.
                    Rectangle {
                        id: pastille
                        readonly property color teinte: entree.actif ? entree.modelData.surEncre : entree.modelData.encre
                        x: 0.7 * Jetons.u
                        anchors.verticalCenter: parent.verticalCenter
                        width: 0.7 * Jetons.u; height: width
                        color: entree.modelData.perso ? "transparent" : teinte
                        border.width: entree.modelData.perso ? 0.15 * Jetons.u : 0
                        border.color: teinte
                    }
                    // Trait d'insertion : l'entrée qu'on glisse tomberait juste au-dessus de celle-ci.
                    Rectangle { visible: hote.cibleDepot === entree.modelData.cle; y: -0.2 * Jetons.u; width: parent.width; height: 0.15 * Jetons.u; color: Jetons.crete }
                    // Glisser une entrée vers le haut ou le bas la change de place ; l'ordre est gardé (voir deposerEntree).
                    DragHandler {
                        id: glisseEntree
                        target: entree
                        xAxis.enabled: false
                        onTranslationChanged: hote.cibleDepot = hote.entreeSousLaGlissee(entree)
                        onActiveChanged: if (!active) hote.deposerEntree(entree.modelData.cle, hote.entreeSousLaGlissee(entree))
                    }
                    Texte {
                        Accessible.ignored: true
                        anchors { left: pastille.right; leftMargin: 0.7 * Jetons.u; right: parent.right; verticalCenter: parent.verticalCenter }
                        text: entree.modelData.nom
                        graisse: entree.actif ? 700 : 500
                        color: entree.actif ? entree.modelData.surEncre : Jetons.texte
                    }
                    Rectangle { anchors.fill: parent; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete; visible: entree.activeFocus }
                    HoverHandler { id: survolEntree; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: hote.aller(entree.modelData.cle) }
                    Keys.onReturnPressed: hote.aller(modelData.cle)
                    Keys.onPressed: event => {
                        const pas = event.key === Qt.Key_Up ? -1 : event.key === Qt.Key_Down ? 1 : 0
                        if (pas !== 0 && (event.modifiers & Qt.ControlModifier)) { hote.deplacerEntree(modelData.cle, pas); event.accepted = true }
                        else hote.toucheRail(event, entree)
                    }
                }
            }
            // Chaînes n'est pas un rayon : aucune des sept encres ne lui revient. Sa pastille est une mire entière.
            Rectangle {
                id: entreeChaines
                readonly property bool actif: hote.vue === "chaines"
                visible: !hote.profilEnfant       // les chaînes mêlent les rayons : pas pour un profil enfant
                Accessible.role: Accessible.PageTab
                Accessible.name: "Chaînes"
                Accessible.selected: actif
                width: parent.width
                height: 2.6 * Jetons.u
                activeFocusOnTab: true
                onActiveFocusChanged: if (activeFocus) defile.montrer(entreeChaines)
                color: actif || survolChaines.hovered ? Jetons.surface2 : "transparent"
                Barres { id: pastilleChaines; x: 0.7 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width }
                Texte { Accessible.ignored: true; anchors { left: pastilleChaines.right; leftMargin: 0.7 * Jetons.u; right: parent.right; verticalCenter: parent.verticalCenter }
                    text: "Chaînes"; graisse: entreeChaines.actif ? 700 : 500 }
                Rectangle { anchors.fill: parent; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete; visible: entreeChaines.activeFocus }
                HoverHandler { id: survolChaines; cursorShape: Qt.PointingHandCursor }
                TapHandler { onTapped: hote.aller("chaines") }
                Keys.onReturnPressed: hote.aller("chaines")
                Keys.onPressed: event => hote.toucheRail(event, entreeChaines)
                Rectangle { visible: hote.cibleDepot === hote.finDuRail; y: -0.2 * Jetons.u; width: parent.width; height: 0.15 * Jetons.u; color: Jetons.crete }
            }
            // Créer une catégorie : le nom se tape ici même, dans la colonne où elle va apparaître.
            Rectangle {
                id: entreeCategorie
                visible: !hote.profilEnfant
                property bool saisieOuverte: false
                readonly property bool actif: false
                function ouvrirSaisie() { saisieOuverte = true; hote.refusCategorie = ""; saisieCategorie.forceActiveFocus() }
                Accessible.role: Accessible.Button
                Accessible.name: "Créer une catégorie"
                Accessible.onPressAction: ouvrirSaisie()
                width: parent.width
                height: 2.6 * Jetons.u
                activeFocusOnTab: !saisieOuverte
                onActiveFocusChanged: if (activeFocus) defile.montrer(entreeCategorie)
                color: survolCategorie.hovered && !saisieOuverte ? Jetons.surface2 : "transparent"
                Texte { Accessible.ignored: true; visible: !entreeCategorie.saisieOuverte; x: 0.7 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; text: "+  Catégorie"; color: Jetons.texte2 }
                TextField {
                    id: saisieCategorie
                    visible: entreeCategorie.saisieOuverte
                    anchors.fill: parent
                    placeholderText: "Son nom"
                    Accessible.name: "Nom de la nouvelle catégorie"
                    font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                    color: Jetons.texte; leftPadding: 0.7 * Jetons.u
                    background: Rectangle { color: Jetons.fond; border.width: saisieCategorie.activeFocus ? 0.2 * Jetons.u : 1; border.color: saisieCategorie.activeFocus ? Jetons.crete : Jetons.traitChamp }
                    onAccepted: hote.creerCategorie(text)
                    Keys.onEscapePressed: { entreeCategorie.saisieOuverte = false; hote.refusCategorie = "" }
                    // Cliquer ailleurs sans rien avoir tapé referme le champ : il ne doit pas rester ouvert pour rien.
                    onActiveFocusChanged: if (!activeFocus && text.trim() === "") { entreeCategorie.saisieOuverte = false; hote.refusCategorie = "" }
                }
                Rectangle { anchors.fill: parent; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete; visible: entreeCategorie.activeFocus }
                HoverHandler { id: survolCategorie; cursorShape: Qt.PointingHandCursor }
                TapHandler { enabled: !entreeCategorie.saisieOuverte; onTapped: entreeCategorie.ouvrirSaisie() }
                Keys.onReturnPressed: if (!saisieOuverte) ouvrirSaisie()
                Keys.onPressed: event => hote.toucheRail(event, entreeCategorie)
            }
            Texte { visible: hote.refusCategorie !== ""; width: parent.width; leftPadding: 0.7 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone
                text: hote.refusCategorie; color: Jetons.crete; taille: 0.87 * Jetons.u }
        }
    }
    // Fondus : ils disent qu'il reste des entrées au-dessus ou au-dessous de ce qu'on voit. Ils ne prennent pas la souris.
    Repeater {
        model: [{ enBas: false }, { enBas: true }]
        Rectangle {
            required property var modelData
            readonly property color fond: Jetons.surface
            readonly property color fondEfface: Qt.rgba(fond.r, fond.g, fond.b, 0)
            x: defile.x; width: defile.width; height: hauteurFondu
            y: modelData.enBas ? defile.y + defile.height - height : defile.y
            // La marge d'un pixel évite un fondu qui clignote sur un arrondi de position.
            visible: modelData.enBas ? defile.contentY < defile.contentHeight - defile.height - 1 : defile.contentY > 1
            gradient: Gradient {
                GradientStop { position: 0; color: modelData.enBas ? fondEfface : fond }
                GradientStop { position: 1; color: modelData.enBas ? fond : fondEfface }
            }
            // Un chevron sur le fondu : seul, le fondu ne se remarquait pas quand la barre de la musique réduit la
            // colonne (audit designer 0.61, C3).
            Canvas {
                id: chevron
                readonly property bool versLeBas: parent.modelData.enBas
                width: 1.1 * Jetons.u; height: 0.6 * Jetons.u
                anchors.horizontalCenter: parent.horizontalCenter
                y: versLeBas ? parent.height - height - 0.3 * Jetons.u : 0.3 * Jetons.u
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    ctx.strokeStyle = Jetons.texte2
                    ctx.lineWidth = Math.max(1.5, 0.12 * Jetons.u)
                    ctx.lineCap = "square"
                    const marge = ctx.lineWidth
                    ctx.beginPath()
                    if (versLeBas) { ctx.moveTo(marge, marge); ctx.lineTo(width / 2, height - marge); ctx.lineTo(width - marge, marge) }
                    else { ctx.moveTo(marge, height - marge); ctx.lineTo(width / 2, marge); ctx.lineTo(width - marge, height - marge) }
                    ctx.stroke()
                }
            }
        }
    }
    // Réglages : en bas du rail, carré au filet (ce n'est pas un rayon, il n'a pas d'encre).
    Rectangle {
        id: entreeReglages
        readonly property bool actif: hote.vue === "reglages"
        Accessible.role: Accessible.PageTab
        Accessible.name: "Réglages"
        Accessible.selected: actif
        // Un profil enfant n'a pas de Réglages : l'entrée s'efface et ne prend plus de place.
        visible: !hote.profilEnfant
        anchors { left: parent.left; right: parent.right; bottom: entreeProfil.top; leftMargin: Jetons.canape ? hote.marge : 0.6 * Jetons.u; rightMargin: 0.6 * Jetons.u; bottomMargin: entreeProfil.visible ? 0 : 0.8 * Jetons.u }
        height: visible ? 2.6 * Jetons.u : 0
        activeFocusOnTab: true
        color: actif || survolReglages.hovered ? Jetons.surface2 : "transparent"
        border.width: activeFocus ? 0.2 * Jetons.u : 0
        border.color: Jetons.crete
        Rectangle { id: carreReglages; x: 0.7 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; color: "transparent"; border.width: 1; border.color: Jetons.texte2 }
        Texte { Accessible.ignored: true; anchors { left: carreReglages.right; leftMargin: 0.7 * Jetons.u; verticalCenter: parent.verticalCenter }
            text: "Réglages"; graisse: entreeReglages.actif ? 700 : 500 }
        HoverHandler { id: survolReglages; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: hote.aller("reglages") }
        Keys.onReturnPressed: hote.aller("reglages")
        Keys.onPressed: event => hote.toucheRail(event, entreeReglages)
    }
    // Le profil en cours, tout en bas dès qu'il existe des profils : il mène à « Qui regarde ? ».
    Rectangle {
        id: entreeProfil
        readonly property bool actif: false
        visible: hote.profil.nom !== undefined
        Accessible.role: Accessible.Button
        Accessible.name: "Profil " + (hote.profil.nom || "") + ", changer de profil"
        Accessible.onPressAction: hote.quiRegardeOuvert = true
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: Jetons.canape ? hote.marge : 0.6 * Jetons.u; rightMargin: 0.6 * Jetons.u; bottomMargin: 0.8 * Jetons.u }
        height: visible ? 2.6 * Jetons.u : 0
        activeFocusOnTab: true
        color: survolProfil.hovered ? Jetons.surface2 : "transparent"
        border.width: activeFocus ? 0.2 * Jetons.u : 0
        border.color: Jetons.crete
        Rectangle { id: carreProfil; x: 0.7 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.7 * Jetons.u; height: width; radius: width / 2; color: Jetons.texte2 }
        Texte { Accessible.ignored: true; anchors { left: carreProfil.right; leftMargin: 0.7 * Jetons.u; right: parent.right; rightMargin: 0.4 * Jetons.u; verticalCenter: parent.verticalCenter }
            text: hote.profil.nom || ""; graisse: 500 }
        HoverHandler { id: survolProfil; cursorShape: Qt.PointingHandCursor }
        TapHandler { onTapped: hote.quiRegardeOuvert = true }
        Keys.onReturnPressed: hote.quiRegardeOuvert = true
        Keys.onPressed: event => hote.toucheRail(event, entreeProfil)
    }
}
