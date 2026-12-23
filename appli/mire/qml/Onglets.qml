// Onglets d'un rayon (Films, Animation, Documentaires, Tout, À ranger), sous son titre : chacun avec son nombre de titres.
// La bibliothèque décide lesquels se montrent et lequel est ouvert (voir familles.py) ; ici, on affiche et on demande.
// « À ranger » se tient à droite : ce n'est pas une famille mais un travail à finir.
import QtQuick

Item {
    id: barre
    property color encre: Jetons.crete
    property var liste: []              // [{ cle, nom, nombre }]
    property string ouvert: ""
    signal choisi(string cle)

    // Une liste identique n'est pas reposée : refaire les onglets ôterait le focus à celui qui le tient.
    function relire() {
        const nouvelle = bibliotheque.onglets()
        if (JSON.stringify(nouvelle) !== JSON.stringify(liste)) {
            const cle = [...suite.children].find(o => o.activeFocus)?.modelData.cle
            liste = nouvelle
            if (cle !== undefined) Qt.callLater(entrer)
        }
        ouvert = bibliotheque.onglet()
    }
    // Télécommande : on entre par l'onglet ouvert, pas par le plus proche.
    function entrer() {
        const cible = [...suite.children].find(o => o.modelData && o.modelData.cle === ouvert)
        if (cible) cible.forceActiveFocus()
    }
    Connections { target: bibliotheque; function onOngletsChanged() { barre.relire() } }
    Component.onCompleted: relire()

    implicitHeight: suite.height
    Accessible.role: Accessible.PageTabList
    Accessible.name: "Familles du rayon"

    // Le filet court sous toute la barre ; il se cache quand les onglets passent sur deux lignes, où il n'en soulignerait qu'une.
    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 1; color: Jetons.trait; visible: suite.enLigne }
    Flow {
        id: suite
        width: parent.width
        // L'écart entre deux onglets est dans leur largeur : « spacing » le mettrait aussi entre deux lignes, en Canapé.
        readonly property real ecart: 2 * Jetons.u
        readonly property real occupee: { let somme = 0; for (const o of children) if (o.modelData) somme += o.naturelle + ecart; return somme - ecart }
        readonly property bool enLigne: occupee <= width
        Repeater {
            id: onglets
            model: barre.liste
            Item {
                id: onglet
                required property var modelData
                required property int index
                readonly property string texte: modelData.nom       // lu aussi par les essais (rejouer_touches.py)
                readonly property bool ici: modelData.cle === barre.ouvert
                readonly property real naturelle: nom.implicitWidth + nombre.implicitWidth + 0.5 * Jetons.u
                // « À ranger » prend la place qui reste et s'y met à droite ; sur deux lignes, il suit les autres.
                readonly property bool aDroite: modelData.cle === "ranger" && suite.enLigne
                width: aDroite ? naturelle + suite.width - suite.occupee : modelData.cle === "ranger" ? naturelle : naturelle + suite.ecart
                height: 2.9 * Jetons.u
                activeFocusOnTab: true
                Accessible.role: Accessible.PageTab
                Accessible.name: texte + ", " + modelData.nombre
                Accessible.selected: ici
                Accessible.onPressAction: barre.choisi(modelData.cle)
                Item {
                    id: corps
                    x: onglet.aDroite ? onglet.width - width : 0
                    width: onglet.naturelle; height: onglet.height
                    Texte {
                        id: nom
                        Accessible.ignored: true
                        anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                        text: onglet.texte
                        taille: 1.13 * Jetons.u
                        graisse: onglet.ici ? 700 : 600
                        color: onglet.ici || onglet.activeFocus ? Jetons.crete : survol.hovered ? Jetons.texte : Jetons.texte2
                    }
                    Texte {
                        id: nombre
                        Accessible.ignored: true
                        anchors { left: nom.right; leftMargin: 0.5 * Jetons.u; baseline: nom.baseline }
                        text: onglet.modelData.nombre
                        taille: 0.93 * Jetons.u
                        graisse: 500
                        color: nom.color
                        font.features: ({ "tnum": 1 })
                    }
                    Rectangle { visible: onglet.ici; anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 0.27 * Jetons.u; color: barre.encre }
                    // Contour de focus, comme autour d'un bouton.
                    Rectangle {
                        visible: onglet.activeFocus
                        anchors { fill: parent; leftMargin: -0.6 * Jetons.u; rightMargin: -0.6 * Jetons.u }
                        color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete
                    }
                    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
                    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: barre.choisi(onglet.modelData.cle) }      // saisie : voir Bouton.qml
                }
                // Sur deux lignes, la suite de l'onglet du bout est au début de la suivante : une recherche par position ne l'y trouve pas.
                function voisin(event, rang) {
                    const cible = Jetons.canape ? onglets.itemAt(rang) : null
                    if (cible) cible.forceActiveFocus(); else event.accepted = false
                }
                Keys.onLeftPressed: event => voisin(event, index - 1)
                Keys.onRightPressed: event => voisin(event, index + 1)
                Keys.onReturnPressed: barre.choisi(modelData.cle)
                Keys.onEnterPressed: barre.choisi(modelData.cle)
                Keys.onSpacePressed: barre.choisi(modelData.cle)
            }
        }
    }
}
