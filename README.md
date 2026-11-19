# Alocine React + FastAPI

Application locale sans authentification : l'accueil s'affiche directement et un profil local est créé automatiquement.

## Installation et démarrage automatique

L'installateur vérifie Python 3.11+, une version de Node.js compatible avec Vite
(20.19+ sur Node 20, ou 22.12 et versions ultérieures) et npm. Il installe les outils manquants, les dépendances
Python et Node si nécessaire, construit le frontend, configure le démarrage
automatique puis lance et vérifie l'application.

Depuis la racine du projet, sous Linux ou macOS :

```bash
./scripts/install.sh
```

Sous Windows, dans un terminal :

```bat
scripts\install.cmd
```

Les petits lanceurs installent Python si nécessaire puis exécutent
`scripts/install_autostart.py`, qui contient également le lancement de
l'application. Sous Linux, Python est installé avec `apt`, `dnf` ou `pacman`
et Node.js, si nécessaire, depuis l'archive officielle vérifiée dans `.tools/`.
Sous macOS, Homebrew doit être installé ; sous Windows, App Installer et `winget`
doivent être disponibles. L'installation peut demander une autorisation
administrateur et nécessite une connexion Internet.
Sous Linux, les installations nécessitant `sudo` utilisent `sudo -A` ; un
programme `SUDO_ASKPASS` doit être disponible si une authentification est requise.

Le démarrage automatique a lieu à l'ouverture de la session utilisateur :

- Linux : service `systemd --user` ;
- macOS : agent `launchd` ;
- Windows : tâche planifiée `Alocine`.

Après l'installation, l'application est accessible sur http://localhost:9000
et l'API sur http://localhost:8091. Les ports 9000 et 8091 doivent être libres ;
un conflit ou un échec de démarrage est signalé.

Aucun fichier `.env` n'est nécessaire : les adresses locales sont définies dans
le code. Pour relancer manuellement une installation déjà configurée, exécutez à
nouveau l'installateur ou le script de mise à jour ci-dessous.

## Mise à jour locale

Après avoir mis les fichiers du projet à jour, lancez sous Linux ou macOS :

```bash
./scripts/update.sh
```

Sous Windows :

```bat
scripts\update.cmd
```

Le script vérifie les outils et toutes les dépendances, installe celles qui
manquent ou diffèrent du verrou, reconstruit le frontend, répare la configuration
du démarrage automatique si nécessaire et redémarre l'application. Il vérifie
ensuite que le service et les deux ports répondent. Il ne fait pas de `git pull`
et ne modifie pas les fichiers du dépôt.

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

Le manifeste web fournit le nom, les couleurs et les icônes de l'application
pour l'ajout à l'écran d'accueil sur les navigateurs compatibles. Il n'ajoute
pas de fonctionnement hors ligne.

## Déploiement VPS

La configuration fournie est destinée à un accès local : le frontend appelle
`http://localhost:8091` et l'API accepte les origines locales sur le port 9000.
Pour un accès distant, il faut adapter l'adresse API dans `frontend/src/models/api.js`
et les origines CORS dans `backend/app/main.py`, puis reconstruire le frontend.
Protégez également l'accès à l'API : l'application ne dispose pas d'authentification.

## Organisation Model–View–Presenter

- `frontend/src/models/` contient l'accès à l'API et les données de présentation
  communes ; `presenters/` contient les hooks qui gèrent état et interactions ;
  `views/` contient les composants React et `styles/` les feuilles de style.
  `main.jsx` initialise l'application et conserve leur ordre de chargement.
- `backend/app/models/` contient les schémas, SQLite et le client Purstream ;
  `presenters/` coordonne les opérations et prépare les réponses ; `views/api.py`
  expose les routes HTTP. `main.py` assemble l'application FastAPI.

Les routes, la base SQLite existante et le démarrage automatique restent
inchangés. Pour valider les modifications :

```bash
cd backend && .venv/bin/python -m unittest discover -s tests -v
cd ../frontend && npm run build
```

## Démarrage Docker optionnel

```bash
docker compose up -d --build
```

## Arrêt

```bash
docker compose down
```

La documentation des routes API est accessible sur http://localhost:8091/docs.
