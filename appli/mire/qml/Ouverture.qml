// Ouverture « L'allumage du poste » : un téléviseur à tube qui chauffe. Un point blanc,
// une ligne, l'image qui s'ouvre, puis les sept barres qui montent jusqu'à dessiner le M.
// Jouée une fois au lancement, la même au bureau et en mode canapé. Un clic ou une touche la passe.
// Les mesures suivent le petit côté de la fenêtre ; les délais sont ceux de la maquette validée.
import QtQuick

Rectangle {
    id: ouverture

    // "complete" : l'animation entière. "reduite" : logo fixe puis fondu (mouvement réduit demandé au système).
    // Toute autre valeur : pas d'ouverture (essais automatiques).
    property string mode: "complete"
    readonly property bool animee: mode === "complete"
    property bool finie: mode !== "complete" && mode !== "reduite"
    readonly property bool enCours: !finie

    // Le dessin du logo : mêmes couleurs et hauteurs que l'icône (essais/fabriquer_icone.py), sur une grille de 120.
    // Ce ne sont pas les encres de Jetons.rayons, très proches : l'ouverture dessine l'icône, elle doit lui rester égale.
    readonly property var barres: [["#c9c9c1", 96], ["#e6d21a", 72], ["#1fb8cd", 52], ["#2fb344", 36], ["#d43fc0", 52], ["#e8452c", 72], ["#3a55e0", 96]]
    readonly property real grille: 120
    readonly property real petitCote: Math.min(width, height)

    // Délais en millisecondes. Total : 2,95 s. Aucune variation brusque de lumière :
    // le trait est fin, l'image qui s'ouvre est sombre, tout le reste est progressif.
    readonly property int debutTrait: 100
    readonly property int debutEcran: 600
    readonly property int debutBarres: 950
    readonly property int ecartBarres: 90
    readonly property int debutNom: 2000
    readonly property int debutFondu: 2550
    readonly property int dureeFondu: 400
    readonly property int tenueReduite: 1200      // mouvement réduit : le logo reste fixe ce temps-là
    // Courbe de sortie douce, celle de la maquette : cubic-bezier(.16, 1, .3, 1).
    readonly property var courbeSortie: [0.16, 1, 0.3, 1, 1, 1]

    // Élément qui avait le clavier avant l'ouverture : on le lui rend à la fin.
    property Item focusPrecedent: null

    function fermer() {
        if (finie) return
        finie = true
        if (focusPrecedent) focusPrecedent.forceActiveFocus()
    }

    anchors.fill: parent
    visible: enCours
    color: "#000000"

    Component.onCompleted: {
        if (!enCours) return
        focusPrecedent = Window.activeFocusItem
        forceActiveFocus()
    }

    // Une touche ou un clic passe l'ouverture, et ne sert à rien d'autre.
    Keys.onPressed: function (touche) { touche.accepted = true; fermer() }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.AllButtons
        hoverEnabled: true
        onPressed: ouverture.fermer()
        onWheel: function (molette) { molette.accepted = true }
    }

    // Fondu final sur l'accueil.
    SequentialAnimation {
        running: ouverture.enCours
        PauseAnimation { duration: ouverture.animee ? ouverture.debutFondu : ouverture.tenueReduite }
        NumberAnimation { target: ouverture; property: "opacity"; to: 0; duration: ouverture.dureeFondu; easing.type: Easing.InCubic }
        ScriptAction { script: ouverture.fermer() }
    }

    // --- L'image du téléviseur : elle s'ouvre depuis la ligne du milieu ---
    Rectangle {
        id: ecran
        anchors.fill: parent
        color: Jetons.surface
        property real ouvert: ouverture.animee ? 0 : 1
        transform: Scale { origin.y: ecran.height / 2; yScale: ecran.ouvert }
        SequentialAnimation {
            running: ouverture.animee
            PauseAnimation { duration: ouverture.debutEcran }
            NumberAnimation { target: ecran; property: "ouvert"; to: 1; duration: 450; easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.courbeSortie }
        }

        Column {
            anchors.centerIn: parent
            spacing: 0.05 * ouverture.petitCote

            // Seule exception aux angles vifs de l'habillage : le carré arrondi fait partie du logo.
            Rectangle {
                id: logo
                anchors.horizontalCenter: parent.horizontalCenter
                width: 0.38 * ouverture.petitCote
                height: width
                radius: 0.217 * width
                color: "#0b0b0b"
                border.width: 1
                border.color: Jetons.trait
                readonly property real pas: width / ouverture.grille     // une case de la grille du logo

                Repeater {
                    model: ouverture.barres
                    Rectangle {
                        id: barre
                        required property var modelData
                        required property int index
                        property real montee: ouverture.animee ? 0 : 1
                        // Sur la grille du logo : première barre à 12, une barre tous les 14, large de 12, pied à 108.
                        x: (12 + index * 14) * logo.pas
                        width: 12 * logo.pas
                        height: modelData[1] * logo.pas
                        y: 108 * logo.pas - height
                        color: modelData[0]
                        transform: Scale { origin.y: barre.height; yScale: barre.montee }
                        SequentialAnimation {
                            running: ouverture.animee
                            PauseAnimation { duration: ouverture.debutBarres + barre.index * ouverture.ecartBarres }
                            NumberAnimation { target: barre; property: "montee"; to: 1; duration: 500; easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.courbeSortie }
                        }
                    }
                }
            }

            // Le nom arrive une fois le M dessiné.
            Text {
                id: nom
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Mire"
                color: Jetons.texte
                font.family: Jetons.policeTitre
                // « taille » à part : l'interlettrage en dépend sans boucle de liaison (comme dans Titre.qml).
                readonly property real taille: 0.09 * ouverture.petitCote
                font.pixelSize: taille
                font.weight: 800
                font.variableAxes: ({ "wght": 800 })
                font.letterSpacing: -0.03 * taille
                opacity: ouverture.animee ? 0 : 1
                property real decalage: ouverture.animee ? 0.35 * taille : 0
                transform: Translate { y: nom.decalage }
                SequentialAnimation {
                    running: ouverture.animee
                    PauseAnimation { duration: ouverture.debutNom }
                    ParallelAnimation {
                        NumberAnimation { target: nom; property: "opacity"; to: 1; duration: 400; easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.courbeSortie }
                        NumberAnimation { target: nom; property: "decalage"; to: 0; duration: 400; easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.courbeSortie }
                    }
                }
            }
        }

        // Grain et lignes de balayage : calques fixes dont seule l'opacité change. Ils tiennent
        // pendant la montée des barres, puis s'effacent ; en mouvement réduit ils restent éteints.
        Item {
            id: voile
            anchors.fill: parent
            opacity: ouverture.animee ? 1 : 0
            Image { anchors.fill: parent; source: "../icone/grain.png"; fillMode: Image.Tile; opacity: 0.22 }
            Image { anchors.fill: parent; source: "../icone/balayage.png"; fillMode: Image.Tile; opacity: 0.55 }
            SequentialAnimation {
                running: ouverture.animee
                PauseAnimation { duration: 1890 }      // jusqu'à ce que la dernière barre soit presque en place
                NumberAnimation { target: voile; property: "opacity"; to: 0; duration: 410 }
            }
        }
    }

    // --- Le trait d'allumage : un point, qui s'étire en ligne, puis s'éteint sous l'image ---
    Rectangle {
        id: trait
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        height: Math.max(2, 0.0045 * ouverture.petitCote)
        color: Jetons.crete
        opacity: 0
        property real etendue: 0.006
        transform: Scale { origin.x: trait.width / 2; xScale: trait.etendue }
        SequentialAnimation {
            running: ouverture.animee
            PauseAnimation { duration: ouverture.debutTrait }
            NumberAnimation { target: trait; property: "opacity"; to: 1; duration: 150 }
            NumberAnimation { target: trait; property: "etendue"; to: 1; duration: 360; easing.type: Easing.BezierSpline; easing.bezierCurve: [0.7, 0, 0.2, 1, 1, 1] }
            NumberAnimation { target: trait; property: "opacity"; to: 0; duration: 340 }
        }
    }
}
