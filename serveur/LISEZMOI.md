# Mire serveur

Première brique du serveur léger : la bibliothèque servie sur le réseau local, à lire dans le
navigateur d'un téléphone ou d'une tablette. Deux façons de s'en servir.

## 1. Depuis un poste Mire allumé (rien à installer)

Réglages, Télécommande : « Piloter Mire depuis un téléphone » sur Oui, puis « Regarder sur le
téléphone ou la tablette » sur Oui. Sur le téléphone, l'onglet « Bibliothèque » montre les rayons.
« Lire ici » lit dans le navigateur, « Lire sur le poste » lance la lecture sur le poste.

## 2. Sans fenêtre, sur un poste ou un NAS

    python appli/serveur.py --donnees DOSSIER --dossier "Films=CHEMIN" --dossier "Séries=CHEMIN"

Le serveur tient son propre index dans DOSSIER. L'adresse et le code à donner au téléphone
s'affichent dans la console (le code change après chaque appareil relié). `--synchro DOSSIER`
le fait participer à la synchronisation des positions, comme un poste.

En conteneur : `docker compose -f serveur/docker-compose.yml up -d --build`, puis
`docker compose -f serveur/docker-compose.yml logs` pour lire l'adresse et le code.
**Le conteneur n'a pas encore été essayé** : seul le lancement direct sous Windows l'a été.

## Limites connues

- Lecture directe, sans conversion : le navigateur lit ce qu'il connaît (MP4 H.264 et AAC presque
  partout ; MKV, HEVC, AC-3 ou DTS selon l'appareil). Sinon la page le dit et propose le poste.
- Pas de sous-titres ni de choix de piste son dans le navigateur.
- Les postes Mire ne lisent pas encore la bibliothèque d'un serveur : chacun garde la sienne, les
  positions passent par le dossier de synchronisation.
- HTTP sur le réseau local seulement. Ne pas ouvrir ce port sur Internet.
