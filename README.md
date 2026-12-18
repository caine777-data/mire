# Mire

Lecteur vidéo et audio de bureau et de salon, avec médiathèque. Mire lit les fichiers que l'on possède
(films, séries, vidéos personnelles, musique), sur le poste ou sur un NAS, sans serveur à installer.
Une seule appli pour deux distances : à la souris devant l'ordinateur (Bureau), aux flèches ou à la
télécommande depuis le canapé (Canapé).

Éditeur : studio Icare & Dédale. Ce dépôt est **privé** : il contient le code. Les installeurs sont
diffusés par le dépôt public `caine777-data/mire-releases`.

## Où trouver quoi

| Fichier ou dossier | Contenu |
|---|---|
| `AGENTS.md` | Fiche de reprise : décisions, pièges, état de chaque version. À lire avant de toucher au code. |
| `PRODUCT.md`, `DESIGN.md` | À qui s'adresse Mire, et ses règles visuelles. |
| `FEUILLE_DE_ROUTE.md` | Ce qui est prévu ensuite. |
| `MISE_A_JOUR.md` | Compiler, publier une version, bloquer à distance. |
| `appli/lancer.py` | Point d'entrée de l'appli. |
| `appli/mire/` | Le code Python : bibliothèque, lecteur, fiches en ligne, chaînes, mise à jour. |
| `appli/mire/qml/` | L'interface (Qt Quick). |
| `appli/mire/telephone/` | La page de télécommande servie au téléphone. |
| `appli/serveur.py`, `serveur/` | Le mode serveur (Docker, pour un NAS). |
| `essais/` | Les essais (`test_*.py`) et les outils de mesure. |
| `maquette/` | Les maquettes validées avant le code. |
| `.github/workflows/build.yml` | Compilation Windows, Mac et Linux, et publication. |

## Technique

- Python 3.14, PySide6 6.12 (Qt Quick, QML), libmpv par `python-mpv`.
- Base SQLite locale, dans le dossier de données du poste.
- Dépendances figées dans `requirements.txt`.

## Lancer depuis les sources

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe appli\lancer.py
```

La bibliothèque `libmpv` doit être trouvable par le `PATH` (sous Windows, le dossier qui contient
`libmpv-2.dll`). Celle des compilations vient du workflow `libmpv.yml` (version LGPL).

## Essais

```powershell
.venv\Scripts\python.exe essais\tout.py
```

Chaque `essais/test_*.py` tourne dans son propre processus. Les essais qui lisent une vidéo sont passés
quand le dossier d'échantillons est absent. La compilation rejoue cette suite : un échec l'arrête.

À retenir : le serveur de compilation n'a ni la clé TMDB ni les fichiers ignorés par git. Un essai qui
en dépend passe sur le poste et échoue là-bas.

## Compiler et publier

Depuis l'onglet Actions, workflow **Build installers**, ou en ligne de commande :

```powershell
gh workflow run build.yml --repo caine777-data/mire --ref main
```

- Tout laisser par défaut : compilation d'essai des trois systèmes.
- Décocher `windows`, `macos` ou `linux` : compilation d'essai des seuls systèmes cochés.
- `version` = OUI : publication sur le dépôt public (compile toujours les trois).

Le détail est dans `MISE_A_JOUR.md`.

## Secrets

Aucun secret n'est dans le dépôt. La clé TMDB (`TMDB_TOKEN`) et le jeton de publication
(`RELEASES_TOKEN`) sont des secrets GitHub Actions. En local, la clé TMDB se pose dans
`appli/mire/cle_tmdb.txt`, ignoré par git, ou dans la variable `MIRE_CLE_TMDB`.

## Crédits

Les fiches et affiches viennent de TMDB. This product uses the TMDB API but is not endorsed or
certified by TMDB. Les radios viennent de l'annuaire libre Radio Browser.
