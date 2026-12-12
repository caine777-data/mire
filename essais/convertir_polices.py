"""Convertit les polices woff2 de la maquette en ttf, que Qt sait charger à coup sûr."""
import sys
from fontTools.ttLib import TTFont
for source, sortie in zip(sys.argv[1::2], sys.argv[2::2]):
    police = TTFont(source)
    police.flavor = None
    police.save(sortie)
    axes = [a.axisTag for a in police["fvar"].axes] if "fvar" in police else []
    print(sortie, "axes variables :", axes)
