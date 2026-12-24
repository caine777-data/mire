"""
Essai : les genres se rangent d'après leur numéro TMDB, quelle que soit la langue où TMDB a répondu.

Lancement : python test_genres.py   (code de sortie 1 si un contrôle échoue)
"""
import os
import sys
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from mire import chaines, familles, genres  # noqa: E402

RESULTATS = []


def controler(quoi: str, obtenu, attendu) -> None:
    RESULTATS.append(obtenu == attendu)
    print(f"  {'ok    ' if RESULTATS[-1] else 'ÉCHEC '} {quoi}" + ("" if RESULTATS[-1] else f" : {obtenu!r} au lieu de {attendu!r}"))


def main() -> int:
    demandes = []

    def liste_de_tmdb() -> dict[int, str]:
        demandes.append(1)
        return {27: "Horror", 424242: "Genre nouveau"}

    def ranger(resultat: dict) -> list[str]:
        return genres.a_ranger(resultat, liste_de_tmdb)

    controler("fiche complète en anglais : les noms français", ranger({"genres": [{"id": 27, "name": "Horror"}, {"id": 878, "name": "Science Fiction"}]}),
              ["Horreur", "Science-Fiction"])
    controler("la même en français : la même chose", ranger({"genres": [{"id": 27, "name": "Horreur"}, {"id": 878, "name": "Science-Fiction"}]}),
              ["Horreur", "Science-Fiction"])
    controler("recherche, par numéros", ranger({"genre_ids": [16, 10751]}), ["Animation", "Familial"])
    controler("sans genre", (ranger({"genre_ids": []}), ranger({"genres": []}), ranger({})), ([], [], []))
    controler("rien n'a été demandé à TMDB jusque-là", len(demandes), 0)
    controler("genre inconnu dans une fiche complète : le nom reçu", ranger({"genres": [{"id": 424242, "name": "New genre"}]}), ["New genre"])
    controler("... toujours sans demande", len(demandes), 0)
    controler("genre inconnu dans une recherche : TMDB le nomme, les autres gardent leur nom français", ranger({"genre_ids": [27, 424242]}),
              ["Horreur", "Genre nouveau"])
    controler("genre que TMDB ne sait pas nommer : passé", ranger({"genre_ids": [1, 18]}), ["Drame"])

    # Ce que lisent les chaînes et les onglets doit exister dans la table, sinon une chaîne reste vide sans rien dire.
    connus = set(genres.NOMS.values())
    compares = {genre for _nom, voulus in chaines.FAMILLES for genre in voulus} | set(familles.GENRES_D_EMISSION)
    compares |= set(chaines.GENRES_JEUNESSE) | set(chaines.GENRES_PAS_JEUNESSE) | set(chaines.GENRES_MINUIT)
    controler("les genres des chaînes et des onglets sont dans la table", sorted(compares - connus), [])
    print(f"{sum(RESULTATS)} contrôles réussis sur {len(RESULTATS)}.")
    return 0 if all(RESULTATS) else 1


if __name__ == "__main__":
    sys.exit(main())
