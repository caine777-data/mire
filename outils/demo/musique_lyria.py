"""
Musique de la vidéo de démonstration par Lyria 3 : PAYANT, 0,04 $ par morceau de 30 s. Demander l'accord de Cédric avant chaque lancement.

Le plafond mensuel et le journal des dépenses sont ceux des Reels (journal_gemini.py). Un morceau existant n'est pas redemandé.
Lancement : python outils/demo/musique_lyria.py <dossier des sons> <nom ...>
"""

import base64
import json
import os
import sys
import urllib.request
from pathlib import Path

# Le dossier du journal des dépenses est propre au poste : la variable MIRE_JOURNAL_GEMINI le donne.
sys.path.insert(0, os.environ["MIRE_JOURNAL_GEMINI"])
from journal_gemini import noter_cout, verifier_budget  # noqa: E402  (outil maison, hors du projet)

MODELE = "lyria-3-clip-preview"
ADRESSE = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELE}:generateContent"
COUT_USD = 0.04
DELAI_S = 180
# La musique part au premier zap, à 4,3 s : il lui reste 26 s, et elle doit partir d'un coup, sans introduction.
STRUCTURE = (
    "The full band hits hard on the very first downbeat at 0:00, no intro, no count-in. "
    "The music plays continuously with no pause, no break and no silence until 0:25. "
    "[0:00-0:09] the main hook, a short melody anyone can hum after one listen, stated twice. "
    "[0:09-0:13] the groove opens up, warmer and lighter. "
    "[0:13-0:22] the hook returns, bigger. [0:22-0:26] a classic TV theme ending: a tight unison riff and one final hit. "
    "Vintage analog sound, dry punchy drums, real musicians in a room. No vocals, no synth pads, no electronic drums, no orchestra."
)
CONSIGNES = {
    "lyria_wah": "Instrumental 1970s television show opening theme, funk, 108 BPM, E minor. Cool, cheeky and irresistible. "
                 "Wah wah guitar riff carries the groove, round electric bass, tight breakbeat drums, clavinet, a short trumpet and saxophone hook. " + STRUCTURE,
    "lyria_slap": "Instrumental 1970s television variety show opening theme, upbeat funk, 114 BPM, A minor. Bright, bouncy and proud. "
                  "Slap bass riff up front, tight drums with crisp hi-hats, muted rhythm guitar, Hammond organ stabs, a catchy horn section hook. " + STRUCTURE,
}


def generer(nom: str, dossier: Path) -> None:
    """Demande un morceau et l'écrit. Lève RuntimeError si la réponse ne contient aucun son."""
    if nom not in CONSIGNES:
        raise SystemExit(f"{nom} : aucune consigne, rien n'est demandé.")
    cible = dossier / f"{nom}.mp3"
    if cible.exists():
        print(cible.name, "déjà présent")
        return
    verifier_budget(COUT_USD)
    corps = {"contents": [{"parts": [{"text": CONSIGNES[nom]}]}], "generationConfig": {"responseModalities": ["AUDIO", "TEXT"]}}
    requete = urllib.request.Request(ADRESSE, data=json.dumps(corps).encode("utf-8"), headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=DELAI_S) as reponse:
        donnees = json.load(reponse)
    # Noté dès la réponse : le morceau est facturé même si l'écriture échoue ensuite.
    noter_cout("mire/musique_lyria.py", MODELE, cible.name, COUT_USD, "completed")
    for candidat in donnees.get("candidates", []):
        for morceau in candidat.get("content", {}).get("parts", []):
            if "inlineData" in morceau:
                cible.write_bytes(base64.b64decode(morceau["inlineData"]["data"]))
                print(cible.name, cible.stat().st_size // 1024, "Ko", morceau["inlineData"].get("mimeType"))
                return
    raise RuntimeError(f"{nom} : aucun son, réponse {json.dumps(donnees)[:400]}")


if __name__ == "__main__":
    for demande in sys.argv[2:]:
        generer(demande, Path(sys.argv[1]))
