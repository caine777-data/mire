# Mire : feuille de route

Arrêtée avec Cédric le 2026-12-13. Décision : **tout ce qui suit est fait avant la première diffusion**
(« on fait tout avant de s'en servir »). L'état détaillé de chaque version reste dans `AGENTS.md`.

## 1. Terminer ce qui est commencé

1. **0.17** : lancer l'appli (QML jamais chargé), écoute réelle d'une série du NAS, les neuf autres essais,
   avancement de l'écoute affiché dans les Réglages.
2. **Build Windows de contrôle** (le dernier date de la 0.4 : rendu SVG, polices, clé TMDB embarquée). Sur accord de Cédric.
3. **Build Mac**, tôt : OpenGL déprécié, recherche des fonctions par WGL à remplacer, `smbutil`, mouvement réduit.

## 2. Évolutions retenues, dans l'ordre

Chaque écran nouveau est maquetté et validé avant d'être codé.

Maquettes validées par Cédric le 2026-12-13 : la frise des vidéos perso (`maquette/index.html`, `?rayon=Vidéos perso`,
`&moment=1`, `&affichage=grille`) pour C1, et la télécommande (`maquette/telephone.html`, `?onglet=chaines|recherche|suite`,
`?appairage`) pour B2 et B3. Non contrôlé : paramètres d'adresse, polices Mire, canapé en 1920 × 1080, thème clair.

| Rang | Lot | Contenu |
|---|---|---|
| 1 | **B1. Tout à la télécommande** | Une règle de focus pour toute l'appli (flèches, Entrée, Retour, Menu) : rail, rayons, fiche, réglages, « Sans fiche », volet Image et son. Télécommandes vues comme un clavier. Manette : à vérifier. HDMI-CEC : écarté. |
| 2 | **C1. Vraie date et « moments »** | Date de tournage lue dans le fichier, sinon dans son nom, sinon date du fichier. Rayon Vidéos perso en frise (année, mois). Clips du même jour de tournage regroupés en un moment, lisible d'une traite. « Ce jour-là » et Souvenirs fondés sur cette date. |
| 3 | **B2. Télécommande sur téléphone** | Serveur local dans Mire, QR code à l'écran, code d'appairage, aucun compte. Page : pavé, lecture, volume, pistes, « Passer le générique », zapping, recherche tapée au téléphone. Point dur : pare-feu Windows au premier lancement. |
| 4 | **C2. Étiquettes libres** | Personnes, lieux, occasions, sur plusieurs vidéos ou un moment. En base, synchronisées, rien d'écrit sur le NAS. Plus tard : lieu tiré du GPS, liste de villes embarquée. |
| 5 | **C3. Playlists par règles** | La phrase de la maquette. Moteur voisin de celui des chaînes ; une playlist par règles peut devenir une chaîne. |
| 6 | **B3. File d'attente et son du soir** | File d'attente alimentée depuis le téléphone. Bouton « Soirée » (dialogues relevés, écarts de volume réduits). |
| 7 | **C4. Extraits** | D'abord virtuels (début et fin marqués, aucun fichier). Export sans réencodage ensuite : vérifier si mpv sait copier un flux, sinon ffmpeg à embarquer (poids, licence). |

## 3. Idées triées par Cédric le 2026-12-13

Retenue, rangée avec les finitions des chaînes :

- **La fin des programmes** : heures d'antenne réglables sur la chaîne Jeunesse (par exemple 8 h à 19 h 30). En dehors, la
  chaîne affiche la mire avec « Fin des programmes, reprise à 8 h ». S'appuie sur la relâche que la grille sait déjà faire
  (Marathon, Soir de semaine) ; le réglage pourra servir à toute chaîne. Pas de verrou ni de code : ce n'est pas un
  contrôle parental, l'enfant qui quitte la chaîne retrouve la bibliothèque.

Non retenues :

- **Le temps que vous avez** : les chaînes Soir de semaine et Formats courts couvrent le besoin. Reste possible plus tard :
  un filtre de durée dans le rayon Films.
- **Bilan de santé de la bibliothèque** : la page « Sans fiche » et le suivi des fichiers disparus en font l'essentiel.
- **A. Ce qui est dit** (non retenue pour l'instant) : sous-titres Whisper en local, traduction, recherche dans les dialogues.

## 4. Mode serveur (première brique faite en 0.33.0 : bibliothèque servie au navigateur, `appli/serveur.py` ; reste : les postes Mire qui lisent la bibliothèque d'un serveur, le conteneur à essayer)

- **Étage 2, serveur léger** : un Mire serveur (Docker sur le NAS ou poste allumé) tient l'index, les fiches, les positions
  et les chaînes, servis en HTTP sur le réseau local ; postes Mire clients, page web pour téléphone et tablette ; lecture
  directe, sans conversion. Le serveur local de B2 et la page pour téléphone de B3 en sont les premières briques.
  **Place (Cédric, 2026-12-13) : lot 8, en dernier**, après les sept évolutions et le build Mac. Seul lot qui peut sortir
  de la règle « tout avant la première diffusion » : on décidera à ce moment-là s'il passe avant ou après.
- **Étage 3, Plex complet** (conversion, accès distant, applis télé) : déconseillé, Jellyfin le fait déjà.

## 4 bis. Demandes de Cédric du 2026-12-13 (après C2)

- **Builds à la fin** : Windows, Mac, **Linux** et **Android**. Windows et Mac suivent le modèle PodAdmin (GitHub Actions).
  Linux : même chaîne, libmpv du système ou embarqué (AppImage à étudier). **Android : à étudier avant de promettre**, ce n'est
  pas un simple build de plus (PySide6 sur Android reste limité, libmpv à compiler pour ARM, accès aux fichiers et au NAS à
  revoir, interface tactile). Piste réaliste : la page web du serveur léger (lot 8) sert le téléphone et la tablette.
- **Jaquettes pour la musique** : chercher la pochette d'un album. D'abord l'image embarquée dans le fichier et le `cover.jpg`
  du dossier (rien à télécharger), puis une source en ligne à choisir (MusicBrainz et Cover Art Archive : gratuits, sans clé).
- **Radios** : flux radio en ligne dans le rayon Musique ou comme chaînes (mpv lit les flux directement). Liste de stations à
  choisir : saisie d'une adresse à la main, et annuaire libre (Radio Browser) à étudier.

## 4 ter. Décisions de Cédric du 2026-12-13 (après la 0.29.0)

- Faits en 0.29.0 : C4 en extraits virtuels, pochettes embarquées, radios (adresse ou annuaire Radio Browser).
- **Stations maison** : des « radios » qui piochent dans les morceaux stockés, comme des playlists toutes faites, avec des
  choix qui sortent des sentiers battus (à proposer avant de coder). Demande de lire les étiquettes des fichiers (artiste,
  album, genre, année).
- **Ordre de la suite, à enchaîner sans s'arrêter** : stations maison, finitions (section 5), serveur léger (lot 8),
  libmpv LGPL compilée en CI puis banc de compatibilité rejoué, builds Windows, Mac et Linux (dépôt privé), mentions de
  licences dans « À propos », puis **audit complet** (finition, design, fonctionnel).
- Restent soumis au feu vert de Cédric : INPI, question à TMDB, dépôt public `mire-releases`.
- Restes de C4 et des pochettes : export d'un extrait en fichier, pochettes en ligne (MusicBrainz).

## 5. Finitions (faites en 0.32.0, voir AGENTS.md ; vignettes M2TS et TS : pas un défaut de Mire)

Fermeture propre de mpv (sortie par `os._exit` aujourd'hui), `DESIGN.md` à jour, réglage « Animation d'ouverture »,
bandeau et zapping en chaîne Musique, heures d'antenne de la chaîne Jeunesse (section 3), essais instables (`test_synchro`, `test_reglages`), les deux panneaux de choix de
fiche à réunir, vignettes M2TS et TS.

## 6. Juste avant la diffusion (faits en 0.34.0 à 0.36.0 : libmpv LGPL et banc rejoué, licences dans « À propos », builds Windows, Mac, Linux, audit ; restent les points soumis au feu vert de Cédric, et l'essai des trois builds sur de vrais postes)

libmpv LGPL compilée en CI puis banc de compatibilité rejoué ; mentions de licences dans « À propos » ; nom « Mire » à
l'INPI (classes 9, 38, 41) ; question à TMDB sur la clé partagée ; dépôt public `mire-releases` et jeton (feu vert de Cédric).

## 7. Demande de Cédric du 2026-12-13 (pendant l'audit)

Radios : une animation qui suive le rythme de la musique (ou autre idée du même ordre), à faire après l'audit. Pistes à
proposer à Cédric avant tout code. Fait technique à vérifier d'abord : mpv sait donner le niveau du son en direct
(filtre `astats` ou `ebur128` lu par `af-metadata`), sans dépendance nouvelle.
