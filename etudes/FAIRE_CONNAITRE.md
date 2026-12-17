# Mire : où la publier, comment la faire connaître

Étude du 2026-12-17, suite de `PUBLIER_VENDRE_FINANCER.md`. Décision de Cédric : **gratuit, dons libres**.
Rien n'est publié ni posté, aucun compte créé : tout ce qui suit attend son feu vert, canal par canal.

**Lecture** : « **Fait** [Sn] » = lu ou trouvé à la source n (liste à la fin, consultée le 2026-12-17 sauf date
indiquée). « **Estimation** » = mon jugement. Plusieurs sites ont refusé la lecture automatique (Reddit, Korben,
Neowin, Hackster) : leurs règles sont à relire à la main avant de poster.

---

## 1. En dix lignes

1. **Ne pas vendre « un lecteur de plus ».** Vendre l'idée qu'on ne trouve nulle part prête à l'emploi : *vos films
   deviennent une télévision*, avec chaînes, grille, neige au zapping, guide, film du soir à 20 h 50, sans serveur ni compte.
2. Ce thème a déjà fait parler la presse : FieldStation42 (simulateur de télé des années 80-90) a été repris par Hackaday,
   Hackster, Neowin, Notebookcheck (y compris en français), Neoteo [S1-S4] ; Korben a présenté MyRetroTV [S5].
3. Ce qui a lancé FieldStation42 : **une vidéo YouTube et un objet** (Raspberry Pi, vieux téléviseur, boîtier imprimé)
   [S3, S4]. Mire doit avoir sa vidéo de 60 à 90 secondes, idéalement sur un vieux téléviseur à tube.
4. **Ordre** : prérequis (2 à 4 semaines) → bêta fermée chez des proches (2 à 4 semaines) → lancement francophone →
   version anglaise → lancement international.
5. **Le meilleur coup en France** : Korben (formulaire de contact), puis les forums de NAS (nas-forum.com, 86 000 inscrits
   [S6]) : c'est exactement le public visé (fichiers sur NAS, Plex devenu payant pour sortir de chez soi).
6. **À l'international**, il faut l'interface en anglais : AlternativeTo l'exige [S7], Hacker News et Product Hunt sont anglophones.
7. **Concurrent direct à connaître** : ChannelOS (Windows, chaînes façon câble, guide, sans compte, libre, gratuit),
   105 points sur Product Hunt il y a quatre mois [S8]. Mire se distingue par la vraie médiathèque autour (films, séries,
   musique, vidéos perso), le mode canapé, le Mac.
8. **Le code fermé coûte cher dans les communautés du libre** (LinuxFr, Framalibre, r/selfhosted) : ne pas y faire de
   promotion, ou seulement en le disant franchement.
9. **Windows par le Microsoft Store** avant tout lancement public : sans signature, les inconnus voient l'avertissement
   SmartScreen et beaucoup renoncent (étude précédente, §2.3).
10. **Dons** : un lien discret dans « À propos » et sur la page de téléchargement, jamais de rappel insistant. Compter
    sur la réputation, pas sur l'argent (estimation : quelques dizaines d'euros par mois au mieux la première année).

---

## 2. Ce qu'il faut avoir AVANT de parler de Mire

| Prérequis | Pourquoi | Coût |
|---|---|---|
| Réponse du référent déontologue (dons) | Statut de fonctionnaire (étude précédente, §2.2) | 0 |
| Réponse de TMDB (clé embarquée, dons) | Un lancement multiplie les appels à la clé de l'éditeur | 0 |
| Recherche INPI sur « Mire » (classes 9, 38, 41) | Un article de presse rend un changement de nom très coûteux | 0 pour chercher ; dépôt payant si décidé |
| Version Microsoft Store (MSIX, compte gratuit) | Plus d'avertissement SmartScreen [S9] | 0 |
| Page web d'une seule page (GitHub Pages du dépôt public) | Les journalistes et les forums veulent un lien stable, pas un dépôt | 0 |
| Page « Vie privée » claire | Mire envoie des titres à TMDB et lit un fichier de blocage à distance : le dire avant qu'on le découvre | 0 |
| Un moyen de signaler un problème | Formulaire, adresse dédiée, ou tickets du dépôt public | 0 |
| Dossier de presse : 6 captures, vidéo, texte de 3 lignes et de 15 lignes, logo | Un journaliste reprend ce qu'on lui donne tout prêt | 0 (temps) |
| Lien de dons (Liberapay ou Ko-fi) | Déjà décidé | 0 |

**Estimation** : le Mac non signé (ouverture par Réglages Système, §2.3 de l'étude précédente) découragera une partie
des curieux. Annoncer d'abord Windows, et le Mac en « version d'essai », tant que la notarisation (99 USD/an) n'est pas décidée.

---

## 3. Le message

- **Phrase** (proposition) : « Mire transforme vos films, séries et vidéos de famille en télévision : des chaînes qui
  passent toute la soirée, un guide des programmes, le film du soir à 20 h 50. Sans serveur, sans compte, gratuit. »
- **Trois images qui portent** : le Guide (chaîne 0), la neige au zapping, l'allumage du poste. Puis la médiathèque
  et le mode canapé pour rassurer : c'est aussi un vrai lecteur.
- **La vidéo** : 60 à 90 secondes, sans voix ou avec sous-titres, montée comme une bande-annonce d'antenne. Idée qui
  fait la différence (estimation, appuyée sur le cas FieldStation42 [S3, S4]) : filmer Mire en mode canapé **sur un vieux
  téléviseur à tube** relié par un convertisseur HDMI vers péritel ou composite. L'image se partage seule.
  Les outils de montage vidéo sont déjà en place chez Cédric (format court vertical pour Instagram, format 16/9 pour YouTube).
- **Ce qu'il ne faut pas dire** : « meilleur que Plex », « remplace Kodi ». Dire plutôt pour qui c'est : ceux qui ont
  leurs fichiers et ne veulent ni serveur ni compte.

---

## 4. Les canaux, dans l'ordre

### Étape 1 : bêta fermée (10 à 20 personnes)
Proches, collègues, le testeur Mac déjà en place. But : trois semaines de vrais disques et de vrais NAS, les questions
qui reviennent (elles feront la FAQ de la page), deux ou trois phrases de témoignage autorisées.

### Étape 2 : lancement francophone

| Canal | Comment | Ce qu'on sait | Pour Mire (estimation) |
|---|---|---|---|
| **Korben.info** | Formulaire de contact [S10] | Site indépendant financé par ses lecteurs [S11] ; a parlé de MyRetroTV [S5] et de lecteurs vidéo [S11] | **Priorité 1.** Un mail court, la vidéo, le lien. Aucune règle écrite sur le logiciel fermé trouvée |
| **nas-forum.com** | Section « Tutoriels et astuces » (pas de section projets) [S6] | 86 148 inscrits [S6] ; règles sur la publicité non lues | **Priorité 2.** Écrire un vrai tutoriel « une télé maison avec votre NAS Synology », pas une annonce |
| Instagram de l'éditeur | Compte déjà en service pour les jeux Icare & Dédale | | La vidéo verticale ; coût nul |
| Notebookcheck FR, Neoteo, Phonandroid, Presse-Citron | Formulaires ou adresses de contact (non vérifiés) | Ont couvert FieldStation42 ou des « télés vintage » [S2, S12] | Envoyer le même dossier une semaine après Korben |
| Mastodon / Bluesky | Fil du projet avec captures | Instances francophones citées : framapiaf, piaille [S13] | Peu d'audience seul ; utile pour être retrouvé |
| Reddit francophone (r/france…) | Règles à lire dans chaque barre latérale | Non lues [S14] | Faible ; seulement si les règles l'autorisent |
| LinuxFr.org | Journal seulement | Pas de publicité, rappel d'un équivalent libre attendu pour un logiciel propriétaire [S15] | **À éviter**, ou journal technique franc sur la version Linux |
| Framalibre | Sans objet | Annuaire du logiciel libre, projet d'au moins un an [S16] | **Hors sujet** (code fermé) |
| Telecharger.com, Clubic, Logitheque | Aucune procédure trouvée | Un éditeur s'est plaint d'installeurs reconditionnés par 01net en 2012 [S17] | Ne pas solliciter ; s'ils listent Mire d'eux-mêmes, vérifier qu'ils pointent vers le vrai installeur |

### Étape 3 : version anglaise, puis lancement international
L'interface est en français. **Fait** [S7] : AlternativeTo exige des applis en anglais. **Estimation** : traduire les textes
de l'interface est un lot de développement à part (tous les textes du QML passés par `qsTr`), à faire avant l'étape 3.

| Canal | Comment | Ce qu'on sait | Pour Mire (estimation) |
|---|---|---|---|
| **Hacker News, « Show HN »** | Un message, titre « Show HN: … » | Logiciel essayable sans inscription, pas de levée de fonds, pas de vote demandé [S18]. « HackerTV » (chaînes 24 h/24) : 491 points le 2026-11-03 ; Tunarr : 209 points ; FieldStation42 : 8 points [S19] | Un coup, un mardi ou mercredi matin heure de New York ; résultat très incertain |
| **Hackaday** (suggestions de sujets) | Si la version « vieux téléviseur » existe | A couvert FieldStation42 le 2024-09-26 [S1] | Seulement avec l'objet (téléviseur à tube) |
| Reddit : r/htpc, r/DataHoarder, r/PleX, r/selfhosted | Règles à lire une par une | r/PleX : pas d'autopromotion (miroir tiers) ; r/selfhosted : pas de publicité non sollicitée, plus strict avec le fermé (non lu à la source) [S20] | r/htpc et r/DataHoarder d'abord ; écrire en personne, répondre aux questions |
| AlternativeTo | Compte, puis « Suggest new application » ; longue file d'attente ; fermé accepté [S7] | Anglais exigé [S7] | Fiche en alternative à Plex, Kodi, ChannelOS, FieldStation42 |
| Product Hunt | Lancement d'un jour | ChannelOS : 105 points, 12e du jour [S8] ; règles non lues | Faible pour une appli de bureau gratuite ; optionnel |
| winget, Homebrew | winget : PR GitHub, installeur silencieux, URL directe [S9] ; Homebrew : appli notarisée et dépôt avec 75 étoiles au moins [S21] | | winget dès l'étape 2 (gratuit) ; Homebrew seulement après notarisation |

### Étape 4 : ce qui travaille seul ensuite
- **Microsoft Store** : on y cherche « lecteur vidéo » ; la fiche (captures, vidéo) y est vue sans effort.
- **La page web** : écrire pour les recherches réelles (« alternative à Plex sans serveur », « transformer ses films en
  chaîne de télé », « lecteur NAS Synology sans serveur »). Une page FAQ par question qui revient.
- **Mises à jour visibles** : chaque version notable (neige, Guide, sagas…) fait une courte vidéo de plus.

---

## 5. Mesurer, sans espionner

Mire n'envoie rien, et cela doit rester vrai. Mesures possibles sans toucher à la vie privée :
- nombre de téléchargements de chaque fichier de la Release (compté par GitHub, lisible par son API) ;
- statistiques de la fiche Microsoft Store ;
- dons, messages reçus, articles et fils de discussion.

**Ne pas** ajouter de statistique d'usage dans l'appli : ce serait contredire la promesse « sans compte, rien n'est envoyé ».

---

## 6. Risques

- **Le support** : un article chez Korben peut amener des centaines d'installations en quelques jours, et autant de
  questions. Avoir la FAQ et un seul canal de contact avant.
- **Le code fermé** : la question « pourquoi pas libre ? » viendra. Réponse prête et honnête (projet personnel, choix
  de garder la main ; bibliothèques LGPL, sources disponibles).
- **Le blocage à distance** : mal compris, il fera mauvais effet. Le décrire dans la page « Vie privée » (sert à couper
  une version dangereuse), ou le retirer de la version publique (point C5 de l'audit développeur, décision de Cédric).
- **La clé TMDB** : un succès soudain multiplie les appels sous la clé de l'éditeur ; la réponse de TMDB doit être là avant.
- **Le nom** : une appli iOS « Mire » existe déjà (montage de vidéos personnelles) ; recherche INPI avant toute presse.
- **Le Mac** : jamais essayé par un inconnu sur un vrai NAS ; dire « version d'essai ».

---

## 7. Calendrier proposé (estimation)

| Semaine | Quoi |
|---|---|
| 1-2 | Courriers (déontologue, TMDB), recherche INPI, version Store, page web, page vie privée, dossier de presse, vidéo |
| 3-5 | Bêta fermée, corrections, FAQ |
| 6 | Korben, puis nas-forum.com et Instagram ; winget |
| 7 | Notebookcheck FR, Neoteo, Phonandroid, Presse-Citron |
| plus tard | Traduction anglaise, puis Show HN, r/htpc, r/DataHoarder, AlternativeTo ; vieux téléviseur et Hackaday si l'envie est là |

---

## 8. Sources

- S1 Hackaday, « Broadcast TV Simulator Keeps The Nostalgia Flowing » (2024-09-26) : https://hackaday.com/2024/09/26/broadcast-tv-simulator-keeps-the-nostalgia-flowing
- S2 Notebookcheck, FieldStation42 (2025-05-08), en français : https://www.notebookcheck.biz/FieldStation42-L-age-d-or-du-cable-des-annees-90-porte-par-un-Raspberry-Pi.1012473.0.html ; en anglais : https://www.notebookcheck.net/FieldStation42-The-golden-age-of-90s-cable-brought-to-you-by-a-Raspberry-Pi.1012053.0.html
- S3 Hackster (deux articles, dates non lues) : https://www.hackster.io/news/bring-back-80s-nostalgia-with-this-realistic-broadcast-tv-channel-simulator-d1e7753919f6 ; https://www.hackster.io/news/shane-mason-is-bringing-back-90s-cable-with-the-convincing-fieldstation42-cable-tv-simulator-69f51e892aa5
- S4 Neowin (date non lue) : https://www.neowin.net/news/this-90s-cable-tv-simulator-brings-the-old-nostalgia-you-needed/ ; Neoteo : https://www.neoteo.com/fr/fieldstation42-creez-votre-propre-simulateur-de-television-des-annees-80-avec-un-raspberry-pi
- S5 Korben, MyRetroTV : https://korben.info/myretrotv-plongee-nostalgique-television-annees-80-90.html
- S6 nas-forum.com, page d'accueil du forum : https://www.nas-forum.com/forum/
- S7 AlternativeTo, FAQ : https://alternativeto.net/faq
- S8 Product Hunt, ChannelOS : https://www.producthunt.com/products/channelos
- S9 Microsoft, winget (maj 2026-07-14) : https://learn.microsoft.com/en-us/windows/package-manager/package/repository ; SmartScreen : voir `PUBLIER_VENDRE_FINANCER.md`, S20
- S10 Korben, contact (page refusée à la lecture, vue par extrait de recherche) : https://korben.info/contact/
- S11 Korben, catégorie vidéo et soutien des lecteurs : https://korben.info/categories/multimedia-culture/streaming-video/
- S12 Phonandroid, « mini lecteur vidéo inspiré des télévisions vintage » : https://www.phonandroid.com/retour-vers-la-nostalgie-avec-ce-mini-lecteur-video-inspire-des-televisions-vintage.html
- S13 Statistiques LinuxFr (instances Mastodon des membres) : https://linuxfr.org/statistiques/users
- S14 Règles de r/france : non lues (Reddit refuse la lecture automatique) ; guide tiers : https://www.replyhey.com/subreddits/france
- S15 LinuxFr, règles de modération : https://linuxfr.org/regles_de_moderation ; proposer un contenu : https://linuxfr.org/proposer-un-contenu
- S16 Framalibre, contribuer : https://framalibre.org/contribuer
- S17 Notepad++, sur 01net (2012) : https://notepad-plus-plus.sourceforge.io/news/outil-de-promotion-bfmtv/index.html
- S18 Hacker News, règles de Show HN : https://news.ycombinator.com/showhn.html
- S19 Recherche Hacker News (Algolia) : https://hn.algolia.com/api/v1/search?query=FieldStation42&tags=story ; Tunarr : https://tunarr.com/
- S20 Forum Plex, section Apps & Creations : https://forums.plex.tv/c/dev-community/apps-creations/53 ; règles Reddit lues seulement par miroirs et résultats de recherche
- S21 Homebrew, casks acceptables : https://docs.brew.sh/Acceptable-Casks

Recherches menées par deux sous-agents et par Opus. Non trouvé : audiences chiffrées des sites français, chaînes YouTube
francophones qui présentent des logiciels, communautés francophones de la télé d'antan.
