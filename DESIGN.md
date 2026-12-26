---
name: Mire
description: Un lecteur de médias habillé comme une antenne de télévision, où la couleur sert de signalétique des rayons.
colors:
  crete: "#f6f6f0"
  sur-crete: "#0c0c0c"
  gris: "#bdbdb6"
  jaune: "#e4cf1c"
  cyan: "#1cc4d2"
  vert: "#33c04d"
  magenta: "#d443bd"
  rouge: "#e6432e"
  bleu: "#3a5be0"
  sur-rayon: "#0c0c0c"
  sur-rayon-bleu: "#ffffff"
  fond: "#0c0c0c"
  surface: "#141414"
  surface-2: "#1f1f1f"
  trait: "#2e2e2e"
  texte: "#d9d9d2"
  texte-2: "#a2a29b"
typography:
  display:
    fontFamily: "Unbounded, sans-serif"
    fontSize: "2.2rem"
    fontWeight: 700
    letterSpacing: "-0.03em"
  headline:
    fontFamily: "Unbounded, sans-serif"
    fontSize: "1.05rem"
    fontWeight: 600
  title:
    fontFamily: "Unbounded, sans-serif"
    fontSize: "1.45rem"
    fontWeight: 800
    letterSpacing: "-0.02em"
  body:
    fontFamily: "Schibsted Grotesk, Segoe UI, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Schibsted Grotesk, Segoe UI, sans-serif"
    fontSize: "0.8rem"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  none: "0"
spacing:
  xs: "0.3rem"
  sm: "0.6rem"
  md: "1rem"
  lg: "1.4rem"
  xl: "2.2rem"
components:
  rail-item:
    textColor: "{colors.texte-2}"
    rounded: "{rounded.none}"
    padding: "0.7rem 0.8rem"
    height: "2.9rem"
  rail-item-hover:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.texte}"
  rail-item-actif:
    backgroundColor: "{colors.jaune}"
    textColor: "{colors.sur-rayon}"
  bouton:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.texte}"
    rounded: "{rounded.none}"
    padding: "0.7rem 1.2rem"
    height: "2.9rem"
  bouton-hover:
    backgroundColor: "{colors.surface-2}"
  bouton-principal:
    backgroundColor: "{colors.jaune}"
    textColor: "{colors.sur-rayon}"
    rounded: "{rounded.none}"
    padding: "0.7rem 1.2rem"
    height: "2.9rem"
  puce:
    textColor: "{colors.texte-2}"
    rounded: "{rounded.none}"
    padding: "0.35rem 0.9rem"
    height: "2.3rem"
  puce-active:
    backgroundColor: "{colors.texte}"
    textColor: "{colors.fond}"
  champ:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.texte}"
    rounded: "{rounded.none}"
    padding: "0 0.9rem"
    height: "2.9rem"
  tuile:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.texte}"
    rounded: "{rounded.none}"
    padding: "1rem 1.1rem"
    height: "4.6rem"
  tuile-hover:
    backgroundColor: "{colors.surface-2}"
  barre-lecture:
    backgroundColor: "{colors.crete}"
    textColor: "{colors.sur-crete}"
    rounded: "{rounded.none}"
    padding: "0.55rem 1.2rem"
  touche:
    rounded: "{rounded.none}"
    size: "2.9rem"
  touche-grosse:
    backgroundColor: "{colors.sur-crete}"
    textColor: "{colors.crete}"
    size: "2.9rem"
---

# Design System: Mire

Système relevé sur la maquette `maquette/index.html` (HTML statique, contenus inventés). Il sert de référence pour le portage en Qt Quick (QML). Toutes les longueurs sont en `rem` : la base vaut 15 px en affichage bureau et 24 px en affichage canapé. Dans le frontmatter, `rail-item-actif` et `bouton-principal` portent le jaune à titre d'exemple : leur fond réel est l'encre du rayon courant.

## Overview

**Creative North Star: "La mire d'antenne"**

Mire habille un lecteur de fichiers personnels comme une chaîne de télévision habille son antenne. Le fond est un noir d'antenne, presque sans teinte. Sept barres de mire, toujours dans le même ordre, donnent une couleur à chaque rayon : gris pour l'accueil, jaune pour les films, cyan pour les séries, vert pour les vidéos personnelles, magenta pour la musique, rouge pour les playlists, bleu pour la recherche. On sait où l'on est par la couleur, et le libellé le confirme toujours.

Le blanc de crête est réservé au présent. La barre de lecture en cours, posée en bas de tous les écrans, est la seule surface blanche de l'interface. Le même blanc porte le focus, les jauges d'avancement et l'état choisi d'un réglage. Les titres et les liens l'emploient en texte, jamais en aplat.

La forme est sèche : angles vifs partout, filets d'un pixel, aucune ombre portée. La mire elle-même revient comme motif de marque sous le nom, comme bandeau de rayon en haut de la zone principale, comme écran d'attente quand le NAS dort et comme illustration d'un rayon vide.

**Key Characteristics:**
- Sept encres de mire, une par rayon, dans un ordre fixe.
- Blanc de crête en aplat pour ce qui joue, et pour rien d'autre.
- Angles vifs, filets d'un pixel, aucune ombre portée.
- Unbounded pour les titres et la marque, Schibsted Grotesk pour tout le reste.
- Une seule structure pour le bureau (base 15 px) et le canapé (base 24 px, marges sûres de 5 %).
- Un seul thème, sombre : Mire est une antenne, le noir lui va. Le thème clair a été abandonné le 2026-12-14.

## Colors

Un noir d'antenne, six encres saturées plus un gris, et un blanc de crête qui ne sert qu'au présent.

### Primary
- **Blanc de crête** (`crete`) : fond de la barre de lecture en cours, anneau de focus, jauge d'avancement des vignettes, fil de lecture du lecteur, texte des titres, des liens et de l'onglet actif.
- **Noir sur crête** (`sur-crete`) : texte et commandes posés sur le blanc de crête ; fond du gros bouton lecture dans la barre.

### Secondary
Les encres de mire. Chacune appartient à un rayon et le suit partout : pastille carrée du rail, barre du bandeau, fond de l'entrée active du rail, fond du bouton principal dans ce rayon, liseré bas des vignettes issues de ce rayon.
- **Gris de mire** (`gris`) : accueil.
- **Jaune de mire** (`jaune`) : films.
- **Cyan de mire** (`cyan`) : séries.
- **Vert de mire** (`vert`) : vidéos personnelles.
- **Magenta de mire** (`magenta`) : musique.
- **Rouge de mire** (`rouge`) : playlists, dont la pastille des tuiles de playlist.
- **Bleu de mire** (`bleu`) : recherche, dont le surlignage des mots trouvés.
- **Texte sur encre** (`sur-rayon`, `sur-rayon-bleu`) : noir d'antenne sur toutes les encres, blanc sur le bleu seulement.

### Neutral
- **Noir d'antenne** (`fond`) : fond de l'application.
- **Surface** (`surface`) : rail, champs, boutons, tuiles.
- **Surface haute** (`surface-2`) : survol, élément sélectionné d'une liste, mots modifiables d'une règle de playlist.
- **Filet** (`trait`) : tous les traits d'un pixel, séparateurs et contours.
- **Texte** (`texte`) et **texte secondaire** (`texte-2`) : corps et informations d'appoint.

### Named Rules
**La règle du blanc de crête.** En aplat, le blanc de crête désigne ce qui joue ou ce qui a la main : barre de lecture, focus, jauge, état choisi. Aucune autre surface n'est blanche.

**La règle des encres.** Une encre égale un rayon, toujours le même, dans l'ordre gris, jaune, cyan, vert, magenta, rouge, bleu. Une encre ne sert ni de décor ni d'état (le rouge ne veut pas dire erreur).

**La règle du rayon courant.** L'habillage prend la couleur du rayon affiché : entrée active du rail et bouton principal passent à cette encre, la barre correspondante du bandeau s'élargit.

## Typography

**Display Font:** Unbounded (variable 200 à 900, auto-hébergée, repli sans-serif)
**Body Font:** Schibsted Grotesk (variable 400 à 900, auto-hébergée, repli Segoe UI)

**Character:** Unbounded, large et géométrique, donne aux titres le ton d'un indicatif de chaîne. Schibsted Grotesk reste sobre et lisible pour tout ce qui se lit à trois mètres.

### Hierarchy
- **Display** (700, 2.2rem, approche -0.03em, blanc de crête) : titre d'écran, un par vue (« Reprendre », nom du rayon, titre de la fiche).
- **Headline** (600, 1.05rem, blanc de crête) : titre de section, toujours surmonté d'un filet d'un pixel avec 1.1rem d'écart.
- **Title** (800, 1.45rem, approche -0.02em) : la marque en tête du rail, seul autre emploi d'Unbounded.
- **Body** (400, 1rem, interligne 1.5) : texte courant. Graisse 550 sur les boutons, 700 sur l'entrée active du rail et sur le titre posé dans une jaquette (1.05rem, interligne 1.15). Longueur de ligne limitée à 44rem dans les fiches.
- **Label** (400, 0.8rem à 0.92rem) : légendes, durées, métadonnées, puces. Chiffres tabulaires pour les durées et les instants. 0.8rem est le plancher : il donne 19 px en affichage canapé.

### Named Rules
**La règle des deux voix.** Unbounded ne sert qu'aux titres d'écran, aux titres de section et à la marque. Boutons, libellés, légendes et données sont en Schibsted Grotesk.

**La règle du libellé.** Une couleur ne nomme jamais seule un rayon : le libellé du rail reste affiché dans les deux affichages, canapé compris.

## Layout

Grille d'application à deux colonnes et deux rangées : rail à gauche (13rem au bureau, 12.5rem en canapé), zone principale défilante à droite, barre de lecture en cours sur toute la largeur en bas. La fenêtre ne défile pas, seule la zone principale défile.

La zone principale s'ouvre sur le bandeau de mire, collé aux bords (hauteur 0.55rem), puis sur l'en-tête (champ de recherche, bascule bureau ou canapé, thème). Marges intérieures : 1.4rem en haut, 2.2rem sur les côtés, 3rem en bas.

Les contenus se rangent de trois façons : rangée horizontale défilante (colonnes de 10rem, 21rem pour « Reprendre », écart 1rem), grille de rayon (colonnes d'au moins 10rem, écart 1.4rem par 1rem), tuiles (au moins 15rem). L'écart entre vignettes est ce qui permet l'agrandissement de 5 % au focus sans recouvrement. Vues à deux colonnes : fiche (jaquette 15rem et texte), playlists (liste 17rem et contenu).

Rythme d'espacement : 0.3rem, 0.6rem, 1rem, 1.4rem, 2.2rem. Hauteur minimale d'une cible : 2.9rem (43 px au bureau, 70 px en canapé) ; 2.3rem pour les puces.

### Named Rules
**La règle des deux distances.** L'affichage canapé n'est pas une autre mise en page : même structure, base portée de 15 à 24 px, et marges sûres de 5 % de la hauteur et de la largeur autour de la zone principale et en haut et bas du rail. En QML, une seule unité d'échelle doit piloter toutes les dimensions.

## Elevation & Depth

Système plat. Aucune ombre portée : la profondeur vient de trois tons (fond, surface, surface haute) et des filets d'un pixel. Une vignette qui prend le focus grandit de 5 % (0.15 s, ease-out) au lieu de se soulever.

Deux exceptions, limitées à du texte ou des commandes posés sur une image : le titre dans une jaquette et les sous-titres gardent une ombre de texte pour rester lisibles ; dans le lecteur plein écran, les commandes reposent sur des dégradés noirs en haut et en bas, et les volets de réglages sur un voile sombre (`rgba(8, 9, 12, .78)`) flouté.

Mouvement : la barre du rayon s'élargit au changement de rayon (0.3 s, `cubic-bezier(.2, .8, .2, 1)`) ; une vue entre par un fondu avec 0.4rem de montée (0.2 s) ; l'habillage du lecteur s'efface après trois secondes sans geste (0.25 s). Tout mouvement est supprimé quand le système demande des animations réduites.

### Named Rules
**La règle zéro ombre.** Aucune ombre portée sur aucune surface. L'état se dit par la couleur, le filet ou l'échelle.

## Shapes

Angles vifs partout : le rayon de courbure est nul sur toutes les surfaces, les boutons, les champs, les puces, les vignettes, et même sur l'anneau de focus et les touches de lecture, qui sont carrées. Les pastilles du rail sont des carrés de 0.8rem. Les signets du lecteur sont des carrés de 0.55rem.

Traits : filets d'un pixel couleur `trait` pour les contours et les séparations. Deux traits épais portent du sens : le liseré bas des vignettes (0.3rem, encre du rayon d'origine) et l'avancement de la lecture en haut de la barre blanche (0.2rem).

Formats d'image : 2/3 pour les films et séries, 16/9 pour les vidéos personnelles et les reprises, carré pour la musique.

### Named Rules
**La règle de l'anneau.** Le seul rond de l'interface est l'anneau « vous êtes ici » sur le fil de lecture du lecteur : 1.3rem, cœur noir, bord blanc de crête de 0.25rem.

## Components

### Barres de mire (signature)
Sept aplats jointifs de même largeur, sans écart, dans l'ordre des rayons. Quatre emplois : filet de marque sous le nom (0.45rem de haut), bandeau de rayon en tête de zone principale (0.55rem, la barre du rayon courant prend cinq parts sur onze), écran d'attente en bas du rail quand le NAS dort (2.2rem, encadré d'un filet, avec une phrase d'explication), rayon vide (7rem de haut, suivi d'une phrase et du bouton principal).

### Navigation (rail)
- **Style :** fond `surface`, filet à droite. Chaque entrée : pastille carrée à l'encre du rayon, libellé, hauteur 2.9rem, écart 0.8rem.
- **Repos / survol :** texte secondaire, puis fond `surface-2` et texte plein.
- **Active :** fond à l'encre du rayon, texte `sur-rayon` en graisse 700, pastille dans la couleur du texte.
- **Canapé :** même rail, libellés conservés.

### Buttons
- **Shape :** rectangle à angles vifs, filet d'un pixel, hauteur 2.9rem, marge intérieure 0.7rem par 1.2rem, icône au trait à gauche (1.35rem, trait 1.7).
- **Primary :** fond à l'encre du rayon courant, texte `sur-rayon`, sans contour. Un seul par groupe d'actions.
- **Secondary :** fond `surface`, survol `surface-2`.
- **Lien :** texte blanc de crête souligné, pour les actions d'appoint (« Retirer des titres », « Modifier »).
- **Focus :** contour blanc de crête de 0.2rem, décalé de 0.15rem, sur tous les éléments.

### Chips
- **Style :** contour d'un pixel, texte secondaire, 0.88rem, hauteur 2.3rem. Servent de filtres de rayon, d'étiquettes et de signets.
- **Selected :** fond couleur du texte, texte couleur du fond.

### Cards / Containers
- **Vignette :** jaquette sans contour ni ombre, liseré bas de 0.3rem à l'encre du rayon d'origine, légende dessous (0.9rem, seconde ligne 0.8rem en texte secondaire). Agrandissement de 5 % au survol et au focus.
- **Jauge d'avancement :** bande de 0.28rem en bas de la jaquette, fond noir à 55 %, remplissage blanc de crête.
- **Tuile de playlist :** fond `surface`, filet, pastille rouge de 2.6rem avec icône noire, nom et métadonnée.
- **Ligne de liste :** hauteur 3.1rem, filet en bas, durée alignée à droite en chiffres tabulaires.

### Inputs / Fields
- **Style :** fond `surface`, filet d'un pixel, hauteur 2.9rem, icône loupe à gauche, largeur limitée à 34rem.
- **Résultat trouvé :** le mot recherché est surligné en bleu de mire, texte blanc.

### Onglets et sélecteurs
- **Onglets :** texte secondaire, l'actif en blanc de crête avec un trait bas de 0.16rem.
- **Sélecteur à segments :** groupe encadré, segment actif sur `surface-2` ; dans le lecteur, segment actif blanc sur noir.

### Barre de lecture en cours (signature)
Bande blanche de crête sur toute la largeur, en bas de tous les écrans, sans filet. Trois zones : titre et vignette à gauche, commandes au centre, réglages à droite. Texte noir d'antenne, seconde ligne à 72 % d'opacité. Gros bouton lecture noir à icône blanche. L'avancement est un trait noir de 0.2rem collé au bord haut.

### Lecteur plein écran
Toujours sombre. Fil de lecture de 0.4rem, partie lue en blanc de crête, anneau « vous êtes ici » au point de lecture, signets en carrés au-dessus du fil, repères de chapitre en traits verticaux. Volets de réglages à droite sur voile sombre. L'habillage disparaît au repos.

## Do's and Don'ts

### Do:
- **Do** garder les sept barres dans l'ordre gris, jaune, cyan, vert, magenta, rouge, bleu, sans écart entre elles.
- **Do** teindre l'entrée active du rail et le bouton principal avec l'encre du rayon affiché, texte noir d'antenne, blanc sur le bleu.
- **Do** réserver l'aplat blanc de crête à la barre de lecture en cours, au focus, aux jauges et à l'état choisi.
- **Do** donner à chaque vignette le liseré de son rayon d'origine, y compris dans les rangées mixtes de l'accueil.
- **Do** exprimer toutes les dimensions dans une seule unité d'échelle : 15 px au bureau, 24 px en canapé, avec 5 % de marge sûre en canapé.
- **Do** montrer la mire quand il n'y a rien à diffuser : rayon vide, NAS en veille.
- **Do** garder un focus visible partout (contour de 0.2rem) et supprimer les mouvements quand le système le demande.

### Don't:
- **Don't** arrondir un angle : le seul rond est l'anneau du fil de lecture.
- **Don't** poser une ombre portée sur une surface.
- **Don't** employer une encre comme décor ou comme état : le rouge désigne les playlists, pas une erreur.
- **Don't** laisser une couleur nommer seule un rayon : le libellé reste affiché.
- **Don't** employer Unbounded ailleurs que dans les titres d'écran, les titres de section et la marque.
- **Don't** descendre sous 0.8rem pour un texte.


## Révisions après relecture (2026-12-12)

La maquette fait foi ; ces règles précisent ou remplacent ce qui précède.

- Sol et surfaces neutres (canaux égaux) : `#0c0c0c`, `#141414`, `#1f1f1f`, filet `#2e2e2e`.
- Le blanc de crête plein ne sert qu'à la barre de lecture, à lecture/pause, à la position et au focus. Titres et liens prennent la couleur du texte. Une puce de filtre active prend l'encre du rayon ; une option active d'un volet se marque par un filet.
- L'anneau « vous êtes ici » figure aussi sur la barre de lecture du bas, avec une piste visible et un code temporel à chiffres fixes.
- Rayon vide : mire d'attente occupant le rayon (barres, échelle de gris, cartouche portant le message), barre du rayon dominante, sans filtres ni tri.
- L'encre de rayon se pose là où les contenus sont mêlés (Reprendre, playlists, recherche), pas dans la grille d'un rayon. Les signets ne portent pas d'encre.
- Jauge de reprise toujours claire.
- Canapé : la zone sûre de 5 % couvre aussi le rail et la barre du bas.
- Canapé, dans un rayon : l'en-tête (titre, boutons, onglets, filtres) s'efface dès la deuxième rangée ; le champ de recherche garde sa place et sa taille, et la barre d'outils dit le rayon, le nombre et la lettre. La rangée choisie se cale en haut.
- « Qui regarde ? » : cases de 14 rem au plus, serrées pour tenir à six ; dessous, l'heure et le film du soir, l'heure seule dès qu'un profil enfant existe.
- Pictogrammes à bouts carrés et jointures en onglet. Titre d'écran à 2,6 rem, interligne 1,12.

## Ajouts du 2026-12-12

- Lecteur : mêmes neutres que l'appli, volet opaque `#0c0c0c` au filet, sans flou d'arrière-plan. Le bouton d'un volet ouvert garde un filet blanc.
- Barre du bas : piste placée dans la barre (partie lue sombre sur blanc), anneau, code temporel et heure de fin.
- Heure de fin : « fin à HH:MM », calculée en direct, dans la barre du bas et le lecteur.
- Ouverture en mire : sept barres plein écran et nom en très grand (Unbounded 800), 0,75 s, puis repli des barres vers le bandeau en 0,5 s. Supprimée si le système demande moins d'animations.
- Écran de veille (canapé, hors lecture vidéo) : mire à 45 % d'opacité, cartouche avec nom, horloge et titre en pause, qui change de place toutes les 20 s.
- Canapé : aucun texte secondaire sous 1 rem ; trois vignettes « Reprendre » entières dans la zone sûre.

## Ajouts du 2026-12-13 (prototype 0.32.0)

- Ouverture : trois réglages (« Complète », « Logo fixe », « Aucune »), dans Réglages, Lecture, « Au lancement ». Le système garde le dernier mot : s'il demande moins d'animations, la complète devient le logo fixe.
- Chaînes : grille d'antenne (une ligne par chaîne, heure courante en cartouche clair, programme en cours cerné), panneau de détail au-dessus avec « Prendre en cours de route » (bouton à l'encre de la chaîne) et « Depuis le début ». Une chaîne en relâche ou hors de ses heures d'antenne garde sa ligne, avec une phrase à la place des programmes (« Fin des programmes, reprise à 8 h »).
- Bandeau de chaîne (lecteur vidéo) : cartouche opaque en bas à gauche, filet d'encre à gauche, numéro et nom, titre en clair, « Ensuite ». Chaîne Musique : pas de bandeau, la barre claire du bas porte « Chaîne 6 · Musique » et deux boutons « Chaîne − » et « Chaîne + ».
- Cartes carrées pour tout ce qui n'est pas une vidéo : morceaux (pochette), radios, stations maison.
- Une vidéo sans affiche s'écrit en lettres (`SansAffiche.qml`) : filet à l'encre du rayon, année ou « S2 É4 », titre entier en Unbounded ; la légende ne garde que la précision.
- Message de l'appli : cartouche opaque au filet clair, en haut, centré sur l'image pendant une vidéo et sur la page (à droite du rail) dans la bibliothèque. Il s'efface seul après neuf secondes. Un seul message à la fois.
- Panneaux de choix : un seul composant pour corriger une fiche, film ou série (titre, champ, « Chercher », sorties au-dessus de la liste, propositions).
