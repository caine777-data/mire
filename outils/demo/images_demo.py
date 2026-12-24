"""
Images de la bibliothèque de démonstration : affiches et plans de films, de séries et de vidéos de famille inventés.

Les captures publiques de Mire ne doivent montrer aucune affiche sous droits. Tout est fabriqué ici, sur ce poste et
gratuitement, avec Flux.2 Klein (Apache 2.0) par ComfyUI, qui doit déjà tourner sur le port 8188. Une image déjà faite n'est
pas refaite : effacer le fichier pour en changer.

Lancement : python outils/demo/images_demo.py <dossier de sortie>
"""

import os
import sys
from pathlib import Path

# Le dossier des outils d'images maison est propre au poste : la variable MIRE_OUTILS_IMAGES le donne.
sys.path[:0] = [r"C:\ComfyUI", os.environ["MIRE_OUTILS_IMAGES"]]
import genere  # noqa: E402  (outils maison, hors du projet)
from genere_klein import workflow_klein  # noqa: E402

AFFICHE, PLAN = (832, 1216), (1344, 768)
PELLICULE = "35mm film still, cinematic lighting, natural film grain, no text, no letters, "
DESSIN = "hand painted animated film still, gouache texture, no text, no letters, "
CASSETTE = "frame from a 1990s home video camcorder tape, soft focus, washed colors, no text, no letters, no date stamp, "
PEINTE = "painted vintage movie poster artwork, bold composition, empty sky area at the top, no text, no letters, "
AFFICHES = {
    "brume": PEINTE + "a man in a long coat walking along a misty canal at night, one street lamp, black and pale yellow",
    "horn": PEINTE + "a three masted sailing ship leaning in a huge green storm wave",
    "minuit": PEINTE + "a giant station clock seen from below, a tiny woman silhouette standing on the clock hand, deep red background",
    "bergen": PEINTE + "a steam train crossing a snowy viaduct at dusk, blue mountains, glowing windows",
    "phare": PEINTE + "a lighthouse on a black rock, its beam lighting a huge shadow in the clouds, sinister teal night",
    "pepin": "children's animated film poster artwork, a small red fox carrying a lantern in an autumn forest, gouache, warm, empty sky at the top, no text",
    "herisson": "children's animated film poster artwork, a hedgehog sitting on a hill looking at an enormous moon, gouache, deep blue, no text",
    "orbite": PEINTE + "a lone astronaut floating above the curve of the earth, orange sun, 1970s science fiction style",
    "tramway": PEINTE + "an empty yellow tramway climbing a steep street in the rain at night, reflections",
    "porto": PEINTE + "a couple seen from behind under one umbrella looking at a river city with tiled roofs, winter light, soft pink and grey",
    "kiosque": PEINTE + "a small round orange kiosk with a plain striped awning on a sunny square, a dog sleeping on its roof, blank walls without any sign, playful, turquoise and orange",
    "sel": PEINTE + "a lone rider crossing a white salt desert, giant orange sun, long shadow",
    "trieste": PEINTE + "a woman in a red dress on the deck of a ferry entering a mediterranean harbour, 1960s style",
    "lilas": PEINTE + "a narrow parisian dead end street full of lilac flowers, a bicycle against a wall, spring morning",
    "quais": PEINTE + "two detectives seen from behind on a foggy river dock with cranes, cold blue, orange coat",
    "boreale": PEINTE + "a small polar research station under green northern lights, red buildings, vast snow",
    "herbes": PEINTE + "a farmhouse alone in tall golden grass, dark storm sky coming",
}
PLANS = {
    "brume": PELLICULE + "black and white, a man in a long coat under a street lamp by a misty canal at night, seen from behind",
    "horn": PELLICULE + "sailors in oilskins on the deck of a tall ship in a storm, spray, green light",
    "bergen": PELLICULE + "interior of an old night train compartment, snow outside the window, warm lamp, empty seats",
    "phare": PELLICULE + "a lighthouse in a storm at night, beam in the fog, teal tones",
    "pepin": DESSIN + "a small red fox with a lantern crossing a wooden bridge in an autumn forest",
    "orbite": PELLICULE + "view from a space station window, the earth at sunrise, astronaut silhouette",
    "sel": PELLICULE + "a lone rider in a white salt desert, huge orange sunset, wide shot",
    "porto": PELLICULE + "a river city with tiled roofs at winter dusk, an iron bridge, a couple seen from behind",
    "quais": PELLICULE + "foggy river dock at dawn, cranes, two people in coats seen from behind, blue tones",
    "boreale": PELLICULE + "a red polar station under northern lights, one lit window, a person walking away in the snow",
    "mariage": CASSETTE + "a village wedding in 1988, the couple seen from behind walking out of a stone church under thrown rice, sunny",
    "biarritz": CASSETTE + "a beach with striped parasols and big waves in summer, seen from the promenade",
    "jardin": CASSETTE + "a long family lunch table in a garden under a tree, adults seen from behind, tablecloth, summer light",
    "noel": CASSETTE + "a living room with a decorated christmas tree, wrapped gifts, an old television, warm light, nobody",
    "neige": CASSETTE + "a snowy garden with a snowman, a wooden sled, a stone house, winter afternoon",
}


def main() -> int:
    sortie = Path(sys.argv[1]).resolve()
    genere.construire_workflow = workflow_klein
    for sorte, demandes, (largeur, hauteur) in (("affiches", AFFICHES, AFFICHE), ("plans", PLANS, PLAN)):
        for rang, (nom, demande) in enumerate(demandes.items()):
            cible = sortie / sorte / f"{nom}.png"
            if cible.exists():
                continue
            brouillon = sortie / "brut" / sorte / nom
            brouillon.mkdir(parents=True, exist_ok=True)
            cible.parent.mkdir(parents=True, exist_ok=True)
            image = genere.generer(genere.SERVEUR_PAR_DEFAUT, demande, largeur, hauteur, 1, 40 + rang, brouillon)[0]
            Path(image).replace(cible)
            print(sorte, nom, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
