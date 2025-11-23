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

# Orchestrator (если будет)
# docker build -t orchestrator:latest -f src/orchestrator/Dockerfile .

# API Gateway
if [ -f "src/api_gateway/Dockerfile" ]; then
    echo "Building api-gateway..."
    docker build -t api-gateway:latest -f src/api_gateway/Dockerfile .
fi

# Human Proxy
if [ -f "src/human_proxy/Dockerfile" ]; then
    echo "Building human-proxy..."
    docker build -t human-proxy:latest -f src/human_proxy/Dockerfile .
fi

# Web UI
if [ -f "src/web_ui/Dockerfile" ]; then
    echo "Building web-ui..."
    docker build -t web-ui:latest -f src/web_ui/Dockerfile .
fi

# Создание namespace
echo -e "${YELLOW}Создание namespace...${NC}"
kubectl apply -f k8s/namespace.yaml

# Проверка секретов
echo -e "${YELLOW}Проверка секретов...${NC}"

if ! kubectl get secret llm-api-keys -n agent-system &> /dev/null; then
    echo -e "${RED}❌ Secret llm-api-keys не найден!${NC}"
    echo "Создайте секрет с вашими API ключами:"
    echo ""
    echo "kubectl create secret generic llm-api-keys \\"
    echo "  --from-literal=anthropic-key='your-key-here' \\"
    echo "  --from-literal=openai-key='your-key-here' \\"
    echo "  -n agent-system"
    echo ""
    read -p "Хотите создать сейчас? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        read -p "Anthropic API Key: " anthropic_key
        read -p "OpenAI API Key (optional): " openai_key
        
        kubectl create secret generic llm-api-keys \
          --from-literal=anthropic-key="$anthropic_key" \
          --from-literal=openai-key="$openai_key" \
          -n agent-system
    else
        echo -e "${RED}Прервано. Создайте секрет и запустите скрипт снова.${NC}"
        exit 1
    fi
fi

if ! kubectl get secret db-passwords -n agent-system &> /dev/null; then
    echo -e "${YELLOW}Создание secret db-passwords...${NC}"
    kubectl create secret generic db-passwords \
      --from-literal=postgres-password='postgres123' \
      --from-literal=rabbitmq-password='rabbit123' \
      -n agent-system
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
