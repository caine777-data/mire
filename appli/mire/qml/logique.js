.pragma library
// Règles de Mire écrites en JavaScript, sorties de Principal.qml et de NeigeZapping.qml pour être essayées sans
// fenêtre (essais/test_logique_qml.py les charge dans un QJSEngine). Fonctions pures : aucune ne lit un id QML,
// la base ou le lecteur ; ce qu'il leur faut arrive en paramètres, et la fenêtre applique ce qu'elles décident.
// La première ligne (.pragma library) partage une seule copie entre les fichiers QML ; l'essai la retire avant
// d'évaluer le fichier, un moteur JavaScript ordinaire ne la connaissant pas.

// --- Fin d'un titre ---------------------------------------------------------------------------------------------

// Ce que la fenêtre doit faire quand un titre finit. « e » décrit la situation :
//   finDesProgrammes, titresAvantFin   la minuterie de sommeil (voir Principal.qml)
//   enChaine, rangFile, longueurFile   la file en cours de lecture
//   aSuivre, extraits                  nombre de titres dans « À suivre », d'extraits lus
//   dUneTraite                         un moment des vidéos perso, lu jusqu'au bout puis arrêt
//   genre, rayon, regle                ce qui vient de finir et le réglage « Enchaîner »
//   episodeApres()                     l'épisode suivant de la série ("" sans), demandé seulement s'il sert :
//                                      c'est une requête à la base.
// Rend { action, chemin, decompter } ; action vaut :
//   "suivant"         passer au titre suivant de la file          "lire"      lire « chemin » seul
//   "finProgrammes"   arrêter et montrer la mire de fin           "arreter"   arrêter la lecture
//   "aSuivre"         lire le premier titre de « À suivre »       "annoncer"  annoncer l'épisode « chemin »
//   "rangSuivant"     titre suivant de la file, depuis son début voulu (extrait, morceau d'un album en chaîne)
//   "antenne"         revenir à l'antenne de la chaîne suivie
// « decompter » : un des titres demandés avant la fin des programmes vient d'être consommé.
function decisionFinDeTitre(e) {
    const resteDansFile = e.rangFile + 1 < e.longueurFile
    // La fin des programmes passe avant la file et l'enchaînement : on a demandé que tout s'arrête.
    // Un album sur une chaîne va d'abord jusqu'à son dernier morceau.
    if (e.finDesProgrammes && !(e.enChaine && resteDansFile)) {
        // Encore des épisodes demandés : le suivant part tout de suite, quel que soit le réglage « Enchaîner »
        // (on vient de dire combien on en voulait). S'il n'y en a plus, la série est finie : fin des programmes.
        if (e.titresAvantFin > 1) {
            if (resteDansFile) return { action: "suivant", decompter: true }
            const apres = e.episodeApres()
            if (apres !== "") return { action: "lire", chemin: apres, decompter: true }
        }
        return { action: "finProgrammes" }
    }
    // La file « À suivre » passe avant tout : on a demandé ces titres exprès, même pendant une chaîne.
    if (e.aSuivre > 0) return { action: "aSuivre" }
    // Des extraits se lisent l'un après l'autre, puis la lecture s'arrête : le film ne reprend pas derrière.
    if (e.extraits > 0) return { action: resteDansFile ? "rangSuivant" : "arreter" }
    // Sur une chaîne, un album passe morceau après morceau ; après le dernier, ou après un film, retour à l'antenne.
    if (e.enChaine) return { action: resteDansFile ? "rangSuivant" : "antenne" }
    if (e.dUneTraite && !resteDansFile) return { action: "arreter" }
    // La musique s'enchaîne toujours ; pour la vidéo, c'est le réglage « Enchaîner » qui décide.
    // L'épisode d'après compte même quand la file ne le contient pas : un épisode lancé depuis « Reprendre » est seul.
    const episode = () => e.rayon === "Séries" ? e.episodeApres() : ""
    if (e.dUneTraite || e.genre !== "video" || e.regle === "toujours" || (e.regle === "series" && e.rayon === "Séries")) {
        if (!resteDansFile) {
            const apres = episode()
            if (apres !== "") return { action: "lire", chemin: apres }
        }
        return { action: "suivant" }
    }
    if (e.regle === "proposer") {
        const apres = episode()
        if (apres !== "") return { action: "annoncer", chemin: apres }
    }
    return { action: "arreter" }
}

// --- « Dans la lignée de ce morceau » -----------------------------------------------------------------------------

// Combien de titres de la lignée attendent encore dans la file. « raisons » : chemin -> raison, pour ses seuls titres.
function ligneeRestante(aSuivre, raisons) {
    return aSuivre.filter(chemin => raisons[chemin] !== undefined).length
}

// Faut-il demander une fournée de plus : la lignée est en route, n'est pas épuisée, et il ne lui reste plus que
// « seuil » titres à passer. À demander avant de retirer un titre de la file.
function ligneeACompleter(enRoute, epuisee, restante, seuil) {
    return enRoute && !epuisee && restante <= seuil
}

// Range une fournée ([{chemin, raison}]) : nouvelles raisons, titres déjà donnés (rien n'y passe deux fois), file.
// Une fournée vide dit que la lignée est épuisée ; rien d'autre ne change.
function avecFournee(raisons, deja, aSuivre, fournee) {
    if (fournee.length === 0) return { raisons: raisons, deja: deja, aSuivre: aSuivre, epuisee: true }
    const nouvelles = Object.assign({}, raisons)
    for (const morceau of fournee) nouvelles[morceau.chemin] = morceau.raison
    const chemins = fournee.map(morceau => morceau.chemin)
    return { raisons: nouvelles, deja: deja.concat(chemins), aSuivre: aSuivre.concat(chemins), epuisee: false }
}

// La file sans les titres de la lignée : ce qu'on y avait mis à la main reste.
function sansLignee(aSuivre, raisons) {
    return aSuivre.filter(chemin => raisons[chemin] === undefined)
}

// --- Fichiers renommés ou déplacés pendant que Mire est ouverte ---------------------------------------------------

// Une liste de chemins, ou d'extraits ({ chemin, debut, fin }), aux nouveaux chemins ({ ancien: nouveau }).
// null si rien n'y a bougé : l'appelant n'a alors rien à réaffecter, et rien n'est annoncé pour rien.
function listeDeplacee(liste, deplaces) {
    const cheminDe = element => element.chemin !== undefined ? element.chemin : element
    if (!liste.some(element => deplaces[cheminDe(element)] !== undefined)) return null
    return liste.map(element => {
        const nouveau = deplaces[cheminDe(element)]
        if (nouveau === undefined) return element
        return element.chemin !== undefined ? Object.assign({}, element, { chemin: nouveau }) : nouveau
    })
}

// Les raisons d'une lignée, aussi sous les nouveaux chemins ; null si rien n'a bougé. Les anciens restent : la file ne
// suit qu'ensuite, et entre les deux une lignée sans raison pour ses titres serait tenue pour arrêtée.
function raisonsDeplacees(raisons, deplaces) {
    const suivies = Object.keys(raisons).filter(chemin => deplaces[chemin] !== undefined)
    if (suivies.length === 0) return null
    const nouvelles = Object.assign({}, raisons)
    for (const chemin of suivies) nouvelles[deplaces[chemin]] = raisons[chemin]
    return nouvelles
}

// --- Neige au zapping (trois temps : decroche, pleine, accroche ; voir NeigeZapping.qml) ---------------------------

// Un changement de chaîne arrive pendant la phase « phase ». En zappant vite, la neige déjà pleine le reste
// (« tenir » : sa tenue repart), une neige qui monte continue (« rien ») ; au repos ou en accroche, elle remonte.
function neigeAuDepart(phase) {
    if (phase === "pleine") return "tenir"
    if (phase === "decroche") return "rien"
    return "monter"
}

// L'image de la nouvelle chaîne arrive : la neige se retire si elle est pleine et a tenu son minimum.
function neigeAccrocheALArrivee(phase, tenueEnCours) {
    return phase === "pleine" && !tenueEnCours
}
