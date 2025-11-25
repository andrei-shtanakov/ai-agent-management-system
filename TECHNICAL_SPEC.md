# Техническое задание: AI Agent Management System (MVP)

## 1. Введение

### 1.1 Назначение документа

Данное техническое задание описывает требования к разработке MVP (Minimum Viable Product) self-hosted системы управления AI агентами с интеграцией RAG и поддержкой динамического создания агентов.

### 1.2 Область применения

Система предназначена для:
- Управления множественными AI агентами с различными специализациями
- Оркестрации сложных задач, требующих координации нескольких агентов
- Интеграции с различными LLM провайдерами (OpenAI, Anthropic, локальные модели)
- Работы с внутренними knowledge базами через RAG
- Взаимодействия с человеком-оператором через специализированный агент

### 1.3 Целевая аудитория

- System administrators
- DevOps engineers
- ML/AI engineers
- Разработчики, работающие с LLM

## 2. Общее описание

### 2.1 Цели проекта

**MVP должен обеспечивать:**

1. ✅ Динамическое создание агентов на основе шаблонов
2. ✅ Управление жизненным циклом агентов (создание, пауза, остановка)
3. ✅ Безопасное хранение и управление API ключами
4. ✅ Интеграцию с RAG для работы с документами
5. ✅ Human-in-the-loop через human-proxy агент
6. ✅ Базовый web интерфейс для мониторинга и управления
7. ✅ Конкурентное выполнение задач несколькими агентами
8. ✅ Логирование и базовые метрики

**Не входит в MVP (для будущих версий):**

- ❌ Kubernetes оркестрация (MVP на Docker Compose)
- ❌ Advanced мониторинг и алертинг
- ❌ Multi-tenancy и RBAC
- ❌ Продвинутая безопасность (OAuth, SSO)
- ❌ Автоматическое масштабирование

### 2.2 Основные компоненты системы

#### 2.2.1 Agent Orchestrator Service
**Описание:** Центральный компонент для управления всеми агентами

**Функции:**
- Чтение шаблонов агентов из `agents/templates.yaml`
- Динамическое создание экземпляров агентов по требованию
- Проверка существования активных экземпляров агента
- Маршрутизация задач к соответствующим агентам
- Координация multi-agent workflows
- Управление состоянием агентов

**Технологии:**
- Python 3.11+
- FastAPI для API
- Pydantic для валидации

#### 2.2.2 Agent Factory
**Описание:** Фабрика для создания агентов из шаблонов

**Функции:**
- Загрузка и парсинг `agents/templates.yaml`
- Валидация шаблонов агентов
- Инициализация агентов с нужными параметрами
- Инъекция dependencies (API keys, tools, etc.)
- Регистрация агентов в реестре

**Формат шаблона агента:**
```yaml
- name: "research_agent"
  description: "Агент для поиска и анализа информации в интернете"
  system_prompt: |
    Ты специализированный агент для исследований.
    Твоя задача - находить достоверную информацию из различных источников,
    анализировать её и предоставлять структурированные ответы.
  model: "claude-sonnet-4-20250514"
  provider: "anthropic"  # anthropic | openai | local
  tools:
    - web_search
    - web_fetch
    - document_reader
  max_iterations: 10
  temperature: 0.7
  max_tokens: 4000
  enabled: true
  tags:
    - research
    - information-gathering
```

#### 2.2.3 RAG Service
**Описание:** Сервис для работы с внутренней knowledge base

**Функции:**
- Embedding generation (векторизация текста)
- Document chunking и индексация
- Semantic search по документам
- Управление коллекциями документов
- Интеграция с векторной БД (Qdrant)

**Компоненты:**
- Embedding Service (отдельный микросервис)
- Retrieval Service
- Document Processor

**Endpoints:**
- `POST /rag/index` - индексация документов
- `POST /rag/search` - поиск по knowledge base
- `GET /rag/collections` - список коллекций
- `DELETE /rag/collections/{id}` - удаление коллекции

#### 2.2.4 Human Proxy Agent
**Описание:** Специализированный агент для взаимодействия с оператором

**Функции:**
- Получение задач от пользователя через web UI
- Запрос подтверждений и clarifications
- Отображение промежуточных результатов
- Сбор feedback от оператора
- Эскалация сложных задач

**Интерфейс:**
- Web UI (React/Vue.js)
- WebSocket для real-time коммуникации
- REST API для асинхронных операций

**Обязательные режимы работы:**
1. **Interactive mode** - оператор активно участвует в процессе
2. **Approval mode** - агенты запрашивают подтверждение перед действиями
3. **Monitoring mode** - оператор только наблюдает

#### 2.2.5 Message Broker
**Описание:** RabbitMQ для асинхронной коммуникации между компонентами

**Очереди:**
- `agent_tasks` - входящие задачи для агентов
- `agent_results` - результаты выполнения
- `human_proxy_requests` - запросы к оператору
- `human_proxy_responses` - ответы оператора
- `rag_indexing` - задачи индексации документов

**Exchange types:**
- Direct exchange для точной маршрутизации
- Topic exchange для фильтрации по типам агентов

#### 2.2.6 State Storage
**Описание:** Хранилище состояний и метаданных

**Компоненты:**

**Redis (in-memory):**
- Активные сессии агентов
- Кеш результатов
- Temporary state
- Rate limiting counters

**PostgreSQL (persistent):**
- История выполнения задач
- Логи conversations
- Метаданные документов
- Audit trail

**Схема БД (основные таблицы):**
```sql
-- Агенты
CREATE TABLE agents (
    id UUID PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    template_name VARCHAR(255) NOT NULL,
    status VARCHAR(50), -- active, paused, stopped
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    config JSONB
);

-- Задачи
CREATE TABLE tasks (
    id UUID PRIMARY KEY,
    agent_id UUID REFERENCES agents(id),
    input JSONB,
    output JSONB,
    status VARCHAR(50), -- pending, running, completed, failed
    created_at TIMESTAMP,
    completed_at TIMESTAMP,
    error_message TEXT
);

-- Conversations
CREATE TABLE conversations (
    id UUID PRIMARY KEY,
    task_id UUID REFERENCES tasks(id),
    agent_id UUID REFERENCES agents(id),
    messages JSONB,
    created_at TIMESTAMP
);

-- Documents
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    collection_name VARCHAR(255),
    filename VARCHAR(255),
    metadata JSONB,
    indexed_at TIMESTAMP,
    chunk_count INTEGER
);
```

## 3. Функциональные требования

### 3.1 FR-001: Управление шаблонами агентов

**Описание:** Система должна загружать шаблоны агентов из файла `agents/templates.yaml`

**Приоритет:** Высокий

**Требования:**
- Файл должен быть в формате YAML
- Валидация структуры при загрузке
- Поддержка hot-reload при изменении файла
- Логирование ошибок валидации

**Acceptance criteria:**
1. ✅ Система загружает шаблоны при старте
2. ✅ Невалидные шаблоны пропускаются с warning
3. ✅ Изменения в файле применяются в течение 30 секунд

### 3.2 FR-002: Динамическое создание агентов

**Описание:** Система должна создавать экземпляр агента только при необходимости

**Приоритет:** Высокий

**Требования:**
- Проверка существования активного экземпляра перед созданием
- Создание агента на основе шаблона из templates.yaml
- Регистрация экземпляра в реестре активных агентов
- Уникальный ID для каждого экземпляра

**Логика создания:**
```python
def get_or_create_agent(template_name: str) -> Agent:
    # 1. Проверяем, есть ли активный экземпляр
    existing = agent_registry.get_active(template_name)
    if existing:
        return existing
    
    # 2. Загружаем шаблон
    template = load_template(template_name)
    
    # 3. Создаем новый экземпляр
    agent = AgentFactory.create(template)
    
    # 4. Регистрируем
    agent_registry.register(agent)
    
    return agent
```

**Acceptance criteria:**
1. ✅ Для одного шаблона не создается больше 1 активного экземпляра
2. ✅ Агент создается за < 2 секунд
3. ✅ Все параметры из шаблона корректно применяются

### 3.3 FR-003: Human Proxy взаимодействие

**Описание:** Оператор должен иметь возможность взаимодействовать с системой

**Приоритет:** Высокий

**Требования:**
- Web интерфейс для отправки задач
- Real-time отображение статуса выполнения
- Возможность отвечать на запросы агентов
- История conversations
- Возможность остановить/приостановить задачу

**UI компоненты:**
1. **Task Input Panel** - форма для ввода задачи
2. **Conversation View** - отображение диалога с агентами
3. **Status Bar** - текущий статус выполнения
4. **Agent List** - список активных агентов
5. **Approval Queue** - очередь запросов на подтверждение

**Acceptance criteria:**
1. ✅ Оператор может отправить задачу через UI
2. ✅ Задержка отображения сообщений < 500ms
3. ✅ История сохраняется и доступна для просмотра

### 3.4 FR-004: RAG интеграция

**Описание:** Агенты должны иметь доступ к внутренней knowledge base

**Приоритет:** Средний

**Требования:**
- Индексация документов (PDF, TXT, MD, DOCX)
- Semantic search
- Chunking стратегии (configurable)
- Метаданные документов

**Поддерживаемые операции:**
```python
# Индексация
rag_service.index_document(
    file_path="/path/to/doc.pdf",
    collection="technical_docs",
    metadata={"source": "internal", "department": "engineering"}
)

# Поиск
results = rag_service.search(
    query="How to configure Kubernetes?",
    collection="technical_docs",
    top_k=5
)

# Генерация с RAG
answer = rag_agent.generate_with_rag(
    query="Explain microservices architecture",
    collection="technical_docs"
)
```

**Acceptance criteria:**
1. ✅ Система индексирует PDF, TXT, MD, DOCX
2. ✅ Поиск возвращает результаты за < 1 секунду
3. ✅ Top-5 результаты релевантны запросу (subjective)

### 3.5 FR-005: API управление

**Описание:** REST API для программного управления системой

**Приоритет:** Средний

**Endpoints:**

```yaml
# Агенты
GET    /api/v1/agents              # Список активных агентов
GET    /api/v1/agents/{id}         # Информация об агенте
POST   /api/v1/agents              # Создать агента
DELETE /api/v1/agents/{id}         # Остановить агента

# Задачи
POST   /api/v1/tasks               # Создать задачу
GET    /api/v1/tasks/{id}          # Статус задачи
GET    /api/v1/tasks               # История задач
DELETE /api/v1/tasks/{id}          # Отменить задачу

# Шаблоны
GET    /api/v1/templates           # Список шаблонов
GET    /api/v1/templates/{name}    # Детали шаблона

# RAG
POST   /api/v1/rag/index           # Индексировать документ
POST   /api/v1/rag/search          # Поиск
GET    /api/v1/rag/collections     # Список коллекций

# Human Proxy
POST   /api/v1/human/approve       # Подтвердить действие
POST   /api/v1/human/reject        # Отклонить
GET    /api/v1/human/pending       # Ожидающие подтверждения
```

**Acceptance criteria:**
1. ✅ Все endpoints документированы (OpenAPI/Swagger)
2. ✅ Валидация входных данных
3. ✅ Обработка ошибок с понятными сообщениями

### 3.6 FR-006: Конкурентное выполнение

**Описание:** Возможность запустить несколько агентов для одной задачи

**Приоритет:** Средний

**Сценарий использования:**
```python
# Запуск 3 search агентов конкурентно
task = orchestrator.execute_concurrent(
    template_names=["search_agent", "search_agent", "search_agent"],
    task={
        "query": "Latest AI developments",
        "num_sources": 3
    },
    evaluation_strategy="best_of"  # или "consensus", "voting"
)
```

**Acceptance criteria:**
1. ✅ Можно запустить N агентов параллельно
2. ✅ Результаты агрегируются согласно стратегии
3. ✅ Таймаут на выполнение configurable

## 4. Нефункциональные требования

### 4.1 NFR-001: Производительность

- Создание агента: < 2 секунд
- API response time: < 500ms (p95)
- RAG search: < 1 секунда
- Поддержка до 20 одновременных агентов

### 4.2 NFR-002: Надежность

- Graceful degradation при отказе компонентов
- Retry logic для LLM API calls
- Persistence состояния в PostgreSQL
- Логирование всех операций

### 4.3 NFR-003: Безопасность (базовая для MVP)

- API ключи хранятся в переменных окружения
- Нет хардкода секретов в коде
- HTTPS для production (опционально для MVP)
- Basic authentication для web UI

### 4.4 NFR-004: Масштабируемость

- Архитектура должна позволять переход на Kubernetes
- Stateless сервисы (state в Redis/PostgreSQL)
- Горизонтальное масштабирование компонентов

### 4.5 NFR-005: Мониторинг

**Обязательные метрики:**
- Количество активных агентов
- Количество задач (pending, running, completed, failed)
- API latency
- LLM API costs (по провайдерам)
- Errors rate

**Инструменты:**
- Prometheus для сбора метрик
- Grafana для визуализации (опционально)
- Structured logging (JSON format)

## 5. Технологический стек

### 5.1 Backend

- **Язык:** Python 3.11+
- **Framework:** FastAPI
- **LLM Integration:** 
  - Anthropic SDK (Claude)
  - OpenAI SDK (GPT)
  - LiteLLM (унификация)
- **Agent Framework:** AutoGen или LangGraph
- **Async:** asyncio, aiohttp

### 5.2 Message Broker

- **Primary:** RabbitMQ 3.12+
- **Client:** aio-pika (async Python client)

### 5.3 Databases

- **In-memory:** Redis 7+
- **Persistent:** PostgreSQL 15+
- **Vector DB:** Qdrant 1.7+

### 5.4 Frontend

- **Framework:** React 18+ или Vue.js 3+
- **UI Library:** shadcn/ui или Vuetify
- **State Management:** Zustand или Pinia
- **Real-time:** WebSocket (Socket.io)

### 5.5 Infrastructure

- **Containerization:** Docker
- **Orchestration (MVP):** Docker Compose
- **Future:** Kubernetes

### 5.6 Мониторинг

- **Metrics:** Prometheus
- **Visualization:** Grafana (опционально для MVP)
- **Logging:** Structured logging в stdout (JSON)

## 6. Архитектура данных

### 6.1 Формат templates.yaml

```yaml
# agents/templates.yaml
version: "1.0"
agents:
  - name: "orchestrator"
    description: "Главный оркестратор системы"
    system: true  # Системный агент, всегда активен
    system_prompt: |
      Ты главный оркестратор AI системы...
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    enabled: true

  - name: "human_proxy"
    description: "Агент для взаимодействия с оператором"
    system: true
    system_prompt: |
      Ты посредник между AI системой и человеком-оператором...
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools:
      - send_to_human
      - request_approval
    enabled: true

  - name: "research_agent"
    description: "Агент для исследований и поиска информации"
    system: false  # Создается по требованию
    system_prompt: |
      Ты специализированный агент для глубоких исследований...
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools:
      - web_search
      - web_fetch
      - rag_search
    max_iterations: 10
    temperature: 0.7
    max_tokens: 4000
    enabled: true
    tags:
      - research
      - information-gathering

  - name: "code_agent"
    description: "Агент для работы с кодом"
    system: false
    system_prompt: |
      Ты эксперт в программировании...
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools:
      - code_execution
      - file_operations
      - git_operations
    max_iterations: 15
    temperature: 0.3
    max_tokens: 8000
    enabled: true
    tags:
      - coding
      - development

  - name: "rag_agent"
    description: "Агент для работы с knowledge base"
    system: false
    system_prompt: |
      Ты специалист по работе с внутренней базой знаний...
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools:
      - rag_search
      - document_reader
    max_iterations: 5
    temperature: 0.5
    max_tokens: 4000
    enabled: true
    tags:
      - rag
      - knowledge-base

  - name: "evaluator_agent"
    description: "Агент для оценки качества результатов"
    system: false
    system_prompt: |
      Ты критический аналитик, оценивающий качество результатов...
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 3
    temperature: 0.4
    max_tokens: 2000
    enabled: true
    tags:
      - evaluation
      - quality-control
```

### 6.2 Конфигурация (.env файл)

```bash
# LLM API Keys
ANTHROPIC_API_KEY=sk-ant-xxx
OPENAI_API_KEY=sk-xxx

# Database
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=agent_system
POSTGRES_USER=agent_user
POSTGRES_PASSWORD=secure_password

# Redis
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=

# RabbitMQ
RABBITMQ_HOST=rabbitmq
RABBITMQ_PORT=5672
RABBITMQ_USER=agent_user
RABBITMQ_PASSWORD=secure_password

# Qdrant
QDRANT_HOST=qdrant
QDRANT_PORT=6333
QDRANT_API_KEY=

# Application
LOG_LEVEL=INFO
MAX_CONCURRENT_AGENTS=20
AGENT_TIMEOUT=300  # seconds
ENABLE_METRICS=true

# Web UI
WEB_UI_PORT=3000
API_GATEWAY_PORT=8000
```

## 7. Этапы разработки MVP

### Phase 1: Инфраструктура и базовые компоненты (Неделя 1)
- [ ] Docker Compose setup
- [ ] PostgreSQL, Redis, RabbitMQ, Qdrant
- [ ] Agent template loader
- [ ] Agent registry
- [ ] Basic logging

### Phase 2: Ядро системы (Неделя 2)
- [ ] Agent Factory
- [ ] Orchestrator Service
- [ ] Message broker integration
- [ ] State management (Redis + PostgreSQL)

### Phase 3: Специализированные агенты (Неделя 3)
- [ ] Human Proxy agent
- [ ] RAG Service (embedding, retrieval)
- [ ] Research Agent (web search)
- [ ] Evaluator Agent

### Phase 4: API и интерфейс (Неделя 4)
- [ ] REST API (FastAPI)
- [ ] API documentation (Swagger)
- [ ] Web UI (базовый React/Vue)
- [ ] WebSocket для real-time

### Phase 5: Интеграция и тестирование (Неделя 5)
- [ ] Интеграционные тесты
- [ ] End-to-end тесты
- [ ] Мониторинг (Prometheus)
- [ ] Документация

## 8. Критерии приемки MVP

### 8.1 Обязательные функции

1. ✅ Система запускается через `kubectl apply -k k8s/overlays/local-dev`
2. ✅ Загружаются шаблоны из `agents/templates.yaml`
3. ✅ Можно создать задачу через Web UI
4. ✅ Human Proxy агент доступен для взаимодействия
5. ✅ Агенты создаются динамически по требованию
6. ✅ RAG работает: индексация + поиск
7. ✅ Конкурентное выполнение с 2+ агентами
8. ✅ Логи доступны и структурированы

### 8.2 Демо сценарий

**Сценарий:** Исследование технологии с использованием multiple источников

1. Оператор отправляет задачу через UI: "Исследуй текущее состояние GraphRAG технологии"
2. Orchestrator создает:
   - 2x Research Agent (конкурентный web search)
   - 1x RAG Agent (поиск во внутренней базе)
3. Research агенты ищут информацию параллельно
4. RAG агент ищет релевантные внутренние документы
5. Evaluator агент оценивает и агрегирует результаты
6. Human Proxy показывает результаты оператору
7. Оператор может задать уточняющие вопросы

**Успех:** Весь workflow выполняется корректно, результаты отображаются в UI

## 9. Риски и ограничения MVP

### 9.1 Технические риски

| Риск | Вероятность | Влияние | Митигация |
|------|-------------|---------|-----------|
| API rate limits LLM провайдеров | Высокая | Среднее | Retry logic, backoff, fallback на другие модели |
| Concurrency issues | Средняя | Высокое | Тщательное тестирование, locks в Redis |
| Memory leaks в long-running агентах | Средняя | Среднее | Мониторинг memory, auto-restart |
| Vector DB performance | Низкая | Среднее | Индексирование, оптимизация queries |

### 9.2 Ограничения MVP

- ❌ Нет автоматического масштабирования
- ❌ Нет продвинутого RBAC
- ❌ Простая аутентификация (без OAuth)
- ❌ Ограниченная обработка ошибок
- ❌ Базовый UI (минимальный набор функций)
- ❌ Нет A/B testing агентов
- ❌ Нет детальной аналитики costs

## 10. Документация

### 10.1 Обязательная документация

1. **README.md** - обзор проекта, quick start
2. **ARCHITECTURE.md** - детальная архитектура
3. **API_REFERENCE.md** - API документация
4. **DEPLOYMENT.md** - инструкции по развертыванию
5. **AGENT_DEVELOPMENT.md** - как создавать новых агентов
6. **agents/README.md** - описание формата шаблонов

### 10.2 Code documentation

- Docstrings для всех публичных функций/классов
- Type hints везде
- Inline комментарии для сложной логики
- OpenAPI спецификация для API

## 11. Метрики успеха MVP

### 11.1 Технические метрики

- **Uptime:** > 95%
- **API response time:** p95 < 500ms
- **Agent creation time:** < 2s
- **Task completion rate:** > 80%
- **Error rate:** < 5%

### 11.2 Функциональные метрики

- Поддержка минимум 5 типов агентов
- Возможность создать 10+ одновременных агентов
- Успешная индексация 100+ документов
- Обработка 50+ задач в день

## 12. План дальнейшего развития (Post-MVP)

### Version 2.0 (после MVP)

- Kubernetes deployment
- Advanced monitoring (Grafana dashboards)
- Cost tracking и optimization
- Multi-tenancy
- RBAC и OAuth integration
- Advanced UI с analytics
- Agent marketplace
- Webhook integrations
- GraphRAG integration
- Fine-tuning агентов на основе feedback

## Приложения

### Приложение A: Примеры запросов API

```bash
# Создать задачу
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "agent_template": "research_agent",
    "input": {
      "query": "What are the latest developments in RAG?"
    }
  }'

# Проверить статус
curl http://localhost:8000/api/v1/tasks/task-uuid-here

# Индексировать документ
curl -X POST http://localhost:8000/api/v1/rag/index \
  -F "file=@document.pdf" \
  -F "collection=technical_docs"
```

### Приложение B: Структура директорий

```
ai-agent-management-system/
├── src/
│   ├── orchestrator/
│   │   ├── __init__.py
│   │   ├── service.py
│   │   └── models.py
│   ├── agent_factory/
│   │   ├── __init__.py
│   │   ├── factory.py
│   │   ├── template_loader.py
│   │   └── registry.py
│   ├── rag_service/
│   │   ├── __init__.py
│   │   ├── embedding.py
│   │   ├── retrieval.py
│   │   └── indexing.py
│   ├── human_proxy/
│   │   ├── __init__.py
│   │   ├── agent.py
│   │   └── websocket.py
│   ├── api_gateway/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   └── routes/
│   └── shared/
│       ├── __init__.py
│       ├── database.py
│       ├── redis_client.py
│       └── message_broker.py
```

---

**Версия документа:** 1.0  
**Дата:** 22 ноября 2024  
**Автор:** Andrei Shtanakov
