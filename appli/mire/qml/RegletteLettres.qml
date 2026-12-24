// Réglette des lettres, à droite de la grille d'un rayon trié par titre (audit designer 0.65, I10) : « # » puis A à Z,
// les lettres sans titre éteintes. Un clic saute à la première carte de la lettre. En Canapé, Droite depuis la dernière
// colonne de la grille y entre : Haut et Bas changent de lettre et la grille suit en direct, OK ou Gauche y descendent,
// Retour revient à la carte de départ. À 3 000 films, « V » demandait des centaines d'appuis.
import QtQuick

Item {
    id: reglette
    required property GridView grille
    property var lettres: []                  // [{lettre, rang}] de la bibliothèque (voir tri.premiers_rangs)
    readonly property var toutes: ["#"].concat("ABCDEFGHIJKLMNOPQRSTUVWXYZ".split(""))
    property int rangDepart: -1               // carte choisie avant d'entrer : Retour y revient
    signal sortir()                           // rendre le focus à la grille

    // Lettre de la carte choisie dans la grille : la dernière dont la première carte est à ce rang ou avant.
    readonly property string courante: {
        let resultat = ""
        for (const l of lettres) if (l.rang <= grille.currentIndex) resultat = l.lettre
        return resultat
    }
    function rangDe(lettre) { const l = lettres.find(x => x.lettre === lettre); return l ? l.rang : -1 }
    function aller(lettre) {
        const rang = rangDe(lettre)
        if (rang < 0) return
        grille.currentIndex = rang
        grille.positionViewAtIndex(rang, GridView.Beginning)
    }
    // Haut et Bas sautent les lettres sans titre : sinon un appui sur deux ne ferait rien.
    function voisine(pas) {
        const presentes = lettres.map(l => l.lettre)
        const ici = presentes.indexOf(courante)
        const cible = presentes[Math.max(0, Math.min(presentes.length - 1, ici + pas))]
        if (cible) aller(cible)
    }
    function entrer() { rangDepart = grille.currentIndex; forceActiveFocus() }

    width: (Jetons.canape ? 2 : 1.7) * Jetons.u
    activeFocusOnTab: false
    Accessible.role: Accessible.List
    Accessible.name: qsTr("Aller à une lettre")

    // Retour et Échap passent ici avant les raccourcis de la fenêtre (qui ramèneraient à la colonne des rayons).
    Keys.onShortcutOverride: event => { if (event.key === Qt.Key_Escape || event.key === Qt.Key_Backspace) event.accepted = true }
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Up) voisine(-1)
        else if (event.key === Qt.Key_Down) voisine(1)
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Left) reglette.sortir()
        else if (event.key === Qt.Key_Escape || event.key === Qt.Key_Backspace) {
            if (rangDepart >= 0) { grille.currentIndex = rangDepart; grille.positionViewAtIndex(rangDepart, GridView.Contain) }
            reglette.sortir()
        } else return
        event.accepted = true
    }

    Column {
        anchors.fill: parent
        Repeater {
            model: reglette.toutes
            Item {
                id: case_
                required property string modelData
                readonly property bool presente: reglette.rangDe(modelData) >= 0
                readonly property bool ici: modelData === reglette.courante
                width: reglette.width
                height: reglette.height / reglette.toutes.length
                Accessible.role: Accessible.Button
                Accessible.name: modelData === "#" ? qsTr("Chiffres et signes") : modelData
                Accessible.ignored: !presente
                Accessible.onPressAction: reglette.aller(modelData)
                Rectangle {
                    anchors.centerIn: parent
                    visible: case_.ici
                    width: parent.width * 0.85; height: Math.min(parent.height, lettre.implicitHeight + 0.2 * Jetons.u)
                    color: Jetons.crete
                }
                Texte {
                    id: lettre
                    Accessible.ignored: true
                    anchors.centerIn: parent
                    text: case_.modelData
                    taille: (Jetons.canape ? 0.75 : 0.8) * Jetons.u
                    graisse: 700
                    color: case_.ici ? Jetons.fond : case_.presente ? Jetons.texte2 : Jetons.trait
                }
                HoverHandler { enabled: case_.presente; cursorShape: Qt.PointingHandCursor }
                TapHandler { enabled: case_.presente; onTapped: reglette.aller(case_.modelData) }
            }
        }
    }
    // Focus en Canapé : un filet blanc autour, et la lettre en grand à gauche, lisible depuis le canapé.
    Rectangle {
        visible: reglette.activeFocus
        anchors { fill: parent; margins: -0.35 * Jetons.u }
        color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete
    }
    Rectangle {
        visible: reglette.activeFocus && reglette.courante !== ""
        anchors { right: parent.left; rightMargin: 1.5 * Jetons.u; verticalCenter: parent.verticalCenter }
        width: 6 * Jetons.u; height: width
        color: Jetons.fond; border.width: 1; border.color: Jetons.crete
        Titre { anchors.centerIn: parent; text: reglette.courante; taille: 3.6 * Jetons.u; color: Jetons.crete; Accessible.ignored: true }
    }
}
