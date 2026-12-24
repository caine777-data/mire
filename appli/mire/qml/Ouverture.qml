// Ouverture « L'allumage du poste » : un téléviseur à tube qui chauffe. Un point blanc,
// une ligne, l'image qui s'ouvre, puis les sept barres qui montent jusqu'à dessiner le M.
// Jouée une fois au lancement, la même au bureau et en mode canapé. Un clic ou une touche la passe.
// Les mesures suivent le petit côté de la fenêtre ; les délais sont ceux de la maquette validée.
//
// Elle joue PENDANT que Mire se construit (voir allumage.py) : le fil d'interface est alors occupé deux secondes
// d'affilée. Tout mouvement est donc un « Animator », que le fil de rendu mène seul (une NumberAnimation se figerait),
// et tous partent ensemble, leur retard compris dans leur courbe (voir « apres ») : dans une suite, un OpacityAnimator
// qui commence pendant que le fil d'interface est occupé ne fait rien. essais/test_allumage.py vérifie les deux.
// Un Animator ne sait étirer que dans les deux sens à la fois : ce qui s'étire dans un seul sens (le trait, l'image,
// les barres) sort en glissant de derrière un bord, ce qui donne le même dessin pour un aplat.
import QtQuick

Rectangle {
    id: ouverture

    // "complete" : l'animation entière. "reduite" : logo fixe puis fondu (mouvement réduit demandé au système).
    // "fichier" : Mire est lancée pour lire un fichier, dont le nom s'affiche seul jusqu'à ce que le film prenne la place.
    // Toute autre valeur : pas d'ouverture (essais automatiques).
    property string mode: "complete"
    readonly property bool animee: mode === "complete"
    readonly property bool pourUnFichier: mode === "fichier"
    property string fichier: ""         // le nom à afficher dans ce cas
    property bool finie: !["complete", "reduite", "fichier"].includes(mode)
    readonly property bool enCours: !finie

    // Posés par allumage.py. « lancee » : la fenêtre est à l'écran, l'animation peut partir. « dessinFini » : elle a
    // joué debutFondu millisecondes. « interfacePrete » : l'accueil est dessiné dessous ; avant, le logo reste en place
    // au lieu de se fondre sur du vide.
    property bool lancee: false
    property bool dessinFini: false
    property bool interfacePrete: false
    // L'accueil est à l'utilisateur : fondu achevé, ou ouverture passée d'une touche.
    signal terminee()

    // Le dessin du logo : mêmes couleurs et hauteurs que l'icône (essais/fabriquer_icone.py), sur une grille de 120.
    // Ce ne sont pas les encres de Jetons.rayons, très proches : l'ouverture dessine l'icône, elle doit lui rester égale.
    readonly property var barres: [["#c9c9c1", 96], ["#e6d21a", 72], ["#1fb8cd", 52], ["#2fb344", 36], ["#d43fc0", 52], ["#e8452c", 72], ["#3a55e0", 96]]
    readonly property real grille: 120
    readonly property real petitCote: Math.min(width, height)
    // Le milieu de l'écran en pixels entiers : les deux moitiés de l'image s'y rejoignent sans couture.
    readonly property int milieu: Math.floor(height / 2)

    // Délais en millisecondes. Total : 2,95 s. Aucune variation brusque de lumière :
    // le trait est fin, l'image qui s'ouvre est sombre, tout le reste est progressif.
    readonly property int debutTrait: 100
    readonly property int dureePoint: 150           // le point apparaît
    readonly property int dureeEtirement: 360       // puis s'étire
    readonly property int dureeExtinction: 340      // puis s'éteint
    readonly property int debutEcran: 600
    readonly property int dureeEcran: 450
    readonly property int debutBarres: 950
    readonly property int ecartBarres: 90
    readonly property int dureeBarre: 500
    readonly property int debutEclaircie: 1890      // la dernière barre est presque en place : grain et balayage s'effacent
    readonly property int dureeEclaircie: 410
    readonly property int debutNom: 2000
    readonly property int dureeNom: 400
    readonly property int debutFondu: animee ? 2550 : pourUnFichier ? 0 : 1200      // mouvement réduit : le logo reste fixe ce temps-là
    // Plus rien ne bouge jusqu'au fondu : une image longue à dessiner ne se verra pas (voir allumage.Retenue).
    readonly property int debutImmobile: animee ? debutNom + dureeNom : 0
    readonly property int dureeFondu: 400
    // Courbe de sortie douce, celle de la maquette : cubic-bezier(.16, 1, .3, 1).
    readonly property var courbeSortie: [0.16, 1, 0.3, 1]
    readonly property var courbeEtirement: [0.7, 0, 0.2, 1]
    readonly property var droite: [1 / 3, 1 / 3, 2 / 3, 2 / 3]
    // La courbe d'un mouvement qui dure « duree » après « delai », à jouer en delai + duree : un plat, puis la courbe
    // (x1, y1, x2, y2) resserrée dans le temps qui reste.
    function apres(delai, duree, courbe) {
        const plat = delai / (delai + duree), reste = 1 - plat
        return [plat / 3, 0, 2 * plat / 3, 0, plat, 0,
                plat + reste * courbe[0], courbe[1], plat + reste * courbe[2], courbe[3], 1, 1]
    }

    // Élément qui avait le clavier avant l'ouverture : on le lui rend à la fin.
    property Item focusPrecedent: null

    // Une fois l'interface construite (Principal.qml) : l'ouverture passe devant elle et prend le clavier.
    function couvrir(scene) {
        if (!enCours) return
        parent = scene
        focusPrecedent = Window.activeFocusItem
        forceActiveFocus()
    }
    function fermer() {
        if (finie) return
        finie = true
        if (focusPrecedent) focusPrecedent.forceActiveFocus()
        terminee()
    }

    anchors.fill: parent
    z: 20        // par-dessus tout, sauf l'aide des raccourcis
    visible: enCours
    color: "#000000"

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
    OpacityAnimator {
        target: ouverture
        running: ouverture.enCours && ouverture.dessinFini && ouverture.interfacePrete
        from: 1; to: 0
        duration: ouverture.dureeFondu
        easing.type: Easing.InCubic
        onFinished: ouverture.fermer()
    }

    // --- L'image du téléviseur : elle s'ouvre depuis la ligne du milieu ---
    // Deux moitiés, chacune coupée au milieu de l'écran, d'où leur contenu sort en glissant. « haut » et « bas » :
    // ce que le dessin occupe de part et d'autre du milieu, donc la distance à parcourir pour en sortir en entier.
    component EnDeuxMoities: Item {
        id: image
        property Component contenu
        property real haut: ouverture.milieu
        property real bas: height - ouverture.milieu
        anchors.fill: parent
        Repeater {
            model: 2      // 0 : la moitié du haut ; 1 : celle du bas
            Item {
                id: moitie
                required property int index
                y: index * ouverture.milieu
                width: image.width
                height: index === 0 ? ouverture.milieu : image.height - ouverture.milieu
                clip: true
                Item {
                    id: glissiere
                    readonly property real enPlace: -moitie.index * ouverture.milieu
                    width: image.width
                    height: image.height
                    y: ouverture.animee ? enPlace + (moitie.index === 0 ? image.haut : -image.bas) : enPlace
                    Loader { anchors.fill: parent; sourceComponent: image.contenu }
                    YAnimator {
                        target: glissiere; to: glissiere.enPlace
                        running: ouverture.animee && ouverture.lancee
                        duration: ouverture.debutEcran + ouverture.dureeEcran
                        easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.apres(ouverture.debutEcran, ouverture.dureeEcran, ouverture.courbeSortie)
                    }
                }
            }
        }
    }

    EnDeuxMoities { visible: !ouverture.pourUnFichier; contenu: Rectangle { color: Jetons.surface } }
    EnDeuxMoities {
        visible: !ouverture.pourUnFichier
        readonly property real sommet: colonne.y + logo.y
        haut: ouverture.milieu - sommet
        bas: sommet + logo.height - ouverture.milieu
        contenu: Item {
            // Seule exception aux angles vifs de l'habillage : le carré arrondi fait partie du logo.
            Rectangle {
                x: colonne.x + logo.x
                y: colonne.y + logo.y
                width: logo.width
                height: logo.height
                radius: 0.217 * width
                color: "#0b0b0b"
                border.width: 1
                border.color: Jetons.trait
            }
        }
    }

    // Deux lignes fixes : le fil d'interface est occupé, rien ne bougerait. Le film arrive dès qu'il se libère.
    Column {
        visible: ouverture.pourUnFichier
        anchors.centerIn: parent
        width: 0.7 * ouverture.width
        spacing: 0.6 * Jetons.u
        Texte { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Jetons.texte2; text: qsTr("Mire ouvre") }
        Texte { width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle; taille: 1.4 * Jetons.u; graisse: 600; text: ouverture.fichier }
    }

    Column {
        id: colonne
        visible: !ouverture.pourUnFichier
        anchors.centerIn: parent
        spacing: 0.05 * ouverture.petitCote

        Item {
            id: logo
            anchors.horizontalCenter: parent.horizontalCenter
            width: 0.38 * ouverture.petitCote
            height: width
            readonly property real pas: width / ouverture.grille     // une case de la grille du logo

            Repeater {
                model: ouverture.barres
                // Le cadre coupe au pied de la barre, d'où elle sort en montant.
                Item {
                    id: cadre
                    required property var modelData
                    required property int index
                    // Sur la grille du logo : première barre à 12, une barre tous les 14, large de 12, pied à 108.
                    x: (12 + index * 14) * logo.pas
                    width: 12 * logo.pas
                    height: modelData[1] * logo.pas
                    y: 108 * logo.pas - height
                    clip: ouverture.animee
                    Rectangle {
                        id: barre
                        width: cadre.width
                        height: cadre.height
                        y: ouverture.animee ? height : 0
                        color: cadre.modelData[0]
                        readonly property int debut: ouverture.debutBarres + cadre.index * ouverture.ecartBarres
                        YAnimator {
                            target: barre; to: 0
                            running: ouverture.animee && ouverture.lancee
                            duration: barre.debut + ouverture.dureeBarre
                            easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.apres(barre.debut, ouverture.dureeBarre, ouverture.courbeSortie)
                        }
                    }
                }
            }
        }

        // Le nom arrive une fois le M dessiné.
        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            width: nom.width
            height: nom.height
            Text {
                id: nom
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
                y: ouverture.animee ? 0.35 * taille : 0
                readonly property var courbe: ouverture.apres(ouverture.debutNom, ouverture.dureeNom, ouverture.courbeSortie)
                OpacityAnimator {
                    target: nom; to: 1
                    running: ouverture.animee && ouverture.lancee
                    duration: ouverture.debutNom + ouverture.dureeNom
                    easing.type: Easing.BezierSpline; easing.bezierCurve: nom.courbe
                }
                YAnimator {
                    target: nom; to: 0
                    running: ouverture.animee && ouverture.lancee
                    duration: ouverture.debutNom + ouverture.dureeNom
                    easing.type: Easing.BezierSpline; easing.bezierCurve: nom.courbe
                }
            }
        }
    }

    // Grain et lignes de balayage : calques fixes dont seule l'opacité change. Ils tiennent
    // pendant la montée des barres, puis s'effacent ; en mouvement réduit ils restent éteints.
    EnDeuxMoities {
        id: voile
        opacity: ouverture.animee ? 1 : 0
        contenu: Item {
            Image { anchors.fill: parent; source: "../icone/grain.png"; fillMode: Image.Tile; opacity: 0.22 }
            Image { anchors.fill: parent; source: "../icone/balayage.png"; fillMode: Image.Tile; opacity: 0.55 }
        }
        OpacityAnimator {
            target: voile; to: 0
            running: ouverture.animee && ouverture.lancee
            duration: ouverture.debutEclaircie + ouverture.dureeEclaircie
            easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.apres(ouverture.debutEclaircie, ouverture.dureeEclaircie, ouverture.droite)
        }
    }

    // --- Le trait d'allumage : un point, qui s'étire en ligne, puis s'éteint sous l'image ---
    // Deux demi-traits, chacun coupé au milieu, d'où il sort vers son bord.
    Item {
        id: trait
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        height: Math.max(2, 0.0045 * ouverture.petitCote)
        opacity: 0
        readonly property real point: 0.006          // part de la largeur occupée par le point de départ
        readonly property int demi: Math.floor(width / 2)
        readonly property int debutEtirement: ouverture.debutTrait + ouverture.dureePoint
        readonly property int debutExtinction: debutEtirement + ouverture.dureeEtirement
        // L'apparition est ici, l'extinction dans « lueur » : un Animator ne fait qu'un aller.
        OpacityAnimator {
            target: trait; to: 1
            running: ouverture.animee && ouverture.lancee
            duration: trait.debutEtirement
            easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.apres(ouverture.debutTrait, ouverture.dureePoint, ouverture.droite)
        }
        OpacityAnimator {
            target: lueur; to: 0
            running: ouverture.animee && ouverture.lancee
            duration: trait.debutExtinction + ouverture.dureeExtinction
            easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.apres(trait.debutExtinction, ouverture.dureeExtinction, ouverture.droite)
        }
        Item {
            id: lueur
            anchors.fill: parent
            Repeater {
                model: 2      // 0 : à gauche ; 1 : à droite
                Item {
                    id: demiTrait
                    required property int index
                    x: index * trait.demi
                    width: index === 0 ? trait.demi : trait.width - trait.demi
                    height: trait.height
                    clip: true
                    Rectangle {
                        id: filet
                        width: demiTrait.width
                        height: trait.height
                        color: Jetons.crete
                        x: (demiTrait.index === 0 ? 1 : -1) * width * (1 - trait.point)
                        XAnimator {
                            target: filet; to: 0
                            running: ouverture.animee && ouverture.lancee
                            duration: trait.debutExtinction
                            easing.type: Easing.BezierSpline; easing.bezierCurve: ouverture.apres(trait.debutEtirement, ouverture.dureeEtirement, ouverture.courbeEtirement)
                        }
                    }
                }
            }
        }
    }
}
