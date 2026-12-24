// Page « Sans fiche » : les films et les séries que TMDB n'a pas reconnus, à corriger à la chaîne.
// Une seule ligne est ouverte à la fois : ses propositions sont déjà cherchées, un clic sur la bonne suffit,
// et la ligne suivante s'ouvre d'elle-même. Elle ne fait que demander à « fiches » (proposer, retenir, refuser).
// Dans Films et Séries, c'est le contenu de l'onglet « À ranger » (enOnglet) : sans titre ni retour, et pour les séries,
// les vidéos sans série passent devant (GroupesARanger). Une catégorie personnelle l'ouvre comme une page.
import QtQuick
import QtQuick.Controls

Item {
    id: page
    property real marge: 0
    property string rayon: ""            // le rayon d'où l'on vient, pour le lien de retour
    property bool enOnglet: false
    property color encre: Jetons.crete
    property color surEncre: Jetons.fond
    property var groupes: []             // ce que rend bibliotheque.aRanger ; seulement en onglet
    signal fermer()
    signal corrigerGroupe(var groupe)
    signal regarder(string chemin)

    property var lignes: []              // ce que rend bibliotheque.titresSansFiche, moins ce qui vient d'être traité
    property var traitees: ({})          // cibles réglées dans cette visite : la réponse de TMDB arrive après le clic
    property string ouverte: ""          // cible de la ligne dépliée
    property bool attente: false
    property var propositions: []
    property string message: ""

    function relire() {
        // Télécommande : la ligne rangée emporte le focus avec elle, qui revient à celle qui a pris sa place.
        const garde = Jetons.canape && page.visible && contientLeFocus()
        const rang = garde ? groupesARanger.rangDe(fenetre.activeFocusItem) : -1
        const place = garde ? fenetre.activeFocusItem.mapToItem(corpsDefilant, 0, 0).y : 0
        const nouveaux = enOnglet && rayon === "Séries" ? bibliotheque.aRanger() : []
        const change = JSON.stringify(nouveaux) !== JSON.stringify(groupes)
        if (change) groupes = nouveaux
        lignes = bibliotheque.titresSansFicheDe(rayon).filter(l => !traitees[l.cible])
        // Des groupes d'abord : une recherche ouverte plus bas ferait défiler la page sous les yeux.
        if (!lignes.some(l => l.cible === ouverte)) ouvrir(lignes.length > 0 && groupes.length === 0 ? lignes[0] : null)
        if (garde && change) Qt.callLater(() => { if (page.visible && !(rang >= 0 && groupesARanger.entrer(rang))) reprendre(place) })
    }
    function contientLeFocus() { for (let e = fenetre.activeFocusItem; e; e = e.parent) if (e === page) return true; return false }
    function reprendre(place) {
        const trouves = navigation.atteignables(corpsDefilant, [])
        if (trouves.length === 0) return
        const ecart = e => Math.abs(e.mapToItem(corpsDefilant, 0, 0).y - place)
        navigation.prendreFocus(trouves.reduce((a, b) => ecart(b) < ecart(a) ? b : a))
    }
    // Déplie une ligne et lance sa recherche avec le titre lu dans le nom du fichier.
    function ouvrir(ligne) {
        ouverte = ligne ? ligne.cible : ""
        propositions = []
        message = ""
        attente = false
        if (ligne) demander(ligne.titre)
    }
    function demander(titre) {
        attente = true
        propositions = []
        message = ""
        fiches.proposer(ouverte, titre)
    }
    // La ligne est réglée (fiche choisie, ou déclarée sans fiche) : on passe à la suivante.
    function regler(cible) {
        const rang = lignes.findIndex(l => l.cible === cible)
        traitees[cible] = true
        lignes = lignes.filter(l => l.cible !== cible)
        ouvrir(lignes.length > 0 ? lignes[Math.min(rang, lignes.length - 1)] : null)
    }
    onVisibleChanged: if (visible) { traitees = ({}); ouverte = ""; defilant.contentY = 0; relire() }
    onRayonChanged: if (visible) { traitees = ({}); ouverte = ""; defilant.contentY = 0; relire() }
    Connections {
        target: bibliotheque
        enabled: page.visible && page.enOnglet
        function onOngletsChanged() { page.relire() }
        function onMarquageChanged() { page.relire() }
    }
    Connections {
        target: fiches
        enabled: page.visible
        function onPropositions(cible, liste, message) {
            if (cible !== page.ouverte) return
            page.attente = false
            page.propositions = liste
            page.message = message
        }
    }

    Column {
        id: entete
        width: parent.width - page.marge
        spacing: 0.8 * Jetons.u
        LienRetour { visible: !page.enOnglet; vers: Jetons.nomDuRayon(page.rayon); dit: Jetons.phrase(qsTr("Retour au rayon %1"), vers); onClique: page.fermer() }
        Titre { visible: !page.enOnglet; text: qsTr("Sans fiche"); taille: 2.6 * Jetons.u }
        Texte {
            width: Math.min(parent.width, (page.enOnglet ? 66 : 52) * Jetons.u)      // en onglet, la consigne tient sur une ligne
            color: Jetons.texte2
            wrapMode: Text.WordWrap
            elide: Text.ElideNone
            text: page.groupes.length > 0 ? qsTr("Ces vidéos sont dans vos dossiers de séries, mais Mire ne sait pas ce qu'elles sont. Dites-le une fois par dossier.") : page.explication
        }
    }
    readonly property string explication: lignes.length === 0 ? qsTr("Tous vos films et vos séries ont une fiche, ou vous avez dit qu'ils n'en ont pas.")
        : (lignes.length > 1 ? qsTr("%n titre(s) n'ont pas été reconnus.", "", lignes.length) : qsTr("Un titre n'a pas été reconnu."))
          + " " + qsTr("Choisissez la bonne fiche dans la liste, ou corrigez le titre et cherchez à nouveau.")

    Flickable {
        id: defilant
        anchors { left: parent.left; right: parent.right; top: entete.bottom; bottom: parent.bottom; topMargin: 1.2 * Jetons.u; rightMargin: page.marge }
        // Le contour de focus déborde de l'élément : sans cette marge, le bord de la zone le couperait.
        readonly property real debord: 0.5 * Jetons.u
        anchors.leftMargin: -debord
        contentWidth: width
        contentHeight: corpsDefilant.height + 2 * Jetons.u
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

    Column {
        id: corpsDefilant
        x: defilant.debord
        width: defilant.width - 2 * defilant.debord
        spacing: 0.5 * Jetons.u
        GroupesARanger {
            id: groupesARanger
            width: parent.width
            groupes: page.groupes
            encre: page.encre; surEncre: page.surEncre
            onAccepter: groupe => bibliotheque.corriger(groupe.chemins[0], { chemins: groupe.chemins, forme: groupe.proposition, rattache: groupe.cible })
            onCorriger: groupe => page.corrigerGroupe(groupe)
            onRegarder: chemin => page.regarder(chemin)
        }
        Titre { visible: page.groupes.length > 0 && page.lignes.length > 0; topPadding: Jetons.u; text: page.rayon === "Séries" ? qsTr("Séries sans fiche") : qsTr("Sans fiche") }
        Texte { visible: page.groupes.length > 0 && page.lignes.length > 0; width: Math.min(parent.width, 52 * Jetons.u); bottomPadding: 0.5 * Jetons.u
                color: Jetons.texte2; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: page.explication }

        Repeater {
        model: page.lignes
        delegate: Rectangle {
            id: ligne
            required property var modelData
            readonly property bool depliee: page.ouverte === modelData.cible
            width: Math.min(corpsDefilant.width, 52 * Jetons.u)
            height: corps.height + 1.6 * Jetons.u
            color: depliee ? Jetons.surface : "transparent"
            border.width: 1
            border.color: Jetons.trait

            Column {
                id: corps
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 0.8 * Jetons.u }
                spacing: 0.7 * Jetons.u

                // --- Ce que Mire a lu, et d'où ---
                Item {
                    width: parent.width
                    height: Math.max(identite.height, 2.9 * Jetons.u)
                    Column {
                        id: identite
                        anchors { left: parent.left; right: boutonOuvrir.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                        Texte {
                            width: parent.width
                            graisse: 600
                            text: ligne.modelData.titre + (ligne.modelData.annee > 0 ? " (" + ligne.modelData.annee + ")" : "") + (ligne.modelData.serie ? " · " + qsTr("série") : "")
                        }
                        Texte { width: parent.width; color: Jetons.texte2; taille: 0.85 * Jetons.u; elide: Text.ElideMiddle; text: ligne.modelData.fichier }
                    }
                    Bouton {
                        id: boutonOuvrir
                        visible: !ligne.depliee
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        texte: qsTr("Chercher")
                        onClique: page.ouvrir(ligne.modelData)
                    }
                }

                // --- Ligne dépliée : corriger le titre, ou renoncer ; puis les propositions ---
                Flow {
                    visible: ligne.depliee
                    width: parent.width
                    spacing: 0.6 * Jetons.u
                    TextField {
                        id: champ
                        width: Math.min(24 * Jetons.u, parent.width)
                        height: 2.9 * Jetons.u
                        text: ligne.modelData.titre
                        placeholderText: ligne.modelData.serie ? qsTr("Le titre de la série") : qsTr("Le titre du film")
                        font.family: Jetons.policeTexte
                        font.pixelSize: Jetons.u
                        color: Jetons.texte
                        leftPadding: 0.9 * Jetons.u
                        background: Rectangle { color: Jetons.fond; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.traitChamp }
                        onAccepted: page.demander(text)
                    }
                    Bouton { texte: qsTr("Chercher"); onClique: page.demander(champ.text) }
                    Bouton {
                        texte: ligne.modelData.serie ? qsTr("Aucune fiche pour cette série") : qsTr("Aucune fiche pour ce film")
                        onClique: { const cible = ligne.modelData.cible; fiches.refuser(cible); page.regler(cible) }
                    }
                }
                Texte {
                    visible: ligne.depliee && text !== ""
                    width: parent.width
                    color: Jetons.texte2
                    text: page.attente ? qsTr("Recherche en cours.") : page.message
                }
                Repeater {
                    model: ligne.depliee ? page.propositions : []
                    delegate: Proposition {
                        onChoisie: { const cible = ligne.modelData.cible; fiches.retenir(cible, modelData.identifiant); page.regler(cible) }
                    }
                }
            }
        }
        }
    }
    }
}
