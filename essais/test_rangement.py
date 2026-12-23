"""
Essai : familles (onglets des rayons Films et Séries), page « À ranger » et corrections faites à la main.

La bibliothèque est fabriquée en base, sans fichier : ce sont les règles qu'on vérifie. Chaque correction est suivie de son
annulation, qui doit rendre la base telle qu'elle était. Les renommages passent par le vrai suivi des fichiers.
Lancement : python test_rangement.py   (code de sortie 1 si un contrôle échoue)
"""

import os
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).parent
sys.path.insert(0, str(ICI.parent / "appli"))
os.environ["PATH"] = str(ICI.parent / "banc_qml" / "libmpv") + os.pathsep + os.environ["PATH"]

from PySide6.QtCore import QCoreApplication  # noqa: E402

from mire import familles, rangement, schema, suivi_fichiers  # noqa: E402
from mire.bibliotheque import Bibliotheque, decrire  # noqa: E402
from mire.constantes import FICHE_A_CHERCHER, FICHE_CHOISIE, FICHE_INTROUVABLE, FICHE_REFUSEE, FICHE_TROUVEE  # noqa: E402

FILMS, SERIES = "A:/Films", "A:/Séries"
ALIEN, TOTORO, OCEANS, NEMO = f"{FILMS}/Alien/Alien.mkv", f"{FILMS}/Dessins/Totoro.mkv", f"{FILMS}/Oceans.mkv", f"{FILMS}/Dessins/Nemo.mkv"
KAAMELOTT = [f"{SERIES}/Kaamelott/Livre 1/Kaamelott S01E{n:02d}.mkv" for n in (1, 2, 3)]
BONUS_K = [f"{SERIES}/Kaamelott/Bonus/{nom}.mkv" for nom in ("Making of", "Bêtisier")]
GOBLIN = [f"{SERIES}/Goblin/Goblin S01E{n:02d}.mkv" for n in (1, 2)]
LONGS = [f"{SERIES}/Divers/{nom}.mkv" for nom in ("Le grand soir (1998)", "Un autre film")]
MYSTERE = f"{SERIES}/Divers/xyz.mkv"
echecs: list[str] = []


def controler(nom: str, obtenu, attendu=True) -> None:
    print(("  ok   " if obtenu == attendu else "  ÉCHEC ") + nom)
    if obtenu != attendu:
        echecs.append(nom)
        print(f"         attendu {attendu}\n         obtenu  {obtenu}")


def ajouter(biblio: Bibliotheque, chemin: str, rayon: str, **champs) -> None:
    valeurs = {"titre": Path(chemin).stem, "sous_titre": "", "genre": "video", "ajoute": 1.0, "fiche_etat": FICHE_TROUVEE, "sonde": 1} | champs
    biblio.base.execute(f"INSERT INTO medias (chemin, rayon, {', '.join(valeurs)}) VALUES (?, ?{', ?' * len(valeurs)})", (chemin, rayon, *valeurs.values()))


def bibliotheque(dossier: Path) -> Bibliotheque:
    biblio = Bibliotheque(dossier)
    biblio.base.executemany("INSERT INTO dossiers (chemin, rayon) VALUES (?, ?)", [(FILMS, "Films"), (SERIES, "Séries")])
    for rang, (chemin, genres) in enumerate(((ALIEN, "Horreur, Science-Fiction"), (TOTORO, "Familial, Animation"), (OCEANS, "Documentaire"),
                                             (NEMO, "Animation, Familial")), 1):
        ajouter(biblio, chemin, "Films", genres=genres, fiche_id=rang, titre_fiche=Path(chemin).stem, duree=6000.0)
    for serie, chemins, genres, langue in (("Kaamelott", KAAMELOTT, "Comédie", "fr"), ("Goblin", GOBLIN, "Drame", "ko")):
        for n, chemin in enumerate(chemins, 1):
            ajouter(biblio, chemin, "Séries", serie=serie, sous_titre=serie, saison=1, episode=n, titre=f"S01E{n:02d}", genres=genres, langue=langue,
                    fiche_id=len(serie), duree=1500.0, titre_fiche="")
    for chemin in BONUS_K:
        ajouter(biblio, chemin, "Séries", duree=600.0, fiche_etat=FICHE_A_CHERCHER)
    for chemin in LONGS:
        ajouter(biblio, chemin, "Séries", duree=5400.0, fiche_etat=FICHE_A_CHERCHER)
    ajouter(biblio, MYSTERE, "Séries", duree=0.0, fiche_etat=FICHE_A_CHERCHER)
    biblio.base.commit()
    return biblio


def etat(biblio: Bibliotheque) -> list[tuple]:
    """Toute la base qui compte ici, pour comparer avant et après une annulation. « sonde » ne se rend pas : l'image est refaite."""
    # Les dates des gestes non plus : annuler en est un, que les autres postes doivent apprendre (voir test_rangement_partage).
    colonnes = ", ".join(c for c in ("chemin", *rangement.COLONNES_RENDUES, "famille_dossier") if c not in ("forme_le", "famille_le", "fiche_choisie_le"))
    return [tuple(l) for table, quoi in (("medias", colonnes), ("regles_dossiers WHERE famille != '' OR forme != ''", "dossier, famille, forme, cible"))
            for l in biblio.base.execute(f"SELECT {quoi} FROM {table} ORDER BY 1")]


def ligne(biblio: Bibliotheque, chemin: str, *champs: str) -> tuple:
    return tuple(biblio.base.execute(f"SELECT {', '.join(champs)} FROM medias WHERE chemin = ?", (chemin,)).fetchone())


def onglets(biblio: Bibliotheque, rayon: str) -> dict[str, int]:
    biblio.montrerRayon(rayon)
    return {o["nom"]: o["nombre"] for o in biblio.onglets()}


def grille(biblio: Bibliotheque, rayon: str, onglet: str) -> list[str]:
    biblio.montrerRayon(rayon)
    annonces = []
    biblio.ongletsChanged.connect(lambda: annonces.append(biblio.onglet()))
    avant = biblio.onglet()
    biblio.montrerOnglet(onglet)
    # Sans cette annonce, la page garde l'ancien onglet souligné devant la grille du nouveau.
    controler(f"l'onglet {onglet} est annoncé", annonces[-1:] if onglet != avant else [onglet], [onglet])
    return sorted(Path(c).stem.removeprefix("serie:") for c in biblio.modele_rayon.chemins())


def annulable(biblio: Bibliotheque, nom: str, agir) -> None:
    """Joue une correction, la contrôle, l'annule : la base doit être revenue à son état de départ."""
    avant = etat(biblio)
    agir()
    controler(f"{nom} : quelque chose a changé", etat(biblio) != avant)
    biblio.annulerMarquage()
    controler(f"{nom} : annulé, tout est comme avant", etat(biblio), avant)
    controler(f"{nom} : le bandeau s'efface", biblio.marquageDit(), "")


def essai_des_regles(biblio: Bibliotheque) -> None:
    cas = (("Animation avant documentaire", "Documentaire, Animation", "", "animation", "animation"), ("téléréalité", "Reality", "ko", "courant", "emission"),
           ("japonais sans animation", "Drame", "ja", "courant", "drama"), ("un genre qui contient le mot", "Animation expérimentale", "", "courant", "courant"),
           ("sans fiche", "", "", "courant", "courant"))
    for nom, genres, langue, du_film, de_la_serie in cas:
        biblio.base.execute("UPDATE medias SET genres = ?, langue = ? WHERE chemin = ?", (genres, langue, ALIEN))
        for attendu, regle in ((du_film, familles.FAMILLE_D_UN_FILM), (de_la_serie, familles.FAMILLE_D_UNE_SERIE)):
            controler(f"{nom} : {attendu}", biblio.base.execute(f"SELECT {regle} FROM medias WHERE chemin = ?", (ALIEN,)).fetchone()[0], attendu)
    biblio.base.rollback()


def essai_des_onglets(biblio: Bibliotheque) -> None:
    controler("onglets de Films", onglets(biblio, "Films"), {"Films": 1, "Animation": 2, "Documentaires": 1, "Tout": 4})
    controler("le rayon s'ouvre sans l'animation", [Path(c).stem for c in biblio.cheminsRayon()], ["Alien"])
    controler("onglets de Séries", onglets(biblio, "Séries"), {"Séries": 1, "Dramas asiatiques": 1, "Tout": 2, "À ranger": 5})
    controler("le premier onglet", biblio.onglet(), familles.COURANTE)
    controler("chaque onglet, Films", [grille(biblio, "Films", o) for o in (familles.ANIMATION, familles.DOCUMENTAIRE, familles.TOUT)],
              [["Nemo", "Totoro"], ["Oceans"], ["Alien", "Nemo", "Oceans", "Totoro"]])
    controler("les genres proposés sont ceux de l'onglet", (biblio.montrerOnglet(familles.DOCUMENTAIRE), biblio.filtresPossibles("Films")["genres"])[1], ["Documentaire"])
    controler("chaque onglet, Séries", [grille(biblio, "Séries", o) for o in (familles.DRAMA, familles.TOUT, familles.A_RANGER)], [["Goblin"], ["Goblin", "Kaamelott"], []])
    biblio.montrerOnglet(familles.DRAMA)
    biblio.montrerSerie("Goblin")
    biblio.montrerRayon("Séries")
    controler("l'onglet attend le retour d'une série", biblio.onglet(), familles.DRAMA)
    biblio.filtrer("Drame", 0, False)
    biblio.montrerOnglet(familles.COURANTE)
    controler("les filtres s'effacent au changement d'onglet", len(biblio.modele_rayon.chemins()), 1)
    controler("un rayon sans famille n'a pas d'onglets", onglets(biblio, "Musique"), {})


def essai_a_ranger(biblio: Bibliotheque) -> None:
    groupes = {tuple(sorted(Path(c).stem for c in g["chemins"])): g for g in biblio.aRanger()}
    attendus = {("Bêtisier", "Making of"): ("bonus", "Des bonus de Kaamelott", "Le dossier s'appelle « Bonus »"),
                ("Le grand soir (1998)", "Un autre film"): ("film", "Des films", "Plus d'une heure"), ("xyz",): ("", "", "")}
    controler("groupes et propositions", {cle: (g["proposition"], g["bouton"], g["raison"]) for cle, g in groupes.items()}, attendus)

    def bonus() -> None:
        g = groupes["Bêtisier", "Making of"]
        biblio.corriger(g["chemins"][0], {"chemins": g["chemins"], "forme": g["proposition"], "rattache": g["cible"]})
        controler("les bonus sont sur la page de la série", [b["titre"] for b in biblio.bonusDe("serie:Kaamelott")], ["Bêtisier", "Making of"])
        controler("ils ne comptent pas comme épisodes", biblio.ficheSerie("Kaamelott")["episodes"], 3)
        controler("ce qu'on dit", biblio.marquageDit(), "2 vidéos rangées : bonus de Kaamelott")
        nouveau = f"{SERIES}/Kaamelott/Bonus/Interview.mkv"
        ajouter(biblio, nouveau, "Séries", duree=300.0)
        rangement.appliquer_regles(biblio)
        controler("un fichier arrivé dans ce dossier suit", ligne(biblio, nouveau, "bonus_de"), ("serie:Kaamelott",))
        biblio.base.execute("DELETE FROM medias WHERE chemin = ?", (nouveau,))

    def films() -> None:
        biblio.corriger(LONGS[0], {"chemins": LONGS, "forme": "film"})
        controler("les films passent au rayon Films", ligne(biblio, LONGS[0], "rayon", "titre", "annee", "fiche_etat"), ("Films", "Le grand soir", 1998, FICHE_A_CHERCHER))
        controler("le compte suit", onglets(biblio, "Films")["Films"], 3)

    def episodes() -> None:
        biblio.corriger(MYSTERE, {"chemins": [MYSTERE], "forme": "episode", "rattache": "serie:kaamelott"})
        controler("un épisode sans numéro va hors saison, avec la fiche de la série", ligne(biblio, MYSTERE, "serie", "saison", "episode", "fiche_etat", "genres"),
                  ("Kaamelott", 0, 1, FICHE_TROUVEE, "Comédie"))

    for nom, agir in (("des bonus", bonus), ("des films", films), ("des épisodes", episodes)):
        annulable(biblio, nom, agir)


def essai_corriger(biblio: Bibliotheque) -> None:
    controler("un film, décrit", {c: biblio.rangementDe(TOTORO)[c] for c in ("forme", "famille", "familleAuto", "dossierNom", "dossierNombre")},
              {"forme": "film", "famille": "animation", "familleAuto": True, "dossierNom": "Dessins", "dossierNombre": 2})
    controler("une série, décrite", {c: biblio.rangementDe("serie:Goblin")[c] for c in ("forme", "famille", "detail", "dossierNom")},
              {"forme": "serie", "famille": "drama", "detail": "1 saison · 2 épisodes", "dossierNom": "Séries"})
    controler("chercher à quoi rattacher", [c["cible"] for c in biblio.ciblesDeRangement("al", False)], [ALIEN])

    def en_episode() -> None:
        controler("rend la série", biblio.corriger(ALIEN, {"forme": "episode", "rattache": "serie:Goblin", "saison": 2, "episode": 5}), "serie:Goblin")
        controler("à sa place", ligne(biblio, ALIEN, "rayon", "serie", "saison", "episode", "genres", "forme"), ("Séries", "Goblin", 2, 5, "Drame", "episode"))
        biblio.noter_fiche(ALIEN, {"etat": FICHE_TROUVEE, "identifiant": 1, "titre": "Alien", "genres": "Horreur"})
        controler("une réponse en retard ne le défait pas", ligne(biblio, ALIEN, "genres", "titre_fiche"), ("Drame", ""))
        biblio._reunir_series()
        controler("la réunion des séries n'y touche pas", ligne(biblio, ALIEN, "serie"), ("Goblin",))

    def en_bonus_d_un_film() -> None:
        biblio.corriger(NEMO, {"forme": "bonus", "rattache": TOTORO})
        controler("bonus d'un film", [b["chemin"] for b in biblio.bonusDe(TOTORO)], [NEMO])
        # Un second changement ne s'annule que lui-même.
        biblio._rattacher_bonus()
        controler("le passage suivant le garde", [b["chemin"] for b in biblio.bonusDe(TOTORO)], [NEMO])

    def serie_en_films() -> None:
        biblio.corriger("serie:Goblin", {"forme": "film"})
        controler("les épisodes deviennent des films", ligne(biblio, GOBLIN[0], "rayon", "serie", "forme"), ("Films", "", "film"))
        biblio._conclure_parcours()
        from mire import episodes
        episodes.ranger(biblio)
        controler("la numérotation du nom ne les reprend pas", ligne(biblio, GOBLIN[0], "rayon"), ("Films",))

    def famille_du_titre() -> None:
        biblio.corriger(ALIEN, {"forme": "film", "famille": "documentaire"})
        controler("famille choisie", (biblio.rangementDe(ALIEN)["famille"], biblio.rangementDe(ALIEN)["familleAuto"]), ("documentaire", False))
        controler("ce qu'on dit d'elle", biblio.marquageDit(), "« Alien » est rangé dans Films, Documentaires")

    def regle_reecrite() -> None:
        """Le dossier donné est remplacé par celui qui le contient : les mêmes fichiers, d'autres barres."""
        dessins, reecrits = (TOTORO, NEMO), [c.replace("/", "\\") for c in (TOTORO, NEMO)]
        for ancien, nouveau in zip(dessins, reecrits):
            biblio.base.execute("UPDATE medias SET chemin = ?, famille_dossier = '' WHERE chemin = ?", (nouveau, ancien))
        controler("la règle se retrouve sous une autre écriture du chemin", rangement._regle_de(biblio, reecrits[0].upper()) is not None)
        rangement.appliquer_regles(biblio)
        controler("... et s'applique encore", [ligne(biblio, c, "famille_dossier") for c in reecrits], [("documentaire",)] * 2)
        rangement._noter_regle(biblio, f"{FILMS}/Dessins/", famille="documentaire")
        controler("... sans jamais faire deux règles d'un dossier", biblio.base.execute("SELECT COUNT(*) FROM regles_dossiers").fetchone()[0], 1)
        for ancien, nouveau in zip(dessins, reecrits):
            biblio.base.execute("UPDATE medias SET chemin = ? WHERE chemin = ?", (ancien, nouveau))
        controler("un dossier voisin au nom proche n'y passe pas", rangement._regle_de(biblio, f"{FILMS}/Dessins 2/x.mkv"), None)

    def famille_du_dossier() -> None:
        biblio.corriger(TOTORO, {"forme": "film", "famille": "documentaire", "toutLeDossier": True})
        controler("tout le dossier suit", grille(biblio, "Films", "documentaire"), ["Nemo", "Oceans", "Totoro"])
        controler("le panneau le dit", biblio.rangementDe(NEMO)["dossierChoisi"])
        neuf = f"{FILMS}/Dessins/Neuf.mkv"
        ajouter(biblio, neuf, "Films")
        rangement.appliquer_regles(biblio)
        controler("un film arrivé ensuite aussi", ligne(biblio, neuf, "famille_dossier"), ("documentaire",))
        biblio.base.execute("DELETE FROM medias WHERE chemin = ?", (neuf,))
        regle_reecrite()
        retour = biblio._avant_rangement
        biblio.corriger(NEMO, {"forme": "film", "famille": ""})
        controler("revenir au choix de Mire retire la règle", (biblio.rangementDe(TOTORO)["famille"], ligne(biblio, TOTORO, "famille_dossier")), ("animation", ("",)))
        biblio.annulerMarquage()
        controler("puis l'annuler la remet", biblio.rangementDe(TOTORO)["famille"], "documentaire")
        biblio._avant_rangement = retour

    def fiches() -> None:
        biblio.corriger(ALIEN, {"forme": "film", "fiche": 348})
        controler("fiche retenue, à demander telle quelle", [d[4:] for d in biblio.sans_fiche(1.0) if d[0] == ALIEN], [(348, True)])
        biblio.noter_fiche(ALIEN, {"etat": FICHE_INTROUVABLE})
        controler("une recherche en retard ne l'efface pas", ligne(biblio, ALIEN, "fiche_etat", "fiche_id"), (FICHE_CHOISIE, 348))

    for nom, agir in (("film en épisode", en_episode), ("film en bonus", en_bonus_d_un_film), ("série en films", serie_en_films), ("famille d'un titre", famille_du_titre),
                      ("famille d'un dossier", famille_du_dossier), ("fiche choisie", fiches)):
        annulable(biblio, nom, agir)
    avant = etat(biblio)
    for nom, cible, demande in (("série sans nom", ALIEN, {"forme": "episode", "rattache": "serie:  "}), ("bonus de rien", ALIEN, {"forme": "bonus"}),
                                ("bonus de lui-même", ALIEN, {"forme": "bonus", "rattache": ALIEN}), ("titre inconnu", "A:/rien.mkv", {"forme": "film"}),
                                ("famille inconnue", ALIEN, {"forme": "film", "famille": "drama"})):
        biblio.corriger(cible, demande)
        controler(f"demande refusée : {nom}", etat(biblio), avant)
    biblio.oublierMarquage()


def essai_des_fichiers_qui_bougent(biblio: Bibliotheque) -> None:
    biblio.corriger(ALIEN, {"forme": "episode", "rattache": "serie:Kaamelott", "saison": 4, "episode": 1})
    biblio.corriger(GOBLIN[0], {"forme": "film"})
    for ancien, nouveau, rayon, champs, attendu in (
            (ALIEN, f"{FILMS}/Alien/Alien (1979).mkv", "Films", ("rayon", "serie", "saison", "episode"), ("Séries", "Kaamelott", 4, 1)),
            (GOBLIN[0], f"{SERIES}/Goblin/Goblin S01E09.mkv", "Séries", ("rayon", "serie", "forme"), ("Films", "", "film"))):
        suivi_fichiers.faire_suivre(biblio, ancien, decrire(nouveau, rayon))
        controler(f"renommé en « {Path(nouveau).name} », il garde sa place", ligne(biblio, nouveau, *champs), attendu)
    # Retiré avec sa série : le bonus d'ailleurs reparaît.
    biblio.corriger(TOTORO, {"forme": "bonus", "rattache": "serie:Goblin"})
    biblio.base.execute("DELETE FROM medias WHERE serie = 'Goblin'")
    biblio._rattacher_bonus()
    controler("un bonus dont la série a disparu redevient un titre", ligne(biblio, TOTORO, "bonus_de", "forme"), ("", ""))


def essai_du_reste(biblio: Bibliotheque, dossier: Path) -> None:
    biblio.base.execute("UPDATE medias SET fiche_etat = ? WHERE serie = 'Goblin'", (FICHE_REFUSEE,))
    ajouter(biblio, f"{SERIES}/Goblin/Goblin S01E03.mkv", "Séries", serie="Goblin", saison=1, episode=3, fiche_etat=FICHE_A_CHERCHER)
    controler("une série sans fiche par choix n'en redemande pas pour un épisode neuf", [d[0] for d in biblio.sans_fiche(1.0) if "Goblin" in d[0]], [])
    biblio.base.execute("UPDATE medias SET fiche_etat = ?, fiche_le = 9 WHERE serie = 'Goblin' AND episode < 3", (FICHE_CHOISIE,))
    controler("une série dont la fiche est choisie la redemande telle quelle pour un épisode neuf", [d[3:] for d in biblio.sans_fiche(1.0) if "Goblin" in d[0]], [(True, 6, True)])
    # Une base d'avant : les séries que leurs genres ne classent pas redemandent leur fiche, les autres non.
    biblio.base.execute("UPDATE medias SET fiche_le = 9, fiche_etat = ?, langue = ''", (FICHE_TROUVEE,))
    biblio.base.execute("UPDATE medias SET genres = 'Animation' WHERE serie = 'Kaamelott'")
    schema.redemander_langue_des_series(biblio)
    controler("la langue est redemandée où il faut", (ligne(biblio, GOBLIN[0], "fiche_le"), ligne(biblio, KAAMELOTT[0], "fiche_le"), ligne(biblio, ALIEN, "fiche_le")),
              ((0.0,), (9.0,), (9.0,)))
    biblio.noter_fiche("serie:Goblin", {"etat": FICHE_TROUVEE, "identifiant": 6, "genres": "Drame", "langue": "ko"})
    controler("et reçue", biblio.rangementDe("serie:Goblin")["famille"], "drama")
    controler("révision de la base", biblio.base.execute("PRAGMA user_version").fetchone()[0], schema.REVISION_COURANTE)
    # Profil enfant : rien à ranger ni à corriger, mais les vidéos sans série se voient.
    biblio.creerProfil("Parent")
    biblio.creerProfil("Petit")
    petit = next(p["id"] for p in biblio.profils() if p["nom"] == "Petit")
    biblio.reglerProfil(petit, "Petit", True, ["Films", "Séries"])
    biblio.choisirProfil(petit, {})
    controler("profil enfant : pas de page « À ranger », tout est compté", onglets(biblio, "Séries"), {"Dramas asiatiques": 1, "Animation": 1, "Tout": 7})
    controler("profil enfant : les vidéos sans série dans « Tout »", len(grille(biblio, "Séries", familles.TOUT)), 7)
    controler("profil enfant : pas de correction", biblio.corriger(ALIEN, {"forme": "film", "famille": "documentaire"}), "")


def main() -> int:
    application = QCoreApplication(sys.argv)
    for essai in (essai_des_regles, essai_des_onglets, essai_a_ranger, essai_corriger, essai_des_fichiers_qui_bougent, essai_du_reste):
        print(essai.__name__)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as nom:
            biblio = bibliotheque(Path(nom))
            essai(biblio, Path(nom)) if essai is essai_du_reste else essai(biblio)
    del application
    print(f"\n{len(echecs)} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)      # le fil des sondes attend encore : rien ne sert de l'attendre
