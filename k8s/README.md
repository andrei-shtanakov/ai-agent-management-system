# Kubernetes Manifests for AI Agent Management System

## Структура

```
k8s/
├── namespace.yaml           # Namespace для изоляции
├── configmaps/             # Конфигурации сервисов
├── statefulsets/           # Базы данных (Postgres, Redis, RabbitMQ, Qdrant)
├── deployments/            # Сервисы и агенты
├── services/               # Service definitions
├── hpa/                    # HorizontalPodAutoscalers
├── keda/                   # KEDA ScaledObjects (опционально)
└── ingress.yaml            # Ingress для внешнего доступа
```

## Быстрый запуск

```bash
# 1. Создать secrets
kubectl create secret generic llm-api-keys \
  --from-literal=anthropic-key='sk-ant-xxx' \
  --from-literal=openai-key='sk-xxx' \
  -n agent-system

kubectl create secret generic db-passwords \
  --from-literal=postgres-password='postgres123' \
  --from-literal=rabbitmq-password='rabbit123' \
  -n agent-system

# 2. Применить все манифесты
kubectl apply -f namespace.yaml
kubectl apply -f configmaps/
kubectl apply -f statefulsets/
kubectl wait --for=condition=ready pod -l component=database -n agent-system --timeout=300s
kubectl apply -f deployments/
kubectl apply -f services/
kubectl apply -f hpa/

# 3. Проверка
kubectl get all -n agent-system

# 4. Доступ
minikube service web-ui -n agent-system
```

## Порядок применения

1. **namespace.yaml** - создать namespace
2. **Secrets** - создать вручную с вашими ключами
3. **configmaps/** - конфигурации
4. **statefulsets/** - базы данных
5. **deployments/** - сервисы
6. **services/** - сетевые сервисы
7. **hpa/** - автоскейлинг

## Важные заметки

- **StatefulSets** используются для баз данных (сохранение состояния)
- **Deployments** для stateless сервисов и агентов
- **Services** типа NodePort для доступа из Minikube
- **HPA** требует metrics-server (включить: `minikube addons enable metrics-server`)

## Модификация под production

Для production замените:
- NodePort → LoadBalancer или Ingress
- Локальные PV → Cloud PV (AWS EBS, GCP Persistent Disk)
- Простые Secrets → External Secrets Operator + Vault
- Добавьте NetworkPolicies
- Настройте RBAC
- Добавьте PodSecurityPolicies
