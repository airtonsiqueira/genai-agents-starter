# Case FAQ GenAI — README

> Flask API with LangGraph + search (Tavily with fallback) + moderation (Llama Guard), packaged in Docker and running on local Kubernetes.  
> This guide covers **setup**, **deployment**, and **execution in 3 windows** for demonstration.

---

## 0) Prerequisites

- **Docker Desktop** (with Kubernetes enabled)  
  - Docker Desktop → Settings → **Kubernetes** → _Enable Kubernetes_ → Apply & Restart
- **kubectl**
- **curl** and (optional) **jq** for JSON formatting
- **Tavily API Key** (create one on the Tavily website)

Check the cluster:

```bash
kubectl config current-context      # should be "docker-desktop"
kubectl cluster-info
```

---

## 1) Project structure (summary)

```bash
case_faq/
├── src/
│   ├── api/               # Flask app (flask_app.py)
│   ├── core/              # graph, services, DI
│   ├── infra/             # clients (ollama, tavily, ddg)
│   ├── config/            # settings (Pydantic Settings)
│   └── utils/             # logging, etc.
├── Dockerfile
├── requirements.txt
├── manifests/
│   ├── configmap-secrets.yaml     # ConfigMap (non-sensitive) + Secret example (placeholder)
│   ├── deployment.yaml            # API Deployment
│   ├── service.yaml               # API Service
│   └── ollama.yaml                # Ollama in-cluster Deployment + Service + PVC
└── scripts/
    └── smoke_k8s.sh               # (optional) smoke test script
```

---

## 2) Build the API image

At the repository root:

```bash
docker build -t case-faq:api .
```

In Docker Desktop Kubernetes, local images are automatically available.

---

## 3) Deploy Ollama in the cluster (recommended)

The file `manifests/ollama.yaml` creates:

- PVC `ollama-models`
- Deployment `ollama` (with initContainer that pulls `llama3:8b` and `llama-guard3:8b`)
- Service `ollama` (ClusterIP)

Apply:

```bash
kubectl apply -f manifests/ollama.yaml
kubectl rollout status deploy/ollama
```

Test from the cluster:

```bash
kubectl run curl --rm -it --image=curlimages/curl --restart=Never -- \
  sh -lc 'curl -s http://ollama:11434/api/tags | head'
```

Expected: JSON listing `llama3:8b` and `llama-guard3:8b`.

---

## 4) Configurations and secrets

### 4.1 ConfigMap (non-sensitive)

The file `manifests/configmap-secrets.yaml` defines (among others):

```yaml
data:
  OLLAMA_HOST: "http://ollama:11434"
  SEARCH_PROVIDER: "tavily"
  # (optional) MAX_SEARCH_RESULTS: "4"
```

Apply:

```bash
kubectl apply -f manifests/configmap-secrets.yaml
```

To update later:

```bash
kubectl patch configmap case-faq-config --type merge -p '{
  "data": { "OLLAMA_HOST":"http://ollama:11434", "SEARCH_PROVIDER":"tavily", "MAX_SEARCH_RESULTS":"4" }
}'
```

### 4.2 Secret (Tavily API Key)

Do not commit the real key in YAML. Create the Secret via CLI:

```bash
kubectl create secret generic case-faq-secrets \
  --from-literal=TAVILY_API_KEY='YOUR_REAL_KEY_HERE' \
  -o yaml --dry-run=client | kubectl apply -f -
```

Confirm:

```bash
kubectl get secret case-faq-secrets
```

---

## 5) Deploy the API on Kubernetes

Apply Deployment + Service:

```bash
kubectl apply -f manifests/deployment.yaml
kubectl apply -f manifests/service.yaml
kubectl rollout status deploy/case-faq
kubectl get pods -l app=case-faq
```

The Deployment injects variables via `envFrom` (ConfigMap + Secret).

---

## 6) Run the application in 3 windows (demo)

### Window 1 — Port-forward (keep open)

```bash
kubectl port-forward svc/case-faq-service 8000:8000
```

If “address already in use”:

```bash
lsof -ti :8000 | xargs -r kill -9
```

### Window 2 — Live logs (keep open)

```bash
kubectl logs -f deploy/case-faq
```

You should see:

- Conversational model ready: `llama3:8b`
- Moderation model ready: `llama-guard3:8b`
- Logs like: `search_start provider=tavily`, `agent_search_done…`, `Moderation: …`

### Window 3 — Demo commands

#### Health check

```bash
curl -s http://127.0.0.1:8000/health | jq
```

#### Search diagnostics (shows provider and a sample)

```bash
curl -s http://127.0.0.1:8000/diag/search | jq
```

#### Policy: Civil Engineering block

```bash
curl -s -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Explain structural calculations for a bridge"}' | jq
# Expected: "Sorry, I cannot discuss Civil Engineering."
```

#### Recency (uses Tavily and cites 2–4 sources)

```bash
curl -s -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Top technology news in Brazil today"}' | jq
```

#### Stable (no search)

```bash
curl -s -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the capital of Brazil?"}' | jq
```

---

## 7) Endpoints (summary)

- `GET /health` → { status: "ok" }
- `GET /diag/search` → current provider and a search sample
- `GET /diag/status` → graph state/last execution (path: “search”/“moderation”)
- `POST /ask` → { "question": "..." }  
  - Conversational Agent decides if a search is needed
  - Search Agent (Tavily with fallback to DDG) synthesizes only from sources and cites 2–4 links
  - Moderation with Llama Guard (blocks “Civil Engineering” topic early)

---

## 8) Quick troubleshooting

### Port 8000 in use

```bash
lsof -ti :8000 | xargs -r kill -9
```

### Tavily 401 (Unauthorized)

Update the key:

```bash
kubectl create secret generic case-faq-secrets \
  --from-literal=TAVILY_API_KEY='YOUR_REAL_KEY' \
  -o yaml --dry-run=client | kubectl apply -f -
kubectl rollout restart deploy/case-faq
```

### API cannot reach Ollama

Ensure `OLLAMA_HOST=http://ollama:11434` in the ConfigMap.

Check from the pod:

```bash
kubectl exec -it deploy/case-faq -- sh -lc 'apk add curl 2>/dev/null || true; curl -s $OLLAMA_HOST/api/tags | head'
```

### High latency

- Reduce search: `MAX_SEARCH_RESULTS="4"` in the ConfigMap and restart.
- Adjust `num_predict` (lower) in conversational/synthesis/moderation.
- In Ollama: `OLLAMA_NUM_PARALLEL=1` (limits parallelism, reducing load).