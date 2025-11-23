#!/bin/bash

# Test Kind Deployment Script
# Runs smoke tests on deployed services

set -e

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}🧪 Testing Kind Deployment${NC}"
echo ""

NAMESPACE="ai-agents"
CLUSTER_NAME="ai-agents"

# Check if cluster exists
if ! kind get clusters 2>/dev/null | grep -q "^${CLUSTER_NAME}$"; then
    echo -e "${RED}❌ Kind cluster '${CLUSTER_NAME}' not found!${NC}"
    echo "Run ./deploy-kind.sh first"
    exit 1
fi

# Check if namespace exists
if ! kubectl get namespace $NAMESPACE &> /dev/null; then
    echo -e "${RED}❌ Namespace $NAMESPACE not found!${NC}"
    echo "Run ./deploy-kind.sh first"
    exit 1
fi

# Test function
test_endpoint() {
    local name=$1
    local url=$2
    local expected_status=${3:-200}
    
    echo -e "${YELLOW}Testing ${name}...${NC}"
    
    status=$(curl -s -o /dev/null -w "%{http_code}" $url 2>/dev/null || echo "000")
    
    if [ "$status" == "$expected_status" ]; then
        echo -e "${GREEN}✅ ${name}: OK (HTTP $status)${NC}"
        return 0
    else
        echo -e "${RED}❌ ${name}: FAILED (HTTP $status, expected $expected_status)${NC}"
        return 1
    fi
}

# Check pod status
echo -e "${YELLOW}Checking pod status...${NC}"
kubectl get pods -n $NAMESPACE

echo ""
echo -e "${YELLOW}Waiting for pods to be ready...${NC}"
kubectl wait --for=condition=ready pod -l app=orchestrator -n $NAMESPACE --timeout=60s || true
kubectl wait --for=condition=ready pod -l app=api-gateway -n $NAMESPACE --timeout=60s || true

echo ""
echo -e "${YELLOW}Setting up port-forwards...${NC}"

# Start port-forwards in background
kubectl port-forward svc/api-gateway 8000:8000 -n $NAMESPACE &
PF_API=$!
sleep 3

kubectl port-forward svc/human-proxy 8004:8000 -n $NAMESPACE &
PF_HUMAN=$!
sleep 2

# Run tests
FAILED=0

echo ""
echo -e "${YELLOW}Running health checks...${NC}"

test_endpoint "API Gateway Health" "http://localhost:8000/health" || FAILED=$((FAILED+1))
test_endpoint "API Gateway Agents" "http://localhost:8000/api/agents" || FAILED=$((FAILED+1))
test_endpoint "API Gateway Templates" "http://localhost:8000/api/templates" || FAILED=$((FAILED+1))
test_endpoint "Human Proxy Health" "http://localhost:8004/health" || FAILED=$((FAILED+1))

# Cleanup port-forwards
echo ""
echo -e "${YELLOW}Cleaning up port-forwards...${NC}"
kill $PF_API 2>/dev/null || true
kill $PF_HUMAN 2>/dev/null || true

echo ""
if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}✅ All tests passed!${NC}"
    exit 0
else
    echo -e "${RED}❌ $FAILED test(s) failed${NC}"
    exit 1
fi
