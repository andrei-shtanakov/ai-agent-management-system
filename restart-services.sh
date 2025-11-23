#!/bin/bash
# Script to rebuild and restart services

echo "Rebuilding RAG service..."
podman-compose build rag-service

echo "Starting all services..."
podman-compose up -d

echo "Waiting for services to start..."
sleep 10

echo "Checking service status..."
podman-compose ps

echo ""
echo "Checking health of key services..."
echo "=================================="
for service in postgres redis rabbitmq qdrant embedding-service rag-service orchestrator api-gateway human-proxy web-ui; do
    status=$(podman inspect agent-$service 2>/dev/null | grep -o '"Status": "[^"]*"' | head -1 | cut -d'"' -f4)
    health=$(podman inspect agent-$service 2>/dev/null | grep -o '"Health": {[^}]*}' | grep -o '"Status": "[^"]*"' | cut -d'"' -f4)
    if [ -n "$health" ]; then
        echo "$service: $status ($health)"
    else
        echo "$service: $status"
    fi
done

echo ""
echo "To check logs for a specific service, run:"
echo "  podman logs agent-<service-name>"
echo ""
echo "To check all logs:"
echo "  podman-compose logs"
