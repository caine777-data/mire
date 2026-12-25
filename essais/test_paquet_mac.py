"""
Essai : ce que outils/paquet_mac.py comprend des réponses d'un Mac, fournies ici en texte.

Le contrôle du vrai paquet ne tourne que sur la machine Mac de GitHub (build.yml).

Lancement : python test_paquet_mac.py   (code de sortie 1 si un cas échoue)
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "outils"))
import paquet_mac  # noqa: E402

SAIN = """\
dist/Mire.app/Contents/Frameworks/libmpv.dylib:
\t@rpath/libmpv.dylib (compatibility version 2.0.0, current version 2.5.0)
\t@loader_path/libass.9.dylib (compatibility version 13.0.0, current version 13.4.0)
\t/System/Library/Frameworks/Cocoa.framework/Versions/A/Cocoa (compatibility version 1.0.0, current version 24.0.0)
\t/usr/lib/libSystem.B.dylib (compatibility version 1.0.0, current version 1351.0.0)
"""
PROPRE = "/opt/homebrew/opt/libass/lib/libass.9.dylib"
ECHAPPE = f"""\
libass.9.dylib:
\t{PROPRE} (compatibility version 13.0.0, current version 13.4.0)
\t/opt/homebrew/opt/freetype/lib/libfreetype.6.dylib (compatibility version 27.0.0, current version 27.4.0)
\t/Users/runner/work/mire/mire/prefixe/lib/libavutil.60.dylib (compatibility version 60.0.0, current version 60.8.100)
"""
CONNUS = {"libass.9.dylib": ("libass", "0.17.4", "ISC"), "libintl.8.dylib": ("gettext", "0.26", "GPL-3.0-or-later AND LGPL-2.1-or-later"),
          "libfribidi.0.dylib": ("fribidi", "1.0.18", "GPL-2.0-or-later AND LGPL-2.1-or-later"),
          "libfausse.1.dylib": ("fausse", "1.0", "GPL-2.0-only"), "libabsente.dylib": ("absente", "1.0", "MIT")}


COMPILATION = Path(__file__).parent.parent / ".github" / "workflows" / "build.yml"
# Ces leviers font sortir Mire d'elle-même : ignorés, l'appli compilée reste ouverte et la compilation attend sans fin.
LEVIERS_QUI_FONT_SORTIR = re.compile(r"MIRE_(?:PLANTER|QUITTER)\"? ?=")


def leviers_sans_effet(texte: str) -> list[str]:
    """Les lignes de la compilation qui comptent sur un de ces leviers sans MIRE_ESSAI=1, que l'appli compilée exige."""
    lignes = [ligne.strip() for ligne in texte.splitlines() if not ligne.lstrip().startswith("#")]
    return [ligne for ligne in lignes if LEVIERS_QUI_FONT_SORTIR.search(ligne) and "WaitForExit" not in ligne and "::error::" not in ligne
            and not re.search(r"MIRE_ESSAI ?= ?\"?1", ligne)]


def main() -> int:
    texte, a_revoir = paquet_mac.liste_des_licences(["libass.9.dylib", "libintl.8.dylib", "libfribidi.0.dylib", "libfausse.1.dylib", "QtCore"], CONNUS, {"mpv": "v1", "ffmpeg": "n9"})
    cas = [
        ("paquet qui se suffit", paquet_mac.liens_hors_du_paquet(SAIN, "@rpath/libmpv.dylib"), []),
        ("liens vers Homebrew et vers le dossier de compilation", paquet_mac.liens_hors_du_paquet(ECHAPPE, PROPRE),
         ["/opt/homebrew/opt/freetype/lib/libfreetype.6.dylib", "/Users/runner/work/mire/mire/prefixe/lib/libavutil.60.dylib"]),
        ("la LGPL n'est pas la GPL", paquet_mac.impose_la_gpl("LGPL-2.1-or-later"), False),
        ("une licence au choix évite la GPL", paquet_mac.impose_la_gpl("FTL or GPL-2.0-or-later"), False),
        ("« -or-later » n'est pas un choix", paquet_mac.impose_la_gpl("GPL-2.0-or-later"), True),
        ("bibliothèque GPL signalée, et elle seule", a_revoir, ["libfausse.1.dylib (GPL-2.0-only)"]),
        ("chaque bibliothèque du paquet est nommée", ["  libass.9.dylib : libass 0.17.4, ISC" in texte, "libintl.8.dylib : gettext 0.26, LGPL-2.1-or-later" in texte], [True, True]),
        ("une bibliothèque absente du paquet ne l'est pas", "libabsente" in texte, False),
        ("un levier d'essai sans MIRE_ESSAI se voit", leviers_sans_effet("  MIRE_PLANTER=1 dist/Mire || true"), ["MIRE_PLANTER=1 dist/Mire || true"]),
        ("la compilation n'en a aucun", leviers_sans_effet(COMPILATION.read_text(encoding="utf-8")), []),
        ("le texte de la LGPL est là", "GNU LESSER GENERAL PUBLIC LICENSE" in paquet_mac.TEXTE_LGPL.read_text(encoding="utf-8")[:200], True),
    ]
    echecs = 0
    for nom, obtenu, attendu in cas:
        if obtenu != attendu:
            echecs += 1
            print(f"ÉCHEC  {nom}\n   attendu {attendu!r}\n   obtenu  {obtenu!r}")
    print(f"{len(cas) - echecs} cas conformes sur {len(cas)}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
