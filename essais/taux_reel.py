"""
Mesure sur une vraie bibliothèque : combien de titres reçoivent une fiche TMDB.

Lit seulement les noms de fichiers des dossiers donnés, les fait comprendre par
mire.noms, puis interroge TMDB comme le ferait l'appli. N'écrit rien dans Mire ni
dans les dossiers parcourus : seulement son rapport. Les noms de fichiers partent
chez TMDB, donc ne lui donner que des dossiers de films ou de séries.

Usage : python essais/taux_reel.py rapport.txt DOSSIER Films|Séries [DOSSIER rayon…]
Lignes du rapport : « ok » (titre exact), « ok~ » (retenu sans titre identique, à relire), « RIEN ».
"""

import os
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "appli"))
os.environ["PATH"] = str(RACINE / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from mire import fiches  # noqa: E402
from mire.bibliotheque import EXTENSIONS_VIDEO  # noqa: E402
from mire.noms import analyser  # noqa: E402

RAYON_SERIES = "Séries"


def cibles(dossier: Path, rayon: str) -> list[tuple[str, str, int]]:
    """(nom affiché, titre lu, année) : un par film, un seul par série."""
    trouvees: dict[str, tuple[str, str, int]] = {}
    for fichier in sorted(dossier.rglob("*")):
        if fichier.suffix.lower() not in EXTENSIONS_VIDEO:
            continue
        identite = analyser(fichier.stem, (fichier.parent.name, fichier.parent.parent.name))
        if rayon == RAYON_SERIES:
            if identite.est_un_episode:
                trouvees.setdefault(identite.titre, (identite.titre, identite.titre, 0))
        elif not identite.est_un_episode:
            trouvees[str(fichier)] = (fichier.name, identite.titre, identite.annee or 0)
    return list(trouvees.values())


def main() -> None:
    cle = fiches.lire_cle()
    with open(sys.argv[1], "w", encoding="utf-8") as rapport:
        for dossier, rayon in zip(sys.argv[2::2], sys.argv[3::2]):
            debut, trouves, liste = time.time(), 0, cibles(Path(dossier), rayon)
            est_une_serie = rayon == RAYON_SERIES
            for nom, titre, annee in liste:
                resultat = fiches.chercher(titre, annee, est_une_serie, cle)
                if resultat is None:
                    rapport.write(f"RIEN | {nom} | lu : {titre} {annee or ''}\n")
                    continue
                trouves += 1
                noms_tmdb = (resultat.get("name" if est_une_serie else "title") or "", resultat.get("original_name" if est_une_serie else "original_title") or "")
                exact = fiches.normaliser(titre) in (fiches.normaliser(n) for n in noms_tmdb)
                date = (resultat.get("first_air_date" if est_une_serie else "release_date") or "")[:4]
                rapport.write(f"{'ok  ' if exact else 'ok~ '} | {nom} | lu : {titre} {annee or ''} | {noms_tmdb[0]} ({date})\n")
            bilan = f"BILAN {dossier} ({rayon}) : {trouves} fiches sur {len(liste)} en {time.time() - debut:.0f} s"
            rapport.write(bilan + "\n")
            print(bilan, flush=True)


if __name__ == "__main__":
    main()
