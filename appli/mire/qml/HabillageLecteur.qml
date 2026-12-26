// Habillage du lecteur vidéo, en incrustation d'antenne : retour, logo, synthé du titre qui commence, bandeau de chaîne,
// « Passer le générique », annonce de l'épisode suivant, barre de lecture en pictogrammes (fil, temps, commandes) et
// cartouche de pause. Il se pose par-dessus l'image.
// Il attend dans « hote » la fenêtre principale (id « fenetre ») et les volets qu'elle porte ; les boutons de la barre
// sont exposés par alias, car la télécommande de la fenêtre y déplace le focus (boutonsBarre, prendreBarre).
import QtQuick
import QtQuick.Controls.Basic
import Mire

Item {
    required property var hote
    required property var voletReglages   // volet Image et son : un volet ouvert empêche l'effacement de l'habillage
    required property var voletSuite      // volet « À suivre »
    property alias retour: retour
    property alias commandesGauche: commandesGauche
    property alias boutonLecture: boutonLecture
    property alias lignesFin: repetiteurFin     // les choix du panneau « Fin des programmes », pour la télécommande
    property alias commandesDroite: commandesDroite
    property alias barreLecture: barreLecture
    property alias boutonSoiree: boutonSoiree
    property alias boutonImageSon: boutonImageSon
    property alias boutonFin: boutonFin
    property alias boutonVolume: boutonVolume
    // Boutons du carton de fin d'épisode, dans l'ordre de l'écran : la télécommande les parcourt (Principal.cartonEnMain).
    readonly property var boutonsCarton: [boutonLireSuivant, boutonArreterLa, boutonFinApres]
    id: habillage
    z: 2
    anchors.fill: parent
    visible: hote.videoOuverte
    property bool montre: true
    property bool barreEnMain: false       // la barre a été appelée à la télécommande : les flèches la parcourent
    onMontreChanged: {
        if (montre) return
        barreEnMain = false
        if (!Jetons.canape) { boutonQuitte = hote.activeFocusItem; Qt.callLater(hote.rendreFocusALaPage) }
    }
    onVisibleChanged: {
        barreEnMain = false
        // Lecture finie ou arrêtée : le focus retourne à la bibliothèque, sinon plus aucune flèche ne répond.
        if (!visible) Qt.callLater(hote.rendreFocusALaPage)
    }
    function montrer() { montre = true; cacher.restart(); veillePause.restart() }
    // Au clavier seul, toute touche relance le délai de la barre : elle se cachait sous le focus. Au relâchement, car le bouton
    // qui a le focus garde l'appui pour lui. Barre rangée, elle le reste : c'est peut-être Retour qui vient de la ranger.
    Keys.onReleased: if (montre) montrer()
    // Effacée, la barre rend le clavier, sinon Entrée appuierait sur un bouton qu'on ne voit plus. Tab la ramène sur ce bouton
    // (voir Raccourcis.qml) ; à la télécommande, ce sont les flèches (Principal.prendreBarre).
    property Item boutonQuitte: null
    readonly property bool barreARappeler: visible && !montre && !Jetons.canape && !voletReglages.visible && !voletSuite.visible && hote.episodePropose === ""
    function rappeler() {
        montrer()
        ;(hote.boutonsBarre().includes(boutonQuitte) ? boutonQuitte : habillage.boutonLecture).forceActiveFocus()
    }
    // L'habillage s'efface après trois secondes sans geste, pour laisser l'image seule.
    Timer { id: cacher; interval: habillage.barreEnMain ? 8000 : 3000; onTriggered: if (!lecteur.enPause && !voletReglages.visible && !hote.choixFinOuvert && !boutonVolume.ouvert) habillage.montre = false }
    // En pause, il reste plus longtemps, puis laisse l'image au cartouche de pause et à l'horloge.
    readonly property int delaiVeillePauseMs: 5000
    Timer {
        id: veillePause
        interval: habillage.barreEnMain ? 8000 : habillage.delaiVeillePauseMs
        onTriggered: if (lecteur.enPause && !voletReglages.visible && !voletSuite.visible && !hote.choixFinOuvert && !boutonVolume.ouvert && hote.episodePropose === "") habillage.montre = false
    }
    // Pas pendant l'annonce de l'épisode suivant ni la mire de fin : en fin de titre, le lecteur reste en pause
    // sur la dernière image, et « En pause » se superposait à ce qui se passe vraiment (audit 0.61, B3).
    readonly property bool pauseLongue: visible && lecteur.enPause && !montre
                                        && hote.episodePropose === "" && !hote.finAffichee && !hote.eteint
    property real minute: 0             // l'heure de l'horloge de pause, en minutes depuis minuit
    // Fin des programmes mise en service ou retirée : la synthé le confirme, avec l'heure où l'écran s'éteindra.
    Connections {
        target: hote
        function onTitresAvantFinChanged() {
            // Pendant le carton de fin d'épisode, son bouton dit lui-même l'état de la fin des programmes.
            if (!hote.videoOuverte || lecteur.duree <= 0 || hote.episodePropose !== "") return
            synthe.titre = hote.finDesProgrammes ? qsTr("Fin des programmes") : qsTr("Fin des programmes annulée")
            synthe.ligne = hote.titresAvantFin > 1 ? Jetons.phrase(qsTr("Dans %n épisode(s), vers %1", "", hote.titresAvantFin), hote.heureDeFin())
                         : hote.finDesProgrammes ? Jetons.phrase(qsTr("Après ce titre, à %1"), hote.heureDeFin()) : qsTr("La lecture continuera comme d'habitude")
            synthe.encre = Jetons.rayon(hote.enCours.rayon || "accueil").encre
            synthe.annoncer()
        }
    }
    Timer { interval: 1000; repeat: true; triggeredOnStart: true; running: habillage.pauseLongue; onTriggered: habillage.minute = chaines.minute() }
    Connections {
        target: lecteur
        function onEnPauseChanged() { if (lecteur.enPause) veillePause.restart() }
        // Un titre commence : le synthé l'annonce dès que sa durée est connue (elle donne l'heure de fin).
        // cheminChanged est aussi émis sans changement de titre (image étroite détectée après le chargement) :
        // on ne réarme l'annonce que pour un chemin vraiment nouveau, sinon le synthé revenait en plein film.
        function onCheminChanged() {
            if (lecteur.chemin === habillage.cheminVu) return
            habillage.cheminVu = lecteur.chemin
            habillage.titreAAnnoncer = lecteur.chemin !== ""
            synthe.retirer()
        }
        function onDureeChanged() {
            if (!habillage.titreAAnnoncer || lecteur.duree <= 0 || !hote.videoOuverte) return
            habillage.titreAAnnoncer = false
            // Sur une chaîne, le bandeau de la chaîne dit déjà ce qui passe, au même endroit.
            if (hote.enChaine) return
            synthe.titre = Jetons.phrase(hote.extraitsLus.length > 0 ? qsTr("Extrait · %1") : "%1", hote.enCours.titre)
            synthe.ligne = [hote.enCours.sousTitre, Jetons.dureeDite(lecteur.duree), Jetons.finDite(hote.heureDeFin())].filter(Boolean).join(" · ")
            synthe.encre = Jetons.rayon(hote.enCours.rayon || "accueil").encre
            synthe.annoncer()
        }
    }
    property bool titreAAnnoncer: false
    property string cheminVu: ""        // dernier chemin pour lequel l'annonce a été armée (voir onCheminChanged)

    ClicOuDouble {
        id: zoneImage
        // Un titre ouvert pendant l'attente du clic (téléphone, enchaînement) ne doit pas recevoir la pause du précédent.
        property string cheminClique: ""
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: habillage.montre ? Qt.ArrowCursor : Qt.BlankCursor
        onPositionChanged: habillage.montrer()
        onClicked: { cheminClique = lecteur.chemin; habillage.montrer() }
        onClicSimple: if (lecteur.chemin === cheminClique) lecteur.basculerPause()
        onClicAnnule: if (lecteur.chemin === cheminClique) lecteur.basculerPause()
        onClicDouble: hote.basculerPleinEcran()
        onWheel: molette => { molette.accepted = true; hote.changerVolume(molette.angleDelta.y > 0 ? 1 : -1) }
    }
    RepereVolume {
        id: repereVolume
        // La réglette ouverte dit déjà le volume.
        visible: (enCours || lecteur.muet) && !boutonVolume.ouvert
        z: 3
        anchors { right: parent.right; rightMargin: hote.marge; top: parent.top; topMargin: hote.margeV + (habillage.montre ? 3.6 * Jetons.u : 0) }
    }
    function montrerVolume() { repereVolume.montrer() }

    // Haut : le retour à gauche, le logo d'antenne à droite. Le titre est dit par le synthé, à l'ouverture.
    BoutonPicto {
        id: retour
        visible: habillage.montre && hote.episodePropose === ""
        x: hote.marge; y: hote.margeV
        picto: "retour"; texte: qsTr("Retour"); calage: "gauche"; bulleDessous: true
        onClique: hote.arreterLecture()
    }
    LogoAntenne {
        visible: (habillage.montre || habillage.pauseLongue) && hote.episodePropose === ""
        anchors { right: parent.right; top: parent.top; rightMargin: hote.marge; topMargin: hote.margeV }
        opacity: 0.6
    }
    SyntheTitre {
        id: synthe
        x: hote.marge
        largeurMax: parent.width - 2 * hote.marge
        anchors { bottom: parent.bottom; bottomMargin: barreLecture.visible ? barreLecture.height + 1.4 * Jetons.u : Math.max(hote.margeV, 0.05 * parent.height) }
    }

    // Pause prolongée : l'image reste, avec l'heure qu'il est et le moyen de reprendre.
    Column {
        visible: habillage.pauseLongue
        x: hote.marge; y: hote.margeV
        spacing: 0.3 * Jetons.u
        Titre {
            taille: 3 * Jetons.u; color: Jetons.crete; font.features: ({ "tnum": 1 }); style: Text.Raised; styleColor: "#cc000000"
            text: Jetons.heureCourte(habillage.minute)
        }
        Texte { color: Jetons.crete; style: Text.Raised; styleColor: "#cc000000"; text: { langues.code; return habillage.pauseLongue ? chaines.jourDit() : "" } }
    }
    Rectangle {
        visible: habillage.pauseLongue
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: Math.max(hote.margeV, 0.05 * parent.height) + 2 * Jetons.u }
        width: textePause.implicitWidth + 3 * Jetons.u
        height: textePause.implicitHeight + 1.6 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.crete
        Accessible.role: Accessible.StaticText
        Accessible.name: textePause.text
        Texte {
            id: textePause
            anchors.centerIn: parent
            Accessible.ignored: true
            graisse: 600; color: Jetons.crete; font.features: ({ "tnum": 1 })
            text: Jetons.phrase(Jetons.canape ? qsTr("En pause · %1 sur %2 · reprise par OK") : qsTr("En pause · %1 sur %2 · reprise par Espace"),
                                Jetons.minutage(lecteur.position, lecteur.duree), Jetons.minutage(lecteur.duree, lecteur.duree))
        }
    }

    // Bandeau de la chaîne suivie : s'efface au repos avec le reste de l'habillage.
    Rectangle {
        id: bandeauChaine
        visible: habillage.montre && hote.enChaine
        x: hote.marge
        anchors { bottom: parent.bottom; bottomMargin: barreLecture.height + Jetons.u }
        width: Math.min(27 * Jetons.u, parent.width - 2 * hote.marge)
        height: texteBandeau.height + 1.6 * Jetons.u
        color: Jetons.fond
        border.width: 1
        border.color: Jetons.trait
        readonly property var c: hote.chaineSuivie
        MouseArea { anchors.fill: parent }      // un clic sur le bandeau ne met pas en pause
        Rectangle { width: 0.5 * Jetons.u; height: parent.height; color: Jetons.rayon(bandeauChaine.c.encre || "accueil").encre }
        Column {
            id: texteBandeau
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 1.5 * Jetons.u; rightMargin: Jetons.u }
            spacing: 0.2 * Jetons.u
            Texte { width: parent.width; font.features: ({ "tnum": 1 }); text: (bandeauChaine.c.numero || "") + "  " + (bandeauChaine.c.nom || "") }
            Texte { width: parent.width; taille: 1.3 * Jetons.u; graisse: 700; color: Jetons.crete; text: bandeauChaine.c.titre || "" }
            Texte { width: parent.width; text: bandeauChaine.c.enDirect ? Jetons.phrase(qsTr("Pris en cours de route · fin à %1"), Jetons.heureDite(bandeauChaine.c.fin || 0)) : qsTr("Depuis le début") }
            // Hors direct, on a quitté l'horaire de la chaîne : la suite annoncée est le retour à l'antenne.
            Texte {
                width: parent.width
                readonly property var ensuite: bandeauChaine.c.ensuite || ({})
                text: ensuite.titre !== undefined ? Jetons.phrase(qsTr("Ensuite : %1, à %2"), ensuite.titre, Jetons.heureDite(ensuite.debut)) : qsTr("Ensuite : retour sur la chaîne")
            }
            Item { width: 1; height: 0.3 * Jetons.u }
            Texte { width: parent.width; color: Jetons.texte2; taille: (Jetons.canape ? 1 : 0.8) * Jetons.u; text: qsTr("Flèches haut et bas : changer de chaîne") }
        }
    }

    // Passer le générique : reste à l'écran même quand l'habillage s'est effacé, le temps du générique.
    Rectangle {
        visible: hote.dansGenerique && !voletReglages.visible
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: hote.marge; bottomMargin: barreLecture.height + Jetons.u }
        width: boutonGenerique.width; height: boutonGenerique.height
        color: Jetons.fond
        Bouton { id: boutonGenerique; principal: true; texte: qsTr("Passer le générique"); onClique: hote.passerGenerique() }
    }

    // Carton de fin d'épisode (audit designer 0.61, P2) : l'image a reculé en vignette à gauche (voir hote.recul) ;
    // à droite, le cartouche noir au filet des Séries annonce l'épisode suivant, qui part au bout du décompte.
    Item {
        id: carton
        visible: hote.episodePropose !== ""
        anchors.fill: parent
        readonly property var suivant: hote.infosEpisodePropose
        readonly property var fini: hote.enCours
        function nomEpisode(infos) { return infos.saison > 0 && infos.episode > 0 ? Jetons.nomEpisode(infos.saison, infos.episode) : (infos.titre || "") }
        // Le titre de l'épisode seulement s'il en a un : sans titre, la vue le nomme déjà « Saison 1 · Épisode 2 ».
        function titreEpisode(infos) { return infos.titre && infos.titre !== nomEpisode(infos) ? infos.titre : "" }
        readonly property real vignetteL: parent.width * hote.partVignette
        readonly property real vignetteH: parent.height * hote.partVignette
        readonly property real vignetteY: (parent.height - vignetteH) / 2
        opacity: hote.recul
        Accessible.role: Accessible.AlertMessage
        Accessible.name: Jetons.phrase(qsTr("Épisode suivant dans %n seconde(s) : %1 %2", "", hote.decompte), nomEpisode(suivant), titreEpisode(suivant))

        Titre {
            x: hote.marge; y: carton.vignetteY - height - 1.4 * Jetons.u
            width: carton.vignetteL; taille: 1.4 * Jetons.u; color: Jetons.texte2; text: carton.fini.serie || ""
        }
        Rectangle {     // le bord de la vignette : une image étroite y laisse des bandes noires
            x: hote.marge; y: carton.vignetteY; width: carton.vignetteL; height: carton.vignetteH
            color: "transparent"; border.width: 1; border.color: Jetons.trait
        }
        Texte {
            x: hote.marge; y: carton.vignetteY + carton.vignetteH + 0.8 * Jetons.u; width: carton.vignetteL
            color: Jetons.texte2; taille: 0.9 * Jetons.u
            text: [qsTr("Fin"), carton.nomEpisode(carton.fini), carton.titreEpisode(carton.fini)].filter(t => t !== "").join(" · ")
        }
        Rectangle {
            id: cartouche
            x: hote.marge + carton.vignetteL + 3 * Jetons.u
            width: Math.min(36 * Jetons.u, parent.width - x - hote.marge)
            y: carton.vignetteY; height: Math.max(carton.vignetteH, contenu.height + 3.6 * Jetons.u)
            color: Jetons.fond
            border.width: 1; border.color: Jetons.trait
            Rectangle { width: 0.35 * Jetons.u; height: parent.height; color: Jetons.rayon("Séries").encre }
            Column {
                id: contenu
                x: 2.2 * Jetons.u; y: 1.8 * Jetons.u; width: parent.width - 4 * Jetons.u
                spacing: 0.5 * Jetons.u
                Texte { text: qsTr("ÉPISODE SUIVANT"); color: Jetons.rayon("Séries").encre; graisse: 600; taille: 0.85 * Jetons.u }
                Titre { width: parent.width; taille: 1.9 * Jetons.u; text: Jetons.sansOrphelin(carton.nomEpisode(carton.suivant)); wrapMode: Text.WordWrap }
                Texte { width: parent.width; visible: text !== ""; taille: 1.3 * Jetons.u; graisse: 600; text: carton.titreEpisode(carton.suivant) }
                Texte {
                    color: Jetons.texte2
                    // L'heure de fin compte le décompte : l'épisode ne part qu'à sa fin.
                    text: [carton.suivant.duree > 0 ? Jetons.dureeDite(carton.suivant.duree) : "",
                           carton.suivant.duree > 0 ? Jetons.finDite(Jetons.heureDiteDe(new Date(Date.now() + (hote.decompte + carton.suivant.duree) * 1000))) : ""]
                          .filter(t => t !== "").join(" · ")
                }
                Item { width: 1; height: 0.6 * Jetons.u }
                Texte { color: Jetons.texte2; text: Jetons.phrase(qsTr("Dans %1 s"), hote.decompte) }
                Rectangle {
                    width: parent.width; height: 3; color: Jetons.trait
                    Rectangle {
                        height: parent.height; color: Jetons.crete
                        width: parent.width * (hote.delaiEpisodeSuivant - hote.decompte) / hote.delaiEpisodeSuivant
                        Behavior on width { enabled: !application.mouvementReduit; NumberAnimation { duration: 1000 } }
                    }
                }
                Item { width: 1; height: 0.8 * Jetons.u }
                Flow {
                    width: parent.width
                    spacing: 0.6 * Jetons.u
                    Bouton { id: boutonLireSuivant; principal: true; texte: qsTr("Lire maintenant"); onClique: hote.lancerEpisodePropose() }
                    Bouton { id: boutonArreterLa; texte: qsTr("Arrêter là"); onClique: hote.arreterLecture() }
                    // Posée, la fin des programmes vaut après l'épisode qui s'annonce : un appui la pose, un autre la retire.
                    Bouton {
                        id: boutonFinApres
                        retenu: hote.titresAvantFin === 1
                        texte: hote.titresAvantFin === 1 ? qsTr("Fin des programmes : après celui-ci") : qsTr("Fin des programmes après celui-ci")
                        onClique: hote.titresAvantFin = hote.titresAvantFin === 1 ? 0 : 1
                    }
                }
                Texte { color: Jetons.texte2; taille: 0.8 * Jetons.u; text: Jetons.canape ? qsTr("Flèches : choisir · OK : valider · Retour : arrêter") : qsTr("Entrée : lire maintenant · Échap : arrêter") }
            }
        }
    }

    // Bas : fil de lecture, temps, commandes en pictogrammes sur une seule ligne. Trois groupes : se déplacer dans la
    // file et dans le titre à gauche, lecture et pause au centre, réglages à droite.
    Rectangle {
        id: barreLecture
        visible: habillage.montre && hote.episodePropose === ""
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 7.4 * Jetons.u + hote.margeV
        color: "#e60c0c0c"
        readonly property real ecart: 0.4 * Jetons.u
        // La bulle d'un bouton se pose au-dessus de la barre : elle ne cache ni le fil ni les temps.
        readonly property real leveeBulle: 3.9 * Jetons.u
        MouseArea { anchors.fill: parent }      // un clic entre deux boutons ne met pas en pause
        Fil {
            id: filVideo
            anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: hote.marge; rightMargin: hote.marge; topMargin: 0.9 * Jetons.u }
            part: lecteur.duree > 0 ? lecteur.position / lecteur.duree : 0
            onChercher: part => lecteur.allerA(part * lecteur.duree)
        }
        Texte { anchors { left: filVideo.left; top: filVideo.bottom; topMargin: 0.2 * Jetons.u }
            // Dit en clair au lecteur d'écran : « 1:42 » seul ne dit pas de quoi il s'agit.
            Accessible.role: Accessible.StaticText
            Accessible.name: Jetons.phrase(qsTr("Position : %1 sur %2"), text, Jetons.minutage(lecteur.duree, lecteur.duree))
            text: Jetons.minutage(lecteur.position, lecteur.duree); font.features: ({ "tnum": 1 }) }
        Texte {
            anchors { right: filVideo.right; top: filVideo.bottom; topMargin: 0.2 * Jetons.u }
            font.features: ({ "tnum": 1 })
            Accessible.role: Accessible.StaticText
            Accessible.name: Jetons.phrase(qsTr("Il reste %1, %2"), Jetons.dureeDite(hote.resteReel()), hote.finAnnoncee())
            text: Jetons.resteDit(hote.resteReel()) + " · " + hote.finAnnoncee()
        }
        Row {
            id: commandesGauche
            anchors { left: filVideo.left; top: filVideo.bottom; topMargin: 2 * Jetons.u }
            spacing: barreLecture.ecart
            // Sur une chaîne, le programme ne se choisit pas : à la place de Précédent et Suivant, les touches CH d'une télécommande.
            BoutonPicto { picto: "chaine_moins"; mot: "CH"; motDecale: -0.12; texte: qsTr("Chaîne −"); calage: "gauche"; ecartBulle: barreLecture.leveeBulle; visible: hote.enChaine; onClique: hote.zapper(-1) }
            BoutonPicto { picto: "precedent"; texte: qsTr("Précédent"); calage: "gauche"; ecartBulle: barreLecture.leveeBulle; visible: !hote.enChaine && hote.file.length > 1; onClique: hote.precedent() }
            BoutonPicto { picto: "arriere"; nombre: hote.sautArriere; texte: Jetons.phrase(qsTr("Reculer de %1 s"), hote.sautArriere); calage: "gauche"; ecartBulle: barreLecture.leveeBulle; onClique: lecteur.sauter(-hote.sautArriere) }
            BoutonPicto { picto: "avant"; nombre: hote.sautAvant; texte: Jetons.phrase(qsTr("Avancer de %1 s"), hote.sautAvant); calage: "gauche"; ecartBulle: barreLecture.leveeBulle; onClique: lecteur.sauter(hote.sautAvant) }
            BoutonPicto { picto: "chaine_plus"; mot: "CH"; motDecale: 0.16; texte: qsTr("Chaîne +"); calage: "gauche"; ecartBulle: barreLecture.leveeBulle; visible: hote.enChaine; onClique: hote.zapper(1) }
            BoutonPicto { picto: "suivant"; texte: qsTr("Suivant"); calage: "gauche"; ecartBulle: barreLecture.leveeBulle; visible: !hote.enChaine && hote.file.length > 1; onClique: hote.suivant() }
        }
        // Le seul aplat blanc de la barre, plus grand que les autres : le geste le plus fréquent.
        BoutonPicto {
            id: boutonLecture
            anchors.verticalCenter: commandesGauche.verticalCenter
            // Au centre, sauf si le groupe de droite déborde sur lui (Canapé sur un écran de 1280 points,
            // épisode avec générique, extrait et file) : il se décale alors au lieu d'être recouvert.
            x: Math.max(commandesGauche.x + commandesGauche.width + barreLecture.ecart,
                        Math.min((parent.width - width) / 2, commandesDroite.x - barreLecture.ecart - width))
            cote: 4 * Jetons.u
            ecartBulle: barreLecture.leveeBulle - (cote - 2.9 * Jetons.u) / 2
            principal: true; groupe: barreLecture
            picto: lecteur.enPause ? "lecture" : "pause"
            texte: lecteur.enPause ? qsTr("Lecture") : qsTr("Pause")
            onClique: lecteur.basculerPause()
        }
        Row {
            id: commandesDroite
            anchors { right: filVideo.right; top: filVideo.bottom; topMargin: 2 * Jetons.u }
            spacing: barreLecture.ecart
            ReglageVolume {
                id: boutonVolume
                calage: "droite"; ecartBulle: barreLecture.leveeBulle
                onTouche: habillage.montrer()
            }
            // La langue du son a son propre dessin : sous un haut-parleur, qui voulait baisser le son changeait de piste.
            BoutonPicto {
                readonly property var choisie: lecteur.pistesSon.find(p => p.choisie)
                visible: lecteur.pistesSon.length > 0
                picto: "langue"; calage: "droite"; ecartBulle: barreLecture.leveeBulle
                texte: Jetons.phrase(lecteur.pistesSon.length > 1 ? qsTr("Son : %1  (%n piste(s))", "", lecteur.pistesSon.length) : qsTr("Son : %1"),
                                     choisie ? choisie.libelle : qsTr("coupé"))
                onClique: lecteur.pisteSonSuivante()
            }
            BoutonPicto {
                readonly property var choisis: lecteur.sousTitres.find(p => p.choisie)
                visible: lecteur.sousTitres.length > 0
                picto: "sous_titres"; calage: "droite"; ecartBulle: barreLecture.leveeBulle; actif: choisis !== undefined
                texte: Jetons.phrase(qsTr("Sous-titres : %1"), choisis ? choisis.libelle : qsTr("aucun"))
                onClique: lecteur.sousTitresSuivants()
            }
            BoutonPicto {
                visible: hote.estEpisode
                picto: "generique"; calage: "droite"; ecartBulle: barreLecture.leveeBulle; actif: !hote.aUnRepere && hote.debutMarque >= 0
                texte: hote.aUnRepere ? qsTr("Oublier le générique") : hote.debutMarque < 0 ? qsTr("Générique : début") : qsTr("Générique : fin")
                onClique: hote.marquerGenerique()
            }
            // Hors chaîne (on n'y choisit pas ce qui passe) et hors lecture d'extraits (un extrait d'extrait n'aurait pas de sens).
            BoutonPicto {
                visible: !hote.enChaine && hote.extraitsLus.length === 0
                picto: "extrait"; calage: "droite"; ecartBulle: barreLecture.leveeBulle; actif: hote.debutExtrait >= 0
                texte: hote.debutExtrait < 0 ? qsTr("Extrait : début") : qsTr("Extrait : fin")
                onClique: hote.marquerExtrait()
            }
            // La file n'a de bouton que lorsqu'elle contient quelque chose : la barre est déjà chargée.
            BoutonPicto {
                visible: hote.aSuivre.length > 0
                picto: "suite"; calage: "droite"; ecartBulle: barreLecture.leveeBulle; actif: voletSuite.visible
                texte: Jetons.phrase(qsTr("À suivre (%1)"), hote.aSuivre.length)
                onClique: { voletReglages.visible = false; voletSuite.ouvert = !voletSuite.ouvert }
            }
            BoutonPicto {
                id: boutonFin
                picto: "fin_programmes"; calage: "droite"; ecartBulle: barreLecture.leveeBulle
                // Une radio ne finit pas : rien à attendre d'elle.
                visible: hote.enCours.genre !== "radio"
                texte: hote.titresAvantFin > 1 ? qsTr("Fin des programmes : dans %n épisode(s)", "", hote.titresAvantFin)
                     : hote.finDesProgrammes ? qsTr("Fin des programmes : en service") : hote.finParEpisodes ? qsTr("Fin des programmes") : qsTr("Fin des programmes après ce titre")
                actif: hote.finDesProgrammes
                sansBulle: hote.choixFinOuvert      // elle couvrirait le panneau, qui porte déjà son titre
                onClique: hote.demanderFin()
                // Pendant un épisode : après celui-ci, après deux, après trois, ou pas du tout.
                Rectangle {
                    id: panneauFin
                    visible: hote.choixFinOuvert
                    anchors { right: parent.right; bottom: parent.top; bottomMargin: 0.6 * Jetons.u }
                    // Au moins 15 u ; le titre et les lignes l'élargissent s'ils sont plus longs.
                    width: Math.max(15 * Jetons.u, titreFin.implicitWidth + 1.7 * Jetons.u, mesureFin.width + 3.6 * Jetons.u)
                    TextMetrics { id: mesureFin; text: qsTr("Après %n épisode(s)", "", 3); font.family: Jetons.policeTexte; font.pixelSize: Jetons.u; font.weight: 700 }
                    height: lignesFin.height + 1.2 * Jetons.u
                    color: Jetons.surface
                    border.width: 1
                    border.color: Jetons.crete
                    Column {
                        id: lignesFin
                        x: 0.6 * Jetons.u; y: 0.6 * Jetons.u
                        width: parent.width - 1.2 * Jetons.u
                        Titre { id: titreFin; text: qsTr("Fin des programmes"); taille: 0.9 * Jetons.u; bottomPadding: 0.4 * Jetons.u; leftPadding: 0.5 * Jetons.u }
                        Repeater {
                            id: repetiteurFin
                            model: hote.choixDeFin
                            Rectangle {
                                id: ligneFin
                                required property int modelData
                                readonly property bool choisie: hote.titresAvantFin === modelData
                                width: lignesFin.width
                                height: 2.4 * Jetons.u
                                activeFocusOnTab: true
                                color: activeFocus ? Jetons.crete : survolFin.hovered ? Jetons.surface2 : "transparent"
                                Accessible.role: Accessible.RadioButton
                                Accessible.name: libelleFin.text
                                Accessible.checked: choisie
                                Accessible.onPressAction: hote.choisirFin(modelData)
                                Rectangle { x: 0.5 * Jetons.u; anchors.verticalCenter: parent.verticalCenter; width: 0.8 * Jetons.u; height: width
                                    color: ligneFin.choisie ? (ligneFin.activeFocus ? Jetons.fond : Jetons.crete) : "transparent"
                                    border.width: 1; border.color: ligneFin.activeFocus ? Jetons.fond : ligneFin.choisie ? Jetons.crete : Jetons.texte2 }
                                Texte { id: libelleFin; Accessible.ignored: true; x: 1.9 * Jetons.u; anchors.verticalCenter: parent.verticalCenter
                                    color: ligneFin.activeFocus ? Jetons.fond : ligneFin.choisie ? Jetons.crete : Jetons.texte; graisse: ligneFin.choisie ? 700 : 400
                                    text: ligneFin.modelData === 0 ? qsTr("Ne pas arrêter") : ligneFin.modelData === 1 ? qsTr("Après cet épisode") : qsTr("Après %n épisode(s)", "", ligneFin.modelData) }
                                HoverHandler { id: survolFin; cursorShape: Qt.PointingHandCursor }
                                TapHandler { gesturePolicy: TapHandler.WithinBounds; onTapped: hote.choisirFin(ligneFin.modelData) }      // saisie : voir Bouton.qml
                                Keys.onReturnPressed: hote.choisirFin(modelData)
                                Keys.onEnterPressed: hote.choisirFin(modelData)
                                Keys.onSpacePressed: hote.choisirFin(modelData)
                            }
                        }
                    }
                }
            }
            BoutonPicto { id: boutonSoiree; picto: "soiree"; calage: "droite"; ecartBulle: barreLecture.leveeBulle; texte: hote.soiree ? qsTr("Soirée : en service") : qsTr("Soirée"); actif: hote.soiree; onClique: hote.soiree = !hote.soiree }
            BoutonPicto { id: boutonImageSon; picto: "image_son"; calage: "droite"; ecartBulle: barreLecture.leveeBulle; texte: qsTr("Image et son"); actif: voletReglages.visible; onClique: { voletSuite.ouvert = false; voletReglages.visible = !voletReglages.visible } }
            BoutonPicto { picto: hote.enPleinEcran ? "quitter_plein_ecran" : "plein_ecran"; calage: "droite"; ecartBulle: barreLecture.leveeBulle
                texte: hote.enPleinEcran ? qsTr("Quitter le plein écran") : qsTr("Plein écran"); onClique: hote.basculerPleinEcran() }
        }
    }
}
