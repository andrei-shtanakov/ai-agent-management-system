# Kind Deployment Guide

## Overview

This guide describes how to deploy the AI Agent Management System on Kind (Kubernetes in Docker) for local development and testing.

## Why Kind?

Kind (Kubernetes in Docker) is preferred over Minikube for:
- ✅ Faster startup and better performance
- ✅ Better integration with Docker/Podman
- ✅ Multi-node cluster support
- ✅ More stable on macOS
- ✅ Better CI/CD integration

## Prerequisites

- Kind installed (`brew install kind` on macOS)
- kubectl installed
- Docker or Podman running
- At least 8GB RAM available

## Quick Start

### 1. Prepare Environment

```bash
# Create .env file with your API keys
cp .env.example .env
# Edit .env and add your API keys
```

### 2. Deploy to Kind

```bash
# One command deployment
./deploy-kind.sh
```

This script will:
- Create Kind cluster with proper port mappings
- Build all Docker images
- Load images into Kind cluster
- Create namespace and secrets
- Deploy all services
- Configure networking

### 3. Verify Deployment

```bash
# Run smoke tests
./scripts/test-kind.sh

# Check pod status
kubectl get pods -n ai-agents

# Check services
kubectl get svc -n ai-agents
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Kind Cluster (Docker)                     │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ API Gateway  │  │ Orchestrator │  │ Human Proxy  │     │
│  │ Port: 30800  │  │  (Internal)  │  │ Port: 30804  │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│         ↓                                      ↓             │
│    localhost:8000                        localhost:8004     │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │   Web UI     │  │ RAG Service  │  │  Embedding   │     │
│  │ Port: 30000  │  │  (Internal)  │  │  (Internal)  │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│         ↓                                                    │
│    localhost:3000                                           │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐  │
│  │              Databases (StatefulSets)                 │  │
│  │  PostgreSQL │ Redis │ RabbitMQ │ Qdrant │ Prometheus │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Accessing Services

### Direct Access (Port Mappings)

Kind cluster is configured with port mappings:

```bash
# API Gateway
curl http://localhost:8000/health
open http://localhost:8000/docs

# Human Proxy
curl http://localhost:8004/health

# Web UI
open http://localhost:3000
```

### Port Forwarding (Alternative)

```bash
# API Gateway
kubectl port-forward svc/api-gateway 8000:8000 -n ai-agents

# Human Proxy
kubectl port-forward svc/human-proxy 8004:8000 -n ai-agents

# Web UI
kubectl port-forward svc/web-ui 3000:3000 -n ai-agents

# Orchestrator (internal)
kubectl port-forward svc/orchestrator 8001:8000 -n ai-agents
```

## Managing the Cluster

### View Cluster Info

```bash
# List clusters
kind get clusters

# Get cluster info
kubectl cluster-info --context kind-ai-agents

# View nodes
kubectl get nodes
```

### View Pods and Services

```bash
# All pods
kubectl get pods -n ai-agents

# Watch pods
kubectl get pods -n ai-agents -w

# All services
kubectl get svc -n ai-agents

# Deployments
kubectl get deployments -n ai-agents
```

### View Logs

```bash
# Orchestrator logs
kubectl logs -f deployment/orchestrator -n ai-agents

# API Gateway logs
kubectl logs -f deployment/api-gateway -n ai-agents

# All logs with label
kubectl logs -f -l component=core -n ai-agents

# Previous pod logs (if crashed)
kubectl logs deployment/orchestrator -n ai-agents --previous
```

### Exec into Pods

```bash
# Get shell in orchestrator pod
kubectl exec -it deployment/orchestrator -n ai-agents -- /bin/bash

# Run command in pod
kubectl exec deployment/orchestrator -n ai-agents -- env
```

## Configuration

### Update Secrets

```bash
# Delete existing secret
kubectl delete secret orchestrator-secrets -n ai-agents

# Create new secret
kubectl create secret generic orchestrator-secrets \
  --from-literal=ANTHROPIC_API_KEY="your-new-key" \
  --from-literal=OPENAI_API_KEY="your-new-key" \
  --from-literal=POSTGRES_PASSWORD="your-password" \
  --from-literal=RABBITMQ_PASSWORD="your-password" \
  --from-literal=REDIS_PASSWORD="" \
  -n ai-agents

# Restart deployments to pick up new secrets
kubectl rollout restart deployment -n ai-agents
```

### Update Agent Templates

```bash
# Update ConfigMap
kubectl create configmap agent-templates \
  --from-file=templates.yaml=agents/templates.yaml \
  -n ai-agents \
  --dry-run=client -o yaml | kubectl apply -f -

# Restart orchestrator to reload templates
kubectl rollout restart deployment/orchestrator -n ai-agents
```

### Update Docker Images

```bash
# Rebuild and reload specific image
docker build -t ai-agent-management-system_orchestrator:latest -f src/orchestrator/Dockerfile .
kind load docker-image ai-agent-management-system_orchestrator:latest --name ai-agents

# Restart deployment
kubectl rollout restart deployment/orchestrator -n ai-agents
```

## Scaling

### Manual Scaling

```bash
# Scale API Gateway
kubectl scale deployment api-gateway --replicas=3 -n ai-agents

# Scale Orchestrator
kubectl scale deployment orchestrator --replicas=2 -n ai-agents

# View scaling status
kubectl get deployment -n ai-agents
```

### Auto-scaling

```bash
# View HPA status
kubectl get hpa -n ai-agents

# Describe HPA
kubectl describe hpa agents-hpa -n ai-agents
```

## Troubleshooting

### Pods Not Starting

```bash
# Check pod status
kubectl get pods -n ai-agents

# Describe pod
kubectl describe pod <pod-name> -n ai-agents

# Check events
kubectl get events -n ai-agents --sort-by='.lastTimestamp'

# Check logs
kubectl logs <pod-name> -n ai-agents
```

### Image Pull Errors

Images must be loaded into Kind:

```bash
# Check loaded images
docker exec -it ai-agents-control-plane crictl images

# Reload image
kind load docker-image <image-name>:latest --name ai-agents
```

### Service Not Accessible

```bash
# Check service
kubectl get svc api-gateway -n ai-agents

# Check endpoints
kubectl get endpoints api-gateway -n ai-agents

# Test from within cluster
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -n ai-agents -- \
  curl http://api-gateway:8000/health
```

### Database Connection Issues

```bash
# Check database pods
kubectl get pods -l component=database -n ai-agents

# Check PostgreSQL
kubectl logs -l app=postgres -n ai-agents

# Connect to PostgreSQL
kubectl exec -it <postgres-pod> -n ai-agents -- psql -U agent_user -d agent_system

# Check Redis
kubectl exec -it <redis-pod> -n ai-agents -- redis-cli ping

# Check RabbitMQ
kubectl exec -it <rabbitmq-pod> -n ai-agents -- rabbitmqctl status
```

### Port Conflicts

If ports 8000, 8004, or 3000 are already in use:

```bash
# Find process using port
lsof -i :8000

# Kill process
kill -9 <PID>

# Or use different ports in Kind cluster config
```

## Cleanup

### Delete Deployment

```bash
# Delete namespace (keeps cluster)
kubectl delete namespace ai-agents

# Or delete entire cluster
kind delete cluster --name ai-agents
```

### Clean Docker Images

```bash
# Remove all AI agent images
docker images | grep ai-agent-management-system | awk '{print $3}' | xargs docker rmi -f
```

## Development Workflow

### Typical Development Cycle

```bash
# 1. Make code changes
vim src/orchestrator/service.py

# 2. Rebuild image
docker build -t ai-agent-management-system_orchestrator:latest -f src/orchestrator/Dockerfile .

# 3. Load into Kind
kind load docker-image ai-agent-management-system_orchestrator:latest --name ai-agents

# 4. Restart deployment
kubectl rollout restart deployment/orchestrator -n ai-agents

# 5. Watch logs
kubectl logs -f deployment/orchestrator -n ai-agents

# 6. Test
./scripts/test-kind.sh
```

### Fast Iteration

For faster iteration, use port-forward and run locally:

```bash
# Port-forward databases
kubectl port-forward svc/postgres 5432:5432 -n ai-agents &
kubectl port-forward svc/redis 6379:6379 -n ai-agents &
kubectl port-forward svc/rabbitmq 5672:5672 -n ai-agents &

# Run service locally
cd src/orchestrator
python -m orchestrator.service

# Test locally
curl http://localhost:8000/health
```

## Comparison: Kind vs Minikube vs Podman

| Feature | Kind | Minikube | Podman Compose |
|---------|------|----------|----------------|
| Startup Time | ⚡ Fast | 🐌 Slow | ⚡ Fast |
| Stability (macOS) | ✅ Excellent | ⚠️ Issues | ⚠️ Issues |
| Multi-node | ✅ Yes | ✅ Yes | ❌ No |
| Resource Usage | 💚 Low | 💛 Medium | 💚 Low |
| K8s Features | ✅ Full | ✅ Full | ❌ Limited |
| CI/CD | ✅ Excellent | 💛 Good | 💚 Good |
| Production-like | ✅ Yes | ✅ Yes | ❌ No |

**Recommendation:** Use Kind for local development, Kubernetes for production.

## Advanced Configuration

### Multi-node Cluster

```yaml
# kind-config.yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
- role: control-plane
- role: worker
- role: worker
```

```bash
kind create cluster --name ai-agents --config kind-config.yaml
```

### Custom Networking

```yaml
# kind-config.yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
networking:
  apiServerAddress: "0.0.0.0"
  apiServerPort: 6443
  podSubnet: "10.244.0.0/16"
  serviceSubnet: "10.96.0.0/12"
```

### Load Balancer Support

```bash
# Install MetalLB
kubectl apply -f https://raw.githubusercontent.com/metallb/metallb/v0.13.7/config/manifests/metallb-native.yaml

# Configure IP pool
kubectl apply -f - <<EOF
apiVersion: metallb.io/v1beta1
kind: IPAddressPool
metadata:
  name: example
  namespace: metallb-system
spec:
  addresses:
  - 172.18.255.200-172.18.255.250
EOF
```

## Next Steps

1. ✅ Deploy to Kind: `./deploy-kind.sh`
2. ✅ Run tests: `./scripts/test-kind.sh`
3. 📝 Explore API: http://localhost:8000/docs
4. 🎨 Use Web UI: http://localhost:3000
5. 📊 Monitor: `kubectl get pods -n ai-agents -w`

## Resources

- [Kind Documentation](https://kind.sigs.k8s.io/)
- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [kubectl Cheat Sheet](https://kubernetes.io/docs/reference/kubectl/cheatsheet/)
