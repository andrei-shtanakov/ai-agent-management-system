# AI Agent Management System

## Обзор проекта

Self-hosted система управления AI агентами с интеграцией RAG, поддержкой множественных API ключей и динамическим созданием агентов на основе шаблонов. Развернута на Kubernetes для демонстрации масштабируемости и production-ready архитектуры.

## Ключевые возможности

- 🤖 **Динамическое управление агентами** - создание агентов по требованию на основе шаблонов
- 🔑 **Управление API ключами** - безопасное хранение и распределение ключей для разных LLM провайдеров
- 📚 **RAG интеграция** - встроенная поддержка Retrieval-Augmented Generation
- 👥 **Human-in-the-loop** - агент human-proxy для взаимодействия с оператором
- 🎯 **Оркестрация задач** - координация работы множественных агентов
- 🔄 **Конкурентное выполнение** - параллельный запуск агентов для улучшения качества результатов
- 📊 **Мониторинг и метрики** - отслеживание производительности и costs
- ⚡ **Автомасштабирование** - HPA автоматически масштабирует agent pools

## Deployment

### ☸️ Kubernetes (Kind - Recommended)

Kind (Kubernetes in Docker) - рекомендуемый способ развертывания для локальной разработки и демонстрации.

```bash
# Быстрый старт
./scripts/deploy-kind.sh

# Или вручную
kind create cluster --name ai-agents --config k8s/kind-config.yaml
kubectl apply -k k8s/overlays/local-dev/
```

**Преимущества Kind:**
- ✅ Полноценный Kubernetes кластер
- ✅ Автомасштабирование (HPA)
- ✅ Параллельная работа агентов (agent pools)
- ✅ Production-ready конфигурация
- ✅ Быстрое развертывание

См. [KIND_DEPLOYMENT.md](KIND_DEPLOYMENT.md) для деталей.

## Архитектура

```
┌─────────────────────────────────────────────────────────────┐
│                      Web UI / API Gateway                    │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ↓
┌────────────────────────────────────────────────────────────┐
│              Agent Orchestrator Service                     │
│  • Динамическое создание агентов из шаблонов               │
│  • Управление жизненным циклом агентов                      │
│  • Координация задач и распределение нагрузки               │
└─┬──────────────┬──────────────┬──────────────────┬─────────┘
  │              │              │                  │
  ↓              ↓              ↓                  ↓
┌──────────────────┐ ┌─────────────┐ ┌──────────────┐
│ Research Agent   │ │ Evaluator   │ │ RAG Agent    │
│ Pool (2-8 pods)  │ │ Pool (2-6)  │ │ Pool (1-3)   │
└────┬─────────────┘ └──────┬──────┘ └──────┬───────┘
     │                      │                │
     └──────────────────────┴────────────────┘
                          │
                          ↓
              ┌───────────────────────┐
              │   Message Broker      │
              │   (Redis Streams)     │
              └───────────────────────┘
                          │
                          ↓
              ┌───────────────────────┐
              │   State Storage       │
              │   (Redis + PostgreSQL)│
              └───────────────────────┘
```

## Быстрый старт

### Предварительные требования

- **Kind** 0.20+ (или Docker Desktop с Kubernetes)
- **kubectl** 1.28+
- **Podman** 4.0+ или **Docker** 24.0+
- Python 3.11+ (для локальной разработки)
- API ключи: OpenAI и/или Anthropic

### Установка Kind

```bash
# macOS (Homebrew)
brew install kind

# Linux
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.20.0/kind-linux-amd64
chmod +x ./kind
sudo mv ./kind /usr/local/bin/kind

# Windows (Chocolatey)
choco install kind
```

### Развертывание

```bash
# 1. Клонируйте репозиторий
git clone <repo-url>
cd ai-agent-management-system

# 2. Создайте .env файл с вашими API ключами
cp .env.example .env
# Отредактируйте .env и добавьте ваши ключи

# 3. Запустите развертывание
chmod +x scripts/deploy-kind.sh
./scripts/deploy-kind.sh

# 4. Дождитесь готовности всех pod'ов (2-3 минуты)
kubectl get pods -n ai-agents -w

# 5. Получите URL для доступа
kubectl get svc -n ai-agents
```

### Доступ к сервисам

```bash
# API Gateway
kubectl port-forward -n ai-agents svc/api-gateway 8000:8000

# Web UI
kubectl port-forward -n ai-agents svc/web-ui 3000:3000

# Откройте в браузере
open http://localhost:3000
```

## Структура проекта

```
ai-agent-management-system/
├── README.md                      # Этот файл
├── CLAUDE.md                      # Инструкции для AI ассистента
├── IMPLEMENTATION_PLAN.md         # План реализации параллельных агентов
├── TECHNICAL_SPEC.md              # Техническое задание
├── RESOURCE_OPTIMIZATION.md       # Оптимизация ресурсов
├── WHAT_WE_LOST.md               # Анализ архитектурных решений
├── KIND_DEPLOYMENT.md            # Детальное руководство по Kind
├── docs/
│   ├── ARCHITECTURE.md           # Детальная архитектура
│   ├── API_DOCUMENTATION.md      # API документация
│   └── DEPLOYMENT.md             # Инструкции по развертыванию
├── agents/
│   ├── templates.yaml            # Шаблоны агентов
│   └── README.md                 # Описание формата шаблонов
├── src/
│   ├── orchestrator/             # Сервис оркестрации
│   ├── agent_factory/            # Фабрика агентов
│   ├── rag_service/              # RAG сервис
│   ├── human_proxy/              # Human-proxy агент
│   ├── api_gateway/              # API Gateway
│   └── common/                   # Общие компоненты
├── k8s/
│   ├── databases/                # База данных манифесты
│   ├── deployments/              # Service deployments
│   ├── hpa/                      # Autoscaling rules
│   └── overlays/                 # Environment overlays
├── scripts/
│   ├── deploy-kind.sh           # Скрипт развертывания Kind
│   └── switch-to-minimal-resources.sh
└── requirements.txt              # Python зависимости
```

## Предустановленные агенты

### Системные агенты (всегда активны)

1. **Orchestrator** - координирует работу всех агентов
2. **Human Proxy** - интерфейс для взаимодействия с оператором
3. **Agent Generator** - создает новых агентов из шаблонов

### Agent Pools (автомасштабируются)

Определяются в `agents/templates.yaml`:
- **Research Agent Pool** - поиск информации в интернете (2-8 pods)
- **Evaluator Agent Pool** - оценка и анализ результатов (2-6 pods)
- **RAG Agent Pool** - работа с knowledge base (1-3 pods)
- **Code Agent Pool** - генерация и анализ кода (1-3 pods)

## Создание нового агента

Добавьте определение в `agents/templates.yaml`:

```yaml
- name: "custom_agent"
  description: "Описание агента"
  system_prompt: "Ты специализированный агент для..."
  model: "claude-sonnet-4-20250514"
  provider: "anthropic"
  tools:
    - web_search
    - file_operations
  max_iterations: 10
  temperature: 0.7
```

Агент будет автоматически доступен через Orchestrator.

## Компоненты системы

### Core Services (Kubernetes Deployments)

| Компонент | Описание | Replicas | Технологии |
|-----------|----------|----------|------------|
| **Orchestrator** | Центральный координатор агентов | 1 | Python, FastAPI |
| **API Gateway** | Единая точка входа для API | 2 | FastAPI, Pydantic |
| **Human Proxy** | WebSocket сервис для операторов | 1 | FastAPI, WebSockets |
| **RAG Service** | Retrieval-Augmented Generation | 1 | FastAPI, Qdrant |
| **Embedding Service** | Векторизация текста | 1 | FastAPI, sentence-transformers |
| **Web UI** | Пользовательский интерфейс | 1 | HTML, JavaScript |

### Infrastructure (StatefulSets)

| Компонент | Описание | Storage | Технологии |
|-----------|----------|---------|------------|
| **PostgreSQL** | Основная база данных | 2Gi PVC | PostgreSQL 15 |
| **Redis** | Message broker + cache | 1Gi PVC | Redis 7 (Streams) |
| **Qdrant** | Векторная база данных | 2Gi PVC | Qdrant (опционально) |

### Optimizations

Система использует **легковесную конфигурацию** для локальной разработки:
- ✅ Redis Streams вместо RabbitMQ (экономия ~256 MB)
- ✅ Опциональный Qdrant (можно заменить на PostgreSQL pgvector)
- ✅ Минимальные ресурсы для Kind (~1.5-2 GB RAM)

См. [RESOURCE_OPTIMIZATION.md](RESOURCE_OPTIMIZATION.md) для деталей.

## Автомасштабирование

HPA (Horizontal Pod Autoscaler) автоматически масштабирует agent pools:

```yaml
# Пример: Research Agent Pool
minReplicas: 2
maxReplicas: 8
targetCPU: 70%
targetMemory: 80%
```

Проверить статус:
```bash
kubectl get hpa -n ai-agents
```

## Мониторинг

### Просмотр логов

```bash
# Orchestrator
kubectl logs -f deployment/orchestrator -n ai-agents

# Все Research агенты
kubectl logs -f -l agent-type=research -n ai-agents

# Все Evaluator агенты
kubectl logs -f -l agent-type=evaluator -n ai-agents
```

### Метрики

```bash
# Статус pod'ов
kubectl get pods -n ai-agents

# Использование ресурсов
kubectl top pods -n ai-agents
kubectl top nodes

# HPA статус
kubectl get hpa -n ai-agents
```

## Troubleshooting

### Общие проблемы

#### Pod'ы в состоянии Pending

```bash
# Проверьте статус
kubectl get pods -n ai-agents
kubectl describe pod <pod-name> -n ai-agents

# Проверьте ресурсы узлов
kubectl top nodes

# Если не хватает ресурсов, уменьшите replicas
kubectl scale deployment research-agent-pool --replicas=1 -n ai-agents
```

#### Agent pools в CrashLoopBackOff

```bash
# Проверьте логи
kubectl logs <pod-name> -n ai-agents

# Частые причины:
# 1. Отсутствуют API ключи
kubectl get secret orchestrator-secrets -n ai-agents -o yaml

# 2. Не готовы зависимости (Redis, PostgreSQL)
kubectl get pods -n ai-agents | grep -E "redis|postgres"

# 3. Неправильная конфигурация
kubectl get configmap orchestrator-config -n ai-agents -o yaml
```

#### Агенты не создаются

```bash
# Проверьте шаблоны
kubectl exec deployment/orchestrator -n ai-agents -- cat /app/agents/templates.yaml

# Проверьте логи orchestrator
kubectl logs -f deployment/orchestrator -n ai-agents

# Проверьте API ключи
kubectl get secret orchestrator-secrets -n ai-agents -o jsonpath='{.data}' | base64 -d
```

#### Низкая производительность

```bash
# Проверьте ресурсы
kubectl top pods -n ai-agents

# Увеличьте количество агентов (HPA это делает автоматически)
kubectl scale deployment research-agent-pool --replicas=5 -n ai-agents

# Проверьте метрики HPA
kubectl describe hpa research-agent-pool-hpa -n ai-agents
```

### Полная перезагрузка

```bash
# Удалить кластер
kind delete cluster --name ai-agents

# Пересоздать
./scripts/deploy-kind.sh
```

## Документация

Подробная документация доступна:

- [План реализации](./IMPLEMENTATION_PLAN.md) - Roadmap для параллельных агентов
- [Техническое задание](./TECHNICAL_SPEC.md)
- [Архитектура системы](./docs/ARCHITECTURE.md)
- [Kind развертывание](./KIND_DEPLOYMENT.md)
- [Оптимизация ресурсов](./RESOURCE_OPTIMIZATION.md)
- [Что потеряли убрав RabbitMQ/Qdrant](./WHAT_WE_LOST.md)
- [Разработка агентов](./agents/README.md)

## Безопасность

⚠️ **Важно для production:**

- Измените все пароли по умолчанию в secrets
- Используйте namespace isolation
- Настройте Network Policies
- Ограничьте RBAC права
- Используйте Pod Security Standards
- Регулярно обновляйте образы

## Лицензия

MIT License

## Автор

Andrei Shtanakov

## Поддержка

Для вопросов и предложений создавайте issues в репозитории.
