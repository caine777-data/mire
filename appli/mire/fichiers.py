"""Écriture d'un petit fichier de données sans risque de le laisser à moitié écrit."""

import os
from pathlib import Path


def remplacer_texte(fichier: Path, texte: str) -> None:
    """Écrit le texte dans un fichier voisin, puis le met à la place de l'ancien d'un seul geste.

    Coupure de courant ou disque plein au milieu : l'ancien fichier est intact. Lève OSError si l'écriture échoue.
    """
    provisoire = fichier.with_suffix(".tmp")
    provisoire.write_text(texte, encoding="utf-8")
    os.replace(provisoire, fichier)
