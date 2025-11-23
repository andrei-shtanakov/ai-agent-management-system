#!/bin/bash

# Build Docker Images Script
# Supports both Docker and Podman

set -e

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}🐳 Building Docker Images${NC}"
echo ""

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

# Check if running for Minikube
USE_MINIKUBE=false
if [ "$1" == "--minikube" ]; then
    USE_MINIKUBE=true
    echo -e "${YELLOW}Building for Minikube...${NC}"
    eval $(minikube docker-env)
fi

# Image prefix
PREFIX="ai-agent-management-system"

# Build function
build_image() {
    local name=$1
    local dockerfile=$2
    local context=${3:-.}
    
    echo -e "${YELLOW}Building ${name}...${NC}"
    $CONTAINER_CMD build \
        -t ${PREFIX}_${name}:latest \
        -f ${dockerfile} \
        ${context}
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✅ ${name} built successfully${NC}"
    else
        echo -e "${RED}❌ Failed to build ${name}${NC}"
        exit 1
    fi
}

# Build all images
echo ""
echo -e "${YELLOW}Building core services...${NC}"

build_image "orchestrator" "src/orchestrator/Dockerfile"
build_image "api-gateway" "src/api_gateway/Dockerfile"
build_image "human-proxy" "src/human_proxy/Dockerfile"

echo ""
echo -e "${YELLOW}Building RAG services...${NC}"

build_image "rag-service" "src/rag_service/Dockerfile"
build_image "embedding-service" "src/rag_service/Dockerfile.embedding"

echo ""
echo -e "${YELLOW}Building UI...${NC}"

build_image "web-ui" "src/web_ui/Dockerfile"

echo ""
echo -e "${YELLOW}Building agent runtime...${NC}"

if [ -f "agent_runtime/Dockerfile" ]; then
    build_image "agent-runtime" "agent_runtime/Dockerfile"
else
    echo -e "${YELLOW}⚠️  agent_runtime/Dockerfile not found, skipping...${NC}"
fi

echo ""
echo -e "${GREEN}✅ All images built successfully!${NC}"
echo ""
echo -e "${YELLOW}Image list:${NC}"
$CONTAINER_CMD images | grep ${PREFIX}

echo ""
echo -e "${GREEN}🎉 Done!${NC}"
