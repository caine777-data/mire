// Fondus en haut et en bas d'une zone qui défile : ils disent qu'il reste à lire de ce côté. Ils ne prennent pas la souris.
// Un chevron par-dessus : seul, le fondu ne se remarquait pas (audit designer 0.61, C3).
import QtQuick

Item {
    id: fondus
    required property Flickable defilant     // une zone voisine, pas un parent : dedans, les fondus défileraient avec le texte
    property color fond: Jetons.fond
    property real hauteur: 2 * Jetons.u      // au plus la marge que laisse Principal.montrerEntier : le focus n'est jamais sous le fondu
    readonly property real partFondue: 0.55  // part de la hauteur où le fondu passe de rien au fond plein
    readonly property color fondEfface: Qt.rgba(fond.r, fond.g, fond.b, 0)
    anchors.fill: defilant
    Repeater {
        model: [{ enBas: false }, { enBas: true }]
        Rectangle {
            id: fondu
            required property var modelData
            width: fondus.width; height: fondus.hauteur
            y: modelData.enBas ? fondus.height - height : 0
            // La marge d'un pixel évite un fondu qui clignote sur un arrondi de position.
            visible: modelData.enBas ? defilant.contentY < defilant.contentHeight - defilant.height - 1 : defilant.contentY > 1
            gradient: Gradient {
                // Plein sous le chevron, et pas seulement au bord : posé sur le titre d'une carte, il ne se lisait plus.
                GradientStop { position: fondu.modelData.enBas ? 0 : 1 - fondus.partFondue; color: fondu.modelData.enBas ? fondus.fondEfface : fondus.fond }
                GradientStop { position: fondu.modelData.enBas ? fondus.partFondue : 1; color: fondu.modelData.enBas ? fondus.fond : fondus.fondEfface }
            }
            Canvas {
                width: 1.1 * Jetons.u; height: 0.6 * Jetons.u
                anchors.horizontalCenter: parent.horizontalCenter
                y: fondu.modelData.enBas ? parent.height - height - 0.3 * Jetons.u : 0.3 * Jetons.u
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    ctx.strokeStyle = Jetons.texte2
                    ctx.lineWidth = Math.max(1.5, 0.12 * Jetons.u)
                    ctx.lineCap = "square"
                    const marge = ctx.lineWidth, haut = fondu.modelData.enBas ? marge : height - marge, bas = height - haut
                    ctx.beginPath()
                    ctx.moveTo(marge, haut); ctx.lineTo(width / 2, bas); ctx.lineTo(width - marge, haut)
                    ctx.stroke()
                }
            }
        }
    }
}
