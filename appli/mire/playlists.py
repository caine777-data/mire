"""
Playlists : leur chargement, leur rangement en base et celles qui se composent seules par des règles.

Les règles pures (la phrase, le tri, les choix du menu) sont dans regles.py ; ce module les applique à la
base et tient à jour les listes que l'interface affiche. La bibliothèque est passée en paramètre.
"""

import time
import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING

from mire import etiquettes, regles
from mire.constantes import COLONNES, GENRE_RADIO
from mire.langue import tr

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque


def toucher(biblio: "Bibliotheque", identifiant: int) -> None:
    # La date de modification départage les postes à la synchronisation.
    biblio._base.execute("UPDATE playlists SET modifie = ? WHERE id = ?", (time.time(), identifiant))


def charger_playlists(biblio: "Bibliotheque") -> None:
    lignes = [dict(ligne) for ligne in biblio._base.execute(
        # Compté dans « presents », comme la liste ouverte : un profil enfant lisait « 3 éléments » devant une page vide.
        "SELECT p.id AS identifiant, p.nom AS nom, COUNT(m.chemin) AS nombre, p.regle != '' AS parRegles FROM playlists p "
        "LEFT JOIN elements e ON e.playlist = p.id LEFT JOIN presents m ON m.chemin = e.chemin GROUP BY p.id ORDER BY p.nom COLLATE NOCASE")]
    par_regles = [ligne for ligne in lignes if ligne["parRegles"]]
    if par_regles:
        # Une playlist par règles n'a pas d'éléments rangés : son compte est celui des titres que sa phrase retient aujourd'hui.
        medias, posees = medias_pour_regles(biblio)
        for ligne in par_regles:
            ligne["nombre"] = len(regles.choisir(medias, regle_de(biblio, ligne["identifiant"]), posees, time.time()))
    biblio.modele_playlists.charger(lignes)
    charger_elements(biblio)


def charger_elements(biblio: "Bibliotheque") -> None:
    if regle_brute(biblio, biblio._playlist_ouverte):
        medias, posees = medias_pour_regles(biblio)
        biblio.modele_elements.charger(regles.choisir(medias, regle_de(biblio, biblio._playlist_ouverte), posees, time.time()))
    else:
        colonnes = ", ".join("m." + c for c in COLONNES)
        biblio.modele_elements.charger(biblio._base.execute(
            f"SELECT {colonnes} FROM elements e JOIN presents m ON m.chemin = e.chemin WHERE e.playlist = ? ORDER BY e.rang",
            (biblio._playlist_ouverte,),
        ).fetchall())
    biblio.playlistChanged.emit()


def regle_brute(biblio: "Bibliotheque", identifiant: int) -> str:
    ligne = biblio._base.execute("SELECT regle FROM playlists WHERE id = ?", (identifiant,)).fetchone()
    return ligne["regle"] if ligne else ""


def regle_de(biblio: "Bibliotheque", identifiant: int) -> dict[str, str]:
    return regles.lire(regle_brute(biblio, identifiant))


def medias_pour_regles(biblio: "Bibliotheque") -> tuple[list[dict], dict[str, list[str]]]:
    """Tous les titres présents et leurs étiquettes : ce que les règles trient."""
    # Sans les radios : un flux ne finit jamais, il bloquerait la playlist qui le retiendrait.
    return [dict(m) for m in biblio._base.execute(f"SELECT * FROM presents WHERE genre != '{GENRE_RADIO}'")], etiquettes.par_chemin(biblio._base)


def chemins_de_playlist(biblio: "Bibliotheque", identifiant: int, titres: Callable[[], tuple] | None = None) -> list[str]:
    """Les titres d'une playlist, dans l'ordre, qu'elle soit manuelle ou par règles (pour les chaînes et les exports).

    « titres » tient lieu de medias_pour_regles : qui lit plusieurs playlists de suite évite ainsi de relire la
    bibliothèque pour chacune.
    """
    if regle_brute(biblio, identifiant):
        medias, posees = (titres or biblio.medias_pour_regles)()
        return [m["chemin"] for m in regles.choisir(medias, regle_de(biblio, identifiant), posees, time.time())]
    return [e["chemin"] for e in biblio._base.execute("SELECT chemin FROM elements WHERE playlist = ? ORDER BY rang", (identifiant,))]


def creer_par_regles(biblio: "Bibliotheque", nom: str) -> int:
    """Une playlist qui se compose seule. Sa règle de départ prend tout : on la resserre ensuite d'un appui sur la phrase."""
    identifiant = biblio._base.execute(
        "INSERT INTO playlists (nom, cle, modifie, regle) VALUES (?, ?, ?, ?)",
        (nom.strip() or "Nouvelle playlist", uuid.uuid4().hex, time.time(), regles.ecrire(regles.lire("")))).lastrowid
    biblio._base.commit()
    biblio._playlist_ouverte = identifiant
    charger_playlists(biblio)
    return identifiant


def phrase(biblio: "Bibliotheque", identifiant: int) -> list[dict]:
    """La phrase d'une playlist par règles, morceau par morceau ; liste vide pour une playlist manuelle."""
    if not regle_brute(biblio, identifiant):
        return []
    return regles.phrase(regle_de(biblio, identifiant), listes_pour_regles(biblio))


def listes_pour_regles(biblio: "Bibliotheque") -> dict[str, list[str]]:
    """Genres, séries et étiquettes de la bibliothèque : les choix des critères libres."""
    medias = [dict(m) for m in biblio._base.execute("SELECT genres, serie FROM presents")]
    return regles.listes_de(medias, [e["nom"] for e in etiquettes.connues(biblio._base)])


def choix_regle(biblio: "Bibliotheque", identifiant: int, critere: str) -> list[dict]:
    """Le menu d'une partie de la phrase : [{"code", "mots", "choisi"}]."""
    regle = regle_de(biblio, identifiant)
    return [{"code": code, "mots": mots, "choisi": code == regle.get(critere)}
            for code, mots in regles.choix(critere, regle, listes_pour_regles(biblio))]


def regler(biblio: "Bibliotheque", identifiant: int, critere: str, code: str) -> None:
    """Un choix fait dans le menu d'une partie de la phrase."""
    if not regle_brute(biblio, identifiant):
        return
    suivante = regles.regler(regle_de(biblio, identifiant), critere, code, listes_pour_regles(biblio))
    biblio._base.execute("UPDATE playlists SET regle = ? WHERE id = ?", (regles.ecrire(suivante), identifiant))
    toucher(biblio, identifiant)
    biblio._base.commit()
    charger_playlists(biblio)


def creer(biblio: "Bibliotheque", nom: str) -> int:
    identifiant = biblio._base.execute(
        "INSERT INTO playlists (nom, cle, modifie) VALUES (?, ?, ?)", (nom.strip() or "Nouvelle playlist", uuid.uuid4().hex, time.time())
    ).lastrowid
    biblio._base.commit()
    biblio._playlist_ouverte = identifiant
    charger_playlists(biblio)
    return identifiant


def refus_du_nom(biblio: "Bibliotheque", identifiant: int, nom: str) -> str:
    """Pourquoi cette playlist (0 : une nouvelle) ne peut pas porter ce nom ; "" si elle le peut."""
    nom = " ".join(nom.split())
    if not nom:
        return tr("playlists", "Donnez un nom à cette playlist.")
    # casefold plutôt que NOCASE : SQLite ne rapproche que les lettres sans accent.
    autres = biblio._base.execute("SELECT nom FROM playlists WHERE id != ?", (identifiant,))
    return tr("playlists", "Une playlist porte déjà ce nom.") if any(autre["nom"].casefold() == nom.casefold() for autre in autres) else ""


def renommer(biblio: "Bibliotheque", identifiant: int, nom: str) -> str:
    """Change le nom d'une playlist. Rend le refus à montrer, ou "" si c'est fait."""
    refus = refus_du_nom(biblio, identifiant, nom)
    if refus:
        return refus
    nom = " ".join(nom.split())
    biblio._base.execute("UPDATE playlists SET nom = ? WHERE id = ?", (nom, identifiant))
    toucher(biblio, identifiant)
    biblio._base.commit()
    charger_playlists(biblio)
    return ""


def supprimer(biblio: "Bibliotheque", identifiant: int) -> None:
    """Supprime une playlist, ici et sur les postes synchronisés. Ses titres restent dans la bibliothèque."""
    ligne = biblio._base.execute("SELECT cle FROM playlists WHERE id = ?", (identifiant,)).fetchone()
    if ligne is None:
        return
    biblio._base.execute("INSERT OR REPLACE INTO playlists_retirees VALUES (?, ?)", (ligne["cle"], time.time()))
    biblio._base.execute("DELETE FROM elements WHERE playlist = ?", (identifiant,))
    biblio._base.execute("DELETE FROM playlists WHERE id = ?", (identifiant,))
    biblio._base.commit()
    if biblio._playlist_ouverte == identifiant:
        biblio._playlist_ouverte = 0
    charger_playlists(biblio)


def ouvrir(biblio: "Bibliotheque", identifiant: int) -> None:
    biblio._playlist_ouverte = identifiant
    charger_elements(biblio)


def ajouter(biblio: "Bibliotheque", identifiant: int, chemin: str) -> None:
    if regle_brute(biblio, identifiant):
        return      # une playlist par règles choisit seule ses titres
    if biblio._base.execute("SELECT 1 FROM medias WHERE chemin = ?", (chemin,)).fetchone() is None:
        return      # la carte d'une série ou d'une station n'est pas un titre : rien à ranger
    rang = biblio._base.execute("SELECT COALESCE(MAX(rang), -1) + 1 FROM elements WHERE playlist = ?", (identifiant,)).fetchone()[0]
    biblio._base.execute("INSERT INTO elements VALUES (?, ?, ?)", (identifiant, rang, chemin))
    toucher(biblio, identifiant)
    biblio._base.commit()
    charger_playlists(biblio)


def playlists_de(biblio: "Bibliotheque", chemin: str) -> list[dict]:
    """Les playlists manuelles et si ce titre y est : [{identifiant, nom, nombre, dedans}]. Celles par règles choisissent seules."""
    dedans = {e["playlist"] for e in biblio._base.execute("SELECT playlist FROM elements WHERE chemin = ?", (chemin,))}
    return [{"identifiant": p["identifiant"], "nom": p["nom"], "nombre": p["nombre"], "dedans": p["identifiant"] in dedans}
            for p in biblio.modele_playlists.lignes() if not p["parRegles"]]


def retirer(biblio: "Bibliotheque", identifiant: int, chemin: str) -> None:
    """Retire ce titre d'une playlist manuelle, autant de fois qu'il y figure."""
    if regle_brute(biblio, identifiant):
        return
    biblio._base.execute("DELETE FROM elements WHERE playlist = ? AND chemin = ?", (identifiant, chemin))
    toucher(biblio, identifiant)
    biblio._base.commit()
    charger_playlists(biblio)


def deplacer_element(biblio: "Bibliotheque", depuis: int, vers: int) -> None:
    """Déplace un élément de la playlist ouverte, puis renumérote les rangs."""
    chemins = biblio.modele_elements.chemins()
    if not (0 <= depuis < len(chemins) and 0 <= vers < len(chemins)) or depuis == vers or regle_brute(biblio, biblio._playlist_ouverte):
        return
    chemins.insert(vers, chemins.pop(depuis))
    ecrire_elements(biblio, chemins)


# Déplacement à la télécommande : la ligne suit les flèches dans la liste affichée, et rien n'est écrit avant qu'on la
# pose. Retour doit pouvoir annuler, et chaque pas écrit aurait daté la playlist pour les autres postes.
def glisser_element(biblio: "Bibliotheque", depuis: int, vers: int) -> None:
    if not regle_brute(biblio, biblio._playlist_ouverte):
        biblio.modele_elements.deplacer(depuis, vers)


def poser_elements(biblio: "Bibliotheque") -> None:
    """Écrit l'ordre affiché de la playlist ouverte."""
    if not regle_brute(biblio, biblio._playlist_ouverte):
        ecrire_elements(biblio, biblio.modele_elements.chemins())


def annuler_glissement(biblio: "Bibliotheque") -> None:
    """Rend à la playlist ouverte l'ordre qu'elle a dans la base."""
    charger_elements(biblio)


def retirer_element(biblio: "Bibliotheque", rang: int) -> None:
    chemins = biblio.modele_elements.chemins()
    if 0 <= rang < len(chemins) and not regle_brute(biblio, biblio._playlist_ouverte):
        del chemins[rang]
        ecrire_elements(biblio, chemins)


def ecrire_elements(biblio: "Bibliotheque", chemins: list[str]) -> None:
    # La liste affichée ne dit pas tout : un titre dont le fichier manque, ou d'un rayon fermé au profil en cours,
    # n'y est pas. Chacun garde sa place, les titres visibles se rangent dans les places restantes. Sans cela, un
    # profil enfant qui retirait un titre effaçait de la playlist tout ce qu'il ne voyait pas.
    places = biblio._base.execute(
        "SELECT e.chemin, e.chemin IN (SELECT chemin FROM presents) AS visible FROM elements e WHERE e.playlist = ? ORDER BY e.rang",
        (biblio._playlist_ouverte,)).fetchall()
    visibles = iter(chemins)
    ranges = []
    for place in places:
        if not place["visible"]:
            ranges.append(place["chemin"])
        elif (suivant := next(visibles, None)) is not None:
            ranges.append(suivant)
    chemins = ranges + list(visibles)
    biblio._base.execute("DELETE FROM elements WHERE playlist = ?", (biblio._playlist_ouverte,))
    biblio._base.executemany("INSERT INTO elements VALUES (?, ?, ?)", [(biblio._playlist_ouverte, r, c) for r, c in enumerate(chemins)])
    toucher(biblio, biblio._playlist_ouverte)
    biblio._base.commit()
    charger_playlists(biblio)


def ouverte(biblio: "Bibliotheque") -> int:
    return biblio._playlist_ouverte


def chemins_affiches(biblio: "Bibliotheque") -> list[str]:
    return biblio.modele_elements.chemins()
