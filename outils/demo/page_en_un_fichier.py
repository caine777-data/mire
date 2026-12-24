"""
Rassemble la page publique, ses images et ses polices dans un seul fichier HTML, pour l'envoyer ou l'ouvrir sur un téléphone.

Lancement : python outils/demo/page_en_un_fichier.py <dossier du site> <fichier.html>
"""

import base64
import mimetypes
import re
import sys
from pathlib import Path

site, sortie = Path(sys.argv[1]), Path(sys.argv[2])


def en_ligne(trouve: re.Match) -> str:
    chemin = site / trouve.group(0)
    nature = mimetypes.guess_type(chemin.name)[0] or "font/ttf"
    return f"data:{nature};base64,{base64.b64encode(chemin.read_bytes()).decode()}"


page = (site / "index.html").read_text(encoding="utf-8")
sortie.write_text(re.sub(r"(?:images|polices)/[\w.]+", en_ligne, page), encoding="utf-8")
print(sortie, sortie.stat().st_size // 1024, "Ko")
