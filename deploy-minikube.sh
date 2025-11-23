#!/bin/bash

# AI Agent Management System - Minikube Deployment Script
# Автоматизированное развертывание на Minikube

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 AI Agent Management System - Minikube Deployment${NC}"
echo ""

# Проверка Minikube
echo -e "${YELLOW}Проверка Minikube...${NC}"
if ! command -v minikube &> /dev/null; then
    echo -e "${RED}❌ Minikube не установлен!${NC}"
    echo "Установите Minikube: brew install minikube"
    exit 1
fi

if ! minikube status &> /dev/null; then
    echo -e "${YELLOW}Запуск Minikube...${NC}"
    minikube start --cpus=4 --memory=8192 --disk-size=40g --driver=docker
fi

# Включение необходимых addons
echo -e "${YELLOW}Включение Minikube addons...${NC}"
minikube addons enable metrics-server
minikube addons enable ingress
minikube addons enable storage-provisioner

# Использование Docker daemon Minikube
echo -e "${YELLOW}Настройка Docker для Minikube...${NC}"
eval $(minikube docker-env)

# Сборка образов
echo -e "${YELLOW}Сборка Docker образов...${NC}"

# Agent Runtime
if [ -f "agent_runtime/Dockerfile" ]; then
    echo "Building agent-runtime..."
    docker build -t agent-runtime:latest -f agent_runtime/Dockerfile .
else
    echo -e "${YELLOW}⚠️  agent_runtime/Dockerfile не найден, пропускаем...${NC}"
fi

# Orchestrator
if [ -f "src/orchestrator/Dockerfile" ]; then
    echo "Building orchestrator..."
    docker build -t ai-agent-management-system_orchestrator:latest -f src/orchestrator/Dockerfile .
else
    echo -e "${YELLOW}⚠️  Orchestrator Dockerfile не найден, пропускаем...${NC}"
fi

# API Gateway
if [ -f "src/api_gateway/Dockerfile" ]; then
    echo "Building api-gateway..."
    docker build -t ai-agent-management-system_api-gateway:latest -f src/api_gateway/Dockerfile .
fi

# Human Proxy
if [ -f "src/human_proxy/Dockerfile" ]; then
    echo "Building human-proxy..."
    docker build -t ai-agent-management-system_human-proxy:latest -f src/human_proxy/Dockerfile .
fi

# RAG Service
if [ -f "src/rag_service/Dockerfile" ]; then
    echo "Building rag-service..."
    docker build -t ai-agent-management-system_rag-service:latest -f src/rag_service/Dockerfile .
fi

# Embedding Service
if [ -f "src/rag_service/Dockerfile.embedding" ]; then
    echo "Building embedding-service..."
    docker build -t ai-agent-management-system_embedding-service:latest -f src/rag_service/Dockerfile.embedding .
fi

# Web UI
if [ -f "src/web_ui/Dockerfile" ]; then
    echo "Building web-ui..."
    docker build -t ai-agent-management-system_web-ui:latest -f src/web_ui/Dockerfile .
fi

echo -e "${GREEN}✅ Все образы собраны${NC}"

# Создание namespace
echo -e "${YELLOW}Создание namespace...${NC}"
kubectl apply -f k8s/namespace.yaml

# Проверка секретов
echo -e "${YELLOW}Проверка секретов...${NC}"

# Check for orchestrator-secrets in ai-agents namespace
if ! kubectl get secret orchestrator-secrets -n ai-agents &> /dev/null; then
    echo -e "${YELLOW}Создание secret orchestrator-secrets...${NC}"
    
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
        echo -e "${RED}❌ .env файл не найден!${NC}"
        echo "Создайте .env файл с необходимыми переменными или введите их вручную:"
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
echo -e "${YELLOW}Создание ConfigMap для agent templates...${NC}"
if [ -f "agents/templates.yaml" ]; then
    kubectl create configmap agent-templates \
      --from-file=templates.yaml=agents/templates.yaml \
      -n ai-agents \
      --dry-run=client -o yaml | kubectl apply -f -
fi

# Применение ConfigMaps
echo -e "${YELLOW}Применение ConfigMaps...${NC}"
if [ -d "k8s/configmaps" ]; then
    kubectl apply -f k8s/configmaps/
fi

# Применение StatefulSets (базы данных)
echo -e "${YELLOW}Развертывание баз данных...${NC}"
kubectl apply -f k8s/statefulsets/

# Ожидание готовности баз данных
echo -e "${YELLOW}Ожидание готовности баз данных (может занять 2-3 минуты)...${NC}"
kubectl wait --for=condition=ready pod -l component=database -n agent-system --timeout=300s || true

# Применение Deployments
echo -e "${YELLOW}Развертывание сервисов и агентов...${NC}"
kubectl apply -f k8s/deployments/

# Применение Services
echo -e "${YELLOW}Создание Services...${NC}"
kubectl apply -f k8s/services/

# Применение HPA
echo -e "${YELLOW}Настройка автомасштабирования...${NC}"
if [ -d "k8s/hpa" ]; then
    kubectl apply -f k8s/hpa/
fi

# Применение Ingress
echo -e "${YELLOW}Настройка Ingress...${NC}"
if [ -f "k8s/ingress.yaml" ]; then
    kubectl apply -f k8s/ingress.yaml
fi

# Статус
echo ""
echo -e "${GREEN}✅ Развертывание завершено!${NC}"
echo ""
echo -e "${YELLOW}Статус pod'ов:${NC}"
kubectl get pods -n agent-system

echo ""
echo -e "${YELLOW}Статус сервисов:${NC}"
kubectl get svc -n agent-system

echo ""
echo -e "${GREEN}📱 Доступ к приложению:${NC}"
echo ""
echo "Web UI:"
echo "  minikube service web-ui -n agent-system"
echo "  или: kubectl port-forward svc/web-ui 3000:3000 -n agent-system"
echo ""
echo "API Gateway:"
echo "  minikube service api-gateway -n agent-system"
echo "  или: kubectl port-forward svc/api-gateway 8000:8000 -n agent-system"
echo ""
echo -e "${GREEN}📊 Мониторинг:${NC}"
echo "  kubectl get pods -n agent-system -w"
echo "  kubectl logs -f deployment/orchestrator -n agent-system"
echo ""
echo -e "${GREEN}🎉 Готово! Система запущена!${NC}"
