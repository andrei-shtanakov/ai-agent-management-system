# AI Agent Management System (MVP)

## Обзор проекта

Self-hosted система управления AI агентами с интеграцией RAG, поддержкой множественных API ключей и динамическим созданием агентов на основе шаблонов.

## Ключевые возможности

- 🤖 **Динамическое управление агентами** - создание агентов по требованию на основе шаблонов
- 🔑 **Управление API ключами** - безопасное хранение и распределение ключей для разных LLM провайдеров
- 📚 **RAG интеграция** - встроенная поддержка Retrieval-Augmented Generation
- 👥 **Human-in-the-loop** - агент human-proxy для взаимодействия с оператором
- 🎯 **Оркестрация задач** - координация работы множественных агентов
- 🔄 **Конкурентное выполнение** - параллельный запуск агентов для улучшения качества результатов
- 📊 **Мониторинг и метрики** - отслеживание производительности и costs

## Deployment Options

### 🐳 Local Development (Podman/Docker Compose)
```bash
podman-compose up -d
# or
docker-compose up -d
```

### ☸️ Kubernetes (Kind - Recommended)
```bash
./deploy-kind.sh
```

### ☸️ Kubernetes (Minikube)
```bash
./deploy-minikube.sh
```

See [KIND_DEPLOYMENT.md](KIND_DEPLOYMENT.md) or [MINIKUBE_DEPLOYMENT.md](MINIKUBE_DEPLOYMENT.md) for details.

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
│  • Координация задач                                        │
└─┬──────────────┬──────────────┬──────────────────┬─────────┘
  │              │              │                  │
  ↓              ↓              ↓                  ↓
┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────────┐
│ RAG      │ │ Human    │ │ Search   │ │ Custom Agents   │
│ Service  │ │ Proxy    │ │ Agents   │ │ (Templates)     │
└────┬─────┘ └────┬─────┘ └────┬─────┘ └────────┬────────┘
     │            │            │                 │
     └────────────┴────────────┴─────────────────┘
                          │
                          ↓
              ┌───────────────────────┐
              │   Message Broker      │
              │   (RabbitMQ)          │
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

- **Для разработки (Podman)**: Podman 4.0+ и podman-compose
- **Для production (Minikube)**: Minikube 1.30+, kubectl, 16GB RAM минимум
- Python 3.11+
- API ключи: OpenAI, Anthropic (опционально)

### Выбор окружения

#### 🔧 Podman (Рекомендуется для разработки)

Podman - это легковесная альтернатива Docker без daemon, идеальная для локальной разработки:

```bash
# 1. Клонируйте репозиторий
cd ai-agent-management-system

# 2. Создайте .env файл с вашими API ключами
cp .env.example .env
# Отредактируйте .env и добавьте ваши ключи

# 3. Запустите систему через podman-compose
podman-compose up -d

# 4. Проверьте статус
podman-compose ps

# 5. Откройте Web UI
open http://localhost:3000
```

**Преимущества Podman для разработки:**
- Не требует root прав
- Нет daemon процесса
- Совместимость с Docker
- Быстрый старт и остановка
- Меньше потребление ресурсов

#### ☸️ Minikube (Рекомендуется для production-like окружения)

Minikube предоставляет полноценный Kubernetes кластер для тестирования production конфигурации:

```bash
# 1. Запустите Minikube с достаточными ресурсами
minikube start --cpus=4 --memory=8192 --disk-size=20g

# 2. Создайте .env файл
cp .env.example .env
# Отредактируйте .env и добавьте ваши ключи

# 3. Разверните систему
./deploy-minikube.sh

# 4. Получите URL для доступа
minikube service api-gateway --url
minikube service web-ui --url

# 5. Откройте Web UI
open $(minikube service web-ui --url)
```

**Преимущества Minikube для production-like:**
- Полноценный Kubernetes
- Автомасштабирование (HPA)
- Service discovery
- Production-ready конфигурация
- Тестирование deployment стратегий

### API доступен на

**Podman:**
- **Web UI**: http://localhost:3000
- **API Gateway**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs

**Minikube:**
- Используйте `minikube service <service-name> --url` для получения URL
- Или настройте Ingress для постоянных URL

## Структура проекта

```
ai-agent-management-system/
├── README.md                      # Этот файл
├── TECHNICAL_SPEC.md              # Техническое задание
├── docs/
│   ├── ARCHITECTURE.md            # Детальная архитектура
│   ├── API_REFERENCE.md           # API документация
│   ├── DEPLOYMENT.md              # Инструкции по развертыванию
│   └── AGENT_DEVELOPMENT.md       # Разработка новых агентов
├── agents/
│   ├── templates.yaml             # Шаблоны агентов
│   └── README.md                  # Описание формата шаблонов
├── src/
│   ├── orchestrator/              # Сервис оркестрации
│   ├── agent_factory/             # Фабрика агентов
│   ├── rag_service/               # RAG сервис
│   ├── human_proxy/               # Human-proxy агент
│   └── api_gateway/               # API Gateway
├── docker-compose.yml             # Docker Compose конфигурация
├── .env.example                   # Пример переменных окружения
└── requirements.txt               # Python зависимости
```

## Предустановленные агенты

### Системные агенты (всегда активны)

1. **Orchestrator** - координирует работу всех агентов
2. **Human Proxy** - интерфейс для взаимодействия с оператором
3. **Agent Generator** - создает новых агентов из шаблонов

### Агенты по требованию (создаются динамически)

Определяются в `agents/templates.yaml`:
- Research Agent - поиск информации
- Code Agent - генерация и анализ кода
- RAG Agent - работа с knowledge base
- Evaluator Agent - оценка результатов
- и другие...

## Создание нового агента

Добавьте определение в `agents/templates.yaml`:

```yaml
- name: "custom_agent"
  description: "Описание агента"
  system_prompt: "Ты специализированный агент для..."
  model: "claude-sonnet-4-20250514"
  tools:
    - web_search
    - file_operations
  max_iterations: 10
  temperature: 0.7
```

Агент будет автоматически создан при первом обращении.

## Мониторинг

Доступ к метрикам:
- **Grafana**: http://localhost:3001 (admin/admin)
- **Prometheus**: http://localhost:9090

## Компоненты системы

### Core Services

| Компонент | Описание | Порт (Podman) | Технологии |
|-----------|----------|---------------|------------|
| **Orchestrator** | Центральный координатор агентов | 8003 | Python, FastAPI |
| **API Gateway** | Единая точка входа для API | 8000 | FastAPI, Pydantic |
| **Human Proxy** | WebSocket сервис для операторов | 8004 | FastAPI, WebSockets |
| **RAG Service** | Retrieval-Augmented Generation | 8002 | FastAPI, Qdrant |
| **Embedding Service** | Векторизация текста | 8005 | FastAPI, sentence-transformers |
| **Web UI** | Пользовательский интерфейс | 3000 | HTML, JavaScript |

### Infrastructure

| Компонент | Описание | Порт (Podman) | Технологии |
|-----------|----------|---------------|------------|
| **PostgreSQL** | Основная база данных | 5432 | PostgreSQL 15 |
| **Redis** | Кеш и временное хранилище | 6379 | Redis 7 |
| **RabbitMQ** | Message broker | 5672, 15672 | RabbitMQ 3 |
| **Qdrant** | Векторная база данных | 6333 | Qdrant |
| **Prometheus** | Сбор метрик | 9090 | Prometheus |
| **Grafana** | Визуализация метрик | 3001 | Grafana |

### Agent Factory

- **Template Loader**: Загрузка и валидация YAML шаблонов с hot-reload
- **Agent Factory**: Создание экземпляров агентов из шаблонов
- **Message Broker**: Асинхронная коммуникация через RabbitMQ
- **State Manager**: Управление состоянием в Redis и PostgreSQL

## Troubleshooting

### Общие проблемы

#### Podman: Сервисы не запускаются

```bash
# Проверьте логи
podman-compose logs <service-name>

# Пересоздайте контейнеры
podman-compose down
podman-compose up -d --force-recreate

# Проверьте порты
podman ps
```

#### Minikube: Pod'ы в состоянии Pending

```bash
# Проверьте статус pod'ов
kubectl get pods -n ai-agents

# Проверьте события
kubectl describe pod <pod-name> -n ai-agents

# Проверьте ресурсы
kubectl top nodes
kubectl top pods -n ai-agents

# Увеличьте ресурсы Minikube
minikube stop
minikube start --cpus=6 --memory=12288
```

#### Агенты не создаются

```bash
# Проверьте шаблоны
cat agents/templates.yaml

# Проверьте логи orchestrator
podman-compose logs orchestrator
# или
kubectl logs -n ai-agents deployment/orchestrator

# Проверьте API ключи в .env
cat .env | grep API_KEY
```

#### RAG Service не индексирует документы

```bash
# Проверьте Qdrant
curl http://localhost:6333/collections

# Проверьте Embedding Service
curl http://localhost:8005/health

# Проверьте логи
podman-compose logs rag-service
podman-compose logs embedding-service
```

#### WebSocket не подключается

```bash
# Проверьте Human Proxy
curl http://localhost:8004/health

# Проверьте CORS настройки в .env
echo $CORS_ORIGINS

# Проверьте логи
podman-compose logs human-proxy
```

### Производительность

#### Медленная работа RAG

```bash
# Проверьте размер коллекции
curl http://localhost:6333/collections/<collection-name>

# Увеличьте ресурсы для Qdrant в docker-compose.yml
# Или используйте GPU для Embedding Service
```

#### Высокое потребление памяти

```bash
# Проверьте использование ресурсов
podman stats

# Ограничьте concurrent agents в .env
MAX_CONCURRENT_AGENTS=5

# Настройте Redis eviction policy
```

### Безопасность

#### Проверка CORS конфигурации

```bash
# Убедитесь что CORS настроен правильно
grep CORS_ORIGINS .env

# Для production используйте конкретные домены
CORS_ORIGINS=https://yourdomain.com,https://app.yourdomain.com
```

#### Проверка паролей

```bash
# Убедитесь что пароли не используют значения по умолчанию
grep PASSWORD .env

# Сгенерируйте сильные пароли
openssl rand -base64 32
```

## Документация

Подробная документация доступна в директории `docs/`:

- [Быстрый старт](./QUICKSTART.md) - Запуск за 5 минут
- [Техническое задание](./TECHNICAL_SPEC.md)
- [Архитектура системы](./docs/ARCHITECTURE.md)
- [Руководство по развертыванию](./docs/DEPLOYMENT.md)
- [Разработка агентов](./agents/README.md)
- [Prometheus метрики](./docs/PROMETHEUS_METRICS.md)
- [API Gateway валидация](./docs/API_GATEWAY_VALIDATION.md)
- [Human Proxy улучшения](./docs/HUMAN_PROXY_IMPROVEMENTS.md)

## Безопасность

⚠️ **Важно для production:**

- Измените все пароли по умолчанию
- Используйте secrets management (HashiCorp Vault)
- Настройте SSL/TLS
- Ограничьте сетевой доступ
- Регулярно обновляйте зависимости

## Лицензия

MIT License

## Автор

Andrei Shtanakov

## Поддержка

Для вопросов и предложений создавайте issues в репозитории.
