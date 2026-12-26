// L'écran d'une bibliothèque qui ne se lit plus, montré avant que l'interface existe (voir secours.py).
// La fenêtre principale n'est pas construite : ni ses règles de focus, ni ses raccourcis. Les flèches se règlent donc ici, et
// Retour ne fait rien : il ne quitte jamais Mire.
import QtQuick

Rectangle {
    id: ecran
    property string jour: ""        // « 24 décembre » ; vide : aucune sauvegarde en bon état
    property bool canape: false
    signal choisi(string reponse)   // « reprendre », « vide » ou « quitter »

    anchors.fill: parent
    z: 30                           // au-dessus de l'animation d'ouverture
    color: Jetons.fond
    // Principal.qml ne règle ces deux jetons qu'après la bibliothèque.
    onHeightChanged: if (height > 0) Jetons.hauteurFenetre = height
    Component.onCompleted: { Jetons.canape = canape; Qt.callLater(premier.forceActiveFocus) }
    // Un clic à côté ne passe pas l'animation d'ouverture, dessous.
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true; onWheel: molette => { molette.accepted = true } }

    MireService {
        anchors.fill: parent
        etat: "panne"; marque: true; largeurCartouche: 53 * Jetons.u
        titre: qsTr("Votre bibliothèque est abîmée")
        phrase: [qsTr("Mire n'arrive plus à lire le fichier où sont rangés vos titres, vos reprises et vos playlists. Vos films, vos séries et votre musique n'ont rien."),
                 ecran.jour !== "" ? Jetons.phrase(qsTr("La sauvegarde du %1 est en bon état. Ce que vous avez regardé ou rangé depuis ce jour-là sera à refaire."), ecran.jour)
                                   : qsTr("Il n'y a pas de sauvegarde en bon état sur ce poste. Si vous en avez fait une ailleurs (NAS, clé USB), repartez d'une bibliothèque vide, puis « Restaurer » dans Réglages, Sauvegarde et postes."),
                 qsTr("Dans tous les cas, l'ancien fichier est gardé.")].join("\n\n")
        Bouton {
            id: premier
            principal: true
            texte: ecran.jour !== "" ? Jetons.phrase(qsTr("Reprendre la sauvegarde du %1"), ecran.jour) : qsTr("Repartir d'une bibliothèque vide")
            onClique: ecran.choisi(ecran.jour !== "" ? "reprendre" : "vide")
            Keys.onRightPressed: (vide.visible ? vide : quitter).forceActiveFocus()
        }
        Bouton {
            id: vide
            visible: ecran.jour !== ""
            texte: qsTr("Repartir d'une bibliothèque vide")
            onClique: ecran.choisi("vide")
            Keys.onLeftPressed: premier.forceActiveFocus()
            Keys.onRightPressed: quitter.forceActiveFocus()
        }
        Bouton {
            id: quitter
            texte: qsTr("Quitter")
            onClique: ecran.choisi("quitter")
            Keys.onLeftPressed: (vide.visible ? vide : premier).forceActiveFocus()
        }
    }
}
