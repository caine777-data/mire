// Page Réglages : une section visible à la fois, choisie dans le sommaire.
// Chaque choix s'applique tout de suite et s'enregistre ; il n'y a pas de bouton « Valider ».
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs

Item {
    id: page
    readonly property real coteQr: 13 * Jetons.u        // assez grand pour être visé depuis le canapé
    readonly property int delaiConfirmationMs: 6000     // temps laissé pour confirmer le retrait d'une source
    property string section: "sources"
    property string rayonCible: "Films"
    property var sources: []
    property var postes: []
    property string posteVu: ""
    property var partages: []
    property string etatReseau: ""
    property var partageDemande: null       // le dernier partage demandé d'ici ({ poste, partage }), tant qu'il n'a pas répondu
    // Appelée quand on quitte la page : le sélecteur ne doit pas s'ouvrir sur celle où l'on est allé entre-temps.
    function oublierPartage() {
        if (partageDemande === null) return
        partageDemande = null
        etatReseau = ""
    }
    property real marge: 0            // zone sûre à droite (affichage canapé)
    signal demanderDossier(string rayon, string depart)
    signal demanderDepart()           // rejouer la mire de réglage du premier lancement
    signal demanderVisite()           // et la visite guidée qui la suit
    property var sortiesSon: []       // [{ v, t }] : les sorties audio du poste, relues à l'ouverture de « Image et son »

    readonly property var sections: [
        { cle: "sources", nom: "Sources" }, { cle: "lecture", nom: "Lecture" }, { cle: "antenne", nom: "Antenne" }, { cle: "soustitres", nom: "Sous-titres" },
        { cle: "image-son", nom: "Image et son" }, { cle: "telecommande", nom: "Télécommande" }, { cle: "famille", nom: "Famille" }, { cle: "bibliotheque", nom: "Bibliothèque" },
        { cle: "sauvegarde", nom: "Sauvegarde et postes" }, { cle: "vie-privee", nom: "Vie privée" },
        { cle: "apropos", nom: "À propos" }
    ]
    // Ce que Mire embarque ou interroge, avec la licence de chacun (section « À propos »).
    readonly property var composants: [
        { nom: "mpv (libmpv)", role: "Lecture de tous les formats", licence: "LGPL 2.1 ou ultérieure", site: "mpv.io" },
        { nom: "FFmpeg", role: "Décodage de l'image et du son", licence: "LGPL 2.1 ou ultérieure", site: "ffmpeg.org" },
        { nom: "libass, libplacebo, dav1d", role: "Sous-titres, rendu de l'image, AV1", licence: "ISC, LGPL 2.1, BSD", site: "" },
        { nom: "Qt 6 et PySide6", role: "Interface", licence: "LGPL 3", site: "qt.io" },
        { nom: "python-mpv", role: "Lien entre Mire et mpv", licence: "LGPL 2.1 ou ultérieure", site: "github.com/jaseg/python-mpv" },
        { nom: "segno, certifi", role: "QR code de la télécommande, certificats", licence: "BSD, MPL 2.0", site: "" },
        { nom: "Unbounded, Schibsted Grotesk", role: "Polices", licence: "SIL Open Font License 1.1", site: "" },
        { nom: "TMDB", role: "Jaquettes, résumés et genres", licence: "Service en ligne, données de TMDB", site: "themoviedb.org" },
        { nom: "Radio Browser", role: "Annuaire des radios", licence: "Service en ligne, annuaire libre", site: "radio-browser.info" }
    ]
    readonly property var rayonsDeFichiers: ["Films", "Séries", "Vidéos perso", "Musique"].concat(Jetons.personnels.map(c => c.nom))
    readonly property var regards: [{ v: "naturelle", t: "Naturelle" }, { v: "cinema", t: "Cinéma" }, { v: "vive", t: "Vive" }, { v: "vieux", t: "Vieux film" }]

    property var etats: ({})              // chemin d'une source -> { joignable, hote, mac }, rempli en fil de fond
    property string messageBibliotheque: ""   // export et import des playlists : écrit sous leurs boutons
    property string messageSauvegarde: ""     // sauvegarde et restauration : écrit sous la liste des sauvegardes, en vue du bouton
    // Relue après chaque restauration : la base d'avant y est mise de côté et doit paraître en tête de liste,
    // pour revenir sur une restauration malheureuse sans quitter la page.
    property var sauvegardesAuto: []
    Connections { target: bibliotheque; function onRestauree() { page.sauvegardesAuto = bibliotheque.sauvegardesAuto() } }
    // Recherche des fiches en ligne : tenus à jour par le signal « avance » de fiches.py.
    property int fichesRestantes: fiches.restant()
    property string etatFiches: fiches.etat()
    property bool fichesActives: fiches.actives()
    // La clé TMDB : refusée par TMDB (il en faut une autre), ou saisie par l'utilisateur. La clé elle-même ne vient jamais ici.
    property bool cleRefusee: fiches.cleRefusee()
    // Ce que Mire lit chez son éditeur au démarrage. Sous Linux, aucune version n'est publiée : elle ne lit que
    // l'interrupteur (voir maj.versions_annoncees), et la note ne doit pas dire le contraire.
    readonly property string fichiersLusAuDemarrage: veille.annonceLesVersions
        ? "Mire lit deux petits fichiers publics de son éditeur : le numéro de la dernière version, et un interrupteur qui permet à l'éditeur de suspendre Mire sur tous les postes, en cas de défaut grave. Les lire n'envoie rien vous concernant."
        : "Mire lit un petit fichier public de son éditeur : un interrupteur qui permet à l'éditeur de suspendre Mire sur tous les postes, en cas de défaut grave. Le lire n'envoie rien vous concernant."
    // « Vie privée », un point par ligne : d'un seul bloc, ces sept lignes ne se lisaient pas (audit expert, I8).
    readonly property var pointsViePrivee: [
        { nom: "Radios", texte: "Le nom que vous tapez pour chercher une radio part à l'annuaire libre Radio Browser." },
        { nom: "Au démarrage", texte: fichiersLusAuDemarrage },
        { nom: "Interrupteur", texte: "S'il est actionné, Mire le dit au lancement et reste suspendue, même hors ligne, jusqu'à ce qu'il soit relâché." },
        { nom: "Vos images", texte: "Une image posée près de vos fichiers (poster.jpg, folder.jpg) passe toujours avant celle trouvée en ligne ; à défaut des deux, l'image est tirée de la vidéo." },
        { nom: "Le reste", texte: "Mire n'envoie rien d'autre." }
    ]
    property bool clePerso: fiches.aUneClePerso()
    property string refusCle: ""            // pourquoi la clé saisie n'a pas été gardée (forme), "" sinon
    function relireSources() { sources = bibliotheque.dossiers(); verifierSources(); compterAVerifier() }
    // Mire garde ses chemins avec des barres obliques ; sous Windows, on les montre comme l'Explorateur.
    function verifierSources() { reseau.verifierSources(sources.map(s => s.chemin)) }
    // Adresse matérielle retenue quand le poste répondait : c'est elle qui permet de le réveiller plus tard.
    // Sur Mac : le partage d'où vient une source, retenu tant qu'il était monté. Il permet de le remonter.
    function partageConnu(chemin) { reglages.version; return reglages.valeur("partage@" + chemin) || "" }
    function macConnue(hote) { reglages.version; return hote ? reglages.valeur("mac@" + hote.toLowerCase()) || "" : "" }
    Timer { id: recontrole; interval: 20000; onTriggered: page.verifierSources() }
    // Toutes les pages sont créées au lancement : relever les fichiers à vérifier (fil d'interface, des dizaines de
    // millisecondes sur une grande bibliothèque) et interroger chaque source attend que celle-ci s'ouvre vraiment.
    function relireTout() { sauvegardesAuto = bibliotheque.sauvegardesAuto(); relireSources() }
    Component.onCompleted: if (visible) relireTout()
    onVisibleChanged: { if (visible) relireTout(); else { aVerifierOuvert = false; oublierPartage() } }
    // Page fermée, seule une source nouvelle est interrogée : l'adresse qui permettra de réveiller son poste ne se
    // relève que pendant qu'il répond, et le jour où l'on ouvrira les Réglages il sera peut-être éteint.
    function releverLesNouvelles() {
        const connues = sources.map(s => s.chemin), actuelles = bibliotheque.dossiers()
        if (actuelles.every(s => connues.includes(s.chemin))) return
        sources = actuelles
        verifierSources()
    }
    Connections { target: bibliotheque; function onDossiersChanged() { if (page.visible) page.relireSources(); else page.releverLesNouvelles() } }
    // Fichiers qui clochent (voir PageAVerifier.qml) : la section Sources en donne le compte, la page les détaille.
    property bool aVerifierOuvert: false
    // Essai d'écran (MIRE_A_VERIFIER=1) : ouvre la page une fois les Réglages affichés.
    Timer { interval: 2500; running: essai.aVerifier; onTriggered: page.aVerifierOuvert = true }
    property int fichiersAVerifier: 0
    property int fichiersSuivis: 0
    function compterAVerifier() {
        fichiersAVerifier = new Set(bibliotheque.fichiersAVerifier().map(f => f.chemin)).size
        fichiersSuivis = bibliotheque.nombreDeFichiers()
    }
    Connections { target: bibliotheque; enabled: page.visible; function onConstatsChanged() { page.compterAVerifier() } }
    // Section « Famille » : les profils, relus à chaque changement (voir profils.py).
    property var profils: bibliotheque.profils()
    property bool aUnCode: bibliotheque.aUnCodeParental()
    Connections { target: bibliotheque; function onProfilsChanged() { page.profils = bibliotheque.profils(); page.aUnCode = bibliotheque.aUnCodeParental() } }
    // Où en est l'écoute des génériques : relu quand elle avance, et quand le réglage change.
    property int ecouteRelue: 0
    Connections { target: bibliotheque; function onEcouteChanged() { page.ecouteRelue++ } }
    readonly property string etatEcoute: {
        ecouteRelue; reglages.version
        // Sans saison d'au moins deux épisodes, il n'y a rien à écouter : on ne dit rien.
        if (reglages.valeur("generiques_auto") !== "oui" || bibliotheque.episodesDeSaisons() === 0) return ""
        const reste = bibliotheque.episodesAEcouter()
        const episodes = reste > 1 ? reste + " épisodes" : "1 épisode"
        if (bibliotheque.ecouteEnCours()) return reste > 0 ? " Écoute en cours : encore " + episodes + "." : " Écoute en cours."
        return reste > 0 ? " Encore " + episodes + " à écouter, à la prochaine actualisation." : " Tous les épisodes ont été écoutés."
    }
    Connections {
        target: reseau
        function onPostesTrouves(trouves) {
            page.postes = trouves
            page.etatReseau = trouves.length ? "" : "Aucun poste du réseau ne partage de fichiers en ce moment. S'il est éteint, saisissez son nom ou son adresse ci-dessous."
        }
        function onEtatsTrouves(etats) {
            page.etats = etats
            for (const chemin in etats) {
                const e = etats[chemin]
                if (e.mac && page.macConnue(e.hote) !== e.mac) reglages.regler("mac@" + e.hote.toLowerCase(), e.mac)
                if (e.partage && page.partageConnu(chemin) !== e.partage) reglages.regler("partage@" + chemin, e.partage)
            }
        }
        function onPartagePret(poste, partage, depart, message) {
            // La mire de réglage ouvre aussi des partages, et un partage demandé avant un autre peut répondre après lui.
            const voulu = page.partageDemande
            if (voulu === null || voulu.poste !== poste || voulu.partage !== partage) return
            page.partageDemande = null
            page.etatReseau = message
            if (depart) page.demanderDossier(page.rayonCible, depart)
        }
        function onRemontageFini(reussi) {
            page.etatReseau = reussi ? "" : "Le partage n'a pas pu être monté. Vérifiez que le poste est allumé."
            page.verifierSources()
        }
        function onPartagesTrouves(poste, noms) {
            page.posteVu = poste
            page.partages = noms
            page.etatReseau = noms.length ? "" : "Aucun partage visible sur « " + poste + " ». Vérifiez le nom, ou ouvrez-le une fois dans l'Explorateur pour vous y identifier."
        }
    }

    component Rubrique: Titre { taille: 0.95 * Jetons.u; graisse: 600; topPadding: 2 * Jetons.u; bottomPadding: 0.5 * Jetons.u }
    component Note: Texte { color: Jetons.texte2; taille: 0.9 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone; topPadding: 0.8 * Jetons.u }

    Titre { id: titre; text: "Réglages"; taille: 2.6 * Jetons.u; visible: !page.aVerifierOuvert }
    PageAVerifier { anchors.fill: parent; visible: page.aVerifierOuvert; marge: page.marge; onFermer: page.aVerifierOuvert = false }

    // --- Sommaire ---
    // Défile quand il manque de hauteur (Canapé avec la barre de la musique, petite fenêtre) : la télécommande
    // ramène alors l'entrée choisie dans la partie visible (montrerEntier).
    Flickable {
        id: sommaire
        visible: !page.aVerifierOuvert
        anchors { left: parent.left; top: titre.bottom; topMargin: 1.4 * Jetons.u; bottom: parent.bottom }
        width: 13 * Jetons.u
        contentHeight: colonneSommaire.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: colonneSommaire
            width: sommaire.width
            spacing: 0.2 * Jetons.u
            Repeater {
                model: page.sections
                Rectangle {
                    id: entree
                    required property var modelData
                    readonly property bool actif: page.section === modelData.cle
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData.nom
                    Accessible.selected: actif
                    // Un peu plus basse en Canapé : à 2,9 u, les onze entrées dépassaient du bas de l'écran.
                    width: sommaire.width; height: (Jetons.canape ? 2.8 : 2.9) * Jetons.u
                    activeFocusOnTab: true
                    color: actif || survolEntree.hovered ? Jetons.surface2 : "transparent"
                    border.width: activeFocus ? 0.2 * Jetons.u : 0
                    border.color: Jetons.crete
                    Texte { Accessible.ignored: true; anchors { left: parent.left; leftMargin: 0.9 * Jetons.u; verticalCenter: parent.verticalCenter }
                        text: entree.modelData.nom; graisse: entree.actif ? 700 : 500; color: entree.actif ? Jetons.texte : Jetons.texte2 }
                    HoverHandler { id: survolEntree; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: page.section = entree.modelData.cle }
                    Keys.onReturnPressed: page.section = modelData.cle
                }
            }
        }
    }

    // Rien ne disait qu'une section continuait sous le bas de l'écran (audit expert, C6). Même signe que dans la colonne de gauche.
    FondusVerticaux { defilant: zoneSection; visible: zoneSection.visible; z: 1 }

    // --- Section visible ---
    Flickable {
        id: zoneSection
        anchors { left: sommaire.right; leftMargin: 2.4 * Jetons.u; right: parent.right; top: sommaire.top; bottom: parent.bottom }
        contentHeight: corps.height + 3 * Jetons.u
        clip: true
        visible: !page.aVerifierOuvert
        Column {
            id: corps
            // Un pixel de recul : la colonne de gauche a une largeur fractionnaire, et le rognage mangeait le filet
            // gauche des boutons et des champs.
            x: 1
            width: Math.min(48 * Jetons.u, parent.width - page.marge)

            // ---------- Sources ----------
            Column {
                visible: page.section === "sources"
                width: parent.width
                Titre { text: "Où sont vos fichiers"; bottomPadding: 0.6 * Jetons.u }
                Note { visible: page.sources.length === 0; width: parent.width; text: "Aucun dossier pour l'instant. Ajoutez-en un ci-dessous : Mire le parcourt et range ses titres dans le rayon choisi." }
                Repeater {
                    model: page.sources
                    Item {
                        id: source
                        required property var modelData
                        readonly property var etatConnu: page.etats[modelData.chemin]
                        readonly property bool enLigne: etatConnu !== undefined && etatConnu.joignable
                        readonly property string mac: etatConnu !== undefined && !etatConnu.joignable ? page.macConnue(etatConnu.hote) : ""
                        readonly property string partage: etatConnu !== undefined && !etatConnu.joignable ? page.partageConnu(modelData.chemin) : ""
                        // Plus de la moitié des titres manquent d'un coup : Mire ne masque rien sans confirmation (voir suivi_fichiers.suivre_fichiers).
                        readonly property int introuvables: modelData.introuvables || 0
                        readonly property bool injoignable: etatConnu !== undefined && !enLigne && !mac && !partage
                        readonly property string libelle: etatConnu === undefined ? "Vérification…" : enLigne ? "En ligne" : mac ? "Endormi ou éteint" : partage ? "Non monté" : "Injoignable"
                        width: corps.width; height: 3.9 * Jetons.u
                        Rectangle { id: encre; width: 0.7 * Jetons.u; height: width; anchors.verticalCenter: parent.verticalCenter; color: Jetons.rayon(source.modelData.rayon).encre }
                        Column {
                            anchors { left: encre.right; leftMargin: 0.7 * Jetons.u; right: etat.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                            Texte { width: parent.width; text: Jetons.cheminNatif(source.modelData.chemin); elide: Text.ElideMiddle }
                            Texte { width: parent.width; color: source.introuvables > 0 ? Jetons.texte : Jetons.texte2; graisse: source.introuvables > 0 ? 700 : 400; taille: 0.87 * Jetons.u
                                text: "Rayon " + source.modelData.rayon + " · " + source.modelData.nombre + (source.modelData.nombre > 1 ? " titres" : " titre")
                                    + (source.introuvables > 0 ? " · " + source.introuvables + " introuvables : vérifiez le dossier" : "") }
                        }
                        // L'état se lit dans le libellé ; le carré ne fait que le rappeler.
                        Row {
                            id: etat
                            anchors { right: actions.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                            spacing: 0.45 * Jetons.u
                            // Plein : en ligne. Vide au filet : endormi ou en cours de vérification. Barré d'une croix : injoignable.
                            // Aucune encre ici : elles nomment les rayons, pas les états.
                            Rectangle {
                                id: carreEtat
                                readonly property bool injoignable: source.injoignable
                                width: 0.6 * Jetons.u; height: width; anchors.verticalCenter: parent.verticalCenter
                                color: source.enLigne ? Jetons.crete : "transparent"
                                border.width: source.enLigne ? 0 : 1; border.color: injoignable ? Jetons.texte : Jetons.texte2
                                clip: true
                                Repeater {
                                    model: carreEtat.injoignable ? [45, -45] : []
                                    Rectangle { required property int modelData; anchors.centerIn: parent; width: 1.5 * parent.width; height: 1; color: Jetons.texte; rotation: modelData }
                                }
                            }
                            Texte { text: source.libelle; taille: 0.9 * Jetons.u; graisse: carreEtat.injoignable ? 700 : 400 }
                        }
                        Row {
                            id: actions
                            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                            spacing: 0.5 * Jetons.u
                            Bouton { visible: source.mac !== ""; texte: "Réveiller"
                                onClique: { page.etatReseau = reseau.reveiller(source.mac) ? "Réveil envoyé. Nouvelle vérification dans vingt secondes." : "Le réveil n'a pas pu être envoyé."; recontrole.restart() } }
                            Bouton { visible: source.partage !== ""; texte: "Reconnecter"
                                onClique: { page.etatReseau = "Montage du partage…"; reseau.remonter(source.partage) } }
                            Bouton { visible: source.etatConnu !== undefined && !source.enLigne && source.mac === "" && source.partage === ""; texte: "Réessayer"; onClique: page.verifierSources() }
                            Bouton { visible: source.introuvables > 0; texte: "Masquer ces titres"; onClique: bibliotheque.confirmerRetrait(source.modelData.chemin) }
                            Bouton {
                                // Retrait en deux temps : un appui de trop, à la télécommande surtout, ne retire pas une source.
                                // La demande retombe seule au bout de quelques secondes ou dès que le focus part ailleurs.
                                id: boutonRetirer
                                property bool aConfirmer: false
                                texte: aConfirmer ? "Confirmer" : "Retirer"
                                principal: aConfirmer
                                onClique: {
                                    if (!aConfirmer) { aConfirmer = true; oubli.restart(); return }
                                    aConfirmer = false
                                    bibliotheque.retirerDossier(source.modelData.chemin)
                                }
                                onActiveFocusChanged: if (!activeFocus) aConfirmer = false
                                Timer { id: oubli; interval: page.delaiConfirmationMs; onTriggered: boutonRetirer.aConfirmer = false }
                            }
                        }
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                    }
                }
                Note { visible: page.sources.length > 0; width: parent.width; text: "Retirer une source l'enlève de Mire, avec les positions de lecture de ses titres. Les fichiers ne sont pas touchés. Un titre dont le fichier a disparu est masqué, puis oublié au bout de 30 jours s'il ne revient pas ; un fichier déplacé ou renommé garde son historique." }

                // Les fichiers qui clochent : le compte ici, le détail dans sa page.
                Item {
                    visible: page.sources.length > 0
                    width: corps.width; height: 3.9 * Jetons.u
                    Texte { id: nomAVerifier; anchors.verticalCenter: parent.verticalCenter; text: "Fichiers à vérifier"; graisse: 600 }
                    Texte {
                        anchors { left: nomAVerifier.right; leftMargin: 1.4 * Jetons.u; right: voirAVerifier.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                        color: page.fichiersAVerifier > 0 ? Jetons.texte : Jetons.texte2
                        text: page.fichiersAVerifier === 0 ? "Rien à signaler"
                            : page.fichiersAVerifier + (page.fichiersAVerifier > 1 ? " fichiers sur " : " fichier sur ") + page.fichiersSuivis
                    }
                    Bouton { id: voirAVerifier; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        visible: page.fichiersAVerifier > 0; texte: "Voir"; onClique: page.aVerifierOuvert = true }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                }

                Rubrique { text: "Ajouter une source" }
                // Le choix a une largeur : il passe à la ligne au lieu de sortir de la colonne en Canapé (audit designer 0.61, I10).
                Row {
                    width: parent.width
                    spacing: Jetons.u
                    Texte { id: rangerDans; text: "Ranger dans"; y: 0.6 * Jetons.u }
                    Choix { width: parent.width - rangerDans.width - Jetons.u
                        options: page.rayonsDeFichiers.map(r => ({ v: r, t: r })); valeur: page.rayonCible; onChoisi: v => page.rayonCible = v }
                }
                Item { width: 1; height: 0.8 * Jetons.u }
                Row {
                    spacing: 0.6 * Jetons.u
                    Bouton { texte: "Choisir un dossier"; principal: true; encre: Jetons.rayon(page.rayonCible).encre; surEncre: Jetons.rayon(page.rayonCible).surEncre
                        onClique: page.demanderDossier(page.rayonCible, "") }
                    Bouton { texte: "Chercher sur le réseau"; onClique: { page.etatReseau = "Recherche en cours…"; reseau.chercherPostes() } }
                }

                Rubrique { text: "NAS ou autre poste" }
                Row {
                    spacing: 0.6 * Jetons.u
                    TextField {
                        id: nomPoste
                        width: 22 * Jetons.u; height: 2.9 * Jetons.u
                        placeholderText: "NAS-SALON ou 192.168.1.20"
                        font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                        color: Jetons.texte; leftPadding: 0.9 * Jetons.u
                        background: Rectangle { color: Jetons.surface; border.width: nomPoste.activeFocus ? 0.2 * Jetons.u : 1; border.color: nomPoste.activeFocus ? Jetons.crete : Jetons.traitChamp }
                        onAccepted: voirPartages.clique()
                    }
                    Bouton { id: voirPartages; texte: "Voir ses partages"
                        onClique: if (nomPoste.text.trim()) { page.etatReseau = "Recherche en cours…"; page.partages = []; reseau.chercherPartages(nomPoste.text) } }
                }
                Note { visible: page.etatReseau !== ""; width: parent.width; text: page.etatReseau }
                Flow {
                    visible: page.postes.length > 0
                    width: parent.width; spacing: 0.5 * Jetons.u; topPadding: 0.8 * Jetons.u
                    Repeater {
                        model: page.postes
                        Bouton { required property var modelData; texte: modelData.nom || modelData.adresse
                            onClique: { nomPoste.text = texte; page.etatReseau = "Recherche en cours…"; page.partages = []; reseau.chercherPartages(texte) } }
                    }
                }
                Repeater {
                    model: page.partages
                    Item {
                        id: partage
                        required property string modelData
                        width: corps.width; height: 3.6 * Jetons.u
                        Texte { anchors { left: parent.left; right: ouvrir.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                            text: "\\\\" + page.posteVu + "\\" + partage.modelData }
                        Bouton { id: ouvrir; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                            texte: "Y choisir un dossier"; onClique: { page.etatReseau = Qt.platform.os === "osx" ? "Montage du partage…" : ""; page.partageDemande = { poste: page.posteVu, partage: partage.modelData }; reseau.ouvrirPartage(page.posteVu, partage.modelData) } }
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                    }
                }
                Note { width: parent.width; text: "Si un partage demande un identifiant, c'est le système qui le garde dans son trousseau, jamais Mire. Le réveil d'un poste endormi demande que le « réveil par le réseau » soit activé sur ce poste." }

                Rubrique { text: "Nouveaux fichiers" }
                Row {
                    spacing: Jetons.u
                    Bouton { texte: "Chercher maintenant"; onClique: bibliotheque.relireDossiers() }
                    Texte { anchors.verticalCenter: parent.verticalCenter; color: Jetons.texte2; text: "Mire le fait aussi à chaque ouverture." }
                }
            }

            // ---------- Lecture ----------
            Column {
                visible: page.section === "lecture"
                width: parent.width
                Titre { text: "Lecture"; bottomPadding: 0.6 * Jetons.u }
                LigneReglage { titre: "Un titre déjà commencé"; cle: "reprise"; options: [{ v: "reprendre", t: "Reprend où j'en étais" }, { v: "debut", t: "Repart du début" }] }
                LigneReglage { titre: "Un titre compte comme vu"; cle: "part_vu"; options: [{ v: 0.9, t: "À 90 %" }, { v: 0.95, t: "À 95 %" }, { v: 0.99, t: "À la fin" }] }
                LigneReglage { titre: "Enchaîner le titre suivant"; aide: "La musique s'enchaîne toujours. « Proposer » : en fin d'épisode, le suivant est annoncé et part au bout de dix secondes, sauf si vous l'arrêtez."; cle: "enchainer"
                    options: [{ v: "non", t: "Non" }, { v: "proposer", t: "Proposer" }, { v: "series", t: "Séries" }, { v: "toujours", t: "Toujours" }] }
                LigneReglage { titre: "Chercher les génériques"; aide: "Mire écoute le début des épisodes d'une saison et repère le son qu'ils partagent. Quelques secondes par épisode, en tâche de fond." + page.etatEcoute; cle: "generiques_auto"
                    options: [{ v: "oui", t: "Oui" }, { v: "non", t: "Non" }] }
                LigneReglage { titre: "Saut en arrière"; cle: "saut_arriere"; options: [{ v: 5, t: "5 s" }, { v: 10, t: "10 s" }, { v: 30, t: "30 s" }] }
                LigneReglage { titre: "Saut en avant"; cle: "saut_avant"; options: [{ v: 15, t: "15 s" }, { v: 30, t: "30 s" }, { v: 60, t: "60 s" }] }
                LigneReglage { titre: "Langue du son"; aide: "Quand le fichier a plusieurs pistes."; cle: "langue_son"; options: [{ v: "fr", t: "Français d'abord" }, { v: "fichier", t: "Celle du fichier" }] }
                LigneReglage { titre: "Décodage"; aide: "La carte graphique soulage le processeur. Si une image s'affiche mal, passez au processeur."; cle: "decodage"
                    options: [{ v: "auto", t: "Automatique" }, { v: "processeur", t: "Processeur" }] }
                // Windows ne laisse pas une appli se choisir elle-même : Mire ouvre la page où l'utilisateur le fait.
                // Elle s'y trouve parce que l'installeur l'a déclarée (voir outils/associations.py).
                Item {
                    visible: Qt.platform.os === "windows"
                    width: parent.width
                    height: Math.max(texteParDefaut.height, choisirParDefaut.height) + 1.4 * Jetons.u
                    Column {
                        id: texteParDefaut
                        anchors { left: parent.left; right: choisirParDefaut.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                        spacing: 0.15 * Jetons.u
                        Texte { width: parent.width; text: "Ouvrir vos fichiers avec Mire"; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                        Texte { width: parent.width; color: Jetons.texte2; taille: 0.87 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone
                            text: "D'un double-clic, sans passer par la bibliothèque. Les formats se choisissent dans une page de Windows, que ce bouton ouvre." }
                    }
                    Bouton { id: choisirParDefaut; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        texte: "Choisir dans Windows"; onClique: Qt.openUrlExternally("ms-settings:defaultapps?registeredAppUser=Mire") }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                }
            }

            // ---------- Antenne ----------
            // Ce qui touche aux chaînes et à l'habillage de télévision, sorti de Lecture (audit designer 0.61, C6).
            Column {
                visible: page.section === "antenne"
                width: parent.width
                Titre { text: "Antenne"; bottomPadding: 0.6 * Jetons.u }
                LigneReglage { titre: "Rendez-vous du soir"; aide: "Sur la chaîne Ciné du soir, un film que vous n'avez pas vu commence à cette heure. L'accueil l'annonce à partir de 18\u00a0h."; cle: "rendez_vous"
                    options: [{ v: "20:50", t: "20 h 50" }, { v: "21:10", t: "21 h 10" }, { v: "", t: "Aucun" }] }
                LigneReglage { titre: "Heures d'antenne de la chaîne Jeunesse"; aide: "En dehors, la chaîne annonce la fin des programmes. Ce n'est pas un verrou : les films restent dans la bibliothèque."; cle: "antenne_jeunesse"
                    options: [{ v: "", t: "Toute la journée" }, { v: "07:00-19:00", t: "7 h à 19 h" }, { v: "08:00-19:30", t: "8 h à 19 h 30" }, { v: "08:00-20:30", t: "8 h à 20 h 30" }] }
                LigneReglage { titre: "Neige au zapping"; aide: "En changeant de chaîne, l'image décroche dans la neige et son souffle, comme sur un poste à tube."; cle: "neige_zapping"
                    options: [{ v: "oui", t: "Oui" }, { v: "non", t: "Non" }] }
                LigneReglage { titre: "Animation d'ouverture"; aide: "Les barres de la mire qui se replient au lancement. Vaut à partir du prochain lancement."; cle: "ouverture"
                    options: [{ v: "complete", t: "Complète" }, { v: "reduite", t: "Logo fixe" }, { v: "aucune", t: "Aucune" }] }
            }

            // ---------- Télécommande sur téléphone ----------
            Column {
                visible: page.section === "telecommande"
                width: parent.width
                spacing: 1.2 * Jetons.u
                Titre { text: "Télécommande" }
                Item {
                    width: parent.width
                    height: Math.max(texteTelecommande.height, choixTelecommande.height) + 1.4 * Jetons.u
                    Column {
                        id: texteTelecommande
                        anchors { left: parent.left; right: choixTelecommande.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                        spacing: 0.15 * Jetons.u
                        Texte { width: parent.width; text: "Piloter Mire depuis un téléphone"; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                        Texte {
                            width: parent.width; color: Jetons.texte2; taille: 0.87 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone
                            text: "Le téléphone ouvre une page servie par ce poste, sur votre réseau seulement. Ni compte ni application à installer. "
                                  + "Au premier usage, Windows peut demander d'autoriser Mire sur le réseau privé."
                        }
                    }
                    Choix {
                        id: choixTelecommande
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        options: [{ v: true, t: "Oui" }, { v: false, t: "Non" }]
                        valeur: telecommande.actif
                        onChoisi: v => telecommande.activer(v)
                    }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                }
                LigneReglage { visible: telecommande.actif; titre: "Regarder sur le téléphone ou la tablette"
                    aide: "L'onglet « Bibliothèque » de la page montre vos rayons et lit les fichiers dans le navigateur de l'appareil, tels quels, sans conversion : un format qu'il ne connaît pas ne se lira que sur le poste. Seuls les appareils reliés par le code y ont accès."
                    cle: "partage"; options: [{ v: "oui", t: "Oui" }, { v: "non", t: "Non" }] }
                Texte { visible: telecommande.erreur !== ""; width: parent.width; text: telecommande.erreur; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                // Pour relier un téléphone : le QR code suffit ; sinon l'adresse, puis le code.
                Row {
                    visible: telecommande.actif
                    spacing: 1.6 * Jetons.u
                    Rectangle {
                        width: page.coteQr; height: width
                        color: Jetons.crete
                        Image { anchors.fill: parent; source: telecommande.qr; smooth: false; fillMode: Image.PreserveAspectFit }
                    }
                    Column {
                        width: Math.max(0, parent.parent.width - page.coteQr - 1.6 * Jetons.u)
                        spacing: 0.5 * Jetons.u
                        Texte { width: parent.width; color: Jetons.texte2; text: "Visez ce carré avec l'appareil photo du téléphone, relié au même Wi-Fi."; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                        Texte { width: parent.width; color: Jetons.texte2; topPadding: 0.6 * Jetons.u; text: "Ou ouvrez cette adresse dans son navigateur :" }
                        Titre { width: parent.width; text: telecommande.adresse.replace("http://", ""); taille: 1.1 * Jetons.u }
                        Texte { width: parent.width; color: Jetons.texte2; topPadding: 0.6 * Jetons.u; text: "puis donnez ce code :" }
                        Titre { text: telecommande.code.replace(/(\d{3})(\d{3})/, "$1 $2"); taille: 1.9 * Jetons.u; font.letterSpacing: 0.1 * Jetons.u }
                        Texte { width: parent.width; color: Jetons.texte2; taille: 0.87 * Jetons.u; text: "Le code change après chaque téléphone relié."; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                    }
                }
                Row {
                    visible: telecommande.actif
                    spacing: 0.8 * Jetons.u
                    Bouton { texte: "Changer le code"; onClique: telecommande.changerCode() }
                    Bouton { visible: telecommande.appareils > 0; texte: "Oublier les téléphones reliés"; onClique: telecommande.oublierAppareils() }
                    Texte {
                        anchors.verticalCenter: parent.verticalCenter; color: Jetons.texte2
                        text: telecommande.appareils === 0 ? "Aucun téléphone relié." : telecommande.appareils === 1 ? "Un téléphone relié." : telecommande.appareils + " téléphones reliés."
                    }
                }
            }

            // ---------- Sous-titres ----------
            Column {
                visible: page.section === "soustitres"
                width: parent.width
                Titre { text: "Sous-titres"; bottomPadding: 0.6 * Jetons.u }
                // Aperçu : une fausse image et sa bande noire, pour juger taille, style et position avant de lancer un film.
                Rectangle {
                    id: apercu
                    readonly property string taille: { reglages.version; return reglages.valeur("st_taille") }
                    readonly property string style: { reglages.version; return reglages.valeur("st_style") }
                    readonly property bool dansLaBande: { reglages.version; return reglages.valeur("st_position") === "bande" }
                    readonly property real hauteurBande: 2.4 * Jetons.u
                    width: parent.width; height: 12 * Jetons.u
                    color: "#000000"
                    clip: true
                    Rectangle { width: parent.width; height: parent.height - apercu.hauteurBande
                        gradient: Gradient { GradientStop { position: 0; color: "#35505f" } GradientStop { position: 1; color: "#121c24" } } }
                    Rectangle {
                        anchors.centerIn: phrase
                        visible: apercu.style === "bandeau"
                        width: phrase.width + Jetons.u; height: phrase.height + 0.3 * Jetons.u
                        color: "#d0000000"
                    }
                    Texte {
                        id: phrase
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: apercu.dansLaBande ? parent.height - apercu.hauteurBande + (apercu.hauteurBande - height) / 2 : parent.height - apercu.hauteurBande - height - 0.8 * Jetons.u
                        text: "On se retrouve à la gare."
                        // Dans la bande noire, la place est comptée : la taille y est plafonnée, comme le fera le lecteur.
                        taille: Math.min(apercu.dansLaBande ? 1.3 * Jetons.u : 99 * Jetons.u, ({ petite: 0.95, moyenne: 1.25, grande: 1.6, tres_grande: 2.0 })[apercu.taille] * Jetons.u)
                        graisse: 600
                        color: apercu.style === "jaune" ? "#e4cf1c" : "#ffffff"
                        style: apercu.style === "bandeau" ? Text.Normal : Text.Outline
                        styleColor: "#000000"
                    }
                }
                Item { width: 1; height: 0.6 * Jetons.u }
                LigneReglage { titre: "Les afficher"; cle: "st_afficher"; options: [{ v: "toujours", t: "Toujours" }, { v: "si_etranger", t: "Si le son n'est pas en français" }, { v: "jamais", t: "Jamais" }] }
                LigneReglage { titre: "Langue"; cle: "st_langue"; options: [{ v: "fr", t: "Français" }, { v: "en", t: "Anglais" }] }
                LigneReglage { titre: "Taille"; cle: "st_taille"; options: [{ v: "petite", t: "Petite" }, { v: "moyenne", t: "Moyenne" }, { v: "grande", t: "Grande" }, { v: "tres_grande", t: "Très grande" }] }
                LigneReglage { titre: "Style"; cle: "st_style"; options: [{ v: "blanc", t: "Blanc bordé" }, { v: "jaune", t: "Jaune" }, { v: "bandeau", t: "Sur bandeau noir" }] }
                LigneReglage { titre: "Position"; cle: "st_position"; options: [{ v: "image", t: "En bas de l'image" }, { v: "bande", t: "Dans la bande noire" }] }
                Note { width: parent.width; text: "La taille et le style valent pour les sous-titres en texte. Ceux qui sont dessinés dans le fichier (DVD, Blu-ray) gardent leur aspect. Le décalage se règle pendant le film et reste attaché au fichier." }
            }

            // ---------- Image et son ----------
            Column {
                visible: page.section === "image-son"
                // Relue à chaque ouverture : un casque branché depuis le lancement doit s'y trouver.
                onVisibleChanged: if (visible) page.sortiesSon = lecteur.sortiesSon()
                width: parent.width
                Titre { text: "Image et son"; bottomPadding: 0.2 * Jetons.u }
                Note { width: parent.width; text: "Un réglage vaut pour tout, pour un dossier, ou pour un seul titre. Le plus précis l'emporte, et le lecteur dit toujours d'où vient la valeur." }
                Rubrique { text: "Regard par défaut" }
                LigneReglage { titre: "Films"; encre: Jetons.rayon("Films").encre; cle: "image@Films"; options: page.regards }
                LigneReglage { titre: "Séries"; encre: Jetons.rayon("Séries").encre; cle: "image@Séries"; options: page.regards }
                LigneReglage { titre: "Vidéos perso"; encre: Jetons.rayon("Vidéos perso").encre; cle: "image@Vidéos perso"; options: page.regards }
                Rubrique { text: "Mire propose, vous décidez" }
                LigneReglage { titre: "Vidéo entrelacée (vieux caméscope, TNT)"; aide: "Supprime l'effet de peigne sur les mouvements."; cle: "desentrelacer"
                    options: [{ v: "seule", t: "Corriger seule" }, { v: "non", t: "Ne rien faire" }] }
                LigneReglage { titre: "Image plus étroite que l'écran (4/3)"; cle: "proposer_format"; options: [{ v: "proposer", t: "Proposer de remplir" }, { v: "non", t: "Ne rien faire" }] }
                Rubrique { text: "Son" }
                // Hors de LigneReglage : les noms d'appareils sont longs, le choix prend toute la largeur.
                Texte { text: "Sortie du son" }
                Note { width: parent.width; topPadding: 0.15 * Jetons.u; bottomPadding: 0.7 * Jetons.u; text: "Le volume est gardé pour chaque sortie." }
                Row {
                    width: parent.width
                    spacing: Jetons.u
                    Choix {
                        width: parent.width - essayerSon.width - parent.spacing
                        options: page.sortiesSon
                        valeur: { reglages.version; return reglages.valeur("sortie_son") }
                        onChoisi: v => reglages.regler("sortie_son", v)
                    }
                    Bouton { id: essayerSon; texte: "Essayer"; onClique: lecteur.essayerSon() }
                }
                Item { width: 1; height: 0.6 * Jetons.u }
                LigneReglage { titre: "Même volume d'un fichier à l'autre"; cle: "volume_egal"; options: [{ v: true, t: "Oui" }, { v: false, t: "Non" }] }
                Rubrique { text: "Réglages particuliers" }
                Item {
                    readonly property var compte: { reglages.version; return reglages.particuliers() }
                    width: corps.width; height: 3.9 * Jetons.u
                    Texte { anchors { left: parent.left; right: remettre.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                        text: parent.compte.titres + parent.compte.dossiers === 0 ? "Aucun titre ni dossier n'a de réglage à lui."
                            : parent.compte.titres + " titre(s) et " + parent.compte.dossiers + " dossier(s) ont leurs propres réglages." }
                    Bouton { id: remettre; visible: parent.compte.titres + parent.compte.dossiers > 0; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        texte: "Tout remettre au général"; onClique: reglages.toutRemettreAuGeneral() }
                }
            }

            // ---------- Famille ----------
            Column {
                id: famille
                visible: page.section === "famille"
                width: parent.width
                property string refus: ""
                property bool pavePose: false      // le pavé du code est montré
                // Les gestes sur un profil passent par ici : chaque changement recharge la liste et détruit la ligne
                // qui l'a demandé, qui ne peut donc plus rien écrire après son appel.
                function appliquer(identifiant, nom, enfant, rayons) { refus = bibliotheque.reglerProfil(identifiant, nom, enfant, rayons) }
                function retirer(identifiant) { refus = bibliotheque.retirerProfil(identifiant) }
                Titre { text: "Famille"; bottomPadding: 0.2 * Jetons.u }
                Note { width: parent.width; text: "À chaque profil ses reprises de lecture, ses « vus » et sa file. La bibliothèque, les playlists et les réglages restent communs. Dès qu'il y a deux profils, Mire demande au lancement qui regarde." }
                Rubrique { text: "Profils" }
                Note { visible: page.profils.length === 0; width: parent.width; topPadding: 0; text: "Aucun profil : tout le monde partage les mêmes reprises. Le premier profil créé garde l'historique de ce poste." }
                Repeater {
                    model: page.profils
                    Column {
                        id: ligneProfil
                        required property var modelData
                        width: corps.width
                        topPadding: 0.5 * Jetons.u
                        bottomPadding: 0.5 * Jetons.u
                        spacing: 0.5 * Jetons.u
                        property bool enRenommage: false
                        function regler(enfant, rayons) { famille.appliquer(modelData.id, modelData.nom, enfant, rayons) }
                        // Un prénom refusé (vide, trop long, déjà pris) laisse le champ ouvert, avec la raison dessous ;
                        // accepté, la liste se recharge et la ligne revient avec son nouveau prénom.
                        function renommer() { famille.appliquer(modelData.id, nouveauNom.text, modelData.enfant, modelData.rayons) }
                        Row {
                            width: parent.width
                            spacing: Jetons.u
                            Item {
                                width: parent.width - genre.width - renommer.width - retirer.width - 3 * parent.spacing
                                height: 2.9 * Jetons.u
                                Texte { visible: !ligneProfil.enRenommage; width: parent.width; anchors.verticalCenter: parent.verticalCenter
                                    text: ligneProfil.modelData.nom + (ligneProfil.modelData.actif ? "  ·  en cours" : ""); graisse: 600 }
                                TextField {
                                    id: nouveauNom
                                    visible: ligneProfil.enRenommage
                                    width: Math.min(parent.width, 16 * Jetons.u); height: parent.height
                                    Accessible.name: "Nouveau prénom de " + ligneProfil.modelData.nom
                                    font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                                    color: Jetons.texte; leftPadding: 0.9 * Jetons.u
                                    background: Rectangle { color: Jetons.surface; border.width: nouveauNom.activeFocus ? 0.2 * Jetons.u : 1; border.color: nouveauNom.activeFocus ? Jetons.crete : Jetons.traitChamp }
                                    onAccepted: ligneProfil.renommer()
                                    Keys.onEscapePressed: { ligneProfil.enRenommage = false; famille.refus = "" }
                                }
                            }
                            Choix {
                                id: genre
                                options: [{ v: false, t: "Adulte" }, { v: true, t: "Enfant" }]
                                valeur: ligneProfil.modelData.enfant
                                onChoisi: v => ligneProfil.regler(v, ligneProfil.modelData.rayons)
                            }
                            Bouton {
                                id: renommer
                                texte: ligneProfil.enRenommage ? "Valider" : "Renommer"
                                onClique: {
                                    if (ligneProfil.enRenommage) { ligneProfil.renommer(); return }
                                    nouveauNom.text = ligneProfil.modelData.nom
                                    ligneProfil.enRenommage = true
                                    nouveauNom.forceActiveFocus()
                                    nouveauNom.selectAll()
                                }
                            }
                            Bouton { id: retirer; texte: "Retirer"; onClique: famille.retirer(ligneProfil.modelData.id) }
                        }
                        // Profil enfant : les rayons qu'il voit. Rien de coché, il ne voit rien.
                        Flow {
                            visible: ligneProfil.modelData.enfant
                            width: parent.width
                            spacing: 0.5 * Jetons.u
                            Texte { height: 2.9 * Jetons.u; verticalAlignment: Text.AlignVCenter; color: Jetons.texte2; text: "Il voit" }
                            Repeater {
                                model: page.rayonsDeFichiers
                                Bouton {
                                    required property string modelData
                                    readonly property bool coche: ligneProfil.modelData.rayons.includes(modelData)
                                    texte: modelData
                                    retenu: coche
                                    Accessible.role: Accessible.CheckBox
                                    Accessible.checkable: true
                                    Accessible.checked: coche
                                    onClique: ligneProfil.regler(true, coche ? ligneProfil.modelData.rayons.filter(r => r !== modelData)
                                                                              : ligneProfil.modelData.rayons.concat([modelData]))
                                }
                            }
                        }
                        Rectangle { width: parent.width; height: 1; color: Jetons.trait }
                    }
                }
                Item { width: 1; height: 0.6 * Jetons.u }
                Row {
                    spacing: 0.6 * Jetons.u
                    TextField {
                        id: prenom
                        width: 16 * Jetons.u; height: 2.9 * Jetons.u
                        placeholderText: "Prénom"
                        Accessible.name: "Prénom du nouveau profil"
                        font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                        color: Jetons.texte; leftPadding: 0.9 * Jetons.u
                        background: Rectangle { color: Jetons.surface; border.width: prenom.activeFocus ? 0.2 * Jetons.u : 1; border.color: prenom.activeFocus ? Jetons.crete : Jetons.traitChamp }
                        onAccepted: ajouterProfil.clique()
                    }
                    Bouton { id: ajouterProfil; texte: "Ajouter ce profil"
                        onClique: { famille.refus = bibliotheque.creerProfil(prenom.text); if (famille.refus === "") prenom.text = "" } }
                }
                Item { width: 1; height: famille.refus !== "" ? 0.8 * Jetons.u : 0 }
                Refus { width: parent.width; text: famille.refus }
                Rubrique { text: "Code parental" }
                Note { width: parent.width; topPadding: 0; text: page.aUnCode ? "Un code de quatre chiffres est demandé pour quitter un profil enfant."
                    : "Sans code, un enfant peut passer sur le profil d'un adulte. Avec un code, quitter un profil enfant le demande." }
                Item { width: 1; height: 0.8 * Jetons.u }
                Row {
                    visible: !famille.pavePose
                    spacing: 0.6 * Jetons.u
                    Bouton { texte: page.aUnCode ? "Changer le code" : "Définir un code"; onClique: { paveReglages.vider(); famille.pavePose = true; Qt.callLater(paveReglages.prendreFocus) } }
                    Bouton { visible: page.aUnCode; texte: "Retirer le code"; onClique: famille.refus = bibliotheque.poserCodeParental("") }
                }
                PaveCode {
                    id: paveReglages
                    visible: famille.pavePose
                    invite: "Nouveau code, quatre chiffres"
                    onComplet: code => { famille.refus = bibliotheque.poserCodeParental(code); famille.pavePose = false }
                    onAbandon: famille.pavePose = false
                }
            }

            // ---------- Bibliothèque ----------
            Column {
                visible: page.section === "bibliotheque"
                width: parent.width
                Titre { text: "Bibliothèque"; bottomPadding: 0.6 * Jetons.u }
                Texte { text: "Emplacement sur ce poste" }
                Texte { width: parent.width; color: Jetons.texte2; text: Jetons.cheminNatif(application.dossierDonnees); elide: Text.ElideMiddle }
                Rubrique { text: "Ce que Mire montre" }
                LigneReglage { titre: "Épisodes pas encore vus"; aide: "Flouter leur image garde la surprise. Le titre reste lisible."; cle: "episodes_flous"
                    options: [{ v: "non", t: "Image nette" }, { v: "oui", t: "Image floutée" }] }
                LigneReglage { titre: "Accueil : cacher ce qui est déjà vu"; aide: "Dans « Ajoutés récemment » et « Vidéos perso ». La rangée « Films » le fait déjà."; cle: "accueil_sans_vus"
                    options: [{ v: "non", t: "Tout montrer" }, { v: "oui", t: "Cacher le vu" }] }
            }

            // ---------- Sauvegarde et postes ----------
            Column {
                visible: page.section === "sauvegarde"
                width: parent.width
                Titre { text: "Sauvegarde et postes"; bottomPadding: 0.2 * Jetons.u }
                Rubrique { text: "Sauvegarde"; topPadding: 0.8 * Jetons.u }
                Note { width: parent.width; text: "Positions de lecture, playlists et réglages, copiés dans un dossier « Sauvegarde Mire » à l'endroit choisi (votre NAS, par exemple). Vos fichiers ne sont pas copiés." }
                Item { width: 1; height: 0.8 * Jetons.u }
                Row {
                    spacing: 0.6 * Jetons.u
                    Bouton { texte: "Sauvegarder"; onClique: { choixDossierBibliotheque.action = "sauvegarder"; choixDossierBibliotheque.open() } }
                    Bouton { texte: "Restaurer"; onClique: { choixDossierBibliotheque.action = "restaurer"; choixDossierBibliotheque.open() } }
                }
                // Sauvegardes automatiques : une par jour de lancement, sur ce poste (voir sauvegarde.py).
                Note { visible: page.sauvegardesAuto.length > 0; width: parent.width; topPadding: 0.8 * Jetons.u
                       text: "Mire garde aussi une copie de sa bibliothèque à chaque jour d'utilisation, sur ce poste. Les cinq dernières :" }
                Repeater {
                    model: page.sauvegardesAuto
                    Row {
                        id: ligneSauvegarde
                        required property var modelData
                        // Deux appuis : revenir en arrière efface ce qui a été fait depuis ce jour-là.
                        property bool aConfirmer: false
                        spacing: 0.6 * Jetons.u
                        topPadding: 0.4 * Jetons.u
                        Bouton {
                            texte: ligneSauvegarde.aConfirmer ? "Confirmer le retour au " + ligneSauvegarde.modelData.jour : "Revenir au " + ligneSauvegarde.modelData.jour
                            onClique: {
                                if (!ligneSauvegarde.aConfirmer) { ligneSauvegarde.aConfirmer = true; return }
                                page.messageSauvegarde = bibliotheque.revenirASauvegarde(ligneSauvegarde.modelData.fichier)
                                ligneSauvegarde.aConfirmer = false
                            }
                        }
                        Bouton { visible: ligneSauvegarde.aConfirmer; texte: "Annuler"; onClique: ligneSauvegarde.aConfirmer = false }
                    }
                }
                Note { visible: page.messageSauvegarde !== ""; width: parent.width; color: Jetons.texte; text: page.messageSauvegarde; topPadding: 0.6 * Jetons.u }
                Rubrique { text: "Plusieurs postes" }
                Note { width: parent.width; text: "Choisissez un dossier commun (sur votre NAS, par exemple), le même sur chaque poste. Mire y dépose ses positions de lecture, ses playlists et vos corrections à l'ouverture et à la fermeture, et reprend celles des autres postes : un film commencé au salon se reprend au bureau, une série rangée ici l'est aussi là-bas. Chaque poste garde sa propre bibliothèque." }
                Texte { visible: synchro.dossier !== ""; width: parent.width; color: Jetons.texte2; text: Jetons.cheminNatif(synchro.dossier); elide: Text.ElideMiddle; topPadding: 0.6 * Jetons.u }
                Item { width: 1; height: 0.8 * Jetons.u }
                Row {
                    spacing: 0.6 * Jetons.u
                    Bouton { texte: synchro.dossier === "" ? "Choisir le dossier commun" : "Changer de dossier"; onClique: choixDossierSynchro.open() }
                    Bouton { visible: synchro.dossier !== ""; texte: "Synchroniser maintenant"; onClique: synchro.synchroniser() }
                    Bouton { visible: synchro.dossier !== ""; texte: "Arrêter"; onClique: synchro.arreter() }
                }
                Note { visible: synchro.message !== ""; width: parent.width; color: Jetons.texte; text: synchro.message }
                FolderDialog { id: choixDossierSynchro; title: "Dossier commun à vos postes"; onAccepted: synchro.choisirDossier(selectedFolder) }
                Rubrique { text: "Playlists en fichiers" }
                Note { width: parent.width; text: "Une liste .m3u8 par playlist, lisible aussi par VLC ou Kodi." }
                Item { width: 1; height: 0.8 * Jetons.u }
                Row {
                    spacing: 0.6 * Jetons.u
                    Bouton { texte: "Exporter"; onClique: { choixDossierBibliotheque.action = "exporter"; choixDossierBibliotheque.open() } }
                    Bouton { texte: "Importer une liste"; onClique: choixListe.open() }
                }
                Note { visible: page.messageBibliotheque !== ""; width: parent.width; color: Jetons.texte; text: page.messageBibliotheque }
                FolderDialog {
                    id: choixDossierBibliotheque
                    property string action
                    title: action === "restaurer" ? "Dossier où se trouve la sauvegarde" : action === "exporter" ? "Dossier où écrire les listes" : "Dossier où ranger la sauvegarde"
                    onAccepted: {
                        if (action === "exporter") page.messageBibliotheque = bibliotheque.exporterPlaylists(selectedFolder)
                        else page.messageSauvegarde = action === "sauvegarder" ? bibliotheque.sauvegarder(selectedFolder) : bibliotheque.restaurer(selectedFolder)
                    }
                }
                FileDialog {
                    id: choixListe
                    title: "Liste de lecture à importer"
                    nameFilters: ["Listes de lecture (*.m3u *.m3u8)"]
                    onAccepted: page.messageBibliotheque = bibliotheque.importerPlaylist(selectedFile)
                }
            }

            // ---------- Vie privée : ce qui sort du poste, dans une section à soi (c'était le bas d'un fourre-tout) ----------
            Column {
                visible: page.section === "vie-privee"
                width: parent.width
                Titre { text: "Vie privée"; bottomPadding: 0.6 * Jetons.u }
                LigneReglage { visible: fiches.aUneCle(); titre: "Jaquettes et résumés en ligne"; aide: "Mire envoie à TMDB le titre et l'année de vos films et séries. Jamais vos vidéos perso ni votre musique."; cle: "fiches_en_ligne"
                    options: [{ v: true, t: "Oui" }, { v: false, t: "Non" }]
                    // Sur « Non », le bouton de la clé gardée est loin à droite : la règle de voisinage lui préférait le sommaire.
                    Keys.onDownPressed: event => { if (boutonRevenir.visible && !page.fichesActives) boutonRevenir.forceActiveFocus(); else event.accepted = false } }
                // Où en est la recherche, et de quoi la relancer (après une coupure du réseau, par exemple).
                Row {
                    visible: fiches.aUneCle() && page.fichesActives
                    spacing: 0.9 * Jetons.u
                    topPadding: 0.6 * Jetons.u
                    bottomPadding: 0.6 * Jetons.u
                    Bouton { id: boutonRelancer; texte: "Relancer la recherche"; onClique: fiches.relancer()
                        // Le texte d'aide de la clé sépare ce bouton du champ : sans ce lien, la télécommande irait au sommaire.
                        KeyNavigation.down: votreCle.visible ? (page.cleRefusee ? champCle : boutonRevenir) : null }
                    // Une clé refusée se dit comme un refus (filet blanc, gras) ; « pas de réseau » reste une phrase ordinaire.
                    Refus {
                        anchors.verticalCenter: boutonRelancer.verticalCenter
                        width: corps.width - boutonRelancer.width - parent.spacing
                        visible: page.cleRefusee && page.etatFiches !== ""
                        text: visible ? page.etatFiches : ""
                    }
                    Texte {
                        visible: !(page.cleRefusee && page.etatFiches !== "")
                        anchors.verticalCenter: boutonRelancer.verticalCenter
                        text: page.fichesRestantes > 1 ? "Recherche en cours : " + page.fichesRestantes + " fiches restantes."
                            : page.fichesRestantes === 1 ? "Recherche en cours : une fiche restante."
                            : page.etatFiches !== "" ? page.etatFiches : "Toutes les fiches sont à jour."
                    }
                }
                Connections {
                    target: fiches
                    function onAvance() {
                        page.fichesRestantes = fiches.restant(); page.etatFiches = fiches.etat(); page.fichesActives = fiches.actives()
                        page.cleRefusee = fiches.cleRefusee(); page.clePerso = fiches.aUneClePerso()
                    }
                }
                // Votre clé TMDB : n'apparaît que si TMDB refuse la clé employée, ou si l'utilisateur en a saisi une.
                // Recherche sur « Non », la saisie n'a pas d'objet ; une clé déjà gardée tient en une ligne, pour pouvoir y renoncer.
                // Le champ masque ce qu'on y colle et n'a pas de bouton pour l'afficher : la clé ne se lit jamais à l'écran.
                Column {
                    id: votreCle
                    visible: fiches.aUneCle() && (page.clePerso || page.cleRefusee && page.fichesActives)
                    width: parent.width
                    topPadding: 0.6 * Jetons.u
                    bottomPadding: 0.6 * Jetons.u
                    spacing: 0.3 * Jetons.u
                    // Recherche sur « Non » : le filet de la ligne au-dessus suffit, un second le doublerait.
                    Rectangle { visible: page.fichesActives; width: parent.width; height: 1; color: Jetons.trait }
                    Item {
                        width: parent.width
                        height: Math.max(texteCle.height, boutonRevenir.visible ? boutonRevenir.height : 0)
                        Column {
                            id: texteCle
                            anchors { left: parent.left; right: boutonRevenir.visible ? boutonRevenir.left : parent.right; rightMargin: Jetons.u }
                            topPadding: 0.6 * Jetons.u
                            Texte { text: "Votre clé TMDB"; graisse: 600; color: Jetons.crete }
                            Note {
                                width: parent.width; topPadding: 0.2 * Jetons.u
                                text: !page.fichesActives ? "Gardée sur ce poste, sans emploi tant que la recherche est sur « Non »."
                                    : page.clePerso && !page.cleRefusee
                                    ? "Mire emploie la clé que vous avez saisie."
                                    : "Créez un compte gratuit sur themoviedb.org, puis copiez votre « API Read Access Token » (paramètres du compte, rubrique API). Mire la garde sur ce poste seulement, ne l'envoie qu'à TMDB et ne l'affiche jamais."
                            }
                        }
                        Bouton {
                            id: boutonRevenir
                            visible: page.clePerso
                            anchors { right: parent.right; top: parent.top; topMargin: 0.6 * Jetons.u }
                            texte: "Revenir à la clé de Mire"
                            onClique: {
                                // Ce bouton s'efface en servant : le focus passe à l'élément d'avant, sinon la télécommande n'a plus rien en main.
                                if (activeFocus) nextItemInFocusChain(false).forceActiveFocus()
                                page.refusCle = ""
                                fiches.oublierClePerso()
                            }
                            KeyNavigation.up: page.fichesActives ? boutonRelancer : null
                            Keys.onUpPressed: event => { if (page.fichesActives) event.accepted = false; else nextItemInFocusChain(false).forceActiveFocus() }
                        }
                    }
                    Row {
                        visible: page.cleRefusee && page.fichesActives
                        spacing: 0.6 * Jetons.u
                        topPadding: 0.3 * Jetons.u
                        TextField {
                            id: champCle
                            activeFocusOnTab: true          // atteint aux flèches en Canapé (Principal.atteignables)
                            width: Math.min(26 * Jetons.u, corps.width - boutonUtiliser.width - parent.spacing); height: 2.9 * Jetons.u
                            echoMode: TextInput.Password
                            passwordCharacter: "•"
                            // Ni correction, ni suggestion, ni mémoire du clavier : c'est un secret.
                            inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                            placeholderText: "Collez votre clé ici"
                            placeholderTextColor: Jetons.texte2
                            font.family: Jetons.policeTexte; font.pixelSize: Jetons.u
                            color: Jetons.texte; leftPadding: 0.9 * Jetons.u
                            Accessible.name: "Votre clé TMDB, masquée"
                            background: Rectangle { color: Jetons.fond; border.width: champCle.activeFocus ? 0.2 * Jetons.u : 1; border.color: champCle.activeFocus ? Jetons.crete : Jetons.traitChamp }
                            onAccepted: boutonUtiliser.clique()
                            KeyNavigation.up: boutonRelancer
                            onTextChanged: page.refusCle = ""
                        }
                        Bouton {
                            id: boutonUtiliser
                            texte: "Utiliser cette clé"
                            principal: champCle.text.trim() !== ""      // le blanc plein attend qu'il y ait une clé à utiliser
                            onClique: {
                                if (!champCle.text.trim()) return
                                page.refusCle = fiches.poserClePerso(champCle.text)
                                if (page.refusCle === "") champCle.clear()      // gardée : rien ne reste dans le champ
                            }
                        }
                    }
                    Refus { width: parent.width; text: page.fichesActives ? page.refusCle : "" }
                }
                Rubrique { text: "Ce qui sort du poste, et ce qui n'en sort pas" }
                Repeater {
                    model: page.pointsViePrivee
                    delegate: Item {
                        id: point
                        required property var modelData
                        readonly property real colonne: Jetons.canape ? 0 : 9 * Jetons.u
                        width: parent.width
                        height: textePoint.y + textePoint.height + 0.7 * Jetons.u
                        Texte { id: nomPoint; y: 0.7 * Jetons.u; text: point.modelData.nom; graisse: 600 }
                        Note {
                            id: textePoint
                            topPadding: 0
                            x: point.colonne; y: Jetons.canape ? nomPoint.y + nomPoint.height + 0.2 * Jetons.u : nomPoint.y + 0.05 * Jetons.u
                            width: parent.width - x
                            lineHeight: 1.15
                            text: point.modelData.texte
                        }
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                    }
                }
                // Attribution demandée par TMDB : son logo, non modifié et plus discret que celui de Mire, avec sa mention.
                Row {
                    visible: fiches.aUneCle()
                    width: parent.width
                    spacing: 0.8 * Jetons.u
                    topPadding: 0.8 * Jetons.u
                    Image {
                        id: logoTmdb
                        anchors.verticalCenter: mentionTmdb.verticalCenter
                        height: 0.8 * Jetons.u
                        width: height * implicitWidth / Math.max(1, implicitHeight)
                        source: "../icone/tmdb.svg"
                        // Dessiné plus grand que l'affichage : le logo reste net en canapé et sur un écran dense.
                        sourceSize.height: 96
                    }
                    Note { id: mentionTmdb; topPadding: 0; width: parent.width - logoTmdb.width - parent.spacing; text: "This product uses the TMDB API but is not endorsed or certified by TMDB." }
                }
            }

            // ---------- À propos ----------
            Column {
                visible: page.section === "apropos"
                width: parent.width
                Titre { text: "À propos"; bottomPadding: 0.6 * Jetons.u }
                // En-tête : le logo de l'éditeur à gauche, la version et la présentation à droite.
                Row {
                    width: parent.width
                    spacing: 1.1 * Jetons.u
                    Image {
                        id: logoEditeur
                        source: "../icone/icare_dedale.png"
                        // Haut comme sur la maquette validée (environ 110 px au Bureau) ; en Canapé l'unité
                        // grandit déjà avec l'écran, d'où un facteur plus petit.
                        height: (Jetons.canape ? 5.5 : 7) * Jetons.u
                        width: height * implicitWidth / Math.max(1, implicitHeight)
                        fillMode: Image.PreserveAspectFit
                        smooth: true
                        mipmap: true            // l'image est réduite près de cinq fois : sans cela, ses traits fins scintillent
                        Accessible.ignored: true // le texte d'à côté dit déjà « Icare & Dédale »
                    }
                    Column {
                        width: parent.width - logoEditeur.width - parent.spacing
                        anchors.verticalCenter: logoEditeur.verticalCenter
                        Texte { width: parent.width; text: "Mire " + application.version }
                        Note { width: parent.width; topPadding: 0.2 * Jetons.u; text: "Un lecteur de bureau et de salon pour vos films, vos séries, vos vidéos et votre musique." }
                        Note { width: parent.width; topPadding: 0.2 * Jetons.u; text: "Édité par Icare & Dédale" }
                    }
                }
                Item { width: 1; height: 0.8 * Jetons.u }
                Row {
                    spacing: 0.6 * Jetons.u
                    Bouton { texte: "Refaire les réglages de départ"; onClique: { page.oublierPartage(); page.demanderDepart() } }
                    Bouton { texte: "Revoir la visite"; onClique: { page.oublierPartage(); page.demanderVisite() } }
                }
                Rubrique { text: "En cas de problème" }
                Note { width: parent.width; topPadding: 0; text: "Mire note ses erreurs dans un journal, sur ce poste. Il n'est jamais envoyé nulle part. Il peut contenir des noms de vos fichiers : relisez-le avant de le transmettre à quelqu'un." }
                Item { width: 1; height: 0.8 * Jetons.u }
                Bouton { texte: "Ouvrir le dossier du journal"; onClique: Qt.openUrlExternally(application.dossierJournal) }
                Rubrique { text: "Ce que Mire utilise" }
                Repeater {
                    model: page.composants
                    delegate: Item {
                        width: parent.width
                        height: ligneComposant.height + 1.1 * Jetons.u
                        Column {
                            id: ligneComposant
                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
                            spacing: 0.15 * Jetons.u
                            Texte { width: parent.width; text: modelData.nom; graisse: 600 }
                            Texte { width: parent.width; color: Jetons.texte2; taille: 0.87 * Jetons.u; wrapMode: Text.WordWrap; elide: Text.ElideNone
                                text: [modelData.role, modelData.licence, modelData.site].filter(Boolean).join(" · ") }
                        }
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                    }
                }
                Note { width: parent.width; text: "mpv, FFmpeg et Qt sont des logiciels libres sous licence LGPL. Ils sont livrés en fichiers séparés dans le dossier de Mire : vous pouvez les remplacer par vos propres versions. Leur code source se trouve sur les sites indiqués ; le fichier LICENCES.txt du dossier de Mire donne la version et la licence de chaque bibliothèque." }
                Note { width: parent.width; text: "This product uses the TMDB API but is not endorsed or certified by TMDB." }
            }
        }
    }
}
