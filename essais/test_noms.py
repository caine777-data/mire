"""
Essais de l'analyse des noms de fichiers, sur des noms tels qu'on en rencontre.

Lancement : python test_noms.py   (code de sortie 1 si un cas échoue)
Pour ajouter un cas réel qui se trompe : une ligne de plus dans CAS, puis corriger noms.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "appli"))
from mire.noms import analyser, serie_du_dossier, series_a_reunir  # noqa: E402

# (nom sans extension, dossiers parents du plus proche au plus lointain, titre, année, saison, épisode, titre d'épisode)
CAS = [
    # --- Films chargés d'étiquettes ---
    ("Blade.Runner.2049.2017.MULTi.2160p.UHD.BluRay.x265.HDR.Atmos-EQUIPE", (), "Blade Runner 2049", 2017, None, None, ""),
    ("Le.Fabuleux.Destin.d.Amelie.Poulain.2001.FRENCH.1080p.BluRay.x264", (), "Le Fabuleux Destin d Amelie Poulain", 2001, None, None, ""),
    ("1917.2019.TRUEFRENCH.1080p.WEB-DL.H264", (), "1917", 2019, None, None, ""),
    # Relevés sur une vraie bibliothèque (2026-12-12).
    ("(1988) Mon voisin Totoro", (), "Mon voisin Totoro", 1988, None, None, ""),
    ("The.Fox.and.the.Hound.1981L", (), "The Fox and the Hound", 1981, None, None, ""),
    ("Les.visiteurs.(1993)LightSUBS.ABIBOUBA", (), "Les visiteurs", 1993, None, None, ""),
    ("Universal.Soldier.1992-CYRAX", (), "Universal Soldier", 1992, None, None, ""),
    ("Fight.Club.19995.1", (), "Fight Club", 1999, None, None, ""),
    ("The.Outsiders.1983.5.1", (), "The Outsiders", 1983, None, None, ""),
    ("Big Boss -1971  ", (), "Big Boss", 1971, None, None, ""),
    ("Le Cercle Des Poètes Disparus -  FR EN ", (), "Le Cercle Des Poètes Disparus", None, None, None, ""),
    ("Il etait une fois en Amerique", (), "Il etait une fois en Amerique", None, None, None, ""),
    # Deuxième passe (2026-12-13) : numéros de rangement, mentions entre parenthèses, étiquettes collées.
    ("1The Hobbit An Unexpected Journey", (), "The Hobbit An Unexpected Journey", None, None, None, ""),
    ("03 Avengers Infinity War 2018", (), "Avengers Infinity War", 2018, None, None, ""),
    ("0102.Excalibur1981   ip   .Mph-", (), "Excalibur", 1981, None, None, ""),
    ("12 Angry Men 1957", (), "12 Angry Men", 1957, None, None, ""),
    ("2 Fast 2 Furious 2003", (), "2 Fast 2 Furious", 2003, None, None, ""),
    ("James Bond 007 - 1964 - Goldfinger -    ", (), "Goldfinger", 1964, None, None, ""),
    ("Marvel -N°16 Spider-Man Homecoming.1080p.BluRay.HDLight.x264-EQUIPE", (), "Spider-Man Homecoming", None, None, None, ""),
    ("La vie est belle (Roberto Begnini)", (), "La vie est belle", None, None, None, ""),
    ("N'oublie jamais (2004) (The Notebook) MULTI (VFF - VO - VFQ) HDLight 1080p", (), "N'oublie jamais", 2004, None, None, ""),
    ("Le.Marin.des.mers.de.Chine.1983.(A.gai.waak).1080p.x264.MULTI", (), "Le Marin des mers de Chine", 1983, None, None, ""),
    ("Les châteaux du Moyen Âge (2-2)_Arte_2019_03_02_21_41", (), "Les châteaux du Moyen Âge", None, None, None, ""),
    ("Dark.Star.Version.cinéma.John.Carpenter.1974.MULTI.BDRip", (), "Dark Star", 1974, None, None, ""),
    ("Le.Grand.Bleu.VL.1988.--", (), "Le Grand Bleu", 1988, None, None, ""),
    ("Escape from L A 1996.4KR", (), "Escape from L A", 1996, None, None, ""),
    ("La Mort Aux Trousses 1959@", (), "La Mort Aux Trousses", 1959, None, None, ""),
    ("23 Munich-2006 True-DVDrip---equipe", (), "23 Munich", 2006, None, None, ""),
    ("Hellraiser.1.Le.pacte.19871080Light..NoTag", (), "Hellraiser 1 Le pacte", 1987, None, None, ""),
    ("Conjuring.Les.Dossiers.WarrenLight..JiM-", (), "Conjuring Les Dossiers Warren", None, None, None, ""),
    ("TheExorcistMULTi", (), "TheExorcist", None, None, None, ""),
    ("True Grit 2010", (), "True Grit", 2010, None, None, ""),
    ("LEGO.Scooby.Doo.Haunted.Hollywood.2016{#^@#]@~#@&&&'.-", (), "LEGO Scooby Doo Haunted Hollywood", 2016, None, None, ""),
    # Troisième passe (2026-12-13), sur 520 classiques : éditions, années doubles, mots tantôt étiquette tantôt titre.
    ("Evil.Dead.2.1987VFI....-", (), "Evil Dead 2", 1987, None, None, ""),
    ("Blade.Runner.2049.2017WEB.-PHI", (), "Blade Runner 2049", 2017, None, None, ""),
    ("Blade.Runner.Ultimate.1982-2007Light...EXTREME", (), "Blade Runner", 1982, None, None, ""),
    ("Jumeaux.1988JuJu2015", (), "Jumeaux", 1988, None, None, ""),
    ("The.English.Patient.1996.-Plop-", (), "The English Patient", 1996, None, None, ""),
    ("The.french.Connection.1971", (), "The french Connection", 1971, None, None, ""),
    ("02 - French  Connection II 1975", ("Policier",), "French Connection II", 1975, None, None, ""),
    ("Love.Story.-Kriss", (), "Love Story", None, None, None, ""),
    ("0075-Barry Lyndon -  FR -", (), "Barry Lyndon", None, None, None, ""),
    ("Kingdom of Heaven DC (2005)   ", (), "Kingdom of Heaven", 2005, None, None, ""),
    ("DC.Showcase.Constantine.The.House.of.Mystery.2022.FRENCH.720p", (), "DC Showcase Constantine The House of Mystery", 2022, None, None, ""),
    ("Troy.Cut.2004", (), "Troy", 2004, None, None, ""),
    ("ALEXANDRE Revisited", (), "ALEXANDRE", None, None, None, ""),
    ("Metropolis.Director.S.Cut.1927.", (), "Metropolis", 1927, None, None, ""),
    ("Apocalypse.Now.Original.Version.1979", (), "Apocalypse Now", 1979, None, None, ""),
    ("Autant.en.emporte.le.vent.Partie.1.1939.SubforcedHQ..", (), "Autant en emporte le vent", 1939, None, None, ""),
    ("Quant+Harry+Rencontre+Sally++++FR+EN+++", (), "Quant Harry Rencontre Sally", None, None, None, ""),
    ("La_caverne_de_la_rose_d_or_-_1x01_-_La_princesse_rebelle__Part_1_", (), "La caverne de la rose d or", None, 1, 1, "La princesse rebelle"),
    # Le dossier nomme le film quand le fichier ne le fait pas.
    ("film", ("Silverado 1985 MULTI DVDRip x264",), "Silverado", 1985, None, None, ""),
    ("tbath-720p", ("The.Boy.and.the.Heron.2023.FRENCH.720p.BluRay.x264-EQUIPE",), "The Boy and the Heron", 2023, None, None, ""),
    ("Oppenheimer", ("Films 2023",), "Oppenheimer", None, None, None, ""),
    ("Alien", ("Science-fiction",), "Alien", None, None, None, ""),
    ("2001.A.Space.Odyssey.1968.REMASTERED.1080p.BluRay.DTS.x264", (), "2001 A Space Odyssey", 1968, None, None, ""),
    ("Alien (1979) [1080p] [BluRay] [5.1]", (), "Alien", 1979, None, None, ""),
    ("Les Tontons flingueurs (1963)", (), "Les Tontons flingueurs", 1963, None, None, ""),
    ("Inception_2010_VOSTFR_BDRip_XviD", (), "Inception", 2010, None, None, ""),
    ("Dune.Part.Two.2024.2160p.WEB-DL.DDP5.1.Atmos.DV.HDR.H.265-GRP", (), "Dune Part Two", 2024, None, None, ""),
    ("Seven.1995.EXTENDED.720p.HDLight.AC3.5.1", (), "Seven", 1995, None, None, ""),
    ("Le.Grand.Bleu.1988.Version.Longue.1080p", (), "Le Grand Bleu", 1988, None, None, ""),
    ("WALL-E.2008.MULTi.1080p", (), "WALL-E", 2008, None, None, ""),
    ("Spider-Man.No.Way.Home.2021.1080p.x265", (), "Spider-Man No Way Home", 2021, None, None, ""),
    ("OSS 117 - Rio ne répond plus (2009) 1080p", (), "OSS 117 - Rio ne répond plus", 2009, None, None, ""),
    ("[EQUIPE] Princesse Mononoke (1997) [BD 1080p HEVC FLAC]", (), "Princesse Mononoke", 1997, None, None, ""),
    ("Mon film de vacances", (), "Mon film de vacances", None, None, None, ""),
    ("Amelie", (), "Amelie", None, None, None, ""),
    ("Fahrenheit 451 (1966)", (), "Fahrenheit 451", 1966, None, None, ""),
    ("E.T. the Extra-Terrestrial 1982 1080p", (), "E T the Extra-Terrestrial", 1982, None, None, ""),
    # --- Séries ---
    ("Kaamelott.S02E14.FRENCH.DVDRip.XviD", (), "Kaamelott", None, 2, 14, ""),
    ("Le.Bureau.des.Legendes.S01E03.Les.Imprudences.1080p.WEB.H264", (), "Le Bureau des Legendes", None, 1, 3, "Les Imprudences"),
    ("Breaking Bad - S05E16 - Felina (1080p BluRay x265)", (), "Breaking Bad", None, 5, 16, "Felina"),
    ("the.wire.1x05.the.pager.dvdrip", (), "the wire", None, 1, 5, "the pager"),
    ("Doctor.Who.2005.S01E01.Rose.720p.BluRay", (), "Doctor Who", 2005, 1, 1, "Rose"),
    ("S01E02", ("Saison 1", "Engrenages"), "Engrenages", None, 1, 2, ""),
    ("Episode 7", ("Saison 3", "Dix pour cent (2015)"), "Dix pour cent", 2015, 3, 7, ""),
    ("Kaamelott Saison 1 Episode 12", (), "Kaamelott", None, 1, 12, ""),
    # En allemand et en espagnol, quelle que soit la langue de Mire.
    ("Folge 01", ("Staffel 2", "Dark"), "Dark", None, 2, 1, ""),
    ("Dark Staffel 1 Folge 3", (), "Dark", None, 1, 3, ""),
    ("Dark S01E03 Folge 3 - Gestern und heute", ("Dark Staffel 1",), "Dark", None, 1, 3, "Gestern und heute"),
    ("Episodio 02", ("Temporada 1", "El Ministerio del Tiempo (2015)"), "El Ministerio del Tiempo", 2015, 1, 2, ""),
    ("El Ministerio del Tiempo Temporada 1 Capítulo 4", (), "El Ministerio del Tiempo", None, 1, 4, ""),
    ("Capitulo 5", ("El Ministerio del Tiempo Temporada 3",), "El Ministerio del Tiempo", None, 3, 5, ""),
    # Le mot seul, sans dossier de saison ni numéro de saison, reste un titre.
    ("Die Folge 7", ("Filme",), "Die Folge 7", None, None, None, ""),
    # Le dossier de saison répète le nom de la série : il ne fait pas une série par saison.
    ("S02E03 Retour vers le Futur", ("Code Quantum Saison 02", "Quantum Leap (1989) {tmdb-4018}"), "Code Quantum", None, 2, 3, "Retour vers le Futur"),
    ("Episode 4", ("Dallas - Season 3", "Series"), "Dallas", None, 3, 4, ""),
    # Repère collé à la suite, relevé sur une vraie bibliothèque (2026-12-22).
    ("Doom.Patrol.S02E01WEB.", ("Saison 2", "Doom Patrol (2019)"), "Doom Patrol", None, 2, 1, ""),
    ("X-Files.1993.S09E19E20.", (), "X-Files", 1993, 9, 19, ""),
    ("S06E01Episode 01 - Le Cercle Arctique", ("Man.Vs.Wild.S06.FRENCH.DVDRiP.XViD-HTO", "Man vs. Wild (2006)"), "Man Vs Wild", None, 6, 1, "Le Cercle Arctique"),
    ("8X03 - Le feu et la glace", ("Man.Vs.Wild.S08.FRENCH.DVDRiP.XViD-HTO", "Man vs. Wild (2006)"), "Man Vs Wild", None, 8, 3, "Le feu et la glace"),
    ("The.Mandalorian.S02E08.MULTi.2160p.WEB.DV.HDR.DDP5.1.Atmos.H265", (), "The Mandalorian", None, 2, 8, ""),
    ("s03e01 - Le retour", ("S03", "Mafiosa"), "Mafiosa", None, 3, 1, "Le retour"),
]


def main() -> int:
    echecs = 0
    for nom, dossiers, titre, annee, saison, episode, titre_episode in CAS:
        r = analyser(nom, dossiers)
        obtenu = (r.titre, r.annee, r.saison, r.episode, r.titre_episode)
        attendu = (titre, annee, saison, episode, titre_episode)
        if obtenu != attendu:
            echecs += 1
            print(f"ÉCHEC  {nom}\n   attendu {attendu}\n   obtenu  {obtenu}")
    print(f"{len(CAS) - echecs} noms compris sur {len(CAS)}.")
    echecs += series_reunies()
    return 1 if echecs else 0


def series_reunies() -> int:
    """Une série écrite de deux façons dans le même dossier est réunie sous le nom le plus porté ; ailleurs, non."""
    racine = "A:/Classiques/Jeunesse/La caverne/"
    episodes = [(racine + f"Saison{s}/ep{e}.avi", "La caverne de la rose d or") for s in (1, 2) for e in (1, 2)]
    episodes += [(racine + "Saison5/ep1.avi", "La Caverne La Rose D or")]
    # Mêmes mots, mais rangée ailleurs : ce n'est peut-être pas la même série, on n'y touche pas.
    episodes += [("B:/Autre/Rose/Saison1/ep1.avi", "La Caverne La Rose D or")]
    # Des mots différents dans le même dossier : deux séries.
    episodes += [(racine + "Saison9/ep1.avi", "La caverne du dragon")]
    attendu = {racine + "Saison5/ep1.avi": "La caverne de la rose d or"}
    # Des saisons rangées chacune comme une série : réunies sous le nom sans saison, même s'il a moins d'épisodes.
    quantum = "X:/Serie/Quantum Leap (1989)/"
    episodes += [(quantum + "Code Quantum Saison 1/e1.avi", "Code Quantum")]
    episodes += [(quantum + f"Code Quantum Saison 0{s}/e{e}.avi", f"Code Quantum Saison 0{s}") for s in (2, 3) for e in (1, 2)]
    attendu.update({quantum + f"Code Quantum Saison 0{s}/e{e}.avi": "Code Quantum" for s in (2, 3) for e in (1, 2)})
    # Aucun épisode ne porte le nom sans saison : il est retenu quand même.
    episodes += [(f"X:/Serie/Maigret/Maigret Saison {s}/e1.avi", f"Maigret Saison {s}") for s in (1, 2)]
    attendu.update({f"X:/Serie/Maigret/Maigret Saison {s}/e1.avi": "Maigret" for s in (1, 2)})
    obtenu = series_a_reunir(episodes)
    if obtenu != attendu:
        print(f"ÉCHEC  séries à réunir\n   attendu {attendu}\n   obtenu  {obtenu}")
        return 1
    print("Séries écrites de deux façons : réunies comme attendu.")
    return essai_des_dossiers_identifies()


def essai_des_dossiers_identifies() -> int:
    """« Andromeda (2000) {tmdb-2985}/S1/bong.a_s01e01 » : le dossier identifié nomme la série, pas le sigle du fichier."""
    andromeda, zone = "X:/Serie2\\Andromeda (2000) {tmdb-2985}", "X:/Serie2\\The Twilight Zone (1959) {tmdb-6357}"
    sigle, francais = f"{andromeda}\\S1\\bong.a_s01e01_int.avi", f"{zone}\\S1\\La quatrieme dimension S01E01.avi"
    episodes = [(sigle, "BonG A"), (f"{andromeda}\\S2\\Andromeda.S02E01.avi", "Andromeda"),
                (francais, "La quatrième dimension"), (f"{zone}\\S2\\4D S02E01.avi", "4D"),
                ("X:/Serie2\\BSG\\BSG S01E01.avi", "BSG")]
    cas = [
        ("sans fiche, le nom du dossier", series_a_reunir(episodes), {sigle: "Andromeda", francais: "The Twilight Zone", episodes[3][0]: "The Twilight Zone"}),
        ("le nom déjà reconnu est gardé", series_a_reunir(episodes, frozenset({("La quatrième dimension", 6357), ("4D", 12)})),
         {sigle: "Andromeda", episodes[3][0]: "La quatrième dimension"}),
        ("un choix fait à la main aussi", series_a_reunir(episodes[2:3], frozenset({("La quatrième dimension", 0)})), {}),
        ("identifiant lu", serie_du_dossier(sigle)[1:], ("Andromeda", 2985)),
        ("autres écritures", [serie_du_dossier(f"A:/S/{nom}/Saison 1/e.mkv")[1:] for nom in
                              ("Dark (2017) [tmdbid=70523]", "Dark (2017) {tvdb-334824}", "Dark (2017) [imdbid-tt5753856]")],
         [("Dark", 70523), ("Dark", 0), ("Dark", 0)]),
        ("dossiers de saison chargés d'étiquettes", [serie_du_dossier(f"{andromeda}\\{nom}\\e.mkv")[2] for nom in
                                                      ("X-files.1993.S01.x265", "Man.Vs.Wild.S01.FRENCH.DVDRiP.XViD-HTO", "Dark_S02_1080p", "Dark Saison 3 VF")], [2985] * 4),
        ("sous-dossier qui n'est pas une saison", serie_du_dossier(f"{andromeda}\\Série dérivée\\e.mkv"), None),
        ("dossier sans identifiant", serie_du_dossier("X:/Serie2/Andromeda/S1/e.mkv"), None)]
    rates = [f"ÉCHEC  {nom}\n   attendu {attendu}\n   obtenu  {obtenu}" for nom, obtenu, attendu in cas if obtenu != attendu]
    print("\n".join(rates) or "Dossiers identifiés : la série porte leur nom.")
    return 1 if rates else 0


if __name__ == "__main__":
    sys.exit(main())
