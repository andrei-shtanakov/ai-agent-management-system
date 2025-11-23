# 🚀 Развертывание на Minikube

## Предварительные требования

### Установка Minikube

```bash
# macOS
brew install minikube

# Или скачать binary
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-darwin-arm64
sudo install minikube-darwin-arm64 /usr/local/bin/minikube
```

### Установка kubectl

```bash
# macOS
brew install kubectl

# Проверка
kubectl version --client
```

### Установка Helm (опционально, для KEDA)

```bash
brew install helm
```

## Быстрый старт на Minikube

### 1. Запуск Minikube

```bash
# Запустить Minikube с достаточными ресурсами
minikube start \
  --cpus=4 \
  --memory=8192 \
  --disk-size=40g \
  --driver=docker

# Проверка статуса
minikube status

# Включить необходимые addons
minikube addons enable ingress
minikube addons enable metrics-server
minikube addons enable storage-provisioner
```

### 2. Создать Secrets с API ключами

```bash
# Перейти в директорию проекта
cd /Users/Andrei_Shtanakov/ai-agent-management-system

# Создать namespace
kubectl apply -f k8s/namespace.yaml

# Создать секреты с вашими API ключами
kubectl create secret generic llm-api-keys \
  --from-literal=anthropic-key='your-anthropic-api-key-here' \
  --from-literal=openai-key='your-openai-api-key-here' \
  -n agent-system

# Создать секреты для баз данных
kubectl create secret generic db-passwords \
  --from-literal=postgres-password='your-postgres-password' \
  --from-literal=rabbitmq-password='your-rabbitmq-password' \
  -n agent-system
```

### 3. Применить конфигурацию

```bash
# Применить все манифесты в правильном порядке

# 1. ConfigMaps
kubectl apply -f k8s/configmaps/

# 2. StatefulSets (базы данных)
kubectl apply -f k8s/statefulsets/

# Подождать пока базы данных запустятся
kubectl wait --for=condition=ready pod -l component=database -n agent-system --timeout=300s

# 3. Deployments (сервисы)
kubectl apply -f k8s/deployments/

# 4. Services
kubectl apply -f k8s/services/

# 5. HPA (автоскейлинг)
kubectl apply -f k8s/hpa/

# 6. Ingress
kubectl apply -f k8s/ingress.yaml
```

### 4. Проверка развертывания

```bash
# Проверить все pod'ы
kubectl get pods -n agent-system

# Проверить сервисы
kubectl get svc -n agent-system

# Проверить ingress
kubectl get ingress -n agent-system

# Логи конкретного сервиса
kubectl logs -f deployment/orchestrator -n agent-system
```

### 5. Доступ к приложению

```bash
# Получить IP Minikube
minikube ip

# Или открыть service через Minikube
minikube service web-ui -n agent-system

# Для API Gateway
minikube service api-gateway -n agent-system

# Или через port-forward
kubectl port-forward svc/web-ui 3000:3000 -n agent-system
kubectl port-forward svc/api-gateway 8000:8000 -n agent-system
```

### 6. Доступ к UI

После развертывания откройте:

- **Web UI**: http://<minikube-ip>:30000 или http://localhost:3000 (если port-forward)
- **API Gateway**: http://<minikube-ip>:30001 или http://localhost:8000
- **API Docs**: http://<minikube-ip>:30001/docs

## Установка KEDA (опционально)

```bash
# Установить KEDA через Helm
helm repo add kedacore https://kedacore.github.io/charts
helm repo update

helm install keda kedacore/keda \
  --namespace keda \
  --create-namespace

# Проверка установки
kubectl get pods -n keda

# Применить KEDA ScaledObjects
kubectl apply -f k8s/keda/
```

## Управление агентами

### Масштабирование агентов вручную

```bash
# Увеличить количество research агентов
kubectl scale deployment research-agent-pool \
  --replicas=5 \
  -n agent-system

# Проверить количество
kubectl get deployment research-agent-pool -n agent-system
```

### Просмотр логов

```bash
# Логи orchestrator
kubectl logs -f deployment/orchestrator -n agent-system

# Логи конкретного research агента
kubectl logs -f deployment/research-agent-pool -n agent-system

# Логи всех агентов определенного типа
kubectl logs -l agent-type=research -n agent-system --tail=50
```

### Просмотр метрик

```bash
# Метрики pod'ов
kubectl top pods -n agent-system

# Метрики узлов
kubectl top nodes

# Описание HPA
kubectl describe hpa -n agent-system
```

## Мониторинг

### Prometheus

```bash
# Port-forward для доступа к Prometheus
kubectl port-forward svc/prometheus 9090:9090 -n agent-system

# Открыть в браузере
open http://localhost:9090
```

### Grafana

```bash
# Port-forward для Grafana
kubectl port-forward svc/grafana 3001:3000 -n agent-system

# Открыть в браузере (admin/admin)
open http://localhost:3001
```

### RabbitMQ Management

```bash
# Port-forward для RabbitMQ UI
kubectl port-forward svc/rabbitmq 15672:15672 -n agent-system

# Открыть в браузере (guest/guest)
open http://localhost:15672
```

## Отладка

### Проверка состояния pod'ов

```bash
# Все pod'ы
kubectl get pods -n agent-system -o wide

# Pod'ы с проблемами
kubectl get pods -n agent-system --field-selector=status.phase!=Running

# Детали конкретного pod'а
kubectl describe pod <pod-name> -n agent-system

# События
kubectl get events -n agent-system --sort-by='.lastTimestamp'
```

### Вход в контейнер

```bash
# Выполнить команду в pod'е
kubectl exec -it deployment/orchestrator -n agent-system -- /bin/bash

# Проверить переменные окружения
kubectl exec deployment/orchestrator -n agent-system -- env

# Проверить connectivity к PostgreSQL
kubectl exec deployment/orchestrator -n agent-system -- \
  nc -zv postgres 5432
```

### Проверка сети

```bash
# DNS resolution
kubectl run -it --rm debug \
  --image=busybox \
  --restart=Never \
  -n agent-system \
  -- nslookup postgres

# Connectivity между сервисами
kubectl run -it --rm debug \
  --image=curlimages/curl \
  --restart=Never \
  -n agent-system \
  -- curl http://api-gateway:8000/health
```

## Обновление конфигурации

### Обновление ConfigMap

```bash
# Отредактировать ConfigMap
kubectl edit configmap orchestrator-config -n agent-system

# Или применить из файла
kubectl apply -f k8s/configmaps/orchestrator-config.yaml

# Перезапустить deployment для применения изменений
kubectl rollout restart deployment/orchestrator -n agent-system
```

### Обновление Secrets

```bash
# Обновить API ключ
kubectl create secret generic llm-api-keys \
  --from-literal=anthropic-key='new-key' \
  --dry-run=client -o yaml | \
  kubectl apply -f -

# Перезапустить pods
kubectl rollout restart deployment/orchestrator -n agent-system
```

### Обновление образов

```bash
# Пересобрать образ локально в Minikube
eval $(minikube docker-env)
docker build -t orchestrator:latest -f src/orchestrator/Dockerfile .

# Обновить deployment
kubectl set image deployment/orchestrator \
  orchestrator=orchestrator:latest \
  -n agent-system

# Или с pull policy
kubectl patch deployment orchestrator \
  -n agent-system \
  -p '{"spec":{"template":{"spec":{"containers":[{"name":"orchestrator","imagePullPolicy":"Never"}]}}}}'
```

## Загрузка документов в RAG

```bash
# Создать PV с документами
kubectl apply -f k8s/volumes/documents-pv.yaml

# Копировать документы в pod
kubectl cp ./documents/my-doc.pdf \
  agent-system/rag-service-0:/documents/

# Или монтировать локальную директорию
minikube mount ./documents:/data/documents &
```

## Очистка

### Удалить все ресурсы

```bash
# Удалить весь namespace (все ресурсы внутри)
kubectl delete namespace agent-system

# Или удалить по файлам
kubectl delete -f k8s/
```

### Остановить Minikube

```bash
# Остановить
minikube stop

# Удалить кластер
minikube delete

# Удалить все профили
minikube delete --all
```

## Production deployment (не Minikube)

Для production используйте:

```bash
# Вместо Minikube
# GKE (Google)
gcloud container clusters create agent-cluster

# EKS (AWS)
eksctl create cluster --name agent-cluster

# AKS (Azure)
az aks create --name agent-cluster
```

## Полезные команды

```bash
# Dashboard Minikube
minikube dashboard

# Tunnel для LoadBalancer services
minikube tunnel

# SSH в Minikube node
minikube ssh

# Список addons
minikube addons list

# Очистка Docker images
minikube image rm <image-name>

# Список всех ресурсов
kubectl get all -n agent-system
```

## Troubleshooting

### Pod не запускается

```bash
# Проверить причину
kubectl describe pod <pod-name> -n agent-system

# Проверить логи init контейнера
kubectl logs <pod-name> -c init-container -n agent-system

# Проверить events
kubectl get events -n agent-system
```

### ImagePullBackOff

```bash
# Использовать локальные образы в Minikube
eval $(minikube docker-env)
docker build -t myimage:latest .

# В deployment изменить imagePullPolicy
imagePullPolicy: Never
```

### Недостаточно ресурсов

```bash
# Увеличить ресурсы Minikube
minikube delete
minikube start --cpus=6 --memory=12288

# Или уменьшить requests в deployments
kubectl edit deployment <name> -n agent-system
```

### База данных не готова

```bash
# Проверить StatefulSet
kubectl get statefulset -n agent-system

# Проверить PVC
kubectl get pvc -n agent-system

# Логи PostgreSQL
kubectl logs statefulset/postgres -n agent-system
```

## Мониторинг ресурсов

```bash
# Использование ресурсов
kubectl top pods -n agent-system
kubectl top nodes

# Детали по pod'у
kubectl describe pod <pod-name> -n agent-system | grep -A 5 Resources

# HPA статус
kubectl get hpa -n agent-system -w
```

## Резервное копирование

```bash
# Backup PostgreSQL
kubectl exec statefulset/postgres -n agent-system -- \
  pg_dump -U agent_user agent_system > backup.sql

# Restore
kubectl exec -i statefulset/postgres -n agent-system -- \
  psql -U agent_user agent_system < backup.sql

# Backup всей конфигурации
kubectl get all -n agent-system -o yaml > backup-config.yaml
```

---

**Готово! Система запущена на Minikube! 🎉**
