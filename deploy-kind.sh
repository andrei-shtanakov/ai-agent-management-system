#!/bin/bash

# AI Agent Management System - Kind Deployment Script
# Automated deployment on Kind (Kubernetes in Docker)

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 AI Agent Management System - Kind Deployment${NC}"
echo ""

CLUSTER_NAME="ai-agents"

# Check Kind
echo -e "${YELLOW}Checking Kind...${NC}"
if ! command -v kind &> /dev/null; then
    echo -e "${RED}❌ Kind not installed!${NC}"
    echo "Install Kind: brew install kind"
    exit 1
fi

# Check if cluster exists
if kind get clusters 2>/dev/null | grep -q "^${CLUSTER_NAME}$"; then
    echo -e "${GREEN}✅ Kind cluster '${CLUSTER_NAME}' already exists${NC}"
else
    echo -e "${YELLOW}Creating Kind cluster '${CLUSTER_NAME}'...${NC}"
    
    # Create cluster with config
    cat <<EOF | kind create cluster --name ${CLUSTER_NAME} --config=-
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
- role: control-plane
  kubeadmConfigPatches:
  - |
    kind: InitConfiguration
    nodeRegistration:
      kubeletExtraArgs:
        node-labels: "ingress-ready=true"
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
EOF
    
    echo -e "${GREEN}✅ Kind cluster created${NC}"
fi

# Set kubectl context
kubectl cluster-info --context kind-${CLUSTER_NAME}

# Detect container runtime
if command -v podman &> /dev/null; then
    CONTAINER_CMD="podman"
    echo -e "${YELLOW}Using Podman${NC}"
elif command -v docker &> /dev/null; then
    CONTAINER_CMD="docker"
    echo -e "${YELLOW}Using Docker${NC}"
else
    echo -e "${RED}❌ Neither Docker nor Podman found!${NC}"
    exit 1
fi

# Load images into Kind
echo -e "${YELLOW}Building and loading images into Kind...${NC}"

# Build function
build_and_load() {
    local name=$1
    local dockerfile=$2
    local tag="ai-agent-management-system_${name}:latest"
    
    echo -e "${YELLOW}Building ${name}...${NC}"
    $CONTAINER_CMD build -t ${tag} -f ${dockerfile} .
    
    echo -e "${YELLOW}Loading ${name} into Kind...${NC}"
    # For Podman, save and load through Kind
    if [ "$CONTAINER_CMD" == "podman" ]; then
        $CONTAINER_CMD save ${tag} | kind load image-archive /dev/stdin --name ${CLUSTER_NAME}
    else
        kind load docker-image ${tag} --name ${CLUSTER_NAME}
    fi
    
    echo -e "${GREEN}✅ ${name} loaded${NC}"
}

# Build and load all images
build_and_load "orchestrator" "src/orchestrator/Dockerfile"
build_and_load "api-gateway" "src/api_gateway/Dockerfile"
build_and_load "human-proxy" "src/human_proxy/Dockerfile"
build_and_load "rag-service" "src/rag_service/Dockerfile"
build_and_load "embedding-service" "src/rag_service/Dockerfile.embedding"
build_and_load "web-ui" "src/web_ui/Dockerfile"

if [ -f "agent_runtime/Dockerfile" ]; then
    build_and_load "agent-runtime" "agent_runtime/Dockerfile"
fi

echo -e "${GREEN}✅ All images loaded into Kind${NC}"

# Create namespace
echo -e "${YELLOW}Creating namespace...${NC}"
kubectl apply -f k8s/namespace.yaml

# Check secrets
echo -e "${YELLOW}Checking secrets...${NC}"

if ! kubectl get secret orchestrator-secrets -n ai-agents &> /dev/null; then
    echo -e "${YELLOW}Creating secret orchestrator-secrets...${NC}"
    
    # Read from .env if exists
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
        echo "Create .env file with required variables or enter them manually:"
        read -p "Anthropic API Key: " anthropic_key
        read -p "OpenAI API Key (optional): " openai_key
        read -p "Postgres Password: " postgres_pass
        read -p "RabbitMQ Password: " rabbitmq_pass
        
        kubectl create secret generic orchestrator-secrets \
          --from-literal=ANTHROPIC_API_KEY="$anthropic_key" \
          --from-literal=OPENAI_API_KEY="$openai_key" \
          --from-literal=POSTGRES_PASSWORD="$postgres_pass" \
          --from-literal=RABBITMQ_PASSWORD="$rabbitmq_pass" \
          --from-literal=REDIS_PASSWORD="" \
          -n ai-agents
    fi
fi

# Create agent templates ConfigMap
echo -e "${YELLOW}Creating ConfigMap for agent templates...${NC}"
if [ -f "agents/templates.yaml" ]; then
    kubectl create configmap agent-templates \
      --from-file=templates.yaml=agents/templates.yaml \
      -n ai-agents \
      --dry-run=client -o yaml | kubectl apply -f -
fi

# Apply ConfigMaps
echo -e "${YELLOW}Applying ConfigMaps...${NC}"
if [ -d "k8s/configmaps" ]; then
    kubectl apply -f k8s/configmaps/
fi

# Apply StatefulSets (databases)
echo -e "${YELLOW}Deploying databases...${NC}"
kubectl apply -f k8s/statefulsets/

# Wait for databases
echo -e "${YELLOW}Waiting for databases to be ready (may take 2-3 minutes)...${NC}"
kubectl wait --for=condition=ready pod -l component=database -n ai-agents --timeout=300s || true

# Apply Deployments
echo -e "${YELLOW}Deploying services and agents...${NC}"
kubectl apply -f k8s/deployments/

# Apply Services
echo -e "${YELLOW}Creating Services...${NC}"
if [ -d "k8s/services" ]; then
    kubectl apply -f k8s/services/
fi

# Apply HPA
echo -e "${YELLOW}Setting up autoscaling...${NC}"
if [ -d "k8s/hpa" ]; then
    kubectl apply -f k8s/hpa/
fi

# Wait for deployments
echo -e "${YELLOW}Waiting for deployments to be ready...${NC}"
kubectl wait --for=condition=available deployment --all -n ai-agents --timeout=300s || true

# Status
echo ""
echo -e "${GREEN}✅ Deployment complete!${NC}"
echo ""
echo -e "${YELLOW}Pod status:${NC}"
kubectl get pods -n ai-agents

echo ""
echo -e "${YELLOW}Service status:${NC}"
kubectl get svc -n ai-agents

echo ""
echo -e "${GREEN}📱 Access to application:${NC}"
echo ""
echo "API Gateway:"
echo "  http://localhost:8000"
echo "  kubectl port-forward svc/api-gateway 8000:8000 -n ai-agents"
echo ""
echo "Human Proxy (WebSocket):"
echo "  http://localhost:8004"
echo "  kubectl port-forward svc/human-proxy 8004:8000 -n ai-agents"
echo ""
echo "Web UI:"
echo "  http://localhost:3000"
echo "  kubectl port-forward svc/web-ui 3000:3000 -n ai-agents"
echo ""
echo -e "${GREEN}📊 Monitoring:${NC}"
echo "  kubectl get pods -n ai-agents -w"
echo "  kubectl logs -f deployment/orchestrator -n ai-agents"
echo ""
echo -e "${GREEN}🧹 Cleanup:${NC}"
echo "  kind delete cluster --name ${CLUSTER_NAME}"
echo ""
echo -e "${GREEN}🎉 Ready! System is running!${NC}"
