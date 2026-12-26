"""
Essai : tout ce que Python donne à lire passe par `tr`.

Le pendant de test_textes_ecrans.py pour les modules : un texte oublié resterait en français dans une autre langue, sans
aucune erreur. Chaque chaîne du code est soit dans un `tr`, soit reconnue pour ce qu'elle est (une clé, du SQL, un message
du journal), soit dans la liste des valeurs qui ne se traduisent pas, avec sa raison.
L'essai contrôle aussi les `tr` eux-mêmes : lupdate ne trouve que des textes écrits en toutes lettres dans l'appel, et une
phrase appelée au chargement du module serait figée en français, avant le choix de la langue.

Limite : un mot seul, en minuscules et sans accent, ne se distingue pas d'un code.

Lancement : python test_textes_python.py   (code de sortie 1 au premier signalement)
"""
import ast
import re
import sys
from collections.abc import Iterator
from pathlib import Path

MODULES = Path(__file__).parent.parent / "appli" / "mire"
SE_LIT = re.compile(r"^[A-ZÀ-Ý][a-zà-ÿ]+$|[a-zà-ÿ]{2}.* .*[a-zà-ÿ]{2}|[à-ÿ]|\{\} [a-zà-ÿ]{2}|[a-zà-ÿ]{2},? [:«{]|\} (?:h|s)\b")
DU_SQL = re.compile(r"\b(?:SELECT|INSERT|UPDATE|CREATE|DELETE|WHERE|ORDER BY|FROM|JOIN|ALTER|AND|OR|NOT|NULL|COLLATE|CASE|WHEN|PRAGMA|MAX|COUNT|LIKE|THEN|HAVING|IN|LIMIT)\b|\w+ = [\w?'{]|\w+ > 0")
# Une expression régulière, un en-tête de réponse, le gabarit du journal.
UN_MOTIF = re.compile(r"\(\?|\[ \._|; ?charset|-src '|[Mm]ax-[Aa]ge|^bytes |%\(\w+\)")
# Ce que ces appels reçoivent va au journal, à la base ou à une expression régulière, jamais à l'écran.
SANS_LECTEUR = {"debug", "info", "warning", "error", "exception", "critical", "execute", "executemany", "executescript", "compile", "search", "match",
                "sub", "fullmatch", "print"}
# `tr`, et la marque des textes que le téléphone montre (telephone_textes.py) : lupdate les relève tous deux.
PORTES = {"tr", "QT_TRANSLATE_NOOP"}
# Module : ses chaînes qui ressemblent à du texte et n'en sont pas, ou qui restent telles quelles.
RIEN_A_TRADUIRE = {
    "allumage": {"Amorce", "nom du fichier à l'écran", "ouverture lancée"},             # un objet QML ; les étapes du chronomètre d'essai
    "bibliotheque": {"Radio"},                                                          # valeur rangée en base (SOUS_TITRE_RADIO)
    "bonus": {"behind the scenes", "deleted scenes"},                                   # des noms de dossiers
    "categories": {"chaînes", "réglages", "Jetons", "Rail"},                            # noms réservés, tels qu'on pourrait les taper ; contextes de traduction
    "chaines": {"composition des chaînes"},                                             # des noms de fils, ici et plus bas
    "choix_langue": {"Reglages"},                                                       # des types annoncés, ici et pour langue
    "essais_gestes": {"Ctrl", "Geste inconnu dans MIRE_GESTES : {}"},
    # Les échanges avec TMDB, et une erreur qui ne va qu'au journal.
    "fiches": {"Director", "Authorization", "Accept", "Bearer {}", "jaquette coupée en route"},
    "generiques": {"générique", "crédits", "[a-zà-ÿ]+"},                                # des titres de chapitres à reconnaître
    "guide": {"ambiance:Détente"},                                                      # la clé d'une station
    "langue": {"Français", "English", "Deutsch", "Español", "QTranslator | None"},                                                          # chaque langue se nomme dans la sienne
    "maj": {"Version d'essai.", "Test version.", "Accept", "Mire", "réponse de plus de {} octets"},                                                        # essais seulement ; la vraie vient de version.json
    "musique": {"préchargement des morceaux"},
    "noms": {"intégrale"},                                                              # un mot à reconnaître dans un nom de fichier
    "pilote_graphique": {"préchargement du pilote graphique"},
    "partage": {"chemin, titre, sous_titre, rayon, genre, duree, position, vu, vignette, annee, serie, saison, episode"},
    # Des erreurs que leur appelant journalise : l'écran dit autre chose.
    "radios": {"réponse de plus de {} octets"}, "reglages": {"les réglages ne sont pas un dictionnaire"},
    "recherche": {"æ"},                                                                 # une lettre à remplacer
    "reseau": {"Adresse matérielle invalide : {}", "on run argv", "mount volume (item 1 of argv)", "end run"},
    "sauvegarde": {"la copie du jour est mise de côté ({})"},
    "sauvegarde_base": {"Sauvegarde Mire"},                                             # un dossier : la restauration le cherche sous ce nom
    "stations": {"big band", "métal", "new wave", "hip hop", "électro", "opéra", "variété", "raï", "bande originale"},      # lus dans les fichiers
    "temps": {"{jour} {mois}", "{jour} {mois} {annee}", "{semaine} {jour} {mois}"},      # l'ordre des régions où le jour précède le mois
    "telecommande": {"Mire", "Telecommande", "Authorization", "Cookie", "Range", "Host", "Origin"},
}


def _texte(noeud: ast.AST) -> str | None:
    """La chaîne écrite ici, trous d'une f-string compris (« {} ») ; None si ce n'en est pas une."""
    if isinstance(noeud, ast.JoinedStr):
        return "".join(str(part.value) if isinstance(part, ast.Constant) else "{}" for part in noeud.values)
    return noeud.value if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str) else None


def _nom(appel: ast.Call) -> str:
    return getattr(appel.func, "attr", "") or getattr(appel.func, "id", "")


def _parcourir(noeud: ast.AST, dessus: tuple[ast.AST, ...] = ()) -> Iterator[tuple[ast.AST, tuple[ast.AST, ...]]]:
    """Chaque nœud avec ceux qui le contiennent, du plus proche au plus lointain. Une f-string ne livre pas ses morceaux."""
    yield noeud, dessus
    for enfant in ast.iter_child_nodes(noeud):
        if isinstance(noeud, ast.JoinedStr) and isinstance(enfant, ast.Constant):
            continue
        yield from _parcourir(enfant, (noeud, *dessus))


def valeurs_a_nom_affiche(sources: list[str]) -> set[str]:
    """Les valeurs rangées en base que Python sait dire : les clés des tables { "Drame": tr("genres", "Drame") }."""
    return {_texte(cle) for source in sources for table in ast.walk(ast.parse(source)) if isinstance(table, ast.Dict)
            for cle, dit in zip(table.keys, table.values, strict=True) if cle is not None and isinstance(dit, ast.Call) and _nom(dit) == "tr"} - {None}


def _est_un_code(texte: str, dessus: tuple[ast.AST, ...]) -> bool:
    if not SE_LIT.search(texte) or DU_SQL.search(texte) or UN_MOTIF.search(texte) or texte == "Bibliotheque":      # une annotation de type
        return True
    if isinstance(dessus[0], ast.Expr) or any(isinstance(d, ast.Call) and _nom(d) in SANS_LECTEUR for d in dessus):       # une docstring, le journal
        return True
    return False


def signalements(module: str, source: str, valeurs: set[str]) -> list[str]:
    trouves = []
    for noeud, dessus in _parcourir(ast.parse(source)):
        if isinstance(noeud, ast.Call) and _nom(noeud) == "tr":
            if not all(isinstance(argument, ast.Constant) for argument in noeud.args[:3]):
                trouves.append((noeud.lineno, "tr sans texte écrit en toutes lettres"))
            elif len(noeud.args) > 1 and "%n" in noeud.args[1].value and len(noeud.args) < 4:
                trouves.append((noeud.lineno, f"« {noeud.args[1].value} » attend un nombre"))
            if not any(isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) for d in dessus):
                trouves.append((noeud.lineno, "tr appelé au chargement du module, avant le choix de la langue"))
        texte = _texte(noeud)
        if texte is None or any(isinstance(d, ast.Call) and _nom(d) in PORTES for d in dessus):
            continue
        if texte not in valeurs and not _est_un_code(texte, dessus) and texte not in RIEN_A_TRADUIRE.get(module, ()):
            trouves.append((noeud.lineno, f"« {texte[:90]} », hors de tr"))
    return [f"{module}.py:{ligne} : {quoi}" for ligne, quoi in trouves]


PIEGES = {'def f(): return "Reprend lundi"': 1, 'def f(n): return f"{n} vidéos"': 1, 'def f(n): return f"{n} h {n:02d}"': 1, 'def f(n): return f"Film, {n}"': 1,
          'def f(): return tr("a", "Reprend lundi")': 0, 'def f(n): return tr("a", "Film, {}").format(n)': 0, 'def f(n): return tr("a", f"Film, {n}")': 1,
          'A = tr("a", "Reprend lundi")': 1, 'A = (QT_TRANSLATE_NOOP("a", "Reprend lundi"),)': 0, 'def f(n): return tr("a", "%n vidéo(s)")': 1, 'journal.warning("Lecture impossible : %s", e)': 0,
          'def f(): return "SELECT titre FROM medias"': 0, 'def f(): return {"Drame": tr("a", "Drame")}[x]': 0, 'RAYON = "Séries"': 0, 'def f(): return "non_vu"': 0}


def main() -> int:
    # Le relevé doit voir ce qu'il cherche : sans cela, un motif cassé passerait pour un code sans reproche.
    rates = [piege for piege, attendu in PIEGES.items() if len(signalements("piege", piege, {"Séries", "Drame"})) != attendu]
    sources = {f.stem: f.read_text(encoding="utf-8") for f in sorted(MODULES.glob("*.py"))}
    valeurs = valeurs_a_nom_affiche(list(sources.values()))
    trouves = [s for module, source in sources.items() for s in signalements(module, source, valeurs)]
    for echec in [f"le relevé se trompe sur « {p} »" for p in rates] + trouves:
        print("ÉCHEC :", echec)
    if not rates and not trouves:
        print(f"{len(sources)} modules : tout ce qui se lit passe par tr.")
    return 1 if rates or trouves else 0


if __name__ == "__main__":
    sys.exit(main())
