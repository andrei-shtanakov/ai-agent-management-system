# Common Components

This directory contains shared components used across the AI Agent Management System.

## Message Broker

The `MessageBroker` class provides RabbitMQ integration for asynchronous task communication between services.

### Features

- **Connection Management**: Robust connection with automatic retry logic (exponential backoff)
- **Queue Management**: Create and manage RabbitMQ queues
- **Task Execution**: Send tasks and wait for results with correlation ID tracking
- **Timeout Handling**: Configurable timeouts for task execution
- **Error Handling**: Comprehensive error handling with custom exceptions

### Usage

```python
from src.common.message_broker import MessageBroker

# Initialize
broker = MessageBroker(
    host="localhost",
    port=5672,
    user="guest",
    password="guest",
)

# Connect
await broker.connect()

# Create queues
await broker.create_queues([
    "agent_tasks",
    "agent_results",
])

# Send task and wait for result
result = await broker.send_task(
    agent_id="research-agent",
    task_id="task-123",
    input_data={"query": "What is AI?"},
    timeout_seconds=300,
)

# Clean up
await broker.close()
```

### Context Manager Support

```python
async with MessageBroker(host="localhost") as broker:
    await broker.create_queues(["agent_tasks"])
    result = await broker.send_task(
        agent_id="agent-1",
        task_id="task-1",
        input_data={"data": "value"},
    )
```

### Error Handling

The Message Broker raises specific exceptions:

- `ConnectionError`: When connection to RabbitMQ fails
- `TimeoutError`: When task execution exceeds timeout
- `MessageBrokerError`: Base exception for other errors

### Retry Logic

Connection attempts use exponential backoff:
- Initial delay: 1 second
- Maximum delay: 30 seconds
- Maximum attempts: 5

### Architecture

```
┌─────────────┐                    ┌─────────────┐
│ Orchestrator│                    │   Agent     │
└──────┬──────┘                    └──────┬──────┘
       │                                  │
       │ 1. send_task()                   │
       ├──────────────────────────────────>
       │    (agent_tasks queue)           │
       │                                  │
       │                           2. Process task
       │                                  │
       │ 3. Result                        │
       <──────────────────────────────────┤
       │    (agent_results queue)         │
       │    (correlation_id match)        │
```

### Queue Structure

- **agent_tasks**: Incoming tasks for agents
- **agent_results**: Results from completed tasks
- **human_proxy_requests**: Requests requiring human approval
- **human_proxy_responses**: Human operator responses

### Configuration

Environment variables:
- `RABBITMQ_HOST`: RabbitMQ host (default: localhost)
- `RABBITMQ_PORT`: RabbitMQ port (default: 5672)
- `RABBITMQ_USER`: RabbitMQ username (default: guest)
- `RABBITMQ_PASSWORD`: RabbitMQ password (default: guest)

### Testing

Run tests:
```bash
pytest tests/test_message_broker_basic.py -v
```

### Implementation Details

- Uses `aio-pika` for async RabbitMQ communication
- Implements correlation ID pattern for request-response matching
- Background consumer task for receiving results
- Durable queues (survive broker restart)
- Persistent messages (survive broker restart)
- QoS prefetch: 1 message at a time

### Future Enhancements

- Dead letter queues for failed tasks
- Message priority support
- Batch task sending
- Message compression
- Metrics and monitoring integration


## State Manager

The `StateManager` class provides unified state management using Redis for caching and PostgreSQL for persistent storage.

### Features

- **Dual Storage**: Redis for fast caching, PostgreSQL for persistence
- **Automatic Fallback**: Falls back to PostgreSQL if Redis is unavailable
- **Retry Logic**: Exponential backoff for PostgreSQL operations
- **TTL Support**: Configurable time-to-live for cached data
- **Error Handling**: Comprehensive error handling with custom exceptions

### Usage

```python
from src.common.state_manager import StateManager

# Initialize
manager = StateManager(
    redis_host="localhost",
    redis_port=6379,
    postgres_host="localhost",
    postgres_port=5432,
    postgres_db="agents",
    postgres_user="postgres",
    postgres_password="postgres",
)

# Connect
await manager.connect()

# Save agent state
await manager.save_agent(
    agent_id="agent-123",
    agent_data={
        "name": "Research Agent",
        "status": "active",
        "config": {"model": "claude-3"}
    },
    ttl_seconds=3600,  # 1 hour cache
)

# Get agent state (tries Redis first, falls back to PostgreSQL)
agent_data = await manager.get_agent("agent-123")

# Delete agent state
deleted = await manager.delete_agent("agent-123")

# Cache arbitrary results
await manager.cache_result(
    key="search:query123",
    value={"results": [...]},
    ttl_seconds=300,  # 5 minutes
)

# Get cached result
cached = await manager.get_cached("search:query123")

# Invalidate cache
await manager.invalidate_cache("search:query123")

# Clean up
await manager.close()
```

### Context Manager Support

```python
async with StateManager(redis_host="localhost") as manager:
    await manager.save_agent("agent-1", {"state": "data"})
    agent = await manager.get_agent("agent-1")
```

### Error Handling

The State Manager raises specific exceptions:

- `ConnectionError`: When connection to PostgreSQL fails (Redis failure is non-fatal)
- `SerializationError`: When data cannot be serialized/deserialized
- `StateManagerError`: Base exception for other errors

### Retry Logic

PostgreSQL operations use exponential backoff:
- Initial delay: 1 second
- Maximum delay: 10 seconds
- Maximum attempts: 3

### Architecture

```
┌─────────────────────────────────────────┐
│           State Manager                 │
├─────────────────────────────────────────┤
│                                         │
│  ┌──────────┐         ┌──────────┐    │
│  │  Redis   │         │PostgreSQL│    │
│  │  (Cache) │         │(Persist) │    │
│  └────┬─────┘         └────┬─────┘    │
│       │                    │           │
│       │ 1. Try cache       │           │
│       │ 2. Cache miss      │           │
│       │                    │           │
│       │              3. Fetch from DB  │
│       │                    │           │
│       │ 4. Repopulate      │           │
│       │    cache           │           │
└───────┴────────────────────┴───────────┘
```

### Storage Strategy

**Agent State:**
- Redis: Cached with 1-hour TTL
- PostgreSQL: Persistent storage in `agent_states` table

**Cache Results:**
- Redis only: Configurable TTL (default: 5 minutes)
- Used for temporary data like search results, API responses

### Database Schema

```sql
CREATE TABLE agent_states (
    agent_id VARCHAR(255) PRIMARY KEY,
    state_data JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

### Configuration

Environment variables:
- `REDIS_HOST`: Redis host (default: localhost)
- `REDIS_PORT`: Redis port (default: 6379)
- `REDIS_PASSWORD`: Redis password (optional)
- `POSTGRES_HOST`: PostgreSQL host (default: localhost)
- `POSTGRES_PORT`: PostgreSQL port (default: 5432)
- `POSTGRES_DB`: Database name (default: agents)
- `POSTGRES_USER`: Database user (default: postgres)
- `POSTGRES_PASSWORD`: Database password (default: postgres)

### Testing

Run tests:
```bash
pytest tests/test_state_manager_basic.py -v
```

### Implementation Details

- Uses `redis.asyncio` for async Redis operations
- Uses `asyncpg` for async PostgreSQL operations
- Connection pooling for PostgreSQL (2-10 connections)
- JSON serialization for all data
- Graceful degradation when Redis is unavailable
- Automatic cache repopulation on PostgreSQL reads

### Redis Key Patterns

- `agent:{agent_id}`: Agent state cache
- Custom keys for `cache_result()` operations

### Performance Characteristics

- **Agent reads**: ~1ms (Redis hit), ~10-50ms (PostgreSQL fallback)
- **Agent writes**: ~5-20ms (both Redis and PostgreSQL)
- **Cache reads**: ~1ms (Redis)
- **Cache writes**: ~1-2ms (Redis)

### Future Enhancements

- Cache warming strategies
- Batch operations for multiple agents
- Cache invalidation patterns
- Distributed locking for concurrent updates
- Metrics and monitoring integration
- Support for other storage backends
