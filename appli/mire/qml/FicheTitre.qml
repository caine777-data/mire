// Page d'un titre : jaquette, résumé et genres, lecture, et de quoi corriger une fiche en ligne erronée.
// Sans affiche, pas de case vide : le titre prend toute la largeur (maquette 0.79, variante B, choisie par Cédric).
// Elle ne lit rien elle-même : elle demande à la fenêtre (signaux lire, fermer, menu).
import QtQuick
import QtQuick.Controls

Item {
    id: page
    property string chemin: ""
    property real marge: 0
    signal lire(var position)     // où prendre le film, en secondes ; undefined : la fenêtre décide (reprise ou réglage)
    signal fermer()
    signal menu(var bouton)       // « Ajouter à une playlist »
    signal ouvrir(string chemin)         // un titre lié a été choisi : la fenêtre ouvre sa page
    signal lireBonus(string chemin)      // un bonus du film a été choisi : la fenêtre le lit seul
    signal versionChoisie(string chemin) // une autre version du film a été retenue : la fenêtre la range et rouvre la page
    property var versions: []            // ce que rend bibliotheque.versionsDe ; vide pour un film qui n'en a qu'une
    signal marquer(bool vu)              // « Marquer comme vu » ou « Remettre à voir »
    property var etatVu: ({ nombre: 0, vus: 0 })     // ce que rend bibliotheque.etatVu
    property var bonus: []               // ce que rend bibliotheque.bonusDe : [{ chemin, titre, duree }]
    property var lies: ({ titre: "", cartes: [] })   // ce que rend bibliotheque.titresLies

    // États de la fiche en ligne : les mêmes valeurs que FICHE_* dans bibliotheque.py.
    readonly property int etatACherche: 0
    readonly property int etatTrouvee: 1
    readonly property int etatChoisie: 3

    readonly property int lignesResumeCanape: 4
    readonly property int lignesResumeBureau: 12
    property var f: ({})                 // ce que rend bibliotheque.fiche
    // Une affiche en cours de chargement compte comme une affiche : sinon la page changerait de forme sous les yeux.
    // Ne pas lire image.visible : il est faux dès que la case est cachée, et l'affiche ne reviendrait jamais.
    readonly property bool sansAffiche: !f.vignette || image.status === Image.Error
    property bool enLigne: false         // la fiche de ce titre peut venir de TMDB
    property bool choix: false           // panneau « Ce n'est pas le bon film » ouvert
    property bool separation: false      // « Ce n'est pas le même film » : on désigne la version qui n'est pas ce film
    readonly property var rayon: Jetons.rayon(f.rayon || "Films")
    readonly property bool aUneFiche: f.ficheEtat === etatTrouvee || f.ficheEtat === etatChoisie
    readonly property string meta: [f.annee > 0 ? String(f.annee) : "", f.duree > 0 ? Jetons.dureeDite(f.duree) : "", f.genres || "",
                                    f.reprise > 0 ? "Vu à " + Math.round(f.avance * 100) + " %" : f.vu ? "Vu" : ""].filter(Boolean).join(" · ")

    function reprendreFocus() { boutonLire.forceActiveFocus() }     // après une lecture lancée d'ici
    function relire() {
        f = chemin ? bibliotheque.fiche(chemin) : ({})
        lies = chemin ? bibliotheque.titresLies(chemin) : ({ titre: "", cartes: [] })
        etatVu = chemin ? bibliotheque.etatVu(chemin) : ({ nombre: 0, vus: 0 })
        bonus = chemin ? bibliotheque.bonusDe(chemin) : []
        versions = chemin ? bibliotheque.versionsDe(chemin) : []
        enLigne = Jetons.aFiches(f.rayon) && fiches.actives()
    }
    function ouvrirChoix() {
        choix = true
        choixFilm.ouvrir(f.titre)
    }
    onCheminChanged: {
        choix = false
        separation = false
        relire()
        if (chemin) boutonLire.forceActiveFocus()
    }
    // Au retour du lecteur, l'avancement a changé.
    onVisibleChanged: if (visible) relire()
    Connections { target: bibliotheque; function onMarquageChanged() { if (page.visible) page.relire() } }
    Connections {
        target: fiches
        function onChange() { page.relire() }
    }

    // Place laissée à gauche du contenu : le contour de focus déborde du bouton, et la zone qui défile le coupait.
    readonly property real debordFocus: 0.5 * Jetons.u

    // La page continue souvent sous le bas de l'écran (bonus, titres liés) : même signe que dans les Réglages.
    FondusVerticaux { objectName: "fondus"; defilant: defile; z: 1 }
    Flickable {
        id: defile
        objectName: "defile"
        anchors.fill: parent
        anchors.leftMargin: -page.debordFocus
        anchors.rightMargin: page.marge
        contentHeight: contenu.height + 2 * Jetons.u
        clip: true

        Column {
            id: contenu
            x: page.debordFocus
            width: parent.width - page.debordFocus
            spacing: 1.4 * Jetons.u

            // Retour au rayon : un lien discret, pas un bouton. Échap et Retour arrière restent les vrais chemins,
            // et le haut de la page revient au titre.
            LienRetour { id: lienRetour; vers: page.rayon.nom; dit: "Retour au rayon " + page.rayon.nom; onClique: page.fermer() }

            Row {
                width: parent.width
                spacing: 2.2 * Jetons.u

                Rectangle {
                    id: jaquette
                    objectName: "jaquette"
                    visible: !page.sansAffiche
                    // Plus étroite en canapé : les caractères y sont plus gros et le texte a besoin de la place.
                    width: (Jetons.canape ? 12 : 15) * Jetons.u
                    height: width * 1.5
                    color: Jetons.surface2
                    clip: true
                    Image {
                        id: image
                        anchors.fill: parent
                        source: page.f.vignette || ""
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        sourceSize.width: 720
                        visible: status === Image.Ready
                    }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 0.3 * Jetons.u; color: page.rayon.encre }
                }

                Column {
                    width: parent.width - (page.sansAffiche ? 0 : jaquette.width + parent.spacing)
                    spacing: 0.9 * Jetons.u

                    Titre { objectName: "titreFilm"; width: parent.width; text: page.f.titre || ""; taille: 2.6 * Jetons.u; wrapMode: Text.WordWrap; maximumLineCount: 3 }
                    Texte { width: parent.width; visible: text !== ""; color: Jetons.texte2; text: page.meta; wrapMode: Text.WordWrap; elide: Text.ElideNone }
                    Texte {
                        visible: text !== ""
                        width: Math.min(parent.width, 44 * Jetons.u)
                        text: page.f.resume || ""
                        color: Jetons.texte2
                        wrapMode: Text.WordWrap
                        // En canapé, le résumé est coupé pour que « Lire » reste à l'écran sans défilement.
                        maximumLineCount: Jetons.canape ? page.lignesResumeCanape : page.lignesResumeBureau
                        lineHeight: 1.45
                    }
                    // Flow : en Canapé, à côté d'une affiche, les quatre boutons ne tiennent pas sur une ligne.
                    Flow {
                        width: parent.width
                        spacing: 0.6 * Jetons.u
                        topPadding: 0.4 * Jetons.u
                        bottomPadding: 0.8 * Jetons.u
                        Bouton {
                            id: boutonLire
                            principal: true
                            encre: page.rayon.encre; surEncre: page.rayon.surEncre
                            texte: page.f.reprise > 0 ? "Reprendre à " + Jetons.minutage(page.f.reprise, page.f.duree) : page.f.vu ? "Revoir" : "Lire"
                            onClique: page.lire(undefined)
                        }
                        Bouton { objectName: "depuisLeDebut"; visible: page.f.reprise > 0; texte: "Depuis le début"; onClique: page.lire(0) }
                        Bouton { id: boutonPlaylists; visible: !Jetons.lectureSeule; texte: "Ajouter à une playlist"; onClique: page.menu(boutonPlaylists) }
                        Bouton {
                            visible: page.etatVu.nombre > 0
                            texte: page.etatVu.vus > 0 ? "Remettre à voir" : "Marquer comme vu"
                            onClique: page.marquer(page.etatVu.vus === 0)
                        }
                    }

                    Grid {
                        columns: 2
                        columnSpacing: 1.2 * Jetons.u
                        rowSpacing: 0.7 * Jetons.u
                        width: parent.width
                        // --- Versions du film : celle qui est lue, et de quoi en retenir une autre ---
                        Texte { visible: page.versions.length > 0; color: Jetons.texte2; text: "Version"; height: 2.9 * Jetons.u; verticalAlignment: Text.AlignVCenter }
                        Flow {
                            id: listeVersions
                            visible: page.versions.length > 0
                            width: parent.width - 11 * Jetons.u
                            spacing: 0.6 * Jetons.u
                            // La version lue au style des Choix (fond, filet blanc, « lue » en gras) : le blanc plein reste au focus.
                            // Le détail tient sur deux lignes : montage, puis durée, définition et poids, qui servent à choisir.
                            Repeater {
                                model: page.versions
                                Rectangle {
                                    id: caseVersion
                                    required property var modelData
                                    readonly property bool lue: modelData.choisie
                                    readonly property string ligne1: (modelData.edition || modelData.fichier) + (lue ? " · lue" : "")
                                    readonly property string ligne2: [modelData.duree > 0 ? Jetons.dureeDite(modelData.duree) : "",
                                                                      modelData.definition, modelData.poids].filter(Boolean).join(" · ")
                                    // En séparation, la version lue n'est pas à désigner : c'est elle, ce film.
                                    readonly property bool actionnable: !lue
                                    width: Math.min(listeVersions.width, Math.max(texte1.implicitWidth, texte2.implicitWidth) + 1.6 * Jetons.u)
                                    height: colonne.implicitHeight + 0.9 * Jetons.u
                                    activeFocusOnTab: actionnable
                                    color: activeFocus ? Jetons.crete : lue || (actionnable && survolVersion.hovered) ? Jetons.surface2 : "transparent"
                                    border.width: 1
                                    border.color: activeFocus || lue ? Jetons.crete : page.separation && actionnable ? Jetons.texte2 : Jetons.trait
                                    Accessible.role: Accessible.Button
                                    Accessible.name: ligne1 + ", " + ligne2 + (page.separation && actionnable ? ", n'est pas ce film" : "")
                                    Accessible.onPressAction: caseVersion.activer()
                                    function activer() {
                                        if (!actionnable) return
                                        if (page.separation) {
                                            bibliotheque.separerVersion(modelData.chemin)
                                            page.separation = false
                                            page.relire()
                                            page.reprendreFocus()
                                        } else {
                                            page.versionChoisie(modelData.chemin)
                                        }
                                    }
                                    Column {
                                        id: colonne
                                        anchors.verticalCenter: parent.verticalCenter
                                        x: 0.8 * Jetons.u
                                        width: parent.width - 1.6 * Jetons.u
                                        Texte {
                                            Accessible.ignored: true
                                            id: texte1
                                            width: parent.width
                                            elide: Text.ElideRight
                                            text: caseVersion.ligne1
                                            graisse: caseVersion.lue ? 700 : 500
                                            color: caseVersion.activeFocus ? Jetons.fond : Jetons.texte
                                        }
                                        Texte {
                                            Accessible.ignored: true
                                            id: texte2
                                            visible: text !== ""
                                            width: parent.width
                                            elide: Text.ElideRight
                                            text: caseVersion.ligne2
                                            taille: 0.87 * Jetons.u
                                            color: caseVersion.activeFocus ? Jetons.fond : Jetons.texte2
                                        }
                                    }
                                    HoverHandler { id: survolVersion; cursorShape: caseVersion.actionnable ? Qt.PointingHandCursor : Qt.ArrowCursor }
                                    TapHandler { onTapped: caseVersion.activer() }
                                    Keys.onReturnPressed: activer()
                                    Keys.onEnterPressed: activer()
                                    Keys.onSpacePressed: activer()
                                }
                            }
                        }
                        // Une fiche en ligne fausse peut réunir deux films différents : on sort le mauvais fichier du groupe.
                        Item { visible: page.versions.length > 0; width: 1; height: 1 }
                        Flow {
                            visible: page.versions.length > 0
                            width: parent.width - 11 * Jetons.u
                            spacing: 0.6 * Jetons.u
                            Texte {
                                visible: page.separation
                                height: 2.9 * Jetons.u
                                verticalAlignment: Text.AlignVCenter
                                color: Jetons.texte2
                                text: "Choisissez le fichier qui n'est pas ce film."
                            }
                            Bouton {
                                texte: page.separation ? "Annuler" : "Ce n'est pas le même film"
                                onClique: page.separation = !page.separation
                            }
                        }
                        Texte { color: Jetons.texte2; text: "Emplacement" }
                        // Le nom du dossier suffit à s'y retrouver ; le chemin entier, coupé au milieu, ne se lisait pas.
                        Texte {
                            width: parent.width - 11 * Jetons.u
                            text: Jetons.cheminNatif(page.f.dossier).split(/[\\/]/).filter(Boolean).pop() || ""
                            elide: Text.ElideRight
                            Accessible.name: "Emplacement : " + Jetons.cheminNatif(page.f.dossier)
                            HoverHandler { id: survolEmplacement }
                            ToolTip.visible: survolEmplacement.hovered
                            ToolTip.delay: 400
                            ToolTip.text: Jetons.cheminNatif(page.f.dossier)
                        }
                        // Même hauteur que le bouton voisin, pour que le libellé reste sur sa ligne.
                        Texte { visible: page.enLigne; color: Jetons.texte2; text: "Fiche en ligne"; height: 2.9 * Jetons.u; verticalAlignment: Text.AlignVCenter }
                        // Flow : en canapé, le bouton passe sous la phrase au lieu de sortir de l'écran.
                        Flow {
                            visible: page.enLigne
                            width: parent.width - 11 * Jetons.u
                            spacing: 0.9 * Jetons.u
                            Texte {
                                height: 2.9 * Jetons.u      // celle du bouton, qu'il soit montré ou non : la ligne ne saute pas
                                verticalAlignment: Text.AlignVCenter
                                width: Math.min(implicitWidth, parent.width)
                                text: page.aUneFiche ? "Fournie par TMDB."
                                    : page.f.ficheEtat === page.etatACherche ? "Recherche en cours." : "Aucune fiche pour ce film."
                            }
                            Bouton {
                                visible: !page.choix && page.f.ficheEtat !== page.etatACherche
                                texte: page.aUneFiche ? "Ce n'est pas le bon film" : "Chercher une fiche"
                                onClique: page.ouvrirChoix()
                            }
                        }
                    }

                    // --- Choisir une autre fiche : le même panneau que pour une série (ChoixFiche.qml) ---
                    ChoixFiche {
                        id: choixFilm
                        visible: page.choix
                        width: Math.min(parent.width, 44 * Jetons.u)
                        cible: page.chemin
                        estSerie: false
                        aUneFiche: page.aUneFiche
                        onFerme: { page.choix = false; boutonLire.forceActiveFocus() }
                    }
                }
            }

            // --- Bonus du film : coulisses, scènes coupées, bande-annonce (voir bonus.py) ---
            Column {
                visible: page.bonus.length > 0
                width: parent.width
                spacing: 0.8 * Jetons.u
                Titre { text: "Bonus"; taille: 1.1 * Jetons.u }
                Flow {
                    width: parent.width
                    spacing: 0.9 * Jetons.u
                    Repeater {
                        model: page.bonus
                        Rectangle {
                            id: unBonus
                            required property var modelData
                            width: (Jetons.canape ? 13 : 14.5) * Jetons.u
                            height: 3.4 * Jetons.u
                            activeFocusOnTab: true
                            color: survolBonus.hovered ? Jetons.surface2 : Jetons.surface
                            border.width: activeFocus ? 0.2 * Jetons.u : 1
                            border.color: activeFocus ? Jetons.crete : Jetons.trait
                            Accessible.role: Accessible.Button
                            Accessible.name: "Bonus : " + modelData.titre + (modelData.duree > 0 ? ", " + Jetons.dureeDite(modelData.duree) : "")
                            Accessible.onPressAction: page.lireBonus(modelData.chemin)
                            Keys.onReturnPressed: page.lireBonus(modelData.chemin)
                            Keys.onEnterPressed: page.lireBonus(modelData.chemin)
                            Texte { Accessible.ignored: true; x: 0.9 * Jetons.u; y: 0.4 * Jetons.u; width: parent.width - 1.8 * Jetons.u; graisse: 600; text: unBonus.modelData.titre }
                            Texte { Accessible.ignored: true; x: 0.9 * Jetons.u; y: 1.8 * Jetons.u; width: parent.width - 1.8 * Jetons.u; visible: unBonus.modelData.duree > 0
                                color: Jetons.texte2; taille: 0.87 * Jetons.u; text: Jetons.dureeDite(unBonus.modelData.duree) }
                            HoverHandler { id: survolBonus; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: page.lireBonus(unBonus.modelData.chemin) }
                        }
                    }
                }
            }

            // --- Titres liés : du même réalisateur, ou du même dossier ---
            Column {
                visible: page.lies.cartes.length > 0
                width: parent.width
                spacing: 0.8 * Jetons.u
                Titre { text: page.lies.titre; taille: 1.1 * Jetons.u }
                Flow {
                    id: rangeeLiee
                    width: parent.width
                    spacing: 1.1 * Jetons.u
                    readonly property real largeurCarte: 9 * Jetons.u       // assez pour écrire dans la case le titre d'un film sans affiche
                    // Des lignes pleines seulement : une carte seule sur la dernière ligne a l'air d'un oubli (audit designer 0.61, C1).
                    // Une seule ligne incomplète reste montrée telle quelle, il n'y a rien d'autre.
                    readonly property int parLigne: Math.max(1, Math.floor((width + spacing) / (largeurCarte + spacing)))
                    readonly property int montrees: page.lies.cartes.length <= parLigne ? page.lies.cartes.length
                                                    : Math.floor(page.lies.cartes.length / parLigne) * parLigne
                    Repeater {
                        model: page.lies.cartes.slice(0, rangeeLiee.montrees)
                        Item {
                            id: lie
                            objectName: "titreLie"
                            required property var modelData
                            // Comme sur les cartes du rayon : le titre est écrit dans la case ou dessous, jamais aux deux endroits.
                            readonly property bool sansImage: !modelData.vignette || imageLiee.status === Image.Error
                            width: rangeeLiee.largeurCarte
                            height: width * 1.5 + 3.2 * Jetons.u
                            activeFocusOnTab: true
                            Accessible.role: Accessible.Button
                            Accessible.name: modelData.titre + (modelData.annee > 0 ? ", " + modelData.annee : "")
                            Accessible.onPressAction: page.ouvrir(modelData.chemin)
                            Keys.onReturnPressed: page.ouvrir(modelData.chemin)
                            Rectangle {
                                id: jaquetteLiee
                                width: parent.width; height: width * 1.5
                                color: Jetons.surface2
                                SansAffiche {
                                    objectName: "sansAffiche"
                                    anchors.fill: parent
                                    visible: lie.sansImage
                                    titre: lie.modelData.titre
                                    mention: lie.modelData.annee > 0 ? String(lie.modelData.annee) : ""
                                    encre: page.rayon.encre
                                    tailleMin: 0.72 * Jetons.u      // « Transatlantique » tient entier dans 9 u
                                }
                                Image {
                                    id: imageLiee
                                    anchors.fill: parent
                                    source: lie.modelData.vignette ? "file:///" + lie.modelData.vignette : ""
                                    fillMode: Image.PreserveAspectCrop
                                    asynchronous: true
                                    sourceSize.width: 320
                                }
                                Rectangle { anchors.fill: parent; color: "transparent"; border.width: 0.2 * Jetons.u; border.color: Jetons.crete; visible: lie.activeFocus || survolLie.hovered }
                            }
                            Texte { Accessible.ignored: true; anchors.top: jaquetteLiee.bottom; anchors.topMargin: 0.4 * Jetons.u; width: parent.width; visible: !lie.sansImage; text: lie.modelData.titre; taille: 0.9 * Jetons.u }
                            Texte { Accessible.ignored: true; anchors.top: jaquetteLiee.bottom; anchors.topMargin: 1.7 * Jetons.u; width: parent.width; visible: !lie.sansImage && lie.modelData.annee > 0
                                text: lie.modelData.annee; color: Jetons.texte2; taille: 0.87 * Jetons.u }
                            HoverHandler { id: survolLie; cursorShape: Qt.PointingHandCursor }
                            TapHandler { onTapped: page.ouvrir(lie.modelData.chemin) }
                        }
                    }
                }
            }
        }
    }
}
