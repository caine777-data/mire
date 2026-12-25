# Mise à jour et blocage à distance

Repris de PodAdmin. Les copies installées de Mire lisent deux fichiers sur un dépôt GitHub
**public**, `caine777-data/mire-releases` : `version.json` (nouvelle version) et `etat.json`
(blocage). Elles n'envoient rien. Le code reste dans le dépôt privé `caine777-data/mire`.

## Ce que voient les utilisateurs

- **Nouvelle version** : une annonce discrète en bas à droite, « Mire x.y.z est disponible »,
  avec Télécharger et Plus tard. Jamais par-dessus un film.
- **Mise à jour obligatoire** : un écran entier, « Une mise à jour est nécessaire », avec
  Télécharger et Quitter. Seulement si la publication a été cochée « obligatoire » ET si la
  version installée est sous la version minimale.
- **Mise à jour en un clic (Windows installé, depuis la 0.40.0)** : le bouton s'appelle « Mettre à jour ».
  Mire télécharge l'installeur de la version annoncée (jauge en pourcentage), compare son empreinte
  SHA-256 à celle de `version.json`, le lance en silence et se ferme ; l'installeur remplace les
  fichiers et relance Mire. Échec : message, « Réessayer » et « Page de téléchargement ».
  Sur Mac, Linux ou depuis les sources, le bouton reste « Télécharger » (page du dépôt public).
  Une version publiée sans `sha256` ne propose que « Télécharger ».
- **Blocage** : un écran entier, « Mire n'est pas disponible », avec Quitter seul. Le blocage ne
  dépend pas de la mise à jour en un clic : autre fichier (`etat.json`), autre code, inchangé.
- **Réseau coupé, dépôt injoignable, fichier illisible** : rien ne change, dans aucun sens.

Le blocage reçu est retenu sur le poste (`etat_distant.json` dans le dossier de données) :
couper le réseau ne le lève pas. Il n'est levé que par un « débloquer » lu sur le serveur.
Ce n'est pas une protection forte : supprimer ce fichier et couper le réseau le contourne.
L'appli relit l'état au démarrage puis toutes les heures ; GitHub garde les fichiers en cache
jusqu'à 5 minutes.

## À faire une seule fois (pas encore fait)

1. Créer le dépôt **public** `caine777-data/mire-releases`, avec un fichier README (il faut une
   branche `main` pour y pousser).
2. Créer un jeton GitHub « fine-grained » limité à ce dépôt, droit *Contents : Read and write*.
3. Le ranger dans le dépôt privé `mire` : Settings → Secrets and variables → Actions →
   secret `RELEASES_TOKEN`.

Tant que ce n'est pas fait, les applis reçoivent une erreur 404 et ne montrent rien ; les
compilations d'essai fonctionnent.

## Au quotidien

Dépôt `mire` → Actions → **Build installers** → Run workflow.

| But | Champs |
|---|---|
| Compilation d'essai | tout laisser par défaut ; l'installeur est dans les artefacts du run (3 jours) |
| Compilation d'essai d'un seul système | décocher les cases « windows », « macos », « linux » des systèmes à ne pas compiler ; une publication ignore ces cases et compile les trois |
| Publier une version | `version` = OUI, `notes` = la phrase de l'annonce, `notes_en`, `notes_de` et `notes_es` = la même en anglais, en allemand et en espagnol |
| Publier une version obligatoire | en plus : cocher `obligatoire`, et au besoin `version_minimale` |
| Bloquer ou débloquer | `blocage` = bloquer ou débloquer (ne compile rien, moins d'une minute) |

Le numéro publié est celui de `appli/mire/version.py`, jamais celui du formulaire : le monter
avant de publier.

## README du dépôt public

`depot_public/README.md` (anglais, celui que GitHub montre) et `depot_public/LISEZMOI.md` (français) sont les textes validés.
Rien ne les envoie : les copier à la main dans `mire-releases`, avec l'accord de Cédric, **avec la première version publiée qui
parle anglais** (0.91.0 ou plus). Avant cela, ils annonceraient une langue que l'installeur en ligne n'a pas.

## Dans le code

- `appli/mire/maj.py` : lecture des deux fichiers, décisions, classe `Veille` (fil de fond,
  minuterie d'une heure). Adresses en tête de fichier.
- `appli/mire/qml/Principal.qml` : annonce et voile, à la fin du fichier.
- `.github/workflows/build.yml` : compilation, installeur, publication, blocage.
- `essais/test_maj.py` : essai des décisions et de la lecture par HTTP.
- Essai à l'écran sans réseau : variable `MIRE_ESSAI_ETAT` = `bloque`, `maj` ou `obligatoire`.

## libmpv

`libmpv-2.dll` (118 Mo) n'est pas dans le dépôt. Elle est rangée dans la Release `libmpv` du
dépôt privé ; la compilation la télécharge et vérifie son empreinte (`LIBMPV_SHA256` dans le
workflow). Pour en changer : remplacer le fichier de la Release et l'empreinte.

## Reste à faire

- Mac : le lecteur trouve les fonctions OpenGL par WGL (Windows). À porter et à essayer sur un Mac
  avant d'ajouter le job macOS.
- Avant toute diffusion : relire les licences (libmpv des builds shinchiro et python-mpv sont
  sous GPL ou LGPL selon les options de compilation) et les conditions de TMDB.

## Publication : ce que fait le workflow (depuis le 2026-12-15)

Avec `OUI` dans « version », le workflow ouvre une release en brouillon sur le dépôt public, y attache `Mire-Windows-Setup.exe` et `Mire-macOS.dmg` au fil des compilations, puis la rend visible et écrit `version.json` si les trois compilations et les essais ont réussi. Les fichiers publiés ne passent plus par les paquets de compilation : le quota de stockage du compte ne peut plus bloquer une publication. Un brouillon laissé par une tentative échouée est repris à la tentative suivante.
