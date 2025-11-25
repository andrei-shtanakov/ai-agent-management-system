# 💾 Оптимизация ресурсов для локальной разработки

Это руководство содержит несколько стратегий для уменьшения потребления ресурсов в Kind кластере на Mac.

---

## 📊 Текущее потребление ресурсов

| Компонент | Request | Limit | Статус | Проблема |
|-----------|---------|-------|--------|----------|
| Redis | 128 Mi | 256 Mi | ✅ Ready | - |
| PostgreSQL | 256 Mi | 512 Mi | ✅ Ready | - |
| **RabbitMQ** | **128 Mi** | **256 Mi** | ❌ CrashLoop | **Нестабильный** |
| **Qdrant** | **256 Mi** | **512 Mi** | ⚠️ Restarts | **Много рестартов** |
| Orchestrator | 512 Mi | 1 Gi | ❌ CrashLoop | Ждет RabbitMQ |
| RAG Service | 512 Mi | 1 Gi | ✅ Ready | Ждет Qdrant |
| Agent Pools | 256 Mi | 512 Mi | 🟡 Running | Не Ready |

**Проблемные компоненты:** RabbitMQ (256 MB) + Qdrant (512 MB) = **768 MB можно освободить!**

---

## 🎯 Стратегии оптимизации

### Стратегия 1: Минимальная конфигурация (⭐ РЕКОМЕНДУЕТСЯ)

**Экономия:** ~768 MB RAM
**Сложность:** ⭐ Легко (5 минут)
**Готово к использованию:** ✅ Да

**Что делаем:**
- ✅ Заменяем RabbitMQ на Redis Streams
- ✅ Убираем Qdrant (RAG опционален)
- ✅ Оставляем только Redis + PostgreSQL

**Быстрый старт:**

```bash
# 1. Переключиться на минимальную конфигурацию
chmod +x scripts/switch-to-minimal-resources.sh
./scripts/switch-to-minimal-resources.sh

# 2. Дождаться стабилизации
kubectl get pods -n ai-agents -w

# 3. Проверить статус
kubectl get pods -n ai-agents
```

**После переключения:**
```
✅ Redis: Running and Ready (128 MB)
✅ PostgreSQL: Running and Ready (256 MB)
❌ RabbitMQ: Removed (saved 256 MB)
❌ Qdrant: Removed (saved 512 MB)
✅ Orchestrator: Uses Redis Streams
✅ Agent Pools: Work normally
⚠️ RAG Service: Scaled to 0 (can work without vectors)
```

---

### Стратегия 2: Только Redis (УЛЬТРА-МИНИМАЛЬНАЯ)

**Экономия:** ~1024 MB RAM
**Сложность:** ⭐⭐ Средняя
**Готово к использованию:** ⚠️ Требует изменений в коде

**Что делаем:**
- Используем только Redis для всего:
  - State management (уже есть)
  - Message queuing (Redis Streams)
  - Metadata storage (Redis JSON)
  - Cache (Redis)
- Убираем PostgreSQL, RabbitMQ, Qdrant

**Команды:**

```bash
# 1. Применить минимальную конфигурацию
kubectl apply -f k8s/overlays/local-dev/databases-minimal.yaml

# 2. Удалить PostgreSQL
kubectl delete statefulset postgres -n ai-agents
kubectl delete pvc postgres-storage-postgres-0 -n ai-agents

# 3. Обновить переменные окружения
kubectl set env deployment/orchestrator \
  STORAGE_BACKEND=redis \
  -n ai-agents

# 4. Перезапустить сервисы
kubectl rollout restart deployment -n ai-agents
```

**Ограничения:**
- Нет persistence для metadata (только в Redis)
- Нужно обновить StateManager для использования Redis JSON

---

### Стратегия 3: In-Memory режим (ДЛЯ ТЕСТОВ)

**Экономия:** ~1280 MB RAM
**Сложность:** ⭐⭐⭐ Сложная
**Готово к использованию:** ❌ Требует значительных изменений

**Что делаем:**
- Убираем ВСЕ внешние зависимости
- Используем in-memory state
- Прямые HTTP вызовы между сервисами
- Никаких баз данных

**Когда использовать:**
- Только для unit тестов
- Быстрая проверка логики
- CI/CD пайплайны

```bash
# Запустить сервисы в in-memory режиме
export IN_MEMORY_MODE=true
export NO_EXTERNAL_DEPS=true

# Запустить только нужные компоненты
kubectl scale deployment --all --replicas=0 -n ai-agents
kubectl scale deployment orchestrator --replicas=1 -n ai-agents
kubectl scale deployment research-agent-pool --replicas=1 -n ai-agents
```

---

## 📦 Альтернативные легкие компоненты

### Замена RabbitMQ

| Вариант | Memory | Сложность | Надежность |
|---------|--------|-----------|------------|
| **Redis Streams** ⭐ | ~50 MB | Легко | Хорошая |
| NATS | ~30 MB | Средне | Отличная |
| In-memory queue | 0 MB | Сложно | Только для тестов |

**Рекомендация:** Redis Streams (уже реализовано)

### Замена Qdrant

| Вариант | Memory | Сложность | Качество |
|---------|--------|-----------|----------|
| **Отключить RAG** ⭐ | 0 MB | Легко | N/A |
| ChromaDB | ~100 MB | Средне | Хорошее |
| FAISS (in-memory) | ~50 MB | Сложно | Отличное |
| PostgreSQL pgvector | +50 MB | Средне | Хорошее |

**Рекомендация:** Отключить для локальной разработки

### Замена PostgreSQL

| Вариант | Memory | Сложность | Persistence |
|---------|--------|-----------|-------------|
| **Redis JSON** ⭐ | 0 MB | Легко | В памяти |
| SQLite | ~20 MB | Легко | На диске |
| DuckDB | ~30 MB | Средне | На диске |

**Рекомендация:** Redis JSON (для local dev)

---

## 🚀 Быстрый старт: Минимальная конфигурация

### Шаг 1: Применить минимальную конфигурацию

```bash
# Убедитесь что кластер запущен
kind get clusters

# Переключиться на минимальную конфигурацию
./scripts/switch-to-minimal-resources.sh ai-agents

# Результат:
# ✅ RabbitMQ удален (saved 256 MB)
# ✅ Qdrant удален (saved 512 MB)
# ✅ Orchestrator использует Redis Streams
# ✅ RAG service отключен (optional)
```

### Шаг 2: Обновить код для использования Redis Streams

**Замените импорт в `src/orchestrator/service.py`:**

```python
# Было:
from common.message_broker import MessageBroker

# Стало:
from common.redis_message_broker import RedisMessageBroker as MessageBroker
```

**Или используйте переменную окружения:**

```python
# src/common/__init__.py
import os

if os.getenv("MESSAGE_BROKER_TYPE") == "redis":
    from .redis_message_broker import RedisMessageBroker as MessageBroker
else:
    from .message_broker import MessageBroker
```

### Шаг 3: Пересобрать и перезапустить

```bash
# Пересобрать orchestrator
podman build -t localhost/ai-agent-management-system_orchestrator:latest \
  -f src/orchestrator/Dockerfile .

# Загрузить в Kind
temp_dir=$(mktemp -d)
podman save -o "${temp_dir}/orchestrator.tar" \
  localhost/ai-agent-management-system_orchestrator:latest
kind load image-archive "${temp_dir}/orchestrator.tar" --name ai-agents
rm -rf "${temp_dir}"

# Перезапустить
kubectl rollout restart deployment/orchestrator -n ai-agents

# Проверить
kubectl logs -f deployment/orchestrator -n ai-agents
```

### Шаг 4: Проверить работу

```bash
# Дождаться Ready состояния
kubectl get pods -n ai-agents -w

# Должны быть Ready:
# ✅ redis-0: 1/1 Running
# ✅ postgres-0: 1/1 Running
# ✅ orchestrator-xxx: 1/1 Running
# ✅ research-agent-pool-xxx: 1/1 Running (и другие агенты)

# Проверить логи
kubectl logs -f deployment/orchestrator -n ai-agents

# Должно быть:
# "Connected to Redis"
# "Redis Streams enabled"
# "Agent Runtime started"
```

---

## 📊 Сравнение конфигураций

| Конфигурация | Components | Memory | Stability | Use Case |
|--------------|------------|--------|-----------|----------|
| **Full** | All (RabbitMQ + Qdrant + Redis + PG) | ~2.5 GB | ⚠️ Unstable on Mac | Production-like |
| **Lightweight** | Same но с уменьшенными ресурсами | ~1.5 GB | ⚠️ Many restarts | Testing K8s features |
| **Minimal** ⭐ | Redis + PostgreSQL только | ~0.7 GB | ✅ Stable | **Local development** |
| **Redis-only** | Только Redis | ~0.4 GB | ✅ Very stable | Quick testing |
| **In-memory** | Никаких БД | ~0.2 GB | ✅ Perfect | Unit tests |

---

## 🔧 Troubleshooting

### Orchestrator не подключается к Redis

**Проблема:**
```
ERROR: Failed to connect to Redis: Connection refused
```

**Решение:**
```bash
# 1. Проверить что Redis работает
kubectl get pods -n ai-agents | grep redis

# 2. Проверить настройки
kubectl get configmap orchestrator-config -n ai-agents -o yaml

# 3. Проверить переменные окружения
kubectl describe deployment orchestrator -n ai-agents | grep REDIS
```

### Agent pools не запускаются

**Проблема:**
```
ModuleNotFoundError: No module named 'src.common.redis_message_broker'
```

**Решение:**
```bash
# 1. Убедитесь что файл скопирован в Dockerfile
grep redis_message_broker agent_runtime/Dockerfile

# 2. Пересобрать agent-runtime
podman build --no-cache -t localhost/agent-runtime:latest \
  -f agent_runtime/Dockerfile .

# 3. Загрузить и перезапустить
temp_dir=$(mktemp -d)
podman save -o "${temp_dir}/agent-runtime.tar" localhost/agent-runtime:latest
kind load image-archive "${temp_dir}/agent-runtime.tar" --name ai-agents
rm -rf "${temp_dir}"

kubectl rollout restart deployment -l app-type=agent-pool -n ai-agents
```

### RAG service нужен, но Qdrant убран

**Решение 1: Использовать in-memory векторный поиск**
```python
# В RAG service можно использовать numpy/sklearn
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

# Хранить embeddings в памяти
embeddings_store = {}
```

**Решение 2: Использовать PostgreSQL pgvector**
```bash
# Установить pgvector extension
kubectl exec -it postgres-0 -n ai-agents -- \
  psql -U agent_user -d agent_management -c "CREATE EXTENSION vector;"

# Обновить RAG service для использования PostgreSQL
```

**Решение 3: Вернуть Qdrant с минимальными ресурсами**
```bash
# Применить lightweight Qdrant (100MB вместо 512MB)
kubectl apply -f - <<EOF
apiVersion: apps/v1
kind: Deployment
metadata:
  name: qdrant-minimal
  namespace: ai-agents
spec:
  replicas: 1
  selector:
    matchLabels:
      app: qdrant
  template:
    metadata:
      labels:
        app: qdrant
    spec:
      containers:
      - name: qdrant
        image: qdrant/qdrant:latest
        resources:
          requests:
            cpu: 50m
            memory: 100Mi
          limits:
            cpu: 200m
            memory: 200Mi
        env:
        - name: QDRANT__STORAGE__OPTIMIZERS__MEMMAP_THRESHOLD
          value: "10000"  # Force disk-based storage
EOF
```

---

## 💡 Рекомендации

### Для локальной разработки на Mac

**✅ Используйте минимальную конфигурацию:**
```bash
./scripts/switch-to-minimal-resources.sh
```

**Преимущества:**
- Стабильная работа (Redis + PostgreSQL)
- Низкое потребление RAM (~700 MB)
- Достаточно для разработки агентов
- Быстрый старт/остановка

### Для тестирования Kubernetes features

**✅ Используйте lightweight конфигурацию:**
```bash
kubectl apply -f k8s/overlays/local-dev/databases-lightweight.yaml
```

**Если нужны все компоненты:**
- Увеличьте ресурсы Docker Desktop / Podman
- Используйте Kind с 2 worker nodes
- Мониторьте потребление ресурсов

### Для production-like тестирования

**✅ Используйте облачный кластер:**
- Minikube на Linux сервере
- GKE / EKS / AKS с небольшими узлами
- k3s на Raspberry Pi кластере

---

## 📈 Метрики и мониторинг

### Проверка потребления ресурсов

```bash
# Реальное потребление pod'ов
kubectl top pods -n ai-agents

# Если не работает, установить metrics-server
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml

# Для Kind нужна дополнительная настройка
kubectl patch deployment metrics-server -n kube-system --type='json' \
  -p='[{"op": "add", "path": "/spec/template/spec/containers/0/args/-", "value": "--kubelet-insecure-tls"}]'
```

### Мониторинг в реальном времени

```bash
# Watch pod status
watch -n 2 'kubectl get pods -n ai-agents'

# Watch resource usage
watch -n 5 'kubectl top pods -n ai-agents'

# Prometheus метрики (если установлен)
kubectl port-forward svc/prometheus 9090:9090 -n monitoring
open http://localhost:9090
```

---

## ✅ Чеклист перехода на минимальную конфигурацию

- [ ] Применена минимальная конфигурация БД
- [ ] RabbitMQ удален
- [ ] Qdrant удален
- [ ] Redis работает стабильно (1/1 Ready)
- [ ] PostgreSQL работает стабильно (1/1 Ready)
- [ ] Orchestrator обновлен для использования Redis Streams
- [ ] Agent pools успешно запускаются
- [ ] Проверена работа через тестовую задачу

---

**🎉 Готово! Теперь ваш кластер использует минимум ресурсов и работает стабильно на Mac.**
