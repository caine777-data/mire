"""
Frise du rayon Vidéos perso : années, mois, et « moments ».

Un moment réunit les clips tournés le même jour (heure locale), dans l'ordre du tournage, pour les lire
d'une traite. Ce module ne fait que du calcul à partir de lignes déjà lues en base : ni disque, ni Qt,
il se teste seul (essais/test_moments.py). La date de chaque clip vient de dates.py.
"""

from collections import Counter
from datetime import date, datetime

from mire import temps
from mire.langue import tr

# « Ce jour-là » : un moment d'une année passée, à ce nombre de jours près. Le jour exact tombe trop rarement juste.
ECART_CE_JOUR_LA = 3
SANS_DATE = 0       # année donnée aux clips dont on ne sait rien : ils ferment la frise, sous leur propre titre


def _clip(video: dict) -> dict:
    """Ce que l'interface montre d'un clip dans un moment ouvert."""
    heure = ""
    if video["tournage"]:
        quand = datetime.fromtimestamp(video["tournage"])
        heure = temps.heure_au_cadran(quand.hour * temps.MINUTES_PAR_HEURE + quand.minute)
    return {"chemin": video["chemin"], "titre": video["titre"], "heure": heure, "duree": video["duree"], "vignette": video["vignette"],
            "etiquettes": video.get("etiquettes", [])}


def _moment(jour: date | None, videos: list[dict]) -> dict:
    """Un jour de tournage et ses clips, du premier au dernier tourné."""
    clips = [_clip(v) for v in sorted(videos, key=lambda v: (v["tournage"], v["chemin"]))]
    return {
        "cle": jour.isoformat() if jour else "",
        "jour": temps.jour_et_mois(jour) if jour else tr("moments", "Sans date"),
        "date": temps.date_dite(jour) if jour else tr("moments", "Sans date"),
        "annee": jour.year if jour else SANS_DATE,
        "debut": clips[0]["heure"], "fin": clips[-1]["heure"],
        "duree": sum(c["duree"] for c in clips),
        # Les étiquettes du moment : celles d'au moins un de ses clips, les plus portées d'abord.
        "etiquettes": [nom for nom, _ in Counter(n for c in clips for n in c["etiquettes"]).most_common()],
        "clips": clips,
    }


def moments_par_jour(videos: list[dict]) -> list[dict]:
    """Tous les moments, du plus récent au plus ancien ; les clips sans date forment un dernier moment."""
    par_jour: dict[date | None, list[dict]] = {}
    for video in videos:
        jour = datetime.fromtimestamp(video["tournage"]).date() if video["tournage"] else None
        par_jour.setdefault(jour, []).append(video)
    dates = sorted((j for j in par_jour if j), reverse=True)
    return [_moment(j, par_jour[j]) for j in dates] + ([_moment(None, par_jour[None])] if None in par_jour else [])


def ecart_au_jour(aujourdhui: date, jour: date) -> int:
    """Nombre de jours entre aujourd'hui et l'anniversaire le plus proche de ce jour (le 29 février se fête le 28)."""
    ecarts = []
    for annee in (aujourdhui.year - 1, aujourdhui.year, aujourdhui.year + 1):
        try:
            anniversaire = jour.replace(year=annee)
        except ValueError:      # 29 février d'une année non bissextile
            anniversaire = jour.replace(year=annee, day=28)
        ecarts.append(abs((anniversaire - aujourdhui).days))
    return min(ecarts)


def moment_de_ce_jour(moments: list[dict], aujourdhui: date) -> dict:
    """Le moment d'une année passée le plus proche de la date du jour, avec sa phrase ; {} s'il n'y en a pas."""
    candidats = []
    for moment in moments:
        if not moment["cle"] or moment["annee"] >= aujourdhui.year:
            continue
        ecart = ecart_au_jour(aujourdhui, date.fromisoformat(moment["cle"]))
        if ecart <= ECART_CE_JOUR_LA:
            # À écart égal, le plus récent : c'est le souvenir le plus net.
            candidats.append((ecart, -moment["annee"], moment))
    if not candidats:
        return {}
    moment = min(candidats, key=lambda c: c[:2])[2]
    annees = aujourdhui.year - moment["annee"]
    return {**moment, "phrase": tr("moments", "Ce jour-là, il y a un an") if annees == 1 else tr("moments", "Ce jour-là, il y a {} ans").format(annees)}


def composer_frise(videos: list[dict], aujourdhui: date) -> dict:
    """La frise telle que l'interface la déroule : une ligne par année, puis une par mois avec ses moments.

    Rend {"lignes": [...], "ceJour": moment ou {}}. Une ligne d'année : {"type": "annee", "titre", "nombre",
    "duree"} ; une ligne de mois : {"type": "mois", "nom", "moments"}. Les lignes sont à plat pour qu'une
    liste ne construise que ce qui est à l'écran, même avec des années de vidéos.
    """
    moments = moments_par_jour(videos)
    lignes: list[dict] = []
    annee_en_cours, mois_en_cours = None, None
    for moment in moments:
        mois = int(moment["cle"][5:7]) if moment["cle"] else 0
        if moment["annee"] != annee_en_cours:
            annee_en_cours, mois_en_cours = moment["annee"], None
            lignes.append({"type": "annee", "titre": str(moment["annee"]) if moment["cle"] else tr("moments", "Sans date"), "nombre": 0, "duree": 0.0})
            entete = lignes[-1]
        if mois != mois_en_cours:
            mois_en_cours = mois
            lignes.append({"type": "mois", "nom": temps.mois(mois).capitalize() if mois else "", "moments": []})
        lignes[-1]["moments"].append(moment)
        entete["nombre"] += len(moment["clips"])
        entete["duree"] += moment["duree"]
    return {"lignes": lignes, "ceJour": moment_de_ce_jour(moments, aujourdhui)}
