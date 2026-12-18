"""
Famille : les profils (enfant, code parental) et les catégories personnelles, côté bibliothèque.

Les règles pures sont dans profils.py et categories.py ; ce module les applique à la base, relit ce qui
s'affiche quand elles changent et prévient l'interface par les signaux de la bibliothèque, passée en paramètre.
"""

from typing import TYPE_CHECKING

from mire import categories, profils, schema

if TYPE_CHECKING:
    from mire.bibliotheque import Bibliotheque


def liste_profils(biblio: "Bibliotheque") -> list[dict]:
    return profils.liste(biblio._base)


def profil_actif(biblio: "Bibliotheque") -> dict:
    """Le profil en cours, ou un objet vide tant qu'aucun profil n'existe."""
    return profils.actif(biblio._base) or {}


def creer_profil(biblio: "Bibliotheque", nom: str) -> str:
    """Crée le profil ; rend "" si c'est fait, sinon la raison du refus, à montrer telle quelle."""
    try:
        profils.creer(biblio._base, nom)
    except profils.ErreurProfil as erreur:
        return str(erreur)
    biblio.profilsChanged.emit()
    return ""


def regler_profil(biblio: "Bibliotheque", identifiant: int, nom: str, enfant: bool, rayons: list) -> str:
    try:
        profils.regler(biblio._base, identifiant, nom, enfant, [str(r) for r in rayons])
    except profils.ErreurProfil as erreur:
        return str(erreur)
    appliquer_profil(biblio)
    return ""


def retirer_profil(biblio: "Bibliotheque", identifiant: int) -> str:
    try:
        profils.retirer(biblio._base, identifiant)
    except profils.ErreurProfil as erreur:
        return str(erreur)
    appliquer_profil(biblio)
    return ""


def choisir_profil(biblio: "Bibliotheque", identifiant: int, seance_en_cours: dict) -> dict:
    """Passe à ce profil. On lui confie la file en cours, il rend celle que le nouveau profil avait laissée."""
    biblio._valider()
    seance = profils.basculer(biblio._base, identifiant, dict(seance_en_cours))
    appliquer_profil(biblio)
    return seance


def appliquer_profil(biblio: "Bibliotheque") -> None:
    """Après tout changement de profil : la vue des titres visibles est refaite, puis tout ce qui s'affiche est relu."""
    biblio._oublier_morceaux()
    schema.refaire_vues(biblio)
    biblio._base.commit()
    biblio._recharger()
    biblio._charger_playlists()
    biblio.profilsChanged.emit()
    # Les chaînes se composent avec les titres visibles : elles sont à refaire.
    biblio.mediaMesure.emit()


def a_un_code(biblio: "Bibliotheque") -> bool:
    return profils.a_un_code(biblio._base)


def code_juste(biblio: "Bibliotheque", code: str) -> bool:
    """Vrai si le code est le bon. Pendant une attente (voir attenteCodeParental), tout code est refusé sans être examiné."""
    if biblio._garde_code.attente():
        return False
    juste = profils.code_juste(biblio._base, code)
    biblio._garde_code.noter(juste)
    return juste


def attente_code(biblio: "Bibliotheque") -> int:
    """Secondes à attendre avant de pouvoir essayer un code, après plusieurs codes faux ; 0 sinon."""
    return biblio._garde_code.attente()


def permis(biblio: "Bibliotheque", chemin: str) -> bool:
    """Vrai si le profil en cours a le droit de lire ce titre. À demander avant toute lecture venue du réseau.

    « infos » décrit tout titre connu, rayons interdits compris : elle ne doit pas servir de permission.
    """
    return biblio._base.execute("SELECT 1 FROM presents WHERE chemin = ?", (chemin,)).fetchone() is not None


def poser_code(biblio: "Bibliotheque", code: str) -> str:
    """Enregistre le code (ou l'efface s'il est vide) ; rend "" ou la raison du refus."""
    try:
        profils.poser_code(biblio._base, code)
    except profils.ErreurProfil as erreur:
        return str(erreur)
    biblio.profilsChanged.emit()
    return ""


def liste_categories(biblio: "Bibliotheque") -> list[dict]:
    return categories.liste(biblio._base)


def ordre_rail(biblio: "Bibliotheque") -> list[str]:
    return categories.ordre(biblio._base)


def ranger_rail(biblio: "Bibliotheque", cles: list) -> None:
    categories.ranger(biblio._base, [str(c) for c in cles])
    biblio.categoriesChanged.emit()


def creer_categorie(biblio: "Bibliotheque", nom: str) -> str:
    """Crée la catégorie ; rend "" si c'est fait, sinon la raison du refus, à montrer telle quelle."""
    try:
        categories.creer(biblio._base, nom)
    except categories.ErreurCategorie as erreur:
        return str(erreur)
    biblio.categoriesChanged.emit()
    return ""


def renommer_categorie(biblio: "Bibliotheque", ancien: str, nouveau: str) -> str:
    try:
        categories.renommer(biblio._base, ancien, nouveau)
    except categories.ErreurCategorie as erreur:
        return str(erreur)
    biblio.categoriesChanged.emit()
    return ""


def retirer_categorie(biblio: "Bibliotheque", nom: str) -> None:
    """Retire la catégorie ; ses titres rejoignent le rayon Films."""
    categories.retirer(biblio._base, nom)
    biblio.categoriesChanged.emit()
    biblio._recharger()
