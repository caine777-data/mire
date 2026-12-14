# Mire : publier, vendre ou financer

Étude du 2026-12-14, pour Icare & Dédale. Elle compare et recommande ; elle n'engage rien.
Aucun compte n'a été créé, aucune démarche faite. Je ne suis ni juriste ni comptable : tout ce qui
touche au statut, à la fiscalité et aux licences est à confirmer (liste en fin de document).

**Lecture.** « **Fait** [Sn] » = lu sur la source n° n (liste à la fin, avec URL et date).
« **Estimation** » = mon jugement, sans source. « **Non vérifié** » = trouvé seulement chez un tiers,
ou page officielle illisible. Tous les tarifs ont été relevés le 2026-12-14 : ils changent, les relire
avant toute décision.

---

## 1. La recommandation en dix lignes

1. **Première diffusion gratuite, sans vente**, avec un bouton de dons (Liberapay ou Ko-fi). C'est la seule voie
   compatible dès aujourd'hui avec la licence non commerciale de TMDB et qui ne demande pas d'entreprise.
2. Avant même cela, **deux courriers** : au référent déontologue de l'université (dons et vente d'un logiciel :
   cumul libre ou autorisation ?) et à TMDB (clé embarquée, dons, et prix d'une licence commerciale).
3. **Windows par le Microsoft Store en paquet MSIX** : compte gratuit, le Store signe le paquet gratuitement
   et l'avertissement SmartScreen disparaît. Garder l'installeur Inno Setup sur GitHub Releases et winget à côté.
4. **Mac sans dépense au début** (.dmg non signé, mode d'emploi pour l'ouvrir), puis 99 USD par an pour la
   notarisation seulement si le Mac compte vraiment chez les utilisateurs.
5. **Linux** : archive sur GitHub Releases. Flathub plus tard, après vérification de ses règles pour un binaire fermé.
6. **Mesurer six mois** : téléchargements, mises à jour reçues (le fichier `version.json` lu par les copies installées
   donne un ordre de grandeur), dons, messages.
7. **Si l'audience dépasse ~2 000 utilisateurs actifs**, passer à une version payante unique (« Mire Plus »,
   15 à 25 €, achat à vie de la version majeure) vendue par un revendeur officiel (Paddle, ou Stripe Managed Payments),
   qui encaisse et reverse la TVA de toute l'Union.
8. Ce passage suppose : l'autorisation de cumul obtenue, une micro-entreprise ouverte, un accord commercial TMDB
   signé (ou les fiches TMDB réservées à la clé personnelle de chaque utilisateur, montage à faire valider par TMDB).
9. **Éviter** : l'abonnement (service sans serveur, rien à justifier chaque mois), le Mac App Store (sandbox et
   LGPL), Lemon Squeezy (fermeture annoncée le 31 mars 2027).
10. **Revenu prudent** : quelques dizaines d'euros par an en dons la première année ; quelques centaines à un
    millier d'euros par an en version payante si l'audience vient. Mire est un projet de réputation avant d'être un revenu.

---

## 2. Contraintes bloquantes (à lever avant tout)

### 2.1 TMDB : toute recette fait basculer en usage commercial

- **Fait** [S1, conditions mises à jour le 2023-10-20] : l'usage commercial, c'est tirer un revenu de l'usage ou de
  la fourniture de TMDB ; faire payer l'appli en est un cas cité. Il exige un accord écrit avec TMDB.
  La publicité est aussi citée ; **les dons ne sont pas mentionnés**.
- **Fait** [S1] : vendre, louer ou sous-licencier l'API est interdit ; la licence n'est pas transférable ;
  cache limité à 6 mois (déjà respecté par Mire : rafraîchissement à 150 jours) ; logo moins visible que celui de l'appli.
- **Fait** [S2, S3] : projet commercial = projet dont le but principal est de rapporter de l'argent ;
  licence commerciale sur demande (sales@themoviedb.org ou formulaire « API for business ») ; **aucun tarif publié**.
- **Conséquence (estimation)** : Mire payante avec la clé de l'éditeur embarquée = accord commercial obligatoire,
  à un prix inconnu. Mire gratuite avec dons = zone grise, probablement tolérée mais à faire confirmer par écrit.
  Variante pour une version payante : fiches en ligne seulement avec la clé personnelle que chaque utilisateur crée
  (gratuite pour lui en usage personnel) ; c'est moins simple pour un non-technicien et TMDB doit l'accepter.

### 2.2 Le statut de fonctionnaire : autorisation probable avant toute vente

- **Fait** [S55] : un agent public n'exerce en principe pas d'activité privée lucrative ; trois régimes d'exception :
  cumul libre (dont la création d'œuvres de l'esprit), déclaration, autorisation préalable. La « vente de biens produits
  personnellement » relève de l'autorisation. Demande écrite ; réponse sous un mois ; **le silence vaut refus** ;
  autorisation valable 3 ans.
- **Fait** [S56, billet d'avocats du 2024-04-11] : l'article L123-2 du Code général de la fonction publique laisse
  libre la production d'œuvres de l'esprit, sous réserve des règles sur le droit d'auteur des agents publics
  (L121-6, L121-7) ; le juge exige une œuvre véritable (CAA Lyon, 13/10/2023, n° 21LY02110).
- **Non vérifié à la source** (Légifrance illisible) : le logiciel est une œuvre de l'esprit au sens du Code de la
  propriété intellectuelle (L112-2, 13°). Les articles L123-1 à L123-8 et le décret n° 2020-69 n'ont pas été lus.
- **Point délicat (estimation)** : Mire touche le cœur du métier de Cédric (informatique, poste à l'université).
  Le référent déontologue regardera aussi le risque de conflit d'intérêts et l'usage de moyens du service. Le fait
  que tout soit fait hors temps de travail, sur matériel personnel, doit pouvoir être affirmé.
- **À ne pas confondre** : droits d'auteur sur le logiciel ≠ revenus d'une activité commerciale de vente.
  Seul le déontologue, puis un comptable, tranchent lequel s'applique.

### 2.3 La signature du code : pas de voie gratuite « hors magasin » pour un particulier en France

- **Fait** [S20, page Microsoft du 2026-08-17] : sans signature, avertissement SmartScreen plus dur et réputation
  remise à zéro à chaque version ; un certificat EV ne contourne plus SmartScreen ; la réputation demande plusieurs
  semaines et des centaines d'installations ; Smart App Control (Windows 11) peut bloquer un fichier non signé.
- **Fait** [S22, 2026-11-20] : Azure Artifact Signing (ex-Trusted Signing, « à partir de 9,99 $/mois » d'après S20)
  n'est ouvert aux **particuliers qu'aux États-Unis et au Canada** ; les organisations de l'UE sont éligibles.
  Le cas d'un micro-entrepreneur français n'est pas tranché (**non vérifié**).
- **Fait** [S19] : le Microsoft Store **re-signe gratuitement les paquets MSIX** ; il ne signe pas les EXE/MSI.
  **Fait** [S20] : une appli distribuée par le Store n'a aucun avertissement SmartScreen.
- **Fait** [S23, S24] : Certum Open Source (69 €) et SignPath Foundation (gratuit) sont **réservés au logiciel libre**.
- **Non vérifié** (revendeurs) : certificat OV classique 219 à 399 $ par an, clé sur jeton matériel ou HSM obligatoire.
- **Fait** [S26] : depuis macOS 15, plus de clic droit « Ouvrir » pour une appli non notarisée ; il faut passer par
  Réglages Système, Confidentialité et sécurité. **Fait** [S25] : la notarisation exige le programme Apple à 99 USD/an.

### 2.4 LGPL (Qt, PySide6, libmpv, FFmpeg) : compatible avec une vente à code fermé, sous conditions

- **Fait** [S8, LGPLv3 section 4 ; S9, Qt] : le code de Mire peut rester fermé si les bibliothèques LGPL sont liées
  dynamiquement et remplaçables par l'utilisateur ; il faut une notice visible, les textes des licences, les sources
  des bibliothèques (fournies ou offertes par écrit, même non modifiées) et les « informations d'installation ».
  Les conditions de vente ne doivent pas interdire la modification ni l'ingénierie inverse servant à déboguer ces
  modifications. Qt prévient que les magasins « peuvent avoir des règles en conflit avec la LGPL ».
- **Fait** [S10] : FFmpeg en LGPL = sans `--enable-gpl` ni `--enable-nonfree`, lié dynamiquement, sources et mode
  de compilation fournis, crédit dans « À propos », **sur la page de téléchargement et dans le contrat de licence**.
- **Fait** [S11] : mpv est GPL par défaut ; `-Dgpl=false` ne suffit pas seul à créer une licence LGPL si une
  bibliothèque liée est GPL. (Mire 0.36 : FFmpeg et mpv compilés en LGPL, `HAVE_GPL 0`, liste dans `LICENCES.txt`.)
- **Fait** [S12] : PyInstaller (GPL avec exception) permet de livrer sous la licence de son choix.
- **À faire avant toute vente (estimation)** : publier les sources exactes des bibliothèques LGPL livrées (archive
  à côté de chaque Release, ou offre écrite) ; ajouter la mention FFmpeg sur la page de téléchargement ; écrire un
  contrat de licence (CLUF) qui ne contredit pas la LGPL. Vérifier que PyInstaller `--onedir` laisse bien les DLL
  remplaçables (c'est le cas en principe : fichiers séparés).
- **Point propre à Mire (estimation)** : le **blocage à distance** d'une copie *achetée* pose une question de droit
  de la consommation (privation d'un bien payé). À garder pour l'urgence de sécurité, à écrire dans le CLUF, à faire
  relire.

### 2.5 Brevets des codecs : faible risque en France, réel dès qu'on vend largement

- **Fait** [S13] : VideoLAN rappelle que le droit français et les conventions européennes ne reconnaissent pas le
  logiciel comme brevetable. **Fait** [S10] : FFmpeg ignore s'il utilise des procédés brevetés ; le risque dépend du
  pays et pèse surtout sur les produits commerciaux.
- **Fait** [S14] : H.264 (Via LA) : pour les produits PC, 100 000 premières unités par an gratuites par groupe,
  puis 0,20 $ l'unité. **Fait** [S15] : HEVC (Access Advance) : « en général » un logiciel HEVC téléchargé demande
  une licence, avec des exceptions non listées.
- **Non vérifié** : AAC, AC-3/E-AC-3 (Dolby), MPEG-2 (brevets réputés expirés).
- **Estimation** : à l'échelle de Mire, risque faible tant que la vente reste petite et centrée sur l'Europe. Le décodage
  matériel (nvdec, d3d11va, VideoToolbox) passe par les licences du fabricant ou du système. Une vente aux États-Unis
  ou un succès large justifierait un avis spécialisé. Ne jamais mettre en avant « lit le HEVC/Dolby » dans une publicité.

### 2.6 OpenSubtitles (si les sous-titres en ligne sont ajoutés)

- **Fait** [S4, S5 du 2024-08-26] : 5 téléchargements par jour sans compte, 20 avec un compte gratuit ; quotas
  séparés par clé d'API ; Jellyfin, Kodi, MPC-HC demandent à l'utilisateur un compte opensubtitles.com.
- **Fait** [S6] : VIP à 20 USD HT (jusqu'à 1 000 téléchargements par 24 h). **Fait** [S7] : « paquets pro » pour
  les applis commerciales, sans connexion de l'utilisateur ; **prix non publié**.
- **Estimation** : version gratuite = compte de l'utilisateur, comme Kodi. Version payante = demander un devis pro.

### 2.7 Magasins : ce qu'ils acceptent pour Mire

- **Microsoft Store** : EXE, MSI, MSIX acceptés [S19] ; contrôles d'installation silencieuse, désinstallation
  propre, pas de téléchargeur [S19]. Un vendeur relève du **compte Société** (gratuit, vérification 2 à 5 jours ouvrés),
  le compte Individuel étant réservé à une diffusion sans lien avec une activité [S18, 2026-10-29].
  **Non vérifié** : qui est redevable de la TVA ; compatibilité de la mise à jour en un clic et du blocage avec les
  règles du Store (à couper dans la version Store, estimation).
- **Mac App Store** : sandbox obligatoire, pas de code téléchargé, mises à jour par le Store [S16, règle 2.4.5].
  **Estimation** : à écarter (libmpv dans la sandbox, remplacement des bibliothèques LGPL, mise à jour et blocage maison).
- **Flathub** : tout contenu doit être légalement redistribuable ; sources non redistribuables par `extra-data` [S17].
  Programme de paiements non prêt en novembre 2025 [S63]. Code fermé : non exclu en toutes lettres, **non vérifié**.
- **Snap Store** : snaps payants non disponibles d'après un ticket Launchpad [S62] ; **non vérifié** en 2026.

---

## 3. Tableau des canaux

| Canal | Entrée | Commission | Signature | Délai | Pour Mire (estimation) |
|---|---|---|---|---|---|
| GitHub Releases (déjà utilisé) | Gratuit [S28] | 0 (pas de vente) | À sa charge | Immédiat | Base de tout ; fichiers < 2 Gio [S28] |
| winget | Gratuit, PR GitHub [S21] | 0 | Non exigée, mais scan antivirus sans alerte [S21] | Revue manuelle | Bon complément Windows, aucun coût |
| Microsoft Store, MSIX | Gratuit [S18] | 15 % si vente par Microsoft, 0 % si paiement tiers [S19] | **Gratuite, faite par le Store** [S19] | Jusqu'à 3 jours ouvrés [S19] | **Meilleure voie Windows** : plus de SmartScreen [S20] ; empaquetage MSIX à faire |
| Microsoft Store, EXE/MSI | Gratuit | Idem | À sa charge [S19] | Idem | Inutile sans certificat |
| Mac hors magasin, notarisé | 99 USD/an [S25] | 0 | Developer ID inclus | Minutes (notarisation) | Seulement si les Mac comptent |
| Mac hors magasin, non signé | 0 | 0 | Aucune | Immédiat | Possible en gratuit, ouverture pénible [S26] |
| Mac App Store | 99 USD/an | 15 % sous 1 M$ [S27] (30 % sinon, non vérifié) | Incluse | Revue | À écarter (sandbox) [S16] |
| Flathub | Gratuit | Pas de paiement prêt [S63] | Non | Revue | Plus tard, règles du code fermé à lire |
| Snap Store | Gratuit | Pas de vente [S62] | Non | ? | Diffusion gratuite seulement |
| itch.io | Gratuit | Part libre, 10 % par défaut, + ~2,9 % + 0,30 $ [S29] | Non | Immédiat | Revendeur officiel si itch.io encaisse (USD seulement) [S29] ; public surtout jeux |
| Gumroad | Gratuit | 10 % + 0,50 $ (30 % via Discover) [S30] | Non | Immédiat | Revendeur officiel depuis 2025-01-01 [S30] ; cher |
| Paddle | Gratuit | 5 % + 0,50 $ [S33] | Non | Vérification d'identité, domaines approuvés [S33] | **Revendeur officiel pour logiciel**, France éligible ; refus possibles d'un particulier (témoignage, non vérifié) |
| Stripe Managed Payments | Gratuit | +3,5 % aux frais Stripe [S32] | Non | Examen d'éligibilité [S32] | Revendeur officiel, France et logiciel téléchargeable pris en charge [S32] ; particulier : non précisé |
| Lemon Squeezy | **Fermé aux inscriptions, arrêt le 2027-03-31** [S31] | 5 % + 0,50 $ | | | À écarter |
| Polar.sh | Gratuit | 5 % + 0,50 $ (+1,5 % carte hors USA) [S34] | Non | ? | Revendeur officiel annoncé, TVA peu détaillée [S34] |
| Payhip | Gratuit | 5 % (offre gratuite) [S35] | Non | Immédiat | TVA UE collectée, statut de revendeur non dit [S35] |
| Setapp (Mac) | ? | Développeur 70 % [S36] | ? | Candidature | SDK obligatoire [S36] ; plus tard, Mac seulement |

---

## 4. Tableau des modèles de revenus

| Modèle | Ce que ça demande | Comparables (chiffres publics) | Pour Mire (estimation) |
|---|---|---|---|
| Gratuit + dons | Page de dons ; pas d'entreprise a priori (à confirmer, §2.2) | Jellyfin : budget annuel estimé ~26 160 $, levé total ~71 450 $ [S48] ; Kodi Foundation : ~40 k$ de recettes dont 18,9 k$ de dons sur la dernière année publiée [S50] ; IINA : ~20 parrains GitHub et 0,11 $/semaine sur Liberapay au relevé [S51] ; VideoLAN : les dons sont le seul revenu, 10 000 € = « part significative » du revenu annuel [S49] | 0 à 50 €/mois la première année. Compatible TMDB non commercial (à confirmer) |
| Prix libre | Revendeur officiel (itch.io) | Aucun chiffre trouvé | Proche des dons, mais c'est une vente : statut et TMDB comme une vente |
| Achat unique | Revendeur officiel, micro-entreprise, accord TMDB | Infuse Pro à vie : 99,99 $ (App Store US, tiers, avril 2026) [S52] ; Plex Pass à vie : 249,99 $ en 2025 puis 749,99 $ au 2026-07-01 (**non vérifié**, page Plex illisible) [S53] | Le plus lisible pour un lecteur local : on paie une fois |
| Gratuit + fonctions payantes | Idem, plus une clé de licence dans l'appli | Conversion jugée « bonne » à 3-5 %, moyenne 3,7 % (SaaS, pas des lecteurs) [S54] | Le plus rentable à terme, le plus de code (licences, activation) |
| Abonnement | Idem, plus facturation récurrente | Infuse Pro 1,99 $/mois ou 16,99 $/an [S52] ; Plex Pass 6,99 $/mois, 69,99 $/an (**non vérifié**) [S53] | À écarter : aucun service en ligne à payer chaque mois |
| Financement participatif | Campagne, contreparties, vidéo | Ulule : 8 % TTC par carte (tiers, nov. 2026) [S43] ; Kickstarter : 5 % si financé + paiement [S44] | Contreparties = vente déguisée ; utile seulement pour une v1 « Plus » avec communauté |
| Subventions | Logiciel libre en général | NLnet : prochaine échéance 2027-01-03 [S45] (montants et exigence de licence libre **non lus** sur la page) ; Prototype Fund : résidence en Allemagne exigée [S46] ; Bourse French Tech : entreprise et deeptech (non vérifié) | Fermées tant que Mire est à code fermé ; NLnet finance l'internet ouvert, un lecteur local s'y prête mal |

**Plateformes de dons, frais** : GitHub Sponsors 0 % pour les comptes personnels, pays à vérifier, vise les
contributeurs au logiciel libre [S37] ; Liberapay 0 % plus frais du processeur (~3 % Stripe), organisme à but non
lucratif établi en France [S38] ; Ko-fi 0 % sur les dons, 5 % sur la boutique (**non vérifié**, page d'aide citée
par recherche) [S39] ; Buy Me a Coffee 5 % [S40] ; Patreon 10 % + frais [S41] ; Open Source Collective 10 % [S42] ;
Tipeee : tarif introuvable.

---

## 5. Code ouvert ou fermé

| | Fermé (choix actuel, décision du 2026-12-12) | Ouvert (ex. GPL ou MPL) |
|---|---|---|
| Confiance | Un lecteur qui lit le réseau local, envoie des titres à TMDB et peut être bloqué à distance : il faut une page « vie privée » nette | Code relisible ; le blocage à distance serait mal vu et retirable par n'importe qui |
| Dons | Possibles, mais les dons vont surtout au logiciel libre (estimation) ; GitHub Sponsors vise les contributeurs au libre [S37] | Plus naturels ; NLnet et assimilés deviennent envisageables |
| Signature | Payante hors Store (§2.3) | Certum à 69 € [S23] ou SignPath gratuit [S24] |
| Vente | Simple : on vend le binaire | Possible (vendre les binaires compilés, code public) mais n'importe qui peut redistribuer gratuitement |
| Magasins | Store Microsoft : rien à changer ; Flathub : à vérifier [S17] | Flathub naturel ; Mac App Store toujours difficile si GPL |
| Licences | LGPL à respecter (§2.4), la GPL de mpv/FFmpeg évitée par la compilation LGPL | Libre de choisir, même la GPL ; plus de compilation LGPL obligatoire |
| TMDB | Inchangé : c'est l'argent qui compte, pas le code [S1] | Inchangé ; la clé ne peut pas être publiée dans le dépôt |

**Estimation** : rester fermé tant qu'une vente reste envisagée. Ouvrir le code n'a de sens que si Cédric renonce
à vendre et vise la réputation (portfolio pour son projet professionnel « développement d'applications »).

---

## 6. Trois scénarios

### Scénario A : gratuit avec dons (recommandé pour commencer)

Étapes, dans l'ordre :
1. Courrier au référent déontologue : « recevoir des dons pour un logiciel gratuit écrit hors service ».
2. Courrier à TMDB : clé de l'éditeur embarquée dans une appli gratuite, dons acceptés, est-ce non commercial ?
3. Dépôt INPI du nom si Cédric le décide (coût hors étude), sinon vérifier au moins l'absence de marque proche.
4. Version Store : empaqueter Mire en MSIX (PyInstaller `--onedir` puis outil d'empaquetage ; couper mise à jour en
   un clic et blocage dans cette variante, à vérifier avec les règles du Store), compte Microsoft Individuel gratuit.
5. Installeur Inno Setup sur GitHub Releases, manifeste winget, .dmg Mac non signé avec un pas-à-pas illustré,
   archive Linux.
6. Page web simple (GitHub Pages, gratuit) : captures, vie privée, crédits LGPL et FFmpeg, lien de dons.
7. Liberapay (0 %) ou Ko-fi ; à déclarer selon la réponse du §2.2 et l'avis fiscal (§7).

Coûts de départ : **0 €** (hors INPI). Risques : SmartScreen pour qui télécharge l'installeur hors Store ;
ouverture pénible sur Mac ; support des utilisateurs chronophage ; dons quasi nuls.
Revenu prudent (estimation) : **0 à 600 € par an**. Comparaison : IINA, lecteur Mac connu, n'affiche qu'une vingtaine
de parrains [S51].

### Scénario B : achat unique par un revendeur officiel

Étapes :
1. Autorisation de cumul écrite (silence = refus, un mois) [S55].
2. Micro-entreprise : seuils 2026 de 83 600 € (services BIC et BNC) ou 203 100 € (ventes) [S57] ; franchise de TVA
   jusqu'à 37 500 € de services ou 85 000 € de ventes [S58].
3. Accord commercial TMDB (prix inconnu) ou bascule vers la clé personnelle de l'utilisateur, validée par TMDB.
4. Compte Paddle (5 % + 0,50 $) [S33] ou Stripe Managed Payments (+3,5 %) [S32] : le revendeur vend en son nom et
   gère la TVA de chaque pays [S60] ; sans revendeur, dès 10 000 € de ventes à des particuliers de l'UE, TVA du pays
   du client à déclarer par le guichet unique OSS [S59].
5. Clé de licence dans Mire (vérification hors ligne, pas de serveur), CLUF conforme à la LGPL, sources LGPL publiées.
6. Signature : Store MSIX pour Windows ; Apple 99 USD/an pour la notarisation ; certificat OV seulement si l'installeur
   direct reste le canal principal.
7. Prix 15 à 25 €, mises à jour mineures incluses, version majeure suivante à tarif réduit.

Coûts de départ : 0 € (Paddle, Store) + 99 USD par an (Apple, prix en euros à confirmer) + éventuel certificat OV
219 à 399 $ par an (**non vérifié**) + licence TMDB inconnue + comptable éventuel.
Risques : refus de cumul ; refus du revendeur pour un particulier (témoignage, non vérifié) [S33] ; prix TMDB ;
remboursements et support ; brevets si les ventes grandissent (§2.5).
Revenu prudent (estimation) : 1 à 3 % des utilisateurs actifs achètent. Avec 2 000 actifs et 20 € : 40 à 120 ventes,
soit **~700 à 2 100 € nets par an** avant cotisations, moins la licence TMDB.

### Scénario C : gratuit avec fonctions payantes (« Mire Plus »)

Partie gratuite : lecture, bibliothèque, reprise, playlists, télécommande. Partie payante (exemples) : chaînes
thématiques, fiches en ligne, génériques sautés, synchronisation entre postes, serveur léger. Les fiches TMDB étant
dans la partie payante, l'accord commercial TMDB couvre précisément ce qui rapporte (estimation).
Étapes : celles de B, plus un découpage du code en fonctions verrouillées et une page « gratuit / Plus » claire.
Coûts : ceux de B, plus le temps de développement des licences. Risques : ceux de B ; frustration si la limite est mal
placée ; une version libre contrefaite qui déverrouille tout (code Python, protection faible).
Revenu prudent (estimation) : conversion de 2 à 4 % d'une base gratuite plus large que B [S54 pour l'ordre de grandeur
SaaS]. Avec 5 000 utilisateurs gratuits et 20 € : 100 à 200 ventes, **~1 700 à 3 500 € nets par an**. Atteindre
5 000 utilisateurs sans publicité est l'hypothèse la plus fragile de toute l'étude.

---

## 7. Ce que Cédric doit décider ou vérifier lui-même

**À demander par écrit**
1. Référent déontologue / hiérarchie (université) : dons pour un logiciel gratuit ; vente d'un logiciel ; création
   d'une micro-entreprise ; le logiciel relève-t-il de l'article L123-2 (œuvres de l'esprit) ? Conflit d'intérêts
   avec le poste d'informaticien ?
2. TMDB : clé embarquée dans une appli gratuite à dons ; prix d'une licence commerciale ; clé personnelle de chaque
   utilisateur dans une appli payante.
3. Comptable ou centre des impôts : régime des dons reçus d'inconnus par une plateforme (don manuel déclarable en ligne
   dans le mois depuis le 2026-01-01 [S61], ou revenu ?) ; BNC droits d'auteur ou micro-entreprise BIC.
4. Avocat ou juriste (si vente) : CLUF compatible LGPL, blocage à distance d'une copie achetée, brevets hors UE.

**À vérifier sur les sites, au moment d'agir**
- Microsoft Store : redevable de la TVA ; règles sur la mise à jour intégrée ; compte Individuel ou Société selon la
  réponse du déontologue.
- Paddle et Stripe Managed Payments : acceptent-ils un micro-entrepreneur français ?
- Apple : prix exact en euros ; NLnet : exigence de licence libre et montants ; GitHub Sponsors : France prise en charge.
- Flathub : binaire fermé accepté ? ; Plex et Emby : tarifs actuels (relevés seulement chez des tiers).

**À décider**
- Scénario A d'abord, oui ou non ; et le seuil d'audience qui déclencherait B ou C.
- Code fermé maintenu (décision du 2026-12-12) ou ouverture si la vente est abandonnée.
- Dépôt INPI avant la première annonce publique.

---

## 8. Sources (consultées le 2026-12-14 sauf date indiquée)

- S1 TMDB, API Terms of Use (maj 2023-10-20) : https://www.themoviedb.org/api-terms-of-use
- S2 TMDB, FAQ développeurs : https://developer.themoviedb.org/docs/faq
- S3 TMDB, API for business : https://www.themoviedb.org/api-for-business
- S4 OpenSubtitles, About the API (maj « il y a 2 ans ») : https://opensubtitles.tawk.help/article/about-the-api
- S5 OpenSubtitles, blog (2024-08-26) : https://blog.opensubtitles.com/?p=2292
- S6 OpenSubtitles, Supporting us : https://opensubtitles.tawk.help/article/supporting-us
- S7 OpenSubtitles, Pro packages : https://opensubtitles.tawk.help/article/pro-packages
- S8 GNU LGPL v3 : https://www.gnu.org/licenses/lgpl-3.0.html
- S9 Qt, obligations LGPL : https://www.qt.io/development/open-source-lgpl-obligations
- S10 FFmpeg, Legal : https://ffmpeg.org/legal.html
- S11 mpv, Copyright : https://raw.githubusercontent.com/mpv-player/mpv/master/Copyright
- S12 PyInstaller, licence : https://pyinstaller.org/en/stable/license.html
- S13 VideoLAN, Legal : https://www.videolan.org/legal.html
- S14 Via LA, AVC/H.264 : https://www.via-la.com/licensing-2/avc-h-264/
- S15 Access Advance, FAQ : https://accessadvance.com/faq/
- S16 Apple, App Review Guidelines : https://developer.apple.com/app-store/review/guidelines/
- S17 Flathub, Requirements : https://docs.flathub.org/docs/for-app-authors/requirements
- S18 Microsoft, ouvrir un compte développeur (maj 2026-10-29) : https://learn.microsoft.com/en-us/windows/apps/publish/partner-center/open-a-developer-account
- S19 Microsoft, publier sur le Store (maj 2026-08-24) : https://learn.microsoft.com/en-us/windows/apps/publish/get-started ; certification MSI/EXE : https://learn.microsoft.com/en-us/windows/apps/publish/publish-your-app/msi/app-certification-process
- S20 Microsoft, réputation SmartScreen (maj 2026-08-17) : https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation
- S21 winget, dépôt (maj 2026-07-14) : https://learn.microsoft.com/en-us/windows/package-manager/package/repository ; politiques : https://learn.microsoft.com/en-us/windows/package-manager/package/windows-package-manager-policies
- S22 Azure Artifact Signing, démarrage et FAQ (maj 2026-11-20) : https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart ; https://learn.microsoft.com/en-us/azure/artifact-signing/faq
- S23 Certum Open Source Code Signing : https://shop.certum.eu/open-source-code-signing.html
- S24 SignPath Foundation : https://signpath.org/terms
- S25 Apple Developer Program : https://developer.apple.com/programs/whats-included/ ; https://developer.apple.com/support/compare-memberships/
- S26 Apple, Gatekeeper macOS 15 : https://developer.apple.com/news/?id=saqachfa
- S27 Apple, Small Business Program : https://developer.apple.com/app-store/small-business-program/
- S28 GitHub Releases : https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases
- S29 itch.io, paiements et FAQ : https://itch.io/docs/creators/payments ; https://itch.io/docs/creators/faq
- S30 Gumroad, tarifs : https://gumroad.com/pricing
- S31 Lemon Squeezy, tarifs (bandeau de fermeture) : https://www.lemonsqueezy.com/pricing
- S32 Stripe Managed Payments : https://stripe.com/en-fr/managed-payments ; éligibilité : https://docs.stripe.com/payments/managed-payments/eligibility
- S33 Paddle : https://www.paddle.com/pricing ; pays : https://www.paddle.com/help/start/intro-to-paddle/which-countries-are-supported-by-paddle ; vérification : https://developer.paddle.com/partners/embed-billing/seller-go-live/verify-seller
- S34 Polar.sh : https://polar.sh/resources/pricing
- S35 Payhip : https://payhip.com/pricing
- S36 Setapp : https://setapp.com/developers
- S37 GitHub Sponsors : https://docs.github.com/en/sponsors/getting-started-with-github-sponsors/about-github-sponsors
- S38 Liberapay, FAQ : https://liberapay.com/about/faq
- S39 Ko-fi, aide (lue par moteur de recherche, page refusée) : https://help.ko-fi.com/hc/en-us/articles/360002506494
- S40 Buy Me a Coffee : https://help.buymeacoffee.com/en/articles/8105744
- S41 Patreon : https://www.patreon.com/pricing
- S42 Open Collective : https://opencollective.com/europe/apply ; https://docs.opencollective.com/help/fiscal-hosts/fiscal-hosts
- S43 Ulule : https://support.ulule.com/hc/en-us/articles/211812409 (barème relevé chez un tiers, nov. 2026)
- S44 Kickstarter : https://help.kickstarter.com/hc/en-us/articles/115005028634-What-are-the-fees
- S45 NLnet (2026-09-03 et 2026-06-01) : https://nlnet.nl/news/2026/20260903-call.html ; https://nlnet.nl/news/2026/20260601-call.html
- S46 Prototype Fund, FAQ : https://prototypefund.de/en/faq
- S47 Sovereign Tech : https://sovereign.tech/programs/fund
- S48 Jellyfin, Open Collective (date du relevé inconnue) : https://opencollective.com/jellyfin
- S49 VideoLAN, don au HCR : https://images.videolan.org/press/unhcr.html
- S50 Kodi Foundation, ProPublica : https://projects.propublica.org/nonprofits/organizations/474565769
- S51 IINA : https://github.com/sponsors/iina ; https://iina.io/release-note/1.4.0.html
- S52 Infuse Pro, prix App Store US (agrégateur tiers, avril 2026) : https://apppricinglab.com/app/apple/1136220934
- S53 Plex, billet officiel (illisible, HTTP 403 ; chiffres relevés chez un tiers) : https://plex.tv/blog/important-2025-plex-updates/
- S54 ChartMogul, rapport de conversion SaaS 2026 : https://chartmogul.com/reports/saas-conversion-report/
- S55 Justice.fr, agent public et micro-entrepreneur : https://www.justice.fr/fiche/cumuler-statuts-agent-public-micro-entrepreneur
- S56 Seban & Associés (2024-04-11) : https://www.seban-associes.avocat.fr/precision-sur-la-possibilite-de-production-des-oeuvres-de-lesprit-par-un-agent-public/
- S57 Service-public, micro-entreprise (vérifiée le 2026-05-13) : https://entreprendre.service-public.gouv.fr/vosdroits/F23267
- S58 Service-public, franchise de TVA (vérifiée le 2026-01-01) : https://entreprendre.service-public.gouv.fr/vosdroits/F21746
- S59 impots.gouv, TVA e-commerce et guichet unique : https://www.impots.gouv.fr/professionnel/suis-je-concerne-0
- S60 Revendeur officiel : https://docs.lemonsqueezy.com/help/payments/sales-tax-vat ; https://paddle.com/support/what-is-a-merchant-of-record/
- S61 impots.gouv, don manuel : https://www.impots.gouv.fr/particulier/don-manuel
- S62 Snap Store, ticket Launchpad : https://bugs.launchpad.net/snapstore/+bug/1799845
- S63 KDE, Flathub et paiements (2025-11-23) : https://planet.kde.org/siosms-blog-2025-11-23-how-do-we-keep-apps-maintained-on-flathub-or-building-a-more-respectful-app-store

Recherches menées par trois sous-agents (pages officielles d'abord) ; la fermeture de Lemon Squeezy et le tarif de
Stripe Managed Payments ont été relus une seconde fois. Plusieurs pages officielles ont refusé la lecture
(Ko-fi, Plex, Légifrance, Tipeee) : les chiffres correspondants sont marqués « non vérifié ».
