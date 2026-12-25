"""
Contrôle du paquet Mac, juste après sa compilation : Mire.app se suffit-elle, et que contient-elle ?

Deux choses que la machine de compilation ne montre pas d'elle-même. Une bibliothèque restée liée à Homebrew marche là-bas,
où Homebrew est installé, et empêche Mire de s'ouvrir partout ailleurs. Et la licence LGPL de mpv et de FFmpeg demande de
livrer son texte et la liste de ce qui les accompagne (pour Windows, voir .github/workflows/libmpv.yml).

Lancement, sur un Mac : python outils/paquet_mac.py dist/Mire.app   (code de sortie 1 si un lien sort du paquet)
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).parent.parent
TEXTE_LGPL = RACINE / "appli" / "licences" / "LGPL-2.1.txt"
# Ce qu'un programme peut chercher hors de son paquet : le système. Tout autre chemin absolu n'existe que sur cette machine.
DU_SYSTEME = ("/usr/lib/", "/System/")
# Homebrew donne une licence par paquet ; la bibliothèque qu'on en tire a parfois la sienne. Pour fribidi, seuls des
# fichiers de son programme en ligne de commande (bin/getopt*) sont sous GPL : lu dans les sources 1.0.18, 2026-12-25.
LICENCES_PROPRES = {"libintl": "LGPL-2.1-or-later", "libfribidi": "LGPL-2.1-or-later"}
_GPL = re.compile(r"\bGPL-")        # « LGPL- » n'y répond pas : le L touche le G


def liens_hors_du_paquet(sortie_otool: str, nom_propre: str = "") -> list[str]:
    """Les chemins de « otool -L » qui ne mènent ni dans le paquet (« @rpath/… »), ni dans le système.

    « nom_propre » : le nom qu'une bibliothèque se donne à elle-même, que otool liste avec les autres sans que rien l'utilise.
    """
    liens = [ligne.strip().split(" (compat")[0] for ligne in sortie_otool.splitlines() if ligne[:1].isspace()]
    return [lien for lien in liens if lien.startswith("/") and not lien.startswith(DU_SYSTEME) and lien != nom_propre]


def licence_de(bibliotheque: str, licence_du_paquet: str) -> str:
    return LICENCES_PROPRES.get(bibliotheque.split(".")[0], licence_du_paquet or "licence non indiquée")


def impose_la_gpl(licence: str) -> bool:
    """Vrai si aucune des licences au choix (« MIT or GPL-2.0-only ») n'évite la GPL."""
    return all(_GPL.search(choix) for choix in re.split(r"\s+or\s+", licence, flags=re.I))


def _lire(*commande: str) -> str:
    return subprocess.run(commande, capture_output=True, text=True, check=True).stdout


def binaires(paquet: Path) -> list[Path]:
    """Le programme et les bibliothèques du paquet ; un raccourci vers l'une d'elles ne compte pas deux fois."""
    trouves = [f for f in paquet.rglob("*") if f.is_file() and not f.is_symlink() and (f.suffix in (".dylib", ".so") or f.parent.name == "MacOS")]
    # Les bibliothèques de Qt n'ont pas d'extension : « QtCore.framework/Versions/A/QtCore ».
    return sorted(trouves + [f for f in paquet.rglob("*.framework/Versions/*/*") if f.is_file() and not f.is_symlink() and not f.suffix])


def paquets_homebrew() -> dict[str, tuple[str, str, str]]:
    """Nom de chaque bibliothèque installée par Homebrew -> (paquet, version, licence)."""
    connus = {}
    cave = Path(_lire("brew", "--cellar").strip())
    for formule in json.loads(_lire("brew", "info", "--json=v2", "--installed"))["formulae"]:
        for installee in formule["installed"]:
            for fichier in (cave / formule["name"] / installee["version"]).rglob("*.dylib"):
                connus[fichier.name] = (formule["name"], installee["version"], formule.get("license") or "")
    return connus


def liste_des_licences(noms: list[str], connus: dict[str, tuple[str, str, str]], versions: dict[str, str]) -> tuple[str, list[str]]:
    """Le texte de LICENCES.txt, et les bibliothèques à revoir parce qu'elles imposeraient la GPL."""
    lignes = ["Bibliothèques livrées avec Mire pour Mac", "",
              f"mpv {versions['mpv']}, compilé avec -Dgpl=false (LGPL-2.1-or-later) : https://github.com/mpv-player/mpv",
              f"FFmpeg {versions['ffmpeg']}, sans --enable-gpl ni --enable-nonfree (LGPL-2.1-or-later) : https://ffmpeg.org",
              "Qt et PySide6 (LGPL-3.0-only) : https://www.qt.io", "Le texte de la LGPL 2.1 est dans LGPL-2.1.txt, à côté de ce fichier.", "",
              "Bibliothèques reprises telles quelles de Homebrew (paquet, version, licence) :"]
    a_revoir = []
    for nom in sorted(set(noms) & set(connus)):
        paquet, version, licence = connus[nom]
        licence = licence_de(nom, licence)
        lignes.append(f"  {nom} : {paquet} {version}, {licence}")
        if impose_la_gpl(licence):
            a_revoir.append(f"{nom} ({licence})")
    return "\n".join(lignes) + "\n", a_revoir


def main() -> int:
    paquet, versions = Path(sys.argv[1]), {"mpv": sys.argv[2], "ffmpeg": sys.argv[3]}
    fichiers = binaires(paquet)
    echappes = []
    for fichier in fichiers:
        nom_propre = _lire("otool", "-D", str(fichier)).splitlines()[-1].strip()
        echappes += [f"{fichier.relative_to(paquet)} -> {lien}" for lien in liens_hors_du_paquet(_lire("otool", "-L", str(fichier)), nom_propre)]
    for lien in echappes:
        print(f"::error::Lien hors du paquet : {lien}")
    texte, a_revoir = liste_des_licences([f.name for f in fichiers], paquets_homebrew(), versions)
    for bibliotheque in a_revoir:
        print(f"::warning::Licence à revoir avant de publier : {bibliotheque}")
    ressources = paquet / "Contents" / "Resources"
    (ressources / "LICENCES.txt").write_text(texte, encoding="utf-8")
    shutil.copy(TEXTE_LGPL, ressources)
    print(texte)
    print(f"{len(fichiers)} fichiers contrôlés, {len(echappes)} lien(s) hors du paquet.")
    return 1 if echappes else 0


if __name__ == "__main__":
    sys.exit(main())
