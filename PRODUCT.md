# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Appli de bureau en PySide6 + Qt Quick (QML) + libmpv, choisie après banc d'essai (voir AGENTS.md). Les maquettes sont en HTML/CSS statique, un seul fichier, pour valider l'ergonomie et le style avant le QML.

## Users

Diffusion publique visée (studio Icare & Dédale), donc des inconnus non techniciens. Deux situations d'usage dans la même appli : au bureau, à la souris, devant un écran d'ordinateur ; dans le salon, depuis le canapé, sur une télé, aux flèches ou à la télécommande. Ils possèdent leurs fichiers (films, séries, musique, vidéos personnelles) sur un disque local ou un NAS.

## Product Purpose

Lire les vidéos et les sons que l'on possède, les retrouver et les organiser en playlists, à la manière d'un PowerDVD ou d'un home cinéma. Aucun usage ne domine : films, vidéos personnelles et musique doivent être servis au même niveau d'excellence.

## Positioning

Un lecteur sans serveur pour sa propre collection : la bibliothèque partagée est un fichier posé sur le NAS, l'index local s'affiche même quand le NAS dort, et les vidéos personnelles sont traitées au même rang que les films du commerce.

## Operating Context

Fichiers locaux et chemins réseau (NAS Synology). Écrans de 13 pouces à la télé du salon. Lecture le soir comme en journée.

## Capabilities and Constraints

Fonctions retenues (détail dans AGENTS.md) : médiathèque avec jaquettes et métadonnées, reprise de lecture, vidéos personnelles (date, étiquettes), sous-titres générés en local et traduction, recherche dans ce qui est dit, dialogues audibles et mode nuit, playlists mixtes vidéo et son, playlists par règles, extraits et signets, bibliothèque partagée sur le NAS, mode déplacement hors ligne, tolérance à la veille du NAS, égaliseur, réglages d'image (grain, couleurs, format 4/3).

Contraintes : Windows et Mac ; interface fluide à la cadence de l'écran ; thèmes clair et sombre ; interface simple pour non-techniciens.

Nom proposé : Mire (accord de principe de l'utilisateur avec la direction du même nom, à confirmer avant toute diffusion).

## Brand Commitments

Éditeur : studio Icare & Dédale. Textes d'interface en français, vouvoiement, sans jargon. Aucun autre engagement visuel établi.

## Evidence on Hand

Aucune jaquette, capture ou contenu réel : les maquettes emploient des titres et des visuels inventés, à ne pas présenter comme réels.

## Product Principles

- Reprendre en un geste : ce qu'on regardait est toujours à portée immédiate.
- Le contenu de l'utilisateur d'abord : ses fichiers, son classement, pas un catalogue imposé.
- Une seule appli, deux distances : la même structure au bureau et depuis le canapé.
- Jamais bloqué par le réseau : la bibliothèque reste consultable NAS éteint.

## Accessibility & Inclusion

Navigation complète au clavier et aux flèches, focus toujours visible, texte lisible à trois mètres en affichage canapé, mouvements réduits respectés.
