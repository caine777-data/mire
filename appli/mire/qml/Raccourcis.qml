// Raccourcis clavier du lecteur et de la bibliothèque, sortis de Principal.qml. Ce ne sont que des Shortcut :
// l'état qu'ils lisent (cartonEnMain, telecommandeSurBarre, suiteSurPage...) et les fonctions qu'ils appellent
// restent dans la fenêtre, passée dans « hote ». Les éléments de la page qu'ils consultent sont passés un par un,
// sous un autre nom que leur id (une propriété nommée comme l'id qu'on lui donne se lirait elle-même).
// Toute touche ajoutée ici s'ajoute aussi à la liste de FicheRaccourcis.qml.
import QtQuick
import QtQuick.Controls.Basic
import Mire

Item {
    required property var hote
    required property Item lecteurHabille   // habillage du lecteur (barre, carton, montrer())
    required property Item voletImage       // volet Image et son
    required property Item champRecherche   // un champ de saisie garde ses lettres et son Retour arrière
    required property Item reglagesPage
    required property Item rayonPage
    required property var etiquettesVolet
    required property Item playlistsPage

    // --- Raccourcis --- (toute touche ajoutée ici s'ajoute aussi à la liste de FicheRaccourcis.qml)
    // Ceux du lecteur et le Retour de la bibliothèque se taisent pendant « Pas de signal » (panneLecture) :
    // un raccourci passe avant la touche d'un bouton, et la mire n'aurait jamais reçu OK, Retour ni les flèches.
    Shortcut { sequence: "F1"; onActivated: hote.aideOuverte = !hote.aideOuverte }
    // « ? » reste une lettre dans un champ de saisie.
    Shortcut { sequence: "?"; enabled: !(hote.activeFocusItem && hote.activeFocusItem.cursorPosition !== undefined); onActivated: hote.aideOuverte = !hote.aideOuverte }
    // Fiche ouverte, Échap et Retour ne font que la fermer : les autres raccourcis de ces touches se taisent (voir leur « enabled »).
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: hote.aideOuverte; onActivated: hote.aideOuverte = false }
    // En Bureau, Entrée lance l'épisode annoncé. En Canapé, c'est le bouton du carton qui a le focus qui répond (cartonEnMain).
    Shortcut { sequences: ["Return", "Enter"]; enabled: hote.episodePropose !== "" && !hote.aideOuverte && !hote.cartonEnMain; onActivated: hote.lancerEpisodePropose() }
    Shortcut { sequences: ["Left", "Up"]; enabled: hote.cartonEnMain && !hote.aideOuverte; onActivated: hote.focusCarton(-1) }
    Shortcut { sequences: ["Right", "Down"]; enabled: hote.cartonEnMain && !hote.aideOuverte; onActivated: hote.focusCarton(1) }
    // Panneau « Fin des programmes » : seules ses lignes répondent aux flèches (gauche et droite sont sans effet).
    Shortcut { sequence: "Up"; enabled: hote.choixFinEnMain && !hote.aideOuverte; onActivated: hote.focusChoixFin(-1) }
    Shortcut { sequence: "Down"; enabled: hote.choixFinEnMain && !hote.aideOuverte; onActivated: hote.focusChoixFin(1) }
    Shortcut { sequence: "Space"; enabled: lecteur.chemin !== "" && !champRecherche.activeFocus && !hote.panneLecture; onActivated: lecteur.basculerPause() }
    Shortcut { sequence: "Left"; enabled: !hote.panneLecture && hote.videoOuverte && !hote.telecommandeSurBarre && !hote.cartonEnMain && !hote.choixFinEnMain && !(Jetons.canape && voletImage.visible); onActivated: { lecteur.sauter(-hote.sautArriere); lecteurHabille.montrer() } }
    Shortcut { sequence: "Right"; enabled: !hote.panneLecture && hote.videoOuverte && !hote.telecommandeSurBarre && !hote.cartonEnMain && !hote.choixFinEnMain && !(Jetons.canape && voletImage.visible); onActivated: { lecteur.sauter(hote.sautAvant); lecteurHabille.montrer() } }
    Shortcut { sequence: "Escape"; enabled: !hote.aideOuverte && !hote.panneLecture && (hote.videoOuverte && !Jetons.canape)
        // En plein écran, Échap en sort d'abord et la vidéo continue ; un second appui arrête la lecture.
        // Un panneau ouvert sur le film, Échap le referme seulement : « fin après N épisodes » (audit 0.61, C5), « Image et
        // son » ou « À suivre » (audit d'ergonomie 0.96.1, I3).
        onActivated: hote.choixFinOuvert ? hote.choixFinOuvert = false
                   : hote.fermerVolets() ? hote.rendreFocusALaPage()
                   : hote.enPleinEcran ? hote.basculerPleinEcran() : hote.arreterLecture() }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: !hote.aideOuverte && !hote.panneLecture && (hote.videoOuverte && Jetons.canape); onActivated: hote.retourLecteur() }
    Shortcut { sequence: "Left"; enabled: !hote.panneLecture && hote.videoOuverte && hote.telecommandeSurBarre && !hote.cartonEnMain && !hote.choixFinEnMain && !voletImage.visible; onActivated: hote.focusBarre(-1) }
    Shortcut { sequence: "Right"; enabled: !hote.panneLecture && hote.videoOuverte && hote.telecommandeSurBarre && !hote.cartonEnMain && !hote.choixFinEnMain && !voletImage.visible; onActivated: hote.focusBarre(1) }
    Shortcut { sequence: "Up"; enabled: !hote.aideOuverte && !hote.panneLecture && hote.videoOuverte && hote.telecommandeSurBarre && !hote.cartonEnMain && !hote.choixFinEnMain && !voletImage.visible; onActivated: hote.prendreBarre(lecteurHabille.retour) }
    Shortcut { sequence: "Down"; enabled: !hote.aideOuverte && !hote.panneLecture && hote.videoOuverte && hote.telecommandeSurBarre && !hote.cartonEnMain && !hote.choixFinEnMain && !voletImage.visible; onActivated: hote.prendreBarre(null) }
    // Barre rangée, hors chaîne (où haut et bas zappent) : haut ou bas l'appellent, Entrée met en pause ou relance.
    Shortcut { sequences: ["Up", "Down"]; enabled: !hote.aideOuverte && !hote.panneLecture && hote.videoOuverte && Jetons.canape && !hote.telecommandeSurBarre && !hote.cartonEnMain && !hote.choixFinEnMain && !hote.enChaine && !voletImage.visible; onActivated: hote.prendreBarre(null) }
    Shortcut { sequences: ["Return", "Enter"]; enabled: !hote.panneLecture && hote.videoOuverte && Jetons.canape && !hote.telecommandeSurBarre && !hote.dansGenerique && !voletImage.visible && hote.episodePropose === ""
        onActivated: { lecteur.basculerPause(); lecteurHabille.montrer() } }
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: hote.suiteSurPage && !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !champRecherche.activeFocus
        onActivated: hote.fermerSuiteSurPage() }
    // « Fichiers à vérifier » : Échap (et Retour arrière en Canapé) rend la page des réglages.
    Shortcut { sequences: Jetons.canape ? ["Escape", "Backspace"] : ["Escape"]
        enabled: reglagesPage.visible && reglagesPage.aVerifierOuvert && !hote.suiteSurPage && !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture
        onActivated: reglagesPage.aVerifierOuvert = false }
    Shortcut { sequence: "Escape"; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !hote.suiteSurPage && (!hote.videoOuverte && hote.ficheOuverte !== ""); onActivated: hote.fermerFiche() }
    Shortcut { sequence: "Backspace"; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !hote.suiteSurPage && (Jetons.canape && !hote.videoOuverte && hote.ficheOuverte !== ""); onActivated: hote.fermerFiche() }
    Shortcut { sequence: "Backspace"; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !hote.suiteSurPage && (Jetons.canape && !hote.videoOuverte && hote.ficheOuverte === "" && hote.sansFicheOuverte)
        onActivated: { hote.sansFicheOuverte = false; Qt.callLater(hote.entrerContenu) } }
    // Touche Menu (ou M à la télécommande) : le cartouche de la carte, de la ligne ou de la tuile qui a le focus.
    Shortcut { sequences: Jetons.canape ? ["Menu", "M"] : ["Menu"]; enabled: !hote.voileOuvert && !hote.videoOuverte && !hote.panneLecture && !hote.aideOuverte && hote.elementAMenu !== null
        onActivated: hote.elementAMenu.menu() }
    // Télécommande : Retour remonte d'un cran dans la bibliothèque (voir retour()). Un champ de saisie garde son Retour arrière.
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !hote.suiteSurPage && !(reglagesPage.visible && reglagesPage.aVerifierOuvert) && (Jetons.canape && !hote.videoOuverte && hote.ficheOuverte === "" && !hote.sansFicheOuverte && !champRecherche.activeFocus && !etiquettesVolet.visible && !playlistsPage.menuRegle.visible && !playlistsPage.enDeplacement); onActivated: hote.remonter() }
    // Un titre de playlist en cours de déplacement revient à sa place.
    Shortcut { sequences: ["Escape", "Backspace"]; enabled: playlistsPage.enDeplacement && !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture; onActivated: playlistsPage.annulerDeplacement() }
    // Un menu ouvert se referme à Retour, comme à Échap.
    Shortcut { sequence: "Backspace"; enabled: !hote.aideOuverte && (Jetons.canape && playlistsPage.menuRegle.visible); onActivated: playlistsPage.menuRegle.close() }
    Shortcut { sequence: "Escape"; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !hote.suiteSurPage && (!hote.videoOuverte && hote.sansFicheOuverte); onActivated: hote.sansFicheOuverte = false }
    // Au bureau, Échap referme la page d'une saga et rend le rayon (en Canapé, c'est « remonter » qui s'en charge).
    Shortcut { sequence: "Escape"; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !hote.suiteSurPage && !Jetons.canape && !hote.videoOuverte && hote.sagaOuverte !== 0
                   && hote.ficheOuverte === "" && !hote.sansFicheOuverte && !champRecherche.activeFocus && !etiquettesVolet.visible; onActivated: hote.fermerSaga() }
    // De même pour une série ouverte.
    Shortcut { sequence: "Escape"; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !hote.suiteSurPage && !Jetons.canape && !hote.videoOuverte && hote.serieOuverte !== ""
                   && !champRecherche.activeFocus && !etiquettesVolet.visible; onActivated: hote.aller("Séries") }
    // De même pour un album ouvert.
    Shortcut { sequence: "Escape"; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture && !hote.suiteSurPage && !Jetons.canape && !hote.videoOuverte && hote.albumOuvert !== ""
                   && !champRecherche.activeFocus && !etiquettesVolet.visible; onActivated: hote.fermerAlbum() }
    // Volet ouvert, les flèches gardent leur rôle habituel : on doit pouvoir parcourir ses réglages.
    Shortcut { sequence: "Up"; enabled: !hote.aideOuverte && hote.videoOuverte && hote.enChaine && !voletImage.visible && !hote.telecommandeSurBarre; onActivated: hote.zapper(1) }
    // Page précédente et page suivante : les touches « chaîne + / − » des télécommandes. Elles valent aussi pour la
    // chaîne Musique, qui joue pendant qu'on parcourt la bibliothèque : là, haut et bas servent à se déplacer.
    Shortcut { sequence: "PgUp"; enabled: !hote.aideOuverte && hote.enChaine && !voletImage.visible; onActivated: hote.zapper(1) }
    Shortcut { sequence: "PgDown"; enabled: !hote.aideOuverte && hote.enChaine && !voletImage.visible; onActivated: hote.zapper(-1) }
    Shortcut { sequence: "Down"; enabled: !hote.aideOuverte && hote.videoOuverte && hote.enChaine && !voletImage.visible && !hote.telecommandeSurBarre; onActivated: hote.zapper(-1) }
    // Entrée (OK de la télécommande) passe le générique tant que le bouton est à l'écran.
    Shortcut { sequences: ["Return", "Enter"]; enabled: hote.dansGenerique && !voletImage.visible && !hote.telecommandeSurBarre; onActivated: hote.passerGenerique() }
    // Barre du lecteur effacée : Tab n'a plus aucun bouton où aller, il la ramène.
    Shortcut { sequences: ["Tab", "Shift+Tab"]; enabled: lecteurHabille.barreARappeler && !hote.aideOuverte && !hote.voileOuvert && !hote.panneLecture
        onActivated: lecteurHabille.rappeler() }
    // Sur Mac, « Ctrl » est la touche ⌘ : ⌘ F, distinct de ctrl ⌘ F (plein écran).
    Shortcut { sequence: "Ctrl+F"; enabled: !hote.aideOuverte && !hote.voileOuvert && !hote.videoOuverte && !hote.panneLecture && champRecherche.enabled
        onActivated: { champRecherche.forceActiveFocus(); champRecherche.selectAll() } }
    // Volume. Dans la colonne de gauche, Ctrl+Haut et Ctrl+Bas gardent leur rôle : déplacer l'entrée (voir Rail.qml).
    Shortcut { sequence: "Ctrl+Up"; enabled: lecteur.chemin !== "" && !hote.railEnMain; onActivated: hote.changerVolume(1) }
    Shortcut { sequence: "Ctrl+Down"; enabled: lecteur.chemin !== "" && !hote.railEnMain; onActivated: hote.changerVolume(-1) }
    // Sur Mac, « Ctrl » veut dire ⌘, et ⌘M range la fenêtre dans le Dock, F11 montre le bureau. « Meta » y est la touche ctrl.
    readonly property bool surMac: Qt.platform.os === "osx"
    Shortcut { sequence: surMac ? "Meta+M" : "Ctrl+M"; enabled: lecteur.chemin !== ""; autoRepeat: false; onActivated: hote.couperSon() }
    Shortcut { sequence: surMac ? "Ctrl+Meta+F" : "F11"; onActivated: hote.basculerPleinEcran() }
}
