// Gestes d'une ligne de playlist ou de file (audit designer 0.65, I12) : monter, descendre, retirer, en pictogrammes
// au lieu de quatre boutons écrits par ligne (quarante pour dix titres). Ils ne se montrent qu'au survol ou au focus
// de leur ligne ; la bulle dit le geste. Lire n'en fait pas partie : un clic sur la ligne lit le titre.
import QtQuick

Row {
    id: actions
    property bool montrerMonter: true
    property bool montrerDescendre: true
    property bool montrerRetirer: true
    property bool peutMonter: true             // première ligne : on ne monte pas plus haut
    property bool peutDescendre: true
    property bool bulleDessous: false          // première ligne d'une liste qui rogne : la bulle passe dessous
    // Vrai quand l'un des pictogrammes a le focus : la ligne garde alors ses gestes visibles (télécommande, Tab).
    readonly property bool aLeFocus: boutonMonter.activeFocus || boutonDescendre.activeFocus || boutonRetirer.activeFocus
    signal monter()
    signal descendre()
    signal retirer()
    spacing: 0.3 * Jetons.u

    // Les boutons gardent leur place, éteints quand le geste ne mène nulle part : la colonne ne saute pas d'une ligne à l'autre.
    BoutonPicto {
        visible: actions.montrerMonter
        id: boutonMonter
        picto: "monter"; texte: qsTr("Monter"); cote: 2.4 * Jetons.u; calage: "droite"; bulleDessous: actions.bulleDessous
        enabled: actions.peutMonter; opacity: actions.peutMonter ? 1 : 0.3        // pas « enabled » : un panneau ouvert éteint toute la page
        onClique: actions.monter()
    }
    BoutonPicto {
        visible: actions.montrerDescendre
        id: boutonDescendre
        picto: "descendre"; texte: qsTr("Descendre"); cote: 2.4 * Jetons.u; calage: "droite"; bulleDessous: actions.bulleDessous
        enabled: actions.peutDescendre; opacity: actions.peutDescendre ? 1 : 0.3
        onClique: actions.descendre()
    }
    BoutonPicto {
        visible: actions.montrerRetirer
        id: boutonRetirer
        picto: "retirer"; texte: qsTr("Retirer"); cote: 2.4 * Jetons.u; calage: "droite"; bulleDessous: actions.bulleDessous
        onClique: actions.retirer()
    }
}
