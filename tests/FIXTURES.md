# Test Fixtures Documentation

This document describes the pytest fixtures available for integration testing.

## Service Fixtures

### `integration_services` (session scope)

Starts all required services for integration tests using podman-compose or docker-compose.

**Services started:**
- PostgreSQL (port 5432)
- Redis (port 6379)
- RabbitMQ (port 5672)
- Qdrant (port 6333)

**Returns:** Dictionary with service connection details
```python
{
    "postgres_host": "localhost",
    "postgres_port": 5432,
    "redis_host": "localhost",
    "redis_port": 6379,
    "rabbitmq_host": "localhost",
    "rabbitmq_port": 5672,
    "qdrant_host": "localhost",
    "qdrant_port": 6333,
}
```

**Usage:**
```python
@pytest.mark.integration
@pytest.mark.asyncio
async def test_my_feature(integration_services):
    host = integration_services["postgres_host"]
    port = integration_services["postgres_port"]
    # ... use services
```

**Cleanup:** Automatically tears down services after all tests complete.

---

## Database Fixtures

### `postgres_connection`

Provides an asyncpg connection to PostgreSQL with test schema initialized.

**Features:**
- Automatically creates required tables (agents, tasks, documents)
- Cleans up test data after each test
- Deletes all records with IDs starting with "test_"

**Usage:**
```python
@pytest.mark.asyncio
async def test_database_operation(postgres_connection):
    await postgres_connection.execute(
        "INSERT INTO agents (agent_id, name) VALUES ($1, $2)",
        "test_agent_1", "Test Agent"
    )
    # ... test logic
    # Cleanup happens automatically
```

### `redis_client`

Provides a Redis async client for caching tests.

**Features:**
- Automatically cleans up test keys after each test
- Deletes all keys matching "test_*" pattern

**Usage:**
```python
@pytest.mark.asyncio
async def test_caching(redis_client):
    await redis_client.set("test_key", "test_value")
    value = await redis_client.get("test_key")
    assert value == b"test_value"
    # Cleanup happens automatically
```

---

## Message Broker Fixtures

### `rabbitmq_connection`

Provides a RabbitMQ connection with test queues created.

**Features:**
- Creates standard test queues: agent_tasks, agent_results, human_proxy_requests, human_proxy_responses
- Purges queues after each test
- Provides both connection and channel objects

**Returns:** Dictionary with:
```python
{
    "connection": aio_pika.Connection,
    "channel": aio_pika.Channel,
    "queues": {
        "agent_tasks": Queue,
        "agent_results": Queue,
        ...
    }
}
```

**Usage:**
```python
@pytest.mark.asyncio
async def test_message_broker(rabbitmq_connection):
    channel = rabbitmq_connection["channel"]
    queue = rabbitmq_connection["queues"]["agent_tasks"]
    
    await channel.default_exchange.publish(
        aio_pika.Message(body=b"test message"),
        routing_key="agent_tasks"
    )
    # ... test logic
    # Queues are purged automatically
```

---

## Vector Database Fixtures

### `qdrant_client`

Provides a Qdrant client for vector search tests.

**Features:**
- Tracks test collections (those starting with "test_")
- Automatically deletes test collections after tests

**Usage:**
```python
@pytest.mark.asyncio
async def test_vector_search(qdrant_client):
    qdrant_client.create_collection(
        collection_name="test_my_collection",
        vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE)
    )
    # ... test logic
    # Collection is deleted automatically
```

---

## Test Data Fixtures

### `test_agent_template`

Provides a standard test agent template dictionary.

**Returns:**
```python
{
    "name": "test_agent",
    "description": "A test agent for integration tests",
    "system": False,
    "system_prompt": "You are a test agent",
    "model": "claude-sonnet-4-20250514",
    "provider": "anthropic",
    "tools": [],
    "max_iterations": 5,
    "temperature": 0.7,
    "max_tokens": 1000,
    "enabled": True,
    "tags": ["test"]
}
```

**Usage:**
```python
def test_template_loading(test_agent_template):
    assert test_agent_template["name"] == "test_agent"
    assert test_agent_template["model"] == "claude-sonnet-4-20250514"
```

### `test_task_data`

Provides standard test task data.

**Returns:**
```python
{
    "action": "test_action",
    "input": "test input data",
    "expected_output": "test output"
}
```

---

## Utility Fixtures

### `temp_dir`

Creates a temporary directory for test files.

**Features:**
- Automatically cleaned up after test
- Returns a Path object

**Usage:**
```python
def test_file_operations(temp_dir):
    test_file = temp_dir / "test.txt"
    test_file.write_text("test content")
    assert test_file.exists()
    # Directory is deleted automatically
```

### `sample_template_yaml`

Provides sample YAML template content as a string.

**Usage:**
```python
def test_yaml_parsing(sample_template_yaml, temp_dir):
    template_file = temp_dir / "templates.yaml"
    template_file.write_text(sample_template_yaml)
    # ... test YAML parsing
```

### `mock_env_vars`

Sets mock environment variables for tests.

**Variables set:**
- ANTHROPIC_API_KEY
- OPENAI_API_KEY
- POSTGRES_PASSWORD
- RABBITMQ_PASSWORD
- CORS_ORIGINS
- LOG_LEVEL
- MAX_CONCURRENT_AGENTS

**Usage:**
```python
def test_env_config(mock_env_vars):
    import os
    assert os.getenv("ANTHROPIC_API_KEY") == "test_anthropic_key"
```

---

## Automatic Cleanup

### `cleanup_test_data` (autouse)

Automatically runs for every test to ensure clean state.

**Features:**
- Runs before and after each test
- Individual fixtures handle their own cleanup
- Provides a hook for global cleanup if needed

---

## Best Practices

1. **Use descriptive test IDs**: Always prefix test data with "test_" for automatic cleanup
   ```python
   agent_id = "test_agent_123"
   task_id = "test_task_456"
   ```

2. **Leverage async fixtures**: Use `@pytest.mark.asyncio` for async tests
   ```python
   @pytest.mark.asyncio
   async def test_async_operation(postgres_connection):
       await postgres_connection.execute(...)
   ```

3. **Mark integration tests**: Always use `@pytest.mark.integration`
   ```python
   @pytest.mark.integration
   @pytest.mark.asyncio
   async def test_full_workflow(integration_services):
       # ... test logic
   ```

4. **Combine fixtures**: Use multiple fixtures together
   ```python
   @pytest.mark.asyncio
   async def test_complex_scenario(
       integration_services,
       postgres_connection,
       redis_client,
       rabbitmq_connection
   ):
       # ... test logic using all services
   ```

5. **Check service availability**: Integration tests may skip if services aren't running
   ```python
   if not connected:
       pytest.skip("Service not available")
   ```

---

## Running Integration Tests

### With script:
```bash
./scripts/run-integration-tests.sh
```

### Manually:
```bash
# Start services
podman-compose up -d postgres redis rabbitmq qdrant

# Run tests
pytest tests/integration/ -v -m integration

# Cleanup
podman-compose down -v
```

### Run specific test:
```bash
pytest tests/integration/test_agent_creation.py::test_agent_creation_from_template -v
```

### Run with coverage:
```bash
pytest tests/integration/ -v -m integration --cov=src --cov-report=html
```

---

## Troubleshooting

### Services not starting
- Check if ports are already in use: `lsof -i :5432,6379,5672,6333`
- Check podman/docker logs: `podman-compose logs`
- Ensure .env file exists with required variables

### Tests timing out
- Increase timeout in test: `await asyncio.wait_for(..., timeout=30)`
- Check service health: `podman-compose ps`
- Check service logs for errors

### Database connection errors
- Verify PostgreSQL is running: `podman-compose ps postgres`
- Check credentials in .env file
- Ensure database "agent_system" exists

### Cleanup not working
- Manually cleanup: `podman-compose down -v`
- Check for orphaned containers: `podman ps -a`
- Reset test database: Drop and recreate tables

---

## Adding New Fixtures

When adding new fixtures:

1. Add to `tests/conftest.py`
2. Document in this file
3. Follow naming conventions (use descriptive names)
4. Implement proper cleanup
5. Add docstring explaining purpose and usage
6. Consider scope (function, class, module, session)

Example:
```python
@pytest.fixture
async def my_new_fixture(integration_services):
    """
    Provide XYZ for tests.
    
    Features:
    - Does A
    - Does B
    - Cleans up C
    """
    # Setup
    resource = await create_resource()
    
    yield resource
    
    # Cleanup
    await resource.cleanup()
```
