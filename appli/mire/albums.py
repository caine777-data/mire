"""
Albums du rayon Musique (audit designer 0.61, P3) : les morceaux se regroupent par dossier, comme la chaîne Musique
le fait depuis la 0.39.0. Un dossier est un album ; son nom est l'album le plus cité par les étiquettes de ses
morceaux, sinon le nom du dossier. Règles pures, sans base ni interface : bibliotheque.py fournit les lignes.
"""

from collections import Counter
from pathlib import PureWindowsPath

from mire.langue import tr

PREFIXE = "album:"              # chemin d'une carte d'album : « album:<dossier> »
PISTE_INCONNUE = 10_000         # un morceau sans numéro de piste passe après les autres


def dossier_de(chemin: str) -> str:
    """Le dossier d'un morceau. Les chemins rangés mêlent « / » et « \\ » : on les lit à la façon de Windows,
    qui accepte les deux, et on rend le dossier avec des barres obliques inverses.

    Même résultat que str(PureWindowsPath(chemin).parent), voir test_albums.py, mais par découpe de chaîne :
    PureWindowsPath coûtait 1,6 s pour 80 000 morceaux à chaque ouverture du rayon (audit de rapidité 0.65, I3).
    Une racine garde sa barre finale, comme chez PureWindowsPath : « C:\\ », « \\\\nas\\partage\\ », « \\ ».
    """
    tete = chemin.replace("/", "\\").rpartition("\\")[0]
    if not tete:
        return "\\" if chemin[:1] in "/\\" and chemin else "."
    if tete.endswith(":") and len(tete) == 2:
        return tete + "\\"
    if tete.startswith("\\\\") and tete.count("\\") == 3:
        return tete + "\\"
    return tete


def sous_le_dossier(dossier: str) -> tuple[str, str]:
    """Bornes d'une comparaison « replace(chemin, '/', '\\') BETWEEN ? AND ? » : tout ce qui est sous ce dossier."""
    prefixe = dossier if dossier.endswith("\\") else dossier + "\\"
    return prefixe, prefixe + chr(0x10FFFF)


def ordre_des_pistes(morceau: dict) -> tuple:
    return (morceau.get("piste") or PISTE_INCONNUE, (morceau.get("titre") or "").casefold())


def regrouper(morceaux: list[dict]) -> list[dict]:
    """Une carte par album, rangées par artiste puis par nom.

    Chaque morceau porte chemin, titre, artiste, album, annee, piste, vignette, duree, vu. Une carte porte les clés
    d'une ligne de la grille (chemin, titre, sous_titre, rayon, genre, duree, position, vu, vignette) et le nombre de
    morceaux. L'image est celle du premier morceau, dans l'ordre des pistes, qui en a une ; « image_de » est son
    chemin, dont le téléphone tire la clé de l'image.
    """
    par_dossier: dict[str, list[dict]] = {}
    for morceau in morceaux:
        par_dossier.setdefault(dossier_de(morceau["chemin"]), []).append(morceau)
    # Chaque carte avec son rang : les albums à plusieurs artistes, ou sans artiste, ferment la marche.
    classees = []
    for dossier, pistes in par_dossier.items():
        pistes.sort(key=ordre_des_pistes)
        illustre = next((p for p in pistes if p.get("vignette")), None)
        noms = Counter(p["album"] for p in pistes if p.get("album"))
        artistes = {p["artiste"].strip() for p in pistes if (p.get("artiste") or "").strip()}
        seul_artiste = len(artistes) == 1
        varies = tr("albums", "Artistes variés")
        artiste = artistes.pop() if seul_artiste else varies if artistes else ""
        annees = [p["annee"] for p in pistes if p.get("annee")]
        titre = noms.most_common(1)[0][0] if noms else PureWindowsPath(dossier).name
        rang = (not seul_artiste or artiste == varies, artiste.casefold(), titre.casefold())
        classees.append((rang, {
            "chemin": PREFIXE + dossier,
            "titre": titre,
            "sous_titre": artiste,
            "rayon": pistes[0].get("rayon", "Musique"), "genre": "album",
            "duree": sum(p.get("duree") or 0.0 for p in pistes), "position": 0.0,
            "vu": all(p.get("vu") for p in pistes),
            "vignette": illustre["vignette"] if illustre else "",
            "image_de": illustre["chemin"] if illustre else "",
            "annee": min(annees) if annees else 0,
            "nombre": len(pistes),
        }))
    classees.sort(key=lambda classee: classee[0])
    return [carte for _rang, carte in classees]
