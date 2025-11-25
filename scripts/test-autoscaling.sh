#!/bin/bash

# Test autoscaling by generating load on agent pools
# This will trigger HPA to scale up the agent deployments

set -e

NAMESPACE="ai-agents"
ORCHESTRATOR_SVC="orchestrator"

echo "=================================================================="
echo "  AI Agent Management System - Autoscaling Test"
echo "=================================================================="
echo ""

# Check HPA before test
echo "📊 Initial HPA status:"
kubectl get hpa -n $NAMESPACE
echo ""

# Check initial pod count
echo "📦 Initial agent pool pods:"
kubectl get pods -n $NAMESPACE -l component=agent
echo ""

echo "🚀 Starting load test..."
echo "   This will send multiple parallel workflow requests"
echo "   to trigger agent pool autoscaling."
echo ""

# Port forward to orchestrator
echo "Setting up port-forward to orchestrator..."
kubectl port-forward svc/$ORCHESTRATOR_SVC 8000:8000 -n $NAMESPACE &
PORT_FORWARD_PID=$!
sleep 3

# Function to send workflow request
send_workflow_request() {
    local id=$1
    curl -s -X POST \
        "http://localhost:8000/workflows/parallel-research?query=Test%20query%20${id}&num_research_agents=3&num_evaluator_agents=3" \
        > /dev/null 2>&1 || true
}

# Send 20 parallel requests to generate load
echo "📤 Sending 20 parallel workflow requests..."
for i in {1..20}; do
    send_workflow_request $i &
done

echo "⏳ Waiting 30 seconds for load to build up..."
sleep 30

# Check HPA after load
echo ""
echo "📊 HPA status after load:"
kubectl get hpa -n $NAMESPACE
echo ""

# Check pod count after scaling
echo "📦 Agent pool pods after autoscaling:"
kubectl get pods -n $NAMESPACE -l component=agent
echo ""

# Watch HPA for 60 seconds
echo "👀 Watching HPA for 60 seconds..."
timeout 60 kubectl get hpa -n $NAMESPACE --watch || true
echo ""

# Final status
echo "📊 Final HPA status:"
kubectl get hpa -n $NAMESPACE
echo ""

echo "📦 Final agent pool pods:"
kubectl get pods -n $NAMESPACE -l component=agent
echo ""

# Cleanup port-forward
kill $PORT_FORWARD_PID 2>/dev/null || true

echo "✅ Autoscaling test completed!"
echo ""
echo "💡 To scale down, agents will gradually reduce based on HPA"
echo "   scaleDown policy (50% every 60 seconds after stabilization)."
echo ""
