# Conftest.py Updates - Task 18.6

## Summary

Updated `tests/conftest.py` to provide comprehensive fixtures for integration testing with Podman/Docker Compose services.

## Changes Made

### 1. Database Fixtures

#### `postgres_connection`
- Provides async PostgreSQL connection
- Auto-creates test schema (agents, tasks, documents tables)
- Auto-cleanup of test data (records with IDs starting with "test_")
- Properly closes connection after tests

#### `redis_client`
- Provides async Redis client
- Auto-cleanup of test keys (keys matching "test_*" pattern)
- Properly closes connection after tests

### 2. Message Broker Fixtures

#### `rabbitmq_connection`
- Provides RabbitMQ connection and channel
- Creates standard test queues:
  - agent_tasks
  - agent_results
  - human_proxy_requests
  - human_proxy_responses
- Purges queues after tests
- Properly closes connection and channel

### 3. Vector Database Fixtures

#### `qdrant_client`
- Provides Qdrant client for vector search
- Tracks test collections (those starting with "test_")
- Auto-deletes test collections after tests

### 4. Test Data Fixtures

#### `test_agent_template`
- Provides standard agent template dictionary
- Consistent test data across tests

#### `test_task_data`
- Provides standard task data dictionary
- Consistent test data across tests

### 5. Utility Fixtures

#### `mock_env_vars`
- Sets mock environment variables for tests
- Provides safe defaults for:
  - ANTHROPIC_API_KEY
  - OPENAI_API_KEY
  - POSTGRES_PASSWORD
  - RABBITMQ_PASSWORD
  - CORS_ORIGINS
  - LOG_LEVEL
  - MAX_CONCURRENT_AGENTS

#### `cleanup_test_data` (autouse)
- Automatically runs for every test
- Ensures clean state before and after tests
- Hook for global cleanup if needed

## Existing Fixtures (Preserved)

- `temp_dir`: Creates temporary directory for test files
- `sample_template_yaml`: Provides sample YAML template content
- `compose_command`: Determines podman-compose vs docker-compose
- `compose_project_name`: Generates unique project name for test isolation
- `integration_services`: Starts/stops services for integration tests
- `event_loop`: Creates event loop for async tests

## Requirements Addressed

✅ **Fixtures для запуска podman-compose**
- `compose_command` and `integration_services` handle service orchestration

✅ **Fixtures для тестовой БД**
- `postgres_connection` provides PostgreSQL with schema initialization

✅ **Fixtures для RabbitMQ**
- `rabbitmq_connection` provides connection with queue management

✅ **Fixtures для Qdrant**
- `qdrant_client` provides vector database client

✅ **Cleanup после тестов**
- All fixtures implement proper cleanup
- Auto-cleanup of test data by ID prefix
- Proper resource disposal (connections, clients)

## Usage Examples

### Basic Integration Test
```python
@pytest.mark.integration
@pytest.mark.asyncio
async def test_agent_creation(integration_services, postgres_connection):
    # Services are running, database is ready
    await postgres_connection.execute(
        "INSERT INTO agents (agent_id, name) VALUES ($1, $2)",
        "test_agent_1", "Test Agent"
    )
    # Cleanup happens automatically
```

### Using Multiple Services
```python
@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_workflow(
    integration_services,
    postgres_connection,
    redis_client,
    rabbitmq_connection
):
    # All services available
    # Test complex workflows
    pass
```

### Using Test Data
```python
def test_template_validation(test_agent_template):
    assert test_agent_template["name"] == "test_agent"
    assert test_agent_template["model"] == "claude-sonnet-4-20250514"
```

## Testing the Fixtures

### Verify fixtures are available:
```bash
pytest --fixtures tests/conftest.py | grep -E "postgres_connection|redis_client|rabbitmq_connection|qdrant_client"
```

### Run integration tests:
```bash
./scripts/run-integration-tests.sh
```

### Run specific test:
```bash
pytest tests/integration/test_agent_creation.py -v -m integration
```

## Documentation

Created `tests/FIXTURES.md` with comprehensive documentation including:
- Detailed description of each fixture
- Usage examples
- Best practices
- Troubleshooting guide
- Instructions for adding new fixtures

## Benefits

1. **Consistency**: All tests use the same fixtures with consistent behavior
2. **Isolation**: Each test gets clean state, no interference between tests
3. **Cleanup**: Automatic cleanup prevents test pollution
4. **Reusability**: Fixtures can be combined and reused across tests
5. **Maintainability**: Centralized fixture management in conftest.py
6. **Documentation**: Clear documentation for developers

## Validation

✅ All fixtures import successfully
✅ No syntax errors in conftest.py
✅ Pytest can discover all fixtures
✅ Integration tests can collect successfully
✅ Fixtures follow pytest best practices

## Next Steps

1. Run integration tests with services running
2. Verify all fixtures work correctly with real services
3. Add more fixtures as needed for specific test scenarios
4. Update integration tests to use new fixtures where applicable

## Requirements Validation

Task 18.6 requirements:
- ✅ Добавить fixtures для интеграционных тестов
- ✅ Fixtures для запуска podman-compose
- ✅ Fixtures для тестовой БД, RabbitMQ, Qdrant
- ✅ Cleanup после тестов
- ✅ Requirements: 10.1-10.5

All requirements have been successfully implemented.
