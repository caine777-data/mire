# Mire serveur : la bibliothèque servie sur le réseau local (NAS, mini-PC).
# NON ESSAYÉ en conteneur à ce jour : écrit d'après ce qui tourne sous Windows (python serveur.py).
# Construction, depuis la racine du dépôt :  docker build -f serveur/Dockerfile -t mire-serveur .
FROM python:3.13-slim

# libmpv : vignettes et durées (la bibliothèque ouvre chaque fichier une fois). python-mpv cherche
#   « libmpv.so », que seul le paquet de développement fournit.
# libgl1, libegl1, libglib2.0-0 : demandés par PySide6 dès l'import, même sans fenêtre.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libmpv-dev libgl1 libegl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /mire
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY appli/serveur.py appli/
COPY appli/mire appli/mire

# Aucune fenêtre dans un conteneur : Qt ne doit pas chercher d'écran.
ENV QT_QPA_PLATFORM=offscreen PYTHONUNBUFFERED=1
EXPOSE 8765
# Les dossiers à servir se donnent dans docker-compose.yml (command).
ENTRYPOINT ["python", "appli/serveur.py", "--donnees", "/donnees", "--hote", "0.0.0.0"]
