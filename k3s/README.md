# K3s Deployment Flight-predict

Manifests et charts Kubernetes pour le projet flight-predict, déployé sur un cluster K3s.

> [!NOTE]
> L'accès à l'API Lufthansa du projet est actuellement suspendu (voir le [README principal](../README.md)). Le déploiement fonctionne sans, mais les DAGs d'extraction de vols échouent avec une erreur explicite.

## Structure

```
k3s/
├── airflow/
│   ├── values.yaml                 # Configuration du chart Airflow
│   └── values-test.yaml            # Restrictions matérielles (branche test_kube)
│
├── apis/
│   ├── Chart.yaml
│   ├── values.yaml                 # Valeurs par défaut
│   └── templates/
│       ├── pv.yaml                 # PersistentVolume (stockage local au nœud)
│       ├── pvc.yaml                # PersistentVolumeClaim
│       ├── api-prod/
│       │   ├── deployment.yaml
│       │   └── service.yaml
│       └── api-predict/
│           ├── deployment.yaml
│           └── service.yaml
│
└── monitoring/
    ├── values.yaml                 # Configuration de kube-prometheus-stack
    └── dashboards/                 # Dashboards Grafana (copiés depuis monitoring/grafana/)
```

Le déploiement est automatisé par [`.gitlab/scripts/deploy-kube.sh`](../.gitlab/scripts/deploy-kube.sh) (appelé par le pipeline GitLab CI). Les commandes manuelles ci-dessous en sont l'équivalent.

## Limites de reproductibilité

- **Images publiques** : les images sont construites par le pipeline GitLab et publiées sur le registry GitLab du projet, accessible sans authentification. Aucun secret de pull n'est nécessaire : les charts référencent un secret `gitlab-registry`, mais son absence ne provoque qu'un avertissement dans les événements du pod.
- **Pipeline CI/CD** : il repose sur des runners auto-hébergés et des variables CI privées, il n'est donc pas rejouable tel quel. Le déploiement K3s, lui, ne demande que votre propre cluster et vos propres secrets.
- **Stockage** : le PersistentVolume est local au nœud (cluster mono-nœud). Il est lié au nœud via `persistence.nodeName` et `persistence.hostPath`.
- **Monitoring** : la configuration est fournie, mais elle n'a pas été validée sur cluster.

## Prérequis

1. **Environnement local** :
   - Un cluster K3s en cours d'exécution
   - `kubectl` configuré pour cibler le cluster
   - `helm` installé, en version 4 ou plus (option `--rollback-on-failure`, nommée `--atomic` dans Helm 3)
   - Un dossier de données sur le nœud, accessible en écriture à l'UID 50000 (utilisateur Airflow). Il doit exister avant le déploiement

2. **Vérifier la cible avant toute modification** :
   ```bash
   kubectl config current-context
   kubectl get nodes
   ```

3. **Créer les namespaces** :
   ```bash
   kubectl create namespace flight-project
   kubectl create namespace monitoring
   ```

4. **Créer le secret pour l'API predict** :
   ```bash
   kubectl create secret generic auth-api \
     --from-literal=API_KEY=<votre-mot-de-passe> \
     --namespace=flight-project
   ```

5. **Créer le secret pour Grafana** :
   ```bash
   kubectl create secret generic auth-grafana \
     --from-literal=GF_USER=<votre-username> \
     --from-literal=GF_PASSWORD=<votre-password> \
     --namespace=monitoring
   ```

6. **Compte Lufthansa Developer** : une inscription est obligatoire pour obtenir les clés d'accès (accès du projet actuellement suspendu, voir la note ci-dessus).
   - Lien : [Lufthansa API](https://developer.lufthansa.com/io-docs)
   ```bash
   kubectl create secret generic lufth-credentials \
     --from-literal=Lufth_client_id=<votre-api-key> \
     --from-literal=Lufth_client_secret=<votre-api-secret> \
     --from-literal=Lufth_grant_type=client_credentials \
     --namespace=flight-project
   ```
   > Le nom du secret `lufth-credentials` est référencé dans `values.yaml` via `credentialsSecret`.

> Ces commandes laissent les valeurs dans l'historique du shell. Pour éviter cela : `read -rs API_KEY` puis `--from-literal=API_KEY="$API_KEY"`, ou `--from-env-file`.

## Déploiement

### Avec le script

Le script se lance depuis la racine du dépôt et utilise quatre variables d'environnement. Il s'arrête immédiatement si une variable obligatoire manque :

| Variable | Obligatoire | Rôle |
|----------|-------------|------|
| `IMAGE_TAG` | Oui | SHA court d'un commit construit par le pipeline (branche `test_kube`). Le tag `latest` n'est pas mis à jour |
| `K3S_NODE_NAME` | Non | Nom du nœud qui porte le volume local. Par défaut : premier nœud du cluster |
| `K3S_HOST_PATH` | Oui | Chemin du dossier de données sur ce nœud |
| `CI_COMMIT_BRANCH` | Oui | Si égal à `test_kube`, applique `values-test.yaml` à Airflow |

```bash
export IMAGE_TAG=<sha-court-du-commit>
export K3S_HOST_PATH=<chemin-sur-le-noeud>
export CI_COMMIT_BRANCH=main
bash .gitlab/scripts/deploy-kube.sh
```

### Équivalent manuel

```bash
# APIs + Stockage
helm upgrade --install apis ./k3s/apis \
  --namespace flight-project \
  -f k3s/apis/values.yaml \
  --set persistence.nodeName=<nom-du-noeud> \
  --set persistence.hostPath=<chemin-sur-le-noeud> \
  --set image.tag=<IMAGE_TAG> \
  --rollback-on-failure --timeout 5m

# Airflow
helm repo add apache-airflow https://airflow.apache.org
helm repo update

helm upgrade --install airflow apache-airflow/airflow \
  --version 1.22.0 \
  --namespace flight-project \
  -f k3s/airflow/values.yaml \
  --set images.airflow.tag=<IMAGE_TAG> \
  --timeout 10m

# Monitoring (Prometheus + Grafana)
cp monitoring/grafana/provisioning/dashboards/fastapi.json k3s/monitoring/dashboards/fastapi.json
cp monitoring/grafana/provisioning/dashboards/airflow.json k3s/monitoring/dashboards/airflow.json

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --version "93.9.0" \
  --namespace monitoring --create-namespace \
  -f k3s/monitoring/values.yaml

kubectl create configmap grafana-dashboards \
  --from-file=fastapi.json=k3s/monitoring/dashboards/fastapi.json \
  --from-file=airflow.json=k3s/monitoring/dashboards/airflow.json \
  --namespace monitoring \
  --dry-run=client -o yaml | kubectl apply -f -
```

> Ajouter `-f k3s/airflow/values-test.yaml` à la commande Airflow pour appliquer des restrictions matérielles.

> Seul le déploiement `apis` annule automatiquement les changements en cas d'échec (`--rollback-on-failure`). Airflow et le monitoring n'ont pas ce filet : vérifier l'état des pods après le déploiement.

### Vérifier le déploiement

```bash
kubectl get pods -n flight-project
kubectl get pods -n monitoring
kubectl rollout status deployment/api-prod -n flight-project --timeout=120s
kubectl rollout status deployment/api-predict -n flight-project --timeout=120s
```

### Accès

| Service | Port (NodePort) |
|---------|-----------------|
| Airflow | 32080 |
| API prod | 32081 |
| API predict | 32001 |
| Grafana | 32300 |

## Post-Déploiement

Création de l'utilisateur Airflow :

```bash
kubectl exec -it -n flight-project deployment/airflow-api-server -- \
  airflow users create \
  --username admin \
  --firstname Prenom \
  --lastname Nom \
  --role Admin \
  --email admin@example.com \
  --password <votre-password>
```
