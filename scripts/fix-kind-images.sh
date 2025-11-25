#!/bin/bash

# Helper script to fix image loading in existing Kind cluster
# Использовать если кластер уже создан, но образы не загрузились

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}🔧 Fixing image loading for Kind cluster${NC}"
echo ""

CLUSTER_NAME=${CLUSTER_NAME:-ai-agents}
TEMP_DIR="/tmp/kind-images-$$"

# Check if cluster exists
if ! kind get clusters 2>/dev/null | grep -q "^${CLUSTER_NAME}$"; then
    echo -e "${RED}❌ Kind cluster '${CLUSTER_NAME}' not found!${NC}"
    echo "Available clusters:"
    kind get clusters
    exit 1
fi

echo -e "${GREEN}✅ Found cluster: ${CLUSTER_NAME}${NC}"

# Create temp directory
mkdir -p "$TEMP_DIR"

# Cleanup function
cleanup() {
    echo -e "${YELLOW}Cleaning up temporary files...${NC}"
    rm -rf "$TEMP_DIR"
}
trap cleanup EXIT

# Function to load image properly
load_image() {
    local tag=$1
    local name=$(echo "$tag" | sed 's/:.*$//' | sed 's/.*\///')
    local temp_file="${TEMP_DIR}/${name}.tar"

    # Check if image exists in podman
    if ! podman image exists "$tag"; then
        echo -e "${YELLOW}⚠️  Image not found: ${tag}${NC}"
        echo -e "${YELLOW}    Please build it first${NC}"
        return 1
    fi

    echo -e "${YELLOW}Loading ${tag}...${NC}"

    # Save to file
    podman save -o "${temp_file}" "${tag}"

    # Load into Kind
    kind load image-archive "${temp_file}" --name "${CLUSTER_NAME}"

    # Cleanup
    rm -f "${temp_file}"

    echo -e "${GREEN}✅ ${tag} loaded${NC}"
}

# Load all images
echo -e "${YELLOW}Loading images into Kind cluster...${NC}"
echo ""

IMAGES=(
    "ai-agent-management-system_orchestrator:latest"
    "ai-agent-management-system_api-gateway:latest"
    "ai-agent-management-system_human-proxy:latest"
    "ai-agent-management-system_web-ui:latest"
    "ai-agent-management-system_rag-service:latest"
    "ai-agent-management-system_embedding-service:latest"
)

# Check if agent-runtime exists
if podman image exists "ai-agent-management-system_agent-runtime:latest"; then
    IMAGES+=("ai-agent-management-system_agent-runtime:latest")
fi

SUCCESS_COUNT=0
FAIL_COUNT=0

for image in "${IMAGES[@]}"; do
    if load_image "$image"; then
        ((SUCCESS_COUNT++))
    else
        ((FAIL_COUNT++))
    fi
done

echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}Summary:${NC}"
echo -e "  ✅ Loaded: ${SUCCESS_COUNT}"
echo -e "  ❌ Failed: ${FAIL_COUNT}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

# Verify images in Kind
echo -e "${YELLOW}Verifying images in Kind...${NC}"
podman exec -it ${CLUSTER_NAME}-control-plane crictl images | grep -i "ai-agent" || {
    echo -e "${RED}⚠️  No images found in Kind${NC}"
}

echo ""
echo -e "${GREEN}✅ Done!${NC}"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo "  1. Create namespace: kubectl create namespace ai-agents"
echo "  2. Deploy: kubectl apply -f k8s/overlays/local-dev/databases-lightweight.yaml"
echo "  3. Check: kubectl get pods -n ai-agents"
echo ""
