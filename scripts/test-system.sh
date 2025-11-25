#!/bin/bash

# Comprehensive system test for AI Agent Management System
# Tests all components and demonstrates parallel agent collaboration

set -e

NAMESPACE="ai-agents"
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo "=================================================================="
echo "  AI Agent Management System - Comprehensive Test Suite"
echo "=================================================================="
echo ""

# Function to print section header
print_section() {
    echo ""
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${BLUE}  $1${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo ""
}

# Function to print test result
print_result() {
    if [ $1 -eq 0 ]; then
        echo -e "${GREEN}✅ $2${NC}"
    else
        echo -e "${RED}❌ $2${NC}"
    fi
}

# Test 1: Check all pods are running
print_section "TEST 1: Pod Health Check"
echo "Checking all pods in namespace: $NAMESPACE"
echo ""
kubectl get pods -n $NAMESPACE
echo ""

PODS_NOT_READY=$(kubectl get pods -n $NAMESPACE --no-headers | grep -v "Running\|Completed" | wc -l)
print_result $PODS_NOT_READY "All pods are running"

# Test 2: Check services
print_section "TEST 2: Service Availability"
echo "Checking all services:"
echo ""
kubectl get svc -n $NAMESPACE
echo ""

SERVICES_COUNT=$(kubectl get svc -n $NAMESPACE --no-headers | wc -l)
if [ $SERVICES_COUNT -gt 0 ]; then
    print_result 0 "Services are available ($SERVICES_COUNT services)"
else
    print_result 1 "No services found"
fi

# Test 3: Check HPA
print_section "TEST 3: Autoscaling (HPA) Status"
echo "Checking HorizontalPodAutoscalers:"
echo ""
kubectl get hpa -n $NAMESPACE
echo ""

HPA_COUNT=$(kubectl get hpa -n $NAMESPACE --no-headers | wc -l)
if [ $HPA_COUNT -eq 4 ]; then
    print_result 0 "All 4 HPA are configured"
else
    print_result 1 "Expected 4 HPA, found $HPA_COUNT"
fi

# Test 4: Check databases
print_section "TEST 4: Database Health"

# Check Postgres
echo "Checking PostgreSQL:"
POSTGRES_READY=$(kubectl get pod postgres-0 -n $NAMESPACE -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}')
if [ "$POSTGRES_READY" == "True" ]; then
    print_result 0 "PostgreSQL is ready"
else
    print_result 1 "PostgreSQL is not ready"
fi

# Check Redis
echo "Checking Redis:"
REDIS_READY=$(kubectl get pod redis-0 -n $NAMESPACE -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}')
if [ "$REDIS_READY" == "True" ]; then
    print_result 0 "Redis is ready"
else
    print_result 1 "Redis is not ready"
fi

# Check Qdrant
echo "Checking Qdrant:"
QDRANT_READY=$(kubectl get pod qdrant-0 -n $NAMESPACE -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}')
if [ "$QDRANT_READY" == "True" ]; then
    print_result 0 "Qdrant is ready"
else
    print_result 1 "Qdrant is not ready"
fi

# Test 5: Check metrics server
print_section "TEST 5: Metrics Server"
echo "Checking metrics collection:"
echo ""

if kubectl top nodes > /dev/null 2>&1; then
    print_result 0 "Metrics server is working"
    echo ""
    echo "Node metrics:"
    kubectl top nodes
    echo ""
    echo "Top 10 pods by CPU:"
    kubectl top pods -n $NAMESPACE --sort-by=cpu | head -11
else
    print_result 1 "Metrics server is not working"
fi

# Test 6: Test orchestrator endpoint
print_section "TEST 6: Orchestrator API Health"
echo "Testing orchestrator health endpoint..."
echo ""

# Port forward to orchestrator
kubectl port-forward svc/orchestrator 8000:8000 -n $NAMESPACE > /dev/null 2>&1 &
PORT_FORWARD_PID=$!
sleep 3

HEALTH_RESPONSE=$(curl -s http://localhost:8000/health || echo "FAILED")
if echo "$HEALTH_RESPONSE" | grep -q "healthy"; then
    print_result 0 "Orchestrator health endpoint is working"
    echo "Response: $HEALTH_RESPONSE"
else
    print_result 1 "Orchestrator health endpoint failed"
fi

# Kill port-forward
kill $PORT_FORWARD_PID 2>/dev/null || true
sleep 2

# Test 7: Test agent pools connectivity
print_section "TEST 7: Agent Pools Connectivity"
echo "Testing connectivity to each agent pool..."
echo ""

test_agent_pool() {
    local AGENT_TYPE=$1
    local POD_NAME=$(kubectl get pods -n $NAMESPACE -l agent-type=$AGENT_TYPE -o jsonpath='{.items[0].metadata.name}')

    if [ -z "$POD_NAME" ]; then
        echo "  ❌ No pod found for $AGENT_TYPE agent pool"
        return 1
    fi

    local HEALTH_CHECK=$(kubectl exec -n $NAMESPACE $POD_NAME -- curl -s http://localhost:8000/health 2>/dev/null || echo "FAILED")

    if echo "$HEALTH_CHECK" | grep -q "healthy"; then
        echo -e "  ${GREEN}✅ $AGENT_TYPE agent pool is healthy${NC}"
        return 0
    else
        echo -e "  ${RED}❌ $AGENT_TYPE agent pool health check failed${NC}"
        return 1
    fi
}

test_agent_pool "research"
test_agent_pool "code"
test_agent_pool "rag"
test_agent_pool "evaluator"

# Test 8: Resource usage summary
print_section "TEST 8: Resource Usage Summary"
echo "Current resource utilization:"
echo ""

echo "CPU and Memory by component:"
kubectl top pods -n $NAMESPACE -l component=agent --no-headers | awk '{print "  Agent Pools:     CPU=" $2 " Memory=" $3}'
kubectl top pods -n $NAMESPACE -l app=orchestrator --no-headers | awk '{print "  Orchestrator:    CPU=" $2 " Memory=" $3}'
kubectl top pods -n $NAMESPACE -l app=postgres --no-headers | awk '{print "  PostgreSQL:      CPU=" $2 " Memory=" $3}'
kubectl top pods -n $NAMESPACE -l app=redis --no-headers | awk '{print "  Redis:           CPU=" $2 " Memory=" $3}'
kubectl top pods -n $NAMESPACE -l app=qdrant --no-headers | awk '{print "  Qdrant:          CPU=" $2 " Memory=" $3}'

# Summary
print_section "SUMMARY"

echo "System Status:"
echo ""
echo "  📦 Total Pods: $(kubectl get pods -n $NAMESPACE --no-headers | wc -l)"
echo "  🟢 Running: $(kubectl get pods -n $NAMESPACE --no-headers | grep Running | wc -l)"
echo "  🔴 Not Ready: $PODS_NOT_READY"
echo ""
echo "  🔧 Services: $SERVICES_COUNT"
echo "  📊 HPA Configured: $HPA_COUNT"
echo ""
echo "  💾 Databases:"
echo "     - PostgreSQL: $POSTGRES_READY"
echo "     - Redis: $REDIS_READY"
echo "     - Qdrant: $QDRANT_READY"
echo ""

if [ $PODS_NOT_READY -eq 0 ] && [ $SERVICES_COUNT -gt 0 ] && [ $HPA_COUNT -eq 4 ]; then
    echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${GREEN}  ✅ ALL TESTS PASSED - System is fully operational!${NC}"
    echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    exit 0
else
    echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${YELLOW}  ⚠️  Some tests failed - check details above${NC}"
    echo -e "${YELLOW}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    exit 1
fi
