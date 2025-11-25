# 🏗️ Архитектура AI Agent Management System

## Обзор системы

Система построена на микросервисной архитектуре с использованием Docker Compose для оркестрации сервисов.

## Диаграмма архитектуры

```mermaid
graph TB
    subgraph "Client Layer"
        UI[Web UI<br/>Port 3000]
        API_CLIENT[External API Client]
    end

    subgraph "API Layer"
        GATEWAY[API Gateway<br/>Port 8000<br/>FastAPI]
    end

    subgraph "Service Layer"
        ORCH[Orchestrator<br/>Port 8003<br/>Agent Lifecycle Management]
        HUMAN[Human Proxy<br/>Port 8004<br/>WebSocket Server]
        RAG[RAG Service<br/>Port 8002<br/>Document Retrieval]
        EMB[Embedding Service<br/>Port 8001<br/>Text Vectorization]
    end

    subgraph "Data Layer"
        PG[(PostgreSQL<br/>Agent Metadata)]
        REDIS[(Redis<br/>Cache & State)]
        RABBIT[RabbitMQ<br/>Message Broker]
        QDRANT[(Qdrant<br/>Vector DB)]
    end

    subgraph "Monitoring"
        PROM[Prometheus<br/>Port 9090]
        GRAF[Grafana<br/>Port 3001]
    end

    subgraph "External Services"
        ANTHROPIC[Anthropic API<br/>Claude Models]
        OPENAI[OpenAI API<br/>GPT Models]
    end

    UI -->|HTTP/WS| GATEWAY
    UI -->|WebSocket| HUMAN
    API_CLIENT -->|REST API| GATEWAY
    
    GATEWAY -->|Task Requests| ORCH
    GATEWAY -->|RAG Queries| RAG
    
    ORCH -->|Agent State| PG
    ORCH -->|Cache| REDIS
    ORCH -->|Messages| RABBIT
    ORCH -->|LLM Calls| ANTHROPIC
    ORCH -->|LLM Calls| OPENAI
    
    HUMAN -->|Approvals| REDIS
    HUMAN -->|Agent State| PG
    HUMAN -->|Messages| RABBIT
    
    RAG -->|Embeddings| EMB
    RAG -->|Vector Search| QDRANT
    RAG -->|Metadata| PG
    
    EMB -->|Embeddings| QDRANT
    
    ORCH -.->|Metrics| PROM
    RAG -.->|Metrics| PROM
    HUMAN -.->|Metrics| PROM
    PROM -->|Visualization| GRAF

    style UI fill:#667eea,stroke:#333,stroke-width:2px,color:#fff
    style GATEWAY fill:#764ba2,stroke:#333,stroke-width:2px,color:#fff
    style ORCH fill:#f59e0b,stroke:#333,stroke-width:2px
    style HUMAN fill:#22c55e,stroke:#333,stroke-width:2px
    style RAG fill:#3b82f6,stroke:#333,stroke-width:2px,color:#fff
```

## Поток данных

### 1. Создание задачи

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant Gateway
    participant Orchestrator
    participant Agent
    participant LLM
    
    User->>UI: Create Task
    UI->>Gateway: POST /api/tasks
    Gateway->>Orchestrator: Forward Request
    
    Orchestrator->>Orchestrator: Check Agent Pool
    
    alt Agent Exists
        Orchestrator->>Agent: Reuse Existing
    else No Agent
        Orchestrator->>Agent: Create New from Template
    end
    
    Orchestrator->>Agent: Assign Task
    Agent->>LLM: API Call
    LLM-->>Agent: Response
    Agent-->>Orchestrator: Result
    Orchestrator-->>Gateway: Task Complete
    Gateway-->>UI: Display Result
    UI-->>User: Show Response
```

### 2. Human-in-the-Loop Approval

```mermaid
sequenceDiagram
    participant Agent
    participant Orchestrator
    participant HumanProxy
    participant UI
    participant Operator
    
    Agent->>Orchestrator: Request Approval
    Orchestrator->>HumanProxy: Approval Request
    HumanProxy->>UI: WebSocket Push
    UI->>Operator: Show Approval Dialog
    
    Operator->>UI: Approve/Reject
    UI->>HumanProxy: WebSocket Response
    HumanProxy->>Orchestrator: Approval Result
    Orchestrator->>Agent: Continue/Stop
    
    alt Approved
        Agent->>Agent: Execute Action
    else Rejected
        Agent->>Agent: Skip Action
    end
```

### 3. Конкурентное выполнение

```mermaid
sequenceDiagram
    participant User
    participant Orchestrator
    participant Agent1
    participant Agent2
    participant Agent3
    participant Evaluator
    
    User->>Orchestrator: Concurrent Task Request
    
    par Parallel Execution
        Orchestrator->>Agent1: Execute
        Orchestrator->>Agent2: Execute
        Orchestrator->>Agent3: Execute
    end
    
    Agent1-->>Orchestrator: Result 1
    Agent2-->>Orchestrator: Result 2
    Agent3-->>Orchestrator: Result 3
    
    Orchestrator->>Evaluator: Evaluate Results
    Evaluator->>Evaluator: Compare & Score
    Evaluator-->>Orchestrator: Best Result
    Orchestrator-->>User: Final Answer
```

### 4. RAG Workflow

```mermaid
sequenceDiagram
    participant User
    participant RAGAgent
    participant RAGService
    participant Embedding
    participant Qdrant
    participant LLM
    
    User->>RAGAgent: Query
    RAGAgent->>RAGService: Search Request
    
    RAGService->>Embedding: Vectorize Query
    Embedding-->>RAGService: Query Vector
    
    RAGService->>Qdrant: Vector Search
    Qdrant-->>RAGService: Top-K Documents
    
    RAGService->>RAGService: Format Context
    RAGService-->>RAGAgent: Retrieved Docs
    
    RAGAgent->>LLM: Generate with Context
    LLM-->>RAGAgent: Answer
    RAGAgent-->>User: Response + Citations
```

## Компоненты системы

### Orchestrator Service

**Ответственность:**
- Управление жизненным циклом агентов
- Создание агентов из шаблонов
- Координация задач
- Конкурентное выполнение
- Cleanup idle агентов

**Ключевые функции:**
```python
- get_or_create_agent()    # Lazy creation
- execute_task()           # Single task
- execute_concurrent()     # Multi-agent task
- cleanup_idle_agents()    # Resource management
```

### Human Proxy Service

**Ответственность:**
- WebSocket соединения с операторами
- Approval workflow
- Message routing между агентами и людьми
- Timeout handling

**Ключевые функции:**
```python
- request_approval()       # Async approval
- send_message_to_human()  # Agent → Human
- broadcast()              # To all operators
```

### RAG Service

**Ответственность:**
- Document indexing
- Retrieval
- Context formatting
- Integration с Qdrant

**Ключевые функции:**
```python
- index_documents()        # Bulk indexing
- search()                 # Vector search
- hybrid_search()          # Vector + BM25
```

### Embedding Service

**Ответственность:**
- Text vectorization
- Batch processing
- Model management

**Модели:**
- BAAI/bge-large-en-v1.5 (default)
- Configurable via env

### API Gateway

**Ответственность:**
- Единая точка входа
- Request routing
- CORS handling
- Error handling

## Data Stores

### PostgreSQL

**Схема:**
```sql
-- Agent instances
CREATE TABLE agents (
    id UUID PRIMARY KEY,
    name VARCHAR(255),
    template_name VARCHAR(255),
    status VARCHAR(50),
    created_at TIMESTAMP,
    last_active_at TIMESTAMP,
    config JSONB
);

-- Tasks
CREATE TABLE tasks (
    task_id VARCHAR(255) PRIMARY KEY,
    agent_id UUID REFERENCES agents(id),
    input JSONB,
    result JSONB,
    status VARCHAR(50),
    started_at TIMESTAMP,
    completed_at TIMESTAMP
);

-- Templates (if needed for persistence)
CREATE TABLE agent_templates (
    name VARCHAR(255) PRIMARY KEY,
    definition JSONB,
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);
```

### Redis

**Ключи:**
```
# Agent state
agent:{agent_id}:state

# Task tracking
task:{task_id}:status
task:{task_id}:result

# Approvals
approval:{request_id}:pending

# Cache
rag:cache:{query_hash}
```

### Qdrant

**Collections:**
```
- documentation     # Internal docs
- knowledge_base    # General knowledge
- custom_*          # User collections
```

## Масштабирование

### Горизонтальное

**Можно масштабировать:**
- Orchestrator (с координацией через Redis)
- RAG Service
- Embedding Service
- API Gateway

**Stateful (сложнее):**
- Human Proxy (нужен WebSocket load balancer)

### Вертикальное

**CPU-intensive:**
- Embedding Service
- Orchestrator (при многих агентах)

**Memory-intensive:**
- Qdrant
- Redis
- Agents с большим контекстом

## Безопасность

### Current (MVP)

```
┌─────────────────────────────────────┐
│  Environment Variables (.env)       │
│  - API Keys                         │
│  - Database Passwords               │
└─────────────────────────────────────┘
           │
           ↓
┌─────────────────────────────────────┐
│  Docker Secrets (compose)           │
└─────────────────────────────────────┘
           │
           ↓
┌─────────────────────────────────────┐
│  Isolated Docker Network            │
└─────────────────────────────────────┘
```

### Production (TODO)

```
┌─────────────────────────────────────┐
│  HashiCorp Vault                    │
│  - Dynamic Secrets                  │
│  - Rotation                         │
└─────────────────────────────────────┘
           │
           ↓
┌─────────────────────────────────────┐
│  mTLS между сервисами               │
└─────────────────────────────────────┘
           │
           ↓
┌─────────────────────────────────────┐
│  RBAC + OAuth2                      │
└─────────────────────────────────────┘
```

## Мониторинг

### Метрики (Prometheus)

```python
# Agent metrics
agent_instances_total
agent_tasks_total
agent_tasks_duration_seconds
agent_errors_total

# RAG metrics
rag_searches_total
rag_retrieval_latency_seconds
rag_cache_hit_rate

# System metrics
http_requests_total
http_request_duration_seconds
```

### Алерты (для production)

- Agent failures > threshold
- High latency
- Memory/CPU usage
- Database connection issues

## Deployment Scenarios

### Development (Current)

```bash
kubectl (Kubernetes) up
```

### Production (Future)

```yaml
# Kubernetes
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orchestrator
spec:
  replicas: 3
  # ... HPA, resources, etc.
```

## Network Architecture

```
┌─────────────────────────────────────────────┐
│         Internet                            │
└──────────────────┬──────────────────────────┘
                   │
                   ↓
         ┌─────────────────┐
         │  Load Balancer  │ (future)
         └────────┬────────┘
                  │
      ┌───────────┴──────────┐
      │                      │
┌─────▼──────┐      ┌───────▼──────┐
│ API Gateway│      │   Web UI     │
└─────┬──────┘      └──────────────┘
      │
      │  Internal Network (agent-network)
      │
      ├──────┬──────┬──────┬──────┐
      │      │      │      │      │
   ┌──▼──┐┌─▼──┐┌─▼──┐┌─▼──┐┌──▼──┐
   │Orch ││RAG ││EMB ││Human││DBs  │
   └─────┘└────┘└────┘└─────┘└─────┘
```

## Агентная архитектура

### Системные агенты (Always Running)

```
┌─────────────────────────────────────┐
│         Orchestrator                │
│  - Координация                      │
│  - Task routing                     │
└────────┬─────────────┬──────────────┘
         │             │
    ┌────▼───┐    ┌───▼─────┐
    │ Human  │    │  Agent  │
    │ Proxy  │    │Generator│
    └────────┘    └─────────┘
```

### On-Demand агенты

```
Template Pool           Active Instances
┌───────────┐          ┌──────────────┐
│ Research  │ -------> │ research-a3f │
│ Template  │          │ research-b7e │
└───────────┘          └──────────────┘

┌───────────┐          ┌──────────────┐
│   Code    │ -------> │  code-x91    │
│ Template  │          └──────────────┘
└───────────┘

┌───────────┐          (not created yet)
│    RAG    │
│ Template  │
└───────────┘
```

## Заключение

Система спроектирована с учетом:
- ✅ Модульности (каждый сервис независим)
- ✅ Масштабируемости (horizontal scaling готов)
- ✅ Отказоустойчивости (health checks, retries)
- ✅ Мониторинга (Prometheus интеграция)
- ✅ Безопасности (изолированные сети)

**MVP готов к использованию и дальнейшему развитию!**
