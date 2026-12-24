// Mire ronde : l'écran de fin des programmes, dessiné comme les mires à cercle de la télévision.
// Une grille, des créneaux au bord, et un cercle qui porte de haut en bas : le titre, un damier, les sept encres
// des rayons, l'heure sur la croix de centrage, les traits de netteté, l'échelle de gris, la phrase et la marque.
// Le dessin est fixe : il est peint une fois dans un Canvas, seul moyen simple de le rogner en cercle.
// Les textes et les boutons sont posés par-dessus et gardent leur plein éclat quand le dessin est baissé.
// Les boutons se déclarent en enfants : ils se rangent sous le cercle. Validée sur maquette (2026-12-15).
import QtQuick

Item {
    id: mire
    property string titre
    property string phrase
    // Part de son éclat que garde le dessin : à l'heure du coucher, une mire pleine éclairerait la pièce.
    property real eclat: 1
    default property alias actions: rangeeActions.data

    // --- Géométrie : tout se mesure en rangées du cercle, pour suivre la taille de la fenêtre ---
    readonly property int rangees: 16
    readonly property real diametre: Math.min(0.74 * height, 0.6 * width)
    readonly property real pas: diametre / rangees
    readonly property real centreX: width / 2
    readonly property real centreY: 0.445 * height           // un peu au-dessus du milieu : les boutons tiennent dessous
    readonly property real hautCercle: centreY - diametre / 2
    readonly property real maille: 1.2 * pas                 // pas de la grille de fond et des créneaux
    // Rangée où commence chaque bande du cercle, et sa hauteur en rangées.
    readonly property var bandes: ({ titre: [0, 2], damier: [2, 1], encres: [3, 4], heure: [7, 2], nettete: [9, 2],
                                     gris: [11, 2], phrase: [13, 1], marque: [14, 2] })
    readonly property int casesDuDamier: 16
    readonly property int paliersDeGris: 11                  // comme MireService
    readonly property var pasDesTraits: [0.64, 0.4, 0.24, 0.16, 0.1]   // en rangées : de plus en plus fins
    readonly property real opaciteCanape: 0.7                // comme MireService : à trois mètres, le soir, le plein éclat éblouit
    readonly property color clair: Jetons.rayons[0].encre
    readonly property color filetGrille: Qt.lighter(Jetons.trait, 1.6)   // le filet des cartes est trop sombre une fois l'éclat baissé

    // L'heure d'antenne, celle des chaînes et de l'accueil. Relue souvent : la mire ne reste qu'une minute.
    property real minute: chaines.minute()
    readonly property string heure: String(Math.floor(minute / 60) % 24).padStart(2, "0") + ":" + String(Math.floor(minute) % 60).padStart(2, "0")
    Timer { interval: 5000; repeat: true; running: mire.visible; triggeredOnStart: true; onTriggered: mire.minute = chaines.minute() }

    Accessible.role: Accessible.Grouping
    Accessible.name: titre

    function haut(bande) { return hautCercle + bandes[bande][0] * pas }
    function hauteur(bande) { return bandes[bande][1] * pas }

    Canvas {
        id: dessin
        anchors.fill: parent
        opacity: (Jetons.canape ? mire.opaciteCanape : 1) * mire.eclat
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            const large = width, hauteurTotale = height, m = mire.maille, d = mire.diametre, p = mire.pas
            const gauche = mire.centreX - d / 2, noir = "#000000", clair = String(mire.clair), crete = String(Jetons.crete)
            c.reset()
            c.fillStyle = String(Jetons.surface)
            c.fillRect(0, 0, large, hauteurTotale)
            // Grille, centrée pour que le cercle tombe sur ses lignes.
            c.strokeStyle = String(mire.filetGrille)
            c.lineWidth = Math.max(1, p / 25)
            c.beginPath()
            for (let x = mire.centreX % m; x <= large; x += m) { c.moveTo(x, 0); c.lineTo(x, hauteurTotale) }
            for (let y = mire.centreY % m; y <= hauteurTotale; y += m) { c.moveTo(0, y); c.lineTo(large, y) }
            c.stroke()
            // Créneaux du bord, noir et clair alternés : sur une vraie mire, ils montrent si l'image est rognée.
            for (let x = mire.centreX % m - m, rang = 0; x < large; x += m, rang++) {
                c.fillStyle = rang % 2 ? clair : noir
                c.fillRect(x, 0, m, m / 2)
                c.fillRect(x, hauteurTotale - m / 2, m, m / 2)
            }
            for (let y = mire.centreY % m - m, rang = 0; y < hauteurTotale; y += m, rang++) {
                c.fillStyle = rang % 2 ? noir : clair
                c.fillRect(0, y, m / 2, m)
                c.fillRect(large - m / 2, y, m / 2, m)
            }

            c.save()
            c.beginPath()
            c.arc(mire.centreX, mire.centreY, d / 2, 0, 2 * Math.PI)
            c.clip()
            function bande(nom, couleur) {
                c.fillStyle = couleur
                c.fillRect(gauche, mire.haut(nom), d, mire.hauteur(nom) + 1)
            }
            bande("titre", clair)
            bande("damier", noir)
            c.fillStyle = clair
            for (let rang = 1; rang < mire.casesDuDamier; rang += 2)
                c.fillRect(gauche + rang * d / mire.casesDuDamier, mire.haut("damier"), d / mire.casesDuDamier, p)
            bande("encres", noir)
            const encres = Jetons.rayons
            for (let rang = 0; rang < encres.length; rang++) {
                c.fillStyle = String(encres[rang].encre)
                c.fillRect(gauche + rang * d / encres.length, mire.haut("encres"), d / encres.length + 1, mire.hauteur("encres"))
            }
            // Bande centrale : la croix de centrage. L'heure se pose dessus.
            bande("heure", noir)
            c.strokeStyle = crete
            c.lineWidth = Math.max(1, p / 25)
            c.beginPath()
            c.moveTo(gauche, mire.centreY); c.lineTo(gauche + d, mire.centreY)
            c.moveTo(mire.centreX, mire.haut("heure")); c.lineTo(mire.centreX, mire.haut("heure") + mire.hauteur("heure"))
            c.stroke()
            // Traits de netteté : cinq blocs, du plus large au plus fin.
            bande("nettete", noir)
            c.fillStyle = clair
            const marge = 0.8 * p, bloc = (d - 2 * marge) / mire.pasDesTraits.length
            for (let rang = 0; rang < mire.pasDesTraits.length; rang++) {
                const ecart = mire.pasDesTraits[rang] * p, debut = gauche + marge + rang * bloc
                for (let x = debut; x < debut + bloc - 0.25 * p; x += ecart)
                    c.fillRect(x, mire.haut("nettete"), ecart / 2, mire.hauteur("nettete"))
            }
            // Échelle de gris : du noir au blanc.
            bande("gris", noir)
            for (let palier = 0; palier < mire.paliersDeGris; palier++) {
                const gris = Math.round(255 * palier / (mire.paliersDeGris - 1))
                c.fillStyle = "rgb(" + gris + "," + gris + "," + gris + ")"
                c.fillRect(gauche + palier * d / mire.paliersDeGris, mire.haut("gris"), d / mire.paliersDeGris + 1, mire.hauteur("gris"))
            }
            bande("phrase", noir)
            bande("marque", clair)
            c.restore()
            c.strokeStyle = crete
            c.lineWidth = Math.max(2, p / 12)
            c.beginPath()
            c.arc(mire.centreX, mire.centreY, d / 2, 0, 2 * Math.PI)
            c.stroke()
        }
    }

    // --- Ce qui se lit : toujours à plein éclat, sur fond noir ---
    component Cartouche: Rectangle {
        color: "black"
        x: mire.centreX - width / 2
    }
    Cartouche {
        y: mire.haut("titre") + 0.64 * mire.pas
        width: titreMire.implicitWidth + 1.6 * mire.pas; height: 1.12 * mire.pas
        Titre { id: titreMire; anchors.centerIn: parent; text: mire.titre; color: Jetons.crete; taille: 0.54 * mire.pas; Accessible.ignored: true }
    }
    Cartouche {
        y: mire.haut("heure") + 0.28 * mire.pas
        width: horloge.implicitWidth + 1.2 * mire.pas; height: mire.hauteur("heure") - 0.56 * mire.pas
        Titre { id: horloge; anchors.centerIn: parent; text: mire.heure; color: Jetons.crete; taille: 0.92 * mire.pas; font.features: ({ "tnum": 1 }) }
    }
    Texte {
        x: mire.centreX - width / 2; y: mire.haut("phrase"); height: mire.hauteur("phrase")
        // La bande de la phrase est une corde du cercle, plus courte que son diamètre.
        width: 0.74 * mire.diametre
        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        // Une seule ligne tient dans la bande : une phrase plus longue s'y écrit un peu plus petit.
        fontSizeMode: Text.HorizontalFit; minimumPixelSize: 0.3 * mire.pas
        color: Jetons.crete; taille: 0.44 * mire.pas
        text: mire.phrase
    }
    Cartouche {
        y: mire.haut("marque") + 0.24 * mire.pas
        width: marque.implicitWidth + 1.2 * mire.pas; height: 0.8 * mire.pas
        Titre { id: marque; anchors.centerIn: parent; text: "Mire"; color: Jetons.crete; taille: 0.44 * mire.pas; Accessible.ignored: true }
    }

    // Les boutons, sous le cercle, sur un fond plein qui les détache de la grille.
    Rectangle {
        x: mire.centreX - width / 2
        y: mire.hautCercle + mire.diametre + (mire.height - mire.hautCercle - mire.diametre - height) / 2
        width: rangeeActions.width + 2.4 * Jetons.u; height: rangeeActions.height + 2 * Jetons.u
        color: Jetons.fond
        Row {
            id: rangeeActions
            anchors.centerIn: parent
            spacing: 0.8 * Jetons.u
        }
    }
}
