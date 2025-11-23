# Minikube Deployment Guide

## Overview

This guide describes how to deploy the AI Agent Management System on Minikube for production-ready Kubernetes deployment.

## Prerequisites

- Minikube installed (`brew install minikube` on macOS)
- kubectl installed
- Docker or Podman
- At least 8GB RAM and 4 CPU cores available for Minikube

## Architecture

The system is deployed as microservices in Kubernetes:

```
┌─────────────────────────────────────────────────────────────┐
│                      Kubernetes Cluster                      │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ API Gateway  │  │ Orchestrator │  │ Human Proxy  │     │
│  │  (NodePort)  │  │  (ClusterIP) │  │  (NodePort)  │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ RAG Service  │  │  Embedding   │  │   Web UI     │     │
│  │  (ClusterIP) │  │  (ClusterIP) │  │  (NodePort)  │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │  PostgreSQL  │  │    Redis     │  │  RabbitMQ    │     │
│  │(StatefulSet) │  │(StatefulSet) │  │(StatefulSet) │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐                        │
│  │    Qdrant    │  │  Prometheus  │                        │
│  │(StatefulSet) │  │ (Deployment) │                        │
│  └──────────────┘  └──────────────┘                        │
└─────────────────────────────────────────────────────────────┘
```

## Quick Start

### 1. Prepare Environment

Create `.env` file with your API keys:

```bash
cp .env.example .env
# Edit .env and add your API keys
```

### 2. Build Docker Images

```bash
# Build all images for Minikube
./scripts/build-images.sh --minikube
```

### 3. Deploy to Minikube

```bash
# Deploy everything
./deploy-minikube.sh
```

This script will:
- Start Minikube if not running
- Enable required addons (ingress, metrics-server)
- Build all Docker images
- Create namespace and secrets
- Deploy databases (PostgreSQL, Redis, RabbitMQ, Qdrant)
- Deploy application services
- Configure ingress

### 4. Verify Deployment

```bash
# Run smoke tests
./scripts/test-minikube.sh

# Check pod status
kubectl get pods -n ai-agents

# Check services
kubectl get svc -n ai-agents
```

## Accessing Services

### API Gateway

```bash
# Get URL
minikube service api-gateway -n ai-agents --url

# Or use port-forward
kubectl port-forward svc/api-gateway 8000:8000 -n ai-agents
```

Then access: http://localhost:8000/docs

### Web UI

```bash
# Get URL
minikube service web-ui -n ai-agents --url

# Or use port-forward
kubectl port-forward svc/web-ui 3000:3000 -n ai-agents
```

Then access: http://localhost:3000

### Human Proxy (WebSocket)

```bash
# Get URL
minikube service human-proxy -n ai-agents --url

# Or use port-forward
kubectl port-forward svc/human-proxy 8004:8000 -n ai-agents
```

## Configuration

### Secrets

Secrets are stored in `orchestrator-secrets`:

```bash
kubectl get secret orchestrator-secrets -n ai-agents -o yaml
```

To update secrets:

```bash
kubectl delete secret orchestrator-secrets -n ai-agents
kubectl create secret generic orchestrator-secrets \
  --from-literal=ANTHROPIC_API_KEY="your-key" \
  --from-literal=OPENAI_API_KEY="your-key" \
  --from-literal=POSTGRES_PASSWORD="your-password" \
  --from-literal=RABBITMQ_PASSWORD="your-password" \
  --from-literal=REDIS_PASSWORD="" \
  -n ai-agents
```

### ConfigMaps

Agent templates are stored in ConfigMap:

```bash
kubectl get configmap agent-templates -n ai-agents -o yaml
```

To update templates:

```bash
kubectl create configmap agent-templates \
  --from-file=templates.yaml=agents/templates.yaml \
  -n ai-agents \
  --dry-run=client -o yaml | kubectl apply -f -
```

## Scaling

### Manual Scaling

```bash
# Scale API Gateway
kubectl scale deployment api-gateway --replicas=3 -n ai-agents

# Scale Orchestrator
kubectl scale deployment orchestrator --replicas=2 -n ai-agents
```

### Auto-scaling (HPA)

Horizontal Pod Autoscaler is configured for agent pools:

```bash
kubectl get hpa -n ai-agents
```

## Monitoring

### Prometheus Metrics

```bash
# Port-forward Prometheus
kubectl port-forward svc/prometheus 9090:9090 -n ai-agents
```

Access: http://localhost:9090

### Pod Logs

```bash
# View orchestrator logs
kubectl logs -f deployment/orchestrator -n ai-agents

# View API gateway logs
kubectl logs -f deployment/api-gateway -n ai-agents

# View all logs
kubectl logs -f -l component=core -n ai-agents
```

### Pod Status

```bash
# Watch pod status
kubectl get pods -n ai-agents -w

# Describe pod
kubectl describe pod <pod-name> -n ai-agents

# Get events
kubectl get events -n ai-agents --sort-by='.lastTimestamp'
```

## Troubleshooting

### Pods Not Starting

```bash
# Check pod status
kubectl get pods -n ai-agents

# Check pod logs
kubectl logs <pod-name> -n ai-agents

# Describe pod for events
kubectl describe pod <pod-name> -n ai-agents
```

### Image Pull Errors

Make sure images are built in Minikube's Docker daemon:

```bash
eval $(minikube docker-env)
./scripts/build-images.sh
```

### Service Not Accessible

```bash
# Check service
kubectl get svc -n ai-agents

# Check endpoints
kubectl get endpoints -n ai-agents

# Use port-forward as fallback
kubectl port-forward svc/<service-name> <local-port>:<service-port> -n ai-agents
```

### Database Connection Issues

```bash
# Check database pods
kubectl get pods -l component=database -n ai-agents

# Check database logs
kubectl logs -l app=postgres -n ai-agents
kubectl logs -l app=redis -n ai-agents
kubectl logs -l app=rabbitmq -n ai-agents
```

## Cleanup

### Delete Deployment

```bash
# Delete all resources
kubectl delete namespace ai-agents

# Or delete specific resources
kubectl delete -f k8s/deployments/
kubectl delete -f k8s/statefulsets/
```

### Stop Minikube

```bash
minikube stop
```

### Delete Minikube Cluster

```bash
minikube delete
```

## Production Considerations

### Resource Limits

Current resource limits are set for development. For production:

1. Increase memory for Embedding Service (4Gi → 8Gi)
2. Increase CPU for Orchestrator (1000m → 2000m)
3. Add resource requests for all services

### Persistence

StatefulSets use default storage class. For production:

1. Use persistent volume claims with appropriate storage class
2. Configure backup strategy for PostgreSQL
3. Use Redis persistence (RDB or AOF)

### Security

1. Use proper TLS certificates for Ingress
2. Enable network policies
3. Use Pod Security Policies
4. Rotate secrets regularly
5. Enable RBAC with minimal permissions

### High Availability

1. Run multiple replicas of stateless services
2. Use PostgreSQL replication
3. Use Redis Sentinel or Cluster
4. Configure pod disruption budgets
5. Use anti-affinity rules for pod placement

## Next Steps

1. Configure monitoring and alerting
2. Set up CI/CD pipeline
3. Implement backup and restore procedures
4. Configure autoscaling policies
5. Set up logging aggregation (ELK/Loki)
