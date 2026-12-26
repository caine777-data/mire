// « Qui regarde ? » : le choix du profil, au lancement (dès qu'il y a deux profils) et depuis le bas de la colonne.
// Chaque profil a ses reprises, ses « vus » et sa file (voir profils.py). Quitter un profil enfant pour un
// profil d'adulte demande le code parental, s'il y en a un.
// Sous les profils : l'heure d'antenne et le film du soir. Ils se lisent, ils ne se choisissent pas.
// Elle attend dans « hote » la fenêtre principale (id « fenetre »), qui tient la liste des profils.
import QtQuick
import Mire

Rectangle {
    id: ecran
    required property var hote
    property bool ouvert: false
    property var enAttente: null      // profil choisi qui attend le code ; null : on choisit encore
    signal choisi(int identifiant)
    signal fermer()

    function demander(profil) {
        // D'un enfant vers un adulte seulement : un adulte ne tape pas son code pour rendre la main,
        // et deux enfants s'échangent la télécommande sans rien demander.
        if (hote.profilEnfant && !profil.enfant && bibliotheque.aUnCodeParental()) {
            enAttente = profil
            pave.vider()
            Qt.callLater(pave.prendreFocus)
        } else choisi(profil.id)
    }
    function prendreFocus() {
        if (!ouvert) return
        const rang = Math.max(0, hote.profils.findIndex(p => p.actif))
        const tuile = tuiles.itemAt(rang)
        if (tuile) tuile.forceActiveFocus()
    }
    onOuvertChanged: if (ouvert) { enAttente = null; minute = chaines.minute(); relireAntenne(); Qt.callLater(prendreFocus) }

    // --- Taille des cases : grandes à deux, elles se serrent pour qu'une famille nombreuse tienne sur une rangée ---
    readonly property real coteMax: 14 * Jetons.u
    readonly property real ecartCases: 1.4 * Jetons.u
    readonly property real cote: {
        const nombre = Math.max(1, hote.profils.length)
        return Math.min(coteMax, (width - 2 * hote.marge - (nombre - 1) * ecartCases) / nombre)
    }

    // --- L'antenne : la même heure et le même film du soir que l'accueil ---
    property real minute: chaines.minute()
    property var rendezVous: ({})             // voir chaines.rendezVous ; vide hors de ses heures
    property bool antenneEnAttente: false     // les chaînes se composent encore, au lancement
    // Aucun titre de film devant un enfant : on ne sait pas encore qui tient la télécommande.
    readonly property bool unEnfant: hote.profils.some(p => p.enfant)
    readonly property real debutAnnonceMin: 18 * 60     // comme chaines.DEBUT_ANNONCE_S
    function relireAntenne() {
        antenneEnAttente = !unEnfant && minute >= debutAnnonceMin && !chaines.antennePrete()
        rendezVous = unEnfant ? ({}) : chaines.rendezVous()
    }
    onUnEnfantChanged: if (ouvert) relireAntenne()
    Timer {
        interval: 1000; repeat: true
        running: ecran.ouvert
        onTriggered: {
            const avant = Math.floor(ecran.minute)
            ecran.minute = chaines.minute()
            if (Math.floor(ecran.minute) !== avant) ecran.relireAntenne()
        }
    }
    Connections { target: chaines; enabled: ecran.ouvert; function onChange() { ecran.relireAntenne() } }

    visible: ouvert
    color: Jetons.fond
    Accessible.role: Accessible.Dialog
    Accessible.name: qsTr("Qui regarde ?")
    // Avale clics, survol et molette : ce qui est dessous ne doit pas réagir.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true; onWheel: wheel => wheel.accepted = true }

    Barres { anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; height: 0.55 * Jetons.u }

    // ---------- Le choix ----------
    Column {
        visible: ecran.enAttente === null
        anchors.centerIn: parent
        spacing: 2.6 * Jetons.u
        Titre { anchors.horizontalCenter: parent.horizontalCenter; text: qsTr("Qui regarde ?"); taille: 2.6 * Jetons.u }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: ecran.ecartCases
            Repeater {
                id: tuiles
                model: ecran.hote.profils
                Rectangle {
                    id: tuile
                    required property var modelData
                    required property int index
                    width: ecran.cote
                    height: pastille.height + 6.4 * Jetons.u      // sous la pastille : le nom, puis « En cours » ou « Enfant »
                    color: survol.hovered || activeFocus ? Jetons.surface2 : Jetons.surface
                    border.width: activeFocus ? 0.2 * Jetons.u : 1
                    border.color: activeFocus ? Jetons.crete : Jetons.trait
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: [modelData.nom, modelData.enfant ? qsTr("profil enfant") : "", modelData.actif ? qsTr("en cours", "profil") : ""].filter(Boolean).join(", ")
                    Accessible.onPressAction: ecran.demander(modelData)
                    Rectangle {
                        id: pastille
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 1.3 * Jetons.u }
                        width: 0.62 * ecran.cote; height: width
                        // Pas d'encre : chacune nomme un rayon, un profil « cyan » se lirait « Séries ».
                        color: Jetons.surface2
                        Titre { anchors.centerIn: parent; text: tuile.modelData.nom.charAt(0).toUpperCase(); color: Jetons.crete; taille: 0.48 * pastille.width; Accessible.ignored: true }
                    }
                    Texte {
                        anchors { top: pastille.bottom; topMargin: 0.9 * Jetons.u; left: parent.left; right: parent.right; margins: 0.5 * Jetons.u }
                        horizontalAlignment: Text.AlignHCenter
                        taille: Math.min(1.2 * Jetons.u, 0.13 * ecran.cote)
                        text: tuile.modelData.nom; graisse: tuile.modelData.actif ? 700 : 500
                        Accessible.ignored: true
                    }
                    // Profil enfant : un filet de mire sous la pastille. Il dit « profil restreint » sans prendre une encre à un rayon.
                    Barres {
                        visible: tuile.modelData.enfant
                        anchors { top: pastille.bottom; horizontalCenter: parent.horizontalCenter }
                        width: pastille.width; height: 0.25 * Jetons.u
                    }
                    Texte {
                        anchors { bottom: parent.bottom; bottomMargin: 0.7 * Jetons.u; horizontalCenter: parent.horizontalCenter }
                        visible: text !== ""
                        color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.9) * Jetons.u
                        text: tuile.modelData.actif ? qsTr("En cours") : tuile.modelData.enfant ? qsTr("Enfant") : ""
                        Accessible.ignored: true
                    }
                    HoverHandler { id: survol; cursorShape: Qt.PointingHandCursor }
                    TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: ecran.demander(tuile.modelData) }      // saisie : voir Bouton.qml
                    Keys.onReturnPressed: ecran.demander(modelData)
                    Keys.onEnterPressed: ecran.demander(modelData)
                    Keys.onLeftPressed: if (index > 0) tuiles.itemAt(index - 1).forceActiveFocus()
                    Keys.onRightPressed: if (index < tuiles.count - 1) tuiles.itemAt(index + 1).forceActiveFocus()
                    // Haut et bas sont pris : le focus ne doit pas glisser vers l'interface restée dessous.
                    Keys.onUpPressed: {}
                    Keys.onDownPressed: {}
                }
            }
        }
        // Hauteur fixe, avec ou sans film : les cases ne bougent pas quand l'annonce arrive ou s'efface. Pendant que les
        // chaînes se composent, la ligne attend entière : l'heure seule se décalerait à l'arrivée du film.
        Row {
            id: antenne
            readonly property real largeurMaxFilm: 36 * Jetons.u
            anchors.horizontalCenter: parent.horizontalCenter
            height: 5.3 * Jetons.u      // les trois lignes du film ; un élément caché n'a plus de hauteur, on ne peut pas la lui demander
            spacing: 2.4 * Jetons.u
            opacity: ecran.antenneEnAttente ? 0 : 1
            Titre {
                anchors.verticalCenter: parent.verticalCenter
                text: Jetons.heureCourte(ecran.minute); taille: 3 * Jetons.u; graisse: 800; color: Jetons.crete
                font.features: ({ "tnum": 1 })
                Accessible.name: Jetons.heureDite(ecran.minute)
            }
            Item {
                visible: ecran.rendezVous.titre !== undefined
                width: filet.width + Jetons.u + textesSoir.width
                height: parent.height
                Accessible.role: Accessible.StaticText
                Accessible.name: [ecran.rendezVous.surtitre, ecran.rendezVous.titre, ecran.rendezVous.detail].filter(Boolean).join(". ")
                // Filet à l'encre des Films : le rendez-vous est toujours un film.
                Rectangle { id: filet; width: 0.3 * Jetons.u; height: parent.height; color: Jetons.rayon("Films").encre }
                Column {
                    id: textesSoir
                    x: filet.width + Jetons.u
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 0.25 * Jetons.u
                    Texte { width: Math.min(implicitWidth, antenne.largeurMaxFilm); text: ecran.rendezVous.surtitre || ""; color: Jetons.texte2; Accessible.ignored: true }
                    Titre { width: Math.min(implicitWidth, antenne.largeurMaxFilm); elide: Text.ElideRight; text: ecran.rendezVous.titre || ""; taille: 1.4 * Jetons.u; Accessible.ignored: true }
                    Texte { width: Math.min(implicitWidth, antenne.largeurMaxFilm); text: ecran.rendezVous.detail || ""; color: Jetons.texte2; Accessible.ignored: true }
                }
            }
        }
        Texte {
            anchors.horizontalCenter: parent.horizontalCenter
            color: Jetons.texte2
            text: Jetons.canape ? qsTr("OK : choisir · Retour : rester sur le profil en cours") : qsTr("Entrée : choisir · Échap : rester sur le profil en cours")
        }
    }

    // ---------- Le code, pour quitter un profil enfant ----------
    PaveCode {
        id: pave
        visible: ecran.enAttente !== null
        anchors.centerIn: parent
        invite: ecran.enAttente ? Jetons.phrase(qsTr("Code parental, pour passer à %1"), ecran.enAttente.nom) : ""
        onComplet: code => {
            if (bibliotheque.codeParentalJuste(code)) { ecran.choisi(ecran.enAttente.id); return }
            // Après plusieurs codes faux, le pavé se ferme un moment (voir profils.GardeDuCode).
            const attente = bibliotheque.attenteCodeParental()
            refuser(attente <= 0 ? qsTr("Ce n'est pas le bon code.")
                    : attente >= 60 ? Jetons.phrase(qsTr("Trop de codes faux. Nouvel essai possible dans %1 min."), Math.ceil(attente / 60))
                    : Jetons.phrase(qsTr("Trop de codes faux. Nouvel essai possible dans %1 s."), attente))
        }
        onAbandon: { ecran.enAttente = null; Qt.callLater(ecran.prendreFocus) }
    }
}
