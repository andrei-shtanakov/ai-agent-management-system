#!/bin/bash

# Test Minikube Deployment Script
# Runs smoke tests on deployed services

set -e

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}🧪 Testing Minikube Deployment${NC}"
echo ""

NAMESPACE="ai-agents"

# Check if namespace exists
if ! kubectl get namespace $NAMESPACE &> /dev/null; then
    echo -e "${RED}❌ Namespace $NAMESPACE not found!${NC}"
    echo "Run deploy-minikube.sh first"
    exit 1
fi

# Test function
test_endpoint() {
    local name=$1
    local url=$2
    local expected_status=${3:-200}
    
    echo -e "${YELLOW}Testing ${name}...${NC}"
    
    status=$(curl -s -o /dev/null -w "%{http_code}" $url || echo "000")
    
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
echo -e "${YELLOW}Running health checks...${NC}"

# Get service URLs
API_GATEWAY_URL=$(minikube service api-gateway -n $NAMESPACE --url 2>/dev/null || echo "")
HUMAN_PROXY_URL=$(minikube service human-proxy -n $NAMESPACE --url 2>/dev/null || echo "")

if [ -z "$API_GATEWAY_URL" ]; then
    echo -e "${YELLOW}⚠️  Cannot get API Gateway URL, using port-forward...${NC}"
    kubectl port-forward svc/api-gateway 8000:8000 -n $NAMESPACE &
    PF_PID=$!
    sleep 3
    API_GATEWAY_URL="http://localhost:8000"
fi

# Run tests
FAILED=0

test_endpoint "API Gateway Health" "${API_GATEWAY_URL}/health" || FAILED=$((FAILED+1))
test_endpoint "API Gateway Agents" "${API_GATEWAY_URL}/api/agents" || FAILED=$((FAILED+1))
test_endpoint "API Gateway Templates" "${API_GATEWAY_URL}/api/templates" || FAILED=$((FAILED+1))

# Cleanup port-forward if used
if [ ! -z "$PF_PID" ]; then
    kill $PF_PID 2>/dev/null || true
fi

echo ""
if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}✅ All tests passed!${NC}"
    exit 0
else
    echo -e "${RED}❌ $FAILED test(s) failed${NC}"
    exit 1
fi
