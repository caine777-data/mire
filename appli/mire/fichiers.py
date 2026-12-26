"""Écrire dans le dossier des données : un petit fichier sans risque de le laisser à moitié écrit, et un dossier qui s'y refuse."""

import os
from pathlib import Path

from mire.langue import tr


def remplacer_texte(fichier: Path, texte: str) -> None:
    """Écrit le texte dans un fichier voisin, puis le met à la place de l'ancien d'un seul geste.

    Coupure de courant ou disque plein au milieu : l'ancien fichier est intact. Lève OSError si l'écriture échoue.
    """
    provisoire = fichier.with_suffix(".tmp")
    provisoire.write_text(texte, encoding="utf-8")
    os.replace(provisoire, fichier)


def dossier_inscriptible(dossier: Path) -> bool:
    """Vrai si l'on peut écrire dans ce dossier. On essaie pour de vrai : sous Windows, les droits annoncés ne disent pas tout."""
    temoin = dossier / f"mire.essai.{os.getpid()}"
    try:
        temoin.write_bytes(b"x")
        temoin.unlink()
    except OSError:
        return False
    return True


def message_dossier_refuse(dossier: Path) -> str:
    return tr("fichiers", "Mire ne peut pas écrire dans son dossier de données : {dossier}\n\nVérifiez les droits de ce dossier "
                          "et la place libre sur le disque, puis relancez Mire.").format(dossier=dossier)
