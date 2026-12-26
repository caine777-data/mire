// Pictogrammes du lecteur : au trait, à bouts carrés et jointures en onglet, dessinés sur une grille de 24.
// Dessinés à la main plutôt qu'en images : ils suivent l'unité de l'interface et prennent la couleur qu'on leur lie.
import QtQuick

Canvas {
    id: picto
    property string nom
    property color couleur: Jetons.texte
    property bool plein: false          // lecture et pause en aplat, sur le bouton blanc
    readonly property real grille: 24
    readonly property real trait: Math.max(1.7, 0.11 * Jetons.u)
    width: 1.5 * Jetons.u
    height: width
    onNomChanged: requestPaint()
    onCouleurChanged: requestPaint()
    onPleinChanged: requestPaint()
    onWidthChanged: requestPaint()

    function ligne(ctx, points, fermee) {
        ctx.beginPath()
        ctx.moveTo(points[0][0], points[0][1])
        for (let i = 1; i < points.length; i++) ctx.lineTo(points[i][0], points[i][1])
        if (fermee) ctx.closePath()
        if (fermee && plein) ctx.fill(); else ctx.stroke()
    }
    function carre(ctx, x, y, cote) { ctx.fillRect(x - cote / 2, y - cote / 2, cote, cote) }
    // Un tour presque complet, la flèche au sommet : elle part vers la gauche (retour) ; le saut en avant en est le miroir.
    function tour(ctx) {
        const rad = Math.PI / 180
        ctx.beginPath(); ctx.arc(12, 13, 8, -100 * rad, 200 * rad, false); ctx.stroke()
        ligne(ctx, [[13.8, 1.8], [10.6, 5.1], [13.8, 8.4]], false)
    }

    onPaint: {
        const ctx = getContext("2d")
        ctx.reset()
        const echelle = width / grille
        ctx.scale(echelle, echelle)
        ctx.lineWidth = trait / echelle
        ctx.lineCap = "square"
        ctx.lineJoin = "miter"
        ctx.strokeStyle = couleur
        ctx.fillStyle = couleur
        const rad = Math.PI / 180
        switch (nom) {
        case "arret": ligne(ctx, [[6, 6], [18, 6], [18, 18], [6, 18]], true); break
        case "lecture": ligne(ctx, [[8, 5], [19, 12], [8, 19]], true); break
        case "coche": ligne(ctx, [[5, 12.5], [10, 17.5], [19, 7]], false); break
        case "pause":
            if (plein) { ctx.fillRect(6, 4, 4, 16); ctx.fillRect(14, 4, 4, 16) }
            else { ligne(ctx, [[8, 5], [8, 19]], false); ligne(ctx, [[16, 5], [16, 19]], false) }
            break
        case "precedent": ligne(ctx, [[5, 5], [5, 19]], false); ligne(ctx, [[19, 5], [19, 19], [9, 12]], true); break
        case "suivant": ligne(ctx, [[19, 5], [19, 19]], false); ligne(ctx, [[5, 5], [5, 19], [15, 12]], true); break
        case "arriere": tour(ctx); break
        case "avant": ctx.translate(grille, 0); ctx.scale(-1, 1); tour(ctx); break
        case "son":
            ligne(ctx, [[3, 9], [8, 9], [13, 4], [13, 20], [8, 15], [3, 15]], true)
            ligne(ctx, [[17, 9], [17, 15]], false); ligne(ctx, [[21, 6], [21, 18]], false)
            break
        case "muet":
            ligne(ctx, [[3, 9], [8, 9], [13, 4], [13, 20], [8, 15], [3, 15]], true)
            ligne(ctx, [[17, 9], [22, 15]], false); ligne(ctx, [[22, 9], [17, 15]], false)
            break
        // Une bulle de parole et une voix : la langue du son.
        case "langue":
            ligne(ctx, [[3, 4], [21, 4], [21, 16], [12, 16], [7, 20], [7, 16], [3, 16]], true)
            ligne(ctx, [[8, 9], [8, 11]], false); ligne(ctx, [[12, 8], [12, 12]], false); ligne(ctx, [[16, 9], [16, 11]], false)
            break
        case "sous_titres":
            ctx.strokeRect(3, 5, 18, 14)
            ligne(ctx, [[7, 11], [17, 11]], false); ligne(ctx, [[7, 15], [13, 15]], false)
            break
        // Une bande de pellicule : le générique.
        case "generique":
            ctx.strokeRect(3, 5, 18, 14)
            ligne(ctx, [[8, 5], [8, 19]], false); ligne(ctx, [[16, 5], [16, 19]], false)
            carre(ctx, 5.5, 9.5, 1.6); carre(ctx, 5.5, 14.5, 1.6); carre(ctx, 18.5, 9.5, 1.6); carre(ctx, 18.5, 14.5, 1.6)
            break
        // Deux crochets autour d'un point : un passage délimité.
        case "extrait":
            ligne(ctx, [[8, 4], [4, 4], [4, 20], [8, 20]], false)
            ligne(ctx, [[16, 4], [20, 4], [20, 20], [16, 20]], false)
            carre(ctx, 12, 12, 3.4)
            break
        case "suite":
            for (const y of [6, 12, 18]) { carre(ctx, 4.5, y, 2.6); ligne(ctx, [[9.5, y], [20, y]], false) }
            break
        // Un croissant de lune : le mode soirée.
        case "soiree":
            ctx.beginPath()
            ctx.arc(12, 12, 8, 10 * rad, 260 * rad, false)
            ctx.arc(16, 8, 6.66, 216 * rad, 54 * rad, true)
            ctx.closePath(); ctx.stroke()
            break
        // Le signe de la mise en veille (un cercle ouvert en haut, un trait) : fin des programmes après ce titre.
        case "fin_programmes":
            ctx.beginPath(); ctx.arc(12, 13, 7.5, 300 * rad, 240 * rad, false); ctx.stroke()
            ligne(ctx, [[12, 3.5], [12, 12]], false)
            break
        // Un morceau en haut, trois qui en descendent : dans la lignée de ce morceau.
        case "lignee":
            ctx.fillRect(9, 3, 6, 5)
            ligne(ctx, [[12, 8], [12, 15]], false)
            ligne(ctx, [[5, 12], [19, 12]], false)
            for (const x of [5, 12, 19]) { ligne(ctx, [[x, 12], [x, 15]], false); carre(ctx, x, 18.5, 4) }
            break
        // Chevrons et croix des lignes d'une playlist ou d'une file : changer un titre de place, le retirer.
        case "monter": ligne(ctx, [[5, 15], [12, 8], [19, 15]], false); break
        case "descendre": ligne(ctx, [[5, 9], [12, 16], [19, 9]], false); break
        case "retirer": ligne(ctx, [[6, 6], [18, 18]], false); ligne(ctx, [[18, 6], [6, 18]], false); break
        // Trois curseurs : image et son.
        case "image_son":
            for (const c of [[6, 15], [12, 8], [18, 13]]) { ligne(ctx, [[3, c[0]], [21, c[0]]], false); carre(ctx, c[1], c[0], 4.6) }
            break
        case "plein_ecran":
            ligne(ctx, [[4, 9], [4, 4], [9, 4]], false); ligne(ctx, [[15, 4], [20, 4], [20, 9]], false)
            ligne(ctx, [[20, 15], [20, 20], [15, 20]], false); ligne(ctx, [[9, 20], [4, 20], [4, 15]], false)
            break
        // Les mêmes coins, tournés vers le centre.
        case "quitter_plein_ecran":
            ligne(ctx, [[9, 3], [9, 9], [3, 9]], false); ligne(ctx, [[15, 3], [15, 9], [21, 9]], false)
            ligne(ctx, [[21, 15], [15, 15], [15, 21]], false); ligne(ctx, [[3, 15], [9, 15], [9, 21]], false)
            break
        case "retour": ligne(ctx, [[14, 5], [7, 12], [14, 19]], false); break
        case "avancer": ligne(ctx, [[10, 5], [17, 12], [10, 19]], false); break
        // Le chevron d'une télécommande, avec la place de « CH » dessous (chaîne +) ou dessus (chaîne −).
        case "chaine_plus": ligne(ctx, [[5, 9.5], [12, 2.5], [19, 9.5]], false); break
        case "chaine_moins": ligne(ctx, [[5, 14.5], [12, 21.5], [19, 14.5]], false); break
        }
    }
}
