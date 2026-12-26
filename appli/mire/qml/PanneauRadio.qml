// Panneau « Ajouter une radio » : un seul champ, pour le nom d'une station (cherché dans l'annuaire libre
// Radio Browser) ou pour l'adresse d'un flux collée à la main. Il ne fait que demander à « radios » (voir radios.py).
import QtQuick
import QtQuick.Controls

Rectangle {
    id: panneau
    required property var hote           // la fenêtre principale : elle porte la règle de focus (voir Navigation.qml)
    // Canapé : le panneau tient la télécommande. Les raccourcis de la page se taisent (voileOuvert, dans Principal.qml).
    readonly property bool enMain: Jetons.canape && visible
    property bool attente: false
    property var stations: []            // [{ nom, adresse, precision }]
    property string message: ""
    readonly property bool adresseSaisie: radios.estUneAdresse(champ.text)

    function ouvrir() {
        visible = true
        champ.text = ""
        nomSaisi.text = ""
        stations = []
        message = ""
        champ.forceActiveFocus()
    }
    signal ferme()                       // en Canapé, la fenêtre rend le focus à ce qui avait ouvert le panneau
    function fermer() { visible = false; ferme(); if (!Jetons.canape) Qt.callLater(lacherLeFocus) }
    // Un panneau caché qui garde le focus avalerait Échap et les flèches.
    function lacherLeFocus() { if (!visible && aLeFocus()) hote.rendreFocusALaPage() }
    // La page est quittée, panneau ouvert : il se ferme sans rappeler la tuile qui l'a ouvert. En différé, car celui qui change
    // de page a pu donner le focus ailleurs.
    function abandonner() {
        if (!visible) return
        visible = false
        Qt.callLater(lacherLeFocus)
    }
    function aLeFocus() {
        for (let element = hote.activeFocusItem; element; element = element.parent) if (element === panneau) return true
        return false
    }
    // Le panneau revient à l'écran (fin d'une vidéo lancée du téléphone) ou passe en Canapé déjà ouvert : sans élément
    // en main, les flèches n'auraient d'effet nulle part. Un élément qui a déjà le focus le garde.
    function reprendreFocus() { if (!aLeFocus()) champ.forceActiveFocus() }
    onEnMainChanged: if (enMain) Qt.callLater(hote.rendreFocusALaPage)
    // Retour dans un champ efface une lettre. Sur un champ vide, il ferme : c'est là que le focus se pose à l'ouverture,
    // et une télécommande n'a pas de lettres à effacer. La touche tenue pour tout effacer, elle, s'arrête au champ vide.
    function retourDansChamp(event, saisie) {
        if (!Jetons.canape || event.key !== Qt.Key_Backspace || saisie.text !== "") return
        event.accepted = true
        if (!event.isAutoRepeat) fermer()
    }
    function valider() {
        if (adresseSaisie) ajouter(nomSaisi.text.trim() || champ.text.trim(), champ.text.trim(), "")
        else if (champ.text.trim() !== "") { attente = true; message = ""; stations = []; radios.chercher(champ.text) }
    }
    // genre : la ligne montrée sous le nom dans la page Chaînes ; l'annuaire la donne, une adresse collée n'en a pas.
    function ajouter(nom, adresse, genre) {
        message = radios.ajouter(nom, adresse, genre) ? Jetons.phrase(qsTr("« %1 » est rangée avec vos radios, dans la page Chaînes."), nom) : Jetons.phrase(qsTr("« %1 » y est déjà."), nom)
    }

    visible: false
    color: Jetons.surface
    border.width: 1
    border.color: Jetons.crete
    width: Math.min(44 * Jetons.u, parent.width - 4 * Jetons.u)
    height: Math.min(contenuRadio.implicitHeight + 2.4 * Jetons.u, parent.height - 4 * Jetons.u)
    clip: true
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Escape || (Jetons.canape && (event.key === Qt.Key_Backspace || event.key === Qt.Key_Back))) {
            event.accepted = true
            fermer()
            return
        }
        // Bas depuis le dernier élément ne mène nulle part : sans cette sortie vide, il ouvrirait « En écoute » pendant une radio.
        hote.toucheSpatiale(event, panneau, null, null, () => {})
        // La marge gardée sous l'élément qui a le focus ferait dépasser la fin de la liste.
        if (Jetons.canape) listeStations.returnToBounds()
    }
    // Le panneau recouvre la grille : un clic dans ses marges ne doit pas ouvrir la carte qui est dessous.
    MouseArea { anchors.fill: parent }

    Connections {
        target: radios
        function onResultats(texte, liste, message) {
            // Une réponse tardive à une recherche précédente ne remplace pas celle qu'on attend.
            if (texte !== champ.text || !panneau.visible) return
            panneau.attente = false
            panneau.stations = liste
            panneau.message = message !== "" ? message : liste.length === 0 ? qsTr("Aucune station de ce nom dans l'annuaire. Vous pouvez coller l'adresse de son flux.") : ""
        }
    }

    Column {
        id: contenuRadio
        anchors { fill: parent; margins: 1.2 * Jetons.u }
        spacing: 0.6 * Jetons.u
        Titre { text: qsTr("Ajouter une radio") }
        Row {
            spacing: 0.6 * Jetons.u
            TextField {
                id: champ
                width: contenuRadio.width - boutonValider.width - boutonFermer.width - 2 * parent.spacing
                height: 2.9 * Jetons.u
                placeholderText: qsTr("Nom d'une station ou adresse du flux")
                font.family: Jetons.policeTexte
                font.pixelSize: Jetons.u
                color: Jetons.texte
                leftPadding: 0.9 * Jetons.u
                background: Rectangle { color: Jetons.fond; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.traitChamp }
                onAccepted: panneau.valider()
                Keys.onPressed: event => panneau.retourDansChamp(event, champ)
            }
            Bouton { id: boutonValider; principal: true; texte: panneau.adresseSaisie ? qsTr("Ajouter") : qsTr("Chercher"); onClique: panneau.valider() }
            Bouton { id: boutonFermer; texte: qsTr("Fermer"); onClique: panneau.fermer() }
        }
        // Une adresse collée ne dit pas le nom de la radio : on le demande, sinon la carte porterait l'adresse.
        TextField {
            id: nomSaisi
            visible: panneau.adresseSaisie
            width: champ.width
            height: 2.9 * Jetons.u
            placeholderText: qsTr("Le nom à donner à cette radio")
            font.family: Jetons.policeTexte
            font.pixelSize: Jetons.u
            color: Jetons.texte
            leftPadding: 0.9 * Jetons.u
            background: Rectangle { color: Jetons.fond; border.width: nomSaisi.activeFocus ? 0.2 * Jetons.u : 1; border.color: nomSaisi.activeFocus ? Jetons.crete : Jetons.traitChamp }
            onAccepted: panneau.valider()
            Keys.onPressed: event => panneau.retourDansChamp(event, nomSaisi)
        }
        Texte {
            visible: text !== ""
            width: parent.width
            wrapMode: Text.WordWrap; elide: Text.ElideNone
            color: Jetons.texte2
            text: panneau.attente ? qsTr("Recherche en cours.") : panneau.message
        }
        ListView {
            id: listeStations
            width: parent.width
            // La liste prend ce qui reste du panneau et défile : vingt stations ne tiennent pas sur un petit écran.
            height: Math.min(contentHeight, panneau.parent.height - 16 * Jetons.u)
            visible: count > 0
            clip: true
            // En Canapé les flèches suivent la règle du panneau : la liste les prendrait pour elle, sans rien montrer.
            keyNavigationEnabled: !Jetons.canape
            model: panneau.stations
            delegate: Rectangle {
                id: station
                required property var modelData
                width: ListView.view.width
                height: 3.4 * Jetons.u
                color: survolStation.hovered ? Jetons.surface2 : "transparent"
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                Texte { anchors { left: parent.left; leftMargin: 0.6 * Jetons.u; right: boutonAjouter.left; rightMargin: Jetons.u }
                    y: 0.45 * Jetons.u; text: station.modelData.nom }
                Texte { anchors { left: parent.left; leftMargin: 0.6 * Jetons.u; right: boutonAjouter.left; rightMargin: Jetons.u }
                    y: 1.8 * Jetons.u; color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u; text: station.modelData.precision }
                Bouton { id: boutonAjouter; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    texte: qsTr("Ajouter"); implicitHeight: 2.4 * Jetons.u; onClique: panneau.ajouter(station.modelData.nom, station.modelData.adresse, station.modelData.genre) }
                HoverHandler { id: survolStation }
            }
        }
    }
}
