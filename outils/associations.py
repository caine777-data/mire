"""
Déclare Mire au système comme lecteur de ses formats, au moment de la compilation.

  - Windows : écrit les lignes [Registry] de l'installeur Inno Setup (incluses par Mire.iss, voir build.yml) ;
  - macOS : ajoute CFBundleDocumentTypes à l'Info.plist du paquet.

Les extensions viennent des listes de l'appli : un format ajouté là-bas est déclaré ici sans rien recopier.

Mire se propose, elle ne s'impose pas. Aucune association existante n'est remplacée : sous Windows, la valeur par
défaut d'une extension n'est jamais écrite, et le choix reste à l'utilisateur (page « Applications par défaut »).

Lancement : python outils/associations.py windows <fichier.iss à écrire>
            python outils/associations.py mac <Info.plist à compléter>
"""

import plistlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "appli"))

from mire.constantes import EXTENSIONS_AUDIO  # noqa: E402
from mire.suivi_fichiers import EXTENSIONS_VIDEO  # noqa: E402

# Identifiant de type (ProgId), nom montré dans la colonne « Type » de l'Explorateur, extensions.
# L'installeur Windows prend ces noms dans sa langue (NOMS_WINDOWS) ; le Mac garde ceux-ci.
FAMILLES = (
    ("Mire.Video", "Vidéo", EXTENSIONS_VIDEO),
    ("Mire.Audio", "Musique", EXTENSIONS_AUDIO),
)
CLASSES = r"Software\Classes"
CAPACITES = r"Software\Mire\Capabilities"
# Le nom sous lequel Windows range Mire : la page des Réglages l'ouvre par ce nom (registeredAppUser=Mire).
NOM_ENREGISTRE = "Mire"
# Messages de l'installeur, écrits dans chaque langue par build.yml ([CustomMessages]).
DESCRIPTION = "{cm:Description}"
NOMS_WINDOWS = {"Mire.Video": "{cm:TypeVideo}", "Mire.Audio": "{cm:TypeAudio}"}
ICONE = r"{app}\Mire.exe,0"
# Guillemets doublés : c'est ainsi qu'Inno Setup écrit un guillemet dans une chaîne.
COMMANDE = r'""{app}\Mire.exe"" ""%1""'


def _valeur(cle: str, nom: str, donnee: str, drapeaux: str) -> str:
    return f'Root: HKCU; Subkey: "{cle}"; ValueType: string; ValueName: "{nom}"; ValueData: "{donnee}"; Flags: {drapeaux}'


def lignes_registre() -> list[str]:
    """Les lignes de la section [Registry]. Une clé propre à Mire part entière à la désinstallation, une clé partagée
    ne perd que la valeur de Mire. Inno Setup défait dans l'ordre inverse : une clé s'écrit avant ce qu'elle contient."""
    a_mire = "uninsdeletekey"
    lignes = [
        _valeur(rf"{CLASSES}\Applications\Mire.exe", "FriendlyAppName", NOM_ENREGISTRE, a_mire),
        _valeur(rf"{CLASSES}\Applications\Mire.exe\shell\open\command", "", COMMANDE, a_mire),
        r'Root: HKCU; Subkey: "Software\Mire"; Flags: uninsdeletekeyifempty',
        _valeur(CAPACITES, "ApplicationName", NOM_ENREGISTRE, a_mire),
        _valeur(CAPACITES, "ApplicationDescription", DESCRIPTION, a_mire),
        _valeur(CAPACITES, "ApplicationIcon", ICONE, a_mire),
    ]
    for identifiant, _nom, extensions in FAMILLES:
        lignes += [
            _valeur(rf"{CLASSES}\{identifiant}", "", NOMS_WINDOWS[identifiant], a_mire),
            _valeur(rf"{CLASSES}\{identifiant}\DefaultIcon", "", ICONE, a_mire),
            _valeur(rf"{CLASSES}\{identifiant}\shell\open\command", "", COMMANDE, a_mire),
        ]
        for extension in sorted(extensions):
            lignes += [
                rf'Root: HKCU; Subkey: "{CLASSES}\{extension}"; Flags: uninsdeletekeyifempty',
                rf'Root: HKCU; Subkey: "{CLASSES}\{extension}\OpenWithProgids"; Flags: uninsdeletekeyifempty',
                _valeur(rf"{CLASSES}\{extension}\OpenWithProgids", identifiant, "", "uninsdeletevalue"),
                _valeur(rf"{CAPACITES}\FileAssociations", extension, identifiant, a_mire),
            ]
    # En dernier : Windows ne lit les capacités qu'à partir d'ici, elles doivent déjà être complètes.
    lignes.append(_valeur(r"Software\RegisteredApplications", NOM_ENREGISTRE, CAPACITES, "uninsdeletevalue"))
    return lignes


def types_de_documents() -> list[dict]:
    """CFBundleDocumentTypes. « Alternate » : Mire paraît dans « Ouvrir avec » sans prendre la place du lecteur en cours."""
    return [{"CFBundleTypeName": nom, "CFBundleTypeRole": "Viewer", "LSHandlerRank": "Alternate",
             "CFBundleTypeExtensions": sorted(e.removeprefix(".") for e in extensions)}
            for _identifiant, nom, extensions in FAMILLES]


def ecrire_windows(sortie: Path) -> None:
    # UTF-8 avec marque d'ordre : sans elle, Inno Setup lirait les accents dans la page de code du poste.
    sortie.write_text("[Registry]\n" + "\n".join(lignes_registre()) + "\n", encoding="utf-8-sig")


def completer_mac(plist: Path) -> None:
    contenu = plistlib.loads(plist.read_bytes())
    contenu["CFBundleDocumentTypes"] = types_de_documents()
    plist.write_bytes(plistlib.dumps(contenu))


ACTIONS = {"windows": ecrire_windows, "mac": completer_mac}

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ACTIONS:
        sys.exit(__doc__)
    ACTIONS[sys.argv[1]](Path(sys.argv[2]))
