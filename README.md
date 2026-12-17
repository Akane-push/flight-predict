# Flight-predict

Projet personnel visant à déployer un projet de prédiction de retards de vols (Lufthansa, vols directs) avec Docker, Kubernetes et Gitlab CI.

Le dépôt GitHub est un miroir du projet principal hébergé sur [GitLab](https://gitlab.com/Akane-Push/flight-predict).

### Compléments
- [Architecture du projet](docs/ARCHITECTURE.md)
- [Documentation pour le déploiement de Kubernetes](k3s/README.md)
- Infrastructure as Code (Terraform + Ansible): [GitHub](https://github.com/Akane-push/terraform-flight-predict) - [GitLab](https://gitlab.com/Akane-Push/terraform-flight-predict)

> [!NOTE]
> **État de l'accès à l'API Lufthansa (décembre 2026)** : mon accès à l'API
> Lufthansa Developer est temporairement suspendu, dans l'attente d'une
> validation de mon compte par l'équipe Lufthansa. L'extraction de nouvelles
> données de vols est donc en pause : les DAGs d'extraction échouent avec une
> erreur explicite. Le déploiement de la stack (Airflow, monitoring) et
> l'infrastructure n'en dépendent pas : voir
> [Reproduire le projet](#reproduire-le-projet-en-docker-compose).
> Le déploiement K3s demandent vos propres comptes (voir
> [k3s/README.md](k3s/README.md)).

## Objectif

Le système intègre un pipeline ELT orchestré par Airflow, un stockage au format Parquet et un modèle de machine learning, entraîné avec XGBoost (réglé avec scikit-learn). Les données seront consultables à l'aide d'une API FastAPI.

## Arborescence

```text
flight-predict/
├── .gitlab/
│   ├── checks/            # Checks qualité et sécurité (gitleaks, lint, tests unitaires)
│   └── pipelines/         # Modules CI/CD (build, tests d'image, déploiement)
├── airflow/
│   └── dags/              # DAGs Airflow (extraction, entraînement modèle)
├── api-predict/           # API FastAPI: Prédictions + liste aéroports
├── api-prod/              # API FastAPI: Déclenchement des DAGs
├── docs/                  # Architecture
├── k3s/                   # Charts Helm (déploiement K3s)
│   ├── airflow/
│   └── apis/
├── monitoring/             # Config Prometheus, Grafana, StatsD
├── src/
│   ├── api_tools/          # FastAPI: exceptions communes, auth., rate limiting
│   ├── extract_data/       # Extraction vols / météo
│   ├── lufthansa/          # Auth., client HTTP et erreurs typées de l'API Lufthansa
│   ├── reference_data/     # Données de référence (aéroports étudiés, pays)
│   └── tools/              # Tâches Airflow (get_datas), nettoyage, ML
├── tests/                  # Tests unitaires des API (pytest, Airflow simulé)
├── .gitlab-ci.yml
├── docker-compose.yaml
└── pyproject.toml          # Poetry
```

## Avancement

### Phase 1:
- [x] Récupération des données vols (Lufthansa) et météo (Open-Meteo)
- [x] Stockage des données
- [x] Orchestration (Airflow)
- [x] Nettoyage des données pour le modèle
- [x] Entraînement du modèle avec scikit-learn

### Phase 2:
- [x] FastAPI - Core (API Prod)
- [ ] FastAPI - Prédiction (API Predict)
- [ ] FastAPI - Démo (API Demo)

### Phase 3:
- [x] Pipeline CI (Build, Lint & Sécurité)
- [x] Pipeline CD
- [x] Kubernetes
- [x] Monitoring (Prometheus + Grafana)
- [x] Pipeline CI (Tests applicatifs)

---

## Reproduire le projet en Docker Compose

**Ce projet ne contient pas de Fake Datas.** Sans identifiants Lufthansa, la stack démarre mais reste vide. L'extraction météo dépend des vols déjà extraits (voir [l'architecture](docs/ARCHITECTURE.md)), donc aucune donnée n'est produite en aval.

1.  **Compte Lufthansa Developer** : Une inscription est obligatoire pour obtenir les clés d'accès.
    -   Lien : [LufthansaAPI](https://developer.lufthansa.com/io-docs)
2.  **Environnement Local** :
    -   Docker & Docker Compose (recommandé pour Airflow et PostgreSQL)

## Configuration

Le projet repose sur un fichier d'environnement `.env` pour la gestion des secrets et des chemins. Ce fichier n'est **pas versionné** pour des raisons de sécurité.

Créez un fichier `.env` à la racine du projet avec la structure suivante :

```ini
# --- Lufthansa API ---
Lufth_client_id=VOTRE_CLIENT_ID
Lufth_client_secret=VOTRE_CLIENT_SECRET
Lufth_grant_type=client_credentials

# --- Base de données PostgreSQL pour Airflow ---
POSTGRES_USER=
POSTGRES_PASSWORD=

# --- Airflow ---
AIRFLOW_USER=admin
AIRFLOW_PASSWORD=admin
AIRFLOW_LOGS_PATH=
AIRFLOW_API_ISSUER=
AIRFLOW_API_SECRET=
AIRFLOW_UID=50000           # Évite l'erreur ModuleNotFoundError/PermissionError lors des imports Python (urllib3).

# --- Config ---
API_KEY=                    # Mot de passe pour l'API predict

# --- Chemins de stockage ---
EXTRACTED_PATH=./datas/extracted
PENDING_PATH=./datas/pending
ARCHIVES_PATH=./datas/archives
MODEL_PATH=./datas/model
REFERENCE_PATH=./datas/reference
```

## Ports (Docker Compose)
- Airflow: 8080
- API prod: 8081 (Nécessite de générerer un token Airflow depuis l'interface)
- API predict: 8001
- Prometheus: 6090
- Grafana: 6091
