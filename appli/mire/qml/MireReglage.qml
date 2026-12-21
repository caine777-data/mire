// Mire de réglage : le tour de départ. Cinq étapes, et chacune règle vraiment quelque chose
// (mode Bureau ou Canapé, dossiers des rayons, sortie du son), si bien qu'à la fin Mire est prête.
// Elle s'ouvre seule au premier lancement tant qu'aucun dossier n'est déclaré (voir Principal.qml),
// puis à la demande depuis Réglages, « À propos ». Rien n'est obligatoire : chaque étape se passe.
// Elle attend dans « hote » la fenêtre principale (id « fenetre »), pour son sélecteur de dossier.
import QtQuick
import Mire

Rectangle {
    id: mire
    required property var hote
    property bool ouverte: false
    property int etape: 0
    // Le nom de chaque étape, écrit dans sa case en bas de mire : on sait où l'on est et ce qui reste.
    readonly property var nomsEtapes: ["Écran", "Films", "Autres rayons", "Son", "Prêt"]
    signal fermer()

    readonly property int nombreEtapes: 5
    // Les rayons de l'étape 3, dans l'ordre de la colonne. Films a son étape à lui : c'est le rayon
    // qui interroge TMDB, il faut pouvoir le dire avant de choisir le dossier.
    readonly property var autresRayons: ["Séries", "Vidéos perso", "Musique"]
    // Sources déclarées ([{ chemin, rayon, nombre }]), relues à chaque dossier ajouté ou parcouru.
    property var sources: []
    property var sorties: []
    property bool fichesEnLigne: true

    // --- Dossiers partagés de la maison (étapes 2 et 3). Rien ne part sur le réseau avant « Chercher sur le réseau ». ---
    property string systeme: Qt.platform.os   // modifiable : les essais jouent les autres systèmes
    readonly property bool surMac: systeme === "osx"
    // Sous Linux, Mire ne sait ni lister ni ouvrir un partage : pas de bouton qui ne mènerait à rien.
    readonly property bool rechercheOfferte: systeme === "windows" || surMac
    property string recherche: ""             // "" | "encours" | "finie"
    property int etapeCherchee: -1            // une réponse arrivée après un changement d'étape est laissée de côté
    property var trouves: []                  // [{ poste, partage }]
    property var fermes: []                   // appareils qui demandent un mot de passe
    property var ajoutes: ({})                // clé d'un dossier trouvé -> rayon où il vient d'être ajouté
    property var demande: null                // partage en cours d'ouverture : { dossier, rayon, direct }
    property string messageReseau: ""
    property string rayonVise: "Séries"       // étape 3 : le rayon qui reçoit les dossiers ajoutés
    readonly property string rayonDeLEtape: etape === 1 ? "Films" : rayonVise
    // Un seul appareil, fermé : une phrase et un bouton. Sinon tout tient dans la même liste.
    readonly property bool fermeSeul: recherche === "finie" && trouves.length === 0 && fermes.length === 1
    readonly property bool listeOuverte: recherche === "finie" && !fermeSeul && trouves.length + fermes.length > 0
    readonly property var lignesTrouvees: listeOuverte ? trouves.map(d => ({ poste: d.poste, partage: d.partage, ferme: false }))
                                                          .concat(fermes.map(p => ({ poste: p, partage: "", ferme: true }))) : []

    function cleDe(dossier) { return dossier.poste + "/" + dossier.partage }
    function chercher() {
        if (recherche === "encours") return
        fermerRecherche()
        recherche = "encours"
        etapeCherchee = etape
        // Le bouton prend le focus même à la souris : c'est lui qui dira, à la réponse, si l'on attend encore ici.
        boutonChercher.forceActiveFocus()
        reseau.chercherDossiers()
    }
    function fermerRecherche() {
        recherche = ""; messageReseau = ""
        trouves = []; fermes = []; ajoutes = {}
        demande = null
    }
    function revenirDeLaListe() { fermerRecherche(); boutonChercher.forceActiveFocus() }
    // « direct » : le dossier partagé entier rejoint le rayon ; sinon le sélecteur s'ouvre dedans.
    function prendre(dossier, direct) {
        if (demande !== null || hote.profilEnfant) return
        messageReseau = ""
        demande = { dossier: dossier, rayon: rayonDeLEtape, direct: direct }
        reseau.ouvrirPartage(dossier.poste, dossier.partage)
    }
    function donnerMotDePasse(poste) {
        messageReseau = reseau.demanderMotDePasse(poste) ? "" : "« " + poste + " » n'a pas pu être ouvert."
        // Au retour dans Mire, le geste suivant est de chercher à nouveau (sur Mac, de choisir le dossier monté).
        if (surMac && boutonFilms.visible) boutonFilms.forceActiveFocus(); else boutonChercher.forceActiveFocus()
    }
    readonly property string phraseMotDePasse: surMac
        ? "Ouvrez-le dans le Finder, puis revenez choisir son dossier. Mire ne voit pas le mot de passe."
        : "Donnez-le à Windows en cochant « Mémoriser », puis cherchez à nouveau. Mire ne le voit pas."
    readonly property string phraseTrouves: {
        const n = trouves.length
        if (n === 0) return fermes.length + " appareils demandent un mot de passe. " + phraseMotDePasse
        const compte = n + (n > 1 ? " dossiers trouvés. " : " dossier trouvé. ")
        return compte + (etape === 1 ? "Ajoutez celui de vos films, ou choisissez un dossier dedans."
                                     : "Choisissez le rayon, puis ajoutez le dossier ou choisissez dedans.")
    }
    Connections {
        target: reseau
        enabled: mire.ouverte
        function onDossiersTrouves(dossiers, refus) {
            if (mire.recherche !== "encours" || mire.etape !== mire.etapeCherchee) return
            const attendu = boutonChercher.activeFocus
            mire.trouves = dossiers; mire.fermes = refus
            mire.recherche = "finie"
            // Parti sur un autre bouton entre-temps, on n'a pas à voir le focus sauter sous le doigt.
            if (attendu) Qt.callLater(() => {
                if (mire.fermeSeul) boutonMotDePasse.forceActiveFocus()
                else if (mire.listeOuverte) listeTrouves.itemAt(0).prendreFocus(false)
            })
        }
        function onPartagePret(poste, partage, depart, message) {
            const voulu = mire.demande
            // Demandé depuis la page Réglages, ou pour un partage abandonné depuis : monter un partage prend parfois longtemps.
            if (voulu === null || voulu.dossier.poste !== poste || voulu.dossier.partage !== partage) return
            mire.demande = null
            mire.messageReseau = message
            if (!depart) return
            if (!voulu.direct) { mire.hote.choisirDossier(voulu.rayon, depart); return }
            const suivants = Object.assign({}, mire.ajoutes)
            suivants[mire.cleDe(voulu.dossier)] = voulu.rayon
            mire.ajoutes = suivants
            bibliotheque.ajouterDossier(depart, voulu.rayon)
        }
    }

    function relire() {
        const avant = sourcesDe("Films").length
        sources = bibliotheque.dossiers()
        // Un dossier de films vient d'arriver : la liste a servi, elle laisse sa place aux affiches.
        if (listeOuverte && etape === 1 && sourcesDe("Films").length > avant) { fermerRecherche(); Qt.callLater(prendreFocus) }
    }
    function sourcesDe(rayon) { return sources.filter(s => s.rayon === rayon) }
    // Ce que l'étape a déjà obtenu, en une ligne : « D:\Films · 42 titres ».
    function resume(rayon) {
        return sourcesDe(rayon).map(s => Jetons.cheminNatif(s.chemin) + " · " + s.nombre + (s.nombre > 1 ? " titres" : " titre")).join("\n")
    }
    function aller(rang) {
        etape = Math.max(0, Math.min(nombreEtapes - 1, rang))
        fermerRecherche()
        rayonVise = autresRayons.find(r => sourcesDe(r).length === 0) || autresRayons[0]
        Qt.callLater(prendreFocus)
    }
    // Le focus se pose sur le bouton qui fait avancer : OK, OK, OK suffit à traverser le tour.
    function prendreFocus() { if (ouverte) suite.forceActiveFocus() }
    function dedans(element) {
        for (let e = element; e; e = e.parent) if (e === mire) return true
        return false
    }
    // Flèches et télécommande : on suit l'ordre de tabulation, sans jamais sortir de la mire
    // (l'interface reste vivante dessous, elle ne doit pas recevoir le focus).
    function deplacer(enAvant, depart) {
        const depuis = depart || hote.activeFocusItem
        if (!depuis || !dedans(depuis)) { prendreFocus(); return }
        const cible = depuis.nextItemInFocusChain(enAvant)
        if (cible && dedans(cible)) cible.forceActiveFocus()
    }

    onOuverteChanged: if (ouverte) {
        etape = 0
        fermerRecherche()
        relire()
        sorties = lecteur.sortiesSon()
        fichesEnLigne = reglages.valeur("fiches_en_ligne") === true
        Qt.callLater(prendreFocus)
    } else fermerRecherche()        // une liste restée ouverte retiendrait Retour au tour suivant
    Connections {
        target: bibliotheque
        enabled: mire.ouverte
        function onDossiersChanged() { mire.relire() }
    }
    // Passer en mode Canapé change toutes les tailles : le focus est reposé une fois la mise en page refaite.
    Connections {
        target: Jetons
        enabled: mire.ouverte
        function onCanapeChanged() { Qt.callLater(mire.prendreFocus) }
    }

    visible: ouverte
    color: Jetons.fond
    Accessible.role: Accessible.Dialog
    Accessible.name: "Réglages de départ, étape " + (etape + 1) + " sur " + nombreEtapes
    // Avale clics, survol et molette : ce qui est dessous ne doit pas réagir pendant le tour.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true; onWheel: wheel => wheel.accepted = true }
    // Retour remonte d'un cran : il ferme d'abord la liste des dossiers trouvés. Sans elle, il quitte le tour (raccourci de Principal.qml).
    function estRetour(event) { return event.key === Qt.Key_Escape || event.key === Qt.Key_Backspace || event.key === Qt.Key_Back }
    Keys.onPressed: event => { if (listeOuverte && estRetour(event)) { event.accepted = true; revenirDeLaListe() } }
    Keys.onUpPressed: deplacer(false)
    Keys.onLeftPressed: deplacer(false)
    Keys.onDownPressed: deplacer(true)
    Keys.onRightPressed: deplacer(true)

    // La mire : les sept barres en plein cadre. La vague les parcourt tant que Mire range des fichiers.
    Barres {
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: progression.top }
        enTravail: mire.hote.activite !== "" || mire.recherche === "encours"
    }

    // Bas de mire : une case par étape, avec son nom. En cours, le blanc de crête ; faite, le filet blanc.
    // Pas d'encre ici : les encres nomment les rayons, jamais un état.
    Row {
        id: progression
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 3 * Jetons.u
        Repeater {
            model: mire.nombreEtapes
            Rectangle {
                id: caseEtape
                required property int index
                readonly property bool enCours: index === mire.etape
                readonly property bool faite: index < mire.etape
                width: progression.width / mire.nombreEtapes
                height: progression.height
                color: enCours ? Jetons.crete : faite ? Jetons.surface2 : Jetons.surface
                border.width: 1
                border.color: enCours ? Jetons.crete : Jetons.fond
                // Le filet de l'étape faite est posé en retrait : le bord extérieur reste le joint noir entre les cases.
                Rectangle {
                    visible: caseEtape.faite
                    anchors.fill: parent
                    anchors.margins: 1
                    color: "transparent"
                    border.width: 1
                    border.color: Jetons.crete
                }
                Texte {
                    // L'étape est déjà dite par le nom accessible de la mire.
                    Accessible.ignored: true
                    anchors.centerIn: parent
                    width: parent.width - Jetons.u
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: mire.nomsEtapes[caseEtape.index]
                    taille: 0.87 * Jetons.u
                    graisse: caseEtape.enCours ? 700 : 400
                    color: caseEtape.enCours ? Jetons.fond : Jetons.texte2
                }
            }
        }
    }

    Rectangle {
        id: cartouche
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -progression.height / 2
        width: Math.min(46 * Jetons.u, parent.width * 0.86)
        height: contenu.height + 3.6 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.crete
        // Filet de sécurité pour un petit écran en mode Canapé : le cartouche rétrécit plutôt que de déborder.
        scale: Math.min(1, (mire.height - progression.height - 2 * Jetons.u) / height)

        Column {
            id: contenu
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 2 * Jetons.u }
            spacing: Jetons.u

            Texte { color: Jetons.texte2; taille: 0.87 * Jetons.u; text: "Réglage " + (mire.etape + 1) + " sur " + mire.nombreEtapes }

            // ---------- 1. Bureau ou Canapé ----------
            Column {
                visible: mire.etape === 0
                width: parent.width
                spacing: 0.9 * Jetons.u
                Titre { text: "Où regardez-vous ?"; color: Jetons.crete; taille: 1.5 * Jetons.u }
                Note { text: "Bureau : à l'écran de l'ordinateur, à la souris. Canapé : sur la télévision, de loin, au clavier ou à la télécommande. Le choix s'applique tout de suite et se change à tout moment, en haut à droite." }
                Choix {
                    width: parent.width
                    options: [{ v: false, t: "Bureau" }, { v: true, t: "Canapé" }]
                    valeur: Jetons.canape
                    onChoisi: v => Jetons.canape = v
                }
            }

            // ---------- 2. Films ----------
            Column {
                visible: mire.etape === 1
                width: parent.width
                spacing: 0.9 * Jetons.u
                Titre { text: "Vos films"; color: Jetons.crete; taille: 1.5 * Jetons.u }
                // Le dossier choisi, la consigne a servi : elle laisse sa place aux affiches.
                Note { visible: mire.sourcesDe("Films").length === 0 && !mire.listeOuverte; text: "Montrez à Mire le dossier où ils se trouvent, sur cet ordinateur ou sur un autre appareil de la maison (NAS, second ordinateur). Vos fichiers ne sont ni déplacés ni modifiés." }
                Note { text: "Pour trouver affiches et résumés, Mire envoie les noms des fichiers de ce rayon au site TMDB. Rien d'autre ne sort de chez vous." }
                Row {
                    spacing: Jetons.u
                    Texte { anchors.verticalCenter: parent.verticalCenter; text: "Affiches et résumés en ligne" }
                    Choix {
                        options: [{ v: true, t: "Oui" }, { v: false, t: "Non" }]
                        valeur: mire.fichesEnLigne
                        onChoisi: v => { mire.fichesEnLigne = v; reglages.regler("fiches_en_ligne", v) }
                    }
                }
            }

            // ---------- 3. Séries, vidéos perso, musique ----------
            Column {
                visible: mire.etape === 2
                width: parent.width
                spacing: 0.9 * Jetons.u
                Titre { text: "Et le reste"; color: Jetons.crete; taille: 1.5 * Jetons.u }
                Note { visible: mire.recherche === ""; text: "Un dossier par rayon, seulement pour ceux qui vous servent. Un épisode rangé avec les films rejoint les séries tout seul, et un fichier audio rejoint la musique." }
                Repeater {
                    model: mire.autresRayons
                    Row {
                        id: ligne
                        required property string modelData
                        visible: !mire.listeOuverte
                        width: parent.width
                        spacing: Jetons.u
                        Rectangle { width: 0.7 * Jetons.u; height: width; anchors.verticalCenter: parent.verticalCenter; color: Jetons.rayon(ligne.modelData).encre }
                        Bouton { id: choisir; texte: ligne.modelData; onClique: mire.hote.choisirDossier(ligne.modelData, "") }
                        Note {
                            anchors.verticalCenter: parent.verticalCenter
                            topPadding: 0
                            width: parent.width - choisir.width - 2.7 * Jetons.u
                            color: mire.sourcesDe(ligne.modelData).length > 0 ? Jetons.texte : Jetons.texte2
                            text: mire.resume(ligne.modelData) || "Aucun dossier"
                        }
                    }
                }
                // La liste prend la place des rayons : elle dit alors elle-même où va chaque dossier.
                Row {
                    visible: mire.listeOuverte && mire.trouves.length > 0
                    spacing: Jetons.u
                    Texte { anchors.verticalCenter: parent.verticalCenter; text: "Ranger dans" }
                    Choix { options: mire.autresRayons.map(r => ({ v: r, t: r })); valeur: mire.rayonVise; onChoisi: v => mire.rayonVise = v }
                }
            }

            // ---------- Étapes 2 et 3 : choisir un dossier, ou chercher ceux de la maison ----------
            Column {
                visible: mire.etape === 1 || mire.etape === 2 && mire.rechercheOfferte
                width: parent.width
                spacing: 0.9 * Jetons.u
                Row {
                    spacing: 0.6 * Jetons.u
                    Bouton {
                        id: boutonFilms
                        visible: mire.etape === 1
                        texte: mire.sourcesDe("Films").length > 0 ? "Ajouter un autre dossier" : "Choisir le dossier des films"
                        // Tant qu'aucun dossier n'est choisi, c'est le geste de l'étape : il en a le poids. Des dossiers
                        // trouvés, ou un mot de passe à donner, deviennent le geste de l'étape à sa place.
                        principal: mire.sourcesDe("Films").length === 0 && !mire.listeOuverte && !mire.fermeSeul
                        onClique: mire.hote.choisirDossier("Films", "")
                    }
                    Bouton { id: boutonChercher; visible: mire.rechercheOfferte
                        texte: mire.recherche === "finie" ? "Chercher à nouveau" : "Chercher sur le réseau"; onClique: mire.chercher() }
                    Bouton { visible: mire.etape === 2 && mire.listeOuverte; texte: "Revenir aux rayons"; onClique: mire.revenirDeLaListe() }
                }
                Note { visible: mire.recherche === "encours"; color: Jetons.texte
                    text: "Recherche des dossiers partagés dans la maison… Cela prend quelques secondes, parfois un peu plus." }
                Note { visible: mire.recherche === "finie" && mire.trouves.length + mire.fermes.length === 0; color: Jetons.texte
                    text: "Aucun dossier partagé trouvé. Vérifiez que l'appareil où sont vos " + (mire.etape === 1 ? "films" : "fichiers") + " est allumé et relié à la même box, puis cherchez à nouveau." }
                Note { visible: mire.fermeSeul; color: Jetons.texte
                    text: mire.fermeSeul ? mire.fermes[0] + " est bien là, mais demande un mot de passe. " + mire.phraseMotDePasse : "" }
                Bouton { id: boutonMotDePasse; visible: mire.fermeSeul; texte: mire.surMac ? "L'ouvrir dans le Finder" : "Donner le mot de passe à Windows"
                    onClique: mire.donnerMotDePasse(mire.fermes[0]) }
                Note { visible: mire.listeOuverte; color: Jetons.texte; text: mire.phraseTrouves }
                Item {
                    id: cadreTrouves
                    readonly property real hauteurLigne: 4.1 * Jetons.u
                    // Au-delà de trois, un bout de la quatrième ligne et un fondu disent que la liste continue.
                    readonly property real lignesVisibles: 3.4
                    visible: mire.listeOuverte
                    width: parent.width
                    height: Math.min(listeTrouves.count, lignesVisibles) * hauteurLigne
                    Rectangle { width: parent.width; height: 1; color: Jetons.trait }
                    Flickable {
                        id: defilantTrouves
                        anchors.fill: parent
                        contentHeight: listeTrouves.count * cadreTrouves.hauteurLigne
                        boundsBehavior: Flickable.StopAtBounds
                        clip: true
                        function montrer(rang) {
                            const haut = rang * cadreTrouves.hauteurLigne, marge = rang > 0 ? fonduTrouves.hauteur : 0
                            const bas = haut + cadreTrouves.hauteurLigne + (rang < listeTrouves.count - 1 ? fonduTrouves.hauteur : 0)
                            contentY = Math.max(0, Math.min(contentHeight - height, contentY > haut - marge ? haut - marge : Math.max(contentY, bas - height)))
                        }
                        Repeater {
                            id: listeTrouves
                            model: mire.lignesTrouvees
                            Item {
                                id: trouve
                                required property var modelData
                                required property int index
                                readonly property string rayonRecu: mire.ajoutes[mire.cleDe(modelData)] || ""
                                y: index * cadreTrouves.hauteurLigne
                                width: defilantTrouves.width; height: cadreTrouves.hauteurLigne
                                // Haut et Bas gardent la colonne : « Ajouter » mène à « Ajouter ».
                                function prendreFocus(aDroite) { (aDroite && dedans.visible ? dedans : ajouter).forceActiveFocus() }
                                function allerAuRang(rang) {
                                    const voisin = rang < listeTrouves.count ? listeTrouves.itemAt(rang) : null
                                    if (voisin) voisin.prendreFocus(dedans.activeFocus)
                                    else mire.deplacer(rang > index, rang > index && dedans.visible ? dedans : ajouter)
                                }
                                Keys.onUpPressed: allerAuRang(index - 1)
                                Keys.onDownPressed: allerAuRang(index + 1)
                                Column {
                                    anchors { left: parent.left; right: boutons.left; rightMargin: Jetons.u; verticalCenter: parent.verticalCenter }
                                    Texte { width: parent.width; graisse: 600; text: trouve.modelData.ferme ? trouve.modelData.poste : trouve.modelData.partage }
                                    Texte { width: parent.width; color: Jetons.texte2; taille: 0.87 * Jetons.u
                                        text: trouve.modelData.ferme ? "demande un mot de passe"
                                            : "sur " + trouve.modelData.poste + (trouve.rayonRecu ? " · dans " + trouve.rayonRecu : "") }
                                }
                                Row {
                                    id: boutons
                                    // En retrait de la place du contour de focus, que la liste couperait.
                                    anchors { right: parent.right; rightMargin: 0.3 * Jetons.u; verticalCenter: parent.verticalCenter }
                                    spacing: 0.6 * Jetons.u
                                    Bouton {
                                        id: ajouter
                                        texte: trouve.modelData.ferme ? (mire.surMac ? "Ouvrir dans le Finder" : "Donner le mot de passe") : trouve.rayonRecu ? "Ajouté" : "Ajouter"
                                        retenu: trouve.rayonRecu !== ""
                                        // Pour les lecteurs d'écran : « Ajouter » se répète, le dossier le distingue.
                                        Accessible.name: texte + ", " + (trouve.modelData.partage || trouve.modelData.poste)
                                        onActiveFocusChanged: if (activeFocus) defilantTrouves.montrer(trouve.index)
                                        onClique: if (trouve.modelData.ferme) mire.donnerMotDePasse(trouve.modelData.poste); else mire.prendre(trouve.modelData, true)
                                    }
                                    Bouton {
                                        id: dedans
                                        visible: !trouve.modelData.ferme
                                        texte: "Choisir dedans"
                                        Accessible.name: texte + ", " + trouve.modelData.partage
                                        onActiveFocusChanged: if (activeFocus) defilantTrouves.montrer(trouve.index)
                                        onClique: mire.prendre(trouve.modelData, false)
                                    }
                                }
                                Rectangle { visible: trouve.index < listeTrouves.count - 1; anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Jetons.trait }
                            }
                        }
                    }
                    FondusVerticaux { id: fonduTrouves; defilant: defilantTrouves; hauteur: 1.2 * Jetons.u }
                }
                Note { visible: text !== ""; color: Jetons.texte; text: mire.demande !== null && mire.surMac ? "Ouverture du dossier…" : mire.messageReseau }
            }

            // ---------- 2, suite : les films arrivent ----------
            Column {
                visible: mire.etape === 1 && mire.sourcesDe("Films").length > 0 && !mire.listeOuverte
                width: parent.width
                spacing: 0.9 * Jetons.u
                Note { color: Jetons.texte; text: mire.resume("Films") }
                // Les films eux-mêmes, dès qu'ils sont rangés : c'est le moment où l'on voit sa médiathèque arriver.
                // La liste vient des ajouts récents, tous rayons mêlés : seuls les films s'y montrent. Sans jaquette
                // (fiches en ligne refusées, poste hors ligne), la case reste un aplat et la ligne du dessus fait foi.
                ListView {
                    id: affiches
                    readonly property real largeurAffiche: 4.6 * Jetons.u
                    visible: mire.sourcesDe("Films").some(s => s.nombre > 0)
                    width: parent.width
                    height: largeurAffiche * 1.5
                    orientation: ListView.Horizontal
                    interactive: false
                    clip: true
                    model: modeleRecents
                    delegate: Item {
                        id: affiche
                        required property string rayon
                        required property string titre
                        required property string vignette
                        readonly property bool film: rayon === "Films"
                        visible: film
                        width: film ? affiches.largeurAffiche + 0.5 * Jetons.u : 0
                        height: affiches.height
                        Accessible.ignored: true      // décor : le nombre de titres est déjà dit au-dessus
                        Rectangle {
                            width: affiches.largeurAffiche
                            height: parent.height
                            color: Jetons.surface2
                            clip: true
                            Image {
                                anchors.fill: parent
                                source: affiche.film ? affiche.vignette : ""
                                fillMode: Image.PreserveAspectCrop
                                asynchronous: true
                                sourceSize.width: 240
                                opacity: status === Image.Ready ? 1 : 0
                                Behavior on opacity { NumberAnimation { duration: 400 } }
                            }
                        }
                    }
                }
            }

            // ---------- 4. Le son ----------
            Column {
                visible: mire.etape === 3
                width: parent.width
                spacing: 0.9 * Jetons.u
                Titre { text: "Le son"; color: Jetons.crete; taille: 1.5 * Jetons.u }
                Note { text: "Choisissez par où il sort, puis essayez : une note de deux secondes. Le volume est gardé pour chaque sortie." }
                Choix {
                    width: parent.width
                    options: mire.sorties
                    valeur: lecteur.sortieSon
                    // Le réglage suffit : Principal.qml l'applique au lecteur et pose le volume de cette sortie.
                    onChoisi: v => reglages.regler("sortie_son", v)
                }
                Curseur { titre: "Volume"; mini: 0; maxi: 100; pas: 5; valeur: lecteur.volume; onRegle: nouvelle => lecteur.reglerVolume(nouvelle) }
                Bouton { texte: "Essayer"; onClique: lecteur.essayerSon() }
            }

            // ---------- 5. C'est réglé ----------
            Column {
                visible: mire.etape === 4
                width: parent.width
                spacing: 0.9 * Jetons.u
                Titre { text: "C'est réglé"; color: Jetons.crete; taille: 1.5 * Jetons.u }
                Note { text: mire.sources.length === 0 ? "Aucun dossier pour l'instant. Vous en ajouterez dans Réglages, « Sources », ou depuis un rayon."
                          : mire.hote.activite !== "" ? "Mire range vos fichiers en ce moment : les titres arrivent dans leurs rayons au fur et à mesure."
                          : "Vos titres sont dans leurs rayons." }
                Repeater {
                    model: [["Chaînes", "Vos titres passent aussi à l'antenne, comme à la télévision ; la chaîne 0, le Guide, les montre toutes"],
                            ["F1", "Tous les raccourcis du clavier et de la télécommande"],
                            ["Recherche", "Un titre ou un nom de dossier, dans le champ du haut"],
                            ["Bureau · Canapé", "En haut à droite, pour changer de distance"]]
                    Row {
                        id: rappel
                        required property var modelData
                        width: parent.width
                        spacing: Jetons.u
                        Texte { width: 9 * Jetons.u; graisse: 600; text: rappel.modelData[0] }
                        Texte { width: parent.width - 10 * Jetons.u; color: Jetons.texte2; wrapMode: Text.WordWrap; elide: Text.ElideNone; text: rappel.modelData[1] }
                    }
                }
                Note { text: "Ce tour se rejoue depuis Réglages, « À propos »." }
            }

            Rectangle { width: parent.width; height: 1; color: Jetons.trait }
            Row {
                spacing: 0.6 * Jetons.u
                Bouton { visible: mire.etape > 0; texte: "Précédent"; onClique: mire.aller(mire.etape - 1) }
                Bouton {
                    id: suite
                    // « Plus tard » tant que l'étape n'a rien réglé : on voit qu'on a le droit de passer.
                    // Il n'est alors pas plein : en blanc de crête, il se confondait avec le focus (audit designer 0.61, C7).
                    principal: texte !== "Plus tard"
                    texte: mire.etape === mire.nombreEtapes - 1 ? "Ouvrir Mire"
                         : mire.etape === 1 && mire.sourcesDe("Films").length === 0 ? "Plus tard"
                         : mire.etape === 2 && mire.sources.every(s => s.rayon === "Films") ? "Plus tard"
                         : "Continuer"
                    onClique: if (mire.etape === mire.nombreEtapes - 1) mire.fermer(); else mire.aller(mire.etape + 1)
                }
            }
        }
    }

    // Text.Wrap : coupe entre les mots, et à défaut n'importe où. Un chemin Windows n'a pas d'espace :
    // en WordWrap il sortait du cartouche en Canapé.
    component Note: Texte { width: parent.width; color: Jetons.texte2; wrapMode: Text.Wrap; elide: Text.ElideNone }
}
