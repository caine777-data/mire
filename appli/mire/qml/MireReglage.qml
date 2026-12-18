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

    function relire() { sources = bibliotheque.dossiers() }
    function sourcesDe(rayon) { return sources.filter(s => s.rayon === rayon) }
    // Ce que l'étape a déjà obtenu, en une ligne : « D:\Films · 42 titres ».
    function resume(rayon) {
        return sourcesDe(rayon).map(s => Jetons.cheminNatif(s.chemin) + " · " + s.nombre + (s.nombre > 1 ? " titres" : " titre")).join("\n")
    }
    function aller(rang) {
        etape = Math.max(0, Math.min(nombreEtapes - 1, rang))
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
    function deplacer(enAvant) {
        const depuis = hote.activeFocusItem
        if (!depuis || !dedans(depuis)) { prendreFocus(); return }
        const cible = depuis.nextItemInFocusChain(enAvant)
        if (cible && dedans(cible)) cible.forceActiveFocus()
    }

    onOuverteChanged: if (ouverte) {
        etape = 0
        relire()
        sorties = lecteur.sortiesSon()
        fichesEnLigne = reglages.valeur("fiches_en_ligne") === true
        Qt.callLater(prendreFocus)
    }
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
    Keys.onUpPressed: deplacer(false)
    Keys.onLeftPressed: deplacer(false)
    Keys.onDownPressed: deplacer(true)
    Keys.onRightPressed: deplacer(true)

    // La mire : les sept barres en plein cadre. La vague les parcourt tant que Mire range des fichiers.
    Barres {
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: progression.top }
        enTravail: mire.hote.activite !== ""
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
                Note { visible: mire.sourcesDe("Films").length === 0; text: "Montrez à Mire le dossier où ils se trouvent, sur ce poste ou sur votre NAS. Vos fichiers ne sont ni déplacés ni modifiés." }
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
                Bouton { texte: mire.sourcesDe("Films").length > 0 ? "Ajouter un autre dossier" : "Choisir le dossier des films"
                    // Tant qu'aucun dossier n'est choisi, c'est le geste de l'étape : il en a le poids.
                    principal: mire.sourcesDe("Films").length === 0; onClique: mire.hote.choisirDossier("Films", "") }
                Note { visible: text !== ""; color: Jetons.texte; text: mire.resume("Films") }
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

            // ---------- 3. Séries, vidéos perso, musique ----------
            Column {
                visible: mire.etape === 2
                width: parent.width
                spacing: 0.9 * Jetons.u
                Titre { text: "Et le reste"; color: Jetons.crete; taille: 1.5 * Jetons.u }
                Note { text: "Un dossier par rayon, seulement pour ceux qui vous servent. Un épisode rangé avec les films rejoint les séries tout seul, et un fichier audio rejoint la musique." }
                Repeater {
                    model: mire.autresRayons
                    Row {
                        id: ligne
                        required property string modelData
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
