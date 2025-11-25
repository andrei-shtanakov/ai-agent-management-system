#!/bin/bash

# AI Agent Management System - Kind Deployment for Podman on Mac (FIXED)
# Исправлена проблема с загрузкой образов

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 AI Agent Management System - Kind Deployment (Podman on Mac - FIXED)${NC}"
echo ""

CLUSTER_NAME="ai-agents"
USE_LIGHTWEIGHT=${USE_LIGHTWEIGHT:-true}
TEMP_DIR="/tmp/kind-images-$$"

# Cleanup function
cleanup() {
    if [ -d "$TEMP_DIR" ]; then
        echo -e "${YELLOW}Cleaning up temporary files...${NC}"
        rm -rf "$TEMP_DIR"
    fi
}
trap cleanup EXIT

# Create temp directory
mkdir -p "$TEMP_DIR"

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
if ! podman machine list 2>/dev/null | grep -q "Currently running"; then
    echo -e "${YELLOW}Starting Podman machine...${NC}"

    if podman machine list 2>/dev/null | grep -q "podman-machine-default"; then
        podman machine start
    else
        echo -e "${YELLOW}Creating Podman machine with optimized resources...${NC}"
        podman machine init \
            --cpus 6 \
            --memory 10240 \
            --disk-size 60
        podman machine start
    fi
fi

echo -e "${GREEN}✅ Podman machine is running${NC}"
podman machine list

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
        kubectl config use-context kind-${CLUSTER_NAME}
        SKIP_CLUSTER_CREATE=true
    fi
fi

# Create cluster with optimized config
if [ "$SKIP_CLUSTER_CREATE" != "true" ]; then
    echo -e "${YELLOW}Creating Kind cluster '${CLUSTER_NAME}' with optimized config...${NC}"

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
  - containerPort: 30800
    hostPort: 8000
    protocol: TCP
  - containerPort: 30804
    hostPort: 8004
    protocol: TCP
  - containerPort: 30000
    hostPort: 3000
    protocol: TCP

# Worker node 1
- role: worker
  kubeadmConfigPatches:
  - |
    kind: JoinConfiguration
    nodeRegistration:
      kubeletExtraArgs:
        node-labels: "workload=databases"
        system-reserved: memory=256Mi,cpu=250m
        kube-reserved: memory=256Mi,cpu=250m

# Worker node 2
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
kubectl config use-context kind-${CLUSTER_NAME}
kubectl cluster-info --context kind-${CLUSTER_NAME}

# Build and load images with FIXED method for Podman
echo -e "${YELLOW}Building and loading images into Kind...${NC}"

# Build function optimized for Podman - FIXED VERSION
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

    echo -e "${YELLOW}Loading ${name} into Kind (via temp file)...${NC}"

    # FIXED: Use temporary file instead of pipe to avoid tar corruption
    local temp_archive="${TEMP_DIR}/${name}.tar"

    # Save to temporary file
    podman save -o "${temp_archive}" ${tag}

    # Load from file into Kind
    kind load image-archive "${temp_archive}" --name ${CLUSTER_NAME}

    # Clean up temp file
    rm -f "${temp_archive}"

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

# Create namespace FIRST
echo -e "${YELLOW}Creating namespace...${NC}"
kubectl create namespace ai-agents --dry-run=client -o yaml | kubectl apply -f -
kubectl get namespace ai-agents
echo -e "${GREEN}✅ Namespace 'ai-agents' created${NC}"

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
        echo -e "${GREEN}✅ Secrets created from .env${NC}"
    else
        echo -e "${YELLOW}⚠️  .env file not found. Creating with defaults...${NC}"
        read -p "Anthropic API Key (required): " anthropic_key
        read -p "OpenAI API Key (optional, press Enter to skip): " openai_key

        kubectl create secret generic orchestrator-secrets \
          --from-literal=ANTHROPIC_API_KEY="${anthropic_key}" \
          --from-literal=OPENAI_API_KEY="${openai_key}" \
          --from-literal=POSTGRES_PASSWORD="postgres123" \
          --from-literal=RABBITMQ_PASSWORD="rabbit123" \
          --from-literal=REDIS_PASSWORD="" \
          -n ai-agents
        echo -e "${GREEN}✅ Secrets created${NC}"
    fi
else
    echo -e "${GREEN}✅ Secrets already exist${NC}"
fi

# Create ConfigMaps
echo -e "${YELLOW}Creating ConfigMaps...${NC}"
if [ -f "agents/templates.yaml" ]; then
    kubectl create configmap agent-templates \
      --from-file=templates.yaml=agents/templates.yaml \
      -n ai-agents \
      --dry-run=client -o yaml | kubectl apply -f -
    echo -e "${GREEN}✅ Agent templates ConfigMap created${NC}"
fi

if [ -d "k8s/configmaps" ]; then
    kubectl apply -f k8s/configmaps/
    echo -e "${GREEN}✅ ConfigMaps applied${NC}"
fi

# Deploy databases
echo -e "${YELLOW}Deploying databases...${NC}"

if [ "$USE_LIGHTWEIGHT" = "true" ]; then
    echo -e "${GREEN}Using lightweight database manifests for Mac${NC}"
    if [ -f "k8s/overlays/local-dev/databases-lightweight.yaml" ]; then
        kubectl apply -f k8s/overlays/local-dev/databases-lightweight.yaml
        echo -e "${GREEN}✅ Lightweight databases deployed${NC}"
    else
        echo -e "${YELLOW}⚠️  Lightweight manifests not found, using standard${NC}"
        kubectl apply -f k8s/statefulsets/
    fi
else
    echo -e "${YELLOW}Using standard database manifests${NC}"
    kubectl apply -f k8s/statefulsets/
    echo -e "${GREEN}✅ Standard databases deployed${NC}"
fi

# Wait for databases
echo -e "${YELLOW}Waiting for databases to be ready (this may take 2-3 minutes)...${NC}"
kubectl wait --for=condition=ready pod -l component=database -n ai-agents --timeout=300s 2>/dev/null || {
    echo -e "${YELLOW}⚠️  Some databases may not be ready yet. Current status:${NC}"
    kubectl get pods -n ai-agents -l component=database
    echo -e "${YELLOW}Continuing anyway...${NC}"
}

# Deploy services
echo -e "${YELLOW}Deploying services...${NC}"
if [ -d "k8s/deployments" ]; then
    kubectl apply -f k8s/deployments/
    echo -e "${GREEN}✅ Services deployed${NC}"
fi

# Create services
echo -e "${YELLOW}Creating Services...${NC}"
if [ -d "k8s/services" ]; then
    kubectl apply -f k8s/services/
    echo -e "${GREEN}✅ Services created${NC}"
fi

# Apply HPA (optional)
if [ -d "k8s/hpa" ]; then
    echo -e "${YELLOW}Setting up autoscaling (optional)...${NC}"
    kubectl apply -f k8s/hpa/ 2>/dev/null || echo -e "${YELLOW}⚠️  HPA skipped (metrics-server may not be available)${NC}"
fi

# Wait for deployments
echo -e "${YELLOW}Waiting for deployments to be ready...${NC}"
kubectl wait --for=condition=available deployment --all -n ai-agents --timeout=300s 2>/dev/null || {
    echo -e "${YELLOW}⚠️  Some deployments may not be ready. Current status:${NC}"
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
echo -e "${YELLOW}Ports are mapped automatically via Kind:${NC}"
echo ""
echo -e "  🌍 ${GREEN}Web UI:${NC} http://localhost:3000"
echo -e "  🌍 ${GREEN}API Gateway:${NC} http://localhost:8000"
echo -e "  🌍 ${GREEN}Human Proxy:${NC} http://localhost:8004"
echo ""
echo -e "${YELLOW}Or use port-forward if needed:${NC}"
echo "  kubectl port-forward svc/web-ui 3000:3000 -n ai-agents &"
echo "  kubectl port-forward svc/api-gateway 8000:8000 -n ai-agents &"
echo "  kubectl port-forward svc/human-proxy 8004:8000 -n ai-agents &"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}🔍 Useful Commands:${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  📊 Watch pods:"
echo "     kubectl get pods -n ai-agents -w"
echo ""
echo "  📝 View logs:"
echo "     kubectl logs -f deployment/orchestrator -n ai-agents"
echo "     kubectl logs -f deployment/api-gateway -n ai-agents"
echo ""
echo "  🔍 Debug pod:"
echo "     kubectl describe pod <pod-name> -n ai-agents"
echo "     kubectl exec -it <pod-name> -n ai-agents -- /bin/sh"
echo ""
echo "  🔄 Restart deployment:"
echo "     kubectl rollout restart deployment/<name> -n ai-agents"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}🧹 Cleanup:${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo "  🗑️  Delete cluster:"
echo "     kind delete cluster --name ${CLUSTER_NAME}"
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}🎉 System is ready! Happy coding! 🚀${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
