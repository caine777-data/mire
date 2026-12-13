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

| Rang | Lot | Contenu |
|---|---|---|
| 1 | **B1. Tout à la télécommande** | Une règle de focus pour toute l'appli (flèches, Entrée, Retour, Menu) : rail, rayons, fiche, réglages, « Sans fiche », volet Image et son. Télécommandes vues comme un clavier. Manette : à vérifier. HDMI-CEC : écarté. |
| 2 | **C1. Vraie date et « moments »** | Date de tournage lue dans le fichier, sinon dans son nom, sinon date du fichier. Rayon Vidéos perso en frise (année, mois). Clips du même jour de tournage regroupés en un moment, lisible d'une traite. « Ce jour-là » et Souvenirs fondés sur cette date. |
| 3 | **B2. Télécommande sur téléphone** | Serveur local dans Mire, QR code à l'écran, code d'appairage, aucun compte. Page : pavé, lecture, volume, pistes, « Passer le générique », zapping, recherche tapée au téléphone. Point dur : pare-feu Windows au premier lancement. |
| 4 | **C2. Étiquettes libres** | Personnes, lieux, occasions, sur plusieurs vidéos ou un moment. En base, synchronisées, rien d'écrit sur le NAS. Plus tard : lieu tiré du GPS, liste de villes embarquée. |
| 5 | **C3. Playlists par règles** | La phrase de la maquette. Moteur voisin de celui des chaînes ; une playlist par règles peut devenir une chaîne. |
| 6 | **B3. File d'attente et son du soir** | File d'attente alimentée depuis le téléphone. Bouton « Soirée » (dialogues relevés, écarts de volume réduits). |
| 7 | **C4. Extraits** | D'abord virtuels (début et fin marqués, aucun fichier). Export sans réencodage ensuite : vérifier si mpv sait copier un flux, sinon ffmpeg à embarquer (poids, licence). |

## 3. Idées à trier (proposées, pas encore choisies)

- **Le temps que vous avez** : « j'ai 1 h 40 » ou « fin avant 23 h » filtre ce qui tient ; arrêt à la fin de l'épisode ;
  reprise qui recule d'autant plus que l'absence a été longue.
- **La fin des programmes** : poste pour enfants limité à Jeunesse et aux rayons choisis, durée par jour, retour de la mire à l'heure dite.
- **Bilan de santé de la bibliothèque** : doublons, fichiers qui ne se décodent pas, films sans piste française ou sans
  sous-titres, versions en double de qualités différentes, place par rayon.
- **A. Ce qui est dit** (non retenue pour l'instant) : sous-titres Whisper en local, traduction, recherche dans les dialogues.

## 4. Mode serveur

- **Étage 2, serveur léger** : un Mire serveur (Docker sur le NAS ou poste allumé) tient l'index, les fiches, les positions
  et les chaînes, servis en HTTP sur le réseau local ; postes Mire clients, page web pour téléphone et tablette ; lecture
  directe, sans conversion. Le serveur local de B2 en est la première brique. Place dans le calendrier : à décider.
- **Étage 3, Plex complet** (conversion, accès distant, applis télé) : déconseillé, Jellyfin le fait déjà.

## 5. Finitions

Fermeture propre de mpv (sortie par `os._exit` aujourd'hui), `DESIGN.md` à jour, réglage « Animation d'ouverture »,
bandeau et zapping en chaîne Musique, essais instables (`test_synchro`, `test_reglages`), les deux panneaux de choix de
fiche à réunir, vignettes M2TS et TS.

## 6. Juste avant la diffusion

libmpv LGPL compilée en CI puis banc de compatibilité rejoué ; mentions de licences dans « À propos » ; nom « Mire » à
l'INPI (classes 9, 38, 41) ; question à TMDB sur la clé partagée ; dépôt public `mire-releases` et jeton (feu vert de Cédric).
