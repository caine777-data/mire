// Page d'une série (audit designer 0.65, I2 et P1) : un seul bouton principal vers l'épisode à voir, les saisons, puis
// une ligne par épisode avec son numéro, son image 16/9 et son état.
// En Canapé, l'affiche, le résumé et le bouton principal se taisent : la page s'ouvre sur l'épisode à voir, OK le lance.
// Résumé, « Marquer la saison » et correction de la fiche y sont rangés sous la liste. Au Bureau, la fiche seule y est.
// Elle attend dans « hote » la fenêtre principale. Le titre et « Toutes les séries » restent ceux de PageRayon.
import QtQuick
import QtQuick.Effects

FocusScope {
    id: page
    required property var hote
    required property var boutonHaut          // « Toutes les séries », au-dessus de la page
    readonly property string serie: hote.serieOuverte
    readonly property var fiche: hote.serieDecrite
    property var donnees: ({})                // voir Bibliotheque.pageSerie
    property int saison: 0                    // celle qu'on affiche
    readonly property var saisons: donnees.saisons || []
    readonly property var suivant: donnees.suivant || ({})
    readonly property var episodes: (donnees.episodes || []).filter(e => e.saison === saison)
    readonly property var saisonDecrite: saisons.find(s => s.numero === saison) || ({ nom: "", nombre: 0, vus: 0 })
    readonly property color encre: Jetons.rayon("Séries").encre
    // Au-delà, les saisons qu'on ne regarde pas se réduisent à leur numéro : vingt libellés entiers mangeraient la page.
    readonly property int saisonsEnClair: Jetons.canape ? 3 : 6
    readonly property real hauteurLigne: (Jetons.canape ? 5.8 : 5.4) * Jetons.u
    readonly property real largeurImage: (Jetons.canape ? 8.6 : 8.3) * Jetons.u
    readonly property int flouMax: 48
    // États de la fiche en ligne : les mêmes valeurs que FICHE_* dans constantes.py.
    readonly property int etatACherche: 0
    readonly property bool aUneFiche: fiche.ficheEtat === 1 || fiche.ficheEtat === 3
    readonly property bool enLigne: { fiche; return fiches.actives() }

    function relire() { donnees = serie !== "" ? bibliotheque.pageSerie(serie) : ({}) }
    function ouvrirSurLaSuite() {
        choixSerie.visible = false
        relire()
        saison = suivant.saison !== undefined ? suivant.saison : 0
        defile.contentY = 0
    }
    onSerieChanged: if (serie !== "") ouvrirSurLaSuite()
    Component.onCompleted: if (serie !== "") ouvrirSurLaSuite()
    // Une sonde ou un parcours envoient des rafales : une seule relecture par tour de boucle, et seulement si on la voit.
    Connections { target: modeleRayon; enabled: page.visible; function onNombreChanged() { Qt.callLater(page.relire) } function onDataChanged() { Qt.callLater(page.relire) } }
    Connections { target: bibliotheque; enabled: page.serie !== ""; function onMarquageChanged() { page.relire() } }
    // Au retour d'une lecture, l'épisode à voir a pu changer, et avec lui la saison.
    Connections { target: page.hote; enabled: page.serie !== ""; function onVideoOuverteChanged() { if (!page.hote.videoOuverte) { page.relire(); page.saison = page.suivant.saison || 0 } } }

    // Télécommande : le focus se pose sur l'épisode à voir, ramené à l'écran avec celui d'avant.
    function entrer() {
        if (suivant.saison !== undefined) saison = suivant.saison
        Qt.callLater(() => {
            const rang = Math.max(0, episodes.findIndex(e => e.chemin === suivant.chemin))
            const ligne = lignes.itemAt(rang)
            if (!ligne) { hote.focusRail(); return }
            ligne.forceActiveFocus()
            const haut = ligne.mapToItem(contenu, 0, 0).y - (rang > 0 ? hauteurLigne : 0)
            defile.contentY = Math.max(0, Math.min(haut, defile.contentHeight - defile.height))
        })
    }
    function ongletCourant() { return onglets.itemAt(saisons.findIndex(s => s.numero === saison)) }
    function focusSaison() { if (ongletCourant()) hote.prendreFocus(ongletCourant()) }
    function lire(chemin) { const chemins = bibliotheque.cheminsRayon(); hote.lire(chemins, Math.max(0, chemins.indexOf(chemin))) }
    function libelleSaison(s) {
        if (saisons.length > saisonsEnClair && s.numero !== saison) return s.numero === 0 ? "Hors saison" : String(s.numero)
        return s.nom + (s.vus === s.nombre ? " · vue" : s.vus > 0 ? " · " + s.vus + " sur " + s.nombre : s.nombre > 1 ? " · " + s.nombre + " épisodes" : " · 1 épisode")
    }
    Keys.onPressed: event => hote.toucheSpatiale(event, page, hote.focusRail, () => boutonHaut.forceActiveFocus())

    // --- Les saisons : sous le résumé au Bureau ; au-dessus de la liste, fixes, en Canapé ---
    Item {
        id: barreSaisons
        parent: Jetons.canape ? page : placeSaisons
        width: parent.width - (Jetons.canape ? page.hote.marge : 0)
        height: ongletsSaisons.height
        Flow {
            id: ongletsSaisons
            width: parent.width - (marquerSaison.visible && !Jetons.canape ? marquerSaison.width + Jetons.u : 0)
            spacing: -1                       // les filets voisins se recouvrent, comme dans Choix.qml
            Repeater {
                id: onglets
                // Un nombre, pas la liste : relire la page ne détruit pas les onglets, donc ne leur retire pas le focus.
                model: page.saisons.length
                Rectangle {
                    id: onglet
                    required property int index
                    readonly property var decrite: page.saisons[index] || ({ numero: -1, nom: "", nombre: 0, vus: 0 })
                    readonly property bool actif: decrite.numero === page.saison
                    Accessible.role: Accessible.PageTab
                    Accessible.name: decrite.nom + ", " + decrite.vus + " sur " + decrite.nombre + " vus"
                    Accessible.onPressAction: page.saison = decrite.numero
                    width: libelle.implicitWidth + 1.8 * Jetons.u; height: 2.8 * Jetons.u
                    z: actif || activeFocus ? 1 : 0
                    activeFocusOnTab: true
                    color: activeFocus ? Jetons.crete : actif || survolOnglet.hovered ? Jetons.surface2 : "transparent"
                    border.width: 1
                    border.color: activeFocus || actif ? Jetons.crete : Jetons.trait
                    Texte { id: libelle; Accessible.ignored: true; anchors.centerIn: parent; text: page.libelleSaison(onglet.decrite)
                        graisse: onglet.actif ? 700 : 500; color: onglet.activeFocus ? Jetons.fond : onglet.actif ? Jetons.crete : Jetons.texte }
                    HoverHandler { id: survolOnglet; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: page.saison = onglet.decrite.numero }
                    Keys.onReturnPressed: page.saison = decrite.numero
                    Keys.onEnterPressed: page.saison = decrite.numero
                    Keys.onSpacePressed: page.saison = decrite.numero
                }
            }
        }
        Bouton {
            id: marquerSaison
            parent: Jetons.canape ? placeMarquer : barreSaisons
            x: Jetons.canape ? 0 : barreSaisons.width - width
            readonly property bool touteVue: page.saisonDecrite.vus === page.saisonDecrite.nombre
            visible: page.saisonDecrite.nombre > 0
            texte: touteVue ? "Remettre la saison à voir" : "Marquer la saison comme vue"
            onClique: page.hote.basculerVu("saison:" + page.saison + ":" + page.serie, !touteVue)
        }
    }

    Flickable {
        id: defile
        anchors { fill: parent; topMargin: Jetons.canape ? barreSaisons.height + 0.7 * Jetons.u : 0 }
        contentHeight: contenu.height + 2 * Jetons.u
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: contenu
            width: defile.width - page.hote.marge
            topPadding: 0.3 * Jetons.u         // le contour de focus d'une première ligne ne se fait pas rogner
            spacing: 1.2 * Jetons.u

            // --- En-tête, au Bureau ---
            Row {
                visible: !Jetons.canape
                spacing: 1.6 * Jetons.u
                Rectangle {
                    visible: jaquette.status === Image.Ready
                    width: 9 * Jetons.u; height: width * 1.5
                    color: Jetons.surface2
                    Image { id: jaquette; anchors.fill: parent; source: page.fiche.vignette || ""; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 480 }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 0.3 * Jetons.u; color: page.encre }
                }
                Column {
                    width: Math.min(44 * Jetons.u, contenu.width - 11 * Jetons.u)
                    spacing: 0.7 * Jetons.u
                    Compte { width: parent.width }
                    Resume { width: parent.width; maximumLineCount: 5 }
                    Row {
                        topPadding: 0.4 * Jetons.u
                        spacing: 0.6 * Jetons.u
                        Bouton {
                            principal: true; encre: page.encre; surEncre: Jetons.rayon("Séries").surEncre
                            visible: !!page.suivant.chemin
                            texte: !page.suivant.chemin ? "" : page.suivant.geste + " · " + page.suivant.repere
                                + (page.suivant.avance > 0 ? " · reste " + Jetons.dureeDite(page.suivant.duree * (1 - page.suivant.avance)) : "")
                            onClique: page.lire(page.suivant.chemin)
                        }
                        Bouton {
                            readonly property bool toutVu: page.saisons.every(s => s.vus === s.nombre)
                            visible: page.saisons.length > 1     // une seule saison : son bouton dit déjà la même chose
                            texte: toutVu ? "Tout remettre à voir" : "Tout marquer comme vu"
                            onClique: page.hote.basculerVu("serie:" + page.serie, !toutVu)
                        }
                    }
                }
            }
            Item { id: placeSaisons; visible: !Jetons.canape; width: parent.width; height: Jetons.canape ? 0 : barreSaisons.height }

            // --- Les épisodes de la saison ---
            Column {
                width: Jetons.canape ? parent.width : Math.min(64 * Jetons.u, parent.width)
                Accessible.role: Accessible.List
                Accessible.name: page.saisonDecrite.nom
                Repeater {
                    id: lignes
                    model: page.episodes.length       // même raison que pour les onglets
                    Rectangle {
                        id: ligne
                        required property int index
                        readonly property var episode: page.episodes[index] || ({ chemin: "", titre: "", numero: 0, duree: 0, avance: 0, vu: false, vignette: "", repere: "" })
                        readonly property string chemin: episode.chemin       // lu par la touche Menu (Principal.carteEnMain)
                        readonly property bool aVoir: chemin === page.suivant.chemin && page.suivant.geste !== "Revoir"
                        readonly property string etat: episode.vu ? "Vu" : episode.avance > 0 ? "reste " + Jetons.dureeDite(episode.duree * (1 - episode.avance))
                                                     : episode.duree > 0 ? Jetons.dureeDite(episode.duree) : ""
                        // Réglage « épisodes pas encore vus » : l'image peut en dire trop (voir Carte.qml).
                        readonly property bool surprise: Jetons.episodesFlous && !episode.vu && episode.avance === 0
                        function ouvrir() { page.lire(chemin) }
                        function menu() { page.hote.ouvrirCartouche(chemin, ligne) }
                        width: parent.width; height: page.hauteurLigne
                        activeFocusOnTab: true
                        color: activeFocus || survolLigne.hovered ? Jetons.surface : "transparent"
                        Accessible.role: Accessible.Button
                        Accessible.name: ["Épisode " + episode.numero, episode.titre, etat].filter(Boolean).join(", ")
                        Accessible.onPressAction: ouvrir()
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                        Titre {
                            id: numero
                            Accessible.ignored: true
                            anchors.verticalCenter: parent.verticalCenter
                            width: 2.6 * Jetons.u; horizontalAlignment: Text.AlignRight
                            taille: 1.4 * Jetons.u; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 0.8 * Jetons.u
                            text: ligne.episode.numero; color: ligne.aVoir ? Jetons.crete : Jetons.texte2
                        }
                        Rectangle {
                            id: image
                            anchors { left: numero.right; leftMargin: 1.2 * Jetons.u; verticalCenter: parent.verticalCenter }
                            width: page.largeurImage; height: width * 9 / 16
                            color: Jetons.surface2
                            Image {
                                anchors.fill: parent; source: ligne.episode.vignette; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 320
                                opacity: ligne.episode.vu ? 0.5 : 1       // vu : l'œil va aux autres
                                layer.enabled: ligne.surprise
                                layer.effect: MultiEffect { blurEnabled: true; blur: 1; blurMax: page.flouMax }
                            }
                            Rectangle {
                                visible: ligne.episode.avance > 0
                                anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                                height: 0.3 * Jetons.u; color: "#99000000"
                                Rectangle { width: parent.width * ligne.episode.avance; height: parent.height; color: Jetons.crete }
                            }
                        }
                        Texte {
                            Accessible.ignored: true
                            anchors { left: image.right; leftMargin: 1.2 * Jetons.u; right: etatLigne.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                            text: Jetons.sansOrphelin(ligne.episode.titre); graisse: 600
                            wrapMode: Text.WordWrap; maximumLineCount: 2
                            color: ligne.aVoir ? Jetons.crete : ligne.episode.vu ? Jetons.texte2 : Jetons.texte
                        }
                        Texte {
                            id: etatLigne
                            Accessible.ignored: true
                            anchors { right: parent.right; rightMargin: 0.8 * Jetons.u; verticalCenter: parent.verticalCenter }
                            text: ligne.etat; graisse: ligne.episode.avance > 0 ? 700 : 400
                            color: ligne.episode.avance > 0 ? Jetons.crete : Jetons.texte2
                        }
                        Rectangle { anchors.fill: parent; visible: ligne.activeFocus; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete }
                        HoverHandler { id: survolLigne; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: ligne.ouvrir(); onLongPressed: ligne.menu() }
                        TapHandler { acceptedButtons: Qt.RightButton; onTapped: ligne.menu() }
                        Keys.onReturnPressed: ouvrir()
                        Keys.onEnterPressed: ouvrir()
                        Keys.onUpPressed: event => { if (Jetons.canape && index === 0) page.focusSaison(); else event.accepted = false }
                    }
                }
            }

            // --- Sous la liste : ce qui sert rarement ---
            Compte { visible: Jetons.canape; width: parent.width }
            Resume { visible: Jetons.canape && text !== ""; width: parent.width; maximumLineCount: 8 }
            Item { id: placeMarquer; visible: Jetons.canape; width: marquerSaison.width; height: Jetons.canape ? marquerSaison.height : 0 }
            Flow {
                visible: page.enLigne
                width: parent.width
                spacing: 0.9 * Jetons.u
                Texte {
                    height: 2.9 * Jetons.u      // celle du bouton, qu'il soit montré ou non : la ligne ne saute pas
                    verticalAlignment: Text.AlignVCenter
                    width: Math.min(implicitWidth, parent.width)
                    color: Jetons.texte2
                    text: page.aUneFiche ? "Fiche fournie par TMDB." : page.fiche.ficheEtat === page.etatACherche ? "Recherche de la fiche en cours." : "Aucune fiche pour cette série."
                }
                Bouton {
                    visible: !choixSerie.visible && page.fiche.ficheEtat !== page.etatACherche && !page.hote.profilEnfant
                    texte: page.aUneFiche ? "Ce n'est pas la bonne série" : "Chercher une fiche"
                    onClique: { choixSerie.visible = true; choixSerie.ouvrir(page.serie); Qt.callLater(() => page.hote.montrerEntier(choixSerie)) }
                }
            }
            ChoixFiche {
                id: choixSerie
                visible: false
                width: Math.min(44 * Jetons.u, parent.width)
                cible: "serie:" + page.serie
                aUneFiche: page.aUneFiche
                onFerme: visible = false
            }
        }
    }
    component Compte: Texte {
        color: Jetons.texte2
        wrapMode: Text.WordWrap; elide: Text.ElideNone
        readonly property int nombre: (page.donnees.episodes || []).length
        text: [page.saisons.length > 1 ? page.saisons.length + " saisons" : "1 saison", nombre > 1 ? nombre + " épisodes" : "1 épisode", page.fiche.genres || ""].filter(Boolean).join(" · ")
    }
    component Resume: Texte {
        color: Jetons.texte2
        text: page.fiche.resume || ""
        wrapMode: Text.WordWrap
        lineHeight: 1.45
    }
}
