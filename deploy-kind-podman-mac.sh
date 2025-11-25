#!/bin/bash

# AI Agent Management System - Kind Deployment for Podman on Mac
# Optimized for resource-constrained environments

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 AI Agent Management System - Kind Deployment (Podman on Mac)${NC}"
echo ""

CLUSTER_NAME="ai-agents"
USE_LIGHTWEIGHT=${USE_LIGHTWEIGHT:-true}

# Check Podman
echo -e "${YELLOW}Checking Podman...${NC}"
if ! command -v podman &> /dev/null; then
    echo -e "${RED}❌ Podman not installed!${NC}"
    echo "Install Podman: brew install podman"
    exit 1
fi

echo -e "${GREEN}✅ Podman found: $(podman --version)${NC}"

# Check Podman machine
echo -e "${YELLOW}Checking Podman machine...${NC}"
if ! podman machine list | grep -q "Currently running"; then
    echo -e "${YELLOW}Starting Podman machine...${NC}"
    podman machine start || {
        echo -e "${YELLOW}Creating Podman machine with extra resources...${NC}"
        podman machine init \
            --cpus 4 \
            --memory 8192 \
            --disk-size 50
        podman machine start
    }
fi

echo -e "${GREEN}✅ Podman machine is running${NC}"

# Check Kind
echo -e "${YELLOW}Checking Kind...${NC}"
if ! command -v kind &> /dev/null; then
    echo -e "${RED}❌ Kind not installed!${NC}"
    echo "Install Kind: brew install kind"
    exit 1
fi

echo -e "${GREEN}✅ Kind found: $(kind --version)${NC}"

# Configure Kind to use Podman
export KIND_EXPERIMENTAL_PROVIDER=podman

# Check if cluster exists
if kind get clusters 2>/dev/null | grep -q "^${CLUSTER_NAME}$"; then
    echo -e "${BLUE}ℹ️  Kind cluster '${CLUSTER_NAME}' already exists${NC}"
    read -p "Delete and recreate? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo -e "${YELLOW}Deleting existing cluster...${NC}"
        kind delete cluster --name ${CLUSTER_NAME}
    else
        echo -e "${GREEN}Using existing cluster${NC}"
        kubectl cluster-info --context kind-${CLUSTER_NAME}
        SKIP_CLUSTER_CREATE=true
    fi
fi

# Create cluster with optimized config
if [ "$SKIP_CLUSTER_CREATE" != "true" ]; then
    echo -e "${YELLOW}Creating Kind cluster '${CLUSTER_NAME}' with optimized config...${NC}"

    # Multi-node cluster for better resource distribution
    cat <<EOF | kind create cluster --name ${CLUSTER_NAME} --config=-
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
# Control plane node
- role: control-plane
  kubeadmConfigPatches:
  - |
    kind: InitConfiguration
    nodeRegistration:
      kubeletExtraArgs:
        node-labels: "ingress-ready=true"
        system-reserved: memory=512Mi,cpu=500m
        kube-reserved: memory=512Mi,cpu=500m
  extraPortMappings:
  # API Gateway
  - containerPort: 30800
    hostPort: 8000
    protocol: TCP
  # Human Proxy
  - containerPort: 30804
    hostPort: 8004
    protocol: TCP
  # Web UI
  - containerPort: 30000
    hostPort: 3000
    protocol: TCP

# Worker node 1 (for databases)
- role: worker
  kubeadmConfigPatches:
  - |
    kind: JoinConfiguration
    nodeRegistration:
      kubeletExtraArgs:
        node-labels: "workload=databases"
        system-reserved: memory=256Mi,cpu=250m
        kube-reserved: memory=256Mi,cpu=250m

# Worker node 2 (for services)
- role: worker
  kubeadmConfigPatches:
  - |
    kind: JoinConfiguration
    nodeRegistration:
      kubeletExtraArgs:
        node-labels: "workload=services"
        system-reserved: memory=256Mi,cpu=250m
        kube-reserved: memory=256Mi,cpu=250m
EOF

    echo -e "${GREEN}✅ Kind cluster created with 3 nodes${NC}"
fi

# Set kubectl context
kubectl cluster-info --context kind-${CLUSTER_NAME}

# Build and load images
echo -e "${YELLOW}Building and loading images into Kind...${NC}"

# Build function optimized for Podman
build_and_load() {
    local name=$1
    local dockerfile=$2
    local tag="ai-agent-management-system_${name}:latest"

    if [ ! -f "$dockerfile" ]; then
        echo -e "${YELLOW}⚠️  Skipping ${name} - Dockerfile not found: ${dockerfile}${NC}"
        return
    fi

    echo -e "${YELLOW}Building ${name}...${NC}"
    podman build -t ${tag} -f ${dockerfile} . --format=docker

    echo -e "${YELLOW}Loading ${name} into Kind...${NC}"
    # Save and load through Kind for Podman
    podman save ${tag} | kind load image-archive /dev/stdin --name ${CLUSTER_NAME}

    echo -e "${GREEN}✅ ${name} loaded${NC}"
}

# Build and load all images
build_and_load "orchestrator" "src/orchestrator/Dockerfile"
build_and_load "api-gateway" "src/api_gateway/Dockerfile"
build_and_load "human-proxy" "src/human_proxy/Dockerfile"
build_and_load "rag-service" "src/rag_service/Dockerfile"
build_and_load "embedding-service" "src/rag_service/Dockerfile.embedding"
build_and_load "web-ui" "src/web_ui/Dockerfile"
build_and_load "agent-runtime" "agent_runtime/Dockerfile"

echo -e "${GREEN}✅ All images loaded into Kind${NC}"

# Create namespace
echo -e "${YELLOW}Creating namespace...${NC}"
kubectl apply -f k8s/namespace.yaml

# Create secrets
echo -e "${YELLOW}Creating secrets...${NC}"

if ! kubectl get secret orchestrator-secrets -n ai-agents &> /dev/null; then
    echo -e "${YELLOW}Creating orchestrator-secrets...${NC}"

    if [ -f ".env" ]; then
        source .env
        kubectl create secret generic orchestrator-secrets \
          --from-literal=ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-}" \
          --from-literal=OPENAI_API_KEY="${OPENAI_API_KEY:-}" \
          --from-literal=POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-postgres123}" \
          --from-literal=RABBITMQ_PASSWORD="${RABBITMQ_PASSWORD:-rabbit123}" \
          --from-literal=REDIS_PASSWORD="${REDIS_PASSWORD:-}" \
          -n ai-agents
    else
        echo -e "${RED}❌ .env file not found!${NC}"
        read -p "Create secrets interactively? (Y/n): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Nn]$ ]]; then
            read -p "Anthropic API Key: " anthropic_key
            read -p "OpenAI API Key (optional): " openai_key

            kubectl create secret generic orchestrator-secrets \
              --from-literal=ANTHROPIC_API_KEY="$anthropic_key" \
              --from-literal=OPENAI_API_KEY="$openai_key" \
              --from-literal=POSTGRES_PASSWORD="postgres123" \
              --from-literal=RABBITMQ_PASSWORD="rabbit123" \
              --from-literal=REDIS_PASSWORD="" \
              -n ai-agents
        fi
    fi
fi

# Create ConfigMaps
echo -e "${YELLOW}Creating ConfigMaps...${NC}"
if [ -f "agents/templates.yaml" ]; then
    kubectl create configmap agent-templates \
      --from-file=templates.yaml=agents/templates.yaml \
      -n ai-agents \
      --dry-run=client -o yaml | kubectl apply -f -
fi

if [ -d "k8s/configmaps" ]; then
    kubectl apply -f k8s/configmaps/
fi

# Deploy databases
echo -e "${YELLOW}Deploying databases...${NC}"

if [ "$USE_LIGHTWEIGHT" = "true" ]; then
    echo -e "${GREEN}Using lightweight database manifests for Mac${NC}"
    kubectl apply -f k8s/overlays/local-dev/databases-lightweight.yaml
else
    echo -e "${YELLOW}Using standard database manifests${NC}"
    kubectl apply -f k8s/statefulsets/
fi

# Wait for databases
echo -e "${YELLOW}Waiting for databases to be ready (2-3 minutes)...${NC}"
kubectl wait --for=condition=ready pod -l component=database -n ai-agents --timeout=300s || {
    echo -e "${YELLOW}⚠️  Some databases may not be ready yet. Checking status...${NC}"
    kubectl get pods -n ai-agents -l component=database
}

# Deploy services
echo -e "${YELLOW}Deploying services...${NC}"
if [ -d "k8s/deployments" ]; then
    kubectl apply -f k8s/deployments/
fi

# Create services
echo -e "${YELLOW}Creating Services...${NC}"
if [ -d "k8s/services" ]; then
    kubectl apply -f k8s/services/
fi

# Apply HPA (optional)
if [ -d "k8s/hpa" ]; then
    echo -e "${YELLOW}Setting up autoscaling (optional)...${NC}"
    kubectl apply -f k8s/hpa/ || echo -e "${YELLOW}⚠️  HPA skipped (metrics-server may not be available)${NC}"
fi

# Wait for deployments
echo -e "${YELLOW}Waiting for deployments...${NC}"
kubectl wait --for=condition=available deployment --all -n ai-agents --timeout=300s || {
    echo -e "${YELLOW}⚠️  Some deployments may not be ready. Checking status...${NC}"
    kubectl get deployments -n ai-agents
}

# Status report
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}✅ Deployment Complete!${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

echo -e "${BLUE}📊 Cluster Information:${NC}"
kubectl get nodes

echo ""
echo -e "${BLUE}🚀 Pod Status:${NC}"
kubectl get pods -n ai-agents -o wide

echo ""
echo -e "${BLUE}🌐 Service Status:${NC}"
kubectl get svc -n ai-agents

echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}📱 Access URLs:${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "${YELLOW}API Gateway:${NC}"
echo "  🌍 http://localhost:8000"
echo "  💻 kubectl port-forward svc/api-gateway 8000:8000 -n ai-agents"
echo ""
echo -e "${YELLOW}Human Proxy (WebSocket):${NC}"
echo "  🌍 http://localhost:8004"
echo "  💻 kubectl port-forward svc/human-proxy 8004:8000 -n ai-agents"
echo ""
echo -e "${YELLOW}Web UI:${NC}"
echo "  🌍 http://localhost:3000"
echo "  💻 kubectl port-forward svc/web-ui 3000:3000 -n ai-agents"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}🔍 Monitoring Commands:${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  📊 Watch all pods:"
echo "     kubectl get pods -n ai-agents -w"
echo ""
echo "  📝 View logs:"
echo "     kubectl logs -f deployment/orchestrator -n ai-agents"
echo "     kubectl logs -f deployment/api-gateway -n ai-agents"
echo ""
echo "  🔍 Describe pod:"
echo "     kubectl describe pod <pod-name> -n ai-agents"
echo ""
echo "  💻 Shell into pod:"
echo "     kubectl exec -it <pod-name> -n ai-agents -- /bin/sh"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}🔧 Resource Information:${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  💾 Using lightweight manifests: ${USE_LIGHTWEIGHT}"
echo "  🖥️  Cluster nodes: 3 (1 control-plane + 2 workers)"
echo "  📦 Resource limits: Optimized for Mac (128-256Mi per pod)"
echo ""
echo -e "${YELLOW}To use standard (production) manifests:${NC}"
echo "  USE_LIGHTWEIGHT=false ./deploy-kind-podman-mac.sh"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}🧹 Cleanup:${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  🗑️  Delete cluster:"
echo "     kind delete cluster --name ${CLUSTER_NAME}"
echo ""
echo "  🔄 Restart deployment:"
echo "     kubectl rollout restart deployment -n ai-agents"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}🎉 System is ready!${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
