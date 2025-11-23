# 📝 Обновление проекта для Minikube/Kubernetes

## Дата: 22 ноября 2025

---

## 🔄 Изменения архитектуры

### Было (Docker Compose):
```
Все агенты работают внутри одного контейнера Orchestrator
- Проще для разработки
- Ограничения по масштабированию
- Single point of failure
```

### Стало (Kubernetes/Minikube):
```
Каждый тип агента = отдельный Deployment с pool'ом pod'ов
- Независимое масштабирование
- Fault tolerance
- Production-ready архитектура
- HPA автомасштабирование
```

---

## 📦 Новые компоненты

### 1. Agent Runtime Container

**Файл:** `agent_runtime/main.py` (нужно создать)

Это универсальный контейнер, который может работать как любой тип агента.

```python
# Контейнер запускается с переменной окружения:
# AGENT_TEMPLATE=research_agent
# 
# И автоматически:
# 1. Загружает шаблон из agents/templates.yaml
# 2. Инициализирует LLM клиент
# 3. Регистрируется в orchestrator
# 4. Принимает задачи через HTTP API
```

### 2. Kubernetes Манифесты

**Структура:**
```
k8s/
├── namespace.yaml              ✅ Создан
├── statefulsets/
│   ├── postgres.yaml          ✅ Создан  
│   └── databases.yaml         ✅ Создан (Redis, RabbitMQ, Qdrant)
├── deployments/
│   ├── agents.yaml            ✅ Создан (4 типа агентов)
│   ├── orchestrator.yaml      ⚠️  Нужно создать
│   ├── api-gateway.yaml       ⚠️  Нужно создать
│   └── human-proxy.yaml       ⚠️  Нужно создать
├── services/                  ⚠️  Нужно создать
├── hpa/
│   └── agents-hpa.yaml        ✅ Создан
└── ingress.yaml               ⚠️  Нужно создать
```

### 3. Deployment Script

**Файл:** `deploy-minikube.sh` ✅ Создан

Автоматизирует:
- Запуск Minikube
- Сборку Docker образов
- Создание Secrets
- Применение всех манифестов
- Проверку статуса

---

## 🚀 Как работает масштабирование

### Автоматическое (HPA)

```yaml
# HPA следит за метриками:
- CPU > 70% → добавить pod'ы
- Memory > 80% → добавить pod'ы

# Пример:
Research Agent Pool:
  min: 2 pod'а
  max: 20 pod'ов
  
При высокой нагрузке:
  2 → 4 → 8 → 16 → 20 pod'ов
  (удваивается каждые 30 секунд)
```

### Ручное

```bash
# Масштабировать research агентов до 10
kubectl scale deployment research-agent-pool \
  --replicas=10 \
  -n agent-system
```

### KEDA (опционально)

Масштабирование по длине очереди в RabbitMQ:
```yaml
# 1 pod на каждые 5 задач в очереди
queueLength: "5"
```

---

## 🎯 Новая архитектура запуска агентов

### Процесс создания агента:

```
1. API Request
   ↓
2. Orchestrator определяет нужный тип агента
   ↓
3. Orchestrator ищет доступный pod в соответствующем pool'е
   ↓
4. Если pod доступен:
   ├─ Отправляет HTTP запрос к pod'у
   └─ Pod выполняет задачу
   
5. Если все pod'ы заняты:
   ├─ HPA автоматически добавляет новые pod'ы
   └─ Задача ждет в очереди
```

### Пример потока:

```mermaid
sequenceDiagram
    User->>API Gateway: POST /api/tasks
    API Gateway->>Orchestrator: Forward task
    Orchestrator->>K8s API: Find available pod
    K8s API-->>Orchestrator: research-agent-xyz
    Orchestrator->>Research Agent Pod: HTTP POST /execute
    Research Agent Pod->>Claude API: LLM call
    Claude API-->>Research Agent Pod: Response
    Research Agent Pod-->>Orchestrator: Task result
    Orchestrator-->>API Gateway: Result
    API Gateway-->>User: Final response
```

---

## 📊 Сравнение подходов

### In-Process (Docker Compose)

| Аспект | Описание |
|--------|----------|
| Архитектура | Все агенты в одном процессе |
| Масштабирование | Вертикальное (больше CPU/RAM) |
| Fault Tolerance | Низкая (один контейнер падает = все агенты) |
| Сложность | Низкая |
| Production Ready | ❌ Нет |

### Container-per-Agent (Kubernetes)

| Аспект | Описание |
|--------|----------|
| Архитектура | Каждый тип агента = отдельный Deployment |
| Масштабирование | Горизонтальное (больше pod'ов) |
| Fault Tolerance | Высокая (изолированные pod'ы) |
| Сложность | Средняя |
| Production Ready | ✅ Да |

---

## ⚙️ Что нужно создать

### 1. Agent Runtime (приоритет 1)

```
agent_runtime/
├── main.py              ⚠️  FastAPI app
├── agent_factory.py     ⚠️  Загрузка шаблонов
├── Dockerfile           ⚠️  Docker образ
└── requirements.txt     ⚠️  Зависимости
```

### 2. Orchestrator для Kubernetes (приоритет 2)

```python
# Модификация src/orchestrator/service.py
# Добавить:
- Kubernetes API клиент
- Поиск доступных pod'ов
- HTTP вызовы к agent pod'ам
- Load balancing между pod'ами
```

### 3. Недостающие манифесты (приоритет 3)

```
k8s/services/           ⚠️  Service для каждого Deployment
k8s/ingress.yaml        ⚠️  Внешний доступ
k8s/deployments/        ⚠️  Orchestrator, API Gateway, etc.
```

---

## 🎓 Миграционный путь

### Фаза 1: MVP на Docker Compose (опционально)
- Быстрый прототип
- Все в одном процессе
- Простая отладка

### Фаза 2: Minikube (текущая)
- Production-like архитектура
- Локальная разработка
- Тестирование масштабирования

### Фаза 3: Production Kubernetes
- GKE/EKS/AKS
- Multi-zone deployment
- Monitoring & Alerting

---

## 🚀 Быстрый старт (новый)

```bash
# 1. Запустить Minikube
minikube start --cpus=4 --memory=8192

# 2. Создать секреты
kubectl create secret generic llm-api-keys \
  --from-literal=anthropic-key='your-key' \
  -n agent-system

# 3. Запустить деплой
chmod +x deploy-minikube.sh
./deploy-minikube.sh

# 4. Открыть UI
minikube service web-ui -n agent-system
```

---

## 📈 Преимущества нового подхода

### Для разработки:
✅ Реалистичное окружение  
✅ Тестирование масштабирования  
✅ Изоляция компонентов  
✅ Легкая отладка отдельных агентов  

### Для production:
✅ Автоматическое масштабирование  
✅ High Availability  
✅ Rolling updates  
✅ Resource optimization  
✅ Cost efficiency  

---

## 🎯 Следующие шаги

### Критически важно:
1. ⚠️  Создать Agent Runtime
2. ⚠️  Обновить Orchestrator для K8s
3. ⚠️  Создать недостающие Services

### Желательно:
4. 📝 Создать Ingress конфигурацию
5. 📊 Настроить Prometheus metrics
6. 🔍 Добавить лог агрегацию

### Опционально:
7. 🚀 Настроить KEDA
8. 📱 Улучшить Web UI
9. 🔐 Добавить RBAC

---

**Статус:** Архитектура обновлена, базовые манифесты созданы, требуется реализация Agent Runtime и интеграция компонентов.

**Оценка готовности:** 60% (архитектура + манифесты готовы, нужна реализация)
