// Jetons de l'habillage Mire : couleurs, tailles, polices, rayons.
// Un seul endroit pour ces valeurs ; elles viennent de DESIGN.md.
pragma Singleton
import QtQuick

QtObject {
    // Deux distances d'usage : bureau (15 px) et canapé. Toutes les tailles en découlent.
    // En Canapé l'unité suit la hauteur de la fenêtre (24 px en 1080p), entre deux bornes : à taille fixe, une petite
    // fenêtre ne montrait qu'un coin de page et un écran 1440p retrouvait un format de bureau (audit designer 0.65, C14).
    property real hauteurFenetre: 1080       // posée par Principal.qml
    readonly property real partCanape: 45    // l'unité vaut un quarante-cinquième de la hauteur
    readonly property real uCanapeMin: 16
    readonly property real uCanapeMax: 36
    property bool canape: false
    // Réglage « Épisodes pas encore vus : image floutée » ; posé par Principal.qml, lu par les cartes.
    property bool episodesFlous: false
    // « 8:50 PM » plutôt que « 20:50 » : décidé par la langue et la région du poste (choix_langue.py), posé par Principal.qml.
    property bool douzeHeures: false
    readonly property real u: canape ? Math.max(uCanapeMin, Math.min(uCanapeMax, Math.round(hauteurFenetre / partCanape))) : 15

    readonly property color fond: "#0c0c0c"
    readonly property color surface: "#141414"
    readonly property color surface2: "#1f1f1f"
    readonly property color trait: "#2e2e2e"
    // Le contour d'une demande posée sur un voile (Corriger, NomPlaylist, Depot), qui s'y perdrait avec « trait ».
    // Et le filet d'un champ de saisie : un champ vide n'a que lui pour se montrer (3,5:1 sur le fond ; « trait » fait 1,4:1).
    readonly property color traitChamp: "#6a6a6a"
    readonly property color texte: "#d9d9d2"
    readonly property color texte2: "#a2a29b"
    // Blanc de crête : réservé à ce qui joue et au focus.
    readonly property color crete: "#f6f6f0"

    // Le voile posé sur la page sous un panneau : le noir d'antenne à 72 %, le même pour tous.
    readonly property color voile: "#b80c0c0c"
    // Une carte choisie grandit, et son contour l'entoure : la place à lui laisser jusqu'au bord d'une liste qui rogne.
    // « cote » : la largeur de la carte pour un bord de côté, sa hauteur pour le haut ; elle grandit pour moitié de chaque côté.
    readonly property real agrandissementCarte: 1.05
    readonly property real contourCarte: 0.35 * u
    function placeDuContour(cote) { return contourCarte * agrandissementCarte + cote * (agrandissementCarte - 1) / 2 }

    // Une encre par rayon, jamais employée comme décor.
    readonly property var rayons: [
        { cle: "accueil", nom: qsTr("Accueil"), encre: "#bdbdb6", surEncre: "#0c0c0c" },
        { cle: "Films", nom: qsTr("Films"), encre: "#e4cf1c", surEncre: "#0c0c0c" },
        { cle: "Séries", nom: qsTr("Séries"), encre: "#1cc4d2", surEncre: "#0c0c0c" },
        { cle: "Vidéos perso", nom: qsTr("Vidéos perso"), encre: "#33c04d", surEncre: "#0c0c0c" },
        { cle: "Musique", nom: qsTr("Musique"), encre: "#d443bd", surEncre: "#0c0c0c" },
        { cle: "playlists", nom: qsTr("Playlists"), encre: "#e6432e", surEncre: "#0c0c0c" },
        { cle: "recherche", nom: qsTr("Recherche"), encre: "#3a5be0", surEncre: "#ffffff" }
    ]
    // Catégories personnelles (voir categories.py) : [{ nom, encre }], « encre » étant le rang du rayon dont
    // elles reprennent la couleur. Posées par Principal.qml, qui les lit dans la bibliothèque.
    property var personnels: []
    property var ordre: []             // clés de la colonne de gauche, dans l'ordre choisi par l'utilisateur
    // Profil enfant (voir profils.py) : les seuls rayons de fichiers qu'il voit. null : pas de restriction.
    property var rayonsPermis: null
    // Profil enfant : il regarde et choisit la suite, il ne change rien de durable (playlists, étiquettes, radios).
    // Principal.qml ne pose rayonsPermis que pour un profil enfant.
    readonly property bool lectureSeule: rayonsPermis !== null
    readonly property var rayonsDeFichiers: ["Films", "Séries", "Vidéos perso", "Musique"]
    // La colonne de gauche : les sept entrées fixes et les catégories, dans cet ordre. « rayons » reste la mire
    // à sept barres, qui ne change jamais.
    readonly property var rail: {
        const entrees = rayons.concat(personnels.map(c => ({ cle: c.nom, nom: c.nom, encre: rayons[c.encre].encre,
                                                             surEncre: rayons[c.encre].surEncre, perso: true, rangEncre: c.encre })))
        const rang = cle => { const r = ordre.indexOf(cle); return r < 0 ? ordre.length : r }
        // Accueil, Playlists et Recherche restent : ils ne montrent que les titres des rayons permis.
        const permis = e => rayonsPermis === null || !(e.perso || rayonsDeFichiers.includes(e.cle)) || rayonsPermis.includes(e.cle)
        return entrees.filter(permis).sort((a, b) => rang(a.cle) - rang(b.cle))
    }
    // Le nom d'un rayon tel qu'on l'affiche. Sa clé, elle, est rangée en base : elle ne se traduit pas et ne s'affiche pas.
    // Cherché hors de « rail », qui cache à un profil enfant les rayons interdits.
    function nomDuRayon(cle) { const r = rayons.find(r => r.cle === cle); return r ? r.nom : String(cle || "") }
    function rayon(cle) { return rail.find(r => r.cle === cle) || rayons[0] }
    // Films et les catégories personnelles reçoivent des fiches de film (jaquette, résumé, page du titre).
    function aFiches(cle) { return cle === "Films" || rayon(cle).perso === true }

    property FontLoader chargeurTitre: FontLoader { source: "../polices/Unbounded.ttf" }
    property FontLoader chargeurTexte: FontLoader { source: "../polices/SchibstedGrotesk.ttf" }
    readonly property string policeTitre: chargeurTitre.name
    readonly property string policeTexte: chargeurTexte.name

    // Vrai pendant qu'une carte est glissée : fait apparaître le volet des playlists.
    property bool glisse: false

    // Un chemin écrit comme le système l'écrit : des barres obliques inversées sous Windows, partout dans l'appli.
    // « Saison 1 · Épisode 2 » : le chiffre ne se détache jamais de son mot au passage à la ligne. À l'affichage
    // seulement : en base, une espace insécable ferait échouer la recherche. Les deux mots se lisent dans la phrase traduite ;
    // une langue qui colle le chiffre à son mot n'en donne aucun, et rien n'est à retenir.
    readonly property var motsAvantUnNumero: qsTr("Saison %1 · Épisode %2").match(/[^\s·,%]+(?= %\d)/g) || []
    function sansOrphelin(titre) { return titre.replace(/([^\s·,]+) (?=\d)/g, (tout, mot) => motsAvantUnNumero.includes(mot) ? mot + "\u00a0" : tout) }
    // Le nom d'un épisode sans titre. La vue « lisibles » (series.modele_du_titre_par_defaut) l'écrit avec cette même phrase.
    function nomEpisode(saison, episode) { return phrase(qsTr("Saison %1 · Épisode %2"), saison, episode) }
    // « 0,75 » : un nombre à virgule dans un texte. sagas.poids prend le même signe.
    function decimal(nombre) { return String(nombre).replace(".", qsTr(",", "séparateur décimal")) }
    // Sur Mac, le « Ctrl » d'un raccourci de Qt est la touche ⌘ : la fiche et la visite la nomment ainsi.
    function toucheNative(touche) { return Qt.platform.os === "osx" ? touche.replace(/Ctrl|Strg/, "⌘") : touche }
    function cheminNatif(chemin) { return Qt.platform.os === "windows" ? String(chemin || "").replace(/\//g, "\\") : String(chemin || "") }
    // Remplit les trous d'une phrase : phrase(qsTr("Chaîne %1 · %2"), numero, nom). La phrase reste entière dans qsTr, car
    // l'ordre des mots change d'une langue à l'autre. D'un seul passage, et non par .arg().arg() : un titre peut contenir
    // « %2 », que le second arg remplacerait. Une valeur absente ne s'écrit pas « undefined ».
    function phrase(texte, ...valeurs) { return texte.replace(/%([1-9])/g, (_, rang) => String(valeurs[rang - 1] ?? "")) }
    // --- Grammaire du temps (audit designer 0.61, I2), la même que chaines.duree_dite et chaines.heure_dite :
    // une durée se dit « 1 h 57 » ou « 52 min » ; une position de lecture se lit en minutage « 0:42:10 » ;
    // une heure se dit « 20 h 50 » (« 20 h » pile). Les cadrans (horloge d'antenne, graduations de la grille)
    // gardent « 21:07 » : ce sont des affichages d'horloge, pas des phrases. ---
    function deux(n) { return String(Math.floor(n)).padStart(2, "0") }
    // Durée d'un titre, d'un reste, d'un écart. Arrondie à la minute avant de choisir l'unité : 3 590 s font « 1 h 00 », pas « 60 min ».
    function dureeDite(secondes) {
        const s = Math.max(0, Math.round(secondes)), min = Math.round(s / 60)
        if (s < 60) return phrase(qsTr("%1 s", "durée"), s)
        if (min < 60) return phrase(qsTr("%1 min", "durée"), min)
        return phrase(qsTr("%1 h %2", "durée"), Math.floor(min / 60), deux(min % 60))
    }
    function resteDit(secondes) { return phrase(qsTr("reste %1", "durée"), dureeDite(secondes)) }
    // « heure » : déjà dite (voir heureDite).
    function finDite(heure) { return phrase(qsTr("fin à %1", "heure"), heure) }
    // Position dans un titre. Les heures paraissent dès que le titre (reference, en secondes) dure une heure :
    // « 0:42:10 » dans un film, « 3:12 » dans un morceau.
    function minutage(secondes, reference) {
        const s = Math.max(0, Math.round(secondes)), h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60)
        return h > 0 || (reference || 0) >= 3600 ? h + ":" + deux(m) + ":" + deux(s % 60) : m + ":" + deux(s % 60)
    }
    // Heure en minutes depuis minuit (celles des chaînes) : « 20 h 50 », « 21 h ».
    function heureDite(minutes) {
        const h = Math.floor(minutes / 60) % 24, m = Math.floor(minutes % 60)
        // Comme temps.heure_dite : l'espace est insécable, « PM » ne passe pas seul à la ligne.
        if (douzeHeures) return surDouze(h) + (m ? ":" + deux(m) : "") + "\u00a0" + (h < 12 ? "AM" : "PM")
        return phrase(m ? qsTr("%1 h %2", "heure") : qsTr("%1 h", "heure"), h, deux(m))
    }
    function heureDiteDe(date) { return heureDite(date.getHours() * 60 + date.getMinutes()) }
    // Minuit et midi s'écrivent 12.
    function surDouze(h) { return (h + 11) % 12 + 1 }
    // Cadran : « 21:07 », ou « 9:07 » sur douze heures : une horloge ne dit pas « PM », on sait si c'est le soir.
    function heureCourte(minutes) {
        const h = Math.floor(minutes / 60 % 24)
        return (douzeHeures ? surDouze(h) : deux(h)) + ":" + deux(minutes % 60)
    }
}
