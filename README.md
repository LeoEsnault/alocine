# Alocine React + FastAPI

Application locale sans authentification : l'accueil s'affiche directement et un profil local est créé automatiquement.

## Installation et démarrage automatique

L'installateur vérifie Python 3.11+ et Node.js 20+. S'ils sont absents ou
obsolètes, il les installe avec le gestionnaire natif disponible (Homebrew sous
macOS, `winget` sous Windows, ou `apt`/`dnf`/`pacman` sous Linux), puis installe
les dépendances et construit le frontend. Lancez-le depuis la racine :

```bash
python3 scripts/install_autostart.py
```

Sous Windows, utilisez `py scripts\install_autostart.py` si `python3` n'est pas disponible.

Le script installe les dépendances backend et frontend, produit le build puis configure le démarrage automatique à l'ouverture de session :

- Linux : service `systemd --user` ;
- macOS : agent `launchd` ;
- Windows : tâche planifiée `Alocine`.

Après l'installation, l'application est accessible sur http://localhost:9000 et l'API sur http://localhost:8091. L'installateur démarre aussi le service ; pour un lancement manuel avec `python3 scripts/start.py`, arrêtez d'abord toute instance existante. Les ports 9000 et 8091 doivent être libres.

Aucun fichier `.env` n'est nécessaire : les adresses locales sont définies dans
le code. L'installateur construit le frontend avant de configurer le démarrage
automatique ; après une modification du frontend, relancez `npm run build` dans
`frontend` avant d'utiliser `scripts/start.py`.

## Démarrage sans Docker

API (Python 3.11+) :

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8091
```

Frontend (dans un second terminal, Node 20+) :

```bash
cd frontend
npm install
npm run dev
```

- Frontend : http://localhost:9000
- API : http://localhost:8091
- Documentation API : http://localhost:8091/docs

L'API récupère automatiquement l'adresse officielle de Purstream depuis le
statut de `purstream.wiki` au chargement de l'application. Elle construit ensuite
l'adresse de l'API avec le sous-domaine `api`. Si le wiki est indisponible, le chargement du
catalogue signale une erreur.

La page `/history` affiche les dernières lectures du profil actif sous forme de
cartes. Sélectionnez un titre pour ouvrir sa fiche et reprendre la lecture.

## Déploiement VPS

La configuration fournie est destinée à un accès local : le frontend appelle
`http://localhost:8091` et l'API accepte les origines locales sur le port 9000.
Pour un accès distant, il faut adapter l'adresse API dans `frontend/src/main.jsx`
et les origines CORS dans `backend/app/main.py`, puis reconstruire le frontend.
Protégez également l'accès à l'API : l'application ne dispose pas d'authentification.

## Démarrage Docker optionnel

```bash
docker compose up -d --build
```

## Arrêt

```bash
docker compose down
```

L'API expose `/api/home`, `/api/catalog` et `/api/health`. La prochaine étape de migration pourra ajouter la fiche détaillée, l'historique et l'authentification avant toute redirection de la route Laravel.
