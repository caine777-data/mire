"""
Les textes de la page du téléphone, et la page rendue dans la langue de Mire.

La page (telephone/page.html) est écrite en français et ne passe pas par Qt : lupdate ne la lit pas. Ses textes sont donc
relevés ici, d'où ils rejoignent les fichiers de langue avec ceux des écrans. `essais/test_langue_telephone.py` vérifie que
la liste et la page disent la même chose. Un texte de plus dans la page : l'ajouter ici, puis lancer outils/langues.py.
"""

import json
from pathlib import Path

from PySide6.QtCore import QT_TRANSLATE_NOOP, QCoreApplication

from mire import langue

# Ce que la page porte à remplir (voir la fin de son HTML).
LANGUE_DE_LA_PAGE = b'<html lang="fr">'
PLACE_DES_TEXTES = b'id="textes">{}<'

# QT_TRANSLATE_NOOP ne traduit rien : il signale le texte à lupdate et le rend tel quel.
TEXTES = (
    QT_TRANSLATE_NOOP("telephone", "Relier ce téléphone"),
    QT_TRANSLATE_NOOP("telephone", "Saisissez le code affiché sur l'écran de Mire. Il ne sera demandé qu'une fois pour ce téléphone."),
    QT_TRANSLATE_NOOP("telephone", "Relier"),
    QT_TRANSLATE_NOOP("telephone", "Rien ne sort de votre réseau : ni compte, ni service en ligne."),
    QT_TRANSLATE_NOOP("telephone", "Rien en lecture"),
    QT_TRANSLATE_NOOP("telephone", "Mire attend"),
    QT_TRANSLATE_NOOP("telephone", "Passer le générique"),
    QT_TRANSLATE_NOOP("telephone", "− 10 s"),
    QT_TRANSLATE_NOOP("telephone", "+ 30 s"),
    QT_TRANSLATE_NOOP("telephone", "OK"),
    QT_TRANSLATE_NOOP("telephone", "Retour"),
    QT_TRANSLATE_NOOP("telephone", "Menu"),
    QT_TRANSLATE_NOOP("telephone", "Accueil"),
    QT_TRANSLATE_NOOP("telephone", "Volume −"),
    QT_TRANSLATE_NOOP("telephone", "Muet"),
    QT_TRANSLATE_NOOP("telephone", "Volume +"),
    QT_TRANSLATE_NOOP("telephone", "Soirée"),
    QT_TRANSLATE_NOOP("telephone", "Piste son"),
    QT_TRANSLATE_NOOP("telephone", "Sous-titres"),
    QT_TRANSLATE_NOOP("telephone", "Fin des programmes après ce titre"),
    QT_TRANSLATE_NOOP("telephone", "Chaînes"),
    QT_TRANSLATE_NOOP("telephone", "Aucune chaîne pour l'instant. Elles se composent avec vos fichiers."),
    QT_TRANSLATE_NOOP("telephone", "Rien ne porte ce nom."),
    QT_TRANSLATE_NOOP("telephone", "À suivre"),
    QT_TRANSLATE_NOOP("telephone", "Rien à suivre. Dans Recherche, le bouton + met un titre à la suite."),
    QT_TRANSLATE_NOOP("telephone", "Bibliothèque"),
    QT_TRANSLATE_NOOP("telephone", "Touches"),
    QT_TRANSLATE_NOOP("telephone", "Chercher"),
    QT_TRANSLATE_NOOP("telephone", "Titres"),
    QT_TRANSLATE_NOOP("telephone", "Chargement…"),
    QT_TRANSLATE_NOOP("telephone", "Mire ne répond plus"),
    QT_TRANSLATE_NOOP("telephone", "Code à 6 chiffres affiché par Mire"),
    QT_TRANSLATE_NOOP("telephone", "Position dans le titre"),
    QT_TRANSLATE_NOOP("telephone", "Reculer de 10 secondes"),
    QT_TRANSLATE_NOOP("telephone", "Pause"),
    QT_TRANSLATE_NOOP("telephone", "Avancer de 30 secondes"),
    QT_TRANSLATE_NOOP("telephone", "Haut"),
    QT_TRANSLATE_NOOP("telephone", "Gauche"),
    QT_TRANSLATE_NOOP("telephone", "Droite"),
    QT_TRANSLATE_NOOP("telephone", "Bas"),
    QT_TRANSLATE_NOOP("telephone", "Un titre"),
    QT_TRANSLATE_NOOP("telephone", "Rechercher dans la bibliothèque"),
    QT_TRANSLATE_NOOP("telephone", "Filtrer par titre"),
    QT_TRANSLATE_NOOP("telephone", "Filtrer les titres affichés"),
    QT_TRANSLATE_NOOP("telephone", "Familles du rayon"),
    QT_TRANSLATE_NOOP("telephone", "Onglets"),
    QT_TRANSLATE_NOOP("telephone", "Mire, télécommande"),
    QT_TRANSLATE_NOOP("telephone", "Ce code n'est pas le bon. Il est affiché dans Mire, Réglages, Télécommande."),
    QT_TRANSLATE_NOOP("telephone", "Trop d'essais. Patientez un peu, puis donnez le nouveau code affiché par Mire."),
    QT_TRANSLATE_NOOP("telephone", "Mire ne répond pas. Vérifiez que le téléphone est sur le même Wi-Fi."),
    QT_TRANSLATE_NOOP("telephone", "Le code comporte %1 chiffres."),
    QT_TRANSLATE_NOOP("telephone", "Son coupé"),
    QT_TRANSLATE_NOOP("telephone", "%1 %"),
    QT_TRANSLATE_NOOP("telephone", "En lecture"),
    QT_TRANSLATE_NOOP("telephone", "Choisissez un titre ci-dessous ou sur le poste"),
    QT_TRANSLATE_NOOP("telephone", "Lecture"),
    QT_TRANSLATE_NOOP("telephone", "À suivre (%1)"),
    QT_TRANSLATE_NOOP("telephone", "Ensuite : %1"),
    QT_TRANSLATE_NOOP("telephone", "Monter"),
    QT_TRANSLATE_NOOP("telephone", "Retirer"),
    QT_TRANSLATE_NOOP("telephone", "Lire"),
    QT_TRANSLATE_NOOP("telephone", "Mettre à la suite"),
    QT_TRANSLATE_NOOP("telephone", "%1 s"),
    QT_TRANSLATE_NOOP("telephone", "%1 h %2"),
    QT_TRANSLATE_NOOP("telephone", "%1 min"),
    QT_TRANSLATE_NOOP("telephone", "%1 h %2 min %3"),
    QT_TRANSLATE_NOOP("telephone", "%1 min %2"),
    QT_TRANSLATE_NOOP("telephone", "Ce format ne se lit pas dans le navigateur de cet appareil. Lancez-le sur le poste."),
    QT_TRANSLATE_NOOP("telephone", "Mire ne répond plus."),
    QT_TRANSLATE_NOOP("telephone", "Le partage de la bibliothèque est éteint. Il s'allume sur le poste, dans Réglages, Télécommande."),
    QT_TRANSLATE_NOOP("telephone", "La bibliothèque est vide."),
    QT_TRANSLATE_NOOP("telephone", "Ce rayon est vide."),
    QT_TRANSLATE_NOOP("telephone", "Cette série est vide."),
    QT_TRANSLATE_NOOP("telephone", "Cet album est vide."),
    QT_TRANSLATE_NOOP("telephone", "Aucun film de cette saga."),
    QT_TRANSLATE_NOOP("telephone", "%1 titres"),
    QT_TRANSLATE_NOOP("telephone", "%1 titre"),
    QT_TRANSLATE_NOOP("telephone", "%1 épisodes"),
    QT_TRANSLATE_NOOP("telephone", "%1 épisode"),
    QT_TRANSLATE_NOOP("telephone", "Vu"),
    QT_TRANSLATE_NOOP("telephone", "Rien ne porte ce nom dans « %1 »."),
    QT_TRANSLATE_NOOP("telephone", "Ce titre n'existe plus."),
    QT_TRANSLATE_NOOP("telephone", "Fermer le lecteur"),
    QT_TRANSLATE_NOOP("telephone", "Reprendre à %1"),
    QT_TRANSLATE_NOOP("telephone", "Lire ici"),
    QT_TRANSLATE_NOOP("telephone", "Depuis le début"),
    QT_TRANSLATE_NOOP("telephone", "Lire sur le poste"),
)


def traductions() -> dict[str, str]:
    """Chaque texte de la page dans la langue de Mire. Vide en français : la page a déjà les siens."""
    if langue.courante() == langue.LANGUE_D_ORIGINE:
        return {}
    # Sans passer par `tr`, réservé aux textes écrits dans l'appel : ceux-ci sont déjà relevés plus haut.
    return {texte: QCoreApplication.translate("telephone", texte) for texte in TEXTES}


def page(dossier: Path) -> bytes:
    """La page à servir, dans la langue de Mire."""
    with langue.BASCULE:            # la langue annoncée et les textes sont pris au même instant
        code, traduits = langue.courante(), traductions()
    # « < » s'écrit autrement : un texte ne doit pas pouvoir refermer la balise qui le porte.
    textes = json.dumps(traduits, ensure_ascii=False).replace("<", "\\u003c").encode()
    source = (dossier / "telephone" / "page.html").read_bytes()
    return (source.replace(LANGUE_DE_LA_PAGE, LANGUE_DE_LA_PAGE.replace(b"fr", code.encode()), 1)
            .replace(PLACE_DES_TEXTES, b'id="textes">' + textes + b"<", 1))
