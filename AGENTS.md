# MEDIATHEQUE (nom provisoire) : fiche de reprise

Lecteur vidéo et audio personnel, Windows et Mac, façon PowerDVD / home cinéma,
avec médiathèque, playlists, lecture depuis disque local et NAS (chemins réseau).
Claude architecte. État au 2026-12-12 : étude technique faite, rien de l'appli n'est codé.

## Décision technique (mesurée, voir banc_qml)

**PySide6 + Qt Quick (QML) + libmpv**, deux affichages dans la même appli :
bureau (souris) et canapé (gros caractères, flèches, télécommande).

- Tauri écarté : son greffon mpv est « non testé » sur Mac.
- Flutter non mesuré : compiler pour Windows exige Visual Studio (outils C++), absent du poste.
- Mesures QML sur le poste (écran 120 Hz, RTX 5070 Ti) :
  - grille de 500 jaquettes en défilement rapide : 120 i/s en médiane, 3 à 6 saccades par passe de 8 s ;
  - vidéo 4K 60 i/s dans la scène, bandeau et barre animés par-dessus : 119,9 i/s,
    2 à 4 saccades en 15 s, rendu vidéo 1,2 à 1,5 ms par image, décodage nvdec, 0 à 1 image perdue.

## Pièges relevés (à respecter dans l'appli)

1. Imposer OpenGL à Qt Quick avant de créer la fenêtre (`QQuickWindow.setGraphicsApi`) : mpv ne dessine dans la scène que par OpenGL.
2. `render(block_for_target_time=False)` : sinon mpv fait attendre chaque image jusqu'à 14 ms et gèle l'interface.
3. N'ouvrir un fichier qu'une fois le contexte de rendu mpv créé, sinon mpv abandonne la piste vidéo (image noire, son seul).
4. Ne jamais appeler depuis Python une fonction Qt qui attend le fil de rendu (`grabWindow`) : blocage mutuel avec le verrou de Python. Utiliser `grabToImage` côté QML.
5. À la fermeture, libérer le contexte de rendu mpv dans le fil de rendu avant d'arrêter mpv, sinon plantage. Non fait dans le banc (sortie par `os._exit`).
6. libmpv-2.dll vient des builds shinchiro (GitHub, mpv-winbuild-cmake), non signée ; la recherche des fonctions OpenGL du banc passe par WGL, donc Windows seulement.

## Points ouverts

- Mac jamais testé (OpenGL y est déprécié mais présent ; à valider tôt, par GitHub Actions ou un vrai Mac).
- Un gel d'environ 0,4 s revient une fois par passe dans le banc de la grille, même fenêtre immobile ; absent du banc vidéo. Cause non trouvée (RustDesk et Claude tournaient).
- Sens vertical de l'image à vérifier sur une vraie vidéo (la mire d'essai ne permet pas de trancher).
- Mesures faites avec Python 3.14 et PySide6 6.12.1.

## Fonctions retenues par Cédric (tout garder)

Socle : médiathèque avec jaquettes et métadonnées, lecture, reprise.
1. Vidéos personnelles bien traitées (vignettes auto, date de tournage, étiquettes libres).
2. Sous-titres générés en local (Whisper) et traduction.
3. Recherche dans ce qui est dit.
4. Dialogues audibles (volume égalisé, mode nuit).
5. Playlists mixtes vidéo + son, glisser-déposer, file d'attente.
6. Playlists par règles écrites en clair.
7. Extraits (signets, export sans réencodage).
8. Bibliothèque partagée posée sur le NAS, sans serveur.
9. Mode déplacement (playlist épinglée hors ligne).
10. Tolérance à la veille du NAS (index SQLite local).
11. Égaliseur pour la musique.
12. Réglages d'image : grain cinéma, couleurs rehaussées, étirer ou rogner le 4/3.

Première version proposée : socle + points 1, 5, 8, 10. Playlists au format M3U8.

## Fichiers

- `banc_qml/banc.py`, `Banc.qml` : banc de la grille (résultats dans `resultats.json`).
- `banc_qml/banc_video.py`, `BancVideo.qml` : banc vidéo (résultats dans `resultats_video.json`, preuve `capture_video.png`).
- `banc_qml/libmpv/`, `jaquettes/`, `essai_4k60.mp4`, `.venv/` : matériel d'essai, à ne pas versionner.

## Maquette (2026-12-12, en attente de validation par Cédric)

`maquette/index.html` : un seul fichier, cliquable, données factices. Aperçu : configuration
`mediatheque-maquette` (port 8150) dans `ClaudeCode\.claude\launch.json`.

Direction proposée :
- Interface neutre et sombre, les jaquettes apportent la couleur ; un seul accent cuivre (progression, élément choisi, action principale). Thème clair disponible.
- Rail de 5 entrées (Accueil, Bibliothèque, Playlists, Recherche, Réglages) ; « Reprendre » en premier à l'accueil.
- Vidéos perso au même rang que Films, Séries, Musique. Mini-lecteur audio présent sur tous les écrans.
- Lecteur : habillage qui s'efface après 3 s, chapitres et signets sur la barre, volet « Image et son » (dialogues, image, format 4/3, sous-titres, égaliseur), file d'attente, pas d'enchaînement automatique par défaut.
- Playlist par règles écrite comme une phrase ; réordonnancement par glisser-déposer.
- Canapé : même structure, base 24 px, marges de 5 %, focus cuivre agrandi de 5 %, navigation aux flèches.
- Règles suivies : Microsoft « Designing for Xbox and TV » (tailles), Android TV et Fire TV (zone sûre, focus).

Retour de Cédric : ergonomie correcte, mais style jugé « design IA ». Refonte visuelle en cours avec la skill `impeccable`
(fiche produit dans `PRODUCT.md` : diffusion publique, aucun usage dominant, nom à trouver).
`maquette/directions.html` compare trois directions sur le même accueil : Mire (habillage d'antenne, tirée au sort par la skill,
recommandée), Lignes (plan de réseau), Tranches (étagère de vidéo-club). Polices libres dans `maquette/assets/fonts`.
Noms proposés : Mire, Séance, Entracte.

**Décision de Cédric (2026-12-12) : direction Mire**, avec l'anneau « vous êtes ici » repris de Lignes pour la position de
lecture ; Tranches gardée pour plus tard comme simple mode d'affichage de la bibliothèque. Le nom « Mire » va avec (accord de
principe, à confirmer).

`maquette/index.html` est passée en Mire : noir d'antenne, six encres de mire (gris accueil, jaune films, cyan séries,
vert vidéos perso, magenta musique, rouge playlists, bleu recherche), blanc de crête réservé à la lecture en cours et au focus,
angles vifs, filets, Unbounded (titres) et Schibsted Grotesk (texte). Le rail liste les rayons ; un bandeau de sept barres
élargit celle du rayon courant ; la mire sert d'écran de rayon vide et d'état du NAS.
Contrat de direction : `.impeccable/surfaces/maquette-index-html.md`. `DESIGN.md` et `.impeccable/design.json` décrivent le système (lire la section « Révisions après relecture »).
Le relecteur de la skill a demandé huit corrections, toutes appliquées et recapturées (`.impeccable/review/`) ; pas de
seconde relecture. Restent ouverts : l'accueil gris (le premier écran est le moins coloré), une horloge ou un moment
« ident » à grande échelle, les vraies jaquettes. Une vue s'ouvre par l'adresse : `?rayon=Films`, `?vue=playlists`,
`?lecteur=reglages`, `?mode=canape`, `?theme=clair`.
Détecteur : un seul signalement, le halo de la fausse image vidéo du lecteur (contenu factice, laissé tel quel).

## À reprendre sur la maquette (noté le 2026-12-12, avant redémarrage du PC)

- Décision de Cédric : **l'accueil reste gris** (ne pas le coloriser).
- Pas de seconde relecture par la skill impeccable après les huit corrections : à relancer
  (agent `impeccable:impeccable-finish-reviewer`, captures dans `.impeccable/review/`).
- Focus aux flèches en affichage canapé : contrôlé le 2026-12-12 (contour blanc, carte agrandie de 5 %) ; le contour
  était rogné par la rangée et la barre du bas, corrigé (`scroll-margin` sur `.carte`). Vue de contrôle : `?mode=canape&focus=6`.
- Seconde relecture (2026-12-12) : huit retouches demandées et appliquées (piste de la barre du bas, lecteur aux neutres
  Mire avec volet opaque, collision de classe `.vide`, textes secondaires à 1 rem en canapé, trois vignettes entières en
  canapé, placeholder, données factices cohérentes, icône plus). Vérifié à l'écran : fiche, lecteur, accueil. Canapé et thème clair
  recontrôlés le 2026-12-12 (mesures en 1920x1080 : trois vignettes, rail et barre du bas dans la zone sûre ; textes à
  24 px au moins, sauf le titre dessiné sur la miniature d'un résultat de recherche). Pas de troisième relecture.
- Ajouts validés par Cédric le 2026-12-12 : heure de fin (« fin à 22:47 ») dans la barre du bas et le lecteur ; ouverture
  en mire (barres plein écran et nom en grand, qui se replient en bandeau ; rejouable en cliquant sur « Mire », `?ouverture`) ;
  écran de veille en canapé après une minute sans action (`?mode=canape&veille`), mire assombrie et cartouche mobile
  contre le marquage des dalles OLED.
- Serveur de la maquette : configuration `mediatheque-maquette` (port 8150) dans `ClaudeCode\.claude\launch.json`.

## Suite

Recueillir les retours de Cédric sur la maquette Mire, puis prototype : grille sur un dossier du NAS, lecture avec reprise, une playlist par glisser-déposer.

## Prototype QML (2026-12-12) : dossier `appli/`

Lancement : `banc_qml\.venv\Scripts\python.exe appli\lancer.py` (la DLL de mpv reste dans `banc_qml\libmpv`).
Données du prototype dans `appli\donnees\` (base `mire.sqlite`, vignettes) : supprimer ce dossier remet tout à zéro.

- `appli/lancer.py` : entrée, OpenGL imposé, liaisons, variables d'essai `MIRE_CAPTURE`, `MIRE_QUITTER`, `MIRE_VUE`,
  `MIRE_LIRE`, `MIRE_DOSSIER` (capture automatique d'une vue, sans clic).
- `appli/mire/lecteur.py` : élément QML `LecteurMpv` (rendu repris du banc), état de lecture, reprise, garde-fous
  « image sans le son » (vérification 2,5 s après l'ouverture, essai des autres pistes son, message clair).
- `appli/mire/bibliotheque.py` : dossiers par rayon, parcours en fil de fond, base SQLite, reprise et « vu » (95 %),
  playlists, vignettes et durées par libmpv (`vo=image`, sans ffmpeg).
- `appli/mire/qml/` : `Jetons.qml` (singleton des valeurs de DESIGN.md), `Principal.qml`, `Carte.qml`, `Barres.qml`,
  `Fil.qml` (anneau), `Bouton.qml`, `Texte.qml`, `Titre.qml`. Polices TTF dans `appli/mire/polices` (converties par
  `essais/convertir_polices.py`).

Vérifié par captures (`essais/capture_*.png`) : accueil, rayon Films, lecture d'une vidéo avec habillage, heure de fin,
position de reprise écrite en base, sortie avec code 0.
**Non vérifié** : glisser-déposer vers une playlist, vue Playlists, barre de lecture audio, affichage canapé, navigation
aux flèches, dossier réel du NAS, Mac.

Pièges nouveaux :
- Sens de l'image : `setMirrorVertically(False)` avec `flip_y=False` (vérifié sur une mire horodatée ; le banc avait l'inverse).
- Fermeture : `sceneGraphInvalidated` n'est pas émis avant la fin de la boucle Qt, donc le contexte de rendu de mpv est
  encore vivant ; `mpv.terminate()` plante alors (0xC0000409). Le prototype enregistre tout puis sort par `os._exit`. À reprendre.
- QML : pas de `;` après un groupe `anchors { }` ; pas d'identifiant du fichier dans un composant en ligne (d'où le singleton
  `Jetons`) ; `font.letterSpacing` lié à `font.pixelSize` fait une boucle (propriété `taille`) ; `grabToImage` ne marche pas
  sur `contentItem` (item `scene`).
- Vignettes : deux conteneurs sans image (M2TS et TS entrelacé des échantillons), à creuser.
- Écarts avec la maquette, à faire : ouverture en mire, écran de veille, fiche d'un titre, réglages, thème clair, pictogrammes
  (boutons en texte pour l'instant), recherche « dans ce qui est dit ».

## Compatibilité des formats (exigence de Cédric : lire un maximum de fichiers, image ET son)

`essais/compat_formats.py` fabrique 46 échantillons (H.264, HEVC 10 bits, AV1, VP9, MPEG-2, Xvid, DivX 3, WMV, ProRes,
DNxHD… avec AAC, AC-3, E-AC-3, DTS, TrueHD, FLAC, Opus, WMA… en MKV, MP4, AVI, MOV, TS, M2TS, VOB, WebM…) et vérifie
que libmpv décode l'image et le son de chacun. Résultat du 2026-12-12 : 46 sur 46 (`essais/compat_resultats.md`).
Limites : échantillons synthétiques courts ; non couverts faute d'encodeur : VC-1, RealVideo, DTS-HD MA, Atmos, Dolby Vision.
À refaire avec de vrais fichiers de Cédric.

## Demande en attente : réglages (2026-12-12)

Cédric veut un bouton Réglages : adresse du NAS ou détection sur le réseau, options de sous-titres, base de données, et une
vraie réflexion sur l'amélioration d'image et de son, avec un choix général ou par vidéo « plaisant et vraiment utile », en
cherchant ce qui manque aux autres applis. Proposition faite dans la conversation (cinq sections, réglages à trois niveaux
avec provenance affichée, comparaison avant/après), validée par Cédric puis maquettée : `?vue=reglages` (`&section=sources|lecture|soustitres|image-son|bibliotheque`), volet du lecteur `?lecteur=reglages`, comparaison `?lecteur&comparer`.
Attendre son retour sur cette maquette avant de coder les réglages dans le prototype.
Question de Cédric sur le saut des génériques et le regroupement des séries façon Plex : faisable sans service en ligne
(regroupement par nom de fichier `S01E02` ; génériques repérés par empreinte sonore commune aux épisodes, ou chapitres du fichier). À proposer.

## État au 2026-12-12 (prototype 0.2.0) : réglages, séries, affiches locales

Fait et vérifié :
- `appli\mire\noms.py` : titre, année, saison, épisode tirés du nom de fichier, étiquettes écartées (1080p, x265, MULTi, équipe…).
  Essai `essais\test_noms.py` : 28 noms sur 28. Un nom réel mal compris = une ligne de plus dans CAS, puis corriger.
- `bibliotheque.py` : épisodes regroupés par série (carte `serie:<nom>`, `montrerSerie`), épisode égaré chez les films renvoyé au rayon Séries,
  affiches locales (`poster|folder|cover|affiche` + image du même nom) jamais remplacées par une vignette, sources (`dossiers`, `retirerDossier`,
  `relireDossiers`), colonnes ajoutées aux bases existantes. Essai `essais\test_bibliotheque.py` : conforme.
- `reglages.py` : trois niveaux (titre > dossier > rayon `cle@Rayon` > général), fichier `donnees\reglages.json`, décalage du son par sortie,
  des sous-titres par fichier. `reglages_mpv.py` : traduction pure vers les options mpv. `ombrages\grain.glsl` : grain du regard Cinéma.
  Essai `essais\test_reglages.py` : niveaux + toutes les valeurs posées sur un vrai mpv, conforme.
- `reseau.py` : postes et partages par `net view` (Windows seulement), en fil de fond.
- QML : `Choix.qml`, `LigneReglage.qml`, `PageReglages.qml` (5 sections), `VoletImageSon.qml` (provenance, « Appliquer au dossier »,
  « Revenir au général », image d'origine tant qu'on maintient, décalages), proposition « remplir l'écran » sur image étroite.
  Captures : `essais\capture_reglages.png`, `capture_reglages_image.png`, `capture_volet.png`, `capture_cinema.png`.
- Essais d'écran : variables `MIRE_SECTION` (section des réglages) et `MIRE_VOLET=1` (ouvre le volet en lecture). Ne pas mettre
  `MIRE_VUE=reglages` avec `MIRE_DOSSIER` : le dossier serait rangé dans un rayon « reglages ».

Pièges rencontrés :
- `loudnorm` fige la lecture plusieurs secondes à chaque saut (il retient 3 s de son) : remplacé par `dynaudnorm` doux.
- Composants QML en fichier séparé : ne pas y citer `fenetre` ou `lecteur`, passer par des propriétés et des signaux.
- Scripts PowerShell : ne pas nommer une fonction `R` (alias de Invoke-History).

Écarts avec la maquette, à dire à Cédric :
- Comparaison : toute l'image repasse à l'origine tant qu'on maintient (pas d'image coupée en deux).
- Pas de curseurs « Affiner », pas d'aperçu des sous-titres, pas d'état « En veille » ni de réveil du NAS, pas de base partagée sur le NAS,
  ni sauvegarde ni export. Recherche réseau : Windows seulement, et Windows n'annonce souvent aucun poste (saisir le nom du NAS).
- Non vérifié à la main : clics dans le volet, proposition 4/3 (aucun échantillon étroit), sous-titres stylés, partages d'un vrai NAS, Mac.

Demandes de Cédric en attente (rien de codé) :
- Jaquettes et métadonnées en ligne (TMDB pour films et séries, MusicBrainz + Cover Art Archive pour la musique) : il faut une clé TMDB
  créée par Cédric (gratuite, usage non commercial, mention obligatoire). Prévoir « Ce n'est pas le bon film » sur la fiche.
- Passer le générique des séries (empreinte sonore commune aux épisodes, ou chapitres du fichier).
- Chaînes thématiques façon télévision : pistes proposées le 2026-12-12, attendre son choix.

## État au 2026-12-12, suite (prototype 0.3.0) : écarts avec la maquette comblés

Fait et vérifié :
- Comparaison coupée en deux : le regard d'image passe par un ombrage écrit à la demande (`reglages_mpv.texte_ombrage`, fichiers dans
  `%TEMP%\mire_ombrages`), appliqué à la moitié gauche tant que le bouton est tenu, filet blanc au milieu, étiquettes « Réglée » / « D'origine ».
  `appli\mire\ombrages\grain.glsl` a été supprimé (remplacé par cet ombrage). Capture `essais\capture_comparaison.png`.
- Curseurs « Affiner » (luminosité, contraste, couleur, netteté, grain) : clé `affiner`, ajoutée au regard, mêmes niveaux que lui. `qml\Curseur.qml`.
- Aperçu des sous-titres dans Réglages (taille, style, position). Capture `capture_reglages_soustitres.png`.
- Réseau (`reseau.py`, réécrit) : recherche des postes par le port 445 sur les 254 adresses voisines (essayé sur le réseau de Cédric :
  4 postes en 6,6 s, partages listés), état des sources vérifié en fil de fond, adresse matérielle relevée par `arp -a` quand le poste
  répond et gardée dans les réglages (`mac@<hote>`), bouton « Réveiller » (paquet Wake-on-LAN) quand la source ne répond plus.
- Sauvegarde et restauration (dossier « Sauvegarde Mire » : base + réglages), export des playlists en `.m3u8`, import d'une liste.
  Couverts par `essais\test_bibliotheque.py`.
- Essais d'écran par de vrais clics : `MIRE_GESTES` (`appli\mire\essais_gestes.py`), `MIRE_DELAI_CAPTURE`, `MIRE_DONNEES` (dossier de
  données à part). Échantillon 4/3 : `essais\echantillons_etroits\`. Vérifiés ainsi : clic sur un regard, ouverture des curseurs, clic sur
  un curseur, comparaison tenue, proposition « remplir l'écran » et clic « Remplir » (retenu pour le dossier).

Pièges rencontrés :
- Poser une option mpv de façon bloquante depuis le fil d'interface peut figer l'appli (constaté une fois) : `_poser_options` passe par
  `command_async`. Les autres appels bloquants du lecteur (pause, saut, `sid`) n'ont pas été revus.
- Un objet QML passé à un slot `QVariant` arrive en `QJSValue` : le ramener par `toVariant()` avant de l'enregistrer.
- PowerShell : `.Replace(a, @'…'@ -replace …)` et `f a 'x' + 'y'` passent des arguments en trop ; préférer l'outil Edit pour les insertions.

Reste ouvert :
- Bibliothèque partagée sur le NAS : NON faite, à dessein. Une base SQLite ouverte par deux postes sur un partage réseau se corrompt.
  Proposition à faire valider : synchronisation (positions et playlists fusionnées à l'ouverture et à la fermeture), pas base commune.
- Réveil du NAS : paquet construit et envoyé, mais non essayé sur un poste réellement endormi. Mac : rien d'essayé (`smbutil` à vérifier).
- Demandes de Cédric à enchaîner : jaquettes en ligne (clé TMDB de l'éditeur embarquée, les utilisateurs n'ont rien à faire),
  chaînes thématiques (choix arrêté : grille d'antenne calée sur l'horloge + thèmes automatiques, à maquetter d'abord),
  dépôt GitHub privé `caine777-data`, système de mise à jour (modèle PodAdmin).

## Dépôt

GitHub privé `caine777-data/mire`, branche `main` (créé le 2026-12-12). Auteur des commits réglé dans le dépôt :
`caine777-data@users.noreply.github.com` (l'adresse globale de git n'est pas anonyme, ne pas l'utiliser ici).
Non suivis : environnement Python, libmpv, données, échantillons, captures (voir `.gitignore`).
Système de mise à jour : pas commencé ; il suppose d'abord un build installable (modèle PodAdmin, GitHub Actions).


## État au 2026-12-12, soir (prototype 0.4.0)

Fait et vérifié :
- **Synchronisation entre postes** (`appli/mire/synchro.py`), à la place d'une base partagée : chaque poste dépose
  `mire-<poste>.json` dans un dossier commun (Réglages > Bibliothèque > Plusieurs postes) et reprend l'état le plus récent
  des autres (positions par `lu_le`, playlists par `cle` + `modifie`). Un titre se reconnaît par « rayon/chemin sous la source ».
  À l'ouverture, à la demande, à la fermeture. Limites en tête du module. Essai : `essais/test_synchro.py` (deux postes simulés).
- **Mise à jour et blocage** repris de PodAdmin : `appli/mire/maj.py`, annonce et voile dans `Principal.qml`, notice `MISE_A_JOUR.md`.
  Essais : `essais/test_maj.py`, écrans par `MIRE_ESSAI_ETAT`. Version : source unique `appli/mire/version.py`.
- **Nom et logo arrêtés par Cédric : Mire, le M en sept barres.** Icône fabriquée par `essais/fabriquer_icone.py`
  dans `appli/mire/icone` (svg, png 1024, ico).
- **Appli compilée** (PyInstaller, --onedir) : démarre et lit une vidéo sur ce poste. Données de l'appli installée :
  `%LOCALAPPDATA%\Mire` (Mac : `~/Library/Application Support/Mire`). Workflow `.github/workflows/build.yml` (Windows seulement).

Pas fait, à dire clairement :
- Dépôt public `mire-releases` et secret `RELEASES_TOKEN` : attendent le feu vert de Cédric (public) et son jeton.
  Sans eux, pas de publication ni de blocage réels.
- Mac : rien (recherche OpenGL par WGL dans `lecteur.py`).
- Licences (libmpv, python-mpv) et conditions TMDB à relire avant diffusion ; nom « Mire » non vérifié (marques, homonymes).

Suite demandée, dans l'ordre : chaînes thématiques (maquette d'abord : grille d'antenne + thèmes automatiques),
animation d'ouverture avec le logo (« une animation sympa », surtout en mode canapé ; proposer 2 ou 3 mouvements),
jaquettes en ligne (TMDB), saut des génériques.

## Vérifications du 2026-12-12 (licences, nom)

- **libmpv embarquée = build GPL.** Sa configuration (`mpv-configuration`) ne contient pas `-Dgpl=false`, et l'option `gpl` de mpv
  vaut `true` par défaut. python-mpv est « GPLv2+ ou LGPLv2.1+ » (il suit libmpv), PySide6 est LGPLv3/GPL.
  Conséquence : diffuser Mire avec cette DLL oblige à diffuser Mire sous GPL (code source fourni à qui reçoit l'appli).
  Pour garder le code fermé : compiler ou trouver une libmpv LGPL (`-Dgpl=false`, FFmpeg sans options GPL). Décision à prendre par Cédric.
- **Nom « Mire »** : une appli iOS « Mire » existe (découpe de vidéos personnelles, pas un lecteur). Base des marques INPI non
  interrogée (classes 9, 38, 41 à vérifier sur base-marques.inpi.fr).
- Chaînes thématiques : liste proposée à Cédric le 2026-12-12 (Ciné du soir, Jamais vus, Séries en continu, Reprises, Nouveautés,
  décennies, Formats courts, Souvenirs, Musique, chaînes perso ; genres et cycles après TMDB), en attente de son tri.

**Décision de Cédric (2026-12-12) : voie LGPL, code fermé.** Compiler une libmpv LGPL (`-Dgpl=false`, FFmpeg sans options GPL) dans GitHub Actions, une fois l'appli bien avancée, juste avant la première diffusion. Rien à changer d'ici là. Refaire alors passer le banc de compatibilité (perte attendue : DVD à menus, CD audio, à confirmer) et ajouter les mentions de licences dans « À propos ».


## Chaînes thématiques : liste arrêtée par Cédric (2026-12-12)

Première version (sans fiches en ligne) : 1 Ciné du soir (films > 1 h 20, jamais vus d'abord), 2 Jamais vus, 3 Séries en continu,
4 Formats courts (< 30 min), 5 Souvenirs (Vidéos perso), 6 Musique, puis Ce jour-là (vidéos perso tournées à la même date les années
passées), Le fond du tiroir (ajoutés depuis plus d'un an, jamais ouverts), Marathon (week-end : saga ou saison d'affilée),
Soir de semaine (lundi à jeudi : films < 1 h 30), et Vos chaînes (une par playlist cochée).
Avec les fiches en ligne (TMDB) : Genres, Cycle (réalisateur ou acteur de la semaine), Jeunesse, Séance de minuit.
Écartées : Reprises et Nouveautés (doublons de l'accueil). Plus tard si la bibliothèque est fournie : décennies.
Non retenues pour l'instant : Revoir, Il y a 30 ans, Double programme, Tour du monde.
Règles : une chaîne n'apparaît que si elle a de quoi tenir (ordre de grandeur : 6 titres ou 4 heures), numéros fixes, chaîne masquable et renommable.

Maquette (2026-12-12) : vue Chaînes (`?vue=chaines`, `&heure=21:07` fige l'horloge), bandeau de chaîne (`?lecteur=chaine`), trois animations d'ouverture (`?ouverture=1|2|3`, comparaison `?ouverture=choix`). En attente du choix de Cédric ; rien de cela n'est encore dans le prototype. Non vérifié : fluidité, mouvement réduit, thème clair.


Ouverture retenue par Cédric (2026-12-12) : « L'allumage du poste » (point blanc, ligne, image qui s'ouvre, montée des barres en M, grain et lignes de balayage qui s'effacent ; 2,95 s), plus une « version courte » de 1,2 s proposée pour le bureau (`?ouverture=courte`). Les anciens mouvements sont retirés de la maquette ; DESIGN.md décrit encore l'ancienne ouverture en mire, à mettre à jour. Paramètre d'essai de la grille : `&jour=2026-12-14`. À porter dans le prototype (QML).


Cédric (2026-12-12) : une seule ouverture, « L'allumage du poste », au bureau comme sur la télé. La version courte est retirée de la maquette.


Cédric (2026-12-12) : maquette des chaînes VALIDÉE (grille d'antenne, panneau de détail, bandeau de chaîne, chaîne en relâche). Prochaine étape : porter l'ouverture puis les chaînes dans le prototype (QML + un module `chaines.py` qui calcule la grille à partir de la date et de la bibliothèque).


## État au 2026-12-12, nuit (prototype 0.5.0)

- Ouverture « L'allumage du poste » portée dans le prototype : `appli/mire/qml/Ouverture.qml` (délais de la maquette, 2,95 s),
  posée par-dessus tout dans `Principal.qml` (z 20), jouée une fois au lancement, la même au bureau et en canapé.
  Un clic ou une touche la passe ; le clavier est rendu à l'élément qui l'avait.
- Textures : `appli/mire/icone/grain.png` et `balayage.png`, fabriquées par `essais/fabriquer_textures.py` (graine fixe).
- Mouvement réduit : `lancer.py` lit le réglage « Afficher les animations » de Windows (`mouvement_reduit`) ; logo fixe 1,2 s puis fondu.
  Mac : pas encore lu (TODO dans le code). Essais : `MIRE_OUVERTURE=aucune|reduite|complete`.
- Vérifié sur captures (450, 900, 1500, 2300 ms, mode réduit, après la fin, clic à 1 s) et par les cinq essais automatiques.
  Non vérifié : passage par une touche, rythme à l'œil et sur une télé, mode canapé.
- Suite, ordre convenu avec Cédric : chaînes thématiques (`chaines.py` + vue + zapping), puis jaquettes et fiches en ligne (TMDB),
  saut des génériques, build Mac, et juste avant la première diffusion : libmpv LGPL, mentions de licences, nom à l'INPI.
- Proposition en attente : un réglage « Animation d'ouverture : oui / non » dans les Réglages.

## État au 2026-12-12, nuit (prototype 0.6.0) : chaînes thématiques

- `appli/mire/chaines.py` : composition des chaînes (`composer`, fonction pure : médias + playlists + date), grille du jour (`grille`,
  `passage_a`, `point_de_lecture`), service `Chaines` pour l'interface (`antenne`, `programme`, `lecture`, `voisine`, `minute`, `jourDit`).
  Instants en minutes depuis minuit côté interface, en secondes dans le calcul. Tirage : `random.Random(date.toordinal() * 100 + numéro)`,
  titres triés par clé portable (`synchro.cle_portable`), donc même grille sur tous les postes. La grille repart de minuit chaque jour.
  Les chaînes d'un jour sont composées une fois (cache), recomposées après un parcours, une durée mesurée, une playlist modifiée.
- Chaînes composées : 1 Ciné du soir, 2 Jamais vus, 3 Séries en continu, 4 Formats courts, 5 Souvenirs, 6 Musique (albums entiers = dossier),
  8 Le fond du tiroir, 9 Marathon (samedi, dimanche ; même saison ou même saga les deux jours), 10 Soir de semaine (lundi à jeudi), 11+ une par playlist.
  Seuil : six titres (morceaux comptés un à un) ou quatre heures ; Marathon : une saison d'au moins quatre épisodes, ou une saga d'au moins deux films (0.58.0), film par film dans l'ordre de sortie.
  Pas encore : 7 Ce jour-là (il faut la date des fichiers en base), Genres, Cycle, Jeunesse, Séance de minuit (fiches en ligne).
- Interface : `qml/PageChaines.qml` (grille, panneau, flèches entre blocs), entrée « Chaînes » dans le rail (pastille en mire),
  dans `Principal.qml` : `chaineSuivie`, `ouvrirChaine`, `zapper` (raccourcis Haut et Bas pendant une vidéo de chaîne), bandeau de chaîne,
  retour à l'antenne à la fin d'un titre (`finDeTitre`).
- Décision prise, à confirmer par Cédric : un titre pris en cours de route ne laisse pas de trace (ni « Reprendre », ni « vu ») ;
  lancé « depuis le début », il en laisse une (`lecteur.garderTrace`).
- Correction au passage : la durée des morceaux de musique n'était jamais mesurée (la sonde coupait le son) ; elle l'est, et les
  morceaux sans durée des anciennes bases sont repris au lancement. Signal `Bibliotheque.mediaMesure`.
- Essais : `essais/test_chaines.py` (calcul, bibliothèque fictive) ; `essais/fabriquer_bibliotheque_chaines.py <dossier>` fabrique une
  bibliothèque avec de vraies durées (ffmpeg, environ 15 minutes, 1 Go) ; variables `MIRE_HEURE=21:07`, `MIRE_JOUR=2026-12-14`,
  `MIRE_CHAINE=1` ; `MIRE_GESTES` accepte `délai:touche:Up`. Pour voir les avertissements QML : `QT_FORCE_STDERR_LOGGING=1`.
- Vérifié sur captures : grille du samedi et du lundi (relâches), passage de minuit, clic sur un programme à venir, « Regarder maintenant »
  au clavier, prise en cours de route (compteur de la mire à la bonne seconde), zapping haut (vidéo) et bas (jusqu'à Musique),
  ouverture passée par une touche. Non vérifié : mode canapé, flèches entre blocs, vrai NAS, vraie bibliothèque, longue durée.
- Connu, non traité : avertissement `QQuickItem::stackAfter` au lancement (antérieur aux chaînes) ; un fichier plus court que sa durée
  en base ferait boucler le retour à l'antenne ; en chaîne Musique, pas de bandeau ni de zapping (barre du bas ordinaire).

## État au 2026-12-12, nuit (prototype 0.6.1) : chaîne « Ce jour-là »

- Chaîne 7 « Ce jour-là » composée : vidéos perso dont la date de fichier tombe à trois jours près du jour courant, une année passée ;
  deux titres suffisent (`ECART_CE_JOUR_LA`, `TITRES_MIN_CE_JOUR_LA` dans `chaines.py`). Règle choisie par Claude, à confirmer par Cédric.
- Base : colonne `medias.date_fichier` (date de modification du fichier), lue au parcours pour le rayon Vidéos perso seulement ;
  les titres déjà rangés la reçoivent au parcours suivant (au lancement).
- Vérifié : essai automatique (dont 29 février et passage d'année) et capture de la grille avec trois fichiers datés à la main.
- Suite : jaquettes et fiches en ligne (TMDB). Avant de coder, Cédric doit créer la clé TMDB (compte de l'éditeur) et décider si la
  recherche en ligne est activée d'office ou proposée au premier lancement (elle envoie les titres des films à TMDB).
- Restent aussi : mettre `DESIGN.md` à jour (ouverture, chaînes), réglage « Animation d'ouverture », bandeau et zapping en chaîne Musique.

## Fiches en ligne (TMDB) : décisions et faits vérifiés le 2026-12-12, rien de codé

- Cédric : la recherche en ligne est ACTIVÉE D'OFFICE (désactivable dans les Réglages). Le texte « Vie privée » des Réglages
  (« Mire n'envoie rien ») devra dire que les titres des films et séries sont envoyés à TMDB pour trouver jaquettes et fiches.
- API v3, lue dans la documentation officielle (developer.themoviedb.org) :
  - Films : `GET https://api.themoviedb.org/3/search/movie`, paramètres `query` (obligatoire), `year`, `primary_release_year`, `language`
    (défaut en-US, prendre fr-FR), `include_adult`, `page`. Résultats : `id`, `title`, `original_title`, `release_date`, `overview`,
    `poster_path`, `genre_ids`, `popularity`, `vote_average`, `adult`.
  - Séries : `GET https://api.themoviedb.org/3/search/tv`, `query`, `first_air_date_year`, `language`. Résultats : `id`, `name`,
    `original_name`, `first_air_date`, `overview`, `poster_path`, `genre_ids`, `origin_country`.
  - Genres : `GET /3/genre/movie/list?language=fr` rend `{"genres":[{"id":28,"name":"Action"}]}` ; la liste des séries n'a pas été vérifiée.
  - Clé : en-tête `Authorization: Bearer <API Read Access Token>` (méthode par défaut) ou paramètre `api_key`.
  - Images : `https://image.tmdb.org/t/p/{taille}{poster_path}` (exemple de la doc : `w500`) ; les tailles valides se lisent dans `/3/configuration`.
  - Débit : environ 40 requêtes par seconde, respecter le code 429.
  - Classification par âge (pour la chaîne Jeunesse) : point d'accès non trouvé dans les pages lues, à chercher.
- Conditions d'utilisation, à faire trancher par Cédric avant la diffusion :
  - gratuit pour un usage non commercial seulement (commercial = but principal de rapporter de l'argent) ; sinon accord écrit ;
  - mention obligatoire dans « À propos » : « This product uses the TMDB API but is not endorsed or certified by TMDB. » plus le logo TMDB
    (moins visible que celui de Mire, non modifié) ;
  - interdit de garder en cache plus de 6 mois ce qui vient de TMDB : fiches et jaquettes devront être rafraîchies ;
  - une seule clé embarquée pour tous les utilisateurs : les textes ne le disent ni permis ni interdit (licence « non-sublicensable ») ;
    poser la question à TMDB, ou prévoir que chaque utilisateur saisisse sa propre clé.
- Plan de code proposé : module `appli/mire/fiches.py` (requête, choix du meilleur résultat par titre et année, téléchargement de la
  jaquette dans le dossier de données, fil de fond comme la sonde), colonnes `fiche_id`, `fiche_etat`, `resume`, `genres`, `fiche_le`
  dans `medias`, réglage `fiches_en_ligne` (vrai par défaut), clé lue dans `MIRE_CLE_TMDB` ou un fichier hors dépôt et posée au build
  par un secret, essai automatique avec réponses simulées. La jaquette de l'utilisateur (`affiche = 1`) garde la priorité.
  Le bouton « Ce n'est pas le bon film » attend la fiche d'un titre, qui n'existe pas encore dans le prototype.

## État au 2026-12-12, nuit (prototype 0.7.0) : fiches en ligne, sans essai réel

- Cédric : UNE CLÉ EMBARQUÉE pour tous (à faire confirmer par TMDB avant la première diffusion), recherche activée d'office.
- `appli/mire/fiches.py` : `lire_cle` (variable `MIRE_CLE_TMDB`, sinon `appli/mire/cle_tmdb.txt`, hors dépôt), `chercher`, `choisir`
  (titre identique, ou même année en tête de liste ; sinon rien, pour éviter une mauvaise jaquette), `Fiches` (fil de fond, s'arrête
  au premier échec du réseau). Films et séries seulement ; jamais les vidéos perso ni la musique.
- Base : colonnes `fiche_id`, `fiche_etat`, `fiche_le`, `resume`, `genres` ; `Bibliotheque.sans_fiche`, `noter_fiche`. La jaquette en
  ligne remplace l'image tirée de la vidéo, jamais celle de l'utilisateur. Refait au bout de 150 jours (règle des 6 mois de TMDB).
- Réglage `fiches_en_ligne` (vrai par défaut), ligne et mention TMDB dans Réglages, Bibliothèque, Vie privée (visibles si une clé existe).
- Build : étape « Poser la clé TMDB » à partir du secret `TMDB_TOKEN` (à créer par Cédric dans le dépôt `mire`).
- Vérifié : `essais/test_fiches.py` (réponses simulées), lancement sans clé (rien ne part, aucun avertissement).
  NON VÉRIFIÉ : aucun appel réel à TMDB (pas de clé) ; `/genre/tv/list` n'a pas été lu dans la documentation.
- Pour l'essai réel, Cédric pose son « API Read Access Token » dans `appli\mire\cle_tmdb.txt` (une ligne), puis lance l'appli.
- Restent : jaquettes des séries, résumé et genres affichés (fiche d'un titre), « Ce n'est pas le bon film », logo TMDB dans
  « À propos », chaînes Genres, Cycle, Jeunesse, Séance de minuit (les genres sont maintenant en base).

## Fiches en ligne : essai réel réussi le 2026-12-12 (0.7.0, aucun changement de code)

- Compte TMDB de l'éditeur créé par Cédric (`icareetdedale.studio`), clé posée dans `appli\mire\cle_tmdb.txt` (hors dépôt, ignorée par git).
- Vérifié pour de vrai : listes de genres films (19) et séries (16, `/genre/tv/list` existe bien) ; recherche de 6 films et 2 séries
  (bon résultat à chaque fois, « rien » pour un titre inventé) ; dans l'appli, 4 films sur 4 reçoivent jaquette, résumé et genres en
  moins de 12 s, un fichier au nom quelconque reste avec l'image tirée de la vidéo (`fiche_etat = 2`).
- Reste côté Cédric : créer le secret `TMDB_TOKEN` dans le dépôt `mire` (même jeton) pour que le build l'embarque ; écrire à TMDB
  au sujet de la clé partagée avant la première diffusion.

## État au 2026-12-12, fin de soirée (prototype 0.8.0) : la page d'un titre

- `appli/mire/qml/FicheTitre.qml` : jaquette, titre, année · durée · genres · avancement, résumé, « Lire / Reprendre à / Revoir »,
  « Ajouter à une playlist » (menu des cartes), emplacement, ligne « Fiche en ligne ». Portée de la maquette (`vue-fiche`) ; les
  lignes Audio, Sous-titres, Étiquettes, Signets de la maquette n'y sont pas (fonctions pas encore dans l'appli).
- Dans le rayon Films, un clic sur une carte ouvre maintenant cette page au lieu de lancer le film (comme la maquette) ; Échap ou
  « Retour au rayon » la ferme. Accueil, recherche, séries, vidéos perso et musique lisent toujours au clic. CONFIRMÉ par Cédric le 2026-12-12.
- « Ce n'est pas le bon film » : champ de titre + jusqu'à 8 résultats TMDB ; en choisir un (`Fiches.retenir`, état `FICHE_CHOISIE`,
  rafraîchi plus tard par son identifiant via `/movie/{id}`) ou « Aucune fiche pour ce film » (`Fiches.refuser`, état `FICHE_REFUSEE`,
  retour à l'image tirée de la vidéo, plus jamais cherché). États définis dans `bibliotheque.py` (`FICHE_*`).
- Corrigé au passage : la sonde, quand elle finit après la recherche en ligne, ne remplace plus la jaquette par l'image de la vidéo.
- Essais : `MIRE_FICHE=1|2`, `MIRE_RANG=n`. Vérifié : trois captures (fiche trouvée, panneau de choix avec vraies réponses TMDB,
  film sans fiche) ; `retenir`, `refuser` et retour en arrière joués pour de vrai sur TMDB ; sept essais automatiques conformes.
  NON VÉRIFIÉ : clics dans le panneau (seule la logique l'est), mode canapé, vraie bibliothèque, « Reprendre à » sur un film entamé.
- Restent : fiche et jaquette des séries, chaînes Genres / Cycle / Jeunesse / Séance de minuit, logo TMDB dans « À propos ».

## 0.8.1 (2026-12-12) : la page d'un titre vérifiée au clic et en canapé

- Rejoué par de vrais clics (`MIRE_GESTES`) : ouvrir « Ce n'est pas le bon film », choisir un résultat, « Annuler », « Aucune fiche
  pour ce film », passage en canapé. « Reprendre à 52:00 » et « Vu à 44 % » vus sur un film entamé (position posée à la main en base).
- Corrigé : les sorties du panneau sont au-dessus de la liste (sous huit résultats elles étaient hors écran) ; en canapé, jaquette
  plus étroite, résumé coupé à 4 lignes pour que « Lire » reste visible, ligne « Fiche en ligne » qui ne déborde plus.
- `normaliser` : « & » vaut « et ». Sur 20 noms de fichiers réalistes (scène, VF, sans année), 20 bonnes fiches, aucune fausse
  (scratchpad, non versionné). La « vraie bibliothèque » reste à essayer : `appli/donnees` ne contient que les échantillons ;
  Cédric doit indiquer son dossier de films.
- (Indicateur et bouton « Relancer » : faits en 0.9.0, voir plus bas.)

## 0.9.0 (2026-12-12) : où en est la recherche des fiches, et la relancer

- `Fiches` : signal `avance`, slots `restant()` (fiches encore à chercher) et `etat()` (message si TMDB ne répond pas). Après un
  échec du réseau le fil de fond ne meurt plus : il vide sa file, rien n'est marqué, et `relancer()` reprend tout.
- Interface : « Recherche des fiches : n restantes » à côté du titre des rayons Films et Séries ; dans Réglages, Bibliothèque,
  Vie privée : bouton « Relancer la recherche » et l'état (« Toutes les fiches sont à jour. », en cours, ou TMDB ne répond pas).
- La recherche part seule au lancement, après chaque parcours de dossier et quand un réglage change. PAS de surveillance en direct
  des dossiers : un film copié pendant que Mire tourne n'est vu qu'au parcours suivant (à faire : QFileSystemWatcher, ou un
  bouton « Actualiser » par rayon).
- Vérifié : deux captures (rayon pendant la recherche de 18 films, Réglages une fois à jour) ; coupure du réseau et relance dans
  `essais/test_fiches.py` (sans réseau). NON VÉRIFIÉ : le clic réel sur « Relancer », l'affichage du message d'arrêt à l'écran.

## 0.10.0 (2026-12-12) : nouveaux fichiers vus pendant que Mire tourne

- `Bibliotheque.actualiser()` : parcours léger de chaque source (ne décrit que les fichiers inconnus), appelé par `Principal.qml`
  quand la fenêtre revient au premier plan, puis toutes les 5 minutes tant qu'elle y reste hors lecture vidéo. Au moins 20 s entre
  deux passages ; un dossier dont le parcours n'est pas fini n'est pas relancé (`_parcours_en_cours`).
- Choix : pas de surveillance continue (`QFileSystemWatcher`), peu fiable sur un partage réseau et qui tiendrait le NAS éveillé.
- Un fichier modifié depuis moins de 30 s est jugé en cours de copie et attend le passage suivant (`REPOS_FICHIER_S`).
- Un passage sans nouveauté n'émet rien (ni `parcoursFini`, ni rechargement). Avec nouveauté : `parcoursFini`, donc fiches en
  ligne et chaînes suivent. Les fichiers DISPARUS ne sont toujours pas retirés de la base (un NAS éteint ferait tout disparaître).
- Vérifié : `essais/test_actualisation.py` (vrais fichiers copiés), démarrage de l'appli sans avertissement, huit essais conformes.
  NON VÉRIFIÉ à l'écran : le retour de la fenêtre au premier plan qui fait apparaître une carte ; un vrai NAS.

## 0.11.0 (2026-12-12, nuit) : séries, et lecture des noms durcie sur le vrai NAS

- Séries : jaquette en ligne (`affiches/tv_<id>.jpg`, colonne `affiche_serie` répétée sur les épisodes), résumé et genres. La carte
  de la série prend l'affiche posée dans son dossier, sinon la jaquette en ligne, sinon l'image d'un épisode (`_image_de_serie`).
  Série ouverte : en-tête de la grille (jaquette, saisons · épisodes · genres, résumé), `Bibliotheque.ficheSerie`. Pas encore de
  « Ce n'est pas la bonne série » (le panneau de `FicheTitre` ne cherche que des films).
- Vrai NAS de Cédric (lecture seule, noms de fichiers envoyés à TMDB, rien écrit) : `A:\Serie`, `A:\Film d'animation`,
  `A:\LES GRANDS CLASSIQUES`. Parcours complet de 530 films : 0,4 s ; parcours léger : 0,1 s.
  Fiches trouvées avant / après corrections : séries 14/16 puis 14/16 ; animation 92/142 puis 125/142 ; classiques 377/530 puis 443/530.
- `noms.py` : année entre parenthèses en tête (« (1988) Mon voisin Totoro »), étiquette collée à l'année (« 1981L », « (1993)Light »,
  « 1992-EQUIPE », « 19995.1 »), « -1971 », étiquettes FR / EN / VL en majuscules seulement. 37 cas dans `test_noms.py`.
- `fiches.py` : sans année, un titre très ressemblant est accepté (`_proche` : 85 %, 8 lettres au moins, mêmes nombres, trois
  premiers résultats) ; « Hellboy 1 » retente « Hellboy » ; « & » vaut « et ».
- Limite connue : la règle « même année que le premier résultat » se trompe parfois (vu : « The Way of the Dragon 1972 » donne
  « Kung Fu »), de l'ordre d'un cas sur cinquante dans l'échantillon regardé. Le bouton « Ce n'est pas le bon film » sert à cela.
- Restent sans fiche : numéro collé en tête (« 1The Hobbit », « 03 Avengers »), étiquette « True », accents cassés
  (« Il tait une fois en Am rique »), « James Bond 007 - 1964 - Goldfinger » (le titre est après l'année).
- Vérifié à l'écran : carte qui apparaît au retour de la fenêtre (fichier copié pendant que Mire tourne, fiche TMDB arrivée) ;
  rayon Séries et série ouverte, en bureau et en canapé (défaut d'en-tête décalé au changement de mode, corrigé).
- `test_reglages.py` a échoué une fois puis réussi, machine chargée (essai de son sensible au temps) : à surveiller.
- NON FAIT : lancer Mire elle-même sur le NAS (vignettes de 900 fichiers par le réseau) ; seul le taux de fiches est mesuré.

## 0.11.1 (2026-12-12, nuit) : décodage des noms, deuxième passe (session coupée par la limite d'usage)

- `noms.py` réécrit autour de `_nettoyer` et `_titre_et_annee` : numéro collé ou de rangement en tête (« 1The Hobbit », « 03 Avengers »),
  parenthèses bavardes, « N°16 », enregistrement télé (« _Arte_2019_03_02_21_41 »), empreinte, étiquette collée (« WarrenLight »),
  mention d'édition, année après la première étiquette, « Collection - 1964 - Film », dossier de diffusion quand le fichier ne dit rien.
- `fiches.py` : `variantes(titre)` essayées quand rien n'est sûr (« … 1 », « … True », « 23 Munich », parties autour de « - », mots collés).
- Banc `banc_d.py` (scratchpad, 51 noms relevés sur D:\Telechargement et le NAS) : 46 fiches sur 51 ; restent « Outofafrica »,
  « Kiss Kiss Bang Bang Shane Black », « Le Marchand D armes », « Les Langoliers Partie 1 », un documentaire télé.
- À FAIRE : ajouter ces cas à `essais/test_noms.py` et `test_fiches.py` (aucun essai n'a été ajouté pour cette passe) ; remesurer
  le NAS avec `taux_reel.py` ; relancer les huit essais (seuls noms, bibliothèque, fiches, actualisation l'ont été).
- À FAIRE, demandé par Cédric : page « Sans fiche » (films et séries, correction à la chaîne), pas commencée.

## 0.12.0 (2026-12-13) : page « Sans fiche », essais de la deuxième passe, NAS remesuré

- Page « Sans fiche » (`qml/PageSansFiche.qml`) : films et séries en état « introuvable », ouverte par le bouton « n sans fiche »
  du rayon Films ou Séries (à gauche d'« Ajouter un dossier »). Une ligne dépliée à la fois, propositions déjà cherchées ; un clic
  sur la bonne fiche règle la ligne et déplie la suivante. Champ pour corriger le titre, « Aucune fiche pour ce film / cette série ».
  Échap ou « Retour au rayon » ferme. Essai : `MIRE_FICHE=3`.
- `Bibliotheque.titresSansFiche()` ; `Fiches.proposer / retenir / refuser` acceptent la cible « serie:Nom » (recherche `/search/tv`).
  `proposer` redemande en retirant jusqu'à trois mots de fin quand le titre ne donne rien. Une série choisie à la main est
  rafraîchie par son identifiant (`sans_fiche`), et sa jaquette suit le choix ou le refus.
- `qml/Proposition.qml` sorti de `FicheTitre.qml` (partagé par les deux pages).
- NAS remesuré (`essais/taux_reel.py`, désormais dans le dépôt) : classiques 481/530 (377 au départ, puis 443), animation 132/143.
  98 fiches retenues sans titre identique (lignes « ok~ » du rapport) : pas relues une à une.
- Essais : 61 noms dans `test_noms.py`, variantes dans `test_fiches.py`, les huit essais conformes.
- Vérifié à l'écran par clics réels : choisir une fiche de film, « Aucune fiche », choisir une fiche de série, enchaînement, mode canapé.
- NON FAIT : essai automatique de `titresSansFiche` ; correction du titre au clavier dans le champ (seul le bouton est essayé) ;
  navigation à la télécommande dans la page ; « Ce n'est pas la bonne série » depuis une série déjà reconnue.

## 0.12.1 (2026-12-13) : Mire lancée sur le vrai NAS

- `A:\Film d'animation` ajouté au rayon Films d'une base d'essai (rien écrit sur le NAS) : 142 films rangés, durées et vignettes
  toutes lues et 131 fiches en moins de 100 s ; 11 titres dans la page « Sans fiche ».
- Corrigé d'après cet essai : `proposer` retire aussi les premiers mots (« equipe-scooby doo monster of mexico » propose le bon film) ;
  `noms.py` efface les restes de crochets (« 2016{#^@#]@~#@&&& »).
- Vu : « atlantide » (sans année) a reçu la fiche d'un autre film du même titre. Seul « Ce n'est pas le bon film » le rattrape.
- `test_synchro.py` a échoué une fois sur quatre passages (« état final non déposé », fichier .tmp disparu) : essai instable à
  examiner, le code de synchro n'a pas été touché dans cette version.
- NON FAIT : les 530 classiques et les séries dans l'appli elle-même ; lecture d'un film depuis le NAS dans cet essai.

## 0.12.2 (2026-12-13) : troisième passe, pour les grands classiques du NAS

- Mesure `essais/taux_reel.py` : classiques 506 sur 520 (10 fichiers « 1x01 » sont désormais lus comme des épisodes),
  animation 132 sur 143, séries 15 sur 16. Chaque fiche changée par cette passe a été relue : les fausses ont été éliminées
  (« Tortue Ninja 2025 », « Hôtel Transylvanie » pour le 3, « Les Âmes noires » pour Cobra, « M. Chicken » pour « Mme Muir »).
- `noms.py` : `_coupe_ici` (mots tantôt étiquette, tantôt titre : « English », « French », « Cut », « Ultimate », « Light », « DC ») ;
  signature d'équipe « -Nom » en fin ; « 1982-2007 » ; de deux années séparées par un mot, la première ; « Partie 1 » ;
  « Director S Cut », « Original Version », « Revisited » ; « + » pour espaces ; « 1x01 » entouré de tirets bas.
- `fiches.py` : `choisir` accepte le même titre aux espaces près et le second étage d'un titre (« Les Deux Tours ») ; mode `strict`
  pour les variantes (même titre exigé, année concordante si connue) ; `_chercher_raccourci` en dernier recours (mots retirés à la
  fin puis au début, titre exact exigé, jamais un numéro de suite retiré).
- Restent sans fiche (14 classiques) : accents cassés (« Il tait une fois en Am rique »), fautes (« Chasse à l'hommet », « Lugwig »,
  « Deliver Usom Evil », « E of Tom »), mots collés (« Outofafrica », « Fullmetal », « Blackrain »), titres différents chez TMDB
  (« 48h », « Rencontres du 3eme type », « Tortue ninja I », « Le fantôme et Mme Muir », « Ring 0 Bâsudei »), « Quant+Harry… ».
  C'est le rôle de la page « Sans fiche ».
- Pas relu : l'ensemble des fiches « ok~ » (retenues sans titre identique), seulement celles que cette passe a changées.

## 0.13.0 (2026-12-13) : chaînes tirées des fiches (Cycle, Jeunesse, Séance de minuit, sept chaînes de genre)

- Choix de Cédric : sept familles de genres (pas une chaîne par genre), Cycle sur le réalisateur seul, Jeunesse par genres
  (sans classification par âge), Séance de minuit tous les jours sur 24 h.
- Numéros : 11 Cycle, 12 Jeunesse, 13 Séance de minuit, 14 à 20 familles (`FAMILLES` dans `chaines.py`), « Vos chaînes » à partir de 21
  (c'était 11). Chaînes de genre et Séance de minuit : films seulement. Séance de minuit écarte ce qui va sur Jeunesse (choix de
  Claude : le genre Fantastique de TMDB couvre aussi les contes pour enfants).
- Cycle : réalisateurs ayant au moins 3 films, à tour de rôle (ordre fixe, un par semaine du lundi au dimanche), films par année.
- Réalisateur : colonne `realisateur` (NULL = jamais demandé, vide = TMDB n'en donne pas), `fiches.realisateur_de`
  (`/movie/{id}/credits`, champ `job == "Director"`), une demande de plus par film. Les fiches déjà rangées le reçoivent au
  lancement suivant (`Bibliotheque.sans_realisateur`, cible « realisateur:chemin » dans la file).
- Signal `Bibliotheque.ficheNotee` : les chaînes se recomposent deux secondes après la première fiche d'une rafale.
- Vérifié : les huit essais ; Mire sur `A:\LES GRANDS CLASSIQUES` (base d'essai `essais\_donnees_classiques`, hors dépôt) :
  530 fichiers, 516 fiches, 505 réalisateurs, 13 chaînes composées, grille regardée sur capture (Cycle : John McTiernan, 5 films).
- Constaté : Séance de minuit est large (221 films sur 520 : « Excalibur », « Le Samouraï » y passent, par Fantastique et Thriller) ;
  Jeunesse contient « E.T. » et « Jason et les Argonautes » (genre Familial). À resserrer si Cédric le souhaite.
- NON VÉRIFIÉ : zapping et lecture depuis les nouvelles chaînes, défilement de la grille à 14 lignes en mode canapé, arrivée des
  réalisateurs sur une base d'avant la 0.13 dans l'appli (essai automatique seulement). Le compteur « fiches restantes » compte
  aussi les réalisateurs à demander. `DESIGN.md` toujours à mettre à jour.
- Suite : logo TMDB dans « À propos », « Ce n'est pas la bonne série », retrait des fichiers disparus, saut des génériques, build Mac.

## 0.13.1 (2026-12-13) : les nouvelles chaînes vérifiées à l'écran, flèches de la grille corrigées

- Vérifié sur la base d'essai des classiques (NAS) : lecture en cours de route des chaînes 11, 12, 13 ; zapping 13 vers 14, 13 vers 12,
  12 vers 11, 11 vers 10 (bandeau et « Ensuite » justes à chaque fois). Grille en canapé : descente jusqu'à la chaîne 19 et retour
  à la chaîne 1 aux flèches, la liste suit. Base d'avant la 0.13 (copie sans la colonne `realisateur`) : colonne recréée, 505
  réalisateurs retrouvés en deux minutes, chaîne Cycle apparue.
- Corrigé : une chaîne en relâche bloquait les flèches haut et bas dans la grille (le dimanche, rien sous la chaîne 3).
  `allerLigne` enjambe les lignes sans programme, en cherchant dans les données (`page.lignes`) et non dans les éléments affichés.
  Piège rencontré : appeler `positionViewAtIndex` sans destination (en bout de grille) figeait l'appli après un aller-retour.
- Retiré : la note du bas de grille « À venir avec les fiches en ligne », devenue fausse.
- Choix de Séance de minuit : Cédric garde la chaîne large (« Laisse comme ça »).
- Constaté, à décider : à la télécommande, les flèches n'entrent pas dans la grille depuis le bouton « Prendre en cours de route »
  (il faut Tab) ; un clic sur un bloc envoie le focus sur ce bouton. Avec `MIRE_HEURE`, « fin à » de la barre de lecture reste à l'heure réelle.
- Outils d'essai utiles : `Start-Process` avec délai d'attente plutôt qu'un tube (une appli figée bloque le tube),
  et `faulthandler.dump_traceback_later` pour savoir où le fil principal attend.
- Suite : logo TMDB dans « À propos » (la mention écrite y est déjà), « Ce n'est pas la bonne série », retrait des fichiers disparus,
  saut des génériques, build Mac.
## 0.14.0 (2026-12-13) : logo TMDB, « Ce n'est pas la bonne série », flèches dans la grille des chaînes

- Logo TMDB : `appli\mire\icone\tmdb.svg` (logo officiel « Alt short », page Logos & Attribution de themoviedb.org, non modifié),
  posé en bas de Réglages > Bibliothèque, à gauche de la mention anglaise, haut de 0,8 u (choix de Cédric : bas des Réglages seulement).
- « Ce n'est pas la bonne série » : dans l'en-tête d'une série ouverte (`Principal.qml`), ligne « Fournie par TMDB. » et bouton
  (« Chercher une fiche » si la série n'en a pas). Panneau `ChoixFiche.qml` (titre à corriger, propositions, « Aucune fiche pour cette
  série », « Annuler »), qui appelle `fiches.proposer / retenir / refuser` avec la cible « serie:Nom » ; rien de neuf côté Python,
  sauf `ficheEtat` dans `Bibliotheque.ficheSerie`. La page d'un film garde son propre panneau (même logique : à réunir un jour).
  L'en-tête grandit après coup : `onHeightChanged` ramène la grille en haut, sinon la jaquette restait cachée.
- Grille des chaînes à la télécommande : flèche bas depuis les boutons du panneau = entrée dans la grille sur le programme montré
  (`entrerGrille`) ; flèche haut depuis la première ligne = retour au bouton ; gauche et droite entre les deux boutons.
- Essais d'écran : `MIRE_GESTES` accepte la molette (`délai:molette:x,y,crans`, crans négatifs pour descendre).
- Vérifié par clics réels sur une copie de la base d'essai : logo rendu ; série : ouverture du panneau, refus (image d'épisode de
  retour), nouvelle recherche, choix d'une proposition (état 3 sur les 8 épisodes) ; flèches : entrée, relâche enjambée, retour au
  bouton, aller-retour complet sans blocage. Les huit essais passent.
- NON VÉRIFIÉ : en-tête de série et logo en canapé ; panneau de série avec huit propositions (une seule obtenue) ; build Windows
  (le dossier `icone` est déjà embarqué, le rendu SVG en version installée reste à voir).
- Suite : retrait des fichiers disparus (distinguer NAS éteint), saut des génériques, build Mac ; navigation à la télécommande
  hors de la grille (menu, rayons, réglages) ; `DESIGN.md` ; avant diffusion : libmpv LGPL, licences, INPI, question à TMDB.
## 0.15.0 (2026-12-13) : fichiers disparus, revenus, déplacés ou renommés

- Choix de Cédric : un titre dont le fichier a disparu est MASQUÉ puis oublié après 30 jours ; un fichier déplacé ou renommé est
  reconnu par sa taille et sa date et garde son historique ; garde-fou à 50 % avec confirmation.
- Base : colonnes `taille` et `absent_depuis` (0 = présent), vue `presents` (refaite à chaque lancement). Rayons, recherche,
  chaînes, playlists affichées, fiches en ligne et sondes lisent `presents` ; les accès par chemin et la synchronisation lisent `medias`.
- `relever(dossier)` (os.scandir) rend taille et date de chaque fichier et dit si le relevé est COMPLET : racine injoignable ou
  sous-dossier illisible = incomplet = aucune disparition conclue (c'est la distinction avec un NAS éteint).
- `Bibliotheque._suivre_fichiers`, à chaque parcours d'une source : 1) retour des titres masqués, taille et date tenues à jour ;
  2) renommés : nouveau fichier dont l'empreinte (taille, date à la seconde) désigne un seul titre sans fichier, de toute source
  (`_faire_suivre` : la ligne et les playlists suivent, titre et série relus, fiche automatique redemandée si le nom a changé) ;
  3) disparus masqués, sauf si plus de la moitié de la source (et au moins 10 titres) manque : `introuvables` dans `dossiers()`,
  bouton « Masquer ces titres » dans Réglages > Sources (`confirmerRetrait`) ; 4) oubli après `OUBLI_APRES_S`.
  `_reporter_historique` : fichier passé dans une autre source parcourue la première (rangé comme nouveau, puis fusionné).
- Une playlist réécrite garde ses titres masqués, en fin de liste.
- LIMITE : la reconnaissance d'un renommage demande que la taille ait été relevée AVANT (un passage de la 0.15 sur la source).
  Un renommage fait avant ce premier passage donne des titres neufs, et les anciens sont masqués (ou signalés si massif).
- Vérifié : `essais\test_disparus.py` (19 contrôles : disparu, revenu, dossier injoignable, renommé, déplacé entre sources,
  disparition massive et confirmation, oubli) ; les neuf essais passent ; Mire sur une copie de la base des classiques (NAS) :
  530 tailles relevées au premier passage, aucun faux absent.
- Vérifié ensuite (2026-12-13) : ligne « N introuvables » et bouton « Masquer ces titres » à l'écran (24 faux films, 14 supprimés) ;
  sous-dossier aux droits retirés (relevé incomplet, rien masqué) ; sur le NAS, en lecture seule : 530 empreintes identiques à la
  base, aucune en double. Rappel : le garde-fou ne joue qu'à partir de 10 titres disparus.
- Renommage réel sur le NAS vérifié (2026-12-13) : après le rangement Plex des classiques, Mire relancée sur la copie de la base
  a suivi 121 fichiers renommés, aucun masqué, aucune ligne neuve, historique gardé.
- NON VÉRIFIÉ : Mac (un appel de plus par fichier, coût sur un gros NAS à mesurer).
- Rappel (décision du 2026-12-12) : le gros chantier du moteur est la libmpv LGPL à compiler avant la première diffusion.
- Suite : saut des génériques, build Mac, télécommande hors de la grille, `DESIGN.md`, puis avant diffusion (libmpv LGPL, licences, INPI, TMDB).

## 0.16.0 (2026-12-13) : passer le générique

- Choix de Cédric : repérage par les chapitres du fichier, sinon par un repère marqué une fois pour la saison ; un bouton
  « Passer le générique », rien ne saute tout seul.
- `generiques.py` (logique pure) : `depuis_chapitres` retient un chapitre nommé Opening, Intro, OP, ou Générique/Credits sans mot de
  fin, commençant dans la première moitié et durant de 15 s à 4 min.
- `lecteur.py` : observe `chapter-list`, propriété `generiqueDuFichier` ({debut, fin} ou vide).
- `bibliotheque.py` : table `generiques` (serie, saison, debut, fin) ; `generique(chemin)`, `marquerGenerique` (refuse hors
  15 s à 4 min et hors épisode), `oublierGenerique` ; `infos` rend aussi `serie` et `saison`.
- `Principal.qml` : le repère de saison l'emporte sur les chapitres ; bouton « Passer le générique » en bas à droite, visible même
  habillage effacé, touche Entrée ; dans la barre d'un épisode, un bouton à trois temps « Générique : début », « Générique : fin »,
  « Oublier le générique », avec un message de confirmation.
- Vérifié : `essais\test_generiques.py` (21 contrôles), les dix essais passent ; à l'écran sur deux épisodes fabriqués par ffmpeg :
  bouton sur le chapitre « Opening », Entrée saute à sa fin, marquage sur l'épisode 2, repère appliqué à l'épisode 1.
- NON VÉRIFIÉ : mode canapé, vraie série du NAS, largeur de la barre avec de longs libellés de pistes, Mac.
- Limites : repère faux si le générique change de place d'un épisode à l'autre ; les repères ne sont pas synchronisés entre postes.
- Idée retenue pour la suite (question de Cédric sur Plex) : détection automatique par empreinte sonore commune aux épisodes
  d'une saison (comme Plex et l'extension Intro Skipper de Jellyfin), à ranger dans la même table. À vérifier d'abord : mpv
  peut-il sortir le son du début d'un épisode sans outil de plus.
- Suite : détection automatique des génériques (essai), build Mac, télécommande hors de la grille, `DESIGN.md`, puis avant
  diffusion (libmpv LGPL, licences, INPI, TMDB).

## Essai du 2026-12-13 : détection automatique des génériques par le son (prototype, pas dans l'appli)

- `essais\prototypes\generique_sonore.py <dossier de travail> <épisodes...>`. mpv seul suffit, aucun outil de plus : une instance
  sans image (`ao=pcm`, `end=600`) écrit l'enveloppe de 8 bandes de fréquences (graphe lavfi, un canal par bande, 1000 Hz) ;
  7 bits par dixième de seconde ; deux épisodes comparés à tous les décalages par XOR de grands entiers, puis recherche du plus
  long passage où 75 % des bits coïncident sur 4 s glissantes. Python pur, pas de numpy.
- Mesures sur le NAS : extraction 2,4 à 4,8 s par épisode (10 premières minutes), empreinte 0,2 s, comparaison instantanée.
- Série animée, épisodes 3 à 5 : générique de 91,5 s trouvé à 2:03, 0:44 et 0:27 selon l'épisode (place variable : le repère manuel
  de saison y serait faux), bornes cohérentes à 0,7 s près entre paires ; début réel 2:04,5 d'après le chapitre du fichier, soit
  environ 1 s d'avance. L'épisode 2 ne partage que 23 s avec un autre ; l'épisode 1 rien (pas de générique, probablement).
- Série à carton-titre de quelques secondes : rien trouvé, aucun faux positif (gain 450 bits contre 2500).
- Reste à faire pour l'intégrer : repère par ÉPISODE dans la table `generiques` (aujourd'hui par saison), consensus entre plusieurs
  épisodes voisins, tâche de fond après la sonde (une saison à la fois, NAS allumé), retrait d'une seconde de marge au début,
  réglage pour couper l'analyse, essai sur davantage de séries, Mac.

## 0.17.0 (2026-12-13) : génériques trouvés par le son

- `generiques.py` : `graphe_enveloppe`, `empreinte_du_son`, `passage_commun`, `par_consensus`. Consensus : chaque épisode est comparé à
  ses 12 plus proches voisins ; il faut 2 comparaisons d'accord (à 3 s près) dès 3 épisodes ; 1 s de marge au début ; second temps :
  un épisode sans résultat, ou au résultat trop court, reçoit le passage qui a la durée médiane du générique de la saison.
  `ecoute.py` : `empreinte_sonore` (mpv seul, `ao=pcm`, 10 premières minutes).
- `bibliotheque.py` : table `ecoutes` (chemin, empreinte, debut, fin, origine son/manuel/refus) ; `_lancer_ecoute` après chaque
  parcours, fil `_ecouter` (une saison à la fois, saisons d'au moins 2 épisodes), `_noter_ecoute` ; `generiqueEpisode`,
  `episodesAEcouter` ; `marquerGenerique` note aussi l'épisode ; `oublierGenerique` pose un refus. Un fichier injoignable n'est pas
  noté (réécouté plus tard). Réglage `generiques_auto` (Réglages > Lecture, « Chercher les génériques »), branché dans `lancer.py`.
- Ordre appliqué par `Principal.qml` : noté pour l'épisode (manuel ou son), puis chapitres, puis repère de saison.
- Barre de lecture : `Bouton.largeurMax` coupe les libellés de pistes trop longs ; quand la place manque (mode canapé à 1440,
  fenêtre étroite), les commandes de droite passent sur une seconde ligne (`barreLecture.serree`) ; bouton du générique, bandeau
  de chaîne et volet se placent d'après la hauteur réelle de la barre.
- Vérifié : les dix essais passent (`test_generiques.py` : chapitres, consensus sur empreintes fabriquées, table des écoutes).
  Série animée du NAS, 13 épisodes : écoute complète en 50 s, consensus en 2,4 s, 11 génériques de 90 s environ à des places
  différentes, 2 épisodes sans rien (non regardés). Dans l'appli, épisode 3 : bouton à 2:33, Entrée amène à 3:36, l'épisode
  reprend. Barre vue en bureau et en canapé avec des libellés très longs, et sur un vrai fichier à 12 pistes son.
- NON VÉRIFIÉ : justesse image par image des 11 bornes (une seule comparée à un chapitre, 1 s d'écart avant la marge) ; séries à
  épisodes de moins de 10 minutes ; saisons très longues (consensus en N x 12 comparaisons) ; écoute pendant une lecture ; Mac.
- Limites connues : des fichiers au son identique de bout en bout (doublons, fichiers d'essai) peuvent donner un faux générique ;
  `episodesAEcouter` n'est pas affiché dans les Réglages ; une saison déjà écoutée n'est recalculée que si un épisode arrive.
- Suite : build Windows de contrôle et build Mac (sur accord), télécommande hors de la grille, finitions, puis avant diffusion
  (libmpv LGPL, licences, INPI, TMDB). Une session de planification est ouverte à part (feuille de route à venir).

## 0.17.1 (2026-12-13) : l'avancement de l'écoute dans les Réglages

- **Réglages > Lecture > « Chercher les génériques »** : l'aide de la ligne se termine par l'état de l'écoute. Trois textes : « Écoute en cours : encore N épisodes. », « Encore N épisodes à écouter, à la prochaine actualisation. », « Tous les épisodes ont été écoutés. ». Rien n'est ajouté quand le réglage est sur Non.
- `bibliotheque.py` : signal public `ecouteChanged` (émis au départ de l'écoute, après chaque saison notée et à la fin), slot `ecouteEnCours()`. `episodesAEcouter()` ne compte plus les épisodes seuls dans leur saison : ils ne sont jamais écoutés, le compteur ne serait jamais retombé à zéro.
- `PageReglages.qml` : propriété `etatEcoute`, relue sur `ecouteChanged` et à chaque changement de réglage.
- **Vérifié à l'écran** sur la série du NAS (13 épisodes, table `ecoutes` vidée dans une copie de la base) : « encore 13 épisodes » pendant l'écoute, puis « Tous les épisodes ont été écoutés. » sans quitter la page. Écoute complète en 78 s cette fois (50 s la première), 11 génériques sur 13 comme avant. Les dix essais passent (`test_reglages` a échoué une fois puis réussi deux fois sans changement : essai instable déjà connu).
- **Limites** : le compteur descend par saison entière, pas épisode par épisode (les empreintes sont notées en fin de saison ; une écoute interrompue repart donc de zéro pour la saison en cours). Un épisode marqué ou refusé à la main avant d'avoir été écouté garde une empreinte vide : il n'est jamais écouté et ne sert pas de voisin aux autres. Sur une bibliothèque sans série, le texte dit quand même « Tous les épisodes ont été écoutés. ».

## 0.17.2 (2026-12-13) : écoute notée épisode par épisode

- **Chaque empreinte est notée dès que l'épisode est écouté** (signal `_episode_ecoute`, slot `_noter_empreinte`) : une écoute interrompue ne perd plus rien, et le compteur des Réglages descend épisode par épisode. `_saison_ecoutee` ne porte plus que les génériques trouvés.
- **« Pas encore écouté » et « écouté sans rien donner » sont distingués** : empreinte vide dans le premier cas (c'est celle d'un épisode marqué ou refusé à la main), `EMPREINTE_SANS_SON` (un octet nul) dans le second. Un épisode marqué à la main est donc écouté lui aussi et sert de voisin aux autres. Les lignes à empreinte vide d'une base 0.17.0 ou 0.17.1 sont réécoutées une fois.
- **Sans saison d'au moins deux épisodes**, les Réglages ne disent plus rien de l'écoute (slot `episodesDeSaisons()`).
- **Vérifié** sur la série du NAS : arrêt à 30 s, 7 empreintes gardées, « encore 6 épisodes » à l'écran ; relance, 13 empreintes et 11 génériques, « Tous les épisodes ont été écoutés. ». Les dix essais passent.

## 0.18.0 (2026-12-13) : les barres de mire s'animent quand Mire travaille

Demande de Cédric, piste A retenue parmi trois (barres du titre, ligne d'état en bas, signe sur les cartes).

- **Barres sous le titre « Mire »** (colonne de gauche) : une vague d'ombre les parcourt tant qu'un travail de fond tourne. Au survol, ou après un clic sur le titre, une étiquette dit lequel : « Lecture des dossiers », « Images et durées : encore N fichiers », « Écoute des génériques : encore N épisodes », « Fiches en ligne : encore N titres ». Au repos, barres fixes et pas d'étiquette.
- `bibliotheque.py` : signal `activiteChanged`, slot `activite()` (premier travail en cours : parcours, puis sondes, puis écoute), drapeau `_sonde_occupee`. `Barres.qml` : propriété `enTravail` (`pasVague`, `creuxVague`). `Principal.qml` : propriété `activite` de la fenêtre (bibliothèque, puis `fiches.restant()`), conteneur `barresTitre`.
- **Vérifié à l'écran** pendant une écoute sur la série du NAS : barre assombrie par la vague, étiquette « Écoute des génériques : encore 9 épisodes » après un clic ; une fois l'écoute finie, barres pleines et pas d'étiquette. Les dix essais passent.
- **Non vérifié** : le mouvement lui-même (captures fixes seulement), les textes du parcours, des sondes et des fiches à l'écran, le mode canapé.
- **Limites** : les barres font 3 pixels de haut, le signe est discret. En mode canapé, sans souris, l'étiquette n'est pas atteignable (le détail de l'écoute reste dans Réglages > Lecture). L'étiquette recouvre « Accueil » le temps du survol.
- **Erreur à ne pas refaire** : `git add -A` a embarqué en 0.17.2 `FEUILLE_DE_ROUTE.md` et `maquette/telephone.html`, écrits par la session de planification. Ajouter les fichiers par leur nom quand une autre session travaille dans le dossier.

## 0.18.1 (2026-12-13) : vérifications en retard, un blocage corrigé

Vérifications demandées par Cédric avant de reprendre le plan (`FEUILLE_DE_ROUTE.md`, écrit par la session de planification, pas encore commité).

- **Blocage corrigé (`lancer.py`)** : avec les barres animées, cliquer sur « Canapé » pendant un travail de fond figeait l'appli (4 fois sur 4 avec une animation par barre, 1 sur 5 avec une seule). Cause : `frameSwapped` appelait du Python depuis le fil de rendu à chaque image, pendant que le fil principal attendait ce fil en tenant le verrou de Python. La connexion n'existe plus que pendant une lecture (`suivre_lecture`, sur `lecteur.cheminChanged`). Après correctif : 12 passages sur 12, et la lecture vidéo fonctionne toujours. **À retenir : aucune animation infinie hors lecture ne posait ce problème avant la 0.18.0 ; pendant une lecture, la connexion est toujours là.**
- **`Barres.qml`** : une seule animation (`phase`) dont chaque barre déduit son opacité, au lieu de sept.
- **Bornes des génériques** contrôlées par le son sur les 11 épisodes (recalage au dixième de seconde sur trois autres épisodes) : débuts justes à une seconde près ; fins de 0 à 2 s trop tard, d'où `MARGE_FIN_S = 1.0`. Les génériques déjà notés dans une base gardent l'ancienne fin jusqu'à la prochaine écoute de leur saison.
- **Doublons** : deux fichiers identiques de moins de 4 minutes donnaient un faux générique ; `PART_DOUBLON = 0.8` écarte un passage commun qui couvre presque tout le son. Essai ajouté.
- **Épisodes courts** (4 épisodes fabriqués de 3 min 20, générique de 40 s à des places différentes) : trouvés tous les quatre, à une seconde près.
- **Saison longue** : consensus sur 104 empreintes en 28 s de calcul (13 épisodes : 6 s), 88 trouvés. Calcul en fil de fond, fluidité de l'interface pendant ce temps non mesurée.
- **Écoute pendant une lecture** : l'épisode joue, l'écoute va au bout (11 sur 13) et le bouton « Passer le générique » apparaît en cours de lecture.
- **Barres** : mouvement vu sur deux captures à 350 ms d'écart, mode canapé vu, textes « Lecture des dossiers » et « Images et durées » contrôlés par l'essai automatique. Les dix essais passent.
- **Toujours pas vérifié** : le Mac ; le texte « Fiches en ligne » à l'écran ; le rythme de la vague à l'œil (à juger par Cédric).

## Feuille de route (2026-12-13)

`FEUILLE_DE_ROUTE.md`, à la racine, donne l'ordre de la suite, arrêté avec Cédric : B1 (tout à la télécommande), C1 (vraie date et « moments »), B2 (télécommande sur téléphone), C2, C3, B3, C4, puis le serveur léger en lot 8. Maquettes validées : frise des vidéos perso (`maquette/index.html`) et télécommande (`maquette/telephone.html`). Le point 1 de la feuille (0.17) est fait ; les builds attendent l'accord de Cédric.

## B1, tout à la télécommande : règle de focus (validée par Cédric le 2026-12-13)

**La règle ne vaut qu'en mode canapé** (`Jetons.canape`). En mode bureau, rien ne change : souris, Tab, raccourcis actuels.
Une télécommande est vue comme un clavier réduit aux quatre flèches, Entrée, Retour (Échap ou Retour arrière) et Menu (touche Menu ou M).

- **Partout** : les flèches déplacent le focus, toujours visible (cadre « crête ») ; Entrée active ; Retour remonte d'un cran (volet, fiche, page d'une série, contenu vers la colonne) et ne quitte jamais l'appli ; Menu ouvre le menu du titre en focus.
- **Bibliothèque** : au démarrage, focus sur le rayon courant de la colonne. Dans la colonne, haut et bas changent d'entrée, droite entre dans le contenu. Dans le contenu, gauche depuis le bord ramène à la colonne, haut depuis la première ligne mène aux boutons du haut. Fiche, « Sans fiche », page d'une série, Réglages : flèches d'un bouton à l'autre ; dans les Réglages, gauche et droite changent la valeur de la ligne.
- **Lecteur** : habillage masqué, Entrée fait lecture/pause, gauche et droite sautent, haut ou bas affichent la barre (ou zappent sur une chaîne). Barre affichée, les flèches parcourent ses boutons, Entrée active, Retour la masque. Retour, barre masquée, affiche la barre avec le focus sur « Retour » ; un second appui arrête. Entrée passe le générique.
- **Hors lot** : saisie de texte (couverte par B2, le téléphone), volume (aucune commande n'existe, à ajouter à part), réordonnancement d'une playlist au glisser.

État du code avant B1 (relevé par lecture, 2026-12-13) : seule la page Chaînes est pilotable aux flèches ; rien n'a le focus au démarrage ; pas de touche Menu ; Retour ne fait rien hors fiche, « Sans fiche » et lecteur ; lecture/pause seulement à Espace ; les Shortcut gauche/droite et Espace restent actifs quand le volet « Image et son » est ouvert (conflit probable avec les curseurs, non vérifié).

## 0.19.0 (2026-12-13) : B1, première tranche (colonne, grille, Retour)

En mode canapé seulement ; le mode bureau est inchangé (vérifié : aucun focus posé, aucune touche prise).

- **Fait** (`Principal.qml`, fonctions `entreesRail`, `focusRail`, `toucheRail`, `entrerContenu`, `retour`) : au passage en canapé le focus se pose sur l'entrée de la vue affichée ; haut et bas parcourent la colonne (rayons, Chaînes, Réglages), Entrée ouvre, droite entre dans le contenu (grille d'un rayon, listes de l'accueil, grille des chaînes par `pageChaines.entrerGrille()`) ; gauche depuis la première colonne ramène à la colonne ; haut et bas passent d'une liste de l'accueil à l'autre ; Retour (Échap ou Retour arrière) ramène de la page d'une série à la liste des séries, focus sur la série quittée (`rangSerieOuverte`), puis du contenu à la colonne. À l'ouverture d'une série, le focus se pose sur le premier épisode.
- **Piège rencontré** : une grille qui n'a rien de sélectionné (`currentIndex` à -1, ou resté au-delà de la fin après un rechargement) avale le premier appui ; `entrerContenu` remet la sélection à 0. Après un rechargement du modèle, passer par `Qt.callLater`.
- **Vérifié à l'écran** par touches simulées (`MIRE_GESTES`, `touche:Up|Down|Left|Right|Return|Backspace|Escape`) : colonne, entrée dans la grille Films, ouverture d'une série et retour, accueil et retour à la colonne, fiche ouverte puis fermée. Les dix essais passent.
- **Reste pour B1** : boutons du haut (Bureau, Canapé, « Ajouter un dossier », « Toutes les séries », « N sans fiche »), en-tête d'une série (« Ce n'est pas la bonne série »), fiche et choix de fiche, « Sans fiche », Réglages (sommaire, lignes, gauche et droite sur une valeur), Playlists, sortie de la page Chaînes vers la colonne, lecteur (Entrée pour lecture/pause, barre, Retour en deux temps, volet), touche Menu. Le mode canapé n'est pas gardé d'un lancement à l'autre : le focus de départ n'a donc pas été vu en vrai, ni avec l'animation d'ouverture.
- **Défaut vu en passant, non corrigé** : en mode canapé, sur la page d'une série au titre long, le bouton « Toutes les séries » recouvre le titre.

## 0.19.1 (2026-12-13) : B1, deuxième tranche (mode gardé, boutons du haut, lecteur)

- **Mode canapé gardé d'un lancement à l'autre** : réglage général `canape` (oui | non), écrit à chaque bascule, relu au démarrage ; le focus se pose alors sur la colonne. Vu à l'écran.
- **Boutons du haut** (`toucheVoisins`, voisins déclarés bouton par bouton) : haut depuis la première ligne de la grille mène à « Ajouter un dossier » ou « Toutes les séries », gauche à « N sans fiche », haut à Canapé puis Bureau, bas revient à la grille. Sur la page d'une série, haut depuis les épisodes mène à « Ce n'est pas la bonne série » (`boutonSerie()`, alias `boutonAutreSerie` de l'en-tête).
- **Titre du rayon** borné avant les boutons (il passait sous « Toutes les séries » en canapé).
- **Lecteur** (`boutonsBarre`, `prendreBarre`, `focusBarre`, `retourLecteur`, `habillage.barreEnMain`, `telecommandeSurBarre`) : barre rangée, Entrée fait pause ou lecture, gauche et droite sautent, haut ou bas appellent la barre (sur une chaîne ils zappent toujours) ; barre en main, gauche et droite parcourent ses boutons, haut va à « Retour », bas à lecture/pause, Entrée active, et la barre reste 8 s au lieu de 3 ; Retour appelle la barre avec le focus sur « Retour », un second appui arrête, et ailleurs dans la barre il la range ; Retour ferme d'abord le volet « Image et son ». À l'arrêt, le focus retourne à la bibliothèque. En mode bureau, Échap arrête comme avant.
- **Vérifié à l'écran** par touches simulées : démarrage en canapé, boutons du haut, page d'une série, pause à Entrée, barre et ses boutons, Retour une fois puis deux. Les dix essais passent.
- **Blocage intermittent : c'était le banc d'essai (établi le 2026-12-13, voir 0.21.0)**, pas l'appli.
- **Reste pour B1** : fiche et choix de fiche (après l'arrêt d'une lecture, le focus n'est pas remis sur « Lire »), « Sans fiche », Réglages, Playlists, sortie de la page Chaînes vers la colonne, intérieur du volet « Image et son », touche Menu, Retour arrière sur la fiche et « Sans fiche ». Aucun essai avec une vraie télécommande.

## 0.20.0 (2026-12-13) : B1 terminé au clavier (fiche, « Sans fiche », Réglages, Playlists, volet, Menu)

- **Navigation par voisinage** (`toucheSpatiale`, `atteignables`, `premierFocus`, `prendreFocus`, `montrerEntier`, `poidsTravers` dans `Principal.qml`) : pour les pages faites de boutons, la flèche mène à l'élément atteignable (`activeFocusOnTab`) le plus proche dans sa direction, un écart de travers coûtant triple. Aucun voisin à déclarer : un bouton ajouté à ces pages est atteint d'office. La page défile pour montrer l'élément qui reçoit le focus. Gauche sans voisin rend le focus à la colonne.
- **Branchée sur** : la fiche d'un titre (choix de fiche compris), « Sans fiche » (focus posé à l'ouverture), les Réglages et les Playlists (droite depuis la colonne y entre), le volet « Image et son » du lecteur (focus posé à l'ouverture ; gauche et droite n'y sautent plus dans le film en canapé).
- **Chaînes** : gauche depuis le bord de la grille ou depuis « Regarder maintenant » rend le focus à la colonne (signal `sortirAGauche`).
- **Retour arrière** ferme la fiche et « Sans fiche » en canapé. Après une lecture lancée d'une fiche, le focus revient sur « Lire » (`reprendreFocus`).
- **Touche Menu ou M**, focus sur une carte de la grille : ouvre le menu de la carte (ajout à une playlist).
- **Lignes de playlist** atteignables, Entrée ouvre la playlist.
- **Vérifié à l'écran** par touches simulées, mode canapé : fiche (jusqu'à « Ce n'est pas le bon film », page défilée), retour à la colonne, Réglages, Playlists (champ puis « Créer la playlist »), « Sans fiche », volet du lecteur, menu ouvert puis refermé par Échap avec focus rendu, sortie des Chaînes. Les dix essais passent.
- **Non vérifié** : lignes de playlist (la base d'essai n'en a aucune), choix d'une proposition dans la fiche, curseurs du volet, vraie télécommande, Mac.
- **À décider (conception)** : dans Réglages, « Retirer » une source agit sans confirmation ; à la télécommande, droite depuis le sommaire y mène. Proposer une confirmation.
- **Touche M** : si le champ de recherche a le focus, le raccourci est inactif (il exige le focus sur la grille).

## 0.20.1 (2026-12-13) : retrait d'une source en deux temps

- Réglages, Sources : « Retirer » devient « Confirmer » au premier appui (bouton plein), et ne retire qu'au second. La demande retombe au bout de 6 s (`delaiConfirmationMs`) ou dès que le focus quitte le bouton. Vérifié à l'écran : premier appui, oubli après le délai, retrait confirmé sur une copie des données d'essai. Les dix essais passent.
- **Suite** : C1 de `FEUILLE_DE_ROUTE.md` (vraie date et « moments » du rayon Vidéos perso).

## 0.21.0 (2026-12-13) : C1, date de tournage et frise des vidéos perso

- **Date de tournage** (`dates.py`, écrit par un exécutant Sonnet et relu, `essais/test_dates.py`, 47 contrôles) : métadonnées du fichier (`com.apple.quicktime.creationdate`, `creation_time`, `date_recorded`, `date`), sinon nom du fichier (`VID_20231225_143012`, `PXL_…`, `2023-12-25 14.30.12`, `25-12-2023`…), sinon date du fichier. Refus avant 1990 et au-delà de demain. Colonnes `tournage` et `tournage_origine` (interne | nom | fichier). La sonde lit la propriété `metadata` de libmpv (`_tournage_lu`, `_noter_tournage`).
- **Migration** (`_dater_videos_perso`) : à la première ouverture d'une base d'avant, chaque vidéo perso est datée par son nom ou sa date de fichier, puis repasse à la sonde pour lire la date inscrite dedans. **Compter un fichier ouvert par vidéo perso, une seule fois** (long sur un NAS).
- **Frise** (`moments.py`, `essais/test_moments.py`, 17 contrôles ; `FrisePerso.qml` ; slot `bibliotheque.frisePerso()`) d'après la maquette validée : années, mois le long d'un filet, clips d'un même jour réunis en un moment (mosaïque et compte), moment ouvert sous son mois, « Lire d'une traite », lecture à partir d'un clip, bandeau « Ce jour-là, il y a N ans ». Bascule Frise / Grille gardée (réglage `affichage_perso`). Clips sans date : dernière année « Sans date ».
- **Lecture d'une traite** : `lire(chemins, rang, traite)` et `dUneTraite` ; un moment s'enchaîne jusqu'au bout quel que soit le réglage « Enchaîner », puis la lecture s'arrête.
- **Chaîne « Ce jour-là »** : fondée sur `tournage` (date du fichier à défaut). `ECART_CE_JOUR_LA`, `NOMS_MOIS` et `ecart_au_jour` vivent maintenant dans `moments.py`, les chaînes les importent.
- **Télécommande** : le choix du voisin (`toucheSpatiale`) est refait : coût = 13 × avance² + travers², travers nul pour un élément qui fait face (`poidsAvance`). La frise y est branchée ; haut depuis la première ligne mène à « Frise ». `keyNavigationEnabled: false` sur la liste, sinon elle prend les flèches.
- **Vérifié** : dates sur 18 vidéos fabriquées par ffmpeg (11 par métadonnées, 5 par nom, 1 par date de fichier, heures justes) ; frise, bandeau, moment ouvert, parcours aux flèches, lecture d'une traite (deuxième clip atteint) vus à l'écran ; fiche, Réglages et « Sans fiche » revus après le changement de règle.
- **Non fait dans C1** : nommer un moment, étiqueter (C2), ajouter un moment à une playlist. **Non vérifié** : vraies vidéos de téléphone et de caméra, NAS, Mac, frise de plusieurs milliers de clips.
- **Défaut connu** : en canapé dans une fenêtre de 1440 px, le titre « Vidéos perso » est coupé par les boutons Frise / Grille (à revoir en 1920).
- **Blocage intermittent élucidé** : pile relevée par `faulthandler` pendant un blocage (arrêt d'une lecture, 3 sur 8) : le fil d'interface était dans `QTest.keyClick`, appelé depuis du Python qui garde son verrou, et le fil de rendu attendait ce verrou dans `RenduMpv.render`. `essais_gestes.py` dépose maintenant ses gestes dans la file d'événements (`postEvent`), comme une vraie touche : 0 blocage sur 20 (dix lectures arrêtées, dix séries de bascules avec lecture et pause). Le lanceur n'a pas changé. Les blocages des 0.18.0 et 0.19.1 avaient très probablement la même cause ; le correctif de la 0.18.1 (signal d'affichage branché pendant la lecture seulement) reste en place, il ne coûte rien.

## 0.22.0 (2026-12-13) : B2, télécommande sur téléphone, première tranche

- **Serveur local** (`telecommande.py`, `http.server` de la bibliothèque standard, dans son fil) : éteint par défaut (réglage `telecommande`), écoute sur l'adresse du poste dans le réseau local, premier port libre de 8765 à 8774. Sert `telephone/page.html`, les deux polices (liste fermée de noms) et l'API : `POST /api/relier` (code), `GET /api/etat`, `POST /api/commande` (jeton en en-tête `Authorization: Bearer`).
- **Appairage** : code à six chiffres affiché dans Réglages, Télécommande, avec l'adresse et un QR code qui porte le code (scanner suffit). Le code change après chaque téléphone relié et après 5 erreurs (`ESSAIS_MAX`). Le téléphone garde un jeton ; Mire n'en garde que l'empreinte SHA-256 dans `telecommande.json` du dossier de données. « Changer le code », « Oublier les téléphones reliés ».
- **Commandes** : les flèches, OK, Retour et Menu deviennent de vraies touches déposées dans la fenêtre (`TOUCHES`), donc toute la navigation B1 sert telle quelle ; une flèche venue du téléphone fait passer en mode canapé. Les autres (`AUTRES_ACTIONS` : accueil, lecture, sauts, son, muet, pistes, générique) sont traitées dans `Principal.qml` (`Connections { target: telecommande }`), qui publie l'état chaque seconde (`publierEtat`).
- **Lecteur** : `changerVolume(pas)`, `basculerMuet()`, propriétés `volume` et `muet` (signal `sonChanged`).
- **Page du téléphone** (`telephone/page.html`, écrite par un exécutant Sonnet d'après `maquette/telephone.html`, vérifiée par moi) : appairage, titre en cours et avancement, « Passer le générique » quand il y a lieu, pavé, sauts, son, pistes. Touches à répétition, vibration, bandeau « Mire ne répond plus ».
- **Dépendance ajoutée : `segno==1.6.6`** (QR code, Python pur, sans dépendance), inscrite dans `requirements.txt`. À embarquer dans les builds.
- **Essais** : `essais/test_telecommande.py` (24 contrôles contre le vrai serveur : fichiers servis, refus sans jeton, codes faux, trop d'essais, code à usage unique, jeton non écrit en clair, commandes, corps illisible ou trop gros, oubli des appareils, port rendu). Geste d'essai `délai:telecommande:action` dans `MIRE_GESTES`.
- **Vérifié à l'écran** : section des Réglages (QR, adresse, code) ; page ouverte dans le navigateur en format téléphone, reliée par l'adresse du QR, trois commandes reçues ; vraie appli pilotée par des actions de télécommande (passage en canapé, frise parcourue, clip lancé, pause).
- **NON vérifié : un vrai téléphone sur le Wi-Fi, et le pare-feu Windows** (le navigateur intégré ne joint pas l'adresse du réseau local ; les essais interrogent le serveur depuis le poste même). Au premier usage Windows peut demander d'autoriser Mire sur le réseau privé : à constater par Cédric. Non vérifié non plus : lecture du QR par un appareil photo, Mac.
- **Reste pour B2** : onglets Chaînes (zapping), Recherche (tapée au téléphone) et « À suivre » de la maquette ; touche « Soirée » ; volume gardé d'une lecture à l'autre ; HTTPS absent (réseau local seulement, dit dans les Réglages).

## 0.23.0 (2026-12-13) : B2, deuxième tranche, Chaînes et Recherche au téléphone

- **Page** (`telephone/page.html`) : barre de trois onglets en bas (Télécommande, Chaînes, Recherche), l'en-tête « en lecture » reste partout. Chaînes : une ligne par chaîne du jour (titre en cours, jauge, « Ensuite »), relâche atténuée, chaîne suivie en clair, un appui zappe. Recherche : champ tapé au téléphone, résultats avec bouton « Lire ». Tout texte reçu est posé par `textContent`.
- **API** : `POST /api/liste` `{"quoi": "chaines"}` ou `{"quoi": "recherche", "texte"}` ; `POST /api/commande` accepte une `valeur` pour `chaine` (numéro) et `lire` (chemin rendu par la recherche, vérifié par `bibliotheque.infos` avant lecture) ; `/api/etat` porte `chaine` (0 si aucune).
- **Fils** : la base n'est lue que par le fil d'interface. `Telecommande.demander` émet un signal et attend au plus `DELAI_REPONSE_S` (3 s) ; le fil d'interface n'attend jamais le serveur. Les listes sont dressées par `chaines_pour_telephone` et `resultats_pour_telephone` (dans `telecommande.py`, branchées par `lancer.py` dans `telecommande.fournisseurs`). `Bibliotheque.trouver(texte, limite)` ajouté.
- **Essais** : `test_telecommande.py` passe à 29 contrôles (valeur, valeur démesurée, liste sans jeton, liste inconnue, liste rendue). Geste d'essai `délai:telecommande:action=valeur`.
- **Vérifié** : les deux onglets dans le navigateur en format téléphone contre les vraies listes des données d'essai (13 chaînes dont une en relâche, recherche « lieues », « Lire » et choix d'une chaîne reçus par le serveur, chaîne suivie marquée) ; vraie appli : chaîne 2 lancée, passage à la 1, numéro et chemin inconnus ignorés.
- **Toujours NON vérifié** : vrai téléphone, pare-feu Windows, QR lu par un appareil photo, Mac.
- **Reste pour B2** : onglet « À suivre » et bouton « + » (file d'attente), touche « Soirée ». Défaut connu : serveur éteint, la page ouverte réessaie chaque seconde sans ralentir.

## 0.24.0 (2026-12-13) : C2, étiquettes libres, et deux défauts corrigés

- **Défauts corrigés** : la page du téléphone espace ses essais quand Mire ne répond plus (1 s, 2 s, 4 s… plafond 15 s, `attenteAvantRelecture`) ; en mode canapé le titre du rayon rétrécit au lieu d'être coupé (`fontSizeMode: Text.HorizontalFit` sur `titreRayon`).
- **Étiquettes** (`etiquettes.py`, sans Qt) : table `etiquettes (chemin, nom COLLATE NOCASE, modifie, retiree)`. Libres, sans type (personne, lieu, occasion : c'est le mot qui le dit). Une étiquette retirée reste en base, marquée `retiree` avec sa date : la synchronisation en a besoin pour savoir quel poste a eu le dernier mot. Nom resserré et borné à 40 caractères ; « famille » et « Famille » sont la même. Tri sans accents fait en Python (SQLite ne trie que l'ASCII).
- **Bibliothèque** : slots `etiquettesPerso()`, `etiquettesDe(chemins)` (portée « toutes », « partie », « aucune »), `etiqueter(chemins, nom, poser)`, `filtreSansEtiquette()`, signal `etiquettesChanged` ; `frisePerso(filtre)` prend maintenant un filtre ; chaque clip et chaque moment portent `etiquettes`. La recherche (grille et téléphone) trouve aussi par étiquette (`PAR_ETIQUETTE`).
- **Synchronisation** : clé `etiquettes` ajoutée à l'état déposé (`[clé portable, nom, date, retirée]`), le geste le plus récent gagne. `FORMAT` reste 1 : un poste plus ancien ignore la clé, un poste récent accepte son absence.
- **Interface** : `VoletEtiquettes.qml` (Popup : étiquettes connues à cocher, champ « Nouvelle étiquette », tout est écrit aussitôt). Ouvert par clic droit ou touche Menu/M sur un moment ou un clip de la frise, par le bouton « Étiquettes » d'un moment ouvert, et par « Étiquettes… » du menu d'une carte (grille). Frise : barre de filtres « Toutes / chaque étiquette / Sans étiquette » (absente tant qu'aucune étiquette n'existe), étiquettes dans les légendes.
- **Essais** : `essais/test_etiquettes.py` (21 contrôles, dont l'échange entre deux postes et les lignes abîmées). Gestes d'essai ajoutés : `clicdroit:x,y`, `texte:mot`, `photo:nom` (toute la fenêtre, volets compris, par `grabWindow` ; pas pendant une lecture).
- **Vérifié à l'écran** (18 vidéos fabriquées) : volet en bureau et en canapé, étiquette créée au clavier sur un moment de 4 vidéos et sur une vidéo seule, retirée et posée à la télécommande (focus gardé), Retour ferme et rend le focus à la carte, filtre « vacances », légendes, recherche par étiquette (par `trouver`).
- **NON vérifié** : synchronisation des étiquettes entre deux vrais postes (seulement l'essai automatique), « Étiquettes… » du menu de la grille, filtre « Sans étiquette » à l'écran, barre de filtres avec des dizaines d'étiquettes, Mac.
- **Pas fait dans C2** : étiqueter une sélection libre de vidéos de jours différents (aujourd'hui : un clip ou un moment), renommer ou fusionner une étiquette, filtres dans la grille, étiquettes dans la fiche des films, lieu tiré du GPS.

## 0.25.0 (2026-12-13) : C3, playlists par règles

- **Demandes de Cédric notées dans `FEUILLE_DE_ROUTE.md` (section 4 bis)** : builds à la fin pour Windows, Mac, Linux et Android (Android à étudier avant de promettre), jaquettes pour la musique, radios.
- **Moteur** (`regles.py`, sans base ni Qt) : une règle est un dictionnaire de cinq critères, tous à satisfaire : `rayon`, `vu` (non vu, commencé, déjà vu), `duree` (moins de 10 min, 30 min, 1 h 30, plus de 1 h 30), `ajoute` (30 jours, un an), `etiquette` (un nom, ou aucune). Premier choix de chaque critère : « peu importe ». `lire` / `ecrire` (JSON), `phrase`, `suivante` (un appui fait défiler les choix), `choisir` (les derniers ajoutés d'abord). Une durée pas encore mesurée écarte le titre dès que la durée compte.
- **Base** : colonne `playlists.regle` (vide = playlist manuelle). Une playlist par règles n'a pas d'éléments rangés : elle est recomposée à chaque ouverture et à chaque chargement de la liste. `Bibliotheque` : `creerPlaylistParRegles`, `phrasePlaylist`, `changerRegle`, `chemins_de_playlist` (manuelle ou par règles) ; ajouter, déplacer et retirer sont refusés sur une playlist par règles ; rôle `parRegles` du modèle des playlists.
- **Chaînes** : `_lire_base` passe par `chemins_de_playlist`, donc une playlist par règles devient une chaîne aux mêmes conditions qu'une manuelle. Export `.m3u8` idem.
- **Synchronisation** : la règle voyage avec la playlist (clé `regle`), chaque poste la compose avec ses fichiers.
- **Interface** (vue Playlists) : bouton « Créer une playlist par règles » ; sous le titre, la phrase « Dans [..] tout ce qui est [..] dure [..] a été ajouté [..] et porte [..] », chaque partie encadrée passe au choix suivant d'un appui (souris ou Entrée, focus gardé) ; « Par règles · N éléments » dans la liste ; boutons Monter, Descendre, Retirer cachés ; ces playlists sont absentes du menu « Ajouter à » et du volet de dépôt.
- **Essais** : `essais/test_regles.py` (20 contrôles). Le script d'essai à l'écran `essai2.ps1` du dossier temporaire avait disparu : réécrit (mêmes paramètres).
- **Vérifié à l'écran** (18 vidéos fabriquées) : création, phrase, liste recomposée (durée puis étiquette : 18 titres puis 5), défilement d'une partie à la télécommande avec focus gardé, message quand rien ne répond.
- **NON vérifié** : chaîne tirée d'une playlist par règles à l'écran, synchronisation d'une règle entre deux vrais postes, bibliothèque de milliers de titres (la liste des playlists recompose chaque playlist par règles à chaque chargement), Mac.
- **Pas fait dans C3** : critères de genre, d'année et de série ; tri au choix ; choix dans un menu plutôt qu'en défilant ; passer une playlist manuelle en règles et inversement.

## 0.26.0 (2026-12-13) : règles complétées (genre, année, série, ordre) et choix par menu

- `regles.py` : neuf critères. Ajoutés : `genre` (genres des fiches, colonne `genres`), `serie`, `annee` (avant 1970, par décennie, 2020 ou après ; année inconnue écartée), `ordre` (derniers ajoutés, alphabétique, plus anciens, plus courts, au hasard avec un tirage par jour). Critères « libres » (`LIBRES` : genre, série, étiquette) dont les choix viennent de la bibliothèque (`listes_de`). `suivante` remplacée par `choix` et `regler`.
- `Bibliotheque` : `choixRegle(id, critere)` et `reglerPlaylist(id, critere, code)` remplacent `changerRegle`.
- Interface : chaque partie de la phrase ouvre un menu (`menuRegle`, défilant au-delà de 60 % de la hauteur) au lieu de faire défiler les choix ; choix courant en gras ; Retour ferme le menu en mode canapé.
- Essais : `test_regles.py` à 31 contrôles. Vu à l'écran : phrase à neuf parties, menu du rayon, choix au clavier, liste recomposée.
- NON vérifié : menu des genres et des séries sur une vraie bibliothèque (les données d'essai perso n'en ont pas), menu à la télécommande.

## 0.27.0 (2026-12-13) : B3, file « À suivre » et mode Soirée

- **File « À suivre »** (`Principal.qml` : `aSuivre`, `mettreALaSuite`, `monterDansLaSuite`, `retirerDeLaSuite`) : des titres mis de côté pour passer après celui qui joue. Elle ne vit que le temps de la séance (rien en base). `finDeTitre` la sert avant tout le reste, même pendant une chaîne (lire un titre de la file fait quitter la chaîne). Si rien ne joue, « mettre à la suite » lance le titre. Sur le poste : entrée « Mettre à la suite » du menu de la carte (clic droit).
- **Soirée** (`fenetre.soiree`, filtre `soiree` de `reglages_mpv.FILTRES_DIALOGUES` : voix relevées + écarts de volume resserrés ; `MODES_QUI_EGALISENT`) : vaut pour la séance, rien n'est enregistré, le réglage « Dialogues » de chaque titre revient quand on l'éteint.
- **Télécommande** : actions `soiree`, `suite` (valeur = chemin), `suite_monter` et `suite_retirer` (valeur = rang) ; état `soiree` et `aSuivre` ; liste `suite` (`suite_pour_telephone`, `Bibliotheque.decrire_chemins`) ; `Telecommande.publierSuite` / `suite()`.
- **Page du téléphone** (exécutant Sonnet, relue) : touche « Soirée », bouton « + » dans la recherche (coche 1,5 s), quatrième onglet « À suivre (n) » avec ↑ et ×.
- **Essais** : `test_telecommande.py` à 32 contrôles ; `essais_gestes.py` accepte un chemin Windows comme valeur d'un geste.
- **Vérifié** : dans la vraie appli, un titre lu puis deux mis à la suite, le second monté, passent dans le bon ordre, Soirée posée sans refus de mpv ; page en format téléphone contre le vrai serveur (Soirée, « + », file de 3, monter, retirer, compteur de l'onglet).
- **NON vérifié** : l'effet du filtre Soirée à l'oreille, un vrai téléphone, « Mettre à la suite » du menu à l'écran.
- **Pas fait** : aucun bouton ni témoin « Soirée » sur le poste lui-même (seul le téléphone le montre), file invisible sur le poste, file perdue à la fermeture. À proposer à Cédric.

## 0.28.0 (2026-12-13) : Soirée et file « À suivre » sur le poste

- Barre du lecteur (`Principal.qml`) : bouton « Soirée » (plein quand le mode est actif) et bouton « À suivre (n) », présent seulement quand la file n'est pas vide.
- Volet `voletSuite` (à droite de l'image, comme Image et son ; l'un ferme l'autre) : titres numérotés, « Monter » et « Retirer » par ligne ; il se referme quand la file se vide ; Retour le ferme en mode canapé (`retourLecteur`).
- Vu à l'écran : boutons dans la barre, Soirée allumée, volet ouvert, un titre retiré à la souris. NON vérifié : « Monter » à la souris, le volet à la télécommande, une file longue (pas de défilement dans le volet).
- Reste : file perdue à la fermeture de Mire (voulu pour l'instant).

## 0.29.0 (2026-12-13) : C4 extraits, pochettes de la musique, radios

- **Pochettes** (`bibliotheque.py`, `_sonder_en_fond`) : l'image rangée dans un morceau est tirée par la sonde. Sans piste son mpv ne la choisit pas seul : on désigne la piste (`vid=1`, `PISTE_POCHETTE`), puis on revient à `auto` ; un morceau sans pochette refuse aussitôt et la durée est lue comme avant. `_partager_pochette` : dans un même dossier, la pochette d'un morceau sert à ceux qui n'en ont pas. Colonne `sonde` : un morceau passe à 2 (`SONDE_POCHETTE_CHERCHEE`) ; ceux d'avant (1) repassent une fois à la sonde au lancement. L'image du dossier (`cover.jpg`, `folder.jpg`) garde la priorité (`affiche = 1`).
- **Extraits virtuels** : table `extraits` (chemin, debut, fin, cree), `Bibliotheque.noterExtrait / extraits / retirerExtrait`, signal `extraitsChanged`. Lecteur : bouton « Extrait : début » puis « Extrait : fin » (`marquerExtrait`, hors chaîne). Vue Playlists : ligne « Extraits » en tête (clé -1, présente s'il y en a), liste avec « Lire », « Retirer », « Tout lire ». Lecture : `lireExtraits`, `extraitsLus`, `extraitArme` ; la lecture s'arrête à la fin de l'extrait (surveillance de la position), enchaîne sur le suivant, ne laisse aucune trace (ni reprise ni « vu »). Un fichier déplacé emporte ses extraits.
- **Radios** (`radios.py`, objet `radios` offert au QML) : une radio est une ligne de `medias` au rayon Musique, `genre = 'radio'`, dont le chemin est l'adresse du flux (http ou https seulement). Bouton « Ajouter une radio » du rayon Musique, `PanneauRadio.qml` : un champ pour un nom (cherché dans l'annuaire libre Radio Browser, `all.api.radio-browser.info`, sans clé) ou une adresse collée (un second champ demande alors le nom). Radios en tête du rayon, carte carrée, pied « En direct » sans fil ; pas de reprise notée ; exclues des playlists par règles et des chaînes ; « Retirer cette radio » au clic droit. La page Réglages dit que le nom tapé part à Radio Browser.
- **Essais** : `test_radios_extraits.py` (22 contrôles, sans réseau). Vérifié pour de vrai : 4 morceaux fabriqués (MP3 et FLAC, avec et sans image) reçoivent leur pochette ; recherche « fip jazz » dans l'annuaire, ajout, lecture du flux (pied « En direct ») ; extrait marqué dans le lecteur, listé, relu, arrêt à sa fin.
- **NON vérifié** : pochettes sur une vraie discothèque (M4A, OGG, WMA), repassage à la sonde d'une grosse bibliothèque existante (un fichier ouvert par morceau, une seule fois), radio en HLS (`.m3u8`), coupure du flux, panneau radio à la télécommande, extraits de deux passages du même film à la suite, extraits à la télécommande. Un clic simulé sur une carte fige l'outil d'essai (glisser-déposer natif) : les cartes se testent par `MIRE_LIRE=1`.
- **Connu** : un message d'échec d'ouverture ne s'affiche que dans le lecteur vidéo ; pour un morceau ou une radio qui ne s'ouvre pas, rien n'est dit. Avertissement Qt `stackAfter` au lancement (ancien). Extraits et radios ne sont pas synchronisés entre postes.
- **Pas fait** : export d'un extrait en fichier (à étudier : commande `dump-cache` de mpv, sinon ffmpeg), pochettes en ligne (MusicBrainz), titre du morceau en cours d'une radio, logo des stations.
- **Suite décidée par Cédric (2026-12-13)** : enchaîner sans s'arrêter sur stations maison, finitions, serveur léger (lot 8), libmpv LGPL compilée en CI puis banc rejoué, builds (dépôt privé), mentions de licences, puis un **audit complet** (finition, design, fonctionnel) à la place de la préparation de la diffusion. INPI, question à TMDB et dépôt public attendent son feu vert.

## 0.30.0 (2026-12-13) : ce que les morceaux disent d'eux-mêmes

- `appli/mire/morceaux.py` (sans fichier ni réseau, `essais/test_morceaux.py`, 16 contrôles) : `lire_etiquettes(metadonnees)` rend titre, artiste, album, genre, année, piste à partir du dictionnaire de libmpv (clés de casse variable) ; `sous_titre`.
- La sonde les range (`_morceau_lu`, `_noter_morceau`) : le titre du fichier remplace le nom du fichier s'il existe, le sous-titre devient « Artiste · Album » (sinon le dossier), colonnes neuves `artiste`, `album`, `piste` ; le genre va dans `genres`, l'année dans `annee`. La recherche trouve donc par artiste ou album.
- Rayon Musique rangé par artiste, album, piste, puis titre (radios toujours en tête).
- Colonne `sonde` des morceaux : 3 (`SONDE_MORCEAU_LU`) ; ceux d'avant repassent une fois à la sonde.
- Corrigé : le partage de pochette dans un dossier ne s'appuie plus sur le sous-titre ni sur un motif du chemin entier (les chemins rangés mêlent « / » et « \ »).
- Vérifié pour de vrai : MP3, OGG et M4A fabriqués reçoivent titre, artiste, album, genre, année, piste, et la pochette du voisin. NON vérifié : une vraie discothèque (étiquettes mal remplies, compilations), un fichier renommé (il reprend le nom du fichier jusqu'à la prochaine sonde).
- C'est le socle des **stations maison** (à venir) : genres, artistes et décennies sont maintenant en base.

## 0.31.0 (2026-12-13) : stations maison

- `appli/mire/stations.py` (sans fichier ni base, `essais/test_stations.py`, 19 contrôles) : des « radios » qui piochent dans les morceaux rangés. Quatre familles choisies par Cédric : par l'écoute (Jamais entendus, Perdus de vue = pas écoutés depuis un an, Les usés = les 50 plus joués), par genre (14 familles, `GENRES`, reconnues par mots dans le genre du fichier), par ambiance (`AMBIANCES` : Sport, Détente, Concentration, Fête, des réunions de familles de genre, aucune mesure du tempo), par décennie. Une station n'existe qu'à partir de 5 morceaux (`MORCEAUX_MIN`).
- `Bibliotheque` : cartes en tête du rayon Musique (`_stations`, chemin `station:<clé>`, genre `station`), `cheminsStation(carte)` (ordre tiré au sort à chaque ouverture), `cheminsRayon()` ne rend plus que de vrais titres ; colonne `lectures` (écoutes menées au bout, comptées une fois dans `noterPosition`) ; `ajouterAPlaylist` refuse ce qui n'est pas un titre.
- `Principal.qml` : `ouvrirCarte` lit une station ; un titre du rayon est retrouvé par son chemin (la grille porte des cartes qui ne sont pas des titres) ; le menu du clic droit ne s'ouvre pas sur une station.
- Vérifié : cartes à l'écran sur les données d'essai (Jamais entendus, Jazz, Détente, Concentration, Années 1950), morceaux d'une station lus sur la vraie base d'essai, compte des lectures. NON vérifié : le clic sur une carte de station à l'écran (l'outil d'essai fige sur les cartes), une vraie discothèque (genres mal remplis), les stations à la télécommande et sur le téléphone (elles n'y sont pas proposées).
- À régler avec Cédric : la liste des genres et des ambiances (constantes de `stations.py`), le nombre de cartes en tête du rayon sur une grande discothèque (jusqu'à une trentaine).
- `test_telecommande.py` a échoué une fois sur toute la série puis réussi seul (32 sur 32) : essai instable, à ranger avec ceux de la section Finitions.

## 0.32.0 (2026-12-13) : finitions (section 5 de la feuille de route)

- Fermeture propre de mpv : `Principal.qml` (`onClosing`) appelle `lecteur.preparerFermeture()`, le fil de rendu libère le contexte (`liberer_rendu`, branché sur `sceneGraphInvalidated`), puis `mpv.terminate()` sur le fil d'interface et `application.quit()`. Garde-fou de 2 s dans `lancer.py` ; `os._exit` reste en dernière ligne. Vérifié à l'écran, avec et sans lecture, code 0.
- Heures d'antenne de la chaîne Jeunesse (réglage `antenne_jeunesse`, Réglages, Lecture) : hors antenne, la chaîne dit « fin des programmes, reprise à 8 h » et le zapping la saute.
- Réglage « Animation d'ouverture » (`ouverture` : complète, logo fixe, aucune). Chaîne Musique : bandeau « Chaîne 6 · Musique · … », boutons « Chaîne − » et « Chaîne + », `PgUp` / `PgDown`. Le zapping au clavier n'a pas été vu à l'écran (une seule chaîne dans la base d'essai).
- Un seul panneau de choix de fiche (`ChoixFiche.qml`), pour les films comme pour les séries.
- Essais stabilisés : `test_synchro` (vraie course sur le fichier provisoire, verrou `_VERROU_DEPOT` dans `synchro.py`), `test_reglages`, `test_telecommande`.
- Vignettes TS et M2TS : ce n'est pas un défaut de Mire. Les deux échantillons du banc (`cas_15.m2ts`, `cas_17.ts`) n'ont aucune image clé complète ; `vd-lavc-show-all` sort une image grise. Rien changé.

## 0.33.0 (2026-12-13) : serveur léger, première brique (lot 8)

- Le serveur de la télécommande sert aussi la bibliothèque : `appli/mire/partage.py` (rayons, titres, séries, épisodes, clé d'un titre = SHA-1 de son chemin), routes `GET /media/<clé>` (requêtes partielles, 200 / 206 / 416) et `GET /vignette/<clé>` dans `telecommande.py`, témoin `mire_jeton` (HttpOnly, SameSite=Strict) posé par `POST /api/temoin` pour les balises `<video>`, `<audio>`, `<img>`.
- Réglage `partage` (« Regarder sur le téléphone ou la tablette », Réglages, Télécommande), éteint par défaut. Page du téléphone : cinquième onglet « Bibliothèque » (lire ici, reprendre, lire sur le poste, message si le navigateur ne lit pas le format).
- `appli/serveur.py` : Mire sans fenêtre (`--donnees`, `--dossier RAYON=CHEMIN`, `--synchro`, `--hote`), adresse et code d'appairage dans la console. `serveur/` : Dockerfile, docker-compose, LISEZMOI.
- Sous Windows, `allow_reuse_address` laissait deux programmes écouter le même port : désactivé (`_Serveur`).
- Vérifié : `essais/test_partage.py` (33 contrôles), serveur lancé sur des dossiers d'essai, page ouverte dans un navigateur à 375 px (lecture d'un MP4, WMV refusé avec le bon message, positions notées).
- NON vérifié : le conteneur Docker (pas de Docker sur ce poste), un vrai téléphone, la page à 1024 px, la lecture audio et la reprise dans le navigateur, les séries dans l'onglet, `--synchro`, le partage allumé depuis l'appli de bureau, un gros fichier du NAS. L'onglet Télécommande n'a pas d'objet sur un serveur sans lecteur. Les postes Mire ne lisent pas encore la bibliothèque d'un serveur : étage suivant.

## 0.34.0 (2026-12-13) : Linux et Mac, lecteur sans code propre à Windows

- `lecteur.py` : les fonctions OpenGL sont demandées à Qt (`QOpenGLContext.getProcAddress`), plus à WGL. Vérifié en lecture sous Windows.
- `lancer.py` : profil OpenGL « core » 4.1 demandé sous macOS ; `DYLD_FALLBACK_LIBRARY_PATH` pour l'appli Mac compilée.
- `.github/workflows/build.yml` : trois jobs. Windows (installeur Inno Setup, il lui manquait la page du téléphone : ajoutée). Linux (archive `Mire-Linux-x86_64.tar.gz`, libmpv du système, paquet `libmpv2`, non embarquée ; essai de lancement sur écran factice réussi, capture dans l'artefact). Mac (`macos-15`, puce Apple, libmpv et FFmpeg compilés sous LGPL dans le job, `.dmg` non signé ; essai de lancement non bloquant).
- Mac, pièges : `macos-14` n'est plus servi ; mpv sans Swift ne se compile pas (`clipboard-mac.m`) ; mpv avec `-Dcocoa=disabled` se compile mais ne se charge pas (`_cfstr_from_cstr` manquant). Il faut donc Cocoa et Swift. Voir plus bas où en est l'essai de lancement.
- Aucun vrai Mac ni vrai poste Linux n'a lancé ces builds : seuls les essais de lancement de la CI en disent quelque chose. `mouvement_reduit` du Mac et `reseau.py` (montage en invité) restent en TODO.

## 0.35.0 (2026-12-13) : « À propos », audit

- Réglages, « À propos » : version, éditeur, liste des composants et de leurs licences (mpv, FFmpeg, libass, libplacebo, dav1d, Qt et PySide6, python-mpv, segno, certifi, polices, TMDB, Radio Browser), mention LGPL et mention TMDB.
- Audit sur captures de tous les écrans (base : grands classiques du NAS, musique et vidéos perso d'essai). Corrigé : avertissement `stackAfter` à chaque lancement (étiquettes de comparaison), boucle de liaison de `Bouton.qml` (`largeurMax`), page Playlists vide (« Aucune playlist pour l'instant »), chemins des sources montrés comme l'Explorateur, recherche vide (« Tapez un titre… » au lieu de « Aucun titre ne correspond »), durée « 0 min » sur le téléphone, `MIRE_*` vides acceptés par `lancer.py`.
- Relevé, non corrigé (à voir avec Cédric) : deux cartes pour une même série quand les dossiers l'écrivent de deux façons (« La caverne de la rose d or », « La Caverne La Rose … ») ; sous chaque épisode, le nom de la série répété ; titres de films en capitales de nom de fichier (« 20000 Lieues Sous Les Mers ») alors que la fiche TMDB a le bon titre ; `_albums` des chaînes regroupe par « Artiste · Album » (une compilation se disperse) ; blocage de la recherche radio non reproduit ; nombre de cartes de station sur une grande discothèque ; liste des genres et ambiances.
- Non revu à cet audit : le mode Canapé (revu aux lots B1), le clic sur les cartes à l'écran, la télécommande sur un vrai téléphone.

## 0.35.1 et 0.36.0 (2026-12-13) : libmpv LGPL, les trois builds s'ouvrent

- libmpv LGPL pour Windows : workflow `.github/workflows/libmpv.yml` (à lancer à la main, 50 minutes ; MSYS2 UCRT64, FFmpeg n9.0.3 sans `--enable-gpl` ni `--enable-nonfree`, mpv v0.42.0 avec `-Dgpl=false`, sans Lua ni JavaScript). Il sort l'artefact `libmpv-lgpl-windows` : `libmpv-2.dll`, 39 bibliothèques dont elle dépend, `LICENCES.txt` (paquet, version, licence de chacune ; `HAVE_GPL 0`). L'archive est rangée dans la Release privée `libmpv` (`libmpv-lgpl-windows.zip`) ; `build.yml` la télécharge, vérifie son empreinte et l'embarque avec `LICENCES.txt`. L'ancienne `libmpv-2.dll` (shinchiro, GPL) reste dans la Release et dans `banc_qml/libmpv` pour le travail depuis les sources.
- Banc de compatibilité rejoué avec cette bibliothèque : 46 formats sur 46 (`essais/compat_resultats_lgpl.md`), comme avec la GPL. Commande : `MIRE_LIBMPV=<dossier> MIRE_COMPAT_SORTIE=<fichier> python essais/compat_formats.py`. L'appli lancée depuis les sources avec `MIRE_LIBMPV` lit un film et un morceau.
- Ce que la LGPL change : l'option `ytdl` n'existe plus (elle vient des scripts Lua). `reglages_mpv.couper_ytdl` la coupe si elle existe. La sortie Direct3D 9 de mpv disparaît : Mire ne s'en sert pas.
- Mac et Linux : `locale.setlocale(LC_NUMERIC, "C")` après la création de l'application (`lancer.py`, `serveur.py`). Sans cela mpv refuse de démarrer dès que le système n'est pas en anglais ; la CI ne le voyait pas, ses essais de lancement tournent maintenant en `fr_FR.UTF-8`.
- État des builds (run 49125573227, commit de la 0.36.0) : Linux, archive et essai de lancement réussi ; Mac, `.dmg` et essai de lancement réussi (capture de l'accueil dans l'artefact), mais le journal dit « mpv n'a pas pu être arrêté proprement (délai dépassé) » à la fermeture, à regarder sur un vrai Mac ; Windows, installeur de 68 Mo (82 Mo avant), essai de lancement en échec sur la machine de compilation faute d'OpenGL (attendu, non bloquant).
- NON vérifié : l'installeur Windows 0.36.0 sur un vrai poste (la libmpv LGPL n'a été essayée que depuis les sources) ; le `.dmg` sur un vrai Mac (non signé : clic droit, Ouvrir) ; l'archive Linux sur un vrai poste ; la lecture d'un fichier dans les builds Mac et Linux (les essais de la CI n'ouvrent que l'accueil) ; le décodage matériel avec la libmpv LGPL.
- Reste en attente du feu vert de Cédric : INPI, question à TMDB, dépôt public `mire-releases` et jeton. Demande nouvelle : animation au rythme pour les radios (section 7 de la feuille de route), pistes à proposer avant tout code.

## 0.37.0 et 0.38.0 (2026-12-13) : barres des radios, corrections de l'audit, audit de design et de rapidité

- Radios, barres de mire qui battent (choix de Cédric) : `appli/mire/niveaux.py` fabrique un filtre mpv qui accole au son écouté sept canaux (une bande de fréquences par barre), les fait mesurer par `astats` et ne garde que la stéréo : le son sort inchangé, mpv publie les mesures dans `af-metadata/niveaux` (18 par seconde, observées, pas de lecture bloquante). `lecteur.mesurerNiveaux(bool)` pose ou retire le filtre (`af add` / `af remove`, reposé quand les réglages refont la chaîne `af`), propriété `lecteur.niveaux`. `Battement.qml` : égaliseur de sept barres dans le pied, à la place de la pastille. Le bandeau du haut (`Barres.qml`, `niveaux` et `elan`) s'allonge dans la marge. La mesure n'est demandée que pour une radio (elle passe le son en stéréo) ; en pause ou avec « réduire les animations », les barres restent au repos. Vu à l'écran sur une fausse radio servie en local ; pas sur une vraie station.
- Outil d'essai : une `photo` prise pendant une animation peut figer l'appli (la trace montre le fil d'interface dans `essais_gestes.py`, pas dans Mire). `MIRE_TRACE_FIGE=<secondes>` écrit ce que fait chaque fil ; `MIRE_CHRONO=1` écrit les temps de lancement.
- Série écrite de deux façons : `noms.series_a_reunir` (mêmes mots qui comptent ET même dossier deux crans au-dessus), appliqué par `Bibliotheque._reunir_series` au lancement et après chaque parcours ; les épisodes déplacés reprennent la fiche et le générique de la série rejointe. Vérifié sur « La caverne de la rose d'or » : une carte, 5 saisons, 10 épisodes.
- Titre d'un film tiré de sa fiche : colonne `titre_fiche`, vues `lisibles` (titre montré, `titre_fichier` pour celui du nom de fichier) et `presents` (les mêmes, sans les absents). La table `medias` garde le titre du fichier : le suivi des renommages s'en sert. Fiche refusée ou introuvable : le titre du fichier revient. Les fiches rangées avant cette colonne sont redemandées une fois (un appel TMDB par film au prochain lancement). Les séries gardent leur nom de dossier (c'est leur clé).
- Page d'une série : le nom de la série n'est plus répété sous chaque épisode (durée seule).
- Audit de design, d'ergonomie et de rapidité (grille de la skill `impeccable`, 5 dimensions sur 4 points). Accessibilité 2 (focus clavier complet, mais aucune description pour les lecteurs d'écran : ajoutées sur boutons, cartes, choix et rail ; le reste à faire). Rapidité 3 (première image en 1,5 s avec 641 films depuis les sources ; grille virtualisée ; images chargées en fond ; le chargement du QML pèse 0,6 s). Apparence 3 (couleurs dans `Jetons.qml`, quelques valeurs en dur dans l'aperçu des sous-titres). Conformité au poste 3. Adaptation 3 (bureau et canapé ; taille minimale de fenêtre ajoutée : 960 × 600). Total 14 sur 20.
- Propositions à trancher par Cédric (rien d'appliqué) : 1. charger les pages à la demande (Réglages, Chaînes, fiche) pour gagner environ 0,3 s au lancement, au prix d'un découpage de `Principal.qml` ; 2. texte secondaire des cartes de 12 à 13 px en mode bureau ; 3. sous la fiche d'un film, une rangée « Du même réalisateur » ou « Dans le même dossier » (l'écran est à moitié vide) ; 4. une phrase d'explication sur la page Playlists vide ; 5. les barres des radios en grand en mode Canapé ; 6. descriptions pour lecteurs d'écran étendues aux réglages et au champ de recherche ; 7. `_albums` des chaînes regroupé par dossier plutôt que par « Artiste · Album ».
- NON vérifié : un lecteur d'écran réel (Narrateur) ; les barres sur une vraie radio et en mode Canapé ; les builds Mac et Linux avec la mesure du son.

## 0.39.0 (2026-12-13) : propositions 2 à 7 de l'audit appliquées (la 1, pages chargées à la demande, écartée par Cédric)

- Page d'un film : rangée « Du même réalisateur », à défaut « Dans le même dossier » (dossier de 30 films au plus), 12 cartes au plus. `Bibliotheque.titresLies(chemin)`, affichée par `FicheTitre.qml` (signal `ouvrir`). « Lire » retrouve le film dans le rayon par son chemin ; absent de la grille, il est lu seul.
- Cartes : seconde ligne à 0,87 u (13 px) en mode bureau.
- Playlists vide : un paragraphe explique à quoi sert une playlist et comment la remplir.
- Radios en mode Canapé : égaliseur du pied deux fois plus large (7 u × 3 u).
- Lecteurs d'écran : descriptions ajoutées au champ de recherche, aux entrées Chaînes et Réglages, au sommaire et aux lignes des réglages.
- Chaînes : `_albums` regroupe par dossier (une compilation reste entière), album nommé par sa première piste.
- Vérifié à l'écran : fiche de deux films, Playlists vide, radio en mode Canapé. NON vérifié : Narrateur réel ; `titresLies` et `_albums` par dossier n'ont pas d'essai dédié (la série existante passe).
- Reste à faire, hors feux verts de Cédric (INPI, question à TMDB, dépôt public) : essais sur de vrais postes (installeur Windows, Mac, Linux), vrai téléphone et conteneur Docker du serveur, une vraie radio du web, fermeture de mpv trop lente sur Mac, liste des genres et ambiances des stations à régler avec Cédric.

## 0.40.0 (2026-12-13) : mise à jour en un clic (Windows)

- `appli/mire/maj.py` : `telecharger_installeur` (flux par blocs, fichier `.partiel`, empreinte SHA-256, plafond de taille), `lancer_installeur` (Inno Setup `/SILENT /SUPPRESSMSGBOXES /NORESTART`, processus détaché), `adresse_installeur(version)` (adresse construite dans le code, numéro contrôlé), `installation_possible()` (Windows et appli compilée). Ces fonctions ne dépendent pas de Qt : reprenables telles quelles dans PodAdmin ou Pod Téléverseur. `Veille` : `installable`, `etatInstallation`, `avancement`, `erreurInstallation`, `installer()`, signal `pretAFermer` (branché sur `fenetre.close` dans `lancer.py`).
- `ActionsMiseAJour.qml` : boutons communs au bandeau et au voile obligatoire. `MIRE_ESSAI_ETAT=installable` montre le bouton depuis les sources (un clic montre l'échec, la 9.9.9 n'existe pas).
- `build.yml` : l'installeur relance Mire après une installation silencieuse (`[Code] InstallationSilencieuse`) ; le job `release` écrit `sha256` dans `version.json`.
- Blocage à distance : non touché (`etat.json`, `etat_blocage`, voile).
- Vérifié : essais (`test_maj.py` : téléchargement réel sur serveur local, empreinte fausse, fichier absent, serveur arrêté), bandeau et message d'échec à l'écran. NON vérifié : le circuit complet (installeur réel lancé, Mire fermée, remplacée, relancée) : il faut une version installée sur un poste puis une version suivante publiée sur `mire-releases`. Le dépôt public existe, vide (README seul), secret `RELEASES_TOKEN` en place ; première publication en attente du oui de Cédric.
- Outils d'essai : le dossier temporaire a été vidé en cours de session (`patch.py` et `essai2.ps1` perdus, `essai2.ps1` réécrit dans le scratchpad). Ne pas compter dessus d'une session à l'autre.
- Publiée le 2026-12-13 (oui de Cédric) : Release `v0.40.0` sur `caine777-data/mire-releases` (installeur Windows seul, 67,6 Mo), `version.json` avec `sha256`. Vérifié : empreinte publiée = empreinte du fichier téléchargé ; `maj.telecharger_installeur` reçoit et contrôle l'installeur depuis la vraie adresse. Reste : Cédric installe la 0.40.0, puis publier une 0.40.1 pour voir le circuit entier (clic, fermeture, installation, relance). Demande de Cédric : un installeur aux couleurs de Mire (pistes à lui proposer avant de coder).

## 0.40.1 (2026-12-13) : installeur Windows aux couleurs de Mire (piste « sobre » choisie par Cédric)

- `outils/visuels_installeur.py` dessine `assistant.bmp` (logo, filet, sept barres) et `vignette.bmp` avec PySide6 hors écran ; `build.yml` les redessine à chaque build et les donne à Inno Setup (`WizardImageFile`, `WizardSmallImageFile`). Assistant Windows habituel pour le reste. Piste suivante possible : thème sombre, si la version d'Inno Setup de la CI le permet (non vérifié).
- Cette version sert aussi à voir le circuit de mise à jour en un clic depuis une 0.40.0 installée.
- Publiée le 2026-12-13 (oui de Cédric) : Release `v0.40.1` sur `mire-releases`, `version.json` à jour avec `sha256`. Vérifié : une 0.40.0 reçoit l'annonce de la 0.40.1 et `telecharger_installeur` reçoit et contrôle l'installeur depuis la vraie adresse. Page d'accueil de l'installeur vue sur capture réelle (`DisableWelcomePage=no`). Reste : Cédric installe la 0.40.0 (lien direct de la Release `v0.40.0`), lance Mire et clique sur « Mettre à jour » ; c'est le seul maillon jamais vu (fermeture, installation silencieuse, relance).

## 0.40.2 (2026-12-13) : interface figée après l'ajout d'un gros dossier

- Signalé par Cédric (un disque entier ajouté au rayon Films : Mire se fige). Reproduit avec 10 000 fichiers vides dont 2 500 épisodes : gels de 19 s puis 35 s. Cause : `episodesDeSaisons` et `episodesAEcouter` comptaient la saison de chaque épisode par une sous-requête (5,4 s par appel), sur le fil d'interface, à chaque événement d'activité. Remplacées par `SAISONS_ECOUTABLES` (un seul passage, 4 ms, même résultat).
- Diagnostic : `MIRE_CHRONO=1` signale maintenant chaque gel de l'interface de plus de 250 ms (battement de 50 ms dans `lancer.py`).
- Limite connue, non corrigée : avec des fichiers vides, les sondes et l'écoute finissent toutes en même temps et chaque résultat fait un `commit` sur le fil d'interface ; l'essai factice gèle encore. Avec de vrais fichiers (une sonde par seconde environ) ce flot n'existe pas. Le journal WAL de SQLite réduirait ce coût mais ne marche pas sur un partage réseau (sauvegardes sur NAS) : écarté. Piste si le gel revient sur un vrai disque : regrouper les `commit`.
- Publiée le 2026-12-13 (run 49144453080, accord de Cédric) : Release `v0.40.2` sur `mire-releases`, `version.json` à 0.40.2 non obligatoire avec `sha256`, installeur reçu et contrôlé par `maj.telecharger_installeur`.

## 0.41.0 (2026-12-13) : catégories personnelles, ordre de la colonne, filtres des rayons

Demandé par Cédric (« ajouter nos catégories sur le côté gauche », ordre par glisser-déposer, filtres genre et année). Non publiée.

- **Catégories personnelles** (`appli/mire/categories.py`, sans Qt, essai `essais/test_categories.py`) : tables `categories (nom, encre)` et `rail (cle, rang)`. Une catégorie est un rayon de plus : on lui donne des dossiers, ses titres reçoivent des fiches de film comme le rayon Films (constante `A_FICHES_DE_FILM` dans `bibliotheque.py` : tout rayon qui n'est ni Séries, ni Vidéos perso, ni Musique). Un épisode trouvé dans son dossier va toujours dans Séries, un morceau dans Musique. Retirer une catégorie renvoie ses dossiers et ses titres dans Films, rien n'est oublié.
- **Encres** : la mire n'a que sept encres, toutes prises. Décision de Cédric : une catégorie reprend l'encre d'un rayon (la moins reprise jusque-là, jamais le gris de l'accueil). Pour la distinguer, sa pastille est cernée au lieu d'être pleine (choix d'Opus, à confirmer par Cédric).
- **Colonne de gauche** : `Jetons.rail` (les sept entrées fixes et les catégories, dans l'ordre gardé en base) remplace `Jetons.rayons` dans le rail ; `Jetons.rayons` reste la mire à sept barres. Ordre par glisser-déposer (`DragHandler` sur chaque entrée, trait d'insertion, `deposerEntree`) et au clavier par Ctrl+Haut / Ctrl+Bas. Entrée « + Catégorie » sous Chaînes : le nom se tape dans la colonne. `Jetons.aFiches(cle)` remplace les `vue === "Films"`.
- **Filtres** (`appli/mire/qml/BarreFiltres.qml`) : bouton « Filtres » sous le titre de chaque rayon, replié par défaut ; genre, décennie, pas encore vus ; seuls les genres et décennies présents dans le rayon sont proposés (`filtresPossibles`, `filtrer`). Séries : genre et pas encore vus seulement (un épisode ne porte pas d'année). Musique : sous un filtre, les stations maison s'effacent. La même barre porte « Renommer » et « Retirer la catégorie » (second appui pour confirmer).
- Outil d'essai : geste `glisse:x1,y1,x2,y2` dans `MIRE_GESTES` (passe par QtTest chargé par son nom, pour ne pas l'embarquer dans l'appli compilée ; un postEvent de déplacements n'éveille pas les DragHandler).
- Vu à l'écran : création d'une catégorie, glisser en tête de colonne, ordre gardé en base, filtres Films et Séries, page d'une catégorie. Série d'essais complète conforme.
- Limites connues : les chaînes (Ciné du soir, genres...) ne prennent que le rayon Films, pas les catégories ; la télécommande du téléphone et la page de partage montrent les titres d'une catégorie en gris et ne listent pas les catégories ; les réglages d'image par rayon ne proposent pas les catégories ; la barre de filtres en mode Canapé à la télécommande n'a pas été essayée ; un glisser à la souris réelle non plus (essai par geste simulé).
- À faire ensuite, demandé par Cédric : **tour guidé intégré** (boutons encerclés et expliqués, ou une idée plus originale à lui proposer avant de coder).
- Attention, à dire à l'utilisateur : tout titre du rayon Films est cherché sur TMDB par son nom. Ajouter un disque entier y envoie les noms de toutes ses vidéos. L'essai factice de cette session a envoyé à TMDB des titres inventés (mots français tirés au hasard), rien de personnel.
- Tri automatique : un épisode (nom du type S01E02) rejoint Séries et un fichier audio rejoint Musique, quel que soit le rayon du dossier ; les autres vidéos restent dans le rayon choisi à l'ajout.

## 0.42.0 (2026-12-13) : propositions de l'étude Opus (1 à 7, 9, 10, 13) et limites de la 0.41.0

Demandé par Cédric (« tu vas d'abord traiter tous les points qu'a demandés Opus », plus les trois limites de la 0.41.0). Non publiée. Le tour guidé attend toujours son choix de piste.

- **Lanceur d'essais** : `python essais/tout.py` (ou `tout.py accueil` pour un seul) joue chaque `essais/test_*.py` dans son processus, délai de 180 s, résumé, code de sortie. Il ajoute lui-même `banc_qml/libmpv` au PATH. Les essais qui lisent `essais/echantillons/` (absent du dépôt) sont passés quand le dossier manque. CI : étape « Essais » du job `build-linux`, avant la compilation ; le job `release` ne dépend que de `build-windows`, donc un échec se voit sans bloquer une publication. NON VÉRIFIÉ sous Linux tant qu'un run n'a pas tourné.
- **« Reprendre »** (`_a_reprendre`, `episodeSuivant`) : en plus des titres commencés, l'épisode qui suit le dernier épisode fini de chaque série, à la date de cette lecture. **« Ajoutés récemment »** (`_recents`) : une saison arrivée d'un coup (épisodes à moins de 7 jours d'écart, `FENETRE_NOUVEAUTES_S`) tient en une carte « 8 nouveaux épisodes », qui ouvre la série (`ouvrirRecent`).
- **Épisode suivant annoncé** : réglage `enchainer`, nouvelle valeur `proposer`, devenue la valeur d'usine (qui avait choisi « Non » à la main le garde). En fin d'épisode, carte en bas à droite avec décompte de 10 s (`annoncerEpisode`, `delaiEpisodeSuivant`) ; Entrée ou OK lance tout de suite, Échap ou Retour arrête ; revenir en arrière dans l'épisode retire l'annonce. Vaut aussi quand l'épisode a été lancé seul (depuis « Reprendre ») : `episodeSuivant` cherche dans la série, pas dans la file. Pas d'apparition « dès le générique de fin » : Mire ne repère que les génériques de début.
- **Titre fini = vu** : `lecteur._sur_fin` note la position à la durée entière avant d'émettre `fini`. Avant, un titre arrivé au bout n'était noté que par la note périodique (qui s'arrête dès la pause de fin) : un titre très court pouvait finir sans être marqué vu.
- **Sauvegarde automatique** (`appli/mire/sauvegarde.py`, sans Qt) : une copie de la base par jour de lancement dans `<données>/sauvegardes/mire-AAAA-MM-JJ.sqlite`, faite avant toute retouche du schéma, les 5 dernières gardées. Réglages, Bibliothèque : « Revenir au 13 décembre 2026 » (deux appuis). Les réglages (`reglages.json`) ne sont pas dans cette copie.
- **Index** (`INDEX` dans `bibliotheque.py`) : `medias (rayon, serie NOCASE, saison, episode)`, `medias (serie NOCASE, saison, episode)`, `medias (ajoute)`, `elements (playlist, rang)`, `extraits (chemin)`. Les étiquettes n'en ont pas besoin (clé `(chemin, nom)`). « Tout ce qui est sous un dossier » passe par un intervalle sur le chemin (`SOUS_DOSSIER`, `_bornes_sous`) au lieu d'un `LIKE` ; attention, la comparaison respecte la casse (les chemins d'une source commencent tous par le chemin de la source tel qu'il est rangé). `_motif_sous` ne sert plus qu'aux pochettes voisines.
- **Écritures par paquets** (`_valider_bientot`, `_valider`) : les résultats de fond (sonde, empreinte d'écoute, fiche, réalisateur) sont validés toutes les 500 ms ou tous les 50, plus un par un. Mesuré sur ce poste : 400 résultats de sonde rangés en 55 ms au lieu de 2 559 ms. Un geste de l'utilisateur valide tout de suite. Risque accepté : un plantage perd au plus une demi-seconde de résultats, refaits au lancement suivant.
- **Volume gardé par sortie audio** (`reglages.volumeSon`, `reglerVolumeSon`, `lecteur.reglerVolume`) et **file de la dernière séance** (`reglages.seance`, `noterSeance`, `oublierSeance`) : à la fermeture, la file « À suivre » non vide est gardée avec l'état « Soirée » ; l'accueil propose « Reprendre la file » ou « L'oublier ». « Soirée » seul n'est pas gardé (il vaut pour la séance, décision d'origine).
- **Fiche des raccourcis** (`qml/FicheRaccourcis.qml`) : F1 ou « ? ». La liste `groupes` est la référence unique, à reprendre par le tour guidé. Fiche ouverte, les autres raccourcis Échap et Retour se taisent (`!fenetre.aideOuverte` dans leur `enabled`). Toute touche ajoutée dans `Principal.qml` s'ajoute aussi à cette liste.
- **Limites de la 0.41.0 levées** : les chaînes de films prennent aussi les catégories (`chaines.py`, tout rayon qui n'est ni Séries ni Vidéos perso) ; la page du téléphone et le partage listent les catégories à leur place dans la colonne, avec leur encre (`categories.rayons_de_fichiers`, `categories.encres`) ; les séries se filtrent par décennie (l'année de première diffusion vient de la fiche TMDB, répétée sur les épisodes ; `_reprendre_donnees` et `PRAGMA user_version` redemandent une fois les fiches de séries déjà rangées).
- **Accessibilité** : `Texte` et `Titre` s'annoncent (texte, titre), le fil de lecture et les curseurs sont des curseurs, les programmes de la grille des chaînes, les moments et les clips de la frise sont des boutons nommés. NON VÉRIFIÉ avec le Narrateur : il faut une séance réelle.
- Essais : `essais/test_accueil.py` (nouveau), `test_categories.py` complété ; 21 essais conformes sur 21 par `tout.py`. Vu à l'écran : annonce de l'épisode suivant, fiche F1, bandeau de la file, carte « 3 nouveaux épisodes », « Revenir au 13 décembre 2026 », volume relu puis réenregistré.
- Outil d'essai : les messages de Qt (avertissements QML, `console.log`) n'arrivent dans stderr qu'avec `QT_FORCE_STDERR_LOGGING=1`. Le geste `clic` n'ouvre pas une carte de la grille (déjà vrai en 0.40.2) : passer par le mode Canapé et `touche:Right`, `touche:Return`. Pas de `photo` pendant une lecture (blocage connu). Trois copies du même fichier (même taille, même date) se confondent dans le suivi des fichiers déplacés.
- NON VÉRIFIÉ : souris réelle sur les nouveautés, bandeau de la file et annonce en mode Canapé à la télécommande (focus), reprise des fiches de séries sur une vraie base, année des séries sur TMDB réel, étape « Essais » de la CI.
- **Restent de l'étude, en attente de Cédric** : 8 profils de la famille (conception à valider), 11 sous-titres en ligne (il faut un compte et une clé OpenSubtitles créés par lui), 12 découpage de `Principal.qml` et `bibliotheque.py` (plan à valider ; `sauvegarde.py` est déjà sorti).
- **Mise à jour en un clic, correctif repris de Pod Téléverseur 3.9.2** (constaté là-bas : processus resté en vie sans fenêtre, exécutable verrouillé, Inno Setup annulait tout) : la section `[Code]` de l'installeur (`build.yml`) attend 10 s que `Mire.exe` soit libre, puis `taskkill /F /IM Mire.exe`, puis attend 20 s, seulement en installation silencieuse (`ExecutableLibre`, `AttendreExecutableLibre`, `PrepareToInstall`). `maj.lancer_installeur` passe `PYINSTALLER_RESET_ENVIRONMENT=1`. Côté appli, rien à changer : `lancer.py` finit déjà par `os._exit` après avoir noté positions et synchronisation. NON VÉRIFIÉ par un vrai clic : il faut deux versions publiées de suite.

## 0.42.1 (2026-12-13) : découpage du code (proposition 12 de l'étude), accepté par Cédric

Aucun changement de comportement. Non publiée.

- `appli/mire/sonde.py` (sans Qt) : `sonder(file, dossier_vignettes, extensions_audio, au_debut, sur_morceau, sur_tournage, sur_fin)`, le fil qui ouvre chaque fichier avec libmpv (vignette, durée, étiquettes, date de tournage). `bibliotheque._sonder_en_fond` n'y branche plus que ses signaux.
- `appli/mire/ecoute_fond.py` (sans Qt) : `ecouter(saisons, doit_arreter, sur_episode, sur_saison)` et `EMPREINTE_SANS_SON` (réexportée par `bibliotheque.py` pour les essais). Le choix des saisons à écouter (`_lancer_ecoute`) reste dans `bibliotheque.py`, il lit la base.
- `appli/mire/qml/Rail.qml` : la colonne de gauche. Reçoit `hote` (la fenêtre) et `pied` ; expose par alias `rayonsRail`, `entreeChaines`, `entreeCategorie`, `entreeReglages`, `saisieCategorie`.
- `appli/mire/qml/HabillageLecteur.qml` : tout ce qui se pose sur la vidéo (retour, bandeau de chaîne, « Passer le générique », annonce de l'épisode, barre de lecture). Reçoit `hote`, `voletReglages`, `voletSuite`, `ficheTitre` ; expose `retour`, `commandesGauche`, `commandesDroite`, `barreLecture`, `boutonSoiree`, `boutonImageSon`.
- Convention : un composant sorti ne lit pas l'id `fenetre` par le contexte, il reçoit `hote: fenetre` (ne pas nommer la propriété `fenetre`, elle se lirait elle-même).
- Tailles : `bibliotheque.py` 1 901 → 1 812 lignes, `Principal.qml` 2 190 → 1 825. Candidats suivants, non faits : les pages Accueil, Rayon et Playlists de `Principal.qml` ; dans `bibliotheque.py`, l'accueil (`_a_reprendre`, `_recents`) et le suivi des fichiers déplacés.
- Vérifié : 21 essais conformes ; à l'écran, la colonne au clavier en mode Canapé (Gauche, Bas, Entrée change de rayon), les clics sur ses entrées, la barre de lecture pendant une vidéo avec le focus sur « Pause ». NON VÉRIFIÉ : bandeau de chaîne, « Passer le générique » et glisser-déposer de la colonne après le découpage.
- Outil d'essai : `MIRE_LIRE=1` sur la série d'essai affiche « Ce fichier n'a pas pu être ouvert » (déjà vrai avant le découpage) ; passer par le mode Canapé et les touches.

## 0.42.2 (2026-12-13) : découpage, suite (trois pages sorties de Principal.qml)

Aucun changement de comportement. Non publiée.

- `qml/PageAccueil.qml` (alias `listeReprendre`, `listeRecents`), `qml/PageRayon.qml` (alias `grille`, `boutonSansFiche`, `boutonDossier`, `barreFiltres`, `frisePerso`), `qml/PagePlaylists.qml` (id d'instance `vuePlaylists`, alias `menuRegle`). Chacune reçoit `hote: fenetre` et les éléments voisins dont elle a besoin sous un autre nom que leur id (`barreOutils: outils`, `champRecherche: saisie`, `boutonCanape: modeCanape`, `menuDeCarte: menuCarte`...).
- `Principal.qml` : 1 825 → 1 204 lignes. Il garde l'état, les fonctions de lecture et de télécommande, les raccourcis, la barre du bas et les volets.
- Vérifié : 21 essais conformes ; à l'écran, accueil, grille Films, recherche, série ouverte et lue en mode Canapé, page Playlists avec une playlist choisie au clavier. NON VÉRIFIÉ : menu des règles d'une playlist, glisser-déposer d'une carte vers une playlist, frise des vidéos perso après le découpage.
- Outil d'essai : `MIRE_VUE` prend `accueil`, `recherche`, `playlists` en minuscules (les rayons gardent leur nom) ; `texte:` demande un clic dans le champ avant.
- **Défaut trouvé, antérieur au découpage, non corrigé** : en mode Canapé avec quatre catégories ou plus, la colonne de gauche déborde, « Recherche » et « Chaînes » passent sous « Réglages » (vu avec `don_cat`, onze entrées). À corriger après choix de Cédric (colonne qui défile, ou entrées plus serrées).

## 0.42.3 (2026-12-13) : la colonne de gauche défile

Choix de Cédric (« colonne qui défile »). Non publiée. Corrige le défaut noté en 0.42.2.

- `qml/Rail.qml` : les entrées sont dans un `Flickable` (`defile`) qui s'arrête au-dessus de « Réglages », resté fixe. `interactive: false` : le glissé à la souris reste au rangement des entrées (`DragHandler`) ; la molette fait défiler (`WheelHandler`, une entrée par cran) et l'entrée qui prend le focus se montre (`defile.montrer`).
- Vu à l'écran avec onze entrées en mode Canapé : plus de chevauchement, la flèche Bas fait monter la liste jusqu'à « Recherche ». Mode Bureau inchangé (tout tient). 21 essais conformes.
- NON VÉRIFIÉ : la molette réelle, le glisser-déposer d'une entrée quand la colonne défile (pas de défilement automatique près des bords). Rien n'indique à l'œil qu'il reste des entrées plus bas : à voir avec Cédric (fondu, flèche).

## 0.42.4 (2026-12-13) : fondus de la colonne de gauche

Accepté par Cédric. Non publiée.

- `qml/Rail.qml` : un fondu en haut et un en bas de la liste (`hauteurFondu`), visibles seulement quand il reste des entrées de ce côté. L'entrée qui prend le focus se place hors des fondus (`defile.montrer`).
- Vu à l'écran en mode Canapé avec onze entrées : « Recherche » nette avec le focus, « Chaînes » estompée dessous ; mode Bureau sans fondu (tout tient). 21 essais conformes.

## 0.43.0 (2026-12-13) : mire de réglage, le tour de départ

Piste 2 choisie par Cédric (« mire de réglage »), déroulé en cinq étapes validé avant code. Non publiée.

- **`qml/MireReglage.qml`** (nouveau) : plein cadre, les sept barres, un cartouche central, une case par étape en bas (encre une fois faite, blanc de crête en cours). Étapes : 1 Bureau ou Canapé (appliqué tout de suite) ; 2 Films (avertissement TMDB, choix « Affiches et résumés en ligne » Oui/Non, sélecteur de dossier) ; 3 Séries, Vidéos perso, Musique ; 4 sortie du son, volume, bouton « Essayer » ; 5 trois rappels et « Ouvrir Mire ». Le bouton d'avance dit « Plus tard » tant que l'étape n'a rien réglé. Flèches et télécommande suivent l'ordre de tabulation sans sortir de la mire (`deplacer`, `dedans`).
- **Quand elle s'ouvre** (`Principal.qml`, `departOuvert`, `fermerDepart`) : au lancement si `reglages.depart` n'est pas « fait » et qu'aucun dossier n'est déclaré. Toute fermeture (dernier bouton, Échap, Retour) pose `depart = fait`. On la rejoue depuis Réglages, « À propos » (« Refaire les réglages de départ », signal `demanderDepart`) et depuis l'accueil vide (« Réglages de départ »). Elle est sous l'animation d'ouverture (z 15 contre 20). Le raccourci Échap/Retour du mode Canapé (`remonter`) porte `!fenetre.departOuvert`, et le passage en Canapé ne donne plus le focus à la colonne pendant le tour.
- **Sortie du son** (`lecteur.py`) : `sortiesSon()` (appareils dont le nom mpv porte un pilote, plus « Celle du système »), `choisirSortieSon(nom)` (une sortie disparue ramène à « auto »), `sortieSon` notifiée par `sortieSonChanged`, réglage `sortie_son` relu au lancement avant le volume. **Note d'essai** : `essayerSon()` joue `av://lavfi:sine` (rien à embarquer) dans un second mpv sans image, arrêté avec le lecteur.
- `bibliotheque.ajouterDossier` émet `dossiersChanged` tout de suite (le dossier se voit avant la fin du parcours). Variable d'essai `MIRE_DEPART=n` (ouvre le tour à l'étape n).
- Écarts par rapport au déroulé annoncé, à confirmer par Cédric : les « premières affiches dans la mire » sont remplacées par le chemin du dossier et son nombre de titres, avec la vague sur les barres pendant le rangement ; le choix « Affiches et résumés en ligne » a été ajouté à l'étape Films ; le choix de la sortie du son n'existe pour l'instant que dans le tour (pas dans Réglages, « Image et son »).
- Vu à l'écran : les cinq étapes en mode Bureau, la traversée au clavier avec passage en Canapé à l'étape 1 (focus gardé, arrivée à l'étape 5), Échap (retour à l'accueil, `depart = fait`), accueil vide avec ses deux boutons. 21 essais conformes sur 21. Compilation CI de la 0.42.4 réussie (run 49162563946, trois systèmes).
- NON VÉRIFIÉ : le sélecteur de dossier ouvert depuis le tour (fenêtre du système), la note d'essai à l'oreille et le changement de sortie sur un vrai appareil (la note n'a été jouée que sur une sortie muette), la souris réelle, une vraie télécommande, macOS et Linux, la présence de `lavfi` dans les libmpv livrées par la CI. En mode Canapé, « Réglages de départ » sur l'accueil vide ne s'atteint pas aux flèches (comme « Ouvrir le rayon Films » avant lui).

## 0.43.1 (2026-12-14) : affiches dans la mire de réglage

Demandé par Cédric (« vas-y » aux affiches en plus du nombre). Non publiée.

- Étape Films de `qml/MireReglage.qml` : sous le chemin et le nombre de titres, une rangée de petites jaquettes (`ListView` sur `modeleRecents`, seuls les titres du rayon Films s'y montrent, fondu à l'arrivée de l'image). Sans jaquette (fiches en ligne refusées, hors ligne), la case reste un aplat. Le dossier choisi, la consigne « Montrez à Mire le dossier… » s'efface pour laisser la place.
- Filet de sécurité : le cartouche rétrécit (`scale`) quand il dépasse la hauteur disponible (mode Canapé sur une fenêtre de 900 px).
- Vu à l'écran, Bureau et Canapé, avec cinq faux fichiers aux titres de films muets du domaine public (seuls noms envoyés à TMDB) : cinq affiches. 21 essais conformes sur 21.
- Le scratchpad d'essai a été vidé entre deux séances : `essai.sh` a été recréé, les jeux `don_serie` et `don_cat` n'existent plus (à refaire si besoin).
- Reste des écarts de la 0.43.0 : le choix de la sortie du son n'existe que dans le tour. NON VÉRIFIÉ : inchangé (sélecteur de dossier depuis le tour, note à l'oreille, souris et télécommande réelles).

## 0.43.2 (2026-12-14) : sortie du son dans Réglages

Demandé par Cédric. Non publiée.

- Réglages, « Image et son », rubrique « Son » : choix de la sortie (liste relue à chaque ouverture de la section, `page.sortiesSon`) et bouton « Essayer ».
- Un seul endroit applique le réglage `sortie_son` : `Principal.qml` (`Connections` sur `reglages.change` → `lecteur.choisirSortieSon`, puis `onSortieSonChanged` → volume gardé pour cette sortie). La page Réglages et la mire de réglage ne font qu'écrire le réglage.
- Vu à l'écran : la section avec cinq sorties ; dans le tour, une sortie choisie au clavier (Haut, Entrée) est bien écrite dans `reglages.json`. 21 essais conformes sur 21. Compilation CI de la 0.43.1 : Linux et macOS réussis, Windows en cours au dernier relevé (run 49230141898).
- À savoir : dans le tour, Gauche et Droite sur le curseur de volume règlent le volume ; on en sort par Haut ou Bas.
- NON VÉRIFIÉ : le son à l'oreille après changement de sortie, pendant une lecture en cours notamment.
- Suite demandée par Cédric : une gestion simple de la famille (proposition faite, en attente de son choix) et les sous-titres en ligne (proposition 11, compte OpenSubtitles à créer par lui).

## 0.44.0 (2026-12-14) : profils de la famille (proposition 8 d'Opus, piste « profils légers »)

Choisi par Cédric parmi trois pistes. Non publiée.

- **Principe** (`profils.py`, nouveau, sans Qt) : à chaque profil ses reprises, ses « vus » et sa file ; bibliothèque, playlists et réglages restent communs. La table `medias` porte toujours l'état du profil actif (colonnes `position`, `vu`, `lu_le`) ; `basculer` range cet état dans la table `suivis` et y reprend celui du nouveau profil, en une transaction. Le reste de Mire ne sait donc rien des profils. Le premier profil créé hérite de l'historique du poste ; sans profil, rien ne change. Six profils au plus.
- **Profil enfant** : il ne voit que les rayons cochés. La restriction est posée dans la vue `presents` (`bibliotheque._refaire_vues`), donc elle vaut pour les rayons, la recherche, l'accueil, les playlists et le téléphone. Dans l'interface, il n'a ni Réglages, ni Chaînes, ni « + Catégorie », ni « Ajouter un dossier » (`Jetons.rayonsPermis`, `fenetre.profilEnfant`, garde dans `aller` et `choisirDossier`).
- **Code parental** : quatre chiffres, gardé en empreinte salée (table `code_parental`). Demandé seulement pour passer d'un profil enfant à un profil d'adulte. Sans code, rien n'est gardé.
- **Interface** : `qml/QuiRegarde.qml` (au lancement dès deux profils, et depuis l'entrée du profil en bas de la colonne ; Échap garde le profil en cours), `qml/PaveCode.qml` (pavé de chiffres, clavier et télécommande), section « Famille » de `PageReglages.qml` (ajouter, Adulte ou Enfant, rayons cochés, retirer, code). `Principal.qml` : `profils`, `profil`, `changerProfil`, `voileOuvert` (tour de départ ou choix du profil : la colonne ne prend ni le focus ni Retour).
- **Synchronisation entre postes** : l'état déposé porte le prénom du profil actif ; un autre poste ne retient les positions que s'il est sur le profil du même prénom. Playlists et étiquettes voyagent comme avant. Limite : seules les reprises du profil actif au moment du dépôt sont partagées.
- Essais : `essais/test_profils.py` (nouveau) ; 22 conformes sur 22. Vu à l'écran en mode Bureau : « Qui regarde ? » à trois profils, section Famille, passage au clavier sur le profil enfant (colonne réduite à Accueil, Films, Playlists, Recherche), mauvais code refusé, bon code accepté.
- Limites et NON VÉRIFIÉ : pas de renommage d'un profil (retirer et recréer) ; le mode Canapé et la télécommande réelle sur ces écrans ; la souris réelle ; les chaînes après un changement de profil ; un changement de profil pendant une lecture ; un profil enfant lancé avec des titres encore à sonder dans d'autres rayons (ils attendent le lancement suivant sous un profil d'adulte) ; la sauvegarde et la restauration avec des profils. Un enfant qui sait fermer Mire ne contourne pas le code (le profil enfant reste actif au lancement suivant), mais quatre chiffres ne résistent pas à quelqu'un qui ouvre la base.
- Le dossier temporaire d'essai perd ses fichiers isolés : l'outil d'écran est maintenant dans `scratchpad/outils/essai.sh`.
- Suite demandée par Cédric : quatre sous-discussions Opus 5.5 (audit développeur, audit designer, idées pour un succès, publication et financement), puis les sous-titres en ligne (compte et clé OpenSubtitles à créer par lui).

## 0.44.1 (2026-12-14) : renommer un profil

Demandé par Cédric. Non publiée.

- Réglages, « Famille » : bouton « Renommer » sur chaque profil ; le prénom devient un champ (Entrée ou « Valider », Échap annule). Un prénom vide, trop long ou déjà pris est refusé avec sa raison, le champ reste ouvert.
- Corrigé au passage : les gestes sur un profil (Adulte ou Enfant, rayons cochés, retirer, renommer) passent par deux fonctions de la section (`famille.appliquer`, `famille.retirer`). Chaque changement recharge la liste et détruit la ligne qui l'a demandé : elle écrivait ensuite le refus dans une section devenue introuvable (« famille is not defined » au journal).
- Vu à l'écran : renommage accepté, renommage refusé (prénom déjà pris). 22 essais conformes sur 22. Un premier essai de saisie simulée avait raté par manque de délai entre le texte et Entrée (outil d'essai, pas le code).
- Études Opus 5.5 lancées le même jour, rapports dans `etudes\` (non commités) : `AUDIT_DEVELOPPEUR.md` et `IDEES_SUCCES.md` rendus ; audit designer et étude de diffusion encore en cours à l'écriture de ces lignes. L'audit développeur signale trois points bloquants avant diffusion : appairage du téléphone forçable, mise à jour reposant sur un seul secret GitHub, aucun journal d'erreurs dans l'appli compilée ; et le profil enfant contournable par le téléphone.

## 0.44.2 (2026-12-14) : points bloquants de l'audit développeur

Demandé par Cédric d'après `etudes\AUDIT_DEVELOPPEUR.md` (B1, B2, B3). Non publiée.

- **B3, journal** : `appli/mire/journal.py` (nouveau), installé en tête de `main()`. `<données>\journal\mire.log` (1 Mo, deux anciens gardés) reçoit `logging`, les erreurs Python non rattrapées (fil principal et fils de fond), les avertissements de Qt et du QML, et la sortie d'erreur quand il n'y a pas de console (appli compilée). `plantage.log` reçoit la pile de `faulthandler` en cas de plantage dur. Réglages, « À propos » : rubrique « En cas de problème », bouton « Ouvrir le dossier du journal ». Le journal ne quitte jamais le poste. Vu depuis les sources ; NON VÉRIFIÉ dans l'appli compilée (c'est pourtant le cas visé) ni le bouton (il ouvre l'explorateur).
- **B1, appairage du téléphone** : après 5 codes faux, `/api/relier` répond 429 à tout le monde pendant 30 s, délai doublé à chaque salve (plafond 1 h), remis à 30 s par un appairage réussi. Toute requête dont l'en-tête `Host` n'est pas l'adresse annoncée reçoit 421 (parade au « DNS rebinding ») ; en mode serveur, seules les adresses IP en chiffres et `localhost` passent. Essais ajoutés dans `test_telecommande.py`. PAS FAIT : le code valable 5 minutes seulement et l'option `--relier` du mode serveur (changent l'usage : à décider par Cédric).
- **B2, mise à jour** : les six actions de `build.yml` sont figées sur leur commit (relevé le 2026-12-14 par `gh api repos/<action>/commits/<étiquette>`). Compilation d'essai à relancer pour le vérifier. PAS FAIT : la signature Ed25519 de `version.json`. Elle demande une clé créée et gardée par Cédric hors de GitHub, une bibliothèque de plus dans l'appli (`cryptography` ou PyNaCl, absentes) et un geste de signature à chaque publication : décision de Cédric.
- 22 essais conformes sur 22.

**Décision de Cédric (2026-12-14) : la signature Ed25519 de `version.json` est abandonnée pour l'instant.** Trop de contrainte (clé à garder, geste à chaque publication) pour un risque faible tant que Mire reste chez lui et ses proches. À rouvrir seulement avant une diffusion publique hors Microsoft Store. Ne pas la reproposer d'ici là. Compilation d'essai de la 0.44.2 (run 49242680073, commit b9fd7a5) réussie sur Windows, macOS et Linux : les actions figées fonctionnent.

## 0.44.3 (2026-12-14) : deux corrections de l'audit designer (G1, G3)

Cédric a collé le verdict de `etudes\AUDIT_DESIGNER.md` : pris comme le choix de ses trois premières corrections. Non publiée.

- **G1, Réglages en Canapé** : `LigneReglage.qml` empile le libellé puis ses valeurs dès que la ligne fait moins de 44 u de large. Vu en Canapé et en Bureau (inchangé) à 1440 px. Le sommaire n'a pas été réduit à 9 u : inutile une fois les lignes empilées. NON VU en 1920 px ni sur les autres sections en Canapé.
- **G3, vidéos perso datées** : une vidéo perso dont le nom vient de l'appareil (« VID 20231225 143012 », « MVI 0050 ») s'affiche sous sa date de tournage, « 25 décembre 2023, 14 h 30 » ; sans l'heure quand la date vient seulement du fichier. `dates.py` : `nom_d_appareil`, `titre_date`, `NOMS_MOIS` (reprise par `moments.py`). `bibliotheque._titrer_videos_perso` range ce titre dans `titre_fiche`, que la vue `lisibles` préfère déjà : accueil, chaînes, recherche et téléphone suivent sans autre changement. Passe au lancement (bases existantes) et après chaque sonde.
- **Écarts voulus par rapport à l'audit, à confirmer par Cédric** : un fichier nommé par une personne (« Mariage Paul ») garde son nom, l'audit voulait la date partout ; le sous-titre reste le nom du dossier (souvent parlant : « Noël 2023 ») ; pas de regroupement « 2 vidéos » par jour.
- Limites connues : un dossier de vidéos perso reclassé dans un autre rayon garde ses titres datés ; la recherche ne trouve plus ces vidéos par leur nom de fichier (elle cherche dans le titre affiché).
- **G2 (encres employées comme états) : pas fait**, proposé à Cédric, touche à l'apparence des profils.
- 22 essais conformes sur 22.

## 0.44.4 (2026-12-14) : les états sans couleur (audit designer, G2)

Validé par Cédric (« Oui, applique »). Non publiée. Règle posée : **les encres de la mire nomment les rayons, jamais un état.**

- `qml/Refus.qml` (nouveau) : un refus se dit par un filet blanc de crête et le message en gras. Employé par le pavé du code parental et la section Famille.
- Réglages, Sources : carré plein blanc = en ligne, vide au filet = endormi ou en vérification, barré d'une croix + libellé gras = injoignable. « N introuvables » en gras, plus en rouge.
- `PaveCode.qml` : un code refusé fait trembler les cases une fois (rien si `application.mouvementReduit`).
- `QuiRegarde.qml` : tuiles neutres, initiale blanche sur `surface2` ; le profil enfant porte un filet de mire (`Barres`) sous sa pastille.
- Vu à l'écran : « Qui regarde ? », source en ligne, refus dans Famille. NON VU : source injoignable ou endormie (carré barré), refus et tremblement du pavé, mode Canapé. 22 essais conformes sur 22.

## 0.44.5 (2026-12-14) : suite de l'audit développeur (I1, I2, I7)

Demandé par Cédric. Non publiée.

- **I7, CI** : `release` attend `build-windows` ET `build-linux` (c'est Linux qui joue les essais : des essais en échec bloquent la publication) et ne part que de `main`. `pyinstaller==6.22.3` et `certifi==2026.11.20` figés (versions du venv local). PAS FAIT : essais dans le job Windows, `--require-hashes`, Python et `windows-latest` flottants.
- **I2, profil enfant et téléphone** : `bibliotheque.permis(chemin)` (lit `presents`) remplace `infos` pour les actions `lire` et `suite` ; `infos` décrit tout titre connu, elle ne vaut pas permission. L'action `chaine` est refusée au profil enfant. `Partage.oublier()` vide le relevé clé → chemin sur `profilsChanged` et `restauree` (lancer.py et serveur.py). Code parental : `profils.GardeDuCode`, 3 codes faux ferment le pavé 30 s, délai doublé ensuite (plafond 1 h), en mémoire ; `bibliotheque.attenteCodeParental()`, message dans `QuiRegarde.qml`. PAS FAIT (e) : les positions notées depuis la page du téléphone vont toujours au profil actif du poste.
- **I1, restauration** : `sauvegarde.defaut_de` contrôle la source en lecture seule (`quick_check`, tables `medias`, `playlists`, `dossiers`) ; `sauvegarde.garder_avant_restauration` met la base en cours dans `sauvegardes\avant-restauration.sqlite` (une seule, remplacée à chaque fois). Sans ces deux étapes, rien n'est écrasé. Cette copie paraît en tête des sauvegardes dans Réglages, « Bibliothèque » : « Revenir au moment d'avant la dernière restauration ».
- Essais ajoutés dans `test_profils.py` et `test_bibliotheque.py`. 22 conformes sur 22. NON VU à l'écran : le message d'attente du pavé, le bouton de retour avant restauration ; les actions du téléphone sous profil enfant n'ont été vérifiées que par `permis`, pas par un vrai téléphone.

## 0.44.6 (2026-12-14) : fin de l'audit développeur (I3 à I6, I8 en partie, C1 à C4 en partie)

- **I3, réglages** : `Reglages.regle(str)` annonce la clé touchée (`""` = tout). Les abonnés qui travaillent s'y branchent et filtrent : `fiches.py` (seulement `fiches_en_ligne`), `lancer.py` (`part_vu`, `generiques_auto`, `antenne_jeunesse`), `Principal.qml` (options du lecteur sauf `seance` ; sortie du son seulement sur `sortie_son`). `change` reste, pour le compteur `version` des liaisons QML. Le volume s'écrit 1 s après le dernier pas, sans annonce ; `reglages.vider()` l'écrit à la fermeture. `lecteur.sortieSon` est gardée en mémoire au lieu d'être relue à mpv à chaque pas. Pas fait : cache de la liste des sorties sur l'événement mpv (la liste n'est plus lue que quand on change de sortie).
- **I4, lecteur** : `_oublier_le_titre()` remet la durée à zéro dans `ouvrir` et `arreter` ; drapeau `_charge` posé à `file-loaded` ; aucune note de position avant. Essai `essais/test_lecteur.py` (lecteur sans fenêtre, `vid=no`, `ao=null`, deux échantillons ; passé sans le dossier `echantillons`).
- **I5, révisions de la base** : `_reprendre_donnees` joue des reprises numérotées, chacune dans `BEGIN IMMEDIATE … COMMIT` avec son `user_version`. Révision 2 : dater les vidéos perso restées sans date (avant : déclenché par l'absence de la colonne, jamais refait après une coupure). `REVISION_COURANTE` ; une base au-delà lève `BaseTropRecente`, `lancer.py` l'annonce (boîte du système sous Windows) et quitte. **Tout changement futur de schéma ou de données prend le numéro suivant.** Pas fait : bases figées d'anciennes versions dans `essais/bases/`.
- **I6, sauvegardes** : chaque copie du jour passe `quick_check` ; abîmée, elle part en `copie-abimee.sqlite`, rien n'est effacé, avertissement au journal (rien à l'écran). Rotation : 5 récentes + la dernière de chacune des 3 dernières semaines et des 3 derniers mois (`jours_a_garder`).
- **I7 (reste)** : `essais/tout.py` tourne aussi dans le job Windows de la CI.
- **I8 (moitié)** : `reseau_tls.py` (`contexte_tls`), utilisé par `maj.py`, `fiches.py`, `radios.py`. Pas fait : publier Mac et Linux avec une clé par plateforme dans `version.json` (touche à la publication : à décider avec Cédric).
- **C2** : une seule Mire par dossier de données (`QLockFile` `mire.verrou`) ; la seconde demande à la première de se montrer (`QLocalServer`, canal propre au dossier) et quitte. Vu : la seconde se retire. Pas vu : la fenêtre de la première qui passe devant.
- **C3** : `synchro.integrer` valide chaque entrée (quatre nombres, bornes, `lu_le` au plus demain), annule le poste entier en cas d'échec.
- **C4** : délai de socket 30 s (1 h pendant l'envoi d'un fichier), 416 sur `Range` illisible, `telecommande.json` écrit par fichier provisoire, relevé du partage au plus toutes les 5 s sur clé inconnue. Pas fait : plafond de fils, mention « HTTP en clair » dans Réglages (texte à proposer).
- **Restent, à décider par Cédric** : I9 (clé TMDB), C5 (blocage à distance dans une appli publique), I8 publication des trois systèmes. **Restent, sans urgence** : C1 (essais QML), C6 (découper `bibliotheque.py`, plan à proposer d'abord).

## 0.45.0 (2026-12-14) : l'accueil devient l'antenne (audit designer, proposition A et défaut I1)

- **Validé par Cédric sur maquette** avant d'être codé.
- `qml/PageAccueil.qml` réécrit : horloge d'antenne (heure de `chaines.minute()`, donc figée par `MIRE_HEURE` ; deux-points qui battent, fixes en mouvement réduit) et date (`chaines.jourDit()`) à la place du titre d'écran ; rangées « En ce moment », « À suivre » (l'ancien « Reprendre », qui contenait déjà les épisodes suivants), « Ajoutés récemment », « Films », « Séries », « Vidéos perso ». Composants internes `EnTete` (titre 1,05 u sous un filet), `Rangee`, `FonduDroit`. Plus aucune rangée ne prend la taille d'un titre d'écran.
- `qml/TuileAntenne.qml` (nouveau) : image du titre en cours, cartouche noir, filet à l'encre de la chaîne, jauge du temps écoulé en blanc de crête, heure de fin. Clic ou Entrée : `hote.ouvrirChaine(numero, -1)` ; clic droit ou touche Menu : « Prendre en cours de route » / « Depuis le début ».
- `chaines.enCeMoment()` : une entrée par chaîne à l'antenne, cinq au plus ; une chaîne en relâche ou fermée à cette heure n'y figure pas. Le profil enfant est respecté sans code de plus (les chaînes se composent depuis la vue `presents`).
- `bibliotheque._apercu(rayon)` et les modèles `modele_films`, `modele_series`, `modele_perso` (exposés `modeleFilms`, etc.) : films non vus les plus récents, une carte par série, dernières vidéos perso tournées. Pas de rangée Musique (il faudrait des cartes d'album).
- Focus : `pageAccueil.rangees()`, `premiereRangee()`, `entrer()`, `voisine()` ; `Principal.qml` n'adresse plus les listes par leur nom.
- Vu à l'écran (jeu en base sans fichiers, 21 h 07) : Bureau, Canapé, descente au clavier de rangée en rangée. **Pas vu** : le lancement d'une chaîne depuis une tuile (pas de vrais fichiers), le menu de la tuile, le profil enfant, la bibliothèque vide avec l'horloge.
- Défaut connu, d'avant : en Canapé, le cadre de focus de la première carte d'une rangée est rogné à gauche.
- **Outil d'essai** : le dossier `outils` du scratchpad et plusieurs jeux d'essai ont disparu en cours de session (nettoyage du dossier temporaire). `essai.sh` a été refait ; jeu actuel : `don_ant` (46 titres en base, sans fichiers).

## 0.45.1 (2026-12-14) : défauts de l'audit designer qui ne demandent pas de choix (G4, I6, I7, I8, M7 en partie)

- **G4** : `lecteur.libelle_de_piste` nomme une piste par sa langue et ses canaux (« anglais, 5.1 »), sinon « piste 1 sur 2 » ; plus de codec dans la barre de lecture. Pas fait : le codec en texte secondaire dans le volet « Image et son ».
- **I6** : en Canapé, le titre d'une carte tient sur deux lignes (`Carte.qml`) ; rangées de l'accueil et cases de la grille agrandies d'autant. Pas fait : colonne des noms de chaînes à 11 u, titre du panneau des chaînes sur deux lignes.
- **I7** : mouvement réduit respecté par l'agrandissement des cartes et par `Barres.qml` (largeur sans animation, vague de travail remplacée par des barres à 60 %). Pas fait : fondus de l'habillage du lecteur ; pas de `Jetons.mouvementReduit`, les composants lisent `application.mouvementReduit`.
- **I8** : la grille d'un rayon recule de 0,5 u (`retraitCarte`), ses cartes tombent sous le titre du rayon. Vu en Canapé, pas en Bureau. Pas fait : répartir les cellules sur toute la largeur.
- **M7** : les cartes ont le rôle `Button` et s'ouvrent par l'action du lecteur d'écran. Pas fait : régions, séance avec le Narrateur.
- **Restent à soumettre à Cédric** (choix de dessin) : I3 (option retenue d'un `Choix`), I4 (bascule Bureau / Canapé en un bouton), proposition C et I5 (mire de service), proposition B et I9 (lecteur en pictogrammes), I2 (formats dans une rangée mêlée), M2 à M6, M8 (thème clair : le coder ou le retirer de `DESIGN.md`). M1 (chemins) reste à faire, sans choix.

## 0.45.2 (2026-12-14) : option retenue au filet blanc, bascule en un bouton (audit designer, I3 et I4)

- **Validé par Cédric sur maquette.**
- `Choix.qml` : l'option retenue a un fond `surface2`, un filet blanc de crête de 1 px et un texte blanc gras, partout (plus de gris de l'accueil) ; le blanc plein est réservé au focus. La propriété `surVideo` reste déclarée mais ne change plus rien.
- `BoutonBascule.qml` (nouveau) remplace les deux boutons « Bureau » / « Canapé » de la barre d'outils. Il garde l'id `modeCanape` dans `Principal.qml`. Pictogramme du mode où l'on va ; en Bureau, libellé dans une bulle au survol et au focus ; en Canapé, libellé écrit à côté.
- `PictoEcran.qml` (nouveau) : premier pictogramme de Mire, au trait à bouts carrés, dessiné en rectangles (écran ou télévision). Modèle pour ceux du lecteur (proposition B).
- Vu à l'écran : Réglages, Lecture en Bureau et en Canapé, bascule par clic. Pas vu : la bulle au survol, le focus plein blanc d'une option, le volet du lecteur.
- **Outil d'essai** : le bouton de bascule se clique en 1385,51 (Bureau) ; en Canapé il est plus large, vers 1270,93.

## 0.46.0 (2026-12-14) : mire de service (audit designer, proposition C et I5)

- **Validée par Cédric sur maquette** (`etudes/maquette_mire_de_service.png`, non suivie par git).
- `MireService.qml` (nouveau) : sept barres (celle du rayon élargie), échelle de gris en onze paliers, cartouche noir. Propriétés `rang`, `etat` (« vide », « attente », « panne »), `titre`, `phrase` ; les boutons se déclarent en enfants. En attente, un balayage de 1,6 s remplit la barre du rayon (rien en mouvement réduit). En panne, barres désaturées et titre « Pas de signal ». En Canapé, barres à 70 % (point M3 de l'audit).
- Emplois : rayon vide et recherche vide (`PageRayon.qml`, en « attente » avec le texte de `hote.activite` tant que Mire parcourt des dossiers), bibliothèque vide (`PageAccueil.qml`), Playlists vide (`PagePlaylists.qml`, le titre d'écran reste « Playlists »), lecture impossible (`Principal.qml`, `panneLecture`, boutons « Réessayer » et « Fermer », Échap ferme).
- `lecteur.py` : un titre qui ne s'ouvre pas émet `echec` au lieu d'une `alerte` ; le bandeau d'alerte ne sert plus qu'aux pistes illisibles et aux chaînes fermées.
- Vu à l'écran : rayon Musique vide en Bureau, Playlists vide en Canapé, « Pas de signal » sur un film dont le fichier manque. Pas vu : l'état d'attente, la recherche vide, la bibliothèque vide, une radio ou un morceau en panne, « Réessayer », le clavier dans la panne. Pas d'essai automatique du signal `echec`.
- À savoir pour les essais d'écran : un fichier sur un lecteur absent met plusieurs secondes à échouer (`MIRE_DELAI_CAPTURE=12000`).
- Pas fait (autres emplois prévus par l'audit) : source injoignable dans Réglages, chaîne en relâche, page « Sans fiche » vide.

## 0.46.1 (2026-12-14) : fin des défauts de l'audit designer sans choix de dessin (I6, M1)

- **I6** : en Canapé, nom de chaîne et titre du panneau des chaînes sur deux lignes, colonne des noms à 11 u (`PageChaines.qml`). Vu à l'écran.
- **M1** : `Jetons.cheminNatif` écrit tous les chemins comme le système (Réglages, mire de réglage, fiche d'un titre). Vu dans Réglages, Bibliothèque. Pas fait : dossier parent seul dans la fiche, chemin complet au survol.
- **I7** : rien à faire dans l'habillage du lecteur, il n'a aucune animation.
- **Reste de l'audit designer, tout à faire valider par Cédric** : proposition B et I9 (lecteur en pictogrammes, maquette d'abord), I2 (formats d'image dans une rangée mêlée : une vidéo perso y ferait 26 u de large), M2 (libellés des cases de la mire de réglage), M4 (mini-mire d'un morceau sans pochette), M5 (« ‹ Films » en lien), M6 (champ de recherche réduit), M8 (thème clair). Sans choix mais pas faits : codec dans le volet « Image et son » (G4), régions pour le lecteur d'écran (M7).

## 0.47.0 (2026-12-14) : lecteur en incrustation d'antenne (audit designer, proposition B et I9)

- **Validé par Cédric sur maquette** (`etudes/maquette_lecteur_antenne.png`, non suivie par git).
- `Picto.qml` (nouveau) : quinze pictogrammes au trait dessinés sur un `Canvas`, grille de 24 (lecture, pause, precedent, suivant, arriere, avant, son, sous_titres, generique, extrait, suite, soiree, image_son, plein_ecran, retour). Pas de fichiers SVG ni de module QtQuick.Shapes : rien à ajouter à l'empaquetage.
- `BoutonPicto.qml` (nouveau) : bouton carré de 2,9 u, libellé (`texte`) en bulle au survol et au focus, `principal` (aplat blanc, lecture et pause seulement), `actif` (filet blanc : soirée, volet ouvert, sous-titres en service, extrait ou générique en cours de marquage), `nombre` (secondes d'un saut).
- `HabillageLecteur.qml` : barre sur une seule ligne en trois groupes (`commandesGauche`, `boutonLecture` au centre, `commandesDroite`) ; plus de seconde ligne en Canapé. « Retour » est un chevron ; le titre en haut à gauche a disparu (choix annoncé à Cédric), le synthé le dit.
- `SyntheTitre.qml` (nouveau) : titre, « année · durée · fin à », filet à l'encre du rayon, 4 s à chaque titre lancé dès que sa durée est connue ; pas sur une chaîne (le bandeau de chaîne est au même endroit).
- `LogoAntenne.qml` (nouveau) : le M en sept barres sans fond, en haut à droite à 60 %.
- Pause : après 5 s sans geste (8 s si la barre est tenue à la télécommande), l'habillage s'efface et laisse l'horloge, le logo et le cartouche « En pause · position sur durée · reprise par Espace » (« OK » en Canapé).
- `Principal.qml` : `boutonsBarre` suit l'ordre de l'écran ; sans cible, la télécommande prend `habillage.boutonLecture`.
- Vu à l'écran : barre et synthé en Bureau et en Canapé, pictogrammes agrandis, pause prolongée, bulle au survol. Pas vu : le focus de la télécommande dans la barre, les boutons précédent, suivant, sous-titres, générique et « À suivre », une chaîne, le mouvement réduit. Un arrêt brutal de Mire à la fermeture (erreur de segmentation) est apparu une fois pendant un essai en pause, pas aux deux essais suivants : à surveiller.
- Jeu d'essai avec un vrai film de dix minutes : scratchpad `don_b` et `films_b` (fabriqué par ffmpeg, peut disparaître).

## 0.47.1 (2026-12-14) : points mineurs de l'audit designer (M2, M4, M5)

- **M2, `MireReglage.qml`** : chaque case d'étape porte son nom (`nomsEtapes` : Écran, Films, Autres rayons, Son, Prêt). En cours : aplat blanc de crête, texte `fond` gras. Faite : `surface2` et filet blanc. À venir : `surface`. Plus d'encre de rayon dans ces cases.
- **M4, `Carte.qml`** : un morceau sans pochette (genre autre que « video », pas d'image) montre une mini-mire des sept encres (`partMiniMire` 0,4 de la case, `opaciteMiniMire` 0,35) et l'initiale du titre. Une vidéo sans image garde son titre dans la case.
- **M5, `FicheTitre.qml`** : le bouton « Retour au rayon » devient le lien `lienRetour` (« ‹ Films », `texte2`, 0,87 u), toujours atteignable au clavier (`activeFocusOnTab`, Entrée).
- **M6 (champ de recherche réduit) : écarté par Cédric**, à ne pas reproposer.
- Vu à l'écran en Bureau : la mire de réglage à l'étape 2, trois morceaux sans pochette, la fiche d'un film. Pas vu : Canapé, focus du lien retour, morceau sans pochette sur l'accueil.
- Reste de l'audit designer : I2 (formats d'image dans une rangée mêlée), M8 (thème clair : décision de Cédric), M1, M7, G4. Aucune compilation CI depuis la 0.44.6.

## 0.47.2 (2026-12-14) : formats d'image dans la rangée mêlée (audit designer, I2, piste B choisie par Cédric)

- **`PageAccueil.qml`** : `Rangee` reçoit `melee` (vrai pour « Ajoutés récemment », seule rangée qui mêle les rayons). Chaque carte y garde le format de son rayon : affiche 10 u pour films et séries, 16/9 de 16 u pour « Vidéos perso », carré 10 u pour la musique.
- **`Carte.qml`** : `hauteurCase` (15 u dans la rangée mêlée) cale l'image en bas de la case, les légendes tombent sur une même ligne ; le contour de focus serre l'image et la légende.
- La piste A de l'audit (même hauteur, largeur variable) est écartée : une vidéo perso y prenait la place de trois films.
- Vu à l'écran en Bureau avec deux vidéos perso, un film et trois morceaux. Pas vu : Canapé, focus télécommande dans cette rangée.
- Reste de l'audit designer : M8 (thème clair : décision de Cédric), M1, M7, G4. Aucune compilation CI depuis la 0.44.6.

## 0.47.3 (2026-12-14) : fin de l'audit designer (M8, G4, M1, M7)

- **M8 : thème clair abandonné** (décision de Cédric). Jetons `clair-*` et mentions retirés de `DESIGN.md` ; `PRODUCT.md` dit « un seul thème, sombre ». À ne pas reproposer.
- **G4** : `lecteur.py` ajoute `codec` à chaque piste de `pistesSon` ; `VoletImageSon.qml` l'écrit en bas du volet, en texte secondaire (« Piste son : français, stéréo · format aac »). La barre de lecture ne dit toujours que la langue et les canaux.
- **M1** : dans `FicheTitre.qml`, « Emplacement » n'écrit que le nom du dossier ; le chemin entier vient au survol (`ToolTip`) et dans le nom accessible.
- **M7** : rangées de l'accueil (`Rangee.nom`) et grille de `PageRayon.qml` annoncées comme listes nommées ; position et temps restant du lecteur dits en clair (`HabillageLecteur.qml`). **La séance avec le Narrateur reste à faire** : rien de cela n'a été entendu.
- Vu à l'écran en Bureau : la fiche (dossier seul), le volet avec le format du son. Pas vu : la bulle du chemin au survol, le Narrateur.
- **L'audit designer est clos**, hors M6 (écarté) et la séance Narrateur. Aucune compilation CI depuis la 0.44.6 (0.45.0 à 0.47.3 en sources seulement).

## 0.47.4 (2026-12-14) : revue à l'écran des versions 0.45 à 0.47, un correctif

- **Correctif** : dans `MireReglage.qml`, `Note` passe de `Text.WordWrap` à `Text.Wrap`. Un chemin Windows (sans espace) sortait du cartouche en Canapé. Reste un détail : Qt coupe après « C: », qui se retrouve seul sur sa ligne quand le chemin est long.
- **Vu à l'écran, conforme** : en Canapé, l'accueil avec la rangée mêlée et son contour de focus, la fiche avec le lien retour pris au clavier (souligné), la mire de réglage et ses cases nommées, le rayon Musique (mini-mires, titres sur deux lignes), le lecteur avec le focus de la télécommande dans la barre (Bas prend lecture/pause, Droite passe au son, bulle au-dessus) ; en Bureau, le rayon Films, la recherche vide et la bibliothèque vide en mire de service.
- **Toujours pas vu** : lecteur sur une chaîne, boutons précédent / suivant / sous-titres / générique / « À suivre », panne d'un morceau ou d'une radio, « Réessayer », mouvement réduit, état d'attente de la mire, bulles au survol (bascule, chemin de la fiche), séance Narrateur.

## 0.47.5 (2026-12-14) : relecture par trois sous-agents avant compilation (0.45.0 à 0.47.4), huit correctifs

Trois relectures en lecture seule (lecteur, pages, empaquetage). Empaquetage : rien à signaler (dossier `qml` embarqué en entier, aucun module QML nouveau, `qmllint` sans erreur). Corrigé :
- **Mire « Pas de signal »** (`Principal.qml`) : les raccourcis du lecteur et le Retour de la bibliothèque portent `!fenetre.panneLecture`. Ils passaient avant les boutons de la mire : OK mettait en pause, les flèches sautaient dans le film, Retour demandait deux appuis. Retour arrière (`Key_Backspace`) ferme la mire ; à sa fermeture hors vidéo en Canapé, le focus revient à la page.
- **Synthé du titre** (`HabillageLecteur.qml`) : `cheminVu` ; l'annonce n'est réarmée que pour un chemin vraiment nouveau (`cheminChanged` est aussi émis quand une image étroite est détectée), et le synthé de l'ancien titre est retiré à chaque changement.
- **Barre du lecteur** : le bouton lecture se décale au lieu d'être recouvert par le groupe de droite (Canapé sur 1280 points, sept ou huit boutons).
- **Profil enfant** (`PageAccueil.qml`) : la rangée « En ce moment » lui est cachée ; elle rouvrait les chaînes, fermées partout ailleurs.
- **Canapé, pages vides** : `entrerContenu` entre dans la mire de service (`mireVide` de `PageAccueil` et `PageRayon`, navigation par `toucheSpatiale`). « Ajouter un dossier » d'un rayon vide était inatteignable à la télécommande.
- **« En ce moment »** : `relireAntenne` garde la tuile choisie et le défilement quand le modèle est remplacé à la minute.
- **Fondu de droite des rangées** : `FonduDroit` rattaché à la liste (`parent: liste`) ; enfant d'une `ListView`, il défilait avec le contenu.
- **Cartes** (`Carte.qml`) : `enAffiche` ; une série entière est en 2/3 comme un film (elle était carrée, avec 5 u de vide dessous) ; une carte « serie: » ne se glisse plus vers une playlist (elle en créait une vide). Rangée paysage : hauteur calculée sur la largeur réelle des cartes.
- Vu à l'écran : rayon Séries et accueil en Canapé, rayon vide pris à la télécommande, « Pas de signal » avec Droite qui passe à « Fermer », lecteur en Bureau.
- **Laissés, à décider ou à surveiller** : le menu d'une carte offre « Étiquettes… », « Retirer cette radio » et « Nouvelle playlist » à un profil enfant (antérieur, décision de Cédric) ; un échec tardif de l'ancien fichier pourrait afficher « Pas de signal » sur le titre suivant (non reproduit) ; tuiles d'antenne périmées une minute au plus après un changement de profil.
- **Sans essai automatique** : signal `echec`, champ `codec`, `Chaines.enCeMoment`, `modele_perso`, les modèles exposés dans `lancer.py`.

## 0.47.6 (2026-12-14) : menu d'une carte en lecture seule pour un profil enfant (piste A choisie par Cédric)

- `Jetons.lectureSeule` (vrai quand `rayonsPermis` est posé, donc en profil enfant). `menuCarte` (`Principal.qml`) ne garde que « Mettre à la suite » : les ajouts aux playlists, « Étiquettes… », « Retirer cette radio » et « Nouvelle playlist avec ce titre » sont cachés. Le bouton « Ajouter à une playlist » de la fiche et le glisser d'une carte (`Carte.qml`) sont coupés de même.
- Vu à l'écran : le profil enfant actif (rail sans Chaînes ni Réglages, accueil sans « En ce moment »). **Pas vu : le menu lui-même** (la touche Menu simulée ne l'a pas ouvert dans l'essai).
- **À décider par Cédric** : la page Playlists reste ouverte à un profil enfant, qui peut donc toujours y créer, vider ou supprimer une playlist.
- À surveiller : en Canapé, la première carte d'une rangée de l'accueil, grossie au focus, est rognée à gauche.

## 0.48.0 (2026-12-14) : le rendez-vous de 20 h 50 (idée 3 de `etudes/IDEES_SUCCES.md`, maquette validée par Cédric)

- **Idées retenues par Cédric** : rendez-vous de 20 h 50 (fait ici), puis poste de famille (idée 1, après publication). **Les interludes tirés des souvenirs perso (idée 2) sont écartés par Cédric le 2026-12-14 : ne pas les reproposer** ; l'attente avant le film reste la mire et l'horloge ; « Fin des programmes » (idée 8) est retenue. **L'arrêt sur image signé (idée 7) est écarté par Cédric le 2026-12-14 : ne pas le reproposer.** Chaque idée passe par une maquette. Le feuillet imprimé de l'idée 3 n'est pas fait.
- **Grille** (`chaines.py`) : `Chaine.film_du_soir` (premier film de l'ordre du jour de Ciné du soir, s'il n'est pas vu) et `Chaine.rendez_vous_s` (réglage). Quand les deux existent, `_grille_a_rendez_vous` remplace la boucle : le film du soir commence pile à l'heure, précédé de `ATTENTE_S` (4 min) d'attente, émission de rayon `RAYON_ATTENTE` sans piste. Aucun film n'est coupé : c'est le premier passage du jour qui absorbe l'écart, pris en cours de route à minuit (`Passage.avance`, dont `point_de_lecture` tient compte). Le film du soir ne repasse pas dans la journée. Tout est vu, ou réglage sur « Aucun » : grille d'avant, inchangée.
- **Écart avec le rapport** : il proposait de remplacer par un interlude l'émission en cours à l'heure du rendez-vous, ce qui pouvait donner plus d'une heure de mire. Le décalage est reporté à minuit à la place.
- **Service** : `Chaines.regler_rendez_vous` (appelé par `lancer.py` comme les heures Jeunesse), `rendezVous()` pour l'accueil (de 18 h, `DEBUT_ANNONCE_S`, à la fin du film), `_ensuite` (le bandeau du lecteur annonce le film du soir à son heure, pas l'attente), `lecture()` rend `{attente: true, chaine, titre, debut, fin, heure}` pendant l'attente ; demandée « depuis le début » dans la grille, l'attente mène au film.
- **Réglage** `rendez_vous` (`"20:50"` par défaut, `"21:10"`, `""` = aucun) : Réglages, Lecture, rubrique Chaînes.
- **Accueil** (`PageAccueil.qml`) : `annonceSoir`, à droite de l'horloge, filet jaune des Films. Avant l'heure : « Ce soir sur la 1 · 20 h 50 », Entrée ouvre la fiche (`fenetre.ouvrirFicheDe`, qui passe par le rayon du film). Après : « En ce moment sur la 1 », Entrée prend la chaîne en route. Cachée au profil enfant. En Canapé on y monte depuis la première rangée (`monterDepuisLesRangees`, `monterDepuisLeBandeau`).
- **Écran d'attente** (`ecranAttente` dans `Principal.qml`, état `fenetre.attente` / `enAttente`, compté dans `voileOuvert`) : barres atténuées, horloge, titre, filet jaune qui avance. À l'heure, un minuteur rappelle `ouvrirChaine`, qui lance le film. Échap ou Retour quitte, haut et bas zappent (raccourcis, doublés par `Keys` : les touches du téléphone et de l'outil d'essai ne passent pas par les raccourcis).
- **Correctif au passage** : les tuiles « En ce moment » relues à la minute ne s'alignaient plus sur la première (présent en 0.47.6). Le décalage du contour passe par `topMargin` de la liste.
- **Essais** : 16 contrôles ajoutés à `essais/test_chaines.py` ; 23 essais conformes.
- **Vu à l'écran** (jeu sans fichiers, Canapé, horloge figée) : annonce à 19 h 12, à 20 h 58 avec le focus, fiche ouverte par Entrée, écran d'attente à 20 h 47, Échap qui rend la main, grille de la page Chaînes.
- **Pas vu** : le départ du film à 20 h 50 (l'horloge d'essai est figée), le zapping depuis l'attente (le jeu d'essai n'a pas de fichiers), le réglage dans la page Réglages, le mode Bureau, la fin d'un film qui enchaîne sur l'attente. `rendezVous()` et `lecture()` n'ont pas d'essai automatique (ils demandent une vraie bibliothèque).
- **Limite** : l'heure du rendez-vous est un réglage du poste ; deux postes réglés différemment n'ont plus la même grille sur la chaîne 1.
- Maquette : `etudes/maquette_rendez_vous.png` (non suivie par git).

## 0.48.1 (2026-12-14) : l'attente du film du soir montre sa fiche et le film de demain (maquette validée par Cédric)

- Remplace les interludes tirés des souvenirs, écartés. Maquette : `etudes/maquette_attente_fiche.png` (non suivie par git).
- `chaines.py` : `Chaine.a_voir` (films non vus en tête de l'ordre du jour), `Chaines._detail_du_film` (« Film, 2010 · 1 h 25 · Drame, Histoire · de Untel », genres et réalisateur lus dans la base, deux genres au plus), `Chaines._film_de_demain` (premier film à voir de l'ordre de demain, celui de ce soir mis à part ; vide s'il n'en reste pas). `lecture()` pendant l'attente rend en plus `chemin`, `detail`, `demain`.
- `ecranAttente` (`Principal.qml`) : avec une fiche (affiche ou résumé), affiche à gauche et textes alignés à gauche (détail, résumé sur cinq lignes au plus) ; sans fiche, l'écran centré de la 0.48.0. Bandeau « Demain à 20 h 50 » sous le cartouche. Le cartouche reste sous le nom de la chaîne dans une petite fenêtre. Aucun appel en ligne : tout vient de `bibliotheque.fiche`.
- Pas d'image de fond en grand : Mire n'enregistre que l'affiche (dit à Cédric).
- Vu à l'écran (Canapé, horloge figée) : les deux cas, avec le bandeau « Demain ». Pas vu : mode Bureau, jour sans film de demain, résumé très long. `_detail_du_film` et `_film_de_demain` n'ont pas d'essai automatique (ils demandent une vraie bibliothèque) ; `a_voir` en a un.

## 0.49.0 (2026-12-14) : « Fin des programmes après ce titre » (idée 8, maquette validée par Cédric)

- Minuterie de sommeil. Bouton `fin_programmes` dans la barre du lecteur (`HabillageLecteur.qml`, pictogramme de mise en veille dans `Picto.qml`), à gauche de « Soirée », absent pour une radio. En service : filet blanc, « fin des programmes à 23:08 » à droite du fil (`fenetre.motDeFin`), et la synthé le confirme.
- `Principal.qml` : `finDesProgrammes`, `finAffichee`, `eteint`, `delaiExtinctionS` (30). `finDeTitre` commence par là : rien ne s'enchaîne (ni file « À suivre », ni épisode suivant, ni retour à l'antenne ; un album sur une chaîne va jusqu'à son dernier morceau). `arreterLecture` retire la minuterie : arrêter soi-même ne doit pas surprendre au titre suivant.
- `mireDeFin` (`MireService`, nouvelle propriété `eclat` qui baisse les barres, 0.35 ici) : compte à rebours, « Rester encore » (aussi Échap et Retour) ou « Éteindre maintenant ». Puis `ecranEteint` : noir, pointeur caché, une touche ou un clic rallume sur l'accueil. Les deux comptent dans `voileOuvert`.
- **Mire ne met pas le poste en veille** (choix validé) : commande différente selon le système.
- Écarts avec la maquette : pas de filet de progression sur la mire de fin (la phrase décompte) ; la mention sous le titre est la synthé de confirmation, passagère.
- Vu à l'écran (Bureau, film de 16 s) : bouton en service, mire de fin, écran éteint, rallumage par une touche. Pas vu : Canapé, « Rester encore », la fin sur une chaîne ou un épisode de série, la musique (le bouton n'est que dans le lecteur vidéo). Aucun essai automatique (tout est en QML).
- Le téléphone ne commande pas la fin des programmes et ne la voit pas.
- Maquette : `etudes/maquette_fin_des_programmes.png` (non suivie par git).

## 0.49.1 (2026-12-14) : tour de contrôle (bugs et lenteurs), trois corrections

- **Lecture sous l'écran éteint** : un titre ou une chaîne lancés du téléphone pendant la mire de fin ou l'écran noir jouaient dessous. `lancer()` et `ouvrirChaine()` (attente) remettent `finAffichee` et `eteint` à faux. Lu dans le code, pas rejoué avec un téléphone.
- **Film du soir qui changeait en pleine soirée** : toute recomposition de la grille (fichier arrivé, playlist, fiche) après que le film a été noté vu en tirait un autre, annoncé « commencé à 20 h 50 ». `Chaines._retenir_film_du_soir()` le retient à partir de 18 h pour la journée (`_film_annonce`, en mémoire : un redémarrage de Mire l'oublie). Les autres passages de la chaîne 1 peuvent toujours changer d'ordre. Quatre contrôles dans `test_chaines.py` (service nourri par une fausse bibliothèque).
- **Recomposition à chaque fichier mesuré** : `mediaMesure` passe par la même attente de 2 s que les fiches ; le changement de profil recompose tout de suite par `profilsChanged`. Mesure : une recomposition coûte 50 ms pour 3 220 titres (sur le fil de l'interface), le reste (accueil, grille, lecture) moins de 1 ms une fois en cache.
- Pages accueil, Chaînes, Films et Réglages ouvertes sur 3 220 titres : aucun avertissement QML.
- **`test_actualisation` instable (une fois sur cinq dans la suite complète)** : l'essai fermait la base et effaçait son dossier pendant que le fil des vignettes sondait encore les fichiers copiés, puis sortait par l'arrêt ordinaire de Python avec un lecteur mpv ouvert. Il attend maintenant la fin des sondes et sort par `os._exit`, comme `test_bibliotheque` et l'appli. Le code non nul n'a pas été reproduit (0 sur 30 avant correction) ; la trace du fil de fond, vue 2 fois sur 30 avant, 0 sur 30 après. L'appli n'est pas concernée (`lancer.py` sort déjà par `os._exit`). `test_disparus` et `test_generiques` lancent aussi des parcours sans cette précaution, sur de faux fichiers : pas touchés.

## 0.49.2 (2026-12-14) : case de la chaîne cliquable dans la grille (demande de Cédric)

- Page Chaînes : un clic sur la case d'une chaîne (numéro et nom) choisit son programme en cours, comme un clic sur son bloc : le panneau le montre, le focus va au bouton « Prendre en cours de route ». Survol : fond `surface2` et main. Une chaîne en relâche ou fermée à cette heure n'a rien à choisir : sa case reste inerte. Souris seulement ; la télécommande passe toujours par les blocs.
- Vu à l'écran (Bureau, clic sur « Jamais vus »). Pas vu : Canapé, chaîne en relâche.
- Télécommande du téléphone : le QR code porte le code à six chiffres, scanner suffit à relier. Cédric a demandé de **garder ce comportement**.
- Compilation d'essai de la 0.49.1 réussie (Windows, Linux, macOS), installeur Windows installé et lancé par Cédric : fonctionne.
- **Quota des paquets de compilation** (2026-12-14) : la compilation d'essai de la 0.49.2 a construit et testé les trois paquets, mais GitHub a refusé de les stocker (quota plein : 37 paquets, 4 Go en trois jours). 34 anciens paquets supprimés avec l'accord de Cédric, conservation ramenée de 14 à 3 jours dans `build.yml`. La 0.49.2 reste à recompiler une fois le quota recalculé (6 à 12 h).

## 0.49.3 (2026-12-14) : la page Chaînes ne remonte plus en haut toute seule (signalé par Cédric)

- `PageChaines.relire()` remplaçait la grille d'un bloc : la liste revenait en haut et le bloc tenu par la télécommande perdait le focus. Cela arrive à chaque `chaines.change`, donc toutes les 2 s pendant la recherche des fiches ou l'indexation (cas d'une installation neuve), et à chaque demi-heure. La relecture garde maintenant le défilement et rend le focus au programme choisi (`grilleALeFocus()`, `entrerGrille()`).
- Vu à l'écran : focus descendu sur la chaîne 12, relecture forcée par une minuterie d'essai (retirée), défilement et focus conservés. Pas vu sur une vraie recherche de fiches.
- Cédric a dit « dans l'onglet » sans le nommer : j'ai supposé Chaînes. Les pages de rayon n'ont pas été regardées pour ce défaut.

## 0.49.4 (2026-12-14) : une série dont chaque saison passait pour une série à part (Code Quantum, signalé par Cédric)

- Cause : dossiers de saison nommés « Code Quantum Saison 02 » et fichiers « S02E03 Titre.avi ». Le dossier n'était pas reconnu comme dossier de saison (`_DOSSIER_SAISON` n'accepte que « Saison 2 » seul) : il donnait son nom entier à la série. La recherche en ligne de « Code Quantum Saison 03 » ne trouvait rien. La saison 1 marchait parce que ses fichiers portent le nom de la série.
- `noms.py` : `_SAISON_EN_FIN` et `sans_saison()` ; `analyser()` retire la saison du dossier qui nomme la série et y lit le numéro de saison ; `series_a_reunir()` réunit les noms qui ne diffèrent que par cette saison, le nom sans saison passant devant même s'il a moins d'épisodes (et retenu même si aucun épisode ne le porte). « S02 » collé à un nom n'est pas pris, pour ne pas toucher de vrais titres.
- `Bibliotheque._reunir_series()` : sans épisode modèle sous le nom retenu, la fiche repart « à chercher ». Les bases existantes se corrigent seules au lancement (appel déjà en place).
- Mesuré sur la base réelle de Cédric, en lecture seule : 7 219 épisodes, 87 à renommer, tous de Code Quantum, aucun autre titre touché. Pas rejoué dans l'appli sur sa base : à voir après installation (les saisons 2 à 5 reprennent la fiche de la saison 1 ; la fiche choisie à la main pour la saison 2 est remplacée par celle-ci).
- Essais : trois cas dans `test_noms.py`.

## 0.49.5 (2026-12-14) : plein écran (demande de Cédric : barre des tâches restée par-dessus sur un PC)

- Les trois entrées (F11, double-clic sur l'image, bouton de la barre de lecture) passent par `Principal.basculerPleinEcran()`. En sortant, la fenêtre revient à son état d'avant : une fenêtre agrandie ne retombe plus en 1440×900.
- Après le passage en plein écran, la fenêtre redemande le premier plan (`raise()`, `requestActivate()`) : Windows ne range sa barre des tâches que devant une fenêtre active qui couvre l'écran. **Cause supposée, défaut non reproduit ici** : à revoir sur le PC où c'est arrivé.
- Mesuré à l'écran (2560×1440) : fenêtre → plein écran 2560×1440 → fenêtre 1440×900 ; agrandie → plein écran → agrandie.
- Pas changé, à proposer : en mode Bureau, Échap pendant une vidéo arrête la lecture sans sortir du plein écran ; le bouton plein écran n'existe que dans le lecteur vidéo (ailleurs : F11).

## 0.49.6 (2026-12-14) : Échap sort d'abord du plein écran (choix de Cédric)

- Mode Bureau, vidéo ouverte : en plein écran, Échap revient à la fenêtre et la vidéo continue ; un second appui arrête la lecture. Hors plein écran et en Canapé : rien ne change. L'aide (F1) le dit.
- Lancement sans erreur QML et 23 essais conformes. **Pas rejoué au clavier** : les touches simulées n'atteignent pas les raccourcis ; à essayer à la main.

## 0.50.0 (2026-12-15) : sur Mac, un partage réseau se monte tout seul (retour d'un testeur, choix de Cédric)

- Retour : sur Mac, Mire voyait le partage SMB d'un Raspberry mais le sélecteur de dossier s'ouvrait vide tant que le partage n'était pas monté à la main. Cause : « Y choisir un dossier » ouvrait `file://poste/partage`, adresse que seul Windows comprend.
- `reseau.py` : `ouvrir_partage()` décide selon le système. Windows : inchangé. Mac : cherche le partage dans la sortie de `mount`, sinon le fait monter par macOS (`osascript`, `mount volume`, adresse passée en argument), puis ouvre le sélecteur dans `/Volumes/…`. Linux : message seulement (le montage dépend du bureau). L'identifiant reste demandé et gardé par le système.
- Source hors ligne sur Mac : tant qu'une source est montée, `verifierSources` relève l'adresse de son partage (réglage `partage@<chemin>`, compte sans mot de passe). Démontée, elle s'affiche « Non monté » avec un bouton « Reconnecter » (`Reseau.remonter`).
- Essais : `essais/test_reseau.py` (lecture de la sortie de `mount`, 13 cas). Page Réglages ouverte sous Windows avec une source, sans avertissement QML.
- NON VÉRIFIÉ : rien de ce qui est propre au Mac n'a tourné sur un Mac (`osascript`, forme réelle de `mount`, bouton Reconnecter). C'est le testeur qui confirmera sur une compilation d'essai. Si le système remonte le partage sous un autre nom (`/Volumes/Films-1`), la source restera hors ligne.
- Demandé par Cédric, à maquetter avant tout code : la mire de fin des programmes doit devenir « la vraie mire ronde » (mire à cercle central).

## 0.51.0 (2026-12-15) : la mire de fin des programmes devient une mire ronde (demande de Cédric, maquette validée)

- `qml/MireRonde.qml` (nouveau) : grille, créneaux au bord, cercle portant le titre, un damier, les sept encres, l'heure d'antenne sur la croix de centrage, les traits de netteté, l'échelle de gris, la phrase et la marque. Dessin fixe peint dans un `Canvas` (rognage en cercle), textes et boutons par-dessus à plein éclat. Dessin original dans l'esprit des mires à cercle, pas la copie d'une mire existante.
- `Principal.qml` : l'écran de fin emploie `MireRonde` au lieu de `MireService` (mêmes boutons, même éclat de 0,35). Les écrans vides, d'attente et de panne gardent `MireService`.
- Délai avant extinction : 30 s → 60 s (`delaiExtinctionS`), Cédric ayant demandé de rallonger l'affichage sans donner de durée : valeur choisie par moi, à ajuster.
- Essai d'écran : `MIRE_VUE=fin` montre la mire de fin. Vu en Bureau, fenêtre 1440×900, heure figée : conforme à la maquette (`etudes/maquette_mire_ronde_*.jpg`, capture `etudes/mire_ronde_0.51.0.jpg`).
- Écarts avec la maquette : grille centrée sur le cercle ; boutons à la taille des boutons de Mire, donc plus petits.
- NON VÉRIFIÉ : mode Canapé (éclat encore multiplié par 0,7), très petite fenêtre, compte à rebours jusqu'à l'extinction, lecteur d'écran.

## Publication sans paquet de compilation (2026-12-15, workflow seul, pas de nouvelle version)

- Constat : la publication de la 0.51.0 lancée par Cédric a échoué sur les trois systèmes au dépôt des paquets (« Artifact storage quota has been hit »), comme la 0.49.2. Le compte gardait environ 2 Go de paquets sur sept dépôts (mire 660 Mo, TransfertPrismes 633, PodAdmin 333, PodTeleverseur-2.0 179, carnet-imprimantes 112, EnqueteGen 94, RamWatch 13). Les six paquets de Mire ont été supprimés avec son accord ; les autres dépôts n'ont pas été touchés.
- `build.yml` : en publication, un job `brouillon` ouvre une release en brouillon sur `mire-releases` ; Windows et Mac y attachent leur fichier (`gh release upload`), puis `release` la rend visible et écrit `version.json`. Plus aucun paquet en publication. En compilation d'essai, rien ne change (paquets à 3 jours).
- Décision de Cédric : le `.dmg` Mac est publié sur le dépôt public à côté de l'installeur Windows et y reste. Linux reste en essai seulement. Conséquence : une compilation Mac en échec bloque désormais la publication.
- NON VÉRIFIÉ : ce chemin ne peut s'essayer qu'en publiant. Seule la structure du fichier a été contrôlée (YAML lu, dépendances des jobs). Points à surveiller à la première publication : `gh release upload` et `download` sur un brouillon, droits de `RELEASES_TOKEN`. Un brouillon laissé par une tentative échouée est repris à la suivante.

## 0.51.0 publiée (2026-12-15)

- Publication lancée par Cédric, réussie du premier coup par le nouveau chemin (brouillon de release) : `mire-releases` porte la v0.51.0 avec `Mire-Windows-Setup.exe` (64 Mo) et `Mire-macOS.dmg` (85 Mo), `version.json` annonce 0.51.0. Mise à jour en un clic : toujours pas vue de bout en bout sur un poste.

## 0.52.0 (2026-12-15) : lot « lecture » (étude `etudes/PETITES_CHOSES.md`, maquette validée)

- Le volet du lecteur a deux onglets : « Image et son » (inchangé) et « Pistes et vitesse » (`VoletImageSon.qml`). Les décalages ont changé d'onglet.
- Pistes retenues par série : une piste son ou de sous-titres choisie à la main dans un épisode (volet ou boutons de la barre) est retenue par langue pour la série (`Reglages.pistesDeSerie`, clé `series` de `reglages.json`), et reprise à l'ouverture de chaque épisode (`LecteurMpv.vouloirPistes`, `_appliquer_pistes_voulues`). « Aucun sous-titre » se retient aussi. Une piste sans langue n'est pas retenue. Pour un film, le choix ne vaut que pour la lecture en cours.
- Deuxième sous-titre, en haut de l'image (`secondary-sid` de mpv), proposé dès qu'un fichier a deux pistes de sous-titres ; retenu par série comme les autres. Sans choix retenu, il est éteint à chaque titre.
- Vitesse de lecture : 0,75 à 2, revient à 1 à chaque titre, cachée sur une chaîne.
- Décalage du son par titre (`decalageSonTitre`) : il s'ajoute à celui de la sortie audio.
- Essai d'écran : `MIRE_LIRE=1` dans le rayon Séries ouvre maintenant la première série et lit son premier épisode (avant : « Pas de signal », la carte n'étant pas un fichier).
- Vérifié : sur deux épisodes d'essai à deux pistes son et deux sous-titres, clics dans le volet (son anglais, sous-titres français, deuxième anglais, vitesse 1,25), les deux sous-titres à l'image, `reglages.json` relu ; à la réouverture, pistes reprises, vitesse à 1, décalage du titre retenu (capture `etudes/lot_lecture_0.52.0.jpg`). `test_reglages.py` complété, 24 essais conformes.
- Écarts avec la maquette : les deux onglets ne prennent pas toute la largeur du volet ; libellés des pistes en minuscules avec les canaux (« anglais, mono »), comme dans la barre.
- NON VÉRIFIÉ : passage automatique à l'épisode suivant (seule la réouverture du même épisode a été vue), sous-titres en image (PGS, DVD) comme deuxième sous-titre, mode Canapé et navigation à la télécommande dans le nouvel onglet, vitesse avec la minuterie « fin à » (l'heure de fin affichée ne tient pas compte de la vitesse).
- Demandé par Cédric, à maquetter : donner aux radios un emplacement à elles, hors du rayon Musique (pistes : entrée « Radios » dans le menu, rangée dans la page Chaînes, filtre dans Musique).

## 0.52.1 (2026-12-15) : les quatre écarts du lot lecture, corrigés à la demande de Cédric

- Onglets du volet sur toute la largeur (`Choix.etale`). Pistes écrites « Anglais 5.1 » dans le volet (`VoletImageSon.nomDePiste`) ; la barre garde sa phrase.
- Une piste sans langue est retenue par son rang (« #2 », `MARQUE_DE_RANG`). Défaut trouvé au passage et corrigé : sans rien de retenu, `_appliquer_pistes_voulues` prenait la première piste sans langue pour « la bonne » et forçait son et sous-titres.
- Temps restant et heure de fin divisés par la vitesse (`Principal.resteReel`).
- Essais : `essais/test_pistes.py` (faux mpv, 6 cas). Vu à l'écran sur deux épisodes sans langue : pistes « #2 » retenues, reste 0:07 pour 14 s à vitesse 2 (`etudes/lot_lecture_0.52.1.jpg`).
- NON VÉRIFIÉ : inchangé par rapport à la 0.52.0 (épisode suivant automatique, Canapé, sous-titres en image).

## 0.53.0 (2026-12-15) : les radios ont leur rangée dans la page Chaînes (maquette `etudes/maquette_radios.jpg` validée)

- `PageChaines.qml` : rangée « Radios » sous le titre (composant `TuileRadio`), une tuile par radio, « À l'écoute » et barres sur celle qu'on entend, dernière tuile « Ajouter une radio » (absente en profil enfant). La grille s'appelle « Chaînes de la maison ». Clic droit ou touche Menu : le menu de carte (« Retirer cette radio »).
- Le rayon Musique ne montre plus les radios et n'a plus le bouton « Ajouter une radio ». Dans la base, une radio garde `rayon = Musique` (télécommande et sauvegardes inchangées) ; `Bibliotheque.radiosRangees()` et le signal `radiosChanged` servent la rangée.
- Ligne sous le nom : `radios.genre_lu` prend la première étiquette de l'annuaire qui parle de contenu (les mots techniques, « hls », « aac », sont passés), à défaut le pays ; rangée dans `sous_titre`. Les radios déjà rangées et les adresses collées affichent « En direct ».
- Correctif de la 0.52 : `lecteur.vitesse` lisait mpv après son arrêt (erreur dans le journal à la fermeture) ; la vitesse est gardée dans `_vitesse`.
- Vérifié : page Chaînes en Bureau avec quatre radios et trois chaînes, clic sur une tuile (lecture lancée, « À l'écoute », barre du bas « En direct »), clic sur « Ajouter une radio » (panneau ouvert), rayon Musique sans radio ni bouton (capture `etudes/radios_0.53.0.jpg`). `test_radios_extraits.py` complété, 25 essais conformes.
- Écarts avec la maquette : tuile d'ajout à bord plein (pas en pointillé), barres de la tuile à l'écoute jointives, texte d'explication et panneau du programme gardés entre la rangée et la grille.
- NON VÉRIFIÉ : barres qui battent dans la tuile (plates sur la capture, comme dans la barre du bas), ajout réel depuis l'annuaire avec son genre, clic droit et « Retirer », mode Canapé et télécommande (flèches entre tuiles, haut et bas vers le panneau), profil enfant, rangée plus large que l'écran.
- Limite : la rangée prend environ 190 px à la grille des chaînes en Bureau.

## 0.53.1 (2026-12-15) : rangée des radios compacte (validée par Cédric sur capture réelle, `etudes/radios_compactes_projet.jpg`)

- Tuiles de 4 u de haut et 15 u de large : barres à gauche, nom et genre à droite ; « À l'écoute » remplace le genre. Tuile d'ajout à bord pointillé (`Canvas`). Le texte d'explication de la page ne s'affiche plus que sans chaîne. La grille regagne environ 105 px.
- Vérifié : capture en Bureau, radio à l'écoute, barres qui battent (tuile et barre du bas) ; 25 essais conformes.
- NON VÉRIFIÉ : inchangé (Canapé, télécommande, clic droit « Retirer », ajout réel depuis l'annuaire, profil enfant, rangée plus large que l'écran).
- Écartées par Cédric au profit de celle-ci : radios en lignes de la grille, onglets « Chaînes / Radios » (ne pas reproposer sans demande).

## Essai du mode Canapé (2026-12-15, sur la 0.53.1, bibliothèques d'essai, fenêtre 1440×900)

- Vérifié aux flèches (gestes `touche` et `photo`, `MIRE_OUVERTURE=aucune`, `"canape": "oui"` dans `reglages.json`) : page Chaînes, colonne → grille → bouton du panneau → radios → « Ajouter une radio » → retour au panneau ; volet du lecteur, onglet « Pistes et vitesse » choisi, son et sous-titres choisis et retenus pour la série, vitesse 0,75 avec temps restant ajusté. Planche `etudes/canape_0.53.1.jpg`.
- Constat : en Canapé, la rangée des radios et ses deux titres prennent environ 210 px ; à 900 px de haut il ne reste qu'une chaîne et demie visible (environ trois et demie sur un téléviseur 1080p). Proposé à Cédric : en Canapé, « Radios » sur la même ligne que le titre de la page et pas de titre « Chaînes de la maison ». En attente.
- Constat ancien, non touché : à droite de la dernière option d'une rangée, la flèche droite saute vers le bouton le plus proche ailleurs dans le volet.
- NON VÉRIFIÉ : clic droit « Retirer cette radio », profil enfant, ajout réel depuis l'annuaire, un vrai téléviseur.

## Lot « bibliothèque » (7, 10, 11 de `etudes/PETITES_CHOSES.md`) : maquette `etudes/maquette_lot_bibliotheque.jpg` envoyée, en attente de validation

- À savoir avant de coder : un épisode n'a pas de résumé à lui (le résumé est celui de la série), donc « résumé caché » n'a pas d'objet aujourd'hui ; rien ne repère encore les bonus (`noms.py` et `bibliotheque.py` ne connaissent ni Extras ni -trailer).
- 8 (sagas) et 9 (versions d'un film) : ensemble, après la diffusion. 12 (enchaînement sans blanc) : Cédric écoute d'abord un album live dans Mire.

## 0.54.0 (2026-12-15) : lot « bibliothèque » (7, 10, 11 de `etudes/PETITES_CHOSES.md`, maquette `etudes/maquette_lot_bibliotheque.jpg` validée)

- Épisodes pas encore vus : réglage `episodes_flous` (Réglages › Bibliothèque › « Ce que Mire montre »). `Carte.qml` floute l'image (`MultiEffect`) et écrit « Pas encore vu » pour une vidéo du rayon Séries ni vue ni commencée ; la jaquette d'une série reste nette. Vaut partout où il y a une carte (série ouverte, accueil).
- Bonus d'un film : `bonus.py` (chemins seuls) reconnaît les dossiers Extras, Featurettes, Behind The Scenes, Deleted Scenes, Interviews, Trailers, Bonus posés dans le dossier du film, et les fichiers voisins en `-trailer`, `-featurette`… Colonne `bonus_de` ; la vue `presents` les écarte (rayons, accueil, recherche, chaînes, playlists, téléphone, fiches TMDB). `Bibliotheque._rattacher_bonus` passe à chaque parcours et au lancement ; `bonusDe` sert la ligne « Bonus » de `FicheTitre.qml`, un clic lit le bonus seul.
- Accueil : réglage `accueil_sans_vus`, pour « Ajoutés récemment » et « Vidéos perso » (`regler_accueil_sans_vus`).
- Vérifié : série d'essai (un épisode vu net, deux non vus floutés), page d'un film avec trois bonus, rayon Films sans eux, lecture d'un bonus au clic, section des réglages (planche `etudes/lot_bibliotheque_0.54.0.jpg`) ; `test_bonus.py` (11 cas), `test_lot_bibliotheque.py` (8 contrôles), 27 essais conformes.
- Écarts avec la maquette : cartes d'épisode en format affiche (comme avant), pas en 16/9 ; pas de « Résumé caché » (un épisode n'a pas de résumé à lui) ; libellés des réglages « Image nette / Image floutée » et « Tout montrer / Cacher le vu » au lieu de Non / Oui ; réglages rangés dans la section Bibliothèque.
- NON VÉRIFIÉ : le flou sur une vraie bibliothèque et sur une carte de l'accueil, l'accueil sans le vu à l'écran (seulement par l'essai), le mode Canapé pour la ligne Bonus, une bibliothèque existante au premier lancement après mise à jour (le rattachement des bonus y passe au lancement, essayé seulement sur base neuve), les bonus côté téléphone.
- Limites : un dossier Extras à côté de plusieurs films, ou un bonus sans film reconnaissable, reste un titre ordinaire ; seul le rayon Films a des bonus ; les noms « Other », « Scenes », « Shorts » ne sont pas reconnus (trop courants pour de vrais films) ; un bonus déjà commencé ne paraît pas dans « Reprendre ».

## 0.54.1 (2026-12-15) : page Chaînes resserrée en Canapé (demande de Cédric après l'essai Canapé)

- En Canapé, avec des radios à montrer (`PageChaines.enLigne`) : le titre « Chaînes » passe à gauche de la rangée des radios (`ligneRadios`), les titres « Radios » et « Chaînes de la maison » se taisent. Le mode Bureau ne change pas.
- Vérifié à 1440×900 en Canapé : trois chaînes visibles au lieu d'une et demie ; flèches colonne → grille → panneau → radios → « Ajouter une radio » → panneau (planche `etudes/chaines_canape_0.54.1.jpg`) ; 27 essais conformes.
- Limite : à côté du titre, deux tuiles seulement se voient sans défiler à cette largeur (davantage sur un téléviseur). NON VÉRIFIÉ : un vrai téléviseur.
- Piège d'essai : en Canapé, laisser 4 s avant la première touche simulée et 700 ms entre deux, sinon le focus n'est pas encore posé.

## Programme décidé le 2026-12-15 (Cédric : « tu m'intègres aussi ce que tu dis à faire après diffusion »)

Tout se fait, par lots, maquette validée avant chaque lot à écran. Numéros : P = `etudes/PETITES_CHOSES.md`, A = `etudes/AUTRES_IDEES.md`.

1. Lot séries : ÉCARTÉ par Cédric le 2026-12-15, ne pas reproposer A1 (épisode au hasard, série en vrac : doublon des chaînes) ni A2 (« J'arrête cette série »). Seul A3 est gardé, livré en 0.55.0.
2. Journal des lectures (prérequis de A7), invisible ; le bilan « L'année sur Mire » viendra fin 2027.
3. A4 neige au zapping (maquette animée d'abord ; un son de souffle à fabriquer).
4. Lot regroupements : P8 sagas et P9 versions d'un film, ensemble (ils changent la façon de réunir les titres ; P8 ajoute un appel TMDB par film).
5. A9 fichiers qui posent problème (la sonde ne note pas ses échecs : à enregistrer d'abord).
6. A6 « Dans la lignée de ce morceau ».
7. A5 chaîne Guide.
- A8 cartes à scanner et P13 paroles synchronisées : absents de la liste retenue par Cédric, ne pas les lancer sans demande.
- P12 enchaînement sans blanc : attend l'écoute d'un album live par Cédric.
- Rien de publié depuis la 0.51.0 : 0.52.0 à 0.54.1 attendent une compilation (lancée par Cédric).

## 0.55.0 (2026-12-15) : fin des programmes après 2 ou 3 épisodes (A3)

- `Principal.titresAvantFin` (0 à 3) remplace le booléen ; `finDesProgrammes` en découle. Pendant un épisode lu hors chaîne (`finParEpisodes`), le bouton de fin des programmes ouvre un panneau dessiné dans `HabillageLecteur.qml` (après cet épisode, après 2, après 3, ne pas arrêter). Pour un film, un morceau ou une chaîne : bascule comme avant.
- `finDeTitre` : tant qu'il reste des épisodes demandés, le suivant part tout de suite, quel que soit le réglage « Enchaîner » ; série finie avant le compte : fin des programmes. L'heure annoncée (« vers ») compte les épisodes suivants à la durée de celui en cours.
- Piège : un `Menu` (fenêtre surgissante) ouvert pendant une lecture fait tomber l'appli (erreur de segmentation) ; d'où le panneau dessiné dans l'habillage.
- Vérifié sur la série d'essai de trois épisodes : panneau ouvert, « Après 2 épisodes » choisi, annonce « Dans 2 épisodes, vers 21:54 », E01 et E02 lus, E03 intact, mire de fin affichée (planche `etudes/fin_apres_episodes_0.55.0.jpg`) ; 27 essais conformes.
- Écart avec la maquette : le bouton est celui de la barre (pictogramme marche/arrêt), pas une lune.
- NON VÉRIFIÉ : le panneau aux flèches en Canapé, « Après 3 épisodes », une série qui finit avant le compte, la télécommande du téléphone (elle n'a pas ce bouton). Limite : Échap ne ferme pas le panneau, il faut recliquer le bouton ou choisir une ligne.

## 0.56.0 (2026-12-15) : journal des lectures, invisible (prérequis de A7 « L'année sur Mire »)

- `seances.py` : table `seances` dans la base de la bibliothèque (chemin, titre, rayon et genre recopiés, début, secondes réellement passées, terminé, profil, chaîne d'origine). `Seances` écoute `lecteur.cheminChanged`, compte une seconde par seconde hors pause, écrit la séance dès 30 s puis toutes les 30 s, et la clôt au titre suivant ou à la fermeture (`aboutToQuit`). L'interface annonce la chaîne par `seances.situer` (`onChaineSuivieChanged`).
- Choix validés par Cédric : radios comprises, rien sous 30 s, rien ne sort du poste. Rien n'affiche le journal ; le bilan est à faire fin 2027.
- Vérifié : `test_seances.py` (11 contrôles, faux lecteur) ; une vraie écoute de radio de 44 s dans Mire, retrouvée dans la base (`FIP, Musique, radio, 44 s`) ; 28 essais conformes.
- NON VÉRIFIÉ sur une vraie lecture : l'origine « Chaîne N », le profil actif, un film vu jusqu'au bout (seulement par l'essai), une base existante à la mise à jour (la table se crée au lancement).
- Limites : les secondes sont d'horloge (à vitesse 2, une heure de film compte trente minutes) ; un titre relu aussitôt après lui-même reste dans la même séance ; changer de profil en cours de lecture garde le profil du début.

## 0.57.0 (2026-12-15) : neige au zapping (maquette animée `etudes/maquette_neige_zapping.mp4`, variante B « décrochage » choisie par Cédric)
- **Ce que c'est** : en changeant de chaîne aux touches (haut, bas, page, boutons « Chaîne + / − », depuis l'écran d'attente aussi), la neige monte sur l'image (150 ms), couvre l'écran (200 ms au moins), puis se retire pendant que la nouvelle image roule jusqu'à sa place (150 ms). Un souffle l'accompagne. Une chaîne ouverte depuis la grille ou l'accueil arrive sans neige.
- **Code** : `qml/NeigeZapping.qml` (les trois temps, publie `active` et `roulis`), `Principal.qml` (`zappe`, `neigeAuZapping`, `transform: Translate` sur la vidéo, souffle sur `onActiveChanged`), `lecteur.py` (signal `titreCharge`, `souffler` / `taireSouffle` : un troisième mpv gardé en pause, source lavfi `SOUFFLE_DE_NEIGE`, aucun fichier son embarqué), `icone/neige.png` (fabriquée par `essais/fabriquer_textures.py`), réglage `neige_zapping` (oui par défaut ; Réglages > Lecture > Chaînes). Coupée en mouvement réduit ; souffle muet si le son est coupé, au volume de Mire sinon.
- **Écarts avec la maquette** : la neige pleine dure jusqu'à l'arrivée de l'image (elle couvre le noir du chargement ; plafond 2,5 s) ; mesuré 0,72 s au total sur le poste d'essai au lieu de 0,5 s (l'ouverture du fichier fige l'interface un instant) ; l'image de départ n'est pas retenue 150 ms, la chaîne s'ouvre tout de suite.
- **Vérifié** : captures de la fenêtre aux trois temps (`etudes/neige_zapping_0.57.0.jpg`), réglage sur « non » : pas de neige ; 28 essais conformes.
- **NON vérifié** : le souffle à l'oreille (ni son niveau ni son retard au premier zapping, où le troisième mpv se crée) ; la ligne du réglage à l'écran ; zapping rapide en série ; Canapé ; NAS lent ; Mac.
- **À surveiller** : un plantage à la fermeture sur 24 lancements d'essai (fermeture forcée par `MIRE_QUITTER` en pleine neige), non reproduit sur 18 autres. Cause inconnue : peut venir du troisième mpv comme d'une fermeture pendant un chargement.
- **Suite du programme** : 3. Sagas et versions d'un film ; 4. Fichiers qui posent problème ; 5. « Dans la lignée de ce morceau » ; 6. Chaîne Guide.

## 0.58.0 (2026-12-16) : sagas et versions d'un film (maquette `etudes/maquette_sagas_versions.jpg`, validée par Cédric, qui a ajouté : les sagas passent au Marathon, film par film)
- **Versions** : plusieurs fichiers du même film (même `fiche_id` TMDB, même rayon) ne font qu'une carte, « 1982 · 3 versions ». Les autres sont masqués par la vue `presents` (`version_de` = chemin de la version principale ; `versions` = leur nombre, sur la principale). La principale : celle choisie (`version_choisie`), sinon la meilleure définition annoncée par le nom du fichier, sinon le plus gros fichier (`sagas.principale`). Page du film : ligne « Version », un bouton par version (montage, durée, définition, poids) ; cliquer en retient une autre (`choisirVersion`), sa carte remplace l'ancienne et les playlists suivent. « Vu » vaut pour le film entier. « Partie 1 », « CD2 » ne sont pas des versions (`noms.est_une_partie`). Refait par `_reunir_versions` au lancement, après chaque parcours, à chaque fiche rangée, au retrait d'un dossier.
- **Sagas** : collection TMDB du film (`belongs_to_collection` de `/movie/{id}`), rangée dans `saga_id` (NULL : pas demandée ; 0 : pas de saga), `saga`, `sortie` (date de sortie). Les fiches déjà rangées sont complétées en fond, un appel par film, une fois (`sans_saga`, cible `collection:` dans `fiches.py`). Dès deux films possédés, la saga tient en une carte dans le rayon (bandeau « SAGA », pile d'affiches, genre `saga`, chemin `saga:<id>`), rangée à son nom ; ses films n'y sont plus un par un, la recherche les trouve toujours. Page d'une saga (`montrerSaga`, `ficheSaga`, `Principal.sagaOuverte`) : films numérotés dans l'ordre de sortie, bouton « Lire la suite · titre » sur le premier pas encore vu, la lecture enchaîne. L'accueil (« Reprendre ») propose le film suivant une fois le précédent vu. Échap ou « Tous les films » referme.
- **Marathon** : le tirage du week-end se fait parmi les saisons longues et les sagas (`chaines._sagas`) ; une saga passe film par film, dans l'ordre de sortie. Sous-titre : « Le week-end : une saison ou une saga d'affilée ».
- **Code** : `sagas.py` (règles, sans base ni interface), `noms.py` (`edition_de`, `definition_de`, `est_une_partie`), `bibliotheque.py`, `fiches.py` (`saga_de`), `chaines.py`, `Carte.qml`, `PageRayon.qml` (en-tête de saga), `FicheTitre.qml`, `Principal.qml`. Essais : `essais/test_sagas.py` (41 contrôles), base d'écran `essais/fabriquer_bibliotheque_sagas.py`, levier `MIRE_SAGA=<id>`.
- **Écarts avec la maquette** : la version lue est un bouton plein, sans le mot « choisie » ; la carte d'un film à versions montre aussi la durée (« 1982 · 3 versions · 1:57… », coupée) ; l'affiche de la saga est celle de son premier film ; la définition vient du nom du fichier, pas du fichier lui-même.
- **Vérifié** : 29 essais conformes ; trois captures sur la base d'essai (rayon, page d'une saga, page d'un film à trois versions : `etudes/sagas_0.58.0_*.jpg`).
- **NON vérifié** : la vraie bibliothèque (noms réels des versions, appels TMDB réels pour les sagas) ; clic réel sur une autre version ; lecture enchaînée d'une saga ; Canapé et télécommande dans la page d'une saga ; Marathon à l'antenne avec une saga ; Mac.
- **Limites** : un même film rangé dans deux rayons garde deux cartes (un profil enfant a besoin de la sienne) et paraît deux fois dans sa saga ; le téléphone (télécommande) liste les films un par un, sans cartes de saga ; un film dont le nom ne dit rien de sa définition est départagé par son poids.
- **Suite du programme** : 4. Fichiers qui posent problème ; 5. « Dans la lignée de ce morceau » ; 6. Chaîne Guide.

## 0.59.0 (2026-12-16) : fichiers à vérifier (maquette `etudes/maquette_fichiers_a_verifier.jpg`, validée par Cédric)
- **Constats** (`constats.py`, règles sans base ni interface) : `vide` (0 octet), `illisible` (rien de lu), `sans_son`, `sans_image`, `coupe` (lecture arrêtée à plus de 2 min de la durée annoncée), `double` (même taille et même durée à la seconde, dans deux dossiers). Groupes de la page : « Ne s'ouvre pas » (vide et illisible), « Sans le son », « Sans image », « Arrêté avant la fin », « En double ».
- **Sonde** (`sonde.py`) : observe `track-list` de mpv et rend un quatrième argument à `sur_fin`, le constat. Fichier hors d'atteinte (`stat` en erreur : disque éteint, NAS endormi) : `constats.INCONNU` (« ? »), rien n'est écrit, le fichier sera repris.
- **Base** : colonnes `constat` (NULL : jamais relevé ; vide : rien à dire), `coupe_a` (position de l'arrêt), `constats_ignores` (« code@taille », séparés par des virgules : un constat ignoré revient si la taille change). Au lancement, tout fichier présent dont `constat` est NULL repasse une fois à la sonde (toute la bibliothèque au premier lancement de la 0.59.0, en fond). Les doubles sont calculés à la demande, pas rangés.
- **Lecteur** : signal `coupe(chemin, position, durée)` émis dans `_sur_fin` quand le bout du fichier arrive loin de la durée ; branché sur `Bibliotheque.noterCoupure` dans `lancer.py`. Le titre reste noté « vu » comme avant.
- **Interface** : Réglages, section Sources, ligne « Fichiers à vérifier · n fichiers sur N » et bouton « Voir » (« Rien à signaler » sans bouton). `PageAVerifier.qml`, montrée à la place des Réglages (`PageReglages.aVerifierOuvert`) : lignes groupées par raison, boutons « Ouvrir le dossier » (`ouvrirDossierDe`, explorateur du poste), « Revérifier » (`reverifier` : constat et coupure oubliés, retour à la sonde), « Ignorer » (`ignorerConstat`), « Tout revérifier ». Slots : `fichiersAVerifier`, `nombreDeFichiers` ; signal `constatsChanged`. Mire ne supprime ni ne déplace aucun fichier.
- **Essais** : `essais/test_constats.py` (36 contrôles, dont la vraie sonde sur des fichiers abîmés fabriqués par ffmpeg ; partie sautée sans ffmpeg), base d'écran `essais/fabriquer_bibliotheque_constats.py`, levier `MIRE_A_VERIFIER=1` (avec `MIRE_VUE=reglages`).
- **Écarts avec la maquette** : bouton « Retour aux réglages » au-dessus du titre ; une phrase d'explication sous le titre (à la place des notes de marge) ; « Rien à signaler » n'apparaît que si une source existe.
- **Vérifié** : 30 essais conformes ; deux captures sur la base d'essai, les six cas trouvés par la sonde réelle (`etudes/fichiers_a_verifier_0.59.0_*.jpg`).
- **NON vérifié** : la vraie bibliothèque et le NAS (durée du premier passage, faux « illisible » sur un fichier long à ouvrir : la sonde abandonne à 20 s) ; clic réel sur les trois boutons à l'écran ; une vraie coupure constatée par le lecteur (règle essayée, pas un fichier tronqué lu jusqu'au bout) ; Canapé et télécommande dans la page ; Échap ne referme pas la page (bouton seulement) ; Mac.
- **Limites** : un fichier tronqué jamais lu n'est pas signalé ; une vidéo perso muette (accéléré, caméra d'action) sort en « Sans le son » : à ignorer une fois ; deux versions d'un film strictement identiques sortent en double ; « Revérifier » sur un double ne change rien tant que les deux fichiers existent.
- **Suite du programme** : 5. « Dans la lignée de ce morceau » ; 6. Chaîne Guide.

## 0.60.0 (2026-12-16) : « Dans la lignée de ce morceau » (maquette `etudes/maquette_dans_la_lignee.jpg`, validée par Cédric)
- **Règles** (`lignee.py`, sans base ni interface) : trois cercles autour du morceau d'origine, d'après ses étiquettes seulement : `artiste` (même artiste, à la casse près), `epoque` (un genre commun dans la même décennie), `genre` (un genre commun). `composer()` rend une fournée de 25 couples (chemin, raison), ordre tiré au sort dans chaque cercle, 8 morceaux du même artiste au plus par fournée (`PART_ARTISTE`), le reste de l'artiste en dernier recours. Raisons : « même artiste », « chanson · années 70 », « chanson ».
- **Bibliothèque** : slots `lignee(chemin, deja)` (fournée suivante, vide = épuisée) et `refusDeLignee(chemin)` (« Ni artiste ni genre dans ce fichier », « Rien de proche dans ce rayon », ou ""). Candidats : les morceaux présents du même rayon, vus par le profil en cours (vue `presents`).
- **Interface** (`Principal.qml`) : état `ligneeDe`, `ligneeTitre`, `ligneeRaisons`, `ligneeDeja`, `ligneeEpuisee` ; `lancerLignee()`, `completerLignee()` (appelée avant chaque retrait de la file, complète quand il reste 5 morceaux de la lignée), `arreterLignee()`. La lignée se range dans « À suivre », derrière ce qui y attendait ; elle est tenue pour arrêtée dès que la file n'a plus aucun de ses morceaux.
- **Écart majeur avec la maquette** : la maquette posait le bouton dans la barre du lecteur vidéo. Or un morceau se lit dans la barre claire du bas (`pied`), qui n'avait ni bouton « À suivre » ni volet. Le bouton « Dans la lignée » est donc dans cette barre, avec un bouton « À suivre (n) » ; le volet « À suivre » s'affiche sur la page (z 4) quand aucune vidéo n'est ouverte. Pas de pictogramme ni de bulle : la barre claire a des boutons à texte. Un morceau sans lignée possible : bouton estompé, un clic affiche la raison quatre secondes à la place du libellé.
- **Autres écarts** : le volet garde « Monter » et « Retirer » sur chaque ligne ; la raison est sous le titre, pas à droite ; le volet montre 8 lignes puis « et n autres » (il ne défile pas) ; pas de « 25 morceaux » en pied de volet.
- **Essais** : `essais/test_lignee.py` (30 contrôles) ; base d'essai `essais/fabriquer_bibliotheque_lignee.py <dossier>` (13 morceaux inventés, vrais sons ffmpeg) ; levier `MIRE_LIGNEE=1` avec `MIRE_LIRE=1 MIRE_RANG=2`.
- **Vérifié** : 31 essais conformes ; capture sur la base d'essai, lignée lancée par le levier, volet ouvert (`etudes/lignee_0.60.0.jpg`).
- **NON vérifié** : le clic réel sur « Dans la lignée », « À suivre », « Arrêter la lignée » ; la lignée qui se complète en cours de route (la base d'essai n'a que 9 proches) ; le refus affiché au clic ; la vraie bibliothèque (genres réels, durée de la requête sur des milliers de morceaux, faite à chaque changement de morceau) ; Canapé et télécommande dans le volet posé sur la page ; Échap ne referme pas ce volet hors vidéo ; Mac.
- **Limites** : rien sans étiquettes correctes ; les genres sont comparés tels qu'écrits (« Chanson » et « Chanson française » ne se rejoignent pas, contrairement aux familles de `stations.py`) ; la lignée n'est pas gardée d'une séance à l'autre (la file l'est, sans ses raisons).
- **Suite du programme** : 6. Chaîne Guide.

## 0.61.0 (2026-12-16) : chaîne Guide (maquette `etudes/maquette_chaine_guide.jpg`, validée par Cédric)
- **Le Guide, chaîne 0**, en plein écran (`qml/LeGuide.qml`, posé dans `Principal.qml` au z 8 comme l'écran d'attente, compté dans `voileOuvert`). En haut : « 0 » et « Le Guide », l'heure et la date ; le bloc « À l'antenne » présente une chaîne à la fois (affiche, chaîne, titre, « commencé à · fin à », jauge, reste) et passe à la suivante toutes les 10 s, des cases disent laquelle. En bas : la grille de la soirée (de la demi-heure qui précède, 2 h 30), une rangée par chaîne qui a de quoi montrer, l'émission en cours en gras sur fond plus clair, le trait de l'heure ; elle monte lentement, marque 3 s en bas et reprend au début. Mouvement réduit : pages entières toutes les 10 s. Ligne du bas : « OK : regarder · Chaîne + / − : zapper · Retour : quitter ».
- **Logique** (`appli/mire/guide.py`, sans Qt ni base) : `voisine` (anneau du zapping, le Guide avant la première chaîne), `fenetre_soiree`, `rangees` (sans les chaînes en relâche, fermées ou vides ; `enCours`, `passe`), `a_presenter` (ordre des numéros, `part`, `reste`), `chemins_du_fond`. Rien n'est recalculé : `Chaines.leGuide()` passe `antenne()` et les programmes en cours (`_a_l_antenne`, tiré de `enCeMoment`, qui garde sa limite de 5) à ces fonctions. `Chaines.voisineAvecGuide` ; `voisine` est inchangée (le téléphone s'en sert toujours).
- **Gestes** : OK ou Entrée ouvre la chaîne présentée, en cours de route ; Haut, Page préc. = Chaîne +, Bas, Page suiv. = Chaîne − (depuis le Guide : la première, ou la dernière) ; Retour, Échap, Retour arrière quittent ; Gauche et Droite font passer la présentation à la main (ajout). Clic sur le bloc ou sur le nom d'une rangée : regarder cette chaîne.
- **Entrées** : rangée « 0 · Le Guide » en tête de la grille de la page Chaînes (en-tête de la liste ; Bas depuis les boutons du panneau, ou Haut depuis la première ligne, y mène) ; Chaîne − depuis la première chaîne, Chaîne + depuis la dernière, la touche 0 pendant une chaîne à l'image ou l'attente du film du soir ; tuile « Chaîne 0 · Le Guide » en tête de « En ce moment » sur l'accueil (absente sans chaîne à l'antenne, pas de menu). Fermé à un profil enfant. Jamais ouvert seul. Fiche des raccourcis : ligne « 0 ».
- **Fond sonore** : station « Détente » (`guide.CLE_FOND`, vérifiée par `stations.composer` : moins de 5 morceaux doux, pas de station, Guide muet et sans ligne « Musique »). `Bibliotheque.fondDuGuide()` (chemin, titre, artiste, mêlés). Joué par un quatrième mpv sans image (`lecteur.jouerFond`, `taireFond`, `fondRang`), 40 morceaux au plus (`FOND_MORCEAUX_MAX`), en boucle, à 35 % du volume de Mire (`PART_VOLUME_FOND`), muet si Mire est coupée, suit les changements de volume. Le lecteur principal n'y est pour rien : ni reprise, ni « vu », ni journal des lectures. Ouvrir le Guide arrête ce qui jouait ; le Guide qui se cache (Retour, chaîne ouverte, titre lancé du téléphone) coupe le fond.
- **Essais** : `essais/test_guide.py` (28 contrôles : règles, puis service des chaînes nourri par la bibliothèque fictive de `test_chaines.py` : mêmes horaires que la page Chaînes, zapping). `essais/fabriquer_bibliotheque_chaines.py` complété : ses deux albums portent titre, artiste, genre (Jazz, Folk), donc une station Détente (fabrication : 17 minutes sur ce poste). Levier : `MIRE_VUE=guide`.
- **Écarts avec la maquette** : avec peu de chaînes, la grille laisse du vide sous ses rangées (la maquette la montre pleine) ; « OK : regarder » ajouté en tête de la ligne du bas ; Gauche et Droite pour changer de présentation (pas dans la maquette) ; en Canapé, au lancement, le focus reste sur la colonne (règle de la 0.19.1) : la tuile du Guide le reçoit à la première flèche Droite, pas d'elle-même comme le disait la note de la maquette ; l'attente du film du soir s'affiche « Le film du soir commence à 20 h 50 » sans « commencé à ».
- **Vérifié** (base `fabriquer_bibliotheque_chaines.py` dans le scratchpad, horloge figée un lundi, captures de la fenêtre par `MIRE_CAPTURE`, gestes par `MIRE_GESTES`) : le Guide à 20 h 47 et 21 h 20 en Bureau ; ligne « Musique · titre · artiste » remplie par le mpv du fond (morceau différent à chaque lancement) ; passage à la chaîne 2 après 10 s avec la deuxième case pleine ; Droite puis OK ouvre une chaîne (vidéo à l'écran) ; touche 0 et Chaîne − (Bas) depuis la chaîne 1 ouvrent le Guide ; en Canapé : Droite sur l'accueil pose le focus sur la tuile du Guide, OK l'ouvre (la grille défile), Retour revient à l'accueil focus sur la tuile ; page Chaînes en Canapé : Droite puis Haut mène à la rangée « 0 · Le Guide », OK ouvre le Guide. Aucun avertissement QML dans les sorties. `essais/tout.py` : 32 sur 32. Capture : `etudes/guide_0.61.0.jpg`.
- **NON vérifié** : le fond sonore à l'oreille (niveau, coupure à la sortie du Guide : seule la logique est lue) ; le mouvement réduit (pas de levier pour le forcer) ; le défilement jusqu'au bout et la reprise au début (vu seulement en cours de montée) ; le clic à la souris sur le bloc ou une rangée ; Chaîne + depuis la dernière chaîne ; la touche 0 pendant l'attente du film du soir ; la télécommande du téléphone dans le Guide ; un vrai NAS, une vraie discothèque, un téléviseur, Mac.
- **Limites** : la touche 0 ne marche pas pendant la chaîne Musique (pas d'image : on reste sur les pages, où un 0 peut se taper dans un champ) ; le téléphone ne voit pas la chaîne 0 (ni dans sa liste de chaînes, ni dans l'état) ; ouvrir le Guide pendant un film l'arrête (position de reprise notée comme pour un arrêt) ; la liste du fond est tirée une fois à l'ouverture du Guide, 40 morceaux en boucle ; la présentation passe toutes les 10 s même si l'on lit la grille.
- **Vu en passant, non corrigé** : `test_accueil` a échoué une fois sur la série complète pendant que ffmpeg chargeait le poste (la sonde de fond écrit dans la base que l'essai vient de fermer, comme `test_actualisation` avant la 0.49.1) ; 5 sur 5 conformes rejoué seul, et conforme à la passe suivante.
- **Programme de Cédric (six lots) : terminé.** Rien de publié depuis la 0.51.0.

## Audits 0.61 et plan des corrections (2026-12-16)

- Rapports : `etudes/AUDIT_DEVELOPPEUR_0.61.md`, `etudes/AUDIT_DESIGNER_0.61.md` (non suivis par git). Plan en dix lots : `etudes/PLAN_CORRECTIONS_0.61.md`, qui fait foi pour l'ordre.
- Décisions de Cédric (2026-12-16), toutes les propositions retenues : versions réunies seulement si le nom de fichier concorde, plus un bouton « Ce n'est pas le même film » ; durées « 1 h 57 » / « 52 min », position « 0:42:10 », heures « 20 h 50 » partout ; « Saison 1 · Épisode 2 » pour un épisode sans titre ; sagas : « la suite » dans « Reprendre », carte de saga dans « Films » et « Ajoutés récemment » ; rangées d'un rayon sans les titres déjà dans « Ajoutés récemment » ; section « Antenne » dans les Réglages.
- Prochaine étape : lot 1 (0.61.1, correctifs sans choix).

## 0.61.1 (2026-12-16) : lot 1 des corrections (`etudes/PLAN_CORRECTIONS_0.61.md`), sans choix de conception
- **Textes en clair** : `Texte.qml` et `Titre.qml` en `Text.PlainText`. Un titre ou un artiste contenant `<img src="http://…">` faisait partir une requête. Essai `essais/test_texte_brut.py` (échouait avant, passe après).
- **Publication** : le job `brouillon` de `build.yml` refuse une release déjà publiée du même numéro (`isDraft`), au lieu de remplacer son installeur par `--clobber`. Vu seulement à la lecture du YAML ; se verra à la prochaine publication.
- **Fond du Guide** : `FOND_MORCEAUX_MAX` (40) vit dans `guide.py` et coupe la liste avant la requête de `fondDuGuide` (au-delà d'environ 70 000 morceaux, SQLite refusait la requête). Contrôle à 40 000 morceaux dans `test_guide.py`.
- **Leviers d'essai** : dans l'appli compilée, toute variable `MIRE_*` est retirée au chargement de `lancer.py` (`ecarter_leviers_d_essai`), sauf `MIRE_CHRONO`, `MIRE_TRACE_FIGE`, `MIRE_CLE_TMDB`. Les leviers numériques passent par `entier_d_environnement` (« abc » vaut 0 au lieu d'arrêter Mire). Vu depuis les sources avec `MIRE_SAGA=abc`, pas dans une appli compilée.
- **`fiches.saga_de`** : une réponse TMDB de forme inattendue vaut « pas de saga ». Quatre réponses tordues dans `test_sagas.py`.
- **Fin d'épisode** : pas de cartouche « En pause » ni d'horloge pendant l'annonce de l'épisode suivant, la mire de fin ou l'écran éteint (`HabillageLecteur.pauseLongue`). Vu à l'écran en Bureau.
- **Fermer les volets** : volet « À suivre » posé sur la page (pendant un morceau) : bouton « Fermer », Échap et Retour arrière (`suiteSurPage`, les raccourcis de la page se taisent pendant ce temps). « Fichiers à vérifier » : Échap rend les Réglages. Panneau « fin après N épisodes » : Échap (Bureau) ou Retour (Canapé) le ferme sans arrêter la lecture. Vus à l'écran : Fermer et Échap du volet, Échap de « Fichiers à vérifier ». NON vu : le panneau de fin, le mode Canapé.
- **Vérifié** : 33 essais conformes sur 33.
- **Défaut trouvé, déjà présent en 0.61.0** : l'épisode lancé par l'annonce reste en pause à 0:00. Corrigé en 0.61.2.
- **Outil d'essai** : pas de `photo` pendant une vidéo, prendre `MIRE_CAPTURE` avec `MIRE_DELAI_CAPTURE`.

## 0.61.2 (2026-12-16) : épisode suivant figé, contrôles du lot 1

- **Épisode suivant qui restait en pause à 0:00** (présent en 0.61.0) : avec `keep-open`, mpv garde une pause interne quand un titre est au bout, alors que la propriété `pause` se lit « non ». Remettre la pause à non avant `play` ne suffit pas ; `lecteur._ouvrir_maintenant` la remet APRÈS. Reproduit sur mpv seul, puis dans Mire. Nouvel essai `essais/test_enchainement.py` (sons fabriqués par mpv, sans échantillon) : échoue sans le correctif, passe avec. Vu à l'écran : l'épisode 2 joue après le décompte.
- **Volet « À suivre » en Canapé** : fermé par Retour, le focus revient au contenu de la page (`fermerSuiteSurPage`), il se perdait.
- **Panneau « fin après N épisodes »** : Retour le ferme avant d'arrêter la lecture, même pendant l'annonce de l'épisode suivant.
- **`test_reglages.py`** : n'échoue plus sur une plainte du décodeur vidéo de l'échantillon (source `ffmpeg/video`, « mmco: unref short failure », vue une fois) ; seuls les refus de réglages comptent.
- **Vu à l'écran** (gestes simulés) : Bureau, panneau de fin ouvert puis fermé par Échap sans arrêter l'épisode ; Canapé, Retour arrière ferme « Fichiers à vérifier » et le volet « À suivre » (focus sur la première carte), panneau de fin ouvert à la télécommande et fermé par Retour (focus rendu au bouton). 34 essais conformes sur 34.
- **Vu en passant, déjà connu** : en Canapé, la barre claire de la musique se chevauche (titre sous « Précédent », temps sous « À suivre ») : c'est G-B1/G-B2, lot 6. Le premier « clic perdu » des essais d'écran était un clic tombé sur l'image (il met en pause ou referme le volet) : pas un défaut.
- Numéros du plan décalés d'un cran : lot 2 = 0.61.3, lot 3 = 0.61.4.
- Lot 2 fait en 0.61.3 (ci-dessous).

## 0.61.3 (2026-12-16) : lot 2 des corrections, la base et les grandes bibliothèques

- **Schéma préparé à l'ouverture ET après restauration** (`Bibliotheque._preparer_schema` : tous les `SCHEMA`, `seances.creer_table`, colonnes, reprises, vues, index). Une sauvegarde d'avant la 0.56 (sans journal des lectures), la 0.24 (sans étiquettes) ou la 0.44 (sans profils) se restaure sans erreur. Si la mise à niveau échoue après la recopie, un message le dit et renvoie à « Revenir au moment d'avant la restauration ».
- **Révision 3** (`REVISION_SCHEMA_0_61`, sans reprise de données) : marque une base qui a les colonnes et la table arrivées de la 0.52 à la 0.61 ; une Mire d'avant la 0.61.3 la refuse désormais. `sauvegarde.defaut_de(fichier, revision_max)` refuse une sauvegarde d'une version plus récente, sans rien écraser. **Rappel : tout changement futur de schéma ou de données prend le numéro 4.**
- **Refus de la lignée calculé au clic** (`Principal.qml`, `refusDeLignee` n'est plus une liaison) : plus aucune requête au changement de morceau (250 ms à 80 000 morceaux avant). Le bouton reste plein jusqu'au premier clic refusé.
- **Pochette partagée par intervalle** (`_partager_pochette`, clé de la table) : 0,1 ms au lieu de 24 ms à 80 000 morceaux, voisins identiques. `_motif_sous` supprimé (plus d'appelant).
- **Chaînes recomposées en fin de rafale de sondes** (`chaines._attendre_mesures`) : 3 s après la dernière durée mesurée, au plus tard toutes les 30 s ; avant, toutes les 2 s pendant toute l'indexation. Les fiches gardent leur rythme de 2 s.
- **Coupure notée pour les vidéos seulement** (`noterCoupure`) : un MP3 à débit variable sans en-tête Xing (fabriqué par ffmpeg, `-write_xing 0`) dure 330 s et s'annonce 1 269 s ; lu au bout dans le lecteur, il était noté « Arrêté avant la fin ». Constaté avant correction, contrôle ajouté dans `test_constats.py`.
- **Souffle de la neige arrêté après une minute sans zapping** (`REPOS_DU_SOUFFLE_MS`) ; le zapping suivant le recrée (seul le premier d'une série peut avoir un souffle en retard). Essai `essais/test_souffle.py`.
- **Phrase pour les notes de la prochaine publication** (à coller dans le champ « notes » du lancement) : « Au premier lancement après cette mise à jour, Mire relit une fois toute la bibliothèque pour repérer les fichiers à vérifier : sur un NAS, cela peut prendre du temps, la lecture reste possible pendant ce temps. »
- Essais : `test_bibliotheque.py` (restaurations de quatre sauvegardes), `test_constats.py`, `test_souffle.py` (nouveau). Piège d'essai : sans boucle d'événements, une écriture de fond attend sa validation différée et `Connection.backup` l'attend sans fin ; valider avant de copier.
- Mesuré au passage, hors lot : `fondDuGuide` prend 1,4 s à 80 000 morceaux (fil d'interface, à l'ouverture du Guide), `refusDeLignee` / `lignee` 0,6 à 0,7 s au clic sur ce poste chargé. À ranger avec le lot 10 ou à proposer.
- NON VÉRIFIÉ : premier lancement chronométré sur une copie de base 0.51 ; le souffle à l'oreille après l'arrêt ; une vraie restauration depuis les Réglages à l'écran.

## 0.61.4 (2026-12-16) : contrôles du lot 2, deux corrections

- **Mise à jour depuis la 0.51 vérifiée** : base fabriquée par la 0.51.0 elle-même (extraite de git dans un dossier temporaire, 22 titres), puis ouverte en 0.61.4 : révision 3, toutes les tables, tous les fichiers relus (plus aucun constat à faire), rien au journal, un gel de 266 ms à la première image. La 0.51 refuse ensuite cette base (« ouverte par une version plus récente »).
- **Restauration depuis les Réglages, à l'écran** : « Revenir au 16 décembre 2026 » (base 0.51, sans journal des lectures), deux appuis : « Sauvegarde restaurée. », table du journal créée. **Corrigé** : la liste des sauvegardes est relue après une restauration (`PageReglages`, `onRestauree`) ; « Revenir au moment d'avant la dernière restauration » n'apparaissait qu'en rouvrant la page (défaut présent depuis la 0.44.5).
- **Refus de la lignée vu à l'écran** : morceau sans artiste ni genre, le bouton affiche « Ni artiste ni genre dans ce fichier ».
- **Guide** : `guide.chemins_du_fond` ne compose plus toutes les stations pour vérifier le seuil de la station Détente (calcul fait deux fois). 1 390 ms à 329 ms sur la base factice de 80 000 morceaux (charge du poste différente entre les deux mesures).
- **À proposer (conception)** : dans Réglages, Bibliothèque, le message d'une restauration s'écrit tout en bas de la section, sous « Playlists en fichiers » ; on ne le voit pas sans défiler.
- **Outil d'essai** : dans `MIRE_GESTES`, chaque délai compte depuis le lancement, pas depuis le geste précédent.
- NON VÉRIFIÉ : le souffle à l'oreille après son arrêt.

## 0.61.5 (2026-12-16) : message de restauration sous la liste des sauvegardes (accord de Cédric)

- Réglages, Bibliothèque : le message d'une sauvegarde, d'une restauration ou d'un retour à une copie du jour s'écrit sous la liste des sauvegardes (`messageSauvegarde`), là où l'on vient de cliquer. Export et import des playlists gardent le leur sous leurs boutons (`messageBibliotheque`). Vu à l'écran après un retour à une copie du jour.

## 0.61.6 (2026-12-16) : lot 3 des corrections, versions et fiches

- **Versions réunies seulement si les noms concordent** (audit développeur I6, décision 1 de Cédric). `sagas.identite_du_fichier` (titre normalisé et année lus dans le nom, à défaut dans les deux dossiers au-dessus), `sagas.meme_film` (même année : oui ; années différentes : non ; une année manque : même titre exigé), `sagas.regrouper` (groupes par fiche, puis par concordance). Deux films rapprochés à tort de la même fiche gardent chacun leur carte (« King Kong 1933 » et « 2005 », « atlantide » et « Atlantis 2001 »).
- **« Ce n'est pas le même film »** sous la ligne Version de la page d'un film : un appui passe en mode désignation (« Choisissez le fichier qui n'est pas ce film. », « Annuler »), un appui sur une version non lue la sort du groupe (`Bibliotheque.separerVersion`, colonne `version_a_part`, qui la garde à part aux passages suivants). Choisir une version ne touche plus que son groupe (`choisirVersion`).
- **Révision 4** de la base (`REVISION_VERSIONS_A_PART`, sans reprise de données) : la colonne `version_a_part`. Une Mire d'avant la 0.61.6 refuse désormais la base. Prochain changement de schéma : numéro 5.
- **`normaliser` déplacée de `fiches.py` dans `noms.py`** (fiches la réexporte) : `sagas.py` en a besoin, et l'importer de `fiches.py` faisait un import circulaire.
- **Ligne Version au style des `Choix`** (audit designer I1) : version lue sur fond `surface2`, filet blanc, « · lue » en gras ; blanc plein au focus seulement ; détail sur deux lignes (montage, puis durée, définition, poids), entier en Canapé. Planche : `etudes/versions_0.61.6.jpg` (non suivie), **soumise à Cédric**.
- **Carte d'un film à versions** : « 1982 · 3 versions », sans la durée (audit designer C4).
- Essais : `test_sagas.py` (règle de concordance, King Kong, Atlantide, séparation tenue après un nouveau passage). 35 conformes sur 35. Vu à l'écran : carte, page en Bureau, mode « Ce n'est pas le même film » et séparation par clics, page en Canapé aux flèches.
- NON FAIT : la mesure sur une copie des noms du NAS prévue au plan (les NAS restent hors d'atteinte pour ces corrections) ; le mouvement inverse (remettre un fichier séparé dans le groupe) n'existe pas, sauf à corriger sa fiche.
- Limite : deux fichiers d'un même film nommés sans année et sous deux titres différents (« Blade Runner » et « Blade Runner Final Cut » sans année ni édition reconnue) ne sont plus réunis ; ils gardent deux cartes.

## 0.62.0 (2026-12-16) : lot 4 des corrections, la langue de Mire (audit designer I2, I5)

- **Grammaire du temps, une seule fois, dans `Jetons.qml`** (la même que `chaines.duree_dite` et `heure_dite` côté Python) : `dureeDite(secondes)` pour une durée (« 1 h 57 », « 52 min », « 1 h 00 », « 40 s ») ; `minutage(secondes, reference)` pour une position (« 0:42:10 » dès que le titre dure une heure, « 3:12 » sinon) ; `heureDite(minutes)` et `heureDiteDe(date)` pour une heure dans une phrase (« 20 h 50 », « 21 h ») ; `heureCourte(minutes)` pour les cadrans (horloge d'antenne, graduations de la grille, écran d'attente : « 21:07 »). Les copies de `FrisePerso`, `HabillageLecteur`, `LeGuide`, `PageChaines` (deux) et `TuileAntenne` sont retirées. Les durées des chaînes sont en minutes : elles passent `Math.max(1, m) * 60`.
- **Suivent la règle** : cartes (durée, « reste »), page d'un film (durée, « Reprendre à 0:52:00 », versions, bonus), synthé, cartouche de pause, barre de lecture (position en minutage, « reste 1 h 12 », « fin à 22 h 47 »), barre claire du bas, extraits, playlists, messages du générique et des extraits. Toute nouvelle phrase avec une durée ou une heure passe par ces fonctions.
- **« Saison 1 · Épisode 2 »** pour un épisode dont le nom de fichier ne donne pas de titre : écrit par la vue `lisibles` (`printf('S%02dE%02d')` comparé au titre rangé). La table garde « S01E02 » (suivi des renommages). Synthé, annonce de l'épisode suivant, cartes de la série, accueil, recherche, téléphone suivent sans autre changement.
- Vérifié : 35 essais conformes (`test_bibliotheque.py` attend maintenant « Saison 1 · Épisode 1 ») ; à l'écran, page d'un film (« 1 h 57 », versions), barre de lecture (« reste 12 s · fin à 10 h 45 »), synthé d'un épisode.
- Vus aussi : page Chaînes (« En cours depuis 20 h 50 · reste 1 h 37 · fin à 22 h 44 ») et Guide. L'heure de début écrite dans chaque bloc de la grille reste en cadran (« 21:01 »), comme les graduations.
- NON VÉRIFIÉ à l'écran : tuiles d'antenne, frise, annonce de l'épisode suivant, cartes d'une série ouverte (le titre vient de la même vue que le synthé). Exécutant Sonnet non employé : les remplacements demandaient de distinguer durée, position et heure à chaque appel.
- Vu ensuite (avant le lot 5) : tuiles « En ce moment » (« fin à 22 h 44 »), annonce de l'épisode suivant (« Saison 1 · Épisode 2 »), frise des vidéos perso (« 2 vidéos · 3 min »). Rien à corriger.

## 0.62.1 (2026-12-16) : lot 5 sans la compilation, la cause des plantages « à la fermeture »

- **Cause trouvée, ce n'était pas la fermeture.** `0xe24c4a02` (« LJ ») est l'exception interne de LuaJIT, que la libmpv de développement (shinchiro, `banc_qml/libmpv`) embarque pour ses scripts Lua. LuaJIT la lève et la rattrape sans dommage, mais sous Windows `faulthandler` réagit à toute exception, même rattrapée : environ 200 écritures des piles de tous les fils par lancement, et l'une d'elles finit parfois par lire un fil qui vient de se terminer (« <freed thread state> ») et provoque elle-même l'access violation. Les trois journaux de plantage relevés (l'audit designer, puis deux ici) ont tous cette signature ; le fil principal y est en pleine marche (`charger`, `_valider`), pas en train de quitter.
- **Correctif** (`journal.faulthandler_sans_danger`) : sous Windows, `faulthandler` n'est branché que dans l'appli compilée, dont la libmpv LGPL est construite sans Lua. Hors Windows, inchangé (signaux).
- **Mesures** (`MIRE_QUITTER=1`, base neuve qui sonde 60 vidéos, scripts dans le scratchpad) : ancienne version, 2 plantages (code 139) sur 125 lancements en trois séries ; version corrigée, 0 sur 75, `plantage.log` vide. 35 essais conformes.
- **Écarté** : arrêter et attendre le fil de sonde avant la sortie (piste du plan) : essayé, 1 plantage sur 25 quand même ; retiré.
- **Conséquence pour les essais** : depuis les sources sous Windows, plus de `plantage.log` ; un plantage dur se lit dans la console.
- NON FAIT (attend une compilation, à lancer par Cédric) : D-I7, plantage provoqué sur l'installeur et `plantage.log` constaté. Ce contrôle dira aussi si la libmpv LGPL lève d'autres exceptions que `faulthandler` noterait (le fichier doit rester vide sur un lancement normal).

## 0.62.2 (2026-12-16) : lot 6 des corrections, barre de la musique (audit designer B1, B2)

- **B1, mise en page** (`Principal.qml`, `piedContenu`) : les boutons ne sont plus centrés sur toute la barre ; ils se calent entre le titre (12 u au moins) et la durée. Quand ils n'y tiennent pas (Canapé, fenêtre étroite : `piedContenu.serre`), ils passent sur une seconde ligne, sous le titre et la durée, et la barre grandit d'autant ; c'est la solution de la barre vidéo (0.17). Pas de pictogrammes : `BoutonPicto` est dessiné pour l'image (carré sombre), il aurait fallu une variante claire, donc un dessin nouveau.
- **B2, télécommande** : Bas depuis la dernière ligne d'un rayon, la dernière rangée de l'accueil ou le bas d'une page à boutons (`toucheSpatiale`) entre dans la barre, focus sur Pause (`entrerPied`) ; Gauche et Droite la parcourent, Haut ou Retour ramènent là où l'on était (`sortirPied`, `focusAvantPied`). La musique arrêtée pendant ce temps rend le focus au contenu. Le bouton Pause de la barre est `clair` (son contour de focus était blanc sur blanc). Espace mettait déjà en pause au clavier ; Retour ferme le volet « À suivre » depuis le lot 1.
- Vérifié à l'écran en Canapé (touches simulées) : sept Bas jusqu'à la barre, Droite, Gauche, Entrée (pause), Haut puis Retour vers la carte quittée ; mise en page en Bureau et en Canapé. Planche `etudes/musique_0.62.2.jpg` (non suivie), soumise à Cédric. 35 essais conformes.
- NON VÉRIFIÉ : Bas depuis l'accueil et depuis une page à boutons (fiche, Réglages) vers la barre ; page Chaînes (sa grille n'y mène pas) ; une radio (pas de Précédent ni Suivant).
- Constaté, non traité (audit designer C3, lot ultérieur) : en Canapé la barre, plus haute maintenant d'une ligne, cache le bas de la colonne (Recherche, Chaînes, + Catégorie passent sous le fondu).

## 0.62.3 (2026-12-16) : contrôles du lot 6, deux corrections

- Vu à l'écran en Canapé : Bas depuis la dernière rangée de l'accueil et depuis Réglages entre dans la barre de la musique.
- **Corrigé** : au retour par Haut, une rangée de l'accueil rechargée pendant le morceau (« Reprendre ») avait perdu sa sélection ; le focus revenait sur une liste sans rien de montré. `sortirPied` lui rend une sélection valable.
- **Corrigé** : avec la barre plus haute d'une ligne, en Canapé dans une fenêtre de 900 px, le bas du sommaire des Réglages passait sous la barre sans défiler. Le sommaire est maintenant un `Flickable` (`PageReglages.qml`) : l'entrée choisie est ramenée à l'écran.
- NON VÉRIFIÉ : la barre pendant une radio (pas de réseau dans les essais). 35 essais conformes.

## 0.63.0 (2026-12-16) : lot 7 des corrections, sagas partout et accueil

- **Ciné du soir respecte l'ordre d'une saga** (audit designer I3) : `chaines.hors_ordre_de_saga` écarte les films pas encore vus qui ne sont pas « la suite » (après le dernier vu, ou le premier d'une saga pas commencée). Les films vus restent tirables. Essais dans `test_chaines.py`.
- **Sagas sur l'accueil** (décision 4) : « Ajoutés récemment » et la rangée Films montrent la carte de la saga au lieu de ses films ; « Reprendre » proposait déjà la suite. Une carte de saga de l'accueil ouvre sa page dans le rayon Films (`ouvrirRecent`), sans menu de carte.
- **Rangées sans doublon** (I4) : `_apercu(rayon, deja)` écarte les titres, séries (« serie:… ») et sagas que « Ajoutés récemment » montre déjà. Sur une petite bibliothèque, la rangée Films peut donc disparaître (vu sur la base d'essai des sagas).
- **Recherche** (C8) : un film de saga y porte « Saga · 2 sur 4 » en sous-titre (`_avec_rang_de_saga`, aussi au rafraîchissement d'une carte). Le nom de la saga n'y est pas : la carte est trop étroite, et le titre du film le dit le plus souvent.
- **Tuile du Guide** (C2) : « Toutes les chaînes, maintenant », « ce soir » dès 18 h, « cette nuit » avant 5 h (`TuileAntenne.phraseDuGuide`, heure d'antenne).
- **« Dans le même dossier »** (C1) : la rangée de la fiche est coupée à des lignes pleines (`FicheTitre.qml`, `rangeeLiee`) ; une seule ligne incomplète reste telle quelle.
- Essais : `test_sagas.py` (recherche, accueil), `test_accueil.py` (rangées sans doublon ; l'ancien contrôle attendait le doublon), 35 conformes sur 35. Vu à l'écran en Bureau : accueil à 7 h 13, recherche « mar », fiche d'un film (planche `etudes/sagas_accueil_0.63.0.jpg`, non suivie, soumise à Cédric).
- NON VÉRIFIÉ : Canapé et télécommande sur la carte de saga de l'accueil ; Ciné du soir à l'antenne avec une vraie saga commencée (essai seulement) ; l'ancien avertissement « Cannot operate on a closed database » de `test_accueil` (sonde de fond après fermeture, présent avant ce lot, sans effet sur le résultat).

## 0.63.1 (2026-12-16) : contrôles du lot 7, deux corrections

- Ciné du soir vérifié sur la base d'essai des sagas (n° 1 vu) : « le retour » passe, « l'estuaire », « dernière écluse » et « Minuit, quai 9 bis » sont écartés ; grille vue à l'écran. Le n° 1, déjà vu, repasse le même soir après le film du soir (voulu : les films vus restent tirables).
- **Corrigé** : une série ou une saga ouverte depuis une rangée de l'accueil ramenait, par Retour, à la grille du rayon (qu'on n'avait pas visitée). `Principal.retourAccueil` retient la rangée et la carte ; Retour y revient (`revenirAccueil`). « Tous les films » et la souris ne changent pas.
- **Corrigé** (défaut connu depuis la 0.47.6) : la première carte d'une rangée de l'accueil, grossie au focus, était rognée à gauche. Les rangées ont un retrait de 0,5 u (`leftMargin`), comme la grille d'un rayon.
- Vu en Canapé aux touches : focus sur la carte de saga, OK ouvre « Quai 9 », Retour revient sur la carte, second Retour à la colonne. Planche `etudes/sagas_accueil_0.63.1.jpg`. 35 essais conformes.
- La chaîne Jamais vus passait les films d'une saga dans le désordre : corrigé en 0.63.2.

## 0.63.2 (2026-12-16) : Jamais vus suit l'ordre des sagas (accord de Cédric)

- `chaines.composer` : Jamais vus écarte les films de `hors_ordre_de_saga`, comme Ciné du soir. Contrôle dans `test_chaines.py`.
- Prochaine étape : lot 8 du plan.

## 0.64.0 (2026-12-16) : lot 8 des corrections, Guide, attente, Playlists vide, Réglages

- Validé par Cédric sur planches avant/après (`etudes/lot8_0.64.0.jpg`, `lot8_0.64.0_divers.jpg`, non suivies).
- **Guide** (`LeGuide.qml`, G-I7) : quand toutes les chaînes tiennent, les rangées se partagent la hauteur (deux rangées au plus de haut chacune) ; sinon la grille avance d'une rangée toutes les 4 s (`periodePasMs`, glissé de 600 ms), jamais une rangée coupée, attente aux deux bouts. Consigne selon le mode : « OK : regarder… » en Canapé, « Cliquez une chaîne pour la regarder · Échap : quitter » en Bureau.
- **Attente du film du soir** (G-I8) : l'heure du film en grand (« 20 h 50 »), « Dans 3 minutes » dessous, l'heure courante en petit en haut à droite.
- **Playlists vide** (G-I11) : pas de colonne ; la mire « Votre première playlist » porte le champ du nom, « Créer la playlist » et « Créer une playlist par règles ».
- **Réglages** : section **Antenne** (rendez-vous du soir, heures Jeunesse, neige au zapping, animation d'ouverture), sortie de Lecture (C6). Un `Choix` empilé (Canapé) et « Ranger dans » passent à la ligne au lieu de déborder (I10). « Fichiers à vérifier » : nom sur deux lignes avant d'être coupé.
- **Colonne** (`Rail.qml`, C3) : chevron sur les fondus quand il reste des entrées.
- **Mire de réglage** (C7) : « Plus tard » n'est plus un bouton plein.
- Vérifié : 35 essais conformes ; captures Bureau et Canapé de chaque écran, Guide photographié en plein défilement (aucune rangée coupée), « Fichiers à vérifier » avec un nom de 90 caractères, section Antenne en Canapé ; aucun avertissement QML.
- NON VÉRIFIÉ : le défilement du Guide en mouvement réduit (pas de levier pour le forcer) ; le chevron à la souris.
- Suite : lots 9 et 10 du plan ; D-I7 attend une compilation lancée par Cédric.

## 0.65.0 (2026-12-16) : lot 9 des corrections, propositions P1, P2, P3 de l'audit designer

Maquettes validées par Cédric (`etudes/maquette_p1_en_ecoute.jpg`, `maquette_p2_fin_episode.jpg`, `maquette_p3_musique.jpg`, script `etudes/maquette_lot9.py`, non suivis). Planche du résultat : `etudes/lot9_0.65.0.jpg`.

- **P2, carton de fin d'épisode** (`HabillageLecteur.qml`, `Principal.qml`) : quand « Enchaîner » vaut « Proposer », l'image recule en vignette à gauche (`fenetre.recul`, `partVignette` 0,44, 300 ms, d'un coup en mouvement réduit ; transformations sur `LecteurMpv`). Cartouche noir au filet cyan : « Saison 1 · Épisode 2 », titre s'il existe, durée, « fin à » (décompte compris), jauge de 10 s. « Lire maintenant », « Arrêter là », « Fin des programmes après celui-ci » (pose `titresAvantFin = 1`, un second appui la retire). Ni barre, ni retour, ni logo, ni synthé pendant ce temps. `bibliotheque.infos` rend aussi `episode`, `duree`, `annee`, `artiste`, `album`, `vignette`.
- **P1, « En écoute »** (`EnEcoute.qml`, Canapé seulement) : en Canapé, Bas depuis le bas du contenu ouvre cet écran au lieu de donner le focus à la barre claire (`entrerPied` → `ouvrirEnEcoute`) ; Retour revient où l'on était. Pochette ou mini-mire, barres qui battent au son (la mesure de `niveaux.py` est posée le temps de l'écran, `mesureDuSon`), titre, artiste, album · année, fil, « fin à », commandes en pictogrammes (nouveau `lignee` dans `Picto.qml`), file « À suivre » à droite avec la raison de la lignée ; Haut y entre, OK lit le titre (`lireDeLaSuite`). Pour une radio : « En direct », ni fil ni file. Compté dans `voileOuvert`.
- **P3, rayon Musique** (`albums.py`, `EnTeteMusique.qml`, `PageRayon.qml`) : un album = un dossier (nom : l'étiquette d'album la plus citée, sinon le dossier ; « Artistes variés » s'ils sont plusieurs). Stations en tuiles basses au-dessus (`stationsMusique`), plus dans la grille. Carte « album:<dossier> » → `montrerAlbum`, `ficheAlbum` ; l'album ouvert remplace la grille par ses pistes en lignes (numéro, titre, durée en « 3:18 », choix de Cédric), en-tête avec « Lire l'album » et « Mélanger ». « Tous les albums », Échap (Bureau) ou Retour (Canapé) referment. Les filtres filtrent les morceaux, donc les albums.
- **Écarts avec les maquettes** : « Arrêter là » arrête la lecture et rend la bibliothèque (la maquette laissait la vignette) ; à la télécommande, OK lance toujours l'épisode, le bouton « Fin des programmes après celui-ci » ne s'atteint qu'à la souris ; le numéro d'une piste est son rang dans l'album (pas l'étiquette de piste) ; les barres d'une tuile de station sont fixes ; l'album ouvert prend la page (pas un panneau sous la grille).
- Vérifié : 36 essais (dont `essais/test_albums.py`, 14 cas) ; à l'écran, P2 de bout en bout (carton, « Fin des programmes après celui-ci », « Lire maintenant », épisode 2 vu, mire de fin), P1 au clavier en Canapé (ouverture, commandes, file, Retour), P3 en Bureau et en Canapé (stations, Bas vers les albums, ouverture, pistes). Aucun avertissement QML.
- NON VÉRIFIÉ : P1 pour une radio ; P3 sur une vraie discothèque à plusieurs dossiers (le jeu d'essai met tout dans un dossier) et au clic réel sur une carte (l'outil d'essai n'ouvre pas les cartes au clic) ; P2 en Canapé et sur un film au format étroit.
- Corrigé en passant : la grille, portée de focus, montrait sa carte choisie comme sélectionnée pendant que le focus était dans son en-tête (`grille.enTeteAFocus`).
- Suite : lot 10 du plan (découpage, plan à soumettre avant tout code) ; D-I7 attend une compilation.

## 0.65.1 (2026-12-16) : contrôles du lot 9, carton à la télécommande

- **Carton de fin d'épisode en Canapé** : ses trois boutons s'atteignent aux flèches (`Principal.cartonEnMain`, `focusCarton`, `habillage.boutonsCarton`) ; le focus se pose sur « Lire maintenant », OK active le bouton qui a le focus. Avant, OK lançait toujours l'épisode, Gauche et Droite sautaient dans le film (ce qui retirait le carton) et Haut ou Bas appelaient la barre, cachée pendant le carton. Consigne du carton : « Flèches : choisir · OK : valider · Retour : arrêter ». En Bureau, Entrée lance toujours l'épisode.
- **Image étroite** : la proposition « remplir l'écran » ne s'affiche plus pendant le carton (elle le recouvrait).
- **« En écoute » d'une radio** : consigne « OK : pause · Retour : revenir à la page » (il n'y a qu'un bouton).
- **Jeu d'essai de la lignée** (`essais/fabriquer_bibliotheque_lignee.py`) : un dossier par album, sous celui de l'artiste ; le rayon Musique en montre dix cartes.
- **Outil d'écran** `essais/capture_ecran.sh` (rangé dans le dépôt, le dossier temporaire ayant été vidé trois fois) : `VAR=... bash essais/capture_ecran.sh <étiquette> <données> <canape oui|non> <délai ms> [sortie]`.
- Vérifié à l'écran : carton en Canapé sur une série en 4/3 (Droite sur « Arrêter là » ; Bas, Bas, OK pose « Fin des programmes : après celui-ci ») ; rayon Musique à dix albums en Bureau et en Canapé ; « En écoute » pendant une radio servie en local (« En direct », barres au son, Retour rend le focus à la carte quittée). 36 essais conformes.
- Toujours NON vérifié : le clic réel sur une carte d'album (l'outil d'essai n'ouvre pas les cartes au clic), une vraie radio du web, une vraie discothèque.

## 0.65.2 (2026-12-16) : lot 10a, découpage de bibliotheque.py (plan `etudes/PLAN_LOT10.md`)

- Aucun changement de comportement. `bibliotheque.py` : 2 591 → 1 860 lignes environ. Nouveaux modules dans `appli/mire` :
  `schema.py` (tables, colonnes ajoutées, vues, index, révisions numérotées, `BaseTropRecente`), `modeles.py` (`ModeleMedias`, `ModelePlaylists`),
  `accueil.py` (« Reprendre », « Ajoutés récemment », rangées par rayon, épisode suivant), `suivi_fichiers.py` (`relever`, `empreinte`,
  disparus, revenus, déplacés), `versions.py` (versions d'un film, cartes et page d'une saga ; les règles restent dans `sagas.py`),
  `constantes.py` (rayons, états de fiche, colonnes des cartes, `SOUS_DOSSIER`, partagés par ces modules).
- **Convention** : une méthode privée sortie devient une fonction `nom(biblio, ...)` au corps inchangé (`self.` → `biblio.`) ; les slots restent
  dans `Bibliotheque` et appellent le module en une ligne. Un module sorti n'importe jamais `bibliotheque.py` (sauf sous `TYPE_CHECKING`) :
  ce qu'il partage passe par `constantes.py`. Six méthodes privées gardent un relais d'une ligne parce que les essais les appellent
  (`_apercu`, `_recents`, `_a_reprendre`, `_reunir_versions`, `_carte_de_saga`, `_cartes_de_saga`). `bibliotheque.py` réexporte les
  noms qu'on importe encore depuis lui (`RECENTS_MAX`, `EXTENSIONS_VIDEO`, `OUBLI_APRES_S`, `RETRAIT_MASSIF_MIN`, `relever`, `BaseTropRecente`, `REVISION_COURANTE`).
- Exécuté par un sous-agent Sonnet, relu par Opus : chaque fonction déplacée comparée à la méthode d'origine (seuls écarts : indentation des
  lignes de suite, une variable locale renommée dans `charger_accueil` parce qu'elle masquait la fonction `recents`), imports remis au style
  `from mire.…`, réexports réduits à ce qui sert. `ruff --select F` : un seul signalement, antérieur (variable `identifiant` inutilisée).
- Vérifié : 36 essais conformes ; accueil et rayon Films (jeu des sagas), rayon Musique (jeu de la lignée) à l'écran.
- Suite : 10b (composants sortis de `Principal.qml`), puis 10c (`logique.js` et son essai).

## 0.65.3 (2026-12-16) : lot 10b, cinq composants sortis de Principal.qml (plan `etudes/PLAN_LOT10.md`)

- Aucun changement de comportement. `Principal.qml` : 2 069 → 1 629 lignes. Nouveaux fichiers dans `appli/mire/qml` :
  `BarreMusique.qml` (barre claire du bas ; alias `boutons`, que la télécommande parcourt), `VoletSuite.qml` (volet « À suivre »),
  `FinDesProgrammes.qml` (mire ronde de fin et écran éteint, avec leurs raccourcis), `EcranAttente.qml` (attente du film du soir,
  avec ses raccourcis), `Raccourcis.qml` (les Shortcut du lecteur et de la bibliothèque).
- **Restent dans `Principal.qml`** : l'état que lisent les raccourcis (`cartonEnMain`, `telecommandeSurBarre`, `suiteSurPage`) et les
  fonctions de télécommande. **Toute touche nouvelle s'ajoute dans `Raccourcis.qml` et dans `FicheRaccourcis.qml`.**
- `FinDesProgrammes` n'est qu'un porteur sans taille : ses deux écrans se posent sur la scène (`couche`) à leurs hauteurs d'origine
  (mire 9, écran éteint 20), sinon l'écran éteint passerait sous les voiles.
- Les éléments de la page sont passés sous un autre nom que leur id (`lecteurHabille: habillage`, `voletImage: voletReglages`,
  `champRecherche: saisie`, `barreClaire: pied`, `couche: scene`...). Comme `HabillageLecteur`, les composants lisent `lecteur` directement.
- Vérifié : 36 essais conformes ; à l'écran, barre de la musique (morceau lancé par `telecommande:lire=`), lignée et volet « À suivre »
  sur la page, Échap qui le ferme, barre d'une série en Canapé (Bas puis Droite), attente du film du soir, mire de fin, « Éteindre
  maintenant » puis rallumage par une touche ; aucun avertissement QML.
- Vu en passant, antérieur : `MIRE_LIRE=1` ne lit plus rien dans le rayon Musique depuis la 0.65.0 (la grille porte des albums) ;
  pour un essai, passer par le geste `telecommande:lire=<chemin d'un morceau>`.
- Suite : 10c (`logique.js` et son essai).

## 0.65.4 (2026-12-16) : lot 10c, logique QML essayée sans fenêtre (audit développeur D-C4)

- Aucun changement de comportement. `appli/mire/qml/logique.js` (`.pragma library`, fonctions pures, aucun id QML) :
  `decisionFinDeTitre` (fin des programmes, épisodes encore demandés, file « À suivre », extraits, chaîne, réglage « Enchaîner » ;
  rend une action que `Principal.finDeTitre` applique), `ligneeRestante`, `ligneeACompleter`, `avecFournee`, `sansLignee`,
  `neigeAuDepart`, `neigeAccrocheALArrivee` (branchées dans `Principal.qml` et `NeigeZapping.qml` par `import "logique.js" as Logique`).
- L'épisode suivant n'est demandé à la base que quand la décision en a besoin (`episodeApres`, fonction passée en paramètre).
- Essai `essais/test_logique_qml.py` (44 contrôles) : charge `logique.js` dans un `QJSEngine`, ligne `.pragma library` retirée.
  Piège : sans `QCoreApplication`, `QJSEngine` fait tomber le processus (code 127, aucun message).
  Vérifié qu'il échoue sur une règle volontairement cassée.
- Vérifié : 37 essais conformes ; à l'écran, carton de l'épisode suivant en fin d'épisode, lignée et volet « À suivre »,
  zapping (Bas depuis la chaîne 1 ouvre le Guide).
- **Lot 10 terminé, plan des corrections 0.61 terminé** (reste D-I7, qui attend une compilation lancée par Cédric).
- Compilation d'essai de la 0.65.4 (run 49856436388) : essais Linux en échec sur `test_constats` (chemins Windows écrits en dur,
  jamais joués sous Linux avant : la dernière compilation datait de la 0.51). Essai corrigé (chemins construits selon le système),
  pas le code de Mire. Le Linux de ce run n'a donc pas d'archive ; Windows et Mac ne dépendent pas de lui en essai.
- D-I7, première moitié (constatée par Cédric le 2026-12-16 sur l'installeur de ce run) : après un lancement normal,
  `mire.log` écrit (13 Ko) et `plantage.log` vide. Seconde moitié (plantage provoqué) : aucun moyen de la faire, l'appli
  compilée n'a pas de levier pour planter ; proposé `MIRE_PLANTER=1`, en attente de Cédric.

## 0.65.5 (2026-12-16) : audit de rapidité, actions 1 à 3 (`etudes/AUDIT_RAPIDITE_0.65.md`, non suivi)

- Audit mené sur des bases factices (4 600, 23 000 et 92 000 titres ; scripts dans le scratchpad de la session, à ranger dans `essais/` : action 10). Verdict : rien à gagner sur une petite bibliothèque, gels de 1 à 18 s sur une grande. Dix actions dans l'ordre du rapport ; Cédric a dit « vas-y ».
- **Index** `medias_par_saga (saga_id)` et `medias_par_nom_de_serie (serie)` (`schema.INDEX`, posés au lancement). `films_de_saga` (une fois par saga) et `_image_de_serie` (une fois par série) lisaient toute la table. Sans `ANALYZE` : avec lui, `etiquettesPerso` et `frisePerso` ralentissaient (vu sur une copie). Pas de numéro de révision : un index de plus ne gêne pas une Mire plus ancienne.
- **Note de position** (`noterPosition`, toutes les 5 s en lecture) : l'accueil n'est relu que si ses rangées changent (titre vu, entrée ou sortie de « Reprendre », titre pas encore en tête).
- **Changer de page ne relit plus l'accueil** : `_recharger_grille` (rayon, filtre, série, saga, album, recherche) ; `_recharger` (grille + accueil) reste pour les changements de données.
- Mesuré, grande base (92 000 titres), slots : Films 3 808 → 58 ms, Séries 3 846 → 72 ms, accueil 592 → 37 ms, note de position 598 → 44 ms. Dans l'appli (`MIRE_CHRONO=1`) : plus aucun gel pendant 50 s de lecture (avant : 0,6 s toutes les 5 s) ; ouvrir un rayon en Canapé 0,4 à 0,5 s (avant 1 à 4 s), Musique 1 s ; première image 5,0 s (avant 5,4 à 6,2).
- Reste, actions 4 à 10 du rapport : lancement avec plusieurs sources (14,7 s avant la première image avec quatre sources), composition des chaînes sur le fil d'interface (2 s avant la première image), rafales de fiches, recherche à chaque lettre, musique en albums, cache des morceaux, réunion des versions au lancement, banc de rapidité dans le dépôt.
- 37 essais conformes. NON vérifié : un vrai disque ou NAS (bases factices sans fichiers), la vidéo à l'œil pendant la lecture.

## 0.65.6 (2026-12-17) : banc de rapidité rangé dans le dépôt (audit de rapidité, action 10)

- Les scripts de l'audit avaient disparu avec le dossier temporaire : réécrits dans `essais/`.
- `essais/banc_fabriquer.py <dossier> [--facteur 0.25] [--fichiers]` : base factice par insertion directe (facteur 1 = 3 000 films dont 137 sagas,
  7 000 épisodes, 80 000 morceaux, 2 000 vidéos perso ; 92 000 titres, 2 s). Tout est « sondé », « fiche à jour », « écouté », et
  `reglages.json` coupe fiches en ligne et écoute : rien ne part à TMDB, aucun fichier n'est ouvert. `--fichiers` crée un fichier vide
  par titre (dates distinctes) et déclare les quatre sources (40 s).
- `essais/banc_mesurer.py <donnees>` : slots joués trois fois sur une copie, médiane, seuil par slot (grande base, alerte sans échec) ;
  `--lancement [--secondes 30]` : appli réelle sur une copie (`MIRE_CHRONO=1`), première image et gels de plus de 250 ms.
  **Une fenêtre de Mire s'ouvre à l'écran pendant `--lancement`.** Pas un `test_*.py` : `tout.py` ne le joue pas, il se joue à la main.
- Mesures de départ (0.65.5, grande base, poste chargé : modules en 1,2 s au lieu de 0,4 s dans l'audit) : lancement sans source,
  première image 8,9 s (gel de 2,1 s des chaînes juste avant) ; quatre sources, 17,0 s, puis gels de 6,4 s et 4,7 s. Slots au-delà du
  seuil : Musique 547 ms, album ouvert 488, fiche d'album 484, stations 375, fond du Guide 387, lignée 209, refus de lignée 212,
  lecture des chaînes 1 369, composition 1 850, **50 fiches notées rayon Films ouvert : 13 204 ms**.

## 0.65.7 (2026-12-17) : lancement avec des sources (audit de rapidité, action 4)

- `_ranger_fichiers` ne fait plus la fin de parcours lui-même : il range les titres nouveaux, puis `_conclure_parcours` fait une seule
  fois, pour toutes les sources parcourues ensemble, bonus, séries, versions, `_recharger` et `parcoursFini`. Il attend que le dernier
  parcours en cours se termine, au plus `ATTENTE_MAX_REGROUPEMENT_MS` (5 s, pour qu'un NAS lent ne retienne pas les autres sources).
- Un parcours sans titre nouveau ni changement (le cas de presque chaque lancement) ne relit rien et n'annonce rien, qu'il soit léger ou
  complet. `parcoursFini` porte maintenant le nombre de titres NOUVEAUX (avant : fichiers trouvés) ; ses trois abonnés ignorent ce nombre.
- `_parcourir` ne décrit plus les fichiers déjà connus, même en parcours complet : seules leur taille et leur date servaient, et
  `suivre_fichiers` les tient à jour depuis le relevé. Décrire 92 000 fichiers connus prenait le verrou de Python et retardait le QML.
- Essais : `test_bibliotheque` attend une seule annonce pour deux sources ajoutées ensemble ; `test_actualisation` vérifie qu'un parcours
  complet sans nouveauté n'annonce rien. 37 conformes.
- Mesuré (grande base, quatre sources, `banc_mesurer.py --lancement`) : première image 17,0 s → 10,0 s ; gels après la première image
  6,4 s + 4,7 s → aucun. Reste un gel de 2,8 s juste avant la première image : la composition des chaînes (action 5). Sans source : 8,6 s.
- NON VÉRIFIÉ : la conclusion forcée au bout de 5 s (source lente) n'a pas d'essai ; un vrai NAS.

## 0.65.8 (2026-12-17) : chaînes, lecture de la base limitée aux colonnes utiles (audit de rapidité, action 5, première moitié)

- `chaines._lire_base` ne lit plus `SELECT *` mais les colonnes de `COLONNES_COMPOSEES` (20 colonnes, en tuples). **Une colonne que
  `composer` ou ses aides se mettent à lire s'ajoute à `COLONNES_COMPOSEES`**, sinon elle manque à l'antenne seulement.
- Mesuré (grande base, `banc_mesurer.py`) : lecture 1 369 → 1 017 ms ; composition complète 1 850 → environ 2 000 ms (poste chargé,
  la composition elle-même pèse environ 1 s). Le `SELECT` de 92 000 lignes coûte à lui seul 0,7 s sur ce poste, même sur la table.
- Seconde moitié (composer hors du fil d'interface) : elle change ce que l'accueil montre au lancement, proposée à Cédric avant le code.

## 0.65.9 (2026-12-17) : rafale de fiches en ligne (audit de rapidité, action 6)

- Cause principale, trouvée au profil : `versions.reunir_versions` filtre par `fiche_id IN (...)` à chaque fiche rangée, sans index :
  deux lectures complètes de la table par fiche (165 ms à 92 000 titres). Index `medias_par_fiche (fiche_id)` ajouté (`schema.INDEX`,
  sans numéro de révision).
- `appli/mire/cadence.py` (nouveau) : `Cadence(action, intervalle_ms)`, sert la première demande tout de suite puis au plus une fois
  par intervalle, la dernière d'une rafale n'étant jamais perdue. Employée pour la relecture de l'affichage après une fiche
  (`Bibliotheque._relecture_fiches`, 500 ms) et pour le signal `fiches.change` (500 ms, il fait relire `titresSansFiche` à la page du rayon).
  Un choix fait à la main (« Ce n'est pas le bon film ») reste servi sans retard.
- `noter_fiche` et `noter_saga` ne lisent plus `sagas_montrees` (toute la table) : un film de saga demande une relecture, regroupée.
- Essais : `essais/test_cadence.py` (nouveau), 38 conformes. Le banc mesure la rafale comme elle arrive (une fiche toutes les 25 ms,
  boucle d'événements servie), en temps de calcul du fil d'interface.
- Mesuré (grande base) : 50 fiches, 13 204 ms (ancienne mesure, sans pause entre fiches) → 531 ms de calcul (poste très chargé :
  « titres sans fiche » y prenait 102 ms au lieu de 34).
- NON VÉRIFIÉ : une vraie rafale TMDB dans l'appli (la base factice n'envoie rien, à dessein).

## 0.65.10 (2026-12-17) : recherche différée (audit de rapidité, action 7)

- Champ de recherche (`Principal.qml`, `saisie`) : la recherche part 250 ms après la dernière lettre (`rechercheDifferee`), plus à
  chaque lettre ; Entrée la lance tout de suite. La page Recherche s'ouvre donc 250 ms après la première pause de frappe.
- Vu à l'écran (grande base, Bureau) : « filme » tapé lettre à lettre à 80 ms d'écart, aucun gel pendant la frappe, page Recherche
  et mire « Aucun titre ne correspond ». Avant : une recherche par lettre (« f » seul : 0,3 s à 92 000 titres). 38 essais conformes.
- NON VÉRIFIÉ : Entrée pendant le délai, mode Canapé (clavier du téléphone compris : il passe par `telecommande`, pas par ce champ).

## 0.65.11 (2026-12-17) : rayon Musique en albums (audit de rapidité, action 8)

- `albums.dossier_de` découpe la chaîne au lieu de passer par `PureWindowsPath` (même résultat, racines comprises : « C:\ »,
  « \\nas\partage\ », « \ » ; contrôlé contre `PureWindowsPath` sur douze formes de chemins dans `test_albums.py`).
- Album ouvert et en-tête d'album : `_morceaux_du_rayon(dossier)` ne lit que les morceaux sous ce dossier
  (`replace(chemin, '/', '\') BETWEEN ? AND ?`, bornes par `albums.sous_le_dossier`), puis garde ceux du dossier lui-même.
  La comparaison est faite par SQLite sur toute la table (les chemins mêlent les deux barres, l'index ne sert pas), mais sans
  créer 80 000 lignes Python.
- Mesuré (grande base, poste chargé) : album ouvert 488 → 114 ms, fiche d'album 484 → 112 ms ; `dossier_de` sur 80 000 morceaux
  1,6 s (profil de l'audit) → 0,2 s. Rayon Musique toujours 0,7 s : la lecture des 80 000 morceaux, traitée par l'action 9.
- 38 essais conformes.

## 0.65.12 (2026-12-17) : morceaux gardés en mémoire (audit de rapidité, action 9)

- `Bibliotheque._morceaux()` : les morceaux visibles (vue `presents`, colonnes `COLONNES_MORCEAUX`) lus une fois et gardés tant que
  `total_changes` ne bouge pas. Servent au rayon Musique sans filtre, aux stations, au fond du Guide et à la lignée. Oubliés au changement
  de profil et à la restauration (ils changent la vue sans écrire). La position notée pendant une écoute est reportée sur place
  (`_suivre_note_en_memoire`) : sinon chaque note, toutes les 5 s, aurait vidé la liste et la lignée serait toujours partie « à froid ».
- `stations.py` : `famille_de` gardée en mémoire (`lru_cache`), décennies en un passage, calcul gardé tant que la liste est la même
  et que l'heure n'a pas tourné. `lignee._cle` et `bibliotheque._genres_de` en `lru_cache`.
- `versions.reunir_versions` ne relit plus le nom des fichiers d'une fiche qui n'a qu'un fichier (le cas de presque tous).
- Banc : stations, fond du Guide et lignée mesurés « à froid » (liste relue) et « en mémoire », plus « lignée après une note de position ».
- Mesuré (grande base, poste chargé) : stations 375 → 0 ms en mémoire (893 à froid) ; fond du Guide 387 → 17 ms (904 à froid) ;
  lignée 209 → 201 ms après une note de position (243 en mémoire, 912 à froid) ; rayon Musique 547 → 301 ms ; ouverture 701 → 640 ms.
- Limites : « à froid » (première demande après un parcours, une sonde, une fiche) coûte plus qu'avant (0,9 s au lieu de 0,4 s : la
  liste lit 14 colonnes pour tous les usages). Les stations voient un morceau écouté au plus une heure après. La liste en mémoire pèse
  quelques dizaines de Mo à 80 000 morceaux (non mesuré). Refus de lignée inchangé (234 ms).
- 38 essais conformes (`test_profils` : report de la position ; `test_stations` : calcul gardé, recalcul à l'heure ou sur autre liste).

## 0.65.13 (2026-12-17) : chaînes composées en fond au lancement (audit de rapidité, action 5, seconde moitié)

- Choix de Cédric : pendant la composition, **tuiles vides** dans « En ce moment » (la place est gardée, rien ne se déplace).
- `chaines.py` : `enCeMoment` et `rendezVous` (l'accueil) passent par `_du_jour_sans_attendre` ; au-delà de
  `TITRES_COMPOSITION_EN_FOND` (5 000 titres), la composition part dans un fil (`_composer_en_fond`) qui lit la base par sa propre
  connexion en lecture seule (`mode=ro`), après validation des écritures en attente ; les playlists sont lues avant, sur le fil
  d'interface (celles par règles passent par la bibliothèque). Résultat rendu par le signal `_composition_finie`, jeté s'il est
  d'une génération passée (`_generation`, avancée par `_oublier` et par toute composition sur place). Tout le reste (page Chaînes,
  lecture, zapping, Guide, téléphone) appelle `du_jour`, qui compose sur place si rien n'est prêt. Slot `antennePrete()`.
- Au lancement, le fil attend la première image (`attendre_premiere_image`, appelé par `lancer.py`) : la trace (`MIRE_TRACE_FIGE`)
  montrait le fil de rendu créant le rendu mpv pendant que la composition lui disputait le verrou de Python.
- `PageAccueil.qml` : quatre tuiles vides (`TuileAntenne`, `programme.vide` : aplat, ni clic, ni focus ; `rangees()` saute la rangée) ;
  le soir (dès 18 h), la hauteur de l'annonce du film du soir est gardée pendant l'attente.
- Mesuré (grande base, trois lancements chacun, `banc_mesurer.py --lancement`) : première image 5,0 à 5,1 s → 4,2 à 4,3 s ;
  gel avant la première image 1,4 s → 0,6 s ; aucun gel après. Le gel restant est la création du rendu mpv.
- Vu à l'écran : tuiles vides puis vraies tuiles et Guide, sans décalage (Bureau, 21 h 07) ; Canapé ; petite bibliothèque (2 760 titres,
  composée sur place, pas de tuile vide). Essai `essais/test_chaines_en_fond.py` (résultat identique à une composition sur place,
  résultat périmé jeté ; vérifié qu'il échoue sans la garde de génération). 39 essais conformes.
- Bases du banc rangées dans `essais/_banc/` (non suivi) : le dossier temporaire a perdu des fichiers pendant la fabrication.
- NON VÉRIFIÉ : un jour sans film du soir après 18 h (la place gardée se referme, la page remonte d'un cran) ; la base verrouillée
  pendant la lecture du fil (repli : composition sur place à la demande suivante, seulement lu) ; la lignée à l'écran sur la grande
  base (pas de vrais fichiers, seul le banc la mesure) ; un vrai NAS ; Mac.

## 0.65.14 (2026-12-17) : fin de l'audit développeur 0.61, plantage provoqué, télécommande

- **Contrôle de clôture** : chaque constat de `etudes/AUDIT_DEVELOPPEUR_0.61.md` (B1, I1 à I7, C1 à C6) relu dans le code : corrigé. Puis relecture
  de tout ce qui a changé de la 0.61.0 à la 0.65.13 (deux sous-agents, un pour le QML, un pour le Python) : 18 défauts, corrigés en 0.65.14 et 0.65.15.
- **Régression de la 0.61.1** : l'appli compilée ignorant toute variable `MIRE_*`, l'essai de lancement de la compilation ne pouvait plus ni capturer ni quitter
  (il passait sur Mac et Linux, c'était le seul contrôle de Mire sur Mac ; sous Windows il échoue depuis toujours, faute d'OpenGL). `MIRE_ESSAI=1` rend ces variables.
- **D-I7** : `MIRE_PLANTER=1` (avec `MIRE_ESSAI=1` dans l'appli compilée) provoque une violation d'accès juste après l'ouverture du journal. Nouvelle étape
  « Essai du journal de plantage » dans `build-windows`, **bloquante** : `plantage.log` doit se remplir. Essai `essais/test_leviers.py` (appli compilée simulée par `sys.frozen`).
- **Focus en Canapé** : `Principal.rendreFocusALaPage()` est la seule façon de rendre le focus en différé après la fermeture d'un écran ; elle ne fait rien si un
  écran plein cadre ou « Pas de signal » est ouvert, et vise « En écoute » ou la page d'un film s'ils sont là. Avant : OK sur la mire de fin relançait le film
  caché dessous, OK dans le Guide ouvert pendant une vidéo ouvrait une fiche, « Réessayer » dans « En écoute » perdait la télécommande.
- `voileSurTout` = `voileOuvert` sans « En écoute ». **Tout raccourci Échap ou Retour de `Raccourcis.qml` teste `!voileOuvert && !panneLecture`** : deux Shortcut actifs sur la même
  touche s'annulent, et plus rien ne répond.
- « Dans la lignée » depuis « En écoute » n'ouvre plus le volet « À suivre » dessous (la file y est déjà). Carton de fin d'épisode : ses flèches marchent même si la barre était en main.
  Touche Menu ou M sans effet sur une série, une saga, un album ou une station.
- Outil `essais/rejouer_touches.py` : rejoue des touches sans fenêtre visible (raccourcis compris) et écrit où est le focus après chacune.
- Vérifié : neuf scénarios de télécommande rejoués avec cet outil (fin de film, Guide pendant une vidéo, lignée, fiche et panne sous « En écoute », carton).
- NON vérifié : une vraie fin de vidéo, une vraie panne de radio, une vraie télécommande ; l'étape de plantage et l'essai de lancement dans une vraie compilation.

## 0.65.15 (2026-12-17) : chaînes en fond et base, défauts trouvés à la relecture

- **Chaînes en fond** (`chaines.py`, au-delà de 5 000 titres) :
  - l'accueil garde la dernière grille (`_derniere`) pendant que la suivante se compose ; avant, ses tuiles se vidaient à chaque rafale de fiches, pas seulement au lancement ;
  - un seul fil à la fois ; un résultat périmé ne devient pas la grille du jour mais s'affiche en attendant, sinon un poste lent ne montrait jamais rien ;
  - **changer de profil ou restaurer une base passe par `_tout_oublier`** (nouvelle « époque ») : rien de l'ancien profil ne se montre plus ;
  - un échec du fil fait composer la demande suivante sur place ; avant, il relançait un fil sans fin (272 fois en 3 s) ;
  - la base s'ouvre par son chemin, puis `PRAGMA query_only` : l'adresse `file:` cassait avec un `#`, un `%41` ou un chemin réseau ;
  - une composition sur place pendant l'attente prévient l'accueil ; playlists par règles : bibliothèque lue une fois pour toutes (`medias_pour_regles`, devenue publique).
- **`noter_fiche`** : un film sans fiche ne fait plus relire toute la musique (27 ms → 0,1 ms par fiche à 92 000 titres) ; une fiche refusée retire la carte de saga de la grille ouverte.
- **`noterPosition`** : un titre déjà vu ne relit plus l'accueil toutes les 5 s (`PAUSE_ENTRE_LECTURES_S`).
- **`sagas.regrouper`** : un nom sans année ne relie plus deux films d'années différentes (« King Kong », 1933, 2005).
- Vérifié : 40 essais conformes ; grande base (92 000 titres), rafale de 20 s : aucune tuile vide.
- Pas fait : pendant que le fil lit une grande base, une écriture attend 0,2 à 0,4 s sur le fil d'interface (une fois par composition).
- NON vérifié : à l'écran sur une vraie grande bibliothèque ; un vrai NAS ; Mac.
- **Audit développeur 0.61 clos.** Reste hors audit, chez Cédric : compilation, mise à jour en un clic entre deux versions publiées, séance avec le Narrateur, INPI et TMDB.

## 0.65.16 (2026-12-17) : le mode serveur redémarre

- `appli/serveur.py` ne démarrait plus depuis le 2026-12-13 (`d8b1454` : `RAYONS` retiré de `partage.py`), et une boucle `for signal in` ajoutée en 0.44.5
  masquait le module `signal`. Manqué par l'audit développeur, trouvé par l'audit designer 0.65. Rayons acceptés : `categories.RAYONS_DE_FICHIERS`.
- Essai `essais/test_serveur.py` : démarre le vrai serveur sur 127.0.0.1, lit sa page, vérifie le refus d'un rayon inconnu. 41 essais conformes.
- NON vérifié : le conteneur Docker, l'arrêt par `docker stop`.
- **Audit designer 0.65** rendu (`etudes/AUDIT_DESIGNER_0.65.md`, non suivi) : 3 bloquants (volume, « vu » non corrigeable, playlist ni supprimée ni renommée),
  14 importants, 15 de confort, 3 propositions. Rien n'en est corrigé : choix de Cédric, maquettes d'abord.

## 0.65.17 (2026-12-17) : audit designer 0.65, corrections sans choix de conception

- Rapport : `etudes/AUDIT_DESIGNER_0.65.md` (3 bloquants, 15 importants, 17 de confort), captures dans `etudes/captures_0.65/` (non suivis).
- **I15, panneau « Fin des programmes » en Canapé** : il s'ouvrait sans prendre le focus, et Haut puis OK arrêtait l'épisode. `Principal.choixFinEnMain`
  et `focusChoixFin` : haut et bas parcourent les lignes, OK choisit, Retour ferme, le focus revient au bouton. **Tout raccourci de flèche du
  lecteur porte `!hote.choixFinEnMain`**, comme `!hote.cartonEnMain`. La barre ne se range plus panneau ouvert. `BoutonPicto.sansBulle`.
- **C1** : la page d'accueil commence 1,2 u avant son contenu (`PageAccueil.debord`), la première carte grossie au focus n'est plus rognée.
- **C7** : `Jetons.sansOrphelin` (espace insécable de « Saison 1 · Épisode 2 »), à l'affichage seulement : en base, la recherche ne trouverait plus.
- **C9** : section des Réglages reculée d'un pixel, le filet gauche des boutons était mangé.
- **C16** : un texte déjà dit par le bouton qui le porte est `Accessible.ignored` (cartes, choix, colonne, tuiles, frise, fiche, grille).
  **Règle pour tout nouveau bouton composé** : le nom accessible sur le bouton, ses textes ignorés. Une carte commencée dit « reste 30 min ».
- **I14** : le compte d'une playlist est fait dans `presents`, donc juste pour un profil enfant ; vide, elle lui dit « Rien à lire ici avec ce profil. »
- `test_accueil` échouait une fois sur huit à l'arrêt de Python (fil des sondes) : il sort par `os._exit`, 25 réussites de suite.
- Vérifié : 41 essais (`test_constats` a échoué une fois dans la série complète, poste chargé, puis 13 réussites seul : à surveiller) ; à l'écran, panneau (choix, Retour, reprise de la barre), accueil en Canapé, carton de fin, Réglages, playlist d'un profil enfant ;
  arbre relevé par UI Automation sur l'accueil. NON vérifié : Narrateur à l'oreille, vraie télécommande.

## 0.66.0 (2026-12-17) : volume, vu / à voir, playlists (audit designer 0.65, B1 à B3, maquettes validées)

- **Volume (B1)** : `ReglageVolume.qml` (haut-parleur et réglette verticale) dans la barre du film et dans « En écoute » ; haut et bas règlent, OK coupe,
  Retour referme, pas de 5. `RepereVolume.qml` en haut à droite de l'image (molette, Ctrl+↑ ↓, Ctrl+M) ; « Son coupé » reste affiché. Réglette
  horizontale dans `BarreMusique`, en Bureau. La piste son a son propre dessin (`Picto` `langue`). `Principal.changerVolume` et `couperSon`.
  Ctrl+↑ ↓ garde son rôle (déplacer l'entrée) quand la colonne de gauche a le focus : `Principal.railEnMain`.
- **Vu / à voir (B2)** : `bibliotheque.marquerVu(cible, vu)`, `etatVu(cible)`, `annulerMarquage()`, signal `marquageChanged`. Cible : un chemin, `serie:` ou
  `saga:`. Depuis l'interface, passer par `Principal.basculerVu` : il porte l'annulation par le geste inverse. Bandeau `BandeauMarquage.qml`, 6 s.
  `vus.py`, table `dates_vu` (pas de colonne en plus : une Mire plus ancienne ouvre encore la base). À la synchronisation, le dernier geste l'emporte.
- **Playlists (B3)** : renommer et supprimer (deux appuis en 6 s) dans `PagePlaylists`, nom demandé à la création (`NomPlaylist.qml`), table
  `playlists_retirees` pour qu'un autre poste ne fasse pas revenir une playlist supprimée. Contrôle du nom : `bibliotheque.refusDuNom`.
- **Piège, `Menu` de Qt** : une ligne `visible: false` garde sa place aux flèches. `activeFocusOnTab: visible` la fait sauter (`menuCarte`).
- Outils : `MIRE_GESTES` et `rejouer_touches.py` acceptent `Ctrl+Up` ; `essais/test_vus.py` (30 contrôles).
- **Écarts avec les maquettes** : pas de bouton pour une saison entière (il viendra avec la page d'une série par saisons) ; en Canapé, le volume de la
  musique se règle dans « En écoute », pas dans la barre du bas ; en Canapé, le bandeau ne prend pas le focus, le geste inverse annule ; au renommage en
  Canapé, les boutons passent sous le champ ; confirmation de suppression : « Ses titres restent dans Mire. », sans le nombre.
- Vérifié : 42 essais ; télécommande rejouée hors écran (menu, fiche, série, saga, playlists, réglette en film et en musique) ; captures Bureau et Canapé à 1440 × 900.
- NON vérifié : vraie télécommande, Narrateur, deux vrais postes synchronisés, glisser à la souris sur les réglettes, dépôt d'une carte sur « nouvelle playlist », fenêtre de 1280.
- Défaut plus ancien, non corrigé : **en Canapé, dans une playlist, les boutons Lire, Monter, Descendre et Retirer cachent le titre de chaque ligne**, et un nom long sort de l'écran.

## 0.67.0 (2026-12-17) : cartouche d'un titre, page d'une série par saisons, nom de la série (audit designer 0.65, I1 à I3, maquettes validées)

- **Cartouche (I1)** : `Cartouche.qml` remplace les menus Qt des cartes et des tuiles d'antenne. Clic droit, appui long, touche Menu (M en Canapé). Ouvrir par
  `Principal.ouvrirCartouche(chemin, élément, volet)` ; `decrire()` dit ce qu'on peut faire d'un titre, d'une « serie: », d'une « saga: » ou d'une radio (rien pour
  un album ni une station). Playlists et étiquettes s'y cochent et s'y créent. **Tout élément qui a une fonction ou un signal `menu` répond à la touche Menu** (`elementAMenu`).
  `VoletEtiquettes` ne sert plus qu'à la frise (plusieurs vidéos), `NomPlaylist` au dépôt d'une carte.
- **Page d'une série (I2)** : `PageSerie.qml`, `series.py` (règles pures), `bibliotheque.pageSerie`. Elle s'ouvre sur la saison et l'épisode à voir. Cible de
  marquage « saison:n:Série ». Échap au Bureau revient aux séries.
- **Nom de la série (I3)** : une carte d'épisode dit la série, puis « S2 É4 · Crue · reste 18 min » ; de même dans les playlists et « À suivre ».
- **Écarts avec les maquettes** : bouton « Marquer la saison comme vue » ajouté (à droite des saisons au Bureau, sous la liste en Canapé) ; en Canapé, résumé et fiche
  sous la liste ; gauche et droite ne changent pas de saison depuis une ligne d'épisode ; au Bureau, la première ligne du cartouche a le focus dès l'ouverture.
- Vérifié : 43 essais (dont `test_series.py`) ; captures Bureau et Canapé du cartouche (film, épisode, série, saga, radio, antenne, playlists, étiquettes, profil enfant) et
  de la page (une, deux, dix saisons, hors saison) ; télécommande rejouée hors écran : ouverture, fermeture, focus rendu, création d'une playlist, retour de lecture.
- NON vérifié : vraie télécommande, souris réelle et appui long, Narrateur, image floutée d'un épisode, cartouche sur un morceau, liste d'étiquettes plus haute que l'écran.
- Limite : « Hors saison » compte comme une saison dans « 10 saisons ».
- Toujours en attente de Cédric : I4 à I8, C3, C5, C6, C17 de l'audit, et les lignes d'une playlist en Canapé (boutons qui cachent le titre ; maquette d'abord).

## 0.68.0 (2026-12-17) : neuf points de l'audit designer 0.65 (I4 à I8, C3, C5, C6, C17), acceptés tels quels par Cédric

- **I4** : `SyntheTitre.qml` porte le cartouche noir du bandeau de chaîne ; titre coupé à la largeur de l'écran.
- **I5** : le bouton principal se réduit à un filet blanc quand le focus est sur un bouton voisin (`cede` dans `Bouton.qml` et `BoutonPicto.qml`). Voisin : même parent ;
  pour un principal seul dans son groupe, donner `groupe` (bouton lecture de la barre). Un champ de texte voisin ne compte pas, Entrée y valide ce bouton.
- **I6** : `Bouton.retenu` (filet blanc, fond relevé, gras) pour toute option choisie. **`principal` ne sert plus qu'à l'action principale.**
- **I7** : `chaines.composer` range les films commencés (plus de 30 s) après les jamais entamés ; film du soir seulement s'il ne reste qu'eux.
- **I8** : la rangée de l'accueil s'appelle « Reprendre » ; « À suivre » ne nomme plus que la file.
- **C3** : un album ne dit que son artiste ; en Canapé, « 53 ép. ». **C5** : pas de radio dans « Ajoutés récemment ».
- **C6** : deux morceaux ou plus d'un même dossier y tiennent en une carte d'album (`accueil.carte_d_album`) ; elle ouvre l'album, Retour revient à l'accueil.
- **C17** : `TuileAntenne.qml` cadre une affiche dressée sur son tiers haut, dans la bande visible au-dessus du cartouche.
- Au passage : un album ou une station ne se glissent plus vers une playlist (ils en créaient une vide).
- Vérifié : 43 essais (`test_chaines`, `test_accueil` complétés) ; captures des neuf points ; album ouvert puis quitté à la télécommande, hors écran ; accueil de la grande
  base (92 000 titres) relu en 40 ms.
- NON vérifié : vraies affiches, vraie télécommande, volet d'étiquettes de la frise et « En écoute » à l'écran.
- Constaté, non corrigé : les grandes cartes de « Reprendre » coupent encore les affiches au milieu, comme les tuiles d'antenne avant C17.

## 0.68.1 (2026-12-17) : affiches de « Reprendre » cadrées sur leur tiers haut

- `ImageCadree.qml` (nouveau) porte le cadrage de C17 : une affiche dressée dans un cadre couché se cale sur son tiers haut. Employée par `TuileAntenne.qml` et `Carte.qml`.
- Vérifié : 43 essais, accueil capturé en Bureau et en Canapé. NON vérifié : vraies affiches.
- En préparation : maquette des lignes de playlist en Canapé (le cartouche à la place des boutons). Rien à coder avant l'accord de Cédric.

## 0.69.0 (2026-12-17) : lignes d'une playlist en Canapé, sans boutons (maquette validée)

- **Lignes** (`PagePlaylists.qml`, Canapé seulement) : titre entier, rayon et durée. OK lit la playlist à partir de là, Menu ouvre le cartouche. Extraits : de même, « Lire » et
  « Retirer ». Le Bureau garde ses boutons. Un nom de playlist trop long rétrécit, puis se coupe.
- **Cartouche** : `ouvrir(..., ajouts)` insère les gestes de la page (« Déplacer », « Retirer de la playlist ») sous la première ligne, `ouvrirActions` sert ce qui n'est pas un titre.
- **Déplacer** : la ligne en main (`rangEnMain`) suit haut et bas. `glisserElement` ne bouge que la liste affichée, `poserElements` écrit (OK), `annulerGlissement` relit la base (Retour,
  ou focus parti ailleurs). Ni « Déplacer » ni « Retirer » pour une playlist par règles ou un profil enfant.
- **Piège, `ListView`** : quand une ligne change de place, la liste rend le focus à son `currentIndex`. Il doit suivre la ligne qui a le focus, sinon le déplacement la lâche.
- Outil : `rejouer_touches.py` dit aussi le titre, le rang et « EN MAIN » de l'élément qui a le focus.
- Vérifié : 43 essais (`test_series` complété) ; touches rejouées hors écran (lire, déplacer et poser, annuler, retirer le dernier, sous-volets, extraits, playlist par règles, profil
  enfant), l'ordre relu dans la base ; captures Canapé et Bureau.
- NON vérifié : vraie télécommande, Narrateur, clic droit et appui long sur une ligne en Canapé.
- **Défaut plus ancien, reproduit, non corrigé : au Bureau, un profil enfant garde « Monter », « Descendre », « Retirer », et `_ecrire_elements` efface alors de la playlist tous les titres
  qu'il ne voit pas** (essai : quatre titres, un visible, « Retirer » vide la playlist). Décision de Cédric attendue.

## 0.69.1 (2026-12-18) : un profil enfant ne vide plus une playlist (accord de Cédric)

- `_ecrire_elements` garde à leur place les titres que la liste affichée ne montre pas (fichier absent, rayon fermé au profil en cours) ; les titres visibles se rangent dans les
  places restantes. Avant, seuls les fichiers absents étaient gardés, en fin de playlist.
- Au Bureau, un profil enfant n'a plus « Monter », « Descendre », « Retirer », ni « Retirer » sur un extrait (`PagePlaylists.modifiable`).
- Vérifié : 43 essais (`test_profils` complété, il échoue sans le correctif) ; playlist de quatre titres dont un visible : « Retirer » laisse les trois autres ; capture du Bureau en profil enfant.
- **Décision de Cédric (2026-12-18) : un profil enfant garde le droit de créer une playlist** (manuelle ou par règles, colonne de la page Playlists). Ne pas reproposer de le lui retirer.

## 0.69.5 (2026-12-18) : audit designer 0.65, points de confort sans choix (C2 en partie, C10, C11, C12, C15) et I9

- **C2** : `LienRetour.qml` (« ‹ Films ») est la forme du retour ; employé par la fiche, « Sans fiche » et « Fichiers à vérifier ». **Pas fait : « Tous les films », « Toutes les séries »,
  « Tous les albums » de `PageRayon.qml`** (bouton pris dans la navigation aux flèches ; à faire quand la discussion qui travaille sur ce fichier l'aura rendu).
- **C10** : page Chaînes sans chaîne = mire de service. **C11** : accueil vide, « Ajouter un dossier de films » ouvre le sélecteur (plus de détour par le rayon).
- **C12** : mire de départ, « Choisir le dossier des films » est plein tant qu'aucun dossier n'est choisi ; ligne « Chaînes » à l'étape « Prêt ».
- **C15** : `Jetons.traitChamp` (#6a6a6a) pour le filet des 16 champs de saisie.
- **I9** (Canapé, page Chaînes) : boutons du panneau sous le texte (`panneau.empile`), `FonduDroit.qml` sur les radios (sorti de `PageAccueil`), bouton principal blanc quelle que soit la chaîne.
- Déjà faits avant : C1, C7, C9, C16 (0.65.17), C3, C5, C6, C17 (0.68.0). Le lecteur en pictogrammes date de la 0.47.0.
- Vérifié : 43 essais ; captures Bureau (Chaînes vide et garnie, accueil vide, « Sans fiche », « Fichiers à vérifier », étape 2) et Canapé (Chaînes, fiche, étape 5).
- NON vérifié : le sélecteur ouvert depuis l'accueil vide, les flèches dans le panneau empilé, le lien de retour pris au clavier dans « Sans fiche » et « Fichiers à vérifier ».
- Attendent Cédric (maquette ou choix) : C4 (titres d'une saga), C8 (sections des Réglages), C13 (« En écoute » : arrêt, lignée), C14 (taille du Canapé liée à la fenêtre).

## 0.69.2 à 0.69.8 (2026-12-18) : fin de l'audit de rapidité 0.65, préparation des restes de l'audit développeur

Bilan de chaque constat de `etudes/AUDIT_RAPIDITE_0.65.md`, vérifié dans le code (pas seulement dans cette fiche) :
B1 (accueil à chaque note), B2 (index `saga_id`, `serie`), B3 (fins de parcours regroupées), B4 (chaînes en fond),
I1 (pages sans l'accueil), I2 (recherche différée), I3 (albums), C4 (banc dans `essais/`) : traités en 0.65.5 à 0.65.13.
B5 (rafale de fiches) : traité en 0.65.9, le reste dépend du poste (50 fiches : 875 ms de calcul étalés sur la rafale).
I4 (morceaux en mémoire) : traité en 0.65.12 et 0.69.7 ; reste le premier appel « à froid » (voir Limites). I5, I6 : 0.69.2 à 0.69.6.
Requêtes « par clé » qui lisaient toute la table : 0.69.8. `ANALYZE` et révision 5 écartés à dessein (0.65.5 : ralentissait la frise).
C1 (QML 0,6 s de plus) : ses causes étaient I6, réglées. C3 : rien à gagner. C2 (flou des épisodes) et B1 « la vidéo saccade » : supposés, non reproduits (il faudrait mesurer les images par seconde sur une petite carte graphique).

- **0.69.2** `noms.series_a_reunir` sans pathlib (`albums.dossier_de` deux fois, clé du nom en `lru_cache`) : 143 → 21 ms à chaque lancement (8 000 épisodes).
- **0.69.3** `versions.reunir_versions` : nom du fichier lu seulement pour une fiche à plusieurs fichiers, index partiel `medias_en_versions` : 120 → 28 ms.
- **0.69.4** `fichiersAVerifier` ne lit que constats, coupures et tailles partagées (index partiel `medias_par_taille`) : 177 → 41 ms, résultat identique.
- **0.69.6** index partiel `medias_sans_fiche` pour `titresSansFiche` : 96 → 0 ms. (0.69.5 a été pris par une autre discussion.)
- **0.69.7** lignée : candidats et rangs par clé d'artiste et de genre gardés tant que la liste des morceaux est la même (`_candidats_de_lignee`, `lignee.cles`) : 115 → 8 ms, refus 198 → 8 ms, 0 différence sur 300 origines.
- **0.69.8** versions et bonus par index partiels (`medias_en_versions`, `medias_bonus`) : marquer une série de 46 épisodes vue puis à voir 2 169 → 113 ms (défaut de la 0.66, trouvé en mesurant) ; page d'un film : versions 21 → 0,1 ms, bonus 19 → 0 ms.
- **Règle pour un index nouveau** : partiel quand la colonne vaut presque partout la même chose (`''`, 0) ; un index entier serait pris par la vue `presents` et la ralentirait (vu en 0.65.5). SQLite 3.50 prend un index partiel même quand la valeur arrive en paramètre ; une condition « en OR » doit être écrite à l'identique de celle de l'index.

Vérifié : chaque chiffre ci-dessus mesuré sur une copie de `essais/_banc/grande/donnees` (92 000 titres) avant et après, résultats comparés à l'ancienne version (fiches à vérifier, lignée, séries) ; `essais/tout.py` : 44 conformes sur 44 (dossier de travail, avec les changements non commités d'une autre discussion) ; HEAD extrait à part : essais touchés conformes ; banc complet après : 10 dépassements (17 avant), voir Limites.
NON vérifié : l'appli à l'écran après ces changements (seulement les slots) ; un vrai NAS ; Mac ; le premier lancement d'une grande base existante (les nouveaux index se créent alors : durée non mesurée).
Limites : « à froid » (stations, fond du Guide, lignée au premier appel après toute écriture) reste à 0,9 s : la liste des 80 000 morceaux est relue après n'importe quelle écriture ; recherche « a » 0,9 s ; album ouvert 0,11 s ; composition des chaînes 2,2 s mais hors du fil d'interface au-delà de 5 000 titres.
Erreur à ne pas refaire : deux commits ont d'abord embarqué des changements non commités d'une autre discussion dans `bibliotheque.py` et `versions.py` (même fichier, hunks différents). Refaits hunk par hunk (`git apply --cached` d'un patch filtré) ; le travail de l'autre discussion est resté intact et non commité. Avant tout `git add` d'un fichier partagé : `git diff <fichier>`.

Attendent Cédric : recherche à partir de deux lettres ou non ; relire les morceaux en fond au lancement (supprime le « à froid ») ; plan de découpage de `bibliotheque.py` (C6) ; I9, C5, I8 de l'audit développeur. Détail dans le compte rendu de la session.

## 0.70.0 (2026-12-18) : audit designer 0.65, C8, C13, C14 (maquettes validées par Cédric, `etudes/maquette_070_*.jpg`)

- **C14** : en Canapé, `Jetons.u` vaut un quarante-cinquième de la hauteur de la fenêtre, entre 16 et 36 px (24 px en 1080p, **20 px dans la fenêtre d'essai de 1440 × 900**).
  `Jetons.hauteurFenetre` est posée par `Principal.qml`. **Les coordonnées de clic relevées en Canapé avant cette version ne valent plus** : en reprendre sur une capture neuve.
- **C13** (« En écoute ») : bouton « Arrêter » (pictogramme `arret`), « Dans la lignée » écrit en toutes lettres.
- **C8** (Réglages) : « Bibliothèque » ne garde que l'emplacement et « Ce que Mire montre » ; sections nouvelles « Sauvegarde et postes » (`sauvegarde` : sauvegardes, plusieurs postes,
  playlists en fichiers) et « Vie privée » (`vie-privee` : fiches en ligne, relance, mention TMDB).
- Vérifié : 44 essais ; captures des trois sections, de « En écoute », de l'accueil en Canapé à 960 × 600, 1920 × 1080 et 2560 × 1440 ; touches rejouées : « Arrêter » ferme
  « En écoute » et rend le focus à la grille.
- NON vérifié : un téléviseur 4K (mise à l'échelle de Windows), toutes les pages en Canapé à 16 px et à 36 px (seul l'accueil a été regardé aux trois tailles).
- Restent : **C4** (titres d'une saga sur deux lignes, accord donné) et la fin de **C2** (« Tous les films » en lien), tous deux dans `PageRayon.qml`, tenue par la discussion I10 à I13.

## 0.73.1 (2026-12-18) : audit designer 0.65, C4 et fin de C2 (accord de Cédric) : les points de confort sont clos

- **C2** : une série, une saga ou un album ouverts portent le lien « ‹ Séries », « ‹ Films », « ‹ Musique » au-dessus du titre (`PageRayon.lienRayon`, `sousPage`) ; les boutons
  « Toutes les séries », « Tous les films », « Tous les albums » n'existent plus, « Ajouter un dossier » ne se montre plus dans ces pages. **Ce qu'on atteint en montant depuis le contenu
  est `pageRayon.hautDePage`** (le lien, sinon « Ajouter un dossier ») : s'en servir au lieu de `boutonDossier` dans les voisins aux flèches.
- **C4** : dans la page d'une saga, le titre d'une carte prend deux lignes au Bureau aussi (`Carte.titreSurDeux`, `grille.titresSurDeux`).
- **Corrigé en passant (présent avant, télécommande)** : Bas depuis un bouton de l'en-tête de la grille (« Lire la suite », « Tout marquer comme vu », « Lire l'album ») ne ramenait pas
  aux cartes ; la grille, portée de focus, rendait le focus au bouton. `entrerContenu` le lui fait lâcher.
- Vérifié : 45 essais ; captures Bureau et Canapé (saga, série, album, rayon Films) ; touches rejouées : lien atteint par Haut et activé par OK dans les trois pages, retour aux cartes par Bas.
- NON vérifié : souris réelle sur le lien, profil enfant, une catégorie personnelle avec saga.
- Bilan des points C de l'audit designer 0.65 : C1 à C17 tous faits (0.65.17, 0.68.0, 0.69.5, 0.70.0, 0.73.1). Le lecteur en pictogrammes date de la 0.47.0.

## 0.71.0 à 0.74.0 (2026-12-18) : audit designer 0.65, I10 à I13 (maquettes `etudes/maquette_069_*.png` validées par Cédric)

- **0.71.0, I10, tri et lettres** (`tri.py`, `RegletteLettres.qml`, `BarreFiltres.qml`) : « Trier : Titre, Ajout, Année, Durée » à côté de Filtres, retenu par rayon (réglage `tri@<rayon>`) ;
  articles et accents ignorés (« L'Atalante » sous A, « Écluse » sous E). Réglette # A à Z à droite de la grille, lettres absentes éteintes ; en Canapé, Droite depuis la dernière
  colonne y entre, Haut et Bas changent de lettre, OK ou Gauche y vont, Retour revient. Une carte de saga prend l'ajout et l'année les plus récents de ses films. Essai `test_tri.py`.
- **0.72.0, I11, recherche par rayon** (`recherche.py`, `ResultatsRecherche.qml`) : une rangée par rayon, la plus fournie d'abord, au format du rayon ; saga en tête puis ses films
  dans l'ordre de sortie ; série en une carte ; album en tête de la Musique ; 60 cartes au plus par rangée, total dit. En Canapé, Bas depuis le champ entre dans les résultats (le champ
  n'avait aucune sortie vers le bas). « e » sur 92 000 titres : 0,93 s (1,03 s avant). Essai `test_recherche.py`.
- **0.73.0, I12, playlists et files** (`ActionsLigne.qml`, `Poignee.qml`, pictogrammes `monter`, `descendre`, `retirer` dans `Picto.qml`) : au Bureau, un clic sur une ligne de playlist
  la lit ; monter, descendre, retirer en pictogrammes au survol ou au focus (Tab atteint maintenant chaque ligne) ; poignée de glissement, rien n'est écrit avant le lâcher. Les files du
  volet « À suivre » et de « En écoute » défilent (plus de « et N autres »). Outil d'essai : geste `survol:x,y` dans `MIRE_GESTES`.
- **0.74.0, I13, téléphone** (`telephone/page.html`, `partage.py`) : sans lecture, bandeau « Rien en lecture · Mire attend » et touches du film éteintes ; Volume −, Muet, Volume + ;
  Piste son et Sous-titres sur deux lignes ; touche « Fin des programmes après ce titre » (action `fin_programmes`, état `finProgrammes`) ; onglets à 12 px : Touches, Chaînes, Chercher,
  À suivre, Titres. Onglet Titres : la musique en albums (pochette, sinon mini-mire et initiale ; `albums_du_rayon`, `morceaux_de_l_album`, liste « album »), les films avec leurs sagas
  (`_titres_avec_sagas`, `films_de_la_saga`, liste « saga »). Essai `test_titres_telephone.py`.
- **Vérifié** : 46 essais conformes ; captures Bureau et Canapé : tri et réglette (saut par clic, parcours à la télécommande), recherche (rangées, focus aux flèches), playlist (clic sur ✕
  retire sans lire, glisser par la poignée vu à l'écran), volet « À suivre » de 25 titres (molette au Bureau, focus qui fait défiler en Canapé), « En écoute » (file qui suit le focus),
  touche de fin des programmes du téléphone (mire de fin après le morceau). Page du téléphone vue dans le navigateur à 390 × 844 contre `serveur.py` : bandeau d'attente, touches éteintes,
  albums, ouverture d'un album.
- **NON vérifié** : un vrai téléphone ; la page pendant une lecture (le serveur de l'appli de bureau écoute sur l'adresse du réseau local, que le navigateur intégré ne joint pas) ; les
  sagas sur le téléphone à l'écran (essai seulement) ; glisser à la souris réelle ; Narrateur ; catégories personnelles avec sagas sur le téléphone.
- **Écarts avec les maquettes** : en Canapé, « Trier » reste un choix à options (pas un bouton qui fait tourner les ordres) ; pas de réglette dans Musique ni dans une saga, ni sous 3 lettres ;
  pas de tri par durée pour les séries ; la recherche ouvre un film en lecture directe (comme avant) ; vignettes non rafraîchies en direct dans les rangées de résultats ; dans le volet
  « À suivre », pas de « Descendre » (la file n'a jamais eu ce geste) ; au téléphone, l'onglet Titres garde la liste des rayons puis des lignes (pas de puces Films / Séries / Musique / Perso
  ni de grille de pochettes).
- **Limites** : la bulle d'un pictogramme de la première ligne visible d'une liste qui défile peut être rognée ; le compte des albums d'une recherche peut dépasser le réel au-delà de 60.

## 0.74.1 à 0.74.9 (2026-12-18) : décisions de Cédric sur les restes des audits (rapidité, développeur)

Décisions de Cédric (2026-12-18) : taille du Canapé liée à la fenêtre gardée telle quelle ; signature Ed25519 de `version.json` toujours écartée (ne pas reproposer) ; publication et CI de publication non touchées.

- **0.74.1, recherche à partir de deux lettres** (`recherche.LETTRES_MIN`, `assez_long`) : en dessous, la grille dit « Tapez au moins deux lettres. » et le téléphone ne reçoit rien. « a » sur 92 000 titres : 291 ms → 0 ms. `test_profils` cherchait encore une seule lettre et a échoué de la 0.74.1 à la 0.74.9 (la suite n'avait pas été rejouée en entier) : corrigé (`be54675`), il cherche maintenant « be », « al », « e1 ».
- **0.74.2, morceaux relus en fond** juste après la première image (`precharger_morceaux_apres`, `musique.py` depuis la 0.74.7) : premier geste musical 279 à 520 ms → 0 ms ; plus grand trou du fil d'interface pendant la lecture 15 à 87 ms. Résultat jeté si la base a changé entre-temps (`total_changes`, époque). Essai `test_prechargement.py`.
- **0.74.3, clé TMDB (I9), partie Python seulement** : `fiches.py` distingue un refus de la clé (HTTP 401, `ErreurCleRefusee`, `MESSAGE_CLE_REFUSEE`) d'une panne du réseau ; clé de l'utilisateur dans `<données>/cle_tmdb_perso.txt` (`poserClePerso`, `oublierClePerso`, `aUneClePerso`, `cleRefusee`), lue avant la clé embarquée. La clé n'est jamais écrite au journal ni dans un message. **L'écran n'est pas codé** : maquette `etudes/maquette_vie_privee_074.png` (non suivie) envoyée à Cédric, en attente de son accord.
- **Blocage à distance (C5)** : gardé dans la version publique. Texte proposé pour « Vie privée », dans la même maquette ; **rien n'est écrit dans l'appli avant l'accord de Cédric**.
- **0.74.4, Linux (I8)** : `maj.versions_annoncees()` (Windows et Mac seulement, `SYSTEMES_PUBLIES`). Sous Linux, `version.json` n'est plus demandé ; `etat.json` (blocage) l'est toujours. Essai dans `test_maj.py`. Le Linux reste compilé en essai par la CI (non touchée).
- **0.74.5 à 0.74.9, découpage de `bibliotheque.py` (C6)**, exécuté par un sous-agent Sonnet, relu : `playlists.py`, `famille.py` (profils et catégories), `musique.py` (lignée, albums, stations, morceaux en mémoire et préchargement), `sauvegarde_base.py` (sauvegarde, restauration, playlists en fichiers ; sans Qt, la conversion `QUrl` reste dans les slots), `fiches_base.py`. `bibliotheque.py` : 2 340 → 1 706 lignes. Les 83 fonctions déplacées ont été comparées à l'original par l'arbre syntaxique : seuls écarts, les appels internes renommés et la conversion `QUrl`. `RAYON_MUSIQUE`, `SEPARATEUR_NOMS`, `GENRE_RADIO`, `FICHE_REFUSEE` vivent maintenant dans `constantes.py` (réexportés par `bibliotheque.py`). Reste dans la classe, non découpé : l'affichage (`montrerSerie` à `_rafraichir_media`).

Vérifié : `essais/tout.py`, 47 conformes sur 47 (après `be54675`) ; Mire lancée sur une base vide, vues Accueil, Playlists, Réglages, Musique, code 0 et aucune erreur QML.
NON vérifié : un vrai refus de TMDB (seulement un serveur local qui répond 401) ; Linux réel ; le préchargement sur une vraie discothèque.
Limites : la recherche d'une seule lettre ne donne plus rien, même sur une petite bibliothèque. Attendent Cédric : la maquette Vie privée (champ de clé et texte du blocage).

## 0.74.10 (2026-12-18) : Vie privée, clé TMDB de l'utilisateur et texte du blocage à distance (maquette `etudes/maquette_vie_privee_074.png` validée par Cédric)

- `PageReglages.qml`, section `vie-privee`. Trois états :
  - normal : la note du bas décrit le blocage à distance (deux fichiers publics lus au démarrage, interrupteur de l'éditeur, retenu même hors ligne) ;
  - clé de Mire refusée par TMDB : le message s'affiche en `Refus` (filet blanc, gras), puis « Votre clé TMDB » avec un champ masqué (`echoMode: Password`, sans bouton pour afficher) et « Utiliser cette clé » ;
  - clé de l'utilisateur en place : « Mire emploie la clé que vous avez saisie. » et « Revenir à la clé de Mire ».
- Une clé acceptée vide le champ. Un texte qui n'a pas la forme d'une clé est refusé sous le champ. « Pas de réseau » reste une phrase ordinaire.
- Télécommande : le texte d'aide sépare « Relancer la recherche » du champ, et la règle de voisinage menait au sommaire. Des `KeyNavigation` relient le bouton au champ (ou à « Revenir à la clé de Mire »), dans les deux sens.
- Levier d'essai `MIRE_CLE_REFUSEE=1` (`lancer.py`) : simule le refus de la clé sans rien demander à TMDB.
- Essai `essais/test_vie_privee.py` : vraie appli sans fenêtre, en Canapé. Une clé factice tapée au clavier est gardée, et n'apparaît ni dans la sortie ni dans `mire.log`. Un texte mal formé n'est pas gardé. « Revenir » efface la clé.
- Contraste mesuré : texte secondaire `#a2a29b` à 7,6:1 sur le fond et 7,2:1 sur la surface ; filet du champ `#6a6a6a` à 3,6:1.

Vérifié :
- `essais/tout.py` : 48 conformes sur 48 ;
- captures de la fenêtre de Mire : trois états en Bureau, état refusé en Canapé, clé factice tapée (points seulement) ;
- touches rejouées en Canapé : contenu, Relancer, champ, « Utiliser cette clé », retour au champ, retour à Relancer ; « Revenir » atteint et quitté par Haut.

NON vérifié :
- un vrai refus de TMDB dans l'appli (seulement par le levier, et par un serveur local qui répond 401 dans `test_fiches`) ;
- le collage par Ctrl+V au clavier, une vraie télécommande, le Narrateur.

Écarts avec la maquette :
- en Canapé, « Oui / Non » passe sous le libellé et le message de refus se coupe en deux lignes (règles de la page) ;
- le champ porte une indication « Collez votre clé ici » ;
- quand la clé de l'utilisateur est elle-même refusée, le champ ET « Revenir à la clé de Mire » sont présents (la maquette ne montrait pas ce cas) ;
- sans aucune clé (compilation sans secret), la section reste comme avant, sans champ.

Limites :
- sous Linux, la note parle encore du numéro de version, que Mire n'y lit plus (0.74.4) ;
- la note ne se tient pas en entier à l'écran en Canapé dans une fenêtre de 900 px : elle se lit en défilant.

## 2026-12-18 : compilation de la 0.74.10 en échec, essai « Vie privée » corrigé (pas de changement de version)

- Constat : `build-windows` et `build-linux` échouaient à l'étape « Essais » sur `test_vie_privee` (compilation 50271473819). Sur le serveur, la clé de l'éditeur n'est posée qu'APRÈS les essais ; sans elle la section n'a pas de champ, donc rien n'est saisi. En local l'essai passait grâce au fichier de clé du poste.
- Correction : l'essai apporte sa propre clé factice par `MIRE_CLE_TMDB`. Il ne dépend plus du poste et n'emploie jamais la vraie clé.
- Vérifié : échec reproduit sur une copie propre (`git archive HEAD appli essais`, sans fichier de clé), puis suite entière sur cette copie : 43 conformes sur 43, 5 passés (pas d'échantillons). NON vérifié : la compilation elle-même, à relancer par Cédric.
- **Règle** : avant de pousser, rejouer `essais/tout.py` sur une copie propre du dépôt quand un essai touche à la clé TMDB ou à un fichier ignoré par git ; le dossier de travail en contient que le serveur n'a pas.

## 0.74.11 (2026-12-18) : deux limites de « Vie privée » levées, choix des systèmes à compiler

- **Note sous Linux** : `veille.annonceLesVersions` (`maj.Veille`, lit `versions_annoncees`) ; `PageReglages.fichiersLusAuDemarrage` dit « un petit fichier » (l'interrupteur seul) là où Mire ne lit plus `version.json`.
- **Télécommande et texte sans focus** : `Principal.toucheSpatiale` fait d'abord défiler la zone qui porte le focus (`zoneDefilante`, `defilerSansCible`, demi-écran par appui) quand Haut ou Bas n'a plus de cible dans cette zone ; au bout, la touche reprend son effet (rail, sommaire, « En écoute »). Vaut pour toute page vue par `toucheSpatiale`, pas seulement les réglages.
- **Compilation** : cases `windows`, `macos`, `linux` dans « Run workflow » (`build.yml`), cochées par défaut. Elles ne valent que pour une compilation d'essai : une publication (`version` = OUI) compile toujours les trois, sinon le job `release` serait sauté et le brouillon resterait ouvert. `MISE_A_JOUR.md` à jour.
- Vérifié : `essais/tout.py` 48 conformes sur 48 ; fenêtre de Mire capturée en Canapé 1440 × 900, clé refusée : depuis le champ, un appui sur Bas amène toute la note et la mention TMDB à l'écran ; YAML du workflow relu par `yaml.safe_load` (8 champs, trois conditions).
- NON vérifié : la note sur un vrai poste Linux (seule la branche Windows a été vue) ; le workflow lui-même avec une case décochée (à lancer par Cédric) ; vraie télécommande.
- Limite : une fois la zone au bout, Bas saute encore de biais dans le sommaire des réglages (comportement d'avant).

## 0.75.0 (2026-12-18) : logo d'Icare & Dédale dans « À propos » et dans l'installeur (maquettes validées par Cédric)

- `appli/mire/icone/icare_dedale.png` : le logo de l'éditeur sans son fond bleu marine, fabriqué par `essais/fabriquer_logo_editeur.py`
  depuis `Downloads\IcareEtDedale\integration\ludus-latinus\logo_icare_dedale_sombre.png` (hors dépôt ; le PNG produit est versionné).
- Réglages, « À propos » : logo à gauche (7 u au Bureau, 5,5 u en Canapé), à droite la version, la phrase de présentation et « Édité par Icare & Dédale ».
  Le logo est ignoré par les lecteurs d'écran (le texte voisin le dit).
- Installeur Windows (`outils/visuels_installeur.py`) : les barres s'arrêtent au-dessus d'une bande noire (24 % du bas) qui porte le logo.
  Le script refuse de dessiner si le logo manque.
- Vérifié : captures « À propos » en Bureau et en Canapé (1440 × 900), image de l'assistant regénérée et regardée.
- NON vérifié : l'installeur réel (à la prochaine compilation) ; un écran à forte densité ; le Narrateur.
- Limite : le détourage laisse un léger halo sombre sur les bords si la source change de fond ; mieux vaudrait un logo à fond transparent fourni par Cédric.

## 0.75.1 (2026-12-18) : logo d'Icare & Dédale à fond transparent (planche validée par Cédric)

- `appli/mire/icone/icare_dedale.png` (1174 × 1198) et `icare_dedale.svg` refaits depuis le SVG du studio
  (`Downloads\IcareEtDedale\logo\logo-vertical-sombre.svg`, lu seulement) par `essais/fabriquer_logo_editeur.py`, réécrit :
  fond retiré, et le contour couleur du fond qui séparait les plumes devient une découpe (masques SVG : chaque plume est masquée
  par le contour des plumes posées après elle, le labyrinthe par toutes). Rendu PNG par Edge sans fenêtre (Windows seulement :
  le module SVG de Qt ne gère pas les masques). `--clair` fait la variante encre foncée, pour une planche seulement.
- Même nom de fichier : « À propos » et `outils/visuels_installeur.py` n'ont pas changé. L'image de l'assistant de l'installeur
  est un BMP, sans transparence : le logo y est posé sur le noir de Mire à la compilation (fond plein, voulu par le format).
- Vérifié : planche avant / après sur fond noir et sur fond clair (plus de halo sombre) ; captures de « À propos » en Bureau et en
  Canapé (1440 × 900) ; `assistant.bmp` regénéré et regardé.
- NON vérifié : l'installeur réel (prochaine compilation) ; un écran à forte densité ; le SVG produit n'est employé nulle part
  (gardé comme source vectorielle).
- Limites : refaire le logo demande Edge et le dossier du studio ; si le studio change la structure de son SVG (`#labyrinthe`, `#aile`),
  l'outil s'arrête avec un message.

## 0.75.4, 0.75.6, 0.75.7 (2026-12-19) : audit expert 0.75.1, livraisons 2 et 3 (I3, I2, C5)

- **0.75.4, I3, rapidité** (grande base du banc, 92 000 titres, poste au repos, avant puis après) : rayon Musique 119 → 38 ms au banc (7 ms une fois
  les albums gardés), album ouvert 42 → 0,2 ms, accueil 44 → 18 ms, station après une fiche de film 361 → 0 ms ; au téléphone, Musique 358 → 3 ms et un album 41 → 0,4 ms.
  - Index `medias_en_cours` (partiel) et `medias_album_norm` (expression `replace(chemin, '/', '\')`). Ils ne servent que si la requête porte leur condition
    écrite à l'identique. Pas de numéro de révision : un index de plus ne gêne pas une Mire plus ancienne (règle de la 0.65.5).
  - `musique.suivre_les_ecritures` remplace `total_changes` : trois déclencheurs SQLite TEMPORAIRES (rien dans le fichier de la base) avancent `_version_audio` à toute
    écriture sur une ligne « audio ». **Rien à faire à la main quand un nouveau code écrit dans `medias`.**
  - `musique.albums_en_memoire` : cartes d'albums gardées tant que la liste des morceaux est la même, lues par le rayon et par le téléphone (`Partage`, quatrième paramètre).
- **0.75.6, I2, synchronisation** : playlists et étiquettes datées dans le futur ou mal formées ignorées une à une ; une rubrique d'un autre type que prévu ne fait plus
  perdre les autres ; une playlist déjà verrouillée ici par une date folle se laisse reprendre ou supprimer (`_date_locale`).
- **0.75.7, C5** : `fichiers.remplacer_texte` (fichier voisin puis remplacement) pour l'état du blocage et les réglages restaurés ; réglages abîmés d'une sauvegarde refusés, ceux du
  poste gardés, le message le dit ; un `reglages.json` mal encodé n'empêche plus Mire de s'ouvrir ; export `.m3u8` « Rock_Pop (2) » ; une même recherche réseau à la fois.
- **0.75.10, C4 (seconde partie)** : `maj.py` et `synchro.py` écrivent leurs échecs au journal (`logging`), plus par `print` sur la sortie d'erreur.
- **Pièges** : un déclencheur fait tenir à SQLite un journal temporaire par ordre d'écriture, sur disque par défaut (10 000 morceaux ajoutés : 50 → 480 ms), d'où
  `PRAGMA temp_store = MEMORY`. `medias_album_norm` attirait la lecture complète des morceaux : `+genre = 'audio'` l'en écarte.
- **Vérifié** : réponses de 28 gestes identiques à celles de la 0.75.1 ; plans des 352 requêtes relevées, avec et sans les index : seules les trois visées changent (plus une requête du script de mesure), ni
  la vue `presents` ni la frise ; I2 reproduit avant correction (11 contrôles sur 13 en échec), C5 aussi (13 sur 20) ; `test_musique_en_memoire`, `test_synchro_invalide`,
  `test_ecritures_sures` ; suite entière avant chaque commit, sur une copie propre (53 sur 53 en 0.75.7). Banc : 1 dépassement avant, 1 après (composition des chaînes, 0,9 s,
  hors du fil d'interface) ; les 11 de l'audit venaient d'un poste chargé.
- **NON vérifié** : l'appli à l'écran ; un vrai téléphone, un vrai NAS, deux vrais postes ; Mac et Linux ; une base réelle à la mise à jour (index créés en 0,1 s et 10 Mo de plus sur la grande base du banc).
- **Limites** : toute écriture sur un morceau (sonde, parcours) fait encore relire la liste au geste suivant (0,37 s à 80 000 morceaux), au téléphone aussi. Ajouter 10 000 morceaux
  prend 148 ms au lieu de 72. Pas d'index en mémoire par dossier, demandé par l'audit : celui de SQLite répond en 0,2 ms même liste périmée. `exporter_playlists` n'efface pas les fichiers d'un export précédent.

## 0.75.2, 0.75.3, 0.75.8, 0.75.9 (2026-12-19) : audit expert, livraisons 5 et 6 (C3, C2, I4, I10, I7)

- **0.75.2, serveur du téléphone (C3)** : toute réponse porte une règle de contenu (CSP) et `X-Frame-Options: DENY`. Le script de la page est autorisé
  par son empreinte, calculée à chaque envoi (`regle_de_contenu`), pas par « unsafe-inline » : **la page ne doit garder qu'une balise `<script>` sans
  attribut, et aucun `onclick=` dans le HTML**, sinon le navigateur les refuse. `hote_permis` lit les adresses IPv6 entre crochets. 96 connexions à la
  fois au plus (`CONNEXIONS_MAX`), 503 au-delà. Taille lue sur le fichier ouvert (`os.fstat`).
- **0.75.3, page du téléphone (C2, I4)** : la bibliothèque se dessine par tranches de 100 lignes en défilant, le filtre porte sur toute la liste reçue et
  attend 150 ms ; « Chargement… » au-dessus des onglets quand le poste met plus de 250 ms. Une touche éteinte n'envoie plus rien, ne vibre plus, ne
  s'enfonce plus (reproduit avant : trois commandes envoyées par trois touches éteintes). Corrigé en passant : une erreur de script à chaque doigt levé.
- **0.75.8, `BarreFiltres.qml` (I10)** : passe à la ligne. « Retirer la catégorie » reste en place entre les deux appuis ; quand la demande entière ne
  tient pas, le bouton dit « Confirmer » et la suite s'écrit dessous.
- **0.75.9, `ClicOuDouble.qml` (I7)** : le clic sur l'image attend 250 ms ; un double-clic ne touche plus à la lecture, même lent (la pause est défaite).
- **Outil `essais/navigateur.py`** : pilote Edge ou Chrome sans fenêtre (appuis du doigt, script, photo, plaintes du navigateur), bibliothèque standard
  seulement. Employé par `test_page_telephone.py`. `test_composants_qml.py` essaie des composants QML pris seuls.
- **Vérifié** : 53 essais conformes sur 53 (copie de HEAD avec ces seuls changements, quatre essais à la fois) ; page servie par le vrai serveur dans Edge en
  390 × 844 (liaison par l'adresse du QR code sans rien taper, polices, vignettes, 3 000 films, titre piégé sans effet) ; captures Bureau et
  Canapé de la barre des filtres et d'un clic sur un film ; cinq états de la barre de 520 à 1 100 px, dans les deux modes.
- **NON vérifié** : un vrai téléphone, Safari, la lecture d'un film dans la page depuis la CSP (même origine, donc permise) ; le double-clic à la souris
  réelle dans Mire ; `test_page_telephone.py` sur les machines de la CI (il se passe de lui-même si le navigateur ne démarre pas).
- **Limites** : un seul appareil peut tenir les 96 places (pas de plafond par adresse) ; une liste qui demande plus de 3 s au poste arrive vide, comme
  avant ; un clic met en pause un quart de seconde plus tard.
- **Constaté, non corrigé** : en Canapé, les flèches n'atteignent pas la barre des filtres et du tri (Bas depuis « Ajouter un dossier » va à la grille).
- **Attend Cédric (C6)** : croix pour vider la recherche et repère de défilement des Réglages, maquettes `etudes/maquette_075_*.jpg` (non suivies).

## Audit expert 0.75.1, livraisons 1 et 4 (2026-12-19) : 0.75.5, 0.75.11, 0.75.12

- **I1, fil d'interface (0.75.5)** : `lecteur.py` n'attend plus mpv. Volume et coupure gardés en Python (`_volume`, `_muet`), suivis par l'observation de
  mpv sauf tant qu'une pose attend sa réponse (`_poses_de_son`), sinon le volume reculerait entre deux crans. **Toute commande passe par `_commander` ou
  `_poser`** (asynchrones, dans l'ordre) ; une commande bloquante passerait devant. Une lecture se fait par les états observés, ou dans le fil de mpv
  (`_lire_depuis_mpv`, sous verrou à cause de l'arrêt). Mesure (`essais/banc_appels_mpv.py`, vidéo 4K, télécommande allumée, 30 s) : 817 appels
  bloquants, 352 à 649 ms, pire 323 ms, puis 12 appels, tous à la construction, 0,2 ms.
- **C4 (0.75.5 ; `maj.py` et `synchro.py` en 0.75.10)** : refus de mpv au journal. Ombrages : les 8 derniers gardés. **Ne pas réemployer un nom de fichier
  d'ombrage** (les deux fichiers tournants proposés par l'audit) : mpv garde le texte lu à un chemin et ne le relit jamais (essayé : l'ancienne couleur reste).
- **I6, TMDB (0.75.11)** : une recherche et un appel par film (`append_to_response=credits`), au lieu de deux après la recherche ; un film ancien sans
  réalisateur ni saga : un appel pour les deux. Jaquette : 10 Mo au plus, taille contrôlée, rangée d'un bloc. Une coupure pendant une jaquette n'arrête plus le fil
  des fiches. File et compte changent ensemble : une relance tombée pendant une panne n'est plus perdue.
- **I5 et C1 (0.75.12)** : accueil sans chaîne, antenne lue 1 fois au lieu de 2 par seconde. Réglages : fichiers à vérifier, sauvegardes et état des sources
  relevés à l'ouverture. Gardé exprès : une source nouvelle est interrogée même Réglages fermés, pour retenir l'adresse qui réveille son poste.
- **Vérifié** : chaque défaut reproduit sur l'ancien code (les nouveaux essais `test_fil_interface`, `test_fiches_appels`, `test_repos` y échouent) ; tous
  les essais sur une copie propre, 56 conformes sur 56 (trois à la fois) ; à l'écran, lecture 4K avec regard Cinéma et volet ouvert, page Réglages, sortie avec le code 0.
- **NON vérifié** : un vrai appel à TMDB (réponses simulées ; si TMDB ne joint pas l'équipe, Mire la redemande à part) ; blocage mutuel franc, jamais
  provoqué, seulement des attentes ; radio, Guide et sous-titres doubles à l'écran ; vrai téléphone ; libmpv LGPL ; Mac et Linux.
- **Limites** : `sortiesSon` (liste des sorties audio, 70 à 110 ms) attend encore mpv, à l'ouverture de « Image et son » et au lancement si une sortie autre que
  celle du système est choisie ; les petits mpv sans image du souffle et de la note d'essai restent bloquants (aucun rendu à attendre).

## 0.75.13 0.75.14 (2026-12-19) : audit expert, C6 sans refonte (choix de Cédric : A, fondu et croix)

- **Réglages** : fondu et chevron en haut ou en bas d'une section qui continue. `FondusVerticaux.qml`, sorti de la colonne de gauche, sert aux deux ;
  à poser à côté de la zone qui défile, pas dedans. Écartée par Cédric : la barre de défilement à droite (ne pas reproposer).
- **Recherche** : `CroixEffacer.qml`, dans le champ dès qu'un texte est tapé ; elle le vide, y laisse le curseur et rend la page Recherche vide.
- **Vérifié** : 56 essais conformes sur 56 (dont les deux composants dans `test_composants_qml.py`) ; captures Bureau et Canapé des Réglages et de la
  recherche, clic sur la croix, défilement des Réglages à la télécommande simulée, colonne de gauche débordante (onze entrées et plus).
- **NON vérifié** : vraie télécommande, Narrateur. **Limites** : la croix est pour la souris (ni Tab ni flèches n'y mènent) ; le sommaire des Réglages,
  quand il déborde en Canapé, n'a pas de fondu.
- **Reste de C6, à maquetter avant code** : cartes sans affiche (titre écrit deux fois). Le champ de recherche réduit en Canapé est écarté.

## Le Guide lisible en salon (2026-12-19) : audit expert, I9 et P1, maquette envoyée, RIEN DE CODÉ dans l'appli

- Maquette `etudes/maquette_076_guide.jpg` (non suivie), faite avec le vrai QML dans une copie hors dépôt : noms de chaînes entiers, titres de blocs sur deux lignes, vignette
  couchée du programme présenté, compteur « ‹ 05 / 17 › », plus de « OK » en double, trait de l'heure derrière les blocs, graduation cachée sous l'heure.
- **L'audit se trompe sur un point** : la chaîne Souvenirs tire ses clips au sort un à un, donc un bloc « Été 2024 · 12 clips » serait faux sans changer l'ordre de passage.
  Deux variantes : 1 (recommandée) des séances par saison, la chaîne change d'ordre (`chaines.py`, module neuf `seances_perso.py`) ; 2 regroupement à l'affichage seul, « 11 vidéos courtes ».
- **Vérifié** : peigne reproduit en Bureau et en Canapé ; prototype capturé dans les deux modes ; essais joués sur la copie du prototype (variante 1), un seul échec :
  `test_guide`, « mêmes horaires que la page Chaînes, rangée par rangée », à réécrire puisque les blocs sont réunis (3 fichiers d'essai passés, faute d'échantillons dans la copie).
- **NON vérifié** : télécommande, vraies vidéos perso, vraies affiches. **Limites** : la page Chaînes garde le peigne (hors de cette livraison) ; une vidéo courte isolée reste un bloc sans titre.
- **Attend Cédric** : variante 1 ou 2, et l'accord sur le reste de la planche.

## 0.75.15 (2026-12-19) : la barre des filtres et du tri à la télécommande ; « Vie privée », maquette en attente (audit expert, I8)

- **Parcours** en Canapé, dans l'ordre de l'écran : contenu, barre « Filtres / Trier », boutons du haut, et retour par le même chemin. Haut depuis la première rangée de cartes (ou les stations
  de Musique, ou la mire d'un rayon vide) entre dans la barre par sa ligne la plus proche ; Gauche au bord va à la colonne, Retour aussi. Avant, la barre était enjambée dans les deux sens.
- **Code** : `PageRayon.monterDuContenu`, `monterAuxBoutons`, `descendreAuContenu`, `descendreDesFiltres`. **Tout nouveau contenu de rayon monte par `monterDuContenu`, jamais droit à `hautDePage`.**
  `toucheSpatiale` prend une cinquième sortie (bas), `premierFocus(racine, parLeBas)` entre par le bas.
- **Focus perdu, corrigé** quand le bouton tenu disparaît : « Tout montrer », « Annuler » d'un renommage, catégorie renommée ou retirée.
- **Vérifié** : `test_filtres_telecommande.py` (nouveau : Films, Musique, catégorie vide) conforme, et 29 échecs sur l'ancien code ; 57 essais conformes sur 57 (copie propre, quatre à la fois) ;
  profil enfant devant un filtre qui ne laisse rien, rejoué à part ; captures Bureau et Canapé, filtres dépliés.
- **NON vérifié** : vraie télécommande ; renommage d'une catégorie au clavier en Canapé ; Retour pendant ce renommage.
- **Limites** : une touche de plus des cartes à « Ajouter un dossier » ; filtres dépliés, une touche par ligne de genres (six depuis les cartes à 1440 × 900).
- **Attend Cédric** : maquette « Vie privée », `etudes/maquette_075_vie_privee.jpg` (non suivie), rien n'est codé : clé TMDB cachée sur « Non », pavé en cinq points, signature retirée.

## 0.75.16 (2026-12-19) : cartes sans affiche (audit expert, P2 et fin de C6 ; piste B choisie par Cédric sur `etudes/maquette_075_cartes_b.png`)

- `SansAffiche.qml` : pour une vidéo, une série ou une saga sans image, le titre s'écrit en grand dans la case, sous un filet à l'encre du rayon, avec l'année ou « S2 É4 » au-dessus. La
  légende ne le répète plus : il n'y reste que la durée, le temps restant, les versions ou le titre de l'épisode. Les morceaux gardent leur mini-mire. Écartées : initiales et grand millésime (A), mire du rayon (C).
- `Carte.sansImage` : pas d'image, ou image disparue du disque. Pendant qu'une affiche se charge, la case reste unie (avant, le titre y clignotait).
- **Écarts avec la maquette** : corps minimal un peu plus petit (0,8 u) et cinq lignes au lieu de trois en 16/9, pour qu'un titre de 67 lettres tienne entier.
- Outil : `essais/fabriquer_bibliotheque_sans_affiches.py <dossier>` (aucun appel à TMDB).
- **Vérifié** : `essais/test_carte_sans_affiche.py` (27 contrôles) ; 58 essais conformes sur 58 (copie propre de HEAD avec ces seuls fichiers, quatre à la fois) ; captures Bureau (Films, accueil, recherche) et Canapé (accueil).
- **NON vérifié** : une vraie bibliothèque sans fiches ; un vrai téléviseur ; le Narrateur (le nom annoncé par la carte n'a pas changé).
- **Limites** : à côté d'une vraie affiche, la légende n'a qu'une ligne et le titre n'est pas au même endroit ; un mot très long s'écrit plus petit. Les tuiles « En ce moment » sans image restent unies.
- **Constaté, antérieur, non corrigé** : en Canapé, la première carte de « Reprendre » est 12 px plus bas que les suivantes (`y: 0.6 * Jetons.u` du délégué de `PageAccueil.qml`).
- **Attend Cédric (P3)** : fil tactile et niveau du volume sur le téléphone, maquette `etudes/maquette_075_telephone.png` (non suivie), rien de codé.

## 0.76.0 (2026-12-19) : le Guide lisible en salon (audit expert, I9 et P1 ; maquette `etudes/maquette_076_guide.jpg`, séances par saison choisies par Cédric)

- **Chaîne Souvenirs en séances** (`seances_perso.py`, calcul seul) : les clips d'une même saison se suivent dans l'ordre du tournage, par séances de 15 à 45 min, tirées au sort chaque jour
  (« Été 2024 », « Hiver 2024-25 ») ; saisons maigres réunies en « Année 2019 », puis « Souvenirs mêlés » avec les clips sans date. Les autres chaînes gardent leur ordre.
- **Grille du Guide** (`guide.regrouper`) : une séance = un bloc (« Été 2024 · 12 clips ») ; ailleurs, les suites de titres de moins de 6 min se réunissent par demi-heure (« 11 vidéos courtes »).
  `leGuide` lit la grille une heure plus tôt que la fenêtre pour garder la vraie heure de début d'une séance. Le bloc « À l'antenne » dit la séance et « Clip 5 sur 12 ».
- **Écran** (`LeGuide.qml`) : noms de chaînes entiers (deux lignes au besoin), titres de blocs sur deux lignes, vignette couchée (mini-mire sans image), compteur « ‹ 05 / 17 › »,
  plus de « OK » en double, trait de l'heure derrière les blocs, graduation cachée sous le cartouche de l'heure.
- **Vérifié** : 59 essais conformes sur 59 (copie propre de HEAD plus ces fichiers, échantillons compris), dont `test_seances_perso.py` (nouveau) et `test_guide.py` (horaires toujours ceux de la page
  Chaînes) ; captures Bureau et Canapé jusqu'à la dernière rangée ; télécommande rejouée hors écran : droite, gauche, OK ouvre la chaîne, Retour revient à la tuile du Guide.
- **NON vérifié** : vraie télécommande, vraies vidéos perso et affiches, Narrateur, image de remplacement (mini-mire) à l'écran, mouvement réduit.
- **Limites** : la page Chaînes garde le peigne de Souvenirs (hors livraison) ; une vidéo courte isolée reste un bloc sans titre ; en Canapé, « Hiver 2024-25 » ou « Souvenirs mêlés »
  peuvent perdre leur nombre de clips dans un bloc étroit ; les titres d'épisodes y sont encore coupés. Deux postes sur deux versions de Mire n'ont pas la même chaîne 5.

## 0.76.1 (2026-12-19) : « Vie privée » aérée, la clé TMDB s'efface sur « Non » (audit expert, I8, maquette validée par Cédric)

- **Section** (`PageReglages.qml`) : recherche sur « Non », plus de champ ; une clé déjà gardée tient en une ligne, avec « Revenir à la clé de Mire ». Sur « Oui » et clé refusée, « Utiliser
  cette clé » n'est plein qu'une fois une clé tapée. Le pavé est devenu cinq points titrés (`pointsViePrivee`), sens du texte sur le blocage gardé. Signature en double retirée.
- **Télécommande** : sur « Non », Bas depuis Oui / Non mène à « Revenir à la clé de Mire », Haut en revient ; ce bouton rend le focus en s'effaçant (il le perdait).
- **Vérifié** : `test_vie_privee.py` complété (recherche sur « Non », avec et sans clé gardée) ; 59 essais conformes sur 59 sur copie propre ; captures Bureau et Canapé, clé tapée, passage de
  « Oui » à « Non » en direct ; touches rejouées dans les deux sens.
- **NON vérifié** : vraie télécommande, Narrateur, texte propre à Linux. **Écarts avec la maquette** : aucun à l'écran.
- **Limite** : en Canapé à 1440 × 900, les cinq points se lisent en faisant défiler (Bas).

## 0.77.0 (2026-12-19) : téléphone, fil d'avancement tactile et niveau du son (audit expert, P3 ; maquette `etudes/maquette_075_telephone.png` validée par Cédric) : livraison 10 close

- Le fil du bandeau se touche ou se glisse : l'instant visé se lit au-dessus du doigt, le film saute quand il se lève. Commande `aller_a` (secondes) : forme contrôlée par `telecommande.INSTANT` (400 sinon),
  fin du titre bornée par `lecteur.allerA`. Mêmes contrôles que − 10 s et + 30 s (jeton) ; pas de `bibliotheque.permis` : elle n'ouvre aucun titre, et `permis` refuserait un bonus ou une seconde version en cours.
- Rien ne saute si le système reprend le geste, si le titre change sous le doigt, ou pour une radio (sans durée). Après un saut, l'anneau attend le film deux secondes au lieu de revenir en arrière.
- Volume −, Volume + et Muet montrent 1,5 s le niveau publié par le poste (« 70 % », « Son coupé »).
- `essais/navigateur.py` : geste `glisser`. Le script de la page garde sa seule balise : la règle de contenu (CSP) n'a pas changé.
- **Vérifié** : 59 essais conformes sur 59 (copie propre, cinq à la fois), dont la page glissée au doigt dans Edge sans fenêtre ; vraie appli sur une vidéo de dix minutes, commande simulée :
  `aller_a=420` mène à 7:00 à l'image clé près, un instant au-delà de la fin mène au bout du titre.
- **NON vérifié** : un vrai téléphone (Safari compris), un film du NAS, le fil sous un lecteur d'écran.
- **Écarts avec la maquette** : aucun. Ajout : au clavier, gauche et droite sur le fil valent − 10 s et + 30 s.
- **Limites** : le saut se pose sur l'image clé voisine, comme sur le poste ; glisser jusqu'au bout termine le titre et le marque vu.

## 0.77.1 et 0.78.0 (2026-12-19) : son du deuxième titre, séances de souvenirs sur la page Chaînes (maquette `etudes/maquette_077_page_chaines.jpg` validée)

- **0.77.1, défaut de la 0.75.5** : mpv n'annonce pas le retour d'un format de son inchangé d'un fichier au suivant. Mire croyait muet le deuxième titre : alerte « Le son de ce fichier n'a pas
  pu être décodé » à tort et, sur un fichier à plusieurs pistes, **piste son changée toute seule**. Les formats sont relus dans le fil de mpv juste avant la vérification
  (`_demander_params`, `_relire_params`). **Ne pas conclure d'une propriété mpv observée qu'elle est vide : la relire.** Essai `test_son_reconnu.py`, en échec sans le correctif.
- **0.78.0** : une séance de souvenirs est une seule émission à plusieurs fichiers (`chaines._seance`), comme un album de la chaîne Musique. Page Chaînes, Guide, accueil, téléphone, bandeau du lecteur et
  « Depuis le début » suivent sans cas particulier ; les champs `seance` de la 0.76.0 ont disparu. `_decrire` donne `clips`. Une séance d'une seule vidéo garde le titre de la vidéo.
- **Page Chaînes** : dans un bloc étroit, le nom d'une séance passe à la ligne à la place de l'heure ; sinon « 22:41 · 9 clips ».
- **Vérifié** : 60 essais conformes sur 60 (copie propre de HEAD plus ces fichiers, échantillons compris) ; captures Canapé et Bureau ; séance réelle de huit clips fabriqués, lancée à la télécommande
  simulée depuis son début : clips dans l'ordre jusqu'au dernier, sans alerte, puis retour sur la chaîne.
- **NON vérifié** : vraies vidéos perso, vraie télécommande, accueil et téléphone à l'écran, changement de piste constaté sur un vrai épisode à deux pistes (déduit du code).
- **Limites** : Formats courts, Jamais vus et « Ce jour-là » gardent de fines barres pour les vidéos courtes sur la page Chaînes. Pendant une séance, le bandeau dit la séance, pas le clip.

## 0.78.1 à 0.78.3 (2026-12-19) : ménage du QML (audit expert, livraison 9, C7)

- **0.78.1, `qmllint`** : identifiants qui masquaient une propriété ou un alias 14 → 0 avertissements, `parent.columnSpacing` 1 → 0 ; 1 712 avertissements en tout au lieu de 1 725, dont 1 644
  « unqualified » (accès par le contexte, voulu dans Mire). Dans `PageRayon.qml` les identifiants sont `grilleTitres`, `boutonAjouter`, `boutonNonReconnus`, `filtresDuRayon`, `stationsEtAlbum` ;
  **les alias publics n'ont pas changé** (`pageRayon.grille`, `boutonDossier`...).
- **0.78.2, `Ouverture.qml`** : les quatre neutres égaux à ceux de `Jetons` y sont lus. Les sept encres restent celles de l'icône : elles diffèrent à peine de `Jetons.rayons`, mais
  l'ouverture dessine l'icône. Les aligner changerait l'affichage : non fait, à décider par Cédric.
- **0.78.3, `chaines.composer`** : dossier lu par découpe (`albums.dossier_de`) et morceaux triés album par album : 1,2 s → 0,6 s sur 92 000 titres, dont 80 000 morceaux ; la lecture de la base (1 s) n'a pas bougé.
- **Essais** : `test_maj` 33 → 6 s (attente de 30 s d'un serveur muet ramenée à 2 s, l'abandon est toujours contrôlé) ; `test_vie_privee` 27 → 17 s (deux lancements en parallèle au lieu de l'un après l'autre).
  `rejouer_touches.py` attend d'avoir lu le focus avant la touche suivante : sur un poste chargé, `test_filtres_telecommande` avait échoué une fois pour cela.
- **Vérifié** : 60 essais conformes sur 60, dans le dossier et sur copie propre ; grilles de trois jours et playlists identiques à l'ancienne version, avec et sans sources, albums homonymes compris ;
  sept écrans comparés avant et après : écart d'un niveau sur 255 au plus, le même qu'entre deux captures de l'ancienne version ; ouverture en logo fixe identique au pixel.
- **NON vérifié** : ouverture animée image par image ; Mac et Linux (deux albums de même nom peuvent s'y ranger autrement qu'avant).
- **Attend Cédric** : plan d'extraction de la navigation de `Principal.qml`, rien n'est déplacé.

## 0.78.4 (2026-12-20) : le déplacement du focus sort de `Principal.qml` (plan accepté par Cédric ; livraison 9 close)

- `qml/Navigation.qml` (124 lignes) : `toucheSpatiale`, `toucheVoisins`, `premierFocus`, `prendreFocus`, `montrerEntier`, `atteignables`, `centre`, `zoneDefilante`, `defilerSansCible`, `boutonsDe`
  et leurs deux réglages, à corps inchangé. `Principal.qml` : 1 694 → 1 591 lignes. Six relais d'une ligne y restent : **les pages appellent toujours `hote.toucheSpatiale` et les autres**, aucune n'a changé.
- Restent dans `Principal.qml`, parce qu'ils connaissent chaque page : colonne, entrée dans le contenu, Retour, barre du lecteur, « En écoute ».
- **Outil `essais/comparer_parcours.py <racine de l'ancienne version>`** : mêmes flèches dans deux versions de Mire, sur 21 pages en Canapé, au clavier et par les commandes du téléphone ; dit où
  le focus, sa place à l'écran ou l'état diffèrent. À rejouer pour tout remaniement de la navigation. `rejouer_touches.py` écrit aussi la place du focus et attend la fin du défilement.
- **Vérifié** : 29 parcours identiques sur 29 entre la 0.78.3 et la 0.78.4 (36 touches chacun) ; l'outil signale bien une règle de voisinage faussée exprès ; 60 essais conformes sur 60 sur copie propre.
- **NON vérifié** : vraie télécommande, vrai téléphone (commandes injectées dans l'appli, sans le réseau), Mac et Linux ; l'ouverture d'un élément par OK n'est pas tirée au sort dans ces parcours.
- **Limites** : la comparaison dure un peu plus de deux minutes ; une page ajoutée à Mire s'ajoute à la main dans `PAGES`.

## 0.78.5 et 0.78.6 (2026-12-20) : deux petits défauts connus, corrigés à la demande de Cédric

- **0.78.5, accueil en Canapé** : la première carte de chaque rangée (pas seulement « Reprendre ») était 12 px plus bas que les autres. Une `ListView` horizontale ramène ses éléments à y = 0 ; seule la
  première reprenait le `y` du délégué quand la taille change au passage en Canapé. **Pas de `y` dans un délégué de `ListView` horizontale** : un décalage passe par `topMargin`. Le Bureau n'a pas bougé.
- **0.78.6, fil du téléphone** : `aller_a` passe par `lecteur.allerDuTelephone`, qui s'arrête `MARGE_FIN_TELEPHONE_S` (10 s) avant la fin, ou à la moitié d'un titre de moins de 20 s. Borner ne suffisait
  pas : Mire marque vu dès 95 %. Après un saut au bout, la position n'est plus notée jusqu'au saut suivant ; un film arrêté là garde sa reprise d'avant. + 30 s, fil du poste et fin naturelle : inchangés.
- **Vérifié** : `test_rangees_accueil.py` et `test_saut_telephone.py` (nouveaux), en échec sans les correctifs ; 62 essais conformes sur 62 (copie propre, échantillons compris, quatre à la fois) ; captures
  avant et après, Canapé et Bureau ; vraie appli, commande simulée `aller_a=600` sur une vidéo de dix minutes : image à 595 s, titre non vu.
- **NON vérifié** : vrai téléphone, vrai téléviseur, film du NAS.
- **Limites** : sans geste pendant ces dix secondes, le film se termine et compte comme vu (fin naturelle). Glissé entre 95 % et le bout, ou ramené un peu en arrière par − 10 s, il suit la règle ordinaire
  des 95 %. Le journal des lectures, invisible, note quand même la séance « terminée ». La bulle du téléphone montre la fin du titre, puis le fil se recale.

## Essai `test_composants_qml.py` stabilisé (2026-12-20, pas de changement de version)

- **Cause** : un `Flow` ne range ses éléments qu'au moment de dessiner l'image suivante ; l'essai mesurait après 60 ms fixes, parfois avant cette image. Le QML est juste : sur 1 536 images
  dessinées pendant les changements d'état de `BarreFiltres`, aucune ne déborde. Défaut de l'essai depuis son écriture (4 échecs sur 30 en 0.75.14), pas de la 0.78.
- **Correction** : `laisser_poser` attend deux images de suite aux mêmes places ; `attendre` attend un état, avec un garde-fou de 5 s qui fait échouer l'essai. Second contrôle instable trouvé en
  chemin et corrigé de même : « la pause a bien eu le temps d'agir » (350 ms fixes pour une minuterie de 250 ms).
- **Règle** : dans un essai QML, pas de mesure de place après un délai fixe ; attendre l'image.
- **Vérifié** : 30 lancements d'affilée conformes, puis 60 à vingt de front ; l'essai échoue toujours quand la barre ne passe plus à la ligne (19 contrôles) ou quand le double-clic lent ne défait
  plus la pause ; 62 essais conformes sur 62 sur copie propre.
- **NON vérifié** : les machines de la CI. **Limite** : le relevé image par image a été fait avec l'écran factice, pas sur un vrai écran.

## Idée mise de côté : les notes des films et séries (2026-12-20)

Rien de codé, aucune maquette. Cédric y réfléchit : à ne reprendre que s'il en reparle.

- Piste 1 : note du public TMDB sur la fiche et la carte, tri « les mieux notés ».
- Piste 2 : note personnelle par profil, gardée sur le poste.
- Piste 3 : les deux, la 1 d'abord (conseillée).
- État du code : Mire n'enregistre aujourd'hui aucune note. Maquette à valider avant tout code.

## Renommer un fichier ne perd plus rien en base (0.78.7, audit postures D1)

- **Défaut** (dans la 0.78.6 publiée) : un fichier renommé ou déplacé laissait sur l'ancien chemin ses étiquettes, les reprises et dates de « vu » des autres profils, ses liens de bonus et de versions.
- **Correction** : `suivi_fichiers.deplacer_references`, seule liste des tables et colonnes qui portent un chemin de titre. **Toute nouvelle table de ce genre s'y ajoute.**
- **Oubli à 30 jours** : `suivis` et `dates_vu` sont purgés ; les étiquettes sont gardées exprès (sans elles, une étiquette retirée reviendrait d'un poste longtemps éteint), les séances aussi.
- **Vérifié** : `test_deplacement.py` (39 contrôles, 23 en échec sans la correction), bases fabriquées, synchro à deux postes comprise.
- **NON vérifié** : vraie base, vrai NAS, Mac.
- **Limite** : les étiquettes perdues par un renommage d'avant cette version ne se retrouvent pas.

## Renommage, suite : réglages par titre et fiche choisie à la main (0.78.8)

- **Réglages** : `reglages.json` suit les fichiers déplacés (`Reglages.suivre_deplacements`), par le signal `bibliotheque.fichiersDeplaces`, émis après la validation en base, une fois par source. Branché dans `lancer.py` ET `serveur.py`.
- **Changement de source** (`reporter_historique`) : lectures, choix de version, constats ignorés et fiche choisie ou refusée à la main sont reportés ; une fiche trouvée seule ne l'est pas.
- **Source retirée** : les dates des titres vus du profil actif partent avec elle, sinon la source remise ne reprenait plus ses « vu » d'un autre poste.
- **Vérifié** : `test_deplacement.py` (61 contrôles), `test_deplacement_appli.py` (vrais `lancer.py` et `serveur.py`). **NON vérifié** : vraie base, NAS, Mac.
- **Limites** : les réglages étendus à un dossier ne suivent pas un dossier renommé ; `coupe_a` n'est pas reporté.

## Sonde, journal des lectures, radios (0.78.9 à 0.78.11, audit postures D2 à D4)

- **Sonde (0.78.9)** : un morceau s'ouvre une seule fois, en pause, avec `audio-display=embedded-first` ; l'attente s'arrête dès que mpv a fini. 300 morceaux : 78,7 s avant, 1,7 s après (disque local). Un fichier audio abîmé coûtait 20 s, il ne coûte plus rien.
- **Pièges mpv** : `aid=auto` avec `frames=1` ferme le morceau et perd la pochette ; `vid=1` n'est pas fiable, mpv oublie ce numéro après certains fichiers. Ne pas y revenir.
- **Fermeture** : `terminate` est appelé dans le fil de fond, jamais dans celui de l'interface. `couper_ytdl` est posé sur la sonde et sur `_mpv_fond`.
- **Journal (0.78.10)** : titre lu dans `lisibles` ; les séances déjà notées ne changent pas. Le minuteur dort en pause et lecteur vide.
- **Radios (0.78.11)** : réponse de l'annuaire bornée à 1 Mo ; une adresse collée sur deux lignes est refusée.
- **Vérifié** : essais en échec sur l'ancien code, conformes sur le nouveau. **NON vérifié** : NAS, vraie discothèque, libmpv de l'appli compilée, Mac.
- **Attend Cédric** : une séance d'épisode ne garde pas le nom de la série ; « Saison 1 · Épisode 2 » sera ambigu dans un bilan de l'année (il faudrait une colonne de plus).

## Page d'un film et trois débordements (0.78.12 et 0.78.13)

- **0.78.12, présent dans la 0.78.6 publiée** : `titresLies` levait une exception quand `realisateur` vaut NULL (fiche jamais demandée : recherche sur « Non », hors ligne, premier jour) ; la page du film s'arrêtait avant « Marquer comme vu », bonus et versions. Les colonnes de fiche peuvent être NULL : écrire `(x or "")`.
- **0.78.13, page Chaînes** : la rangée « 0 · Le Guide » était cachée à l'ouverture. Une `ListView` avec en-tête commence à `originY`, qui est négatif : compter le défilement depuis `originY`, jamais depuis zéro.
- **0.78.13, « En écoute »** : les commandes passent à la ligne au lieu d'entrer sous « À suivre ». Gauche et Droite suivent l'ordre des boutons, Haut et Bas les lignes.
- **0.78.13, sommaire des Réglages en Canapé** : « À propos » visible en entier (entrées de 2,8 u au lieu de 2,9 u ; Bureau inchangé). Une douzième entrée le ferait défiler.
- **Vérifié** : `test_titres_lies.py`, `test_places_ecran.py`, en échec avant ; captures avant et après. **NON vérifié** : vraie télécommande, vrai téléviseur, Mac.

## « Ajouter une radio » à la télécommande (0.78.14, audit postures E1)

- **Défaut** : en Canapé, aucune flèche ne sortait du champ, et Échap envoyait le focus dans la colonne en laissant le panneau affiché, hors d'atteinte.
- **Correction** : le panneau suit `hote.toucheSpatiale` et compte dans `voileOuvert`, comme « En écoute » ; à la fermeture, le focus revient à la tuile « Ajouter une radio ».
- **Validé par Cédric (2026-12-21)** : dans un champ VIDE, Retour ferme le panneau (les autres panneaux à champ l'ignorent). Le focus arrive sur ce champ vide : sans cela, Retour serait sans effet.
- **Écarté** : un état « Ajoutée » sur le bouton ; la phrase au-dessus de la liste le dit déjà.
- **Vérifié** : `test_panneau_radio.py` (72 échecs avant, aucun après), 28 parcours identiques sur 28 ailleurs, Bureau inchangé. **NON vérifié** : vraie télécommande, vrai annuaire, Mac.
- **Limite** : le contour du focus est un peu coupé à droite sur les boutons « Ajouter » de la liste.

## File de lecture au renommage (0.78.15) et série dans le journal (0.79.0)

- **0.78.15** : `Principal.suivreDeplacements` traduit `aSuivre`, `fileDHier`, `file`, `extraitsLus` et la lignée. Avant, « suivant » ouvrait un fichier nommé « undefined ».
- **Limite** : le titre qui JOUE garde son ancien chemin ; sa position et son « vu » notés après le renommage sont perdus.
- **0.79.0** (demandé par Cédric) : colonne `seances.serie`, **révision 5** de la base ; les séances déjà notées sont complétées une fois si l'épisode est encore là. Le prochain changement de schéma prend le numéro 6.
- **Conséquence** : une Mire d'avant la 0.79.0 refuse la base passée en révision 5 (rien n'est perdu, la version neuve la rouvre).
- **Vérifié** : `test_deplacement_en_marche.py` (vrai `lancer.py`, 11 contrôles sur 16 en échec avant), `test_seances.py`, ancienne base et ancienne sauvegarde comprises. **NON vérifié** : vraie base, NAS, Mac, renommage pendant une vraie lecture.

## Premier lancement : chercher les dossiers partagés (0.80.0, audit postures E3, maquette `maquette_079_premier_lancement.png`)

- **Écran** (`MireReglage.qml`, étapes 2 et 3) : « Chercher sur le réseau » liste les dossiers de tous les appareils ; « Ajouter » prend le dossier entier, « Choisir dedans » ouvre le sélecteur. Rien ne part avant le clic.
- **`reseau.chercherDossiers`** : appareils puis dossiers, en parallèle et en fond, 20 s au plus (`DELAI_DOSSIERS_S`). Un accès refusé se reconnaît au NUMÉRO d'erreur de Windows (le texte change avec la langue).
- **Mot de passe** : Windows le demande et le garde, Mire ne le voit jamais. Un nom d'appareil n'est passé à une commande que s'il a la forme d'un nom ou d'une adresse.
- **Retour** ferme la liste, puis le tour : `mireReglage.listeOuverte`, lu par le raccourci de `Principal.qml` (le Retour du téléphone ne passe pas par les `Keys` de l'écran).
- **Écarts avec la maquette** : « en cochant Mémoriser » dans la phrase du mot de passe ; à l'étape 3, « Ranger dans » et « Revenir aux rayons » ; à l'étape 2, la liste se ferme après « Ajouter » ; un appareil fermé parmi d'autres devient une ligne.
- **Vérifié** : `test_depart_reseau.py`, `test_reseau.py`, `lancer_reseau_factice.py` (réseau inventé), captures dans les deux modes. **NON vérifié** : vrai NAS, durée réelle, vraie demande de mot de passe, Mac. Linux : recherche masquée.
- **Clos** : le champ de recherche « plein cadre » en Canapé de l'audit revient à M6, déjà écarté.

## Page d'un titre sans affiche et « Depuis le début » (0.81.0, maquette `maquette_079_fiche.png`, variante B choisie par Cédric)

- **Sans affiche, pas de case** : le titre prend la largeur. `sansAffiche` ne lit PAS `image.visible` (toujours faux une fois la case cachée, l'affiche ne reviendrait jamais).
- **« Depuis le début »** : seulement si le film est commencé. `FicheTitre.lire(position)` : `undefined` pour Lire et Reprendre, `0` pour le début ; `Principal.lire(chemins, rang, traite, position)`.
- **Titres liés** : titre et année dans la case sans affiche. Fondu et chevron plus nets (`FondusVerticaux.qml`, aussi sur le rail et les Réglages).
- **Écart avec la maquette** : avec une affiche en Canapé, « Marquer comme vu » passe à la ligne.
- **Vérifié** : `test_fiche_sans_affiche.py` (31), `test_depuis_le_debut.py` (vraie appli aux flèches), `comparer_parcours.py` (26 parcours identiques sur 28, les 2 autres sont cette page). **NON vérifié** : vraie télécommande, Mac.
- **0.82.0, choisi par Cédric (« Garder l'ancienne »)** : un film commencé relancé du début garde son ancienne reprise jusqu'à la 30e seconde (`lecteur.tenirReprise`, `TENUE_REPRISE_S` ; un titre de moins d'une minute : jusqu'à sa moitié). Vaut aussi pour le réglage « Repart du début ». Essais : `test_reprise_gardee.py`, `test_depuis_le_debut.py`.
- **0.81.1** : depuis le rail, Droite ramène dans la page du film (`entrerContenu`) ; défaut ancien, prouvé avant/après par `test_depuis_le_debut.py`.
- Essai de lecture réelle (0.80.0, épisode muet de 80 s) : le journal note titre, rayon, série et secondes. `MIRE_LIRE=1` ne lit plus ni les séries ni les albums (`cheminsRayon` écarte leurs cartes) : levier d'essai seulement.

## Reprise au 2026-12-21 (0.82.0 commitée, rien de poussé depuis la 0.78.6)

- **Page Chaînes** : commitée depuis, voir la 0.83.0 ci-dessous.
- **CORRIGÉ en 0.83.1 et 0.83.2, voir plus bas** (relecture indépendante, tout reproduit, scripts dans `etudes/relecture_080/`) :
  1. morceau renommé : titre, artiste et année lus dans le fichier perdus (`faire_suivre` ne remet pas `sonde` à 0) ; année d'une série perdue de même ;
  2. gros dossier renommé : gel jusqu'à 5 s avec de longues files (régression 0.78.8 : files des profils relues à chaque fichier ; pas d'index sur `seances.chemin`) ;
  3. 1 000 fichiers effacés : 13 s de gel sur 90 000 titres (pas d'index sur `medias.taille`) ;
  4. film vu, copié ailleurs puis effacé : étiquettes et playlists ne suivent pas ;
  5. noms échangés ou décalés d'un numéro : historiques mélangés ;
  6. deux copies identiques effacées ensemble : l'historique passe à l'autre absent ;
  7. sauvegarde restaurée pendant une lecture : une ligne du journal écrasée.
- **Pas fini** : relecture indépendante des écrans (0.78.7 à 0.80.0) ; suite entière sur copie propre de la version finale ; puis demander l'accord pour pousser.
- **Vérifié le 2026-12-21** : vraie base sur copie (révision 5, 15 847 titres intacts), vraie recherche réseau (3,6 s), vraie lecture notée au journal, reprise gardée en vraie lecture.

## Page Chaînes : blocs « 6 vidéos » (0.83.0, audit postures, maquette `maquette_079_chaines.png`)

- **Règle** : `guide.reunir_les_courts` (module pur), appelée par `Chaines.antenneRegroupee` ; la page seule connaît la largeur lisible (`largeurLisible`, convertie en minutes). Restent seuls : Souvenirs, l'attente du film du soir, un titre assez long, un film coupé par minuit. Le Guide et le téléphone gardent `guide.regrouper`.
- **Lecture** : un bloc devient un passage à plusieurs fichiers, comme une séance (`_bloc_entier`, `regarder(numero, debut, fin)`).
- **Attente du film du soir** : « Depuis le début » masqué, le focus passe au bouton qui reste.
- **Écart avec la maquette** : un bloc coupé par le bord de la fenêtre ne compte que sa partie visible, les regroupements diffèrent donc un peu ; un bloc en cours peut contenir des vidéos déjà passées.
- **Vérifié** : `test_chaines_regroupees.py`, vraie lecture de sept vidéos enchaînées. **NON vérifié** : vraie bibliothèque, télécommande, Mac. **Limites** : titres trop nombreux coupés dans le panneau ; le bandeau dit « 7 vidéos » pendant la lecture, comme pour une séance.

## Renommage et effacement de fichiers, sept défauts (0.83.1 et 0.83.2, scripts `etudes/relecture_080/`)

- **0.83.1** : un morceau renommé garde titre, artiste et année, puis repasse à la sonde (sans étiquettes, le nouveau nom gagne) ; l'année de fiche d'une série reste ; `profils.suivre_files` traduit les files UNE fois par parcours ; index `seances_par_chemin` et `medias_par_empreinte` (partiel : écrire « taille > 0 » en clair dans la requête) ; un film vu, copié puis effacé, garde étiquettes et playlists ; un disparu n'est plus pris pour jumeau ; `Seances._repartir` après une restauration.
- **Mesuré sur 90 000 titres** : 3 000 renommés avec longues files et gros journal, 5,7 s devenues 1,2 à 1,6 s ; 1 000 effacés, 10,8 s devenues 0,3 s.
- **0.83.2** : noms échangés ou décalés d'un numéro (`renommages_en_chaine`, `deplacer_en_chaine`). Au moindre doute, rien ne bouge ; une meilleure version sous le même nom garde son historique. **Désactivé sur un poste synchronisé** : la synchro désigne un titre par son nom, un autre poste remettrait les états sur le mauvais film ; l'activer demanderait de changer le format d'échange.
- **Vérifié** : `test_noms_echanges.py` (70), `test_deplacement*.py`, `test_seances.py`, EXPLAIN sur 343 requêtes. **NON vérifié** : NAS, Mac. **Connu** : quitter pendant une analyse laisse parfois une trace « Exception in thread _sonder_en_fond », sans effet (antérieur).

## Relecture indépendante des écrans, sept défauts corrigés (0.83.3)

- **Clics qui traversent** : un `TapHandler` sans `gesturePolicy` laisse l'appui aller à ceux de dessous, MÊME à travers une `MouseArea` (« Fermer » du panneau des radios ouvrait le Guide). Règle : `TapHandler.WithinBounds` sur tout ce qui peut se trouver dans un voile, un panneau ou un menu ; contrôlé par `test_clics_traversants.py` (balayage de chaque voile).
- **Champ caché par une vidéo** lancée du téléphone : il lâche le focus et le retrouve ensuite (`laisserChamp`, `rendreChamp`) ; sinon Retour effaçait des lettres au lieu d'arrêter le film.
- **« Réessayer »** : `lecteur.rouvrir()`, à la position où l'on en était, même tenue de reprise. Un extrait et une chaîne rouvrent aussi à leur position (avant : 0).
- **Page « Sans fiche »** : Droite depuis le rail y ramène. **Panneau des radios** : se ferme quand la page change ; `radios.ajouter` et `retirer` refusés à un profil enfant (créer une playlist lui reste permis, choix de Cédric).
- **Partages** : `partagePret(poste, partage, adresse, message)`, comparé à la demande en cours (réponses dans le désordre sur Mac).
- **Vérifié** : `test_clics_traversants.py`, `test_page_derriere.py`, essais complétés, chacun en échec avant. **NON vérifié** : vraie souris, écran tactile, Mac, vraie panne en pleine lecture.

## Contrôle final avant poussée (0.83.3, 2026-12-21)

- 77 essais sur 77 sur copie propre ; vraie base (copie) ouverte sans perte ; vraie lecture reprise au bon endroit.
- `comparer_parcours.py` 0.78.6 contre 0.83.3 : 18 identiques sur 28, les 10 écarts sont voulus (page d'un film, « Sans fiche », grille des Chaînes, 1 à 2 px dans les Réglages et le tour de départ). L'outil fabrique sa base avec l'ancienne version, qui refuserait une base plus récente.

## Radios muettes et séries éparpillées (0.83.4 et 0.83.5, signalés par Cédric le 2026-12-22)

- **Radios muettes** : « Même volume d'un fichier à l'autre » (`dynaudnorm=f=500:g=31`, allumé d'origine) écoute près de huit secondes d'avance. Un fichier les donne aussitôt, un direct au rythme du son : Fun Radio et NRJ restaient muettes 12 s, tuile « À l'écoute » pourtant affichée. FIP (HLS, livré par gros morceaux) n'était pas touchée.
- **Correction** : `options_mpv(..., en_direct)` écarte ce filtre pour une radio ; `LecteurMpv.ouvrir` le décide à l'adresse (`_en_direct`), car les réglages arrivent avant l'ouverture. Règle : aucun filtre à longue avance (`dynaudnorm`, `loudnorm`) sur un direct.
- **Séries éparpillées** : `noms.analyser` ne lisait ni « Ashes of Love E01 » (pas de saison) ni « S01E01WEB » (repère collé). Le collé est lu dans `noms.py`. Le numéro sans saison demande de regarder les voisins : `episodes.py` (même nom, numéros différents ; 2 repères « E01 » ou 3 nombres nus au rayon Séries, 10 repères au rayon Films, jamais de nombre nu au rayon Films). `episodes.ranger` passe à l'ouverture (il répare les bases existantes) et après chaque arrivée de fichiers ; il garde position, « vu », durée et playlists, efface la fiche de film, respecte une fiche choisie à la main. Pas de nouvelle révision de base.
- **Vérifié** : vraie appli, clic sur Fun Radio et NRJ, premier son en 1,2 s (7,6 s et plus avant) ; `test_radio_sans_attente.py` échoue sans la correction ; `test_episodes.py` ; copie de la vraie base : 137 épisodes rangés, positions et « vu » intacts, ouverture en 0,6 s.
- **NON vérifié** : les vrais fichiers « Ashes of Love », qui sont sur un autre PC (seules les écritures courantes sont essayées) ; la recherche de la fiche TMDB des séries ainsi réunies.
- **CI Linux du 2026-12-21** : trois essais en échec, aucun défaut de Mire. Deux écrivaient des chemins Windows (`SEP` maintenant), le troisième attendait la recherche réseau, absente sous Linux (`FAUX_SYSTEME=windows` d'office). Le 22, il restait `test_depart_reseau` : machine trop lente pour des touches espacées de 0,6 s ; ses parties en échec sont maintenant rejouées seules, au ralenti (`RALENTI`). Un échec Linux BLOQUE la publication (la 0.83.3 est restée en brouillon pour cela).

## Un épisode arrivé seul (0.83.6, 2026-12-22)

- **Défaut de la 0.83.5** : `episodes.ranger` ne comparait que les vidéos sans série. Les quatre premiers épisodes rangés, le cinquième arrivé seul restait un film.
- **Correction** : les épisodes déjà en place comptent comme voisins (`deja_ranges`) ; un seul de même nom et de même dossier suffit, dans les deux rayons.
- **Au lancement, mise à jour ou non** : `episodes.ranger`, parcours de toutes les sources, puis `Fiches.relancer`. Rien n'est à relancer à la main ; rien ne s'affiche s'il n'y a rien de neuf.
- **Vérifié** : bibliothèque créée par la 0.78.6 puis rouverte par la 0.83.6 (vrais fichiers, TMDB imité) : 4 épisodes regroupés à l'ouverture, le cinquième ensuite, fiche de série demandée une fois. 79 essais sur 79.
- **Publication** : la 0.83.5 est restée en brouillon (trois fois sans machine Mac chez GitHub, `macos-15`). Ne pas passer à `macos-26` (minimum système relevé par Homebrew) ni à `macos-15-intel` (autre processeur).

## 0.84.0 (2026-12-22) : ouvrir un fichier d'un double-clic, lancement plus court (demandes de Cédric)

- **Ouvrir un fichier** (`ouvrir_fichier.py`) : `Mire.exe "film.mkv"` lit tout de suite, sans animation ni tour de départ. Mire déjà ouverte : le fichier lui est remis par le canal local (une ligne de JSON, chemins seulement, 256 Ko au plus, session de l'utilisateur) et remplace le titre en cours. Plusieurs fichiers en moins de 2 s forment une suite (l'Explorateur lance un Mire.exe par fichier).
- Fichier de la bibliothèque : reprise comme d'habitude (casse, barres et lecteur réseau compris). Autre fichier : lu sans être ajouté, sans reprise, sans extrait, absent du journal des lectures. Même NAS par son nom et par son adresse IP : non reconnu comme le même.
- Blocage à distance d'abord, puis « Qui regarde ? », puis la lecture. Profil enfant : seulement ce que sa bibliothèque lui montre.
- **Association** (`outils/associations.py`, appelé par `build.yml`) : Mire se propose (HKCU, OpenWithProgids, Capabilities, RegisteredApplications ; CFBundleDocumentTypes sur Mac, signature locale refaite). Aucun choix remplacé : Windows interdit à une appli de se choisir. Réglages > Lecture > « Ouvrir vos fichiers avec Mire » ouvre la page de Windows.
- **Lancement** (`allumage.py`) : l'ouverture joue PENDANT la construction au lieu de s'y ajouter. `Amorce` reste le premier enfant de `Principal.qml`. `Ouverture.qml` n'emploie que des Animator (fil de rendu) : une NumberAnimation s'y figerait. Sans fil de rendu à part, elle joue après, comme avant. Pages à la demande : toujours écarté.
- `QSG_USE_SIMPLE_ANIMATION_DRIVER=1` : toutes les animations suivent l'horloge. À surveiller à l'œil (défilements, transitions).
- Services importés dans `relier_services`, sondes retenues jusqu'à la première image, stations composées à l'ouverture du rayon Musique, pilote graphique préchargé.
- Mesuré depuis les sources, vraie bibliothèque, à chaud : premier signe à l'écran 2,6 s puis 1,2 s ; accueil libre 5,5 s puis 4,3 s. L'animation (2,95 s) fixe le plancher. Double-clic : environ 2,4 s jusqu'à la lecture.
- `essais/tout.py --de-front N` : plusieurs essais à la fois, un échec est rejoué seul. La CI en joue trois.
- **Vérifié** : 81 essais sur 81 ; vraie fenêtre (fichier, second fichier, fenêtre réduite qui revient devant).
- **NON vérifié** : appli compilée, vrai double-clic, icône et page « Applications par défaut », désinstallation, Mac, Linux, démarrage à froid.
- **En attente de Cédric** : garder « Qui regarde ? » avant la lecture d'un fichier (état actuel) ou lire avec le dernier profil ; texte de la ligne des Réglages.

## 0.84.1 (2026-12-23) : le dossier identifié nomme la série (défaut vu par Cédric sur Andromeda)

- Constat : « Andromeda (2000) {tmdb-2985}/S1/bong.a_s01e01_int.avi » était rangé sous « BonG A », sans affiche. Les saisons 1 et 3 (44 épisodes) formaient une série à part. Même défaut pour Battlestar Galactica (« BSG »), The Twilight Zone (en trois), Jack Ryan et Marshals (en deux), Scooby-Doo.
- `noms.serie_du_dossier` lit `{tmdb-N}`, `{tvdb-N}`, `[imdbid-ttN]` sur le dossier de l'épisode, ou un cran au-dessus d'un dossier de saison. `series_a_reunir` range tout ce qu'il contient sous UN nom : celui que TMDB a déjà reconnu avec ce même identifiant (« La quatrième dimension » reste en français), ou celui choisi à la main, sinon le titre du dossier.
- `sans_fiche` rend un sixième champ (choisie à la main) et l'identifiant du dossier : la fiche se demande par `/tv/N`, sans deviner. Identifiant inconnu (404, `ErreurIntrouvable`) : le titre est cherché, la file n'est pas vidée. Série introuvable dont le dossier est identifié : un essai par jour au lieu d'attendre 150 jours.
- **Vérifié** : copie de la vraie base, vrai TMDB (séries seulement) : Andromeda 107 épisodes, 5 saisons, une fiche ; quatre séries sans fiche retrouvées ; réunion en 0,02 s. Essais dans `test_noms.py` et `test_fiches.py`.
- **NON vérifié** : appli compilée. **Limites** : séries seulement, l'identifiant d'un dossier de film n'est pas lu ; une fiche choisie à la main dont l'identifiant disparaît de TMDB arrête encore la file (déjà le cas avant).
- Restent sans fiche, dossiers sans identifiant : X-Files, « S01EMan Vs Wild », Ninjago, Cobra Time Drive.

## 0.84.2 (2026-12-23) : séries sans affiche, pour toutes les bibliothèques (question de Cédric)

- **Dossier de saison chargé d'étiquettes** (« The X-Files (1993) {tmdb-4087}/X-files.1993.S01.x265 ») : `serie_du_dossier` remonte maintenant au-dessus. X-Files et Man vs. Wild avaient bien un identifiant (la section 0.84.1 dit le contraire, à tort).
- **Titre en raccourci** (`fiches.choisir_serie_abregee`, séries seulement, en tout dernier recours) : sans l'article (« Witcher », « Boys »), ou premier étage du titre d'ORIGINE (« Ninjago » pour « Ninjago: Masters of Spinjitzu ») si la série a 100 votes et cinq fois plus que toute autre au même début. Essayé et écarté : le premier étage du titre français, et sans compter les rivales (« Marvel », « Lego », « Fate » recevaient une affiche au hasard).
- **Réessayer** : une série introuvable se redemande au bout de 7 jours, pas 150 (elle peut arriver chez TMDB, ou la règle s'améliorer).
- **Vérifié** : 81 essais sur 81 ; 68 titres publics ambigus sur le vrai TMDB, 12 trouvés en plus, tous justes ; copie de la vraie base : X-Files 217 épisodes, Ninjago 30, Man vs. Wild réunie. Hercule (1995) portait l'affiche du dessin animé de 1998 : rétablie par l'identifiant du dossier.
- **NON vérifié** : appli compilée. **Limite** : Cobra Time Drive (un épisode spécial, titre TMDB trop différent) se choisit à la main, page « Sans fiche ».

## Maquette codée en 0.85.0 (2026-12-23) : onglets de famille et bouton « Corriger »

- Demande : « la dissociation drama, série, dessin animé, film est trop confuse ». Piste retenue pour la maquette : onglets dans Films et Séries (Tout, Fiction, Dessins animés, Dramas, Documentaires, À ranger), pas de nouvelles entrées dans la colonne.
- `etudes/maquette_084_onglets.html` (cliquable, non suivie par git). Rien n'est codé. À coder après son accord : famille d'après le genre et le pays d'origine de TMDB (le pays n'est pas encore gardé en base), choix de l'utilisateur gardé, page « À ranger » par dossier.
- Constat : aucune action ne permet aujourd'hui de dire qu'un titre est un film, un épisode ou un bonus ; une catégorie personnelle ne garde pas les épisodes (ils partent dans Séries).

### Deuxième version de cette maquette (2026-12-23), validée puis codée en 0.85.0

- Retour de Cédric : côté films rien n'était pensé (un film d'animation reste noyé dans « Films »), et les règles doivent valoir pour tout le monde, pas pour ses seuls fichiers.
- Changement : le rayon s'ouvre sur son premier onglet, sans l'animation ni les documentaires ; « Tout » passe en dernier. Films : Films, Animation, Documentaires, Tout. Séries : Séries, Animation, Dramas asiatiques, Documentaires, Émissions, Tout, et « À ranger » à droite. « Fiction » et « Dessins animés » sont abandonnés.
- Règles, dans cet ordre, la première qui répond gagne : choix de l'utilisateur ; choix fait pour tout le dossier ; genre TMDB Animation (16) ; Documentaire (99) ; pour une série, téléréalité, débat ou actualités (10764, 10767, 10763) ; pour une série, langue d'origine ko, zh, cn, ja ou th ; sinon le premier onglet. Sans fiche TMDB : le nom du dossier (idée, non mesurée).
- Mesuré sur 1994 films et 2317 séries très connus de TMDB (`etudes/mesure_familles_tmdb.py`, non suivi) : 2 titres sans genre. Films : 89 % / 10 % animation / 5 documentaires. L'échantillon de séries est grossi en séries asiatiques et françaises : ses pourcentages ne disent pas la part réelle.
- Limites connues : « Qui veut la peau de Roger Rabbit ? » est en animation chez TMDB ; les spectacles d'humoristes sont des comédies, donc dans Films.

## 0.85.0 (2026-12-23) : onglets de famille, page « À ranger », panneau « Corriger » (maquette 2 validée par Cédric)

- **Onglets** (`Onglets.qml`, `familles.py`) en haut de Films et de Séries, avec leur nombre. La règle est écrite une seule fois, en SQL (`familles.regle`) : choix du titre, choix du dossier, genre Animation, Documentaire, Émission, langue d'origine, sinon premier onglet. Un onglet vide ne se montre pas ; un seul onglet non plus, sauf « À ranger ».
- **Base** (révision 6) : colonnes `langue`, `famille_choisie`, `famille_dossier`, `forme`, table `regles_dossiers`. La langue des séries déjà connues est redemandée une fois à TMDB après la mise à jour.
- **« À ranger »** (`rangement.a_ranger`, `GroupesARanger.qml` dans `PageSansFiche.qml`) : vidéos du rayon Séries sans série, réunies par réponse probable, puis titres sans fiche. Une proposition ne se fait que si la série voisine est sûre (90 % des épisodes du dossier, ou dossier à son nom).
- **« Corriger »** (`Corriger.qml`, `rangement.corriger`) : page d'un film, d'une série, clic droit, « Autre chose ». Rien n'est écrit avant « Valider » ; tout s'annule par le bandeau (`annulerMarquage`). Une correction survit au parcours, à un renommage et à un déplacement (`suivi_fichiers.py`).
- `montrerOnglet` annonce lui-même le changement : `_relire_onglets` ne voit que ce que la relecture a changé.
- Un profil enfant voit les onglets, sans « À ranger » ni « Corriger » ; les vidéos sans série restent alors dans « Tout ».
- **Écarts avec la maquette** : « À ranger » existe aussi dans Films (films sans fiche, qui restent aussi dans leur onglet) ; la case du dossier donne son nombre de titres ; en Canapé, les onglets de Séries passent sur deux lignes et « À ranger » suit les autres. Les catégories personnelles gardent leur bouton « N sans fiche ».
- **Vérifié** : 83 essais sur 83 (puis sept rejoués après les dernières retouches) ; `test_rangement.py` (règles, corrections, annulations, renommages) et `test_onglets_telecommande.py` (télécommande) sont nouveaux. Vraie fenêtre sur une copie de la vraie base : onglets, « À ranger », panneau, bandeau, Bureau et Canapé. 92 000 titres factices : rayon Séries ouvert en 0,14 s, page « À ranger » en 0,1 s.
- **NON vérifié** : appli compilée, Mac, Linux, vraie télécommande, vraie base (seulement sa copie).
- **Limites** : les choix ne sont pas synchronisés entre deux postes ; la page du téléphone n'a pas d'onglets ; une série renommée sur le disque peut demander de rattacher ses bonus à nouveau.
- **À ne pas coder sans demande** : épingler un onglet dans la colonne ; ranger d'après le nom du dossier un fichier sans fiche.

## Visite guidée du premier démarrage (0.86.0, maquette `maquette_086_visite.html` validée par Cédric)

- **Où** : `Visite.qml` (les sept étapes et leurs textes), `CasesEtapes.qml` (les cases du bas, communes avec `MireReglage.qml`), et dans `Principal.qml` `visiter`, `quitterVisite`, `preparerVisite` (quelle page) et `lieuDeVisite` (quel endroit encadrer).
- **Quand** : la dernière étape des réglages de départ propose « Visiter Mire » ou « Ouvrir Mire ». Ensuite, Réglages, « À propos », « Revoir la visite », qui ramène aux Réglages. Une installation existante ne la voit pas s'ouvrir seule ; un profil enfant n'y a pas accès (ni départ, ni Réglages).
- **La place d'un endroit est relue toutes les 300 ms**, jamais notée : au premier lancement la bibliothèque se remplit pendant qu'on lit. Un endroit absent n'est pas encadré, le panneau reste au centre.
- **Étape « Corriger »** : c'est le vrai `Cartouche` d'une vraie carte, en sommeil (`enabled: false`). Il prend quand même le focus en s'ouvrant, tout de suite puis en différé : `ouvrirMenuDeVisite` le rend au bouton de la visite.
- **Ajouter une étape** : une entrée dans `etapes`, et son `lieu` dans `lieuDeVisite`. Le panneau choisit seul son côté. En Canapé, l'étape « Chaînes » tient tout juste au-dessus de la grille : ne pas allonger son texte.
- **Changer un texte de la visite** quand la fonction qu'elle décrit change (touches, noms des Réglages, onglets).
- Levier d'essai : `MIRE_VISITE=1` à `7`. Essais : `test_visite.py`, et le voile « visite guidée » de `test_clics_traversants.py`.
- **Écarts avec la maquette** : l'affiche est à gauche de son menu et montrée avec lui ; les touches sont écrites en gras, sans dessin de touche, comme dans la fiche des raccourcis ; « Quitter la visite » a un filet ; à l'étape « Chaînes », les touches sont en lignes.
- **Vérifié** : suite entière sur copie propre, 84 essais sur 84 ; vraie fenêtre en Bureau et en Canapé sur une copie de la vraie base, et sur une base vide ; bouton des Réglages, cases et « Quitter la visite » à la souris. **NON vérifié** : appli compilée, Mac, Linux, vraie télécommande, lecteur d'écran, bibliothèque qui se remplit vraiment pendant la visite. **Limite** : la visite passe par Films, donc les filtres posés dans ce rayon sont oubliés, comme à chaque changement de rayon.

## Étude « AUDIT_SPECIALISTES_0.86.0.md » (2026-12-23) : constats contrôlés, rien de corrigé, tri en attente de Cédric

- **S1 confirmé par une mesure** : remplacer un dossier par son parent change l'écriture des chemins (« nas/Films » devient « nas\\Films ») ; les titres suivent, la règle « Tout le dossier est comme ça » est perdue. `_noter_regle` ne reçoit que des noms de colonnes écrits dans le code : pas de faille.
- **Confirmés en lecture** : `S00E00` si saison ou épisode est vidé ; clic à côté de « Corriger » qui efface la saisie ; suggestion de série qui ne remplit pas le champ ; noms accessibles manquants ; flèches des onglets muettes en Bureau (`toucheSpatiale` s'arrête hors Canapé) ; cases de la visite muettes pour un lecteur d'écran ; `_photographier` sans garde. **Vu sur capture** : étape « Chaînes » en Canapé, troisième ligne coupée et radios cachées par le panneau.
- **Bénins** : deux messages collés dans `Ouvreur._lire` (Mire n'en envoie qu'un par liaison) ; minuteur d'`allumage.py` (mesuré : une ligne d'erreur au journal, pas de plantage).
- **Non repris** : G1, champ de recherche retiré en Canapé, c'est M6, écarté par Cédric ; conflit entre deux règles de dossier d'une même série (`MAX`), trop rare ; CSP du téléphone, où seul le style est permis en ligne, jamais le script.
- **Lots proposés** : 1. correctifs sans choix (S1, S2, S3, M2, U1, U2, U3, G2) ; 2. glisser-déposer un fichier dans la fenêtre ; 3. synchronisation des corrections entre postes ; 4. onglets sur le téléphone (maquette) ; 5. filet de « Corriger » et glissement du panneau de la visite (aperçu) ; 6. sortir la visite et la barre d'outils de `Principal.qml`, `qmllint` dans la CI.

## 0.87.0 (2026-12-23) : lots 1 et 2 de l'étude 0.86.0, demandés par Cédric

- **Glisser-déposer** (`Depot.qml`, `ouvrir_fichier.trier_le_depot`) : un fichier lâché dans la fenêtre se lit comme s'il avait été double-cliqué, et remplace ce qui joue. Un dossier demande son rayon. Mélange des deux : les fichiers sont lus, et Mire dit de déposer le dossier seul. Pas de dossier pendant une lecture ni en profil enfant ; rien ne se dépose tant que « Qui regarde ? » attend. Le disque est consulté dans un fil à part : un NAS endormi figerait la fenêtre.
- **Règle de dossier** : retrouvée quelles que soient les barres et la casse. Quand elle ne trouve plus aucun titre, `_recaler_regles` la réécrit comme la base écrit les chemins aujourd'hui (cas mesuré : un dossier donné remplacé par son parent).
- **« Corriger »** : un clic à côté ne referme plus une réponse commencée (`entamee`) ; Échap et « Annuler » referment toujours. Une série proposée remplit le champ. Saison et épisode vides retiennent « Valider », et le panneau dit pourquoi. Croix d'effacement et noms accessibles.
- **Clavier et lecteurs d'écran** : flèches sur les onglets en Bureau ; cases de la visite annoncées.
- **Visite, « Chaînes »** : le cadre s'arrête sous une ligne entière ; en Canapé, le panneau est à gauche et laisse voir les radios.
- **Code** : deux messages collés sur le canal sont lus tous les deux ; minuterie d'ouverture rattachée à son objet ; `_photographier` supporte un fichier disparu ; réponse de « À ranger » qui passe à la ligne.
- **Essais** : `test_depot.py` et `test_corriger.py` sont nouveaux. Gestes `survole:chemin` et `depose:chemin` dans `MIRE_GESTES`. Trois bancs écrivaient `"fiches_en_ligne": "non"`, lu comme vrai : ils interrogeaient TMDB. C'est `False`.
- **Vérifié** : suite entière sur copie propre identique au code commité, 86 essais sur 86 ; captures Bureau et Canapé sur une copie de la base (visite, dépôt, « Corriger », « À ranger »).
- **NON vérifié** : un vrai glisser depuis l'Explorateur ou le Finder (l'essai envoie à Qt les mêmes événements) ; appli compilée, Mac, Linux ; lecteur d'écran réel.
- **Limite** : une Mire lancée en administrateur ne reçoit rien de l'Explorateur, c'est Windows qui l'interdit.
- **Restent de l'étude** : lots 3 (synchronisation des corrections), 4 (onglets sur le téléphone, maquette), 5 (filet de « Corriger », glissement du panneau de la visite, aperçu), 6 (alléger `Principal.qml`, `qmllint` dans la CI).

## 0.88.0 (2026-12-23) : les corrections se retrouvent sur les autres postes (lot 3 de l'étude 0.86.0)

- **Ce qui voyage** (`rangement_partage.py`, clé `rangement` du fichier de poste) : la forme d'un titre (film, épisode, bonus), sa famille, sa fiche choisie ou refusée, et les règles « Tout le dossier est comme ça ». `FORMAT` reste à 1 : un poste d'avant 0.88 ignore cette clé.
- **Une date par rubrique** (`forme_le`, `famille_le`, `fiche_choisie_le`, `regles_dossiers.modifie`) : le dernier geste l'emporte, rubrique par rubrique. « Annuler » est un geste daté, sinon l'autre poste renverrait la correction. Seul ce qui a changé est daté (`rangement._dater_les_gestes`) : un épisode qui rejoint une série en reçoit la famille, la fiche et leurs dates, pas celle du jour.
- **Une règle retirée reste en base**, vide et datée. Toute lecture de `regles_dossiers` doit donc tester `famille` ou `forme`.
- **Révision 7 de la base.** Les corrections d'avant reçoivent la date 1 : elles partent vers les autres postes et cèdent à tout geste daté.
- **Dossier donné à Mire** : sa clé porte aussi son nom (« séries///animes »), sinon la règle d'« Animes » tomberait sur le premier dossier de séries de l'autre poste. Un lecteur entier (« Z:/ ») n'a pas de nom : sa règle ne se partage pas.
- Titre, film ou série pas encore là : la correction attend, les états sont relus après chaque parcours. Deux fichiers d'ici sous la même clé : rien n'est appliqué.
- **Après une réception**, la dernière correction faite ici ne s'annule plus : l'état d'avant effacerait ce qui arrive.
- Essai : `test_rangement_partage.py` (deux postes, un sous Windows et un en chemins Unix ; vrai dossier de synchronisation à la fin).
- **Vérifié** : cet essai, la suite entière (voir 0.88.1), et le passage de la révision 5 à la 7 sur une copie de la vraie base (15 859 titres, export en 0,02 s). **NON vérifié** : deux vrais postes reliés par le NAS.
- **Limites** : les positions et les corrections s'échangent à l'ouverture, à la fermeture et sur « Synchroniser maintenant », pas en direct. Les deux postes doivent être en 0.88 ou plus.

## 0.88.1 (2026-12-23) : `Principal.qml` allégé, écrans contrôlés par qmllint (lot 6)

- **`ControleurVisite.qml`** : la conduite de la visite guidée (page de chaque étape, place de ce qu'on encadre, menu de l'étape « Corriger »). La fenêtre garde `visiteOuverte`, `menuDeVisite` et `visiter()`, que les essais et les voiles lisent. Ajouter une étape : `etapes` dans `Visite.qml`, son `lieu` dans `placeDe`.
- **`BarreOutils.qml`** : la recherche et la bascule Bureau / Canapé ; ailleurs, `outils.champ` et `outils.boutonCanape`. `Principal.qml` passe de 1 830 à 1 726 lignes.
- **`essais/test_qmllint.py`** : tous les écrans, aucun signalement permis. Il tourne avec la suite, donc dans la CI sous Windows et Linux (le Mac ne joue pas la suite). Corrigés pour cela : deux zones de dépôt nommées `depot` dans `Principal.qml`, un identifiant qui masquait une propriété dans `PageChaines.qml` (sans effet visible).
- **Vérifié** : suite entière sur copie propre identique au code commité (au numéro de version près), 88 essais sur 88. **NON vérifié** : `test_qmllint.py` sur les machines de la CI ; appli compilée, Mac, Linux.
- **Restent de l'étude, à valider par Cédric** : lot 4 (onglets sur le téléphone, `etudes/maquette_088_telephone.html`), lot 5 (contour `Jetons.traitChamp` et panneau de visite qui glisse, `etudes/maquette_088_2_contour.png` et `maquette_088_3_glissement.gif`). Rien n'est codé.

## 0.89.0 (2026-12-23) : onglets de famille sur le téléphone, contour et glissement (lots 4 et 5, validés par Cédric)

- **Téléphone** : la page demande un rayon par « rayon, saut de ligne, famille » et reçoit `familles` et `famille` avec le contenu (`partage.rayon_demande`). Famille vide, inconnue ou vidée : la première. Sans saut de ligne, c'est une page ouverte avant la mise à jour : elle reçoit tout le rayon, sans onglets.
- **Mêmes onglets que le poste** (`familles.onglets`), sauf « À ranger » : on ne corrige pas du téléphone. Une saga ne réunit que ses films de l'onglet ouvert.
- La barre reste en haut de la liste, chaque rayon retient son onglet tant que la page est ouverte, le texte du filtre suit d'un onglet à l'autre, et la note dit où l'on a cherché (« Rien ne porte ce nom dans « Animation ». »). Ce dernier point est un ajout à la maquette.
- **Contour** : `Jetons.traitChamp` autour de `Corriger`, `NomPlaylist` et de la question de `Depot`. **Glissement** : le panneau de `Visite.qml` suit le cadre (200 ms), sauf mouvement réduit.
- **Essais** : `test_page_telephone.py` (vrai navigateur, `essayer_les_familles`) et `test_titres_telephone.py`. Piège : `page.attendre("document.querySelector(…)")` ne se conclut jamais, l'élément revient vide côté Python ; écrire `!!document.querySelector(…)`.
- **Vérifié** : ces essais, la suite entière sur copie propre (88 sur 88 ; une retouche du filtre de la page est venue après, essais du téléphone rejoués), les captures du téléphone debout et couché, le panneau filmé dans l'appli. **NON vérifié** : un vrai téléphone, l'appli compilée, Mac, Linux.
- L'étude 0.86.0 est épuisée : lots 1 à 6 faits.
- **CI** : première publication arrêtée par l'essai du partage sous Linux (un chemin « Z: » n'y est pas un chemin). Corrigé dans l'essai seul. Tout essai qui fabrique des chemins Windows doit prévoir le cas Linux.
- **Publiée le 2026-12-23** (Windows et Mac, annonce non obligatoire), depuis `a4c33a6`. GitHub a manqué de machines Mac trois fois : `gh run rerun <id> --failed` ne refait que le Mac, puis la publication suit.

## 0.90.0 (2026-12-23) : un fichier s'ouvre plus vite, message « Découvrir Mire » (validés par Cédric)

- **Ouverture d'un fichier** : la fenêtre noire et le nom du fichier s'affichent avant le chargement des services (mode « fichier » d'`allumage.py` et d'`Ouverture.qml`), et laissent la place au film sans durée minimale.
- **Le film d'abord** : lancée pour un fichier, Mire remet la sauvegarde du jour et le rangement du contenu connu (`schema.ranger_le_contenu`) à 1,5 s après le film (`Bibliotheque.finir_le_lancement`). Fermée sur le film : la sauvegarde se fait en quittant, le rangement au lancement suivant. **Jamais remis quand la base change de révision** : la copie doit exister avant la retouche.
- **Mesures** (sources, copie de la vraie base, 15 859 titres, écran factice) : nom à l'écran à 1,0 s ; interface prête à 1,6 s contre 1,8 s, et 1,6 s contre 2,4 s au premier lancement de la journée. Outil : `outils/mesurer_ouverture_fichier.py`.
- **Message « Découvrir Mire »** (`Decouverte.qml`) : à l'accueil, en bas à droite, une fois par poste (réglage local `decouvrir`, noté dès qu'il se montre), jamais sur une vidéo, un voile, un profil enfant ni avec l'annonce d'une version. En Canapé il tient la télécommande, Retour le ferme. Les réglages de départ le notent aussi, puisqu'ils proposent déjà la visite. Sur des données d'essai, il se tait sauf `MIRE_DECOUVRIR=1`.
- Corrigé : « forceActiveFocus of undefined » (`focusRail`) quand la colonne est cachée par un film.
- **Piège** : dans `reglages.json`, les réglages vont sous `"general"`. À plat, Mire les ignore sans rien dire, et une copie de la vraie base interrogerait TMDB. L'outil de mesure le contrôle avant de lancer.
- **Essais** : `test_allumage.py` (« fichier »), `test_ouvrir_fichier.py` (travaux remis, dans l'appli aussi), `test_visite.py` (cinq parcours du message).
- **Vérifié** : ces essais, la suite entière sur copie propre identique au code commité (88 sur 88), captures Bureau et Canapé identiques à la maquette. **NON vérifié** : temps réel sur l'appli installée, appli compilée, Mac, Linux.
- **Limites** : la première seconde (Python, Qt) reste sans rien à l'écran, plus longue sur l'appli installée ; un NAS endormi ajoute son réveil. Avec plusieurs profils, « Qui regarde ? » passe avant le film (question posée à Cédric, comportement gardé).
- **Publiée le 2026-12-23** (Windows et Mac, annonce non obligatoire), depuis `3b05b76`. Premier essai arrêté : `test_clics_traversants` dépassait 180 s sur une machine Windows lente de GitHub. Un essai rejoué seul a maintenant 420 s (`tout.py`, `DELAI_SEUL_S`). Mac : une relance faute de machine.

## Décision de Cédric (2026-12-24) : Mire reste gratuite, on la fait connaître

- **Gratuite, avec TMDB et ses affiches.** Vente, dons et réservations mis de côté : le premier revenu ferait passer TMDB à 149 $ par mois (étude `etudes/VENDRE_MIRE_AUTREMENT.md`). La question se reposera à quelques centaines d'utilisateurs.
- **Ne pas reproposer** : une version sans affiches de films et de séries.
- À faire avant d'en parler en public : la page de `mire-releases` ne montre aucune image, ne dit pas ce que Mire a d'unique, ne cite ni le Mac, ni FFmpeg et ses sources, ni TMDB. Tout changement de cette page attend l'accord de Cédric.
- Multilingue : plan dans `etudes/PLAN_LANGUES.md`, choix faits (voir ci-dessous).


## Page publique : maquette (2026-12-24)

- **Où** : `etudes/site_mire/` (hors git) : `index.html`, `images/`, `polices/`, `demo/` (affiches et plans fabriqués), `page_mire.html` (la page en un seul fichier), aperçus.
- **Principe** : les captures sont celles de Mire, sur une bibliothèque de films, séries et souvenirs **inventés**, images faites en local (Klein, gratuit). Aucune affiche sous droits.
- **Refaire les images** (`outils/demo/`) : `images_demo.py` (ComfyUI sur le port 8188) ; `bibliotheque_demo.py titrer`, puis `garnir` avec le Python de Mire ; `capturer.py` ; `preparer_site.py` ; `page_en_un_fichier.py`. Moins de deux minutes une fois les images faites.
- **Piège** : la vidéo ne se dessine pas en `offscreen` ; les chaînes se capturent avec une vraie fenêtre placée hors de l'écran, sans prise du clavier. La barre de lecture donne l'heure du poste, pas `MIRE_HEURE` : les images de chaînes sont coupées au-dessus.
- **Vérifié** : ordinateur (1440) et téléphone (390), zapping seul, au clic et aux flèches, liens de téléchargement (200), affirmations sur TMDB, GitHub et Radio Browser relues dans le code.
- **NON vérifié** : Safari, vrai téléphone, étapes d'installation sur un vrai Mac.
- **Maquette validée par Cédric le 2026-12-24.** Page `licences.html` écrite ensuite (versions relevées dans `LICENCES.txt` de la libmpv et dans les workflows).
- **EN LIGNE depuis le 2026-12-24** (feu vert de Cédric) : https://caine777-data.github.io/mire-releases/ (GitHub Pages, branche `main`, dossier `/docs` de `mire-releases`). Les 16 fichiers servis ont été comparés à ceux du poste : identiques. Copie locale : `etudes/site_mire/a_publier/docs`.
- Sources FFmpeg et mpv : publication `sources-libmpv` du même dépôt, **jamais « latest »** (les liens de téléchargement passent par la dernière version, restée la 0.90.0).
- Toute modification du site se redemande à Cédric, comme une publication. Suite du plan : vidéo courte, puis Korben et nas-forum.com ; README public encore à refaire (sans images, sans Mac, sans lien vers la page).
- À chaque changement de version de FFmpeg ou de mpv : refaire `licences.html` et les archives.

## Vidéo de démonstration, 30 s : scénario proposé (2026-12-24)

- Choix de Cédric : démo à l'écran de 30 s (pas « Elle zappe » pour l'instant). Scénario en huit plans : `etudes/video_mire/scenario.png` et `.html` (hors git), **en attente de son accord** ; le montage ne commence qu'après.
- **Retour de Cédric (2026-12-24)** : travailler l'accroche comme une publicité, garder les sons de Mire, **ajouter une musique de fond**. Trois accroches animées envoyées (`accroche_a` temps perdu à choisir, `accroche_b` vidéo de 31 ans, `accroche_c` décompte) et trois musiques.
- **Choix de Cédric (2026-12-24)** : **accroche A retenue** ; **accroche B mise de côté pour un Reel** (ne pas la perdre : `etudes/video_mire/accroche_b.mp4`) ; l'idée « générique télé funk » est très bonne, mais la première musique est mauvaise. Quatre nouvelles versions montées sous l'accroche A (`A1_cuivres` à `A4_basse`), la 3 et la 4 « commencent à être sympa ». Deux morceaux Lyria demandés avec son accord (0,08 $, notés au journal) : `sons/lyria_wah.mp3` (108) et `sons/lyria_slap.mp3` (114,5), écrits pour partir au premier zap. **Musique retenue par Cédric : `lyria_slap`.**
- **Montage complet** : `outils/demo/film.py` (30 s de calcul) écrit `etudes/video_mire/MIRE_demo.mp4`, 1920 x 1080, 33 s, coupes sur les temps forts (114,1 à la minute, premier battement à 0,348 s). **Validé par Cédric (2026-12-24)** ; pas encore publié.
- **Version verticale (Instagram, TikTok)** : `outils/demo/film_vertical.py` (20 s de calcul) écrit `etudes/video_mire/MIRE_demo_verticale.mp4`, 1080 x 1920, 33 s, mêmes coupes et même son que le 16/9. **Validée par Cédric (2026-12-24)**, pas publiée : attendre que `icareetdedale.fr/mire` réponde, puis son feu vert.
  - Il ne redessine que les plans et les donne à `film.py`, qui rend et mixe : une coupe ou un son changé dans `film.py` vaut pour les deux formats.
  - Choix de Cédric : films en **plein écran** (film entier en bande écarté, ne pas reproposer). Bandeau de chaîne sous la phrase, réduit à ses trois premières lignes ; Guide entier puis plongée sur sept chaînes ; télé en haut et téléphone dessous. Planches : `vertical_planche.jpg`, `vertical_cadrages_A_B.jpg`.
  - Captures dans `etudes/video_mire/hd_vertical` (`TAILLE=3840x2160 SALON=1`, guide et `chaine_*`). Refaire la bibliothèque d'essai : `bibliotheque_demo.py garnir`, avec `banc_qml/libmpv` dans le PATH. Regarder chaque bandeau : `chaine_1` est sorti noir une fois, il a suffi de le reprendre. Mire en fenêtre verticale coupe les titres du Guide : écarté.
  - **Piège** : les images passent entre processus par deux (`chunksize`) ; par huit, le rendu s'est figé un jour où la mémoire manquait.
  - **Vérifié** : -15,1 LUFS, crête -2,5 dB, pas de trou après le départ de la musique, les deux côtés de chaque coupe, 13 images du 16/9 inchangées. **NON vérifié** : son non écouté, vidéo jamais essayée dans Instagram ni TikTok (place des boutons estimée).
- **Page avec la vidéo** : copie prête dans `etudes/site_mire/maquette_video/` (section « Mire en 33 secondes », rien de chargé avant le clic, 9,7 Mo), lecture vérifiée dans le navigateur intégré. Montrée à Cédric, mise en ligne à demander.
- **Message à Korben** : brouillon `etudes/MESSAGE_KORBEN.md`, envoyé par Cédric seulement, par le formulaire de korben.info/contact.
- **Adresse officielle choisie par Cédric (2026-12-24) : `icareetdedale.fr/mire`** (404 pour l'instant). Elle est déjà dans la fin de la vidéo, le message à Korben et `maquette_video/` : **ne rien publier de tout cela avant que l'adresse réponde**.
- **Maquette de l'Atelier** : `etudes/site_mire/maquette_atelier/`, refaite par `etudes/site_mire/estampe/fabriquer_maquette.py`. Mire en « II. Le théâtre » (estampe Klein locale ; à la demande de Cédric, rideau repeint par script en sept bandes, couleurs et ordre de la mire), RamWatch passe en III. **Validée par Cédric (2026-12-24).** À appliquer ensuite dans `IcareEtDedale` : gravure `estampe/lieu-theatre.png` à copier dans `site/gravures/sources/`, `page_atelier()`, et la page `maquette_video/` servie sous `/mire/`.
- **Site Icare & Dédale et réseaux** (idée de Cédric, 2026-12-24) : proposé, rien de fait. Place naturelle : l'Atelier de Dédale (`/atelier/`), à côté de RamWatch, et une adresse `icareetdedale.fr/mire`. **Ne rien changer dans `IcareEtDedale` avant le 30/12** : des mises en ligne automatiques (30/12, 07/01, 21/01) refusent tout changement non prévu. L'adresse GitHub ne se poste pas sur les réseaux. Outil : `outils/demo/musique_lyria.py` (PAYANT, demander à chaque fois).
- `outils/demo/sons_demo.py` : musiques et ambiances avec Stable Audio Open 1.0 en local (ComfyUI, gratuit, 83 s pour sept pistes). `outils/demo/accroches.py` : images Pillow, sons et zaps calés sur les temps, 9 s pour les trois.
- Premier parti pris (dépassé pour la musique) : 16/9, ni voix ni musique, textes courts dans le cartouche de Mire, sons de télé fabriqués en local. Rien de payant.
- Écran du téléphone : `outils/demo/telephone_demo.py` sert la vraie page de télécommande avec un état inventé, sur ce poste seulement.

## Multilingue, livraison 1 (2026-12-24, fusionnée dans `main` le même jour avec l'accord de Cédric, non publiée ; version laissée à 0.90.0, rien ne se voit)

- **Choix de Cédric (2026-12-24)** : Qt partout ; anglais seul d'abord, puis allemand et espagnol ; mots de Mire adaptés ; entrée « Langue » en tête des Réglages ; langue des fiches TMDB à part, « Comme Mire » par défaut ; fusion après chaque livraison, avec son accord à chaque fois. Plan, vocabulaire et maquettes : `etudes/PLAN_LANGUES.md`.
- **Rien de visible dans cette livraison** : elle prépare le code. Le français reste la seule langue de `langue.LANGUES`.
- **La porte** : `mire/langue.py`. En Python, `tr("module", "Texte")` ; en QML, `qsTr("Texte")`. Trous remplis après l'appel (`tr(…).format(…)`), pluriels écrits « %n épisode(s) ». Sans Qt, `tr` rend le français : les modules purs restent essayables seuls. Chargée avant la bibliothèque, dont les vues SQL écrivent des textes (`schema.refaire_vues`).
- **Après tout texte passé à `tr` ou `qsTr`** : `python outils/langues.py`, et commiter les `.ts` et `.qm` de `appli/mire/langues`. `test_langue.py` échoue si on l'oublie.
- **Règle** : ne jamais rien décider d'après un texte affiché (`texte !== "Plus tard"`). `test_libelles.py` le contrôle ; il ne voit pas un mot seul en minuscules ni une constante.
- **Réglage** `langue`, propre au poste (sa page et ses valeurs : livraison 4) ; `MIRE_LANGUE=fr` l'impose, pour les essais.
- **Genres TMDB rangés par numéro** (`genres.py`) : le nom français est une valeur de base, lue par les onglets, les chaînes et les playlists par règles. Mire ne demande plus la liste des genres à TMDB, sauf pour un numéro inconnu.
- **Restent à traiter en livraison 3** : `SOUS_TITRE_RADIO` (« Radio », rangé en base et comparé), `ARTISTES_VARIES` (sert au tri des albums), les noms de saisons et de séances de `seances_perso.py`, `Jetons.sansOrphelin` (cherche « Saison » et « Épisode »).
- **Essais** : `test_langue.py` (dont une fausse langue, entre crochets et dans un autre ordre de mots), `test_genres.py`, `test_libelles.py`.
- **Vérifié** : la suite entière (91 sur 91, sous Windows) ; 15 734 cartes d'une copie de la vraie base disent la même chose qu'avant ; captures avant et après identiques (accueil, Séries, page de série, menu d'un titre, Réglages, mire de réglage, en Bureau ou en Canapé). **NON vérifié** : appli compilée (une ligne `langues` ajoutée à `build.yml` pour chaque système), Mac, Linux, fiches réelles demandées à TMDB, pavé du code des profils et panneau « Corriger » à l'œil.
- **Piège des captures** : Windows ne donne pas toujours le clavier à la fenêtre d'essai, et le cadre du focus apparaît ou non. Envoyer une touche (`MIRE_GESTES`) avant de comparer deux images.

## Multilingue, livraison 2 (2026-12-24, fusionnée dans `main` avec l'accord de Cédric, non publiée ; version 0.90.1 pour les corrections de débordement)

- **Contenu** : tous les textes des écrans QML passent par `qsTr`, en **phrases entières** (1 033 textes dans `mire_fr.ts`). Le français reste la seule langue.
- **Écrire un texte dans un écran** : `Jetons.phrase(qsTr("Chaîne %1 · %2"), numero, nom)` ; pluriel `qsTr("%n épisode(s)", "", n)`. Jamais de phrase faite de morceaux collés (l'ordre des mots change d'une langue à l'autre) ; une liste de fragments complets jointe par « · » reste permise. Puis `python outils/langues.py`.
- **Les rayons** « Films », « Séries », « Musique », « Vidéos perso » sont des valeurs de base, jamais traduites : le nom affiché passe par `Jetons.nomDuRayon`.
- **Essais ajoutés** : `test_textes_ecrans.py` (texte hors de `qsTr`, phrase assemblée, espace au bord) ; `test_debordements.py` (une fausse langue rallonge chaque texte d'un tiers ; 64 écrans en Bureau et 65 en Canapé, à deux tailles chacun ; texte coupé, hors de sa case ou de la fenêtre, posé sur son voisin). Options : `--francais`, `--seul Réglages`, `--captures dossier`.
- **Un nouvel écran s'ajoute à `SCENES`** avec son témoin (ce qui prouve qu'il est ouvert) : sans lui, un menu qui ne s'ouvre pas passait pour un écran sans reproche.
- **Corrections de débordement (accord de Cédric, 2026-12-24)** : 18 textes coupés ou sortis de leur case une fois rallongés, dont trois déjà en français à 960 x 600. La règle : un texte trop long passe à la ligne, sa case s'élargit, ou la ligne se resserre un peu. Visible en français, en petite fenêtre : la fiche Raccourcis défile (molette, flèches), les boutons de la page Chaînes passent sous le texte, « Voir ses partages » passe sous le champ. À toutes les tailles : « Nom d'une station ou adresse du flux ». Planches : `etudes/langues_debordements/` (hors git).
- **`TOLERES`** ne garde que les titres de programmes coupés par la durée de leur case. Tout autre débordement se corrige ; il ne s'y ajoute pas sans l'accord de Cédric.
- **Piège** : un `Flickable` garde l'appui de la souris. Le clic qui refermait la fiche Raccourcis était perdu dès qu'elle défilait : son `TapHandler` est redit dans la zone (`test_fiche_raccourcis.py`). Fiche ouverte, haut et bas ne changent plus de chaîne dessous.
- **Écarts voulus en français** : « 1 titre et 2 dossiers ont leurs propres réglages » au lieu de « 1 titre(s) et 2 dossier(s) » ; pour les lecteurs d'écran, « 1 seconde » au lieu de « 1 secondes ».
- **Livraison 3, à savoir** : `titreEpisode` de `HabillageLecteur.qml` compare le titre venu de Python au nom écrit par QML : les deux traductions de « Saison %1 · Épisode %2 » doivent rester identiques, sinon la ligne se répète.
- **Vérifié** (Windows) : suite entière, 94 essais ; 258 captures en français avant et après la traduction (sans les corrections), aucune différence autre que l'heure, les dates du jeu d'essai, le chemin du dossier temporaire et les animations. **NON vérifié** : appli compilée, Mac, Linux, machines de GitHub (durée de `test_debordements`, 45 s ici).
- **Limites** : le contrôle ne voit ni les bulles d'aide (au survol), ni les états absents de `SCENES` ; les textes écrits par Python ne sont pas tous traduisibles, donc pas tous rallongés avant la livraison 3.

## Multilingue, livraison 3 (2026-12-24, fusionnée dans `main` avec l'accord de Cédric, non publiée ; version 0.90.2)

- **Contenu** : tout ce que Python donne à lire passe par `tr` (390 appels). Avec les écrans, `mire_fr.ts` porte 1 393 textes. Le français reste la seule langue.
- **Plus aucun texte affiché dans une constante de module** : elle serait lue avant le choix de la langue. Ce sont des fonctions (`fiches.message_arret()`, `lignee.refus()`, `constats.groupe(code)`). Les constantes gardent des codes (`regles.CHOIX`, `stations.AMBIANCES`, `chaines.FAMILLES`).
- **Dates, durées, heures** : `mire/temps.py`, seule porte (`duree_dite`, `heure_dite`, `jour_et_mois`, `date_dite`, `semaine_jour_et_mois`). L'arrondi reste à l'appelant.
- **Un texte dit par Python et par un écran** (durée, heure, « Saison %1 · Épisode %2 », nom d'un rayon, virgule des nombres) est pris dans le contexte « Jetons » : une seule traduction. `langue.phrase` remplit `%1`, `%2` comme `Jetons.phrase`.
- **Valeurs rangées en base, jamais traduites** : rayons, genres, familles, `SOUS_TITRE_RADIO`, clés de stations, codes de règles, « Sauvegarde Mire » (nom de dossier). Leur nom affiché passe par `categories.nom_affiche`, `genres.nom_affiche` ou `liste_affichee`, `familles.nom_de`. `filtresPossibles` rend « genres » (valeurs) et « genresDits » (noms), dans le même ordre.
- **Phrase des playlists par règles** : un seul modèle à trous, un trou par critère, découpé pour l'écran. Une langue peut changer l'ordre des critères ; elle doit les garder tous et finir par un trou.
- **Essais** : `test_textes_python.py` (texte hors de `tr`, `tr` au chargement d'un module, `%n` sans nombre ; exceptions justifiées dans `RIEN_A_TRADUIRE`) ; `test_langue.py` joue dates, playlists, genres, stations et albums dans la fausse langue.
- **Écarts voulus en français** : « 1er mars » au lieu de « 1 mars » ; « 2 titres sur 2 » et « 3 changements repris » au lieu de « titre(s) », « changement(s) ».
- **Livraison 4, à savoir** : heures « %H:%M » de `moments.py` et `synchro.py`, horloge de 12 h (`temps.heure_dite`, `Jetons.heureDite`), noms de rayons traduits à interdire pour une nouvelle catégorie, minuscule forcée de `PageChaines.qml` (l'allemand garde ses majuscules).
- **Piège des captures** : le nom du morceau de fond du Guide paraît ou non selon l'instant ; ce n'est pas un écart.
- **Corrections de débordement (accord de Cédric, 2026-12-24)** : allongés d'un tiers, les textes de Python débordaient en 22 endroits. Page Chaînes : le nom d'une chaîne passe sur deux lignes en Bureau aussi (visible en français : « Science-fiction et fantastique » n'est plus coupé). Frise : le nom d'un mois trop long rétrécit. `TOLERES` accueille, avec son accord, « Souvenirs mêlés » et les suites de vidéos courtes, coupés par la durée de leur case comme tout programme. Planche : `etudes/langues_debordements/livraison_3.png` (hors git).
- **Vérifié** (Windows) : suite entière, 95 essais sur 95 ; 258 captures en français avant et après, sans autre écart que la date proposée pour une playlist (elle suit maintenant l'horloge de Mire), le numéro de version et ce qui bouge seul. **NON vérifié** : appli compilée, Mac, Linux, vraie base, télécommande sur un vrai téléphone.
- **Limites** : un mot seul, en minuscules et sans accent, échappe à `test_textes_python.py`. Repéré en passant, déjà là avant : en petite fenêtre avec une catégorie de plus, « … existe déjà. » s'affiche sous le bas de la colonne, il faut la molette pour le lire.

## Multilingue, livraison 4 : l'anglais (2026-12-24, fusionnée dans `main` avec l'accord de Cédric, non publiée ; version 0.91.0)

- **Contenu** : `mire_en.ts` traduit en entier (1 400 textes), entrée « Langue » en tête des Réglages, choix à la première étape du réglage de départ, changement sans relancer.
- **Mots de Mire** (validés par Cédric, ne pas retraduire) : The Guide, Movie Night, Midnight Movie, Bottom of the Drawer, On This Day, Kids, Weeknight, Nonstop Shows, Short Takes, On Repeat, Now Playing, On air, To Sort, test card, Couch / Desktop. « Mire » reste « Mire ».
- **`mire/choix_langue.py`** : `au_lancement` (réglage « auto », « fr » ou « en ») et `ChoixLangue`, donné au QML sous le nom `langues`. **Une Mire déjà installée (`mire.sqlite` présent, réglage jamais écrit) reste en français** ; une neuve prend la langue du système, ou l'anglais si Mire ne la parle pas. Le choix est écrit dès le premier lancement.
- **Propre au poste** : ni synchronisé, ni repris d'une sauvegarde (`sauvegarde_base._avec_la_langue_du_poste`).
- **Changement à chaud** : `langue.charger` remplace le traducteur, `Bibliotheque.changer_de_langue` redit les titres datés et les vues SQL puis suit le chemin d'un changement de profil, enfin `retranslate`. **Une liaison QML qui ne lit qu'une fonction Python rendant du texte ne se relit pas seule : y lire `langues.code`** (exemple : `PageAccueil.jourDit`).
- **Région** : l'anglais suit les formats du système (« 8:50 PM, December 22 » ou « 20:50, 22 December »), par `langue.region()` côté Python et `Jetons.douzeHeures` côté QML. À l'heure pile « 7 PM ». Les cadrans disent « 9:07 », sans AM ni PM. Le français ne dépend pas de la région.
- **Noms réservés** : une catégorie ne peut porter le nom d'un rayon dans aucune langue livrée.
- **Ajouter ou changer un texte** : écrire le français dans le code, `python outils/langues.py`, traduire dans `mire_en.ts`, relancer l'outil. Il rend 1 tant qu'un texte manque ou perd un trou ; `test_langue.py` aussi.
- **Essais** : `test_choix_langue.py` (lancement, région, restauration, deux postes en deux langues) ; `test_langue_a_chaud.py` (une Mire passée du français à l'anglais montre les mêmes textes qu'une Mire lancée en anglais, écran par écran) ; `test_debordements.py --langue en`. `tout.py` impose le français, les machines de la CI étant en anglais.
- **Page Playlists avec une playlist ouverte** (scène « Playlists, par règles », accord de Cédric du 2026-12-24) : le champ dit « Nouvelle playlist », et le bouton « Créer une playlist par règles » passe sur deux lignes quand sa colonne est trop étroite (`Bouton.surDeuxLignes`, à poser avec `largeurMax`). Le français et l'anglais y tiennent sur une ligne.
- **Canapé** : douze entrées dépassent dans les Réglages, « À propos » passe sous le bas de la liste (maquette validée) ; `test_places_ecran.py` contrôle que la télécommande y mène et la montre en entier.
- **Vérifié** (Windows, écran factice) : 97 essais sur 97 ; aucun débordement en anglais (12 710 textes) ; captures en français inchangées hors de la ligne « Langue ». **NON vérifié** : appli compilée, Mac, Linux, vraie bibliothèque, lecteur d'écran, relecture par un anglophone.
- **Limites** : Windows donne ses noms de sorties audio dans sa langue.

## Multilingue, livraison 5 : fiches, son et sous-titres (2026-12-25, fusionnée dans `main`, ni poussée ni publiée ; version 0.92.0)

- **Trois réglages, « Comme Mire » par défaut** (maquettes validées, `etudes/maquette_langues_5_*.png`) : `langue_fiches` (page Langue), `langue_son` (Lecture), `st_langue` (Sous-titres). `langue.resolue` traduit « mire » en langue de l'interface. Une valeur déjà réglée à la main est gardée ; une Mire en français lit comme avant.
- **`langue_fiches` est propre au poste**, comme `langue` : une sauvegarde reprise ne la change pas.
- **Révision 8 de la base** : colonne `fiche_langue`, la langue de chaque fiche (« fr » pour toutes celles d'avant). Une Mire d'avant la 0.92.0 refuse la base. Prochain changement de schéma : numéro 9. **Tout code qui recopie une fiche d'une ligne à l'autre doit recopier `fiche_langue`.**
- **Changement de langue des fiches** (`Fiches.suivre_la_langue`) : les fiches trouvées ou choisies se redemandent par leur numéro, l'ancienne reste affichée en attendant, et une reprise interrompue finit au lancement suivant. **Les titres introuvables ne sont pas redemandés** : 791 films chez Cédric, une dizaine de demandes chacun.
- **Recherche** (`chercher_partout`) : langue des fiches, puis français et anglais, celles des noms de fichiers. La comparaison se fait sur le titre rendu par TMDB, qui est dans la langue demandée.
- **Jaquettes** : `348.jpg` en français, `348_en.jpg` en anglais. Sous le même nom, l'écran garderait l'ancienne en mémoire.
- **`mire/langues_pistes.py`** : codes des pistes, options de mpv, et « la langue du spectateur » : celle voulue pour le son, ou celle de Mire si le son est laissé au fichier. Les sous-titres s'affichent quand le son est dans une autre ; le libellé « Si le son n'est pas en … » la nomme.
- **Ajouter une langue** : aussi une ligne dans `fiches.CODES_TMDB` et dans `langues_pistes.POUR_MPV` (deux essais le réclament).
- **Essais** : `test_langue_des_fiches.py` (faux TMDB bilingue sur le poste), `test_langues_pistes.py`.
- **Vérifié** (Windows, écran factice) : copie de la vraie base passée en révision 8, 15 859 titres intacts, 990 fiches à redemander en anglais, aucune en français ; aucun débordement. **NON vérifié** : le vrai TMDB en anglais, une vraie lecture à plusieurs pistes, appli compilée, Mac, Linux.
- **`test_page_telephone.py` est instable sous charge**, avant cette livraison déjà : `main` c7d1a7b échoue aussi, processeur occupé (« doigt levé : un seul saut », obtenu vide). Un contrôle sur 47 lâche, pas toujours le même. Seul sur le poste, il passe. À réparer : délais trop serrés, pas la page.
- **Limites** : le nom d'une série vient de ses fichiers, il ne se traduit pas ; les jaquettes de l'autre langue restent sur le disque.

## Multilingue, livraison 6 : téléphone, installeur, annonce, README (2026-12-25, fusionnée dans `main` avec l'accord de Cédric ; version 0.93.0)

- **Textes et maquettes validés** : `etudes/LANGUES_6_TEXTES.md`, `etudes/maquette_langues_6_telephone_*.png`.
- **Page du téléphone** : elle reste écrite en français dans `page.html`. Ses textes sont relevés dans `mire/telephone_textes.py` (`QT_TRANSLATE_NOOP`, contexte « telephone »), d'où `outils/langues.py` les prend. `telephone_textes.page` y pose les traductions en JSON et la langue. Dans le script, tout texte passe par `dire('...', valeurs)`. **Un texte de plus : dans la page ET dans la liste**, `test_langue_telephone.py` compare les deux.
- **Changement de langue** : `/api/etat` porte « langue » ; une page ouverte se recharge, sauf pendant une lecture sur le téléphone (elle attend la fin).
- **Rayons** : `partage.rayons` envoie « nom » (la valeur en base, qui sert de clé) et « libelle » (ce qui se lit).
- **Installeur** : langue de Windows, anglais par défaut, sans question ; une mise à jour garde la langue de la première installation. Textes dans `[CustomMessages]` de `build.yml` ; `outils/associations.py` y prend les noms montrés par Windows (« Ouvrir avec », colonne « Type »).
- **Annonce** : champ `notes_en` au lancement du workflow, `notes_langues` dans `version.json`. `notes` reste en français : les Mire d'avant la 0.93.0 ne lisent qu'elle. Sans traduction, « A new version is available. ». La page de la release porte les deux phrases.
- **README publics** : `depot_public/`, à copier à la main dans `mire-releases` avec l'accord de Cédric, seulement avec la première version publiée qui parle anglais.
- **Serveur Docker** : `MIRE_LANGUE` dans `docker-compose.yml`, faute d'écran où choisir.
- **Ajouter une langue** : aussi une ligne dans `[Languages]` et les cinq `[CustomMessages]` de `build.yml`, et un champ `notes_xx`.
- **Vérifié** : page dans un vrai navigateur à 360 points de large, script de l'installeur compilé sur le poste autour d'un faux programme (jamais lancé), annonce à l'écran. **NON vérifié** : installeur réel dans les deux langues, workflow (`gh workflow run`), vrai téléphone, vrai Mac (version minimale et chemin de l'avertissement écrits dans les README).
- **Limites** : les types de fichiers montrés par le Mac et les README du dépôt privé et du serveur restent en français.

## Multilingue, livraison 7 : allemand (2026-12-25, fusionnée dans `main` avec l'accord de Cédric ; version 0.94.0)

- **Textes et maquettes validés** : `etudes/LANGUES_7_TEXTES.md`, `etudes/maquette_langues_7_*.png`. L'allemand vouvoie (« Sie »). L'espagnol suit, dans une livraison à part, et tutoiera.
- **Vocabulaire allemand** : rayon = Bereich, chaîne = Sender, Guide = das Programm, fiche = Infos, saga = Filmreihe, poste = Gerät (« Computer » vu du téléphone), étiquette = Schlagwort, à suivre = Danach (« Als Nächstes » est coupé sur le téléphone), modes Schreibtisch et Sofa.
- **Séries** : `noms.MOT_SAISON` et `noms.MOT_EPISODE` portent les mots des quatre langues (Staffel, Folge, Temporada, Episodio, Capítulo), compris quelle que soit la langue de Mire. `episodes.py` s'en sert aussi. Ne pas récrire ces mots ailleurs.
- **Tri** : `tri._ARTICLES_DE_LA_LANGUE` : « der, die, das, ein, eine » ne sont ignorés que si Mire est en allemand, sinon « Die Hard » irait à H.
- **Phrase des playlists par règles** : en allemand, des couples « Genre beliebig », « Dauer unter 30 Min. » plutôt qu'une phrase accordée.
- **Installeur et annonce** : une langue de plus dans `[Languages]` et `[CustomMessages]`, champ `notes_de`. GitHub accepte 25 champs par lancement depuis décembre 2025 (10 avant).
- **Ajouter une langue** : `langue.LANGUES`, `fiches.CODES_TMDB`, `langues_pistes.POUR_MPV`, `tri._ARTICLES_DE_LA_LANGUE`, `build.yml` (trois endroits), `RIEN_A_TRADUIRE` de `test_textes_python.py`, puis `outils/langues.py`. `test_langue_telephone.py` passe seul dans chaque langue livrée ; `test_debordements.py --langue xx` se lance à la main.
- **Limites** : aucun relecteur de langue maternelle. Les titres de chapitres allemands (« Vorspann ») ne signalent pas un générique ; il est trouvé par le son.

## Multilingue, livraison 8 : espagnol (2026-12-25, fusionnée dans `main` avec l'accord de Cédric ; version 0.95.0)

- **Espagnol d'Espagne**, tutoiement (« tú »), « equipo » pour le poste, « móvil » pour le téléphone. « Mire » est au féminin (la aplicación). Textes et maquettes validés avec ceux de l'allemand.
- **Vocabulaire** : rayon = sección, chaîne = canal, Guide = la guía, fiche = ficha, saga = saga, étiquette = etiqueta, à suivre = Después, Fin des programmes = despedida y cierre, modes Escritorio et Sofá.
- **Tri** : « el, los, las, una » ignorés seulement si Mire est en espagnol (« la » et « un » le sont déjà par le français).
- **Installeur et annonce** : `Languages\Spanish.isl`, champ `notes_es` (11 champs sur 25).
- **Réglages** : `LigneReglage` passe les valeurs sous le libellé quand il lui resterait moins de 10 `u` (`Choix.largeurNaturelle`). Sans cela, « Langue du son » avec une valeur par langue recouvrait son libellé.
- **Limites** : aucun relecteur de langue maternelle. « Mire » veut aussi dire « regardez » en espagnol. Une seule version, celle d'Espagne, sert aussi l'Amérique latine.

## Faire connaître Mire : ordre validé et marche à suivre

État au 2026-12-24 : vidéo validée, maquette de l'Atelier validée, adresse choisie, **rien en ligne**. Chaque mise en ligne se redemande à Cédric.

1. **Site Icare & Dédale, pas avant que la mise en ligne automatique du 30/12 soit passée** (lire d'abord `IcareEtDedale/docs/REPRISE_SITE.md` et `outils/mettre_en_ligne.py`, qui refuse tout changement non prévu : il faudra déployer Mire puis vérifier que les envois des 07/01 et 21/01 passent encore) :
   - copier `etudes/site_mire/estampe/lieu-theatre.png` dans `site/gravures/sources/`, puis `python outils/preparer_gravures.py lieu-theatre` ;
   - dans `page_atelier()` de `outils/construire_site.py` : le lieu « II. Le théâtre » (texte exact dans `etudes/site_mire/estampe/fabriquer_maquette.py`), RamWatch en III et `lieu-gauche` ; description de la page Atelier à compléter ;
   - servir `etudes/site_mire/maquette_video/` sous `/mire/`, l'ajouter au plan du site ; relire la page Confidentialité du site, qui parle de toutes les applications (Mire interroge TMDB, GitHub et Radio Browser) ;
   - contrôler `icareetdedale.fr/mire` et `/mire/#demo`, puis faire pointer la page GitHub vers la nouvelle adresse.
2. **YouTube** (@icareetdedale) : `etudes/video_mire/MIRE_demo.mp4`.
3. **Instagram et TikTok** : `etudes/video_mire/MIRE_demo_verticale.mp4` (accroche A, validée), puis la vidéo de 31 ans (accroche B) en second Reel. Un Reel par semaine au plus, le prochain est déjà prévu le 29/12.
4. **Korben** : `etudes/MESSAGE_KORBEN.md`, envoyé par Cédric, en dernier. Puis nas-forum.com.

## Audit de Neon sur la 0.95.0 : ce qui a été vérifié et corrigé (0.95.1, 2026-12-25)

Rapports : `etudes/AUDIT_DETAILLE_0.95.0.md` (D) et `etudes/AUDIT_PLATEFORMES_0.95.0.md` (P). Chaque constat a été repris dans le code avant d'être corrigé.

- **Fiches (D-B2)** : une réponse 404 de TMDB ne passe plus pour une panne du réseau ; la file continue (`fiches._conclure_sans_reponse`). Une fiche choisie dont TMDB a retiré la page est gardée.
- **Restauration sur un autre poste (D-I3)** : seules les images absentes d'ici sont refaites, par le numéro TMDB déjà connu (`sauvegarde_base._oublier_images_absentes`). Celles posées près des vidéos ne bougent pas.
- **Partages Windows** : `net view` se lisait mot à mot en français et en anglais, donc rien en allemand ni en espagnol. Remplacé par `NetShareEnum`, sans texte à lire (`reseau._partages_windows`). Même liste que l'ancien sur le NAS.
- **Mac (P)** : réveil du NAS depuis une adresse `smb://`, « Réduire les animations », alerte quand Mire ne peut pas s'ouvrir, ctrl M et ctrl ⌘ F au lieu de ⌘M (range la fenêtre) et F11 (montre le bureau), textes qui nommaient Windows.
- **Paquet Mac (D-B1, P)** : `outils/paquet_mac.py` arrête la compilation si une bibliothèque reste liée à Homebrew, et joint `LICENCES.txt` et `LGPL-2.1.txt` ; l'essai de lancement se fait sans Homebrew et bloque. Une licence GPL trouvée n'arrête rien : elle s'affiche en avertissement, **à lire dans le journal de la première compilation**.
- **Vitesse (D-I4, I5)** : ouvrir Films ne compose plus les stations de musique ; les titres liés d'une fiche passent de 39 à 8 ms sur 92 000 titres, mêmes réponses qu'avant ; la page d'un titre fermée ne se relit plus à chaque fiche reçue.
- **Langue à chaud (D-I6)** : messages de `fiches.etat()` et de la télécommande écrits à la lecture (on garde la fonction, pas le texte) ; `langue.BASCULE` empêche la page du téléphone d'être prise à cheval sur deux langues.
- **Divers** : une règle « bonus de ce film » suit le film renommé (`deplacer_references`) ; bandeau du téléphone au-dessus des rayons ; ombrages de mpv hors de `/tmp` partagé sous Linux ; actions de `libmpv.yml` figées ; `.dockerignore`, sans lequel une image Docker aurait emporté `cle_tmdb.txt`.

**Écarté, mesure à l'appui** : `genres.nom_affiche` à une seule traduction, émissions des chaînes gardées en mémoire, tri par SQLite dans `chemin_connu` (D-C1, C2). Écrits, mesurés sur 92 000 titres, retirés : l'écart restait dans le bruit. Ne pas les reproposer sans nouvelle mesure.
**Écarté** : consigne macOS 15 et « puce Apple » (déjà dans les README publics) ; `hote` dans `PageSansFiche.qml` (rien ne casse) ; découpage des gros fichiers (au fil des retouches).
**Reste** : ouverture à froid par le Finder (l'animation joue quand même : il faut un Mac pour le régler) ; `arp`, `XDG_DATA_HOME`, `mire.desktop`, Wayland, glibc plus ancienne (quand Linux sera diffusé) ; conteneur non essayé, qui tourne en root ; échelles 125 et 150 % à voir sur un vrai écran.

**Vérifié** : 101 essais joués ; deux ont échoué pendant que la machine était saturée (`test_depuis_le_debut`, `test_fiche_sans_affiche`), puis sont passés joués seuls, le premier aussi bien sur la 0.95.0 que sur la 0.95.1. Partages relevés sur le NAS. **NON vérifié** : tout ce qui concerne le Mac et Linux (écrit et essayé ici avec un système joué), les nouvelles étapes de `build.yml`, l'installeur 0.95.1.

**Quatre changements d'écran** : validés le 2026-12-25, codés dans la 0.96.0 (ci-dessous).

## Playlists, mise à jour et repères de défilement (0.96.0, 2026-12-25, maquettes validées par Cédric)

Suite des constats D-I1, I2, C3, C4. Images : `etudes/maquette_0.96.0_*.png`.

- **Colonne des playlists** (`PagePlaylists.qml`) : la liste défile (`defileColonne`), la création (`creation`) la suit tant que tout tient, puis reste en bas. Une playlist créée hors de vue est ramenée à l'écran (`montrerLaChoisie`).
- **À l'ouverture de la page**, la première playlist s'ouvre, ou les extraits s'il n'y a qu'eux. Après une suppression, on revient à « Choisissez une playlist ».
- **Annonce d'une version** : en Canapé elle prend la télécommande comme `Decouverte.qml` (Retour la ferme), dans la zone que le téléviseur ne rogne pas et au-dessus de la barre de musique. **Mise à jour obligatoire** : le premier bouton du voile a le focus, au Bureau aussi. L'ordre est dans `Principal.rendreFocusALaPage` : voile, puis annonce, puis le reste.
- **Repères** (`FondusVerticaux`) sur la grille des Chaînes et sur le sommaire des Réglages.
- **`Navigation.montrerEntier`** ne défile plus au-delà de la fin : après la dernière ligne d'une zone, il fallait appuyer deux fois sur Bas.
- **Tour de départ** : le choix de la langue est borné en largeur ; rien ne se voit avec quatre langues.
- **Écart avec la maquette** : au Bureau, 1,5 `u` de marge sous les boutons de création, qui touchaient le bord.
- **Essai** : `test_telecommande_annonces.py` (deux Mire en même temps, `MIRE_ESSAI_ETAT`). **NON vérifié** : vraie télécommande, vrai téléviseur.

### Première compilation Mac avec les nouveaux contrôles (2026-12-25)

- **Vérifié sur la machine de GitHub** (exécution 51778325593, code `84a37fd`) : 325 fichiers contrôlés, aucun lien hors du paquet ; Mire s'ouvre sans Homebrew ; `LICENCES.txt` écrit, 30 bibliothèques.
- **Bloquée une heure, puis arrêtée** : l'étape « Contrôler le journal de plantage » lançait `MIRE_PLANTER=1` sans `MIRE_ESSAI=1`. L'appli compilée ignore alors les leviers d'essai et reste ouverte. Corrigé, attente bornée à une minute, et `test_paquet_mac.py` refuse désormais cet oubli dans `build.yml`.
- **libfribidi** signalée GPL par Homebrew : la bibliothèque est LGPL-2.1-or-later, seuls des fichiers de `bin/`, non livrés, sont GPL (sources 1.0.18). Exception dans `LICENCES_PROPRES`.
- **Relancée après correction** (exécution 51831353083, code `bf74bf0`) : tout passe, `plantage.log` se remplit, `.dmg` produit (85 Mo, gardé jusqu'au 28/12). **NON vérifié** : ouverture de ce `.dmg` sur un vrai Mac.
- **Vu, non traité** : sur la machine Mac, « mpv n'a pas pu être arrêté proprement (délai dépassé) » à la fermeture. À regarder sur un vrai Mac.

### Publication de la 0.96.0 : premier essai arrêté par Linux (2026-12-25)

- Exécution 51838071368 : Windows et Mac compilés, 2 essais en échec sous Linux, rien de publié. L'appli était juste : depuis la 0.95.1, la page Réglages n'offre pas les partages sous Linux, et `test_depart_reseau` et `test_clics_traversants` y cherchaient encore leurs boutons.
- Corrigé dans les essais seulement ; un cas contrôle maintenant l'absence de ces boutons sous Linux.
- **À retenir** : `Qt.platform.os` ne se simule pas ; `FAUX_SYSTEME` ne trompe que le tour de départ. Une rubrique propre à un système se contrôle sur une copie du code où sa condition est forcée, avant de publier.
- **Vu, non traité** : la page Réglages garde sa position de défilement en passant d'une section à l'autre.
- **Publiée le 2026-12-25** (exécution 51842022357, code `e6ce22c`) : v0.96.0 visible, `version.json` à jour, empreinte de l'installeur identique. Dernière version publiée avant elle : 0.90.0.

## Réglages : chaque section s'ouvre à son début (0.96.1, 2026-12-26)

- Les 12 sections partagent une seule zone qui défile ; la suivante gardait la hauteur de la précédente. `PageReglages.onSectionChanged` remet la zone en haut et coupe l'élan d'un glissé.
- **Essai** : `test_sections_reglages.py`, au clic et à Entrée ; sur la 0.96.0 il échoue pour 8 sections sur 12.

## Sortir du plein écran sans connaître F11 (0.97.0, 2026-12-26, maquette validée par Cédric)

Image : `etudes/maquette_0.97.0_plein_ecran.png`.

- **Bouton** à droite du bouton Bureau/Canapé (`BarreOutils.qml`), donc sur toutes les pages. Pictogramme `quitter_plein_ecran` et libellé inversé en plein écran, dans le lecteur vidéo aussi (`Principal.enPleinEcran`).
- **Échap au Bureau**, hors lecture : traité par `Keys` sur `scene`, tout en bas de la remontée des touches, donc seulement si aucun panneau, champ ou raccourci ne l'a pris. **Ne pas en faire un `Shortcut`** : il passerait devant les panneaux qui lisent Échap par `Keys`, et deux `Shortcut` actifs sur la même touche s'annulent.
- **En Canapé**, Échap reste la touche Retour ; le bouton s'atteint par Droite depuis « Bureau ».
- **Trouvé en route** : au Bureau, le Guide et le panneau des radios, refermés, gardaient le clavier alors qu'ils étaient cachés. `rendreFocusALaPage` rend maintenant les touches à la scène.
- **Bulles** : celles des deux boutons passaient sous « Ajouter un dossier » (`z: 1` sur la barre d'outils).
- **Auteur** : « Créé par C. Monna » dans « À propos », au-dessus de l'éditeur, qui ne change pas (demande de Cédric, qui sait que cela relie ce nom au pseudonyme GitHub). **Nulle part ailleurs** : ni README, ni message de commit, ni installeur.
- **Essai** : `test_plein_ecran.py` (Bureau et Canapé en même temps). **NON vérifié** : vrai plein écran sous Windows et sur Mac avec ce bouton (essai sans fenêtre visible).

## Trois audits de la 0.96.1 (2026-12-26) : à trier par Cédric

Rapports dans `etudes/` : `AUDIT_CODE_0.96.1.md`, `AUDIT_ERGONOMIE_0.96.1.md`, `AUDIT_ESTHETIQUE_0.96.1.md`. Les numéros se répètent d'un rapport à l'autre : toujours dire lequel. **Lot 1 corrigé en 0.97.1 ; lots 2, 3, 4 et une partie du 5 réunis en 0.98.0** (sections ci-dessous). **Reste du lot 5, maquettes prêtes, à décider par Cédric** : P2, P3, I7 de l'esthétique (`etudes/maquette_lot5_*.png`). Lots :

1. **Impasses et pertes de données**, sans choix à faire. Ergonomie B1, B2, B3, I2, I3, I6, I10, I15 ; code I1, I5.
2. **Solidité**, sans choix à faire. Code I2, I3, I4, I6, I7, I8, I9, I10, C1 à C4, C7, C9.
3. **Finitions**, sans choix à faire. Esthétique I1, I3, I5, I6, C2, C3, C8, C10 ; ergonomie I1, I4, I5, I7, I12, I13.
4. **À maquetter d'abord**. Code B1 (bibliothèque abîmée : message et reprise d'une sauvegarde) ; ergonomie I8, I9, I11, I14 ; esthétique I2, I9.
5. **Plus tard, en maquette**. Esthétique P1 (en-tête qui se retire en Canapé), P2 (une seule forme d'annonce), P3 (Réglages en régie), I4, I7, I8.

Relu dans le code avant de le retenir : code B1, I1, I5. Le reste est à reproduire avant d'être corrigé.

## Impasses et pertes de données (0.97.1, 2026-12-26, lot 1 des audits de la 0.96.1)

- **Sources qui se croisent** (code I5) : `appli/mire/sources.py` dit quels titres appartiennent à une source. « Films HD » n'est pas sous « Films » ; « Films/Enfants » donné à part garde les siens, `relever` n'y entre plus depuis « Films ». **Ne plus chercher les titres d'une source par un simple début de chemin.**
- **Un titre qui change de source garde son historique** : `suivi_fichiers.reprendre_les_memes` reconnaît le même fichier sous l'autre écriture (`/` ou `\`). Vaut quand on donne « Films/Enfants » après « Films » (il prend le rayon de la nouvelle source) et quand on la retire (« Films » le reprend). Les doubles rangés par une ancienne version s'en vont au premier parcours complet.
- **Sauvegarde manuelle** (code I1) : écrite à côté, contrôlée, puis mise à la place (`sauvegarde.copier_et_controler`). L'ancienne reste intacte si la clé USB est retirée. Pas fait : la copie reste sur le fil de l'interface.
- **Retirer un profil** (ergonomie I10) : second appui. La phrase est sous la ligne : dans le bouton, elle prenait en Canapé la place du prénom. Pas de second appui pour le profil en cours, qui ne perd rien.
- **Playlists** (B1, I15) : la liste vide ne prend plus les clics de la mire de service ; le message d'une playlist vide est sous ses boutons.
- **Cartouche en Canapé** (B2) : Retour sur le champ vide ou sur le nom proposé intact renonce. Une touche tenue s'arrête au champ vide.
- **Recherche** (B3, I6) : « Recherche » mène au champ, dans les deux modes, texte choisi. En Canapé, le champ est entre la colonne et le bouton « Bureau » ; Bas descend dans la page, Retour sur le champ vide rend la colonne.
- **Accueil en Canapé** (I2) : `PageAccueil.rangeeARendre` retrouve la rangée et la carte quittées (par son chemin, la rangée ayant pu changer), et la page défile jusqu'à elle.
- **Échap au Bureau, dans le lecteur** (I3) : ferme d'abord « Image et son » ou « À suivre » ; `arreterLecture` les referme.
- **Essais** : `test_sources_voisines.py`, `test_impasses.py`, un cas de plus dans `test_ecritures_sures.py`. Chacun échouait avant la correction. Suite complète : 106 conformes sur 106.
- **NON vérifié** : vraie télécommande et téléviseur, vraie vidéo pour Échap et le retour sur l'accueil (essais sans fenêtre visible), vrai NAS avec deux sources l'une dans l'autre.
- **Reste, hors lots** : ergonomie C5 (même défaut de Retour dans « Nouvelle playlist » et « + Catégorie »).

## Quatre lots réunis (0.98.0, 2026-12-26, réunion demandée par Cédric)

Lots 2 à 5 des audits de la 0.96.1, codés chacun sur sa branche, puis réunis par `reunion-0.98`.

- **Réunion** : le seul conflit de fond était `suivi_fichiers.relever`. Une source donnée à part et une jonction de Windows y sont écartées ensemble, avant de suivre la jonction. Dans `PageRayon.qml`, la place du contour vient du lot 3 et le calage de la grille du lot 5.
- **Vérifié** : suite complète sur les quatre lots réunis (`--de-front 4 --tout-jouer`), 114 conformes sur 114, dont `test_langue_des_fiches` au second passage. Captures regardées sur les lots réunis : rayon en Canapé (première et deuxième rangée), panneau des radios, « Qui regarde ? », message en bas de page, raccourcis, Guide, À propos.
- **Deux essais instables** : `test_clics_traversants` (jusqu'à douze Mire à la fois, 170 s au plus chacune) et `test_langue_a_chaud` échouent parfois quand le poste est chargé, sur la 0.97.1 aussi. Les rejouer seuls avant d'accuser le code. Cause du blocage du premier non trouvée (figé dans un `QTest.mouseRelease`).

### Solidité (lot 2)

- **Files de fond** (code I2) : une erreur imprévue n'arrête plus ni les fiches ni la sonde ; le titre est abandonné sans rien noter en base, et repris plus tard. **Jaquette non reçue** (I7) : la fiche est rangée sans date (`fiche_le = 0`), donc redemandée.
- **Fermeture** (I4) : réglages et base enregistrés dès que la fenêtre se cache, puis arrêt forcé au bout de 3 s, depuis un fil à part, si mpv bloque.
- **Jonctions** (I6) : `relever` les suit si elles mènent hors de la source, une fois par cible. Celles que Windows interdit de lire (« Ma musique ») ne rendent pas le relevé incomplet.
- **Réseau** (I3) : `http.client.HTTPException` rattrapée dans `maj.py` et `radios.py`. Elle n'hérite pas d'`OSError` : à penser pour tout nouvel appel.
- **Télécommande** (I8, C3, C4, C7) : l'adresse est revue toutes les 30 s et à l'ouverture des Réglages ; appairage refusé depuis une page d'un autre site (`Origin`), sans compter un essai.
- **Écriture impossible** (I9, C1) : `BaseSurveillee` couvre toute écriture en base, le bandeau le dit une fois par séance ; un dossier de données protégé se dit au lancement, avant d'attendre une autre Mire.
- **Synchronisation** (C2) : nombres bornés des deux côtés. **Ombrage** (C9) : si le disque refuse, l'image reste telle quelle.
- **Essais** (I10) : `essais/petite_video.py` fabrique ses vidéos ; `tout.py --tout-jouer`, employé par `build.yml`, compte un essai passé comme un échec.
- **NON vérifié** : `build.yml` sur GitHub, vraie sortie son bloquée, vrai changement de Wi-Fi avec un téléphone.

### Finitions (lot 3)

- **Un seul voile** : `Jetons.voile`. **Contour des cartes** : `Jetons.placeDuContour(cote)` donne la place à laisser au bord d'une liste qui rogne. **Flèches de côté** : `NomDeTouche.qml`, « ← → » manquant aux polices de Mire.
- **Clavier sous un panneau** : `appli.enabled` dépend de `voileSurTout` et du panneau des radios. La fiche F1 prend elle-même le clavier et avale les touches. Au Bureau, un panneau refermé rend le clavier à `dernierSurLaPage` ; en Canapé, `rendreFocusALaPage` reste la règle.
- **Lecteur au Bureau** : la barre effacée rend le clavier ; Tab la ramène sur le bouton quitté. **Ctrl + F** mène à la recherche ; Droite, dans la colonne, entre dans la page.
- **Mire de départ, étape 2** : le focus est sur « Choisir le dossier des films » tant qu'il n'y en a pas. « OK, OK, OK traverse le tour » ne vaut plus.
- **Recherche** : ni accents ni casse. Toute nouvelle requête passe par `recherche.porte()` et `recherche.parametres()` (LIKE trie, Python confirme). Un film trouvé ouvre sa page. **Limites** : sur 92 000 titres, « si » passe de 146 à 305 ms ; les accents rares (ğ, ť) ne se trouvent que tapés.
- **Série** : un épisode à peine essayé se repropose, au lieu du suivant ; une série dont rien n'est vu n'entre pas dans « Reprendre » avant 30 s.
- **Essais** : `test_finitions.py`, `test_clavier_seul.py`. **NON vérifié** : vraie télécommande, vrai téléphone, lecteur d'écran, Mac, Linux.

### Bibliothèque abîmée, gestes à la souris, messages (lot 4)
- **Bibliothèque abîmée** (code B1) : `appli/mire/secours.py` et `qml/BibliothequeAbimee.qml`. `lancer.relier_ou_secourir` rattrape SQLITE_CORRUPT et SQLITE_NOTADB seulement : une base verrouillée ou un disque plein ne sont pas une base abîmée. L'écran se pose dans la fenêtre née avant l'interface. Proposée : la sauvegarde la plus récente que cette version sait lire. L'ancien fichier va dans `sauvegardes/bibliotheque-abimee-AAAA-MM-JJ.sqlite`, jamais écrasé ni effacé. La croix vaut « Quitter » ; Retour ne fait rien.
- **Guide** (ergonomie I8) : au Bureau, « Retour » et deux chevrons autour du compteur. **Lecteur** (I9) : sur une chaîne, touches CH à la place de Précédent et Suivant (la version en lettres a été écartée).
- **À propos** (I14, C2) : version remise à plus tard, bouton « Raccourcis ». **Profil enfant** (I11) : une phrase quand aucun rayon n'est choisi.
- **Messages** (esthétique I2) : en bas à gauche de la page, au-dessus de la barre de musique et de « Marqué comme vu », et avant l'annonce d'une version ; en haut et centrés pendant une vidéo. **Mise à jour obligatoire** : `MireService`, état « calme », `marque: true`.
- **Essais** : `test_bibliotheque_abimee.py` (17 contrôles), `test_messages_et_souris.py` (26).
- **NON vérifié** : vraie souris, vraie télécommande, téléviseur ; touches CH sur une vraie vidéo ; Mac et Linux ; message d'échec quand le disque refuse la remise en état.

### En-tête qui s'efface et « Qui regarde ? » (lot 5, P1 et C5, 2026-12-26, maquettes validées par Cédric)


- **En-tête** (`PageRayon.enTeteRetire`) : en Canapé, dans un rayon, le titre, les boutons, les onglets et les filtres s'effacent dès que la carte choisie quitte la première rangée. Au Bureau, dans une série, une saga ou un album ouverts, rien ne change. Le champ de recherche ne bouge pas ; la barre d'outils dit « Films · 37 D » (en frise, l'année).
- **Pas dès la première rangée**, comme le proposait l'audit : les filtres disparaîtraient en entrant dans la page.
- **Retour** remonte d'abord en haut du rayon, puis mène à la colonne (`remonterEnHaut`).
- **La grille se cale elle-même** (`grilleTitres.caler`). Ne pas revenir à `ApplyRange` : changer son étendue pendant un déplacement l'annule, la grille reste une rangée en arrière.
- **Les rangées se comptent depuis `originY`** (plus la hauteur de l'en-tête de la grille), pas depuis zéro : GridView déplace son origine quand elle se refait, au passage du Bureau au Canapé.
- **Retour d'une série** : le rang choisi n'a pas changé, donc `onCurrentIndexChanged` ne dit rien ; `onSuitLaRangeeChanged` relance le calage.
- **`reglette.utile`, pas `reglette.visible`** : cachée avec la page par une fiche, la réglette rendait sa largeur à la grille, qui se refaisait et repartait du haut au retour.
- **Rang d'un rayon à l'autre** : la grille gardait le rang choisi dans le rayon d'avant (7e série, donc 7e album). En Canapé, chaque rayon s'ouvre à son début.
- **Tout ce qui montre un élément de l'en-tête** passe d'abord par `pageRayon.montrerLeDebut()` (la visite guidée le fait).
- **« Qui regarde ? »** : cases de 14 u au plus, serrées pour tenir à six ; l'heure et le film du soir, l'heure seule dès qu'un profil enfant existe. La ligne a une hauteur fixe : les cases ne bougent pas quand le film arrive.
- **Essai** : `test_entete_canape.py`, 37 contrôles. Il écarte nommément une plainte déjà là en 0.97.1 (`Cartouche.qml:256`, boucle de liaison sur `height` au passage Bureau/Canapé) : retirer `PLAINTE_CONNUE` quand elle sera corrigée.
- **NON vérifié** : retour d'une saga (même code que l'album, non joué), vraie télécommande, vrai téléviseur, vraie vidéo, grande bibliothèque.
- **Vu, non traité** : à l'arrivée sur la frise, la liste est descendue de quelques pixels (déjà le cas en 0.97.1).
