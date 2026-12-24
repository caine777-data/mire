"""
Constantes partagées entre bibliotheque.py et les modules qui en ont été tirés.

Rayons, états de fiche, colonnes des cartes et bornes d'un dossier : tout ce que plusieurs de ces
modules lisent. Aucune dépendance : ce module ne s'appuie sur aucun autre module de Mire.
"""


EXTENSIONS_AUDIO = {
    ".mp3", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".aiff", ".aif", ".wma", ".ac3", ".dts",
    ".mka", ".mp2", ".ape", ".wv", ".alac", ".dsf",
}

RAYON_FILMS = "Films"
RAYON_SERIES = "Séries"
RAYON_PERSO = "Vidéos perso"
# Les rayons qui reçoivent des fiches de film : Films et les catégories personnelles (voir categories.py),
# c'est-à-dire tout rayon qui n'est pas l'un de ces trois-là.
A_FICHES_DE_FILM = "rayon NOT IN ('Séries', 'Vidéos perso', 'Musique')"

# Tout ce qui se trouve sous un dossier : un intervalle sur le chemin, que l'index de la clé sait suivre
# (un LIKE relit toute la table). La borne haute est le préfixe suivi du plus grand caractère possible.
SOUS_DOSSIER = "chemin >= ? AND chemin < ?"
FIN_DE_PREFIXE = chr(0x10FFFF)
PREFIXE_SERIE = "serie:"   # « chemin » d'une carte qui représente une série entière
PREFIXE_SAISON = "saison:"  # « saison:2:Nom de la série » : une saison entière, pour « Marquer la saison comme vue »
RAYON_MUSIQUE = "Musique"
RAYON_ATTENTE = "attente"       # « rayon » de l'attente du film du soir (chaines.py) : elle n'a aucun fichier à lire
SEPARATEUR_NOMS = ", "      # les genres et les réalisateurs sont rangés « A, B » (voir fiches.realisateur_de)
GENRE_RADIO = "radio"       # un flux en ligne ; son « chemin » est l'adresse du flux. Montré dans la page Chaînes.

# États de la fiche en ligne d'un titre (colonne fiche_etat ; voir fiches.py).
FICHE_A_CHERCHER = 0
FICHE_TROUVEE = 1         # trouvée par la recherche automatique
FICHE_INTROUVABLE = 2     # la recherche n'a rien rendu d'assez sûr
FICHE_CHOISIE = 3         # choisie à la main : se rafraîchit par son identifiant, jamais par une nouvelle recherche
FICHE_REFUSEE = 4         # l'utilisateur n'en veut pas : on ne cherche plus
SEUIL_REPRISE_S = 30          # en dessous, on considère que le titre n'a pas été commencé
COLONNES = ("chemin", "titre", "sous_titre", "rayon", "genre", "duree", "position", "vu", "vignette", "serie", "saison", "episode", "versions")
