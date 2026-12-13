"""
Écoute de fond : relève l'empreinte sonore des épisodes d'une saison, puis y cherche le générique commun.

Fait le lien entre ecoute.py (une empreinte par fichier) et generiques.py (le passage commun à une saison). Sans Qt
ni base : la fonction tourne dans un fil de fond et rend ses résultats par les fonctions qu'on lui donne
(bibliotheque.py y branche ses signaux et choisit les saisons à écouter).
"""

import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

from mire import ecoute, generiques

# Empreinte notée quand un épisode a été écouté sans rien donner (fichier muet, illisible). Une empreinte vide
# veut dire « pas encore écouté » : c'est celle d'un épisode marqué à la main avant que l'écoute ne passe.
EMPREINTE_SANS_SON = b"\x00"


def ecouter(
    saisons: list[list[tuple[str, bytes | None]]], *, doit_arreter: Callable[[], bool],
    sur_episode: Callable[[str, bytes], None], sur_saison: Callable[[list[tuple[str, float, float]]], None],
) -> None:
    """Écoute les épisodes sans empreinte de chaque saison, puis cherche le générique de la saison.

    Une saison est la liste de ses épisodes : (chemin, empreinte déjà relevée ou None). sur_episode(chemin, empreinte)
    est appelé après chaque écoute, pour qu'un arrêt en cours de route ne perde rien ; sur_saison reçoit, pour
    chaque épisode, (chemin, début, fin) du générique, à zéro quand il n'y en a pas. doit_arreter() est consulté
    avant chaque épisode : l'appli se ferme, ou l'utilisateur a coupé l'écoute.
    """
    dossier_temporaire = Path(tempfile.mkdtemp(prefix="mire_ecoute_"))
    try:
        for episodes in saisons:
            empreintes: list[bytes] = []
            for chemin, empreinte in episodes:
                if doit_arreter():
                    return
                if empreinte is None:
                    if not os.path.exists(chemin):
                        # Disque absent ou NAS éteint : rien n'est noté, l'épisode sera écouté une autre fois.
                        empreintes.append(b"")
                        continue
                    empreinte = ecoute.empreinte_sonore(chemin, dossier_temporaire)
                    sur_episode(chemin, empreinte or EMPREINTE_SANS_SON)
                # Un épisode écouté sans résultat ne dit rien aux autres : le consensus attend une empreinte vide.
                empreintes.append(b"" if empreinte == EMPREINTE_SANS_SON else empreinte)
            trouves = generiques.par_consensus(empreintes)
            sur_saison([(chemin, *(trouve or (0.0, 0.0))) for (chemin, _empreinte), trouve in zip(episodes, trouves)])
    finally:
        shutil.rmtree(dossier_temporaire, ignore_errors=True)
