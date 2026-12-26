// Panneau « Corriger » : dire à Mire ce qu'est un titre (film, épisode, bonus), quelle est sa fiche, dans quelle famille le ranger.
// Il sert aussi à un groupe de vidéos de l'onglet « À ranger ». Rien n'est écrit avant « Valider » ; tout est alors appliqué
// d'un bloc par la bibliothèque (rangement.corriger), et s'annule par le bandeau du bas.
import QtQuick
import QtQuick.Controls

FocusScope {
    id: panneau
    required property var hote
    property bool ouverte: false
    property var titre: ({})             // ce que rend bibliotheque.rangementDe ou rangementDuGroupe
    property string forme: ""            // « film », « episode », « bonus » ou « serie » ; vide tant que rien n'est dit d'un groupe
    property string famille: ""
    property bool familleAuto: true
    property bool toutLeDossier: false
    property bool enRecherche: false     // la recherche de fiche est dépliée
    property var fiche: null             // la proposition retenue ; { identifiant: -1 } : aucune fiche
    property var cibles: []              // séries et films qui portent le nom tapé
    property string rattache: ""         // « serie:Nom » ou chemin d'un film
    property var rendre: null            // l'élément à qui rendre le focus
    signal corrige(string cible, string nouvelle)

    readonly property bool groupe: (titre.chemins || []).length > 0
    readonly property int nombre: groupe ? titre.chemins.length : 1
    readonly property bool aUneFiche: titre.ficheEtat === 1 || titre.ficheEtat === 3      // FICHE_TROUVEE, FICHE_CHOISIE
    readonly property bool inchangee: forme === titre.forme
    readonly property bool rattachable: forme === "episode" || forme === "bonus"
    readonly property var formes: titre.forme === "serie" ? [{ v: "serie", t: qsTr("Une série") }, { v: "film", t: qsTr("Des films") }]
        : nombre > 1 ? [{ v: "episode", t: qsTr("Des épisodes") }, { v: "film", t: qsTr("Des films") }, { v: "bonus", t: qsTr("Des bonus") }]
        : [{ v: "film", t: qsTr("Un film") }, { v: "episode", t: qsTr("Un épisode de série") }, { v: "bonus", t: qsTr("Un bonus") }]
    // Un épisode peut fonder une série que Mire ne connaît pas encore ; un bonus accompagne forcément quelque chose qu'elle a.
    readonly property bool numeroManque: champSaison.visible && (champSaison.text === "" || champEpisode.text === "")
    readonly property bool valable: forme !== "" && !numeroManque && (!rattachable || rattache !== "" || (forme === "episode" && champSerie.text.trim() !== ""))
    // Une réponse donnée, même en partie : un clic à côté du panneau ne doit plus la jeter.
    readonly property bool entamee: ouverte && (forme !== titre.forme || fiche !== null || champSerie.text !== titre.rattache || rattache !== rattacheDepart
        || champSaison.text !== String(titre.saison) || champEpisode.text !== String(titre.episode)
        || (inchangee && enRecherche && recherche.entamee) || familleAuto !== titre.familleAuto || famille !== titre.famille || toutLeDossier !== titre.dossierChoisi)
    property string rattacheDepart: ""
    readonly property var encres: Jetons.rayon(titre.rayon || "Films")
    readonly property real largeurLibelle: 9 * Jetons.u
    readonly property bool etroit: contenu.width < 36 * Jetons.u      // le libellé passe alors au-dessus de la réponse

    function ouvrir(decrit) {
        if (!decrit.cible) return
        rendre = hote.activeFocusItem
        titre = decrit
        forme = decrit.forme
        famille = decrit.famille
        familleAuto = decrit.familleAuto
        toutLeDossier = decrit.dossierChoisi
        fiche = null
        enRecherche = false
        rattache = ""
        champSerie.text = decrit.rattache
        champSaison.text = decrit.saison
        champEpisode.text = decrit.episode
        chercherCibles()
        rattacheDepart = rattache
        ouverte = true
        zone.contentY = 0
        // Au Bureau, le blanc du focus sur la première réponse la ferait croire choisie : Tab y mène, rien n'y est posé.
        if (!Jetons.canape) { zone.forceActiveFocus(); return }
        const options = [...choixForme.children].filter(o => o.modelData)
        ;(options.find(o => o.modelData.v === forme) || options[0]).forceActiveFocus()
    }
    function fermer() {
        ouverte = false
        // « rendre » est relu plus tard, et non copié : l'élément a pu disparaître avec le groupe qu'on vient de ranger.
        Qt.callLater(() => { if (rendre && rendre.visible) rendre.forceActiveFocus(); else hote.rendreFocusALaPage() })
    }
    // La recherche de fiche tout de suite dépliée, pour un titre qui n'en a pas.
    function chercherFiche() { enRecherche = true; recherche.ouvrir(titre.titre) }
    function chercherCibles() {
        const texte = champSerie.text.trim()
        cibles = bibliotheque.ciblesDeRangement(texte, forme === "episode").filter(c => c.cible !== titre.cible)
        // Le nom entier d'une série connue la désigne sans qu'il faille la cliquer.
        const exacte = cibles.find(c => c.titre.toLowerCase() === texte.toLowerCase())
        if (exacte) rattache = exacte.cible
        else if (!cibles.some(c => c.cible === rattache)) rattache = ""
    }
    function choisirFamille(v) {
        // Reprendre la famille que Mire donnait n'est pas un choix : elle suivra la fiche si celle-ci change.
        familleAuto = v === titre.familleDeMire && !titre.dossierChoisi
        if (v !== famille) toutLeDossier = false
        famille = v
    }
    function valider() {
        if (!valable) return
        const demande = { forme: forme, chemins: titre.chemins, rattache: rattache || (forme === "episode" ? "serie:" + champSerie.text.trim() : ""),
                          saison: parseInt(champSaison.text) || 0, episode: parseInt(champEpisode.text) || 0,
                          famille: familleAuto ? "" : famille, toutLeDossier: toutLeDossier, fiche: fiche ? fiche.identifiant : 0 }
        const cible = titre.cible
        const nouvelle = bibliotheque.corriger(cible, demande)
        fermer()
        corrige(cible, nouvelle)
    }

    visible: ouverte
    Accessible.role: Accessible.Dialog
    Accessible.name: Jetons.phrase(qsTr("Corriger %1"), titre.titre)
    Rectangle { anchors.fill: parent; color: Jetons.voile }
    MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.AllButtons; onClicked: if (!panneau.entamee) panneau.fermer(); onWheel: molette => molette.accepted = true }
    Keys.onPressed: event => {
        const champ = hote.activeFocusItem
        const saisie = champ && champ.cursorPosition !== undefined && champ.text !== ""      // là, Retour arrière efface
        if (event.key === Qt.Key_Escape || event.key === Qt.Key_Back || (event.key === Qt.Key_Backspace && !saisie)) { event.accepted = true; panneau.fermer(); return }
        hote.toucheSpatiale(event, contenu, () => {}, () => {}, () => {})
        // « Annuler » est souvent plus près, à la verticale, de la réponse qu'on vient de donner : OK l'aurait perdue.
        if (event.key === Qt.Key_Down && boutonAnnuler.activeFocus && champ !== boutonAnnuler && boutonValider.enabled) boutonValider.forceActiveFocus()
    }
    Connections { target: panneau.hote; function onVideoOuverteChanged() { if (panneau.hote.videoOuverte) panneau.ouverte = false } }

    // Une question et sa réponse : le libellé à gauche, ou au-dessus en fenêtre étroite.
    component Question: Item {
        id: question
        property string libelle
        default property alias reponse: place.data
        width: parent.width
        height: visible ? place.y + place.height + 1.2 * Jetons.u : 0
        Rectangle { width: parent.width; height: 1; color: Jetons.trait }
        Texte { id: mot; y: panneau.etroit ? 1.2 * Jetons.u : 1.9 * Jetons.u; text: question.libelle; graisse: 700; color: Jetons.crete }
        Column {
            id: place
            x: panneau.etroit ? 0 : panneau.largeurLibelle
            y: panneau.etroit ? mot.y + mot.height + 0.5 * Jetons.u : 1.2 * Jetons.u
            width: parent.width - x
            spacing: 0.7 * Jetons.u
        }
    }
    component Champ: TextField {
        id: champ
        height: 2.9 * Jetons.u
        font.family: Jetons.policeTexte
        font.pixelSize: Jetons.u
        color: Jetons.texte
        leftPadding: 0.9 * Jetons.u
        background: Rectangle { color: Jetons.fond; border.width: champ.activeFocus ? 0.2 * Jetons.u : 1; border.color: champ.activeFocus ? Jetons.crete : Jetons.traitChamp }
    }
    component Note: Texte { width: parent.width; color: Jetons.texte2; taille: 0.93 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone }
    component Mot: Texte { height: 2.9 * Jetons.u; verticalAlignment: Text.AlignVCenter; color: Jetons.texte2 }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(55 * Jetons.u, parent.width - 4 * Jetons.u)
        height: Math.min(contenu.height + 3.6 * Jetons.u, parent.height - 3 * Jetons.u)
        color: Jetons.surface
        border.width: 1
        border.color: Jetons.traitChamp
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
        Flickable {
            id: zone
            anchors { fill: parent; margins: 1 }
            contentHeight: contenu.height + 3.6 * Jetons.u
            boundsBehavior: Flickable.StopAtBounds
            clip: true
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            Column {
                id: contenu
                x: 2.1 * Jetons.u; y: 1.8 * Jetons.u
                width: zone.width - 4.2 * Jetons.u

                Row {
                    width: parent.width
                    bottomPadding: 1.2 * Jetons.u
                    spacing: 1.2 * Jetons.u
                    Rectangle {
                        id: vignette
                        visible: !!panneau.titre.image && image.status !== Image.Error
                        // L'image d'un titre est debout quand elle vient d'une fiche, couchée quand elle est tirée de la vidéo.
                        readonly property bool couchee: image.status === Image.Ready && image.implicitWidth > image.implicitHeight
                        width: (couchee ? 9.9 : 3.7) * Jetons.u; height: 5.6 * Jetons.u
                        color: Jetons.surface2
                        Image { id: image; anchors.fill: parent; source: panneau.titre.image || ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.height: 12 * Jetons.u }
                    }
                    Column {
                        anchors.verticalCenter: vignette.visible ? vignette.verticalCenter : undefined
                        width: parent.width - (vignette.visible ? vignette.width + parent.spacing : 0)
                        spacing: 0.3 * Jetons.u
                        Titre { width: parent.width; text: panneau.titre.titre || ""; taille: 1.4 * Jetons.u; wrapMode: Text.WordWrap; maximumLineCount: 2 }
                        Texte { width: parent.width; color: Jetons.texte2; text: panneau.titre.detail || "" }
                    }
                }

                Question {
                    libelle: qsTr("C'est")
                    Choix {
                        id: choixForme
                        width: parent.width
                        options: panneau.formes
                        valeur: panneau.forme
                        onChoisi: v => { panneau.forme = v; panneau.enRecherche = false; panneau.chercherCibles() }
                    }
                }

                Question {
                    libelle: qsTr("Son titre")
                    visible: panneau.forme === "film" || panneau.forme === "serie"
                    Note { visible: !panneau.inchangee; topPadding: 0.7 * Jetons.u; taille: Jetons.u
                           text: panneau.nombre > 1 || panneau.titre.forme === "serie" ? qsTr("Mire cherchera chaque film d'après son nom.") : qsTr("Mire cherchera ce film d'après son nom.") }
                    Flow {
                        visible: panneau.inchangee && !panneau.enRecherche
                        width: parent.width
                        spacing: Jetons.u
                        Mot {
                            color: Jetons.texte; graisse: 600
                            width: Math.min(implicitWidth, parent.width)
                            readonly property var f: panneau.fiche
                            text: f && f.identifiant < 0 ? qsTr("Aucune fiche") : f ? f.titre + (f.annee ? ", " + f.annee : "")
                                : (panneau.titre.titre || "") + (panneau.titre.annee > 0 ? ", " + panneau.titre.annee : "")
                        }
                        Bouton {
                            visible: fiches.actives()
                            texte: panneau.aUneFiche ? qsTr("Ce n'est pas ça") : qsTr("Chercher une fiche")
                            onClique: panneau.chercherFiche()
                        }
                    }
                    ChoixFiche {
                        id: recherche
                        visible: panneau.inchangee && panneau.enRecherche
                        width: parent.width
                        cible: panneau.titre.cible || ""
                        function conclure(retenue) { panneau.fiche = retenue; panneau.enRecherche = false; boutonValider.forceActiveFocus() }
                        onRetenue: proposition => conclure(proposition)
                        onAucune: conclure({ identifiant: -1 })
                    }
                }

                Question {
                    libelle: qsTr("Rattaché à")
                    visible: panneau.rattachable
                    Flow {
                        width: parent.width
                        spacing: 0.6 * Jetons.u
                        Champ {
                            id: champSerie
                            width: Math.min(17.5 * Jetons.u, parent.width)
                            rightPadding: croixSerie.visible ? croixSerie.width : leftPadding
                            Accessible.name: qsTr("Rattaché à")
                            CroixEffacer { id: croixSerie; champ: champSerie; nomAccessible: qsTr("Effacer le nom"); onEfface: panneau.chercherCibles() }
                            placeholderText: panneau.forme === "bonus" ? qsTr("Un film ou une série") : qsTr("Le titre de la série")
                            onTextEdited: panneau.chercherCibles()
                            onAccepted: panneau.valider()
                        }
                        Mot { visible: champSaison.visible; text: qsTr("saison"); leftPadding: 0.4 * Jetons.u }
                        Champ { id: champSaison; visible: panneau.forme === "episode" && !panneau.groupe; width: 4 * Jetons.u; validator: IntValidator { bottom: 0; top: 999 }
                                Accessible.name: qsTr("Saison"); onAccepted: panneau.valider() }
                        Mot { visible: champEpisode.visible; text: qsTr("épisode"); leftPadding: 0.4 * Jetons.u }
                        Champ { id: champEpisode; visible: champSaison.visible; width: 4 * Jetons.u; validator: IntValidator { bottom: 0; top: 9999 }
                                Accessible.name: qsTr("Épisode"); onAccepted: panneau.valider() }
                    }
                    Flow {
                        visible: panneau.cibles.length > 0
                        width: parent.width
                        spacing: 0.5 * Jetons.u
                        Repeater {
                            model: panneau.cibles
                            Bouton {
                                required property var modelData
                                largeurMax: contenu.width - panneau.largeurLibelle
                                texte: modelData.titre + (modelData.estUneSerie ? "" : " (" + modelData.detail.toLowerCase() + ")")
                                retenu: panneau.rattache === modelData.cible
                                // Le champ dit ce qui est retenu ; la liste reste, pour pouvoir en prendre une autre.
                                onClique: { panneau.rattache = modelData.cible; champSerie.text = modelData.titre }
                            }
                        }
                    }
                    Note {
                        visible: text !== ""
                        readonly property string saisi: champSerie.text.trim()
                        text: panneau.forme === "bonus" ? (saisi !== "" && panneau.cibles.length === 0 ? qsTr("Aucun film ni aucune série de votre bibliothèque ne porte ce nom.") : "")
                            : panneau.numeroManque ? qsTr("Donnez la saison et l'épisode. Saison 0 : un épisode spécial.")
                            : saisi !== "" && panneau.rattache === "" ? Jetons.phrase(qsTr("« %1 » sera une nouvelle série."), saisi)
                            : panneau.groupe ? qsTr("Mire prend les numéros dans les noms de fichiers. S'il en manque, elle suit l'ordre du dossier.") : ""
                    }
                }

                Question {
                    libelle: qsTr("Rangé dans")
                    visible: panneau.inchangee && (panneau.titre.familles || []).length > 0
                    Choix {
                        width: parent.width
                        options: panneau.titre.familles || []
                        valeur: panneau.famille
                        onChoisi: v => panneau.choisirFamille(v)
                    }
                    Flow {
                        width: parent.width
                        spacing: 0.4 * Jetons.u
                        Texte {
                            color: Jetons.texte2; taille: 0.93 * Jetons.u
                            text: panneau.familleAuto ? (panneau.aUneFiche ? qsTr("Choisi par Mire, d'après TMDB.") : qsTr("Choisi par Mire."))
                                : panneau.toutLeDossier && panneau.titre.dossierChoisi ? qsTr("Choisi par vous, pour tout le dossier.") : qsTr("Choisi par vous.")
                        }
                        LienRetour {
                            visible: !panneau.familleAuto
                            text: qsTr("Revenir au choix de Mire"); dit: text
                            taille: 0.93 * Jetons.u
                            font.underline: true
                            onClique: { panneau.famille = panneau.titre.familleDeMire; panneau.familleAuto = true; panneau.toutLeDossier = false; boutonValider.forceActiveFocus() }
                        }
                    }
                    Coche {
                        visible: !panneau.familleAuto && !!panneau.titre.dossier
                        width: parent.width
                        cochee: panneau.toutLeDossier
                        texte: Jetons.phrase(qsTr("Tout le dossier « %1 » est comme ça (%n titre(s)), et ce qui y arrivera aussi", "", panneau.titre.dossierNombre || 0),
                                             panneau.titre.dossierNom)
                        onBascule: panneau.toutLeDossier = !panneau.toutLeDossier
                    }
                }

                Rectangle { width: parent.width; height: 1; color: Jetons.trait }
                Flow {
                    width: parent.width
                    topPadding: 1.3 * Jetons.u
                    spacing: 0.6 * Jetons.u
                    Bouton {
                        id: boutonValider
                        principal: true; encre: panneau.encres.encre; surEncre: panneau.encres.surEncre
                        enabled: panneau.valable
                        opacity: enabled ? 1 : 0.4
                        texte: qsTr("Valider")
                        onClique: panneau.valider()
                    }
                    Bouton { id: boutonAnnuler; texte: qsTr("Annuler"); onClique: panneau.fermer() }
                    Mot {
                        width: Math.max(implicitWidth, parent.width - boutonValider.width - boutonAnnuler.width - 2 * parent.spacing)
                        horizontalAlignment: panneau.etroit ? Text.AlignLeft : Text.AlignRight
                        taille: 0.93 * Jetons.u
                        text: qsTr("Mire garde votre choix, même si elle relit le dossier.")
                    }
                }
            }
        }
    }
}
