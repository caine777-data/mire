"""
Images de la page publique, tirées des captures de capturer.py (python du système : Pillow).

Les chaînes sont coupées juste sous leur bandeau : la barre de lecture donne l'heure du poste, qui contredirait l'heure figée.
Lancement : python outils/demo/preparer_site.py <captures> <dossier images du site>
"""

import sys
from pathlib import Path

from PIL import Image

BAS_DU_BANDEAU = 696
QUALITE = 86

captures, sortie = Path(sys.argv[1]), Path(sys.argv[2])
for nom in ("guide", "films", "canape", "chaine_1", "chaine_3", "chaine_5", "chaine_12", "chaine_13"):
    image = Image.open(captures / f"{nom}.png").convert("RGB")
    if nom.startswith("chaine_"):
        image = image.crop((1, 4, 1601, BAS_DU_BANDEAU))       # la fenêtre laisse un filet noir sur ses bords
    image.save(sortie / f"{nom}.jpg", quality=QUALITE, progressive=True)
    print(nom, image.size, (sortie / f"{nom}.jpg").stat().st_size // 1024, "Ko")
