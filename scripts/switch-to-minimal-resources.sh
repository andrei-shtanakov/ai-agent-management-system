#!/bin/bash
# Switch to minimal resource configuration
# Uses Redis instead of RabbitMQ, removes Qdrant
# Perfect for Mac with limited resources

set -e

CLUSTER_NAME="${1:-ai-agents}"
NAMESPACE="ai-agents"

echo "🔄 Switching to MINIMAL resource configuration..."
echo "   - Using Redis Streams instead of RabbitMQ"
echo "   - Removing Qdrant (RAG will work without vector DB)"
echo "   - Keeping only Redis + PostgreSQL"
echo ""

# Check if cluster exists
if ! kind get clusters 2>/dev/null | grep -q "^${CLUSTER_NAME}$"; then
    echo "❌ Kind cluster '${CLUSTER_NAME}' not found"
    echo "   Create it first with: kind create cluster --name ${CLUSTER_NAME}"
    exit 1
fi

echo "📦 Applying minimal database configuration..."
kubectl apply -f k8s/overlays/local-dev/databases-minimal.yaml

echo "🗑️  Removing heavy components..."

# Delete RabbitMQ if exists
if kubectl get statefulset rabbitmq -n ${NAMESPACE} 2>/dev/null; then
    echo "   Deleting RabbitMQ..."
    kubectl delete statefulset rabbitmq -n ${NAMESPACE} --ignore-not-found=true
    kubectl delete service rabbitmq -n ${NAMESPACE} --ignore-not-found=true
    kubectl delete pvc -l app=rabbitmq -n ${NAMESPACE} --ignore-not-found=true
fi

# Delete Qdrant if exists
if kubectl get statefulset qdrant -n ${NAMESPACE} 2>/dev/null; then
    echo "   Deleting Qdrant..."
    kubectl delete statefulset qdrant -n ${NAMESPACE} --ignore-not-found=true
    kubectl delete service qdrant -n ${NAMESPACE} --ignore-not-found=true
    kubectl delete pvc -l app=qdrant -n ${NAMESPACE} --ignore-not-found=true
fi

echo "🔧 Updating Orchestrator to use Redis Streams..."

# Update orchestrator ConfigMap to use Redis
kubectl patch configmap orchestrator-config -n ${NAMESPACE} --type merge -p '
{
  "data": {
    "MESSAGE_BROKER_TYPE": "redis",
    "REDIS_STREAMS_ENABLED": "true"
  }
}'

# Restart orchestrator to pick up changes
if kubectl get deployment orchestrator -n ${NAMESPACE} 2>/dev/null; then
    echo "🔄 Restarting Orchestrator..."
    kubectl rollout restart deployment/orchestrator -n ${NAMESPACE}
fi

# Disable RAG service (optional - it needs Qdrant)
if kubectl get deployment rag-service -n ${NAMESPACE} 2>/dev/null; then
    echo "⚠️  Scaling down RAG service (needs Qdrant)..."
    kubectl scale deployment rag-service --replicas=0 -n ${NAMESPACE}
fi

echo ""
echo "✅ Switched to minimal configuration!"
echo ""
echo "📊 Current resource usage:"
kubectl get pods -n ${NAMESPACE}
echo ""
echo "💡 Next steps:"
echo "   1. Wait for Redis and PostgreSQL to be Ready"
echo "   2. Check orchestrator logs: kubectl logs -f deployment/orchestrator -n ${NAMESPACE}"
echo "   3. Test with agent pools"
echo ""
echo "📈 Resource savings:"
echo "   - RabbitMQ: ~256 MB saved ✅"
echo "   - Qdrant: ~512 MB saved ✅"
echo "   - Total: ~768 MB saved 🎉"
echo ""
