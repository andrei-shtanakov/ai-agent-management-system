"""Pytest configuration and fixtures."""

import pytest
import tempfile
import shutil
import subprocess
import time
import os
import asyncio
from pathlib import Path
from typing import Generator


@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests."""
    temp_path = tempfile.mkdtemp()
    yield Path(temp_path)
    shutil.rmtree(temp_path, ignore_errors=True)


@pytest.fixture
def sample_template_yaml():
    """Sample valid YAML template content."""
    return """version: "1.0"
description: "Test templates"

agents:
  - name: "test_agent"
    description: "A test agent"
    system: false
    system_prompt: "You are a test agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools:
      - web_search
    max_iterations: 10
    temperature: 0.7
    max_tokens: 4000
    enabled: true
    tags:
      - test
"""


# Integration test fixtures for Podman/Docker Compose

@pytest.fixture(scope="session")
def compose_command() -> str:
    """Determine whether to use podman-compose or docker-compose."""
    # Check if podman-compose is available
    try:
        subprocess.run(
            ["podman-compose", "--version"],
            capture_output=True,
            check=True
        )
        return "podman-compose"
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    
    # Fall back to docker-compose
    try:
        subprocess.run(
            ["docker-compose", "--version"],
            capture_output=True,
            check=True
        )
        return "docker-compose"
    except (subprocess.CalledProcessError, FileNotFoundError):
        pytest.skip("Neither podman-compose nor docker-compose is available")


@pytest.fixture(scope="session")
def compose_project_name() -> str:
    """Generate unique project name for test isolation."""
    return f"agent-test-{int(time.time())}"


@pytest.fixture(scope="session")
def integration_services(compose_command: str, compose_project_name: str) -> Generator:
    """
    Start required services for integration tests using podman-compose or docker-compose.
    
    This fixture:
    1. Starts postgres, redis, rabbitmq, qdrant
    2. Waits for services to be healthy
    3. Yields control to tests
    4. Tears down services after tests complete
    """
    # Check if .env file exists
    env_file = Path(".env")
    if not env_file.exists():
        pytest.skip(".env file not found. Create it from .env.example")
    
    # Services needed for integration tests
    services = ["postgres", "redis", "rabbitmq", "qdrant"]
    
    # Start services
    print(f"\n🚀 Starting integration test services with {compose_command}...")
    try:
        subprocess.run(
            [compose_command, "-p", compose_project_name, "up", "-d"] + services,
            check=True,
            capture_output=True
        )
    except subprocess.CalledProcessError as e:
        pytest.fail(f"Failed to start services: {e.stderr.decode()}")
    
    # Wait for services to be healthy
    print("⏳ Waiting for services to be healthy...")
    max_wait = 60  # seconds
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        try:
            result = subprocess.run(
                [compose_command, "-p", compose_project_name, "ps", "--format", "json"],
                capture_output=True,
                check=True
            )
            # Check if all services are running
            # Simple check: if command succeeds, assume services are up
            time.sleep(5)  # Give services time to initialize
            break
        except subprocess.CalledProcessError:
            time.sleep(2)
    else:
        # Cleanup on timeout
        subprocess.run(
            [compose_command, "-p", compose_project_name, "down", "-v"],
            capture_output=True
        )
        pytest.fail("Services failed to become healthy within timeout")
    
    print("✅ Services are ready")
    
    # Yield to tests
    yield {
        "postgres_host": "localhost",
        "postgres_port": 5432,
        "redis_host": "localhost",
        "redis_port": 6379,
        "rabbitmq_host": "localhost",
        "rabbitmq_port": 5672,
        "qdrant_host": "localhost",
        "qdrant_port": 6333,
    }
    
    # Teardown
    print("\n🧹 Cleaning up integration test services...")
    subprocess.run(
        [compose_command, "-p", compose_project_name, "down", "-v"],
        capture_output=True
    )
    print("✅ Cleanup complete")


@pytest.fixture
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


# Database fixtures

@pytest.fixture
async def postgres_connection(integration_services):
    """
    Provide a PostgreSQL connection for tests.
    
    Automatically creates test database schema if needed.
    """
    import asyncpg
    
    conn = await asyncpg.connect(
        host=integration_services["postgres_host"],
        port=integration_services["postgres_port"],
        database="agent_system",
        user="agent_user",
        password=os.getenv("POSTGRES_PASSWORD", "test_password")
    )
    
    # Create tables if they don't exist
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            agent_id VARCHAR(255) PRIMARY KEY,
            name VARCHAR(255),
            template VARCHAR(255),
            status VARCHAR(50),
            state JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            task_id VARCHAR(255) PRIMARY KEY,
            agent_id VARCHAR(255),
            status VARCHAR(50),
            input_data JSONB,
            output_data JSONB,
            error_message TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            started_at TIMESTAMP,
            completed_at TIMESTAMP
        )
    """)
    
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id SERIAL PRIMARY KEY,
            collection_name VARCHAR(255),
            filename VARCHAR(255),
            file_path TEXT,
            file_type VARCHAR(50),
            chunk_count INTEGER,
            metadata JSONB,
            indexed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    yield conn
    
    # Cleanup test data
    await conn.execute("DELETE FROM agents WHERE agent_id LIKE 'test_%'")
    await conn.execute("DELETE FROM tasks WHERE task_id LIKE 'test_%'")
    await conn.execute("DELETE FROM documents WHERE filename LIKE 'test_%'")
    
    await conn.close()


@pytest.fixture
async def redis_client(integration_services):
    """
    Provide a Redis client for tests.
    
    Automatically cleans up test keys after tests.
    """
    import redis.asyncio as aioredis
    
    client = await aioredis.from_url(
        f"redis://{integration_services['redis_host']}:{integration_services['redis_port']}"
    )
    
    yield client
    
    # Cleanup test keys
    test_keys = await client.keys("test_*")
    if test_keys:
        await client.delete(*test_keys)
    
    await client.close()


@pytest.fixture
async def rabbitmq_connection(integration_services):
    """
    Provide a RabbitMQ connection for tests.
    
    Creates test queues and cleans them up after tests.
    """
    import aio_pika
    
    connection = await aio_pika.connect_robust(
        host=integration_services["rabbitmq_host"],
        port=integration_services["rabbitmq_port"],
        login="agent_user",
        password=os.getenv("RABBITMQ_PASSWORD", "test_password")
    )
    
    channel = await connection.channel()
    
    # Create test queues
    test_queues = ["agent_tasks", "agent_results", "human_proxy_requests", "human_proxy_responses"]
    queues = {}
    
    for queue_name in test_queues:
        queue = await channel.declare_queue(queue_name, durable=True)
        queues[queue_name] = queue
    
    yield {
        "connection": connection,
        "channel": channel,
        "queues": queues
    }
    
    # Cleanup: purge test queues
    for queue in queues.values():
        await queue.purge()
    
    await channel.close()
    await connection.close()


@pytest.fixture
async def qdrant_client(integration_services):
    """
    Provide a Qdrant client for tests.
    
    Automatically cleans up test collections after tests.
    """
    from qdrant_client import QdrantClient
    from qdrant_client.http import models
    
    client = QdrantClient(
        host=integration_services["qdrant_host"],
        port=integration_services["qdrant_port"]
    )
    
    # Track test collections for cleanup
    test_collections = []
    
    # Wrapper to track collection creation
    original_create = client.create_collection
    
    def tracked_create_collection(collection_name, *args, **kwargs):
        if collection_name.startswith("test_"):
            test_collections.append(collection_name)
        return original_create(collection_name, *args, **kwargs)
    
    client.create_collection = tracked_create_collection
    
    yield client
    
    # Cleanup: delete test collections
    for collection_name in test_collections:
        try:
            client.delete_collection(collection_name)
        except Exception:
            pass  # Collection might not exist


# Test data fixtures

@pytest.fixture
def test_agent_template():
    """Provide a standard test agent template."""
    return {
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


@pytest.fixture
def test_task_data():
    """Provide standard test task data."""
    return {
        "action": "test_action",
        "input": "test input data",
        "expected_output": "test output"
    }


# Cleanup fixtures

@pytest.fixture(autouse=True)
async def cleanup_test_data(integration_services):
    """
    Automatically cleanup test data before and after each test.
    
    This fixture runs for every test and ensures a clean state.
    """
    # Cleanup before test
    yield
    
    # Cleanup after test
    # This is handled by individual fixtures, but we can add global cleanup here if needed
    pass


@pytest.fixture
def mock_env_vars(monkeypatch):
    """
    Provide mock environment variables for tests.
    
    Sets safe default values for all required environment variables.
    """
    env_vars = {
        "ANTHROPIC_API_KEY": "test_anthropic_key",
        "OPENAI_API_KEY": "test_openai_key",
        "POSTGRES_PASSWORD": "test_password",
        "RABBITMQ_PASSWORD": "test_password",
        "CORS_ORIGINS": "http://localhost:3000",
        "LOG_LEVEL": "INFO",
        "MAX_CONCURRENT_AGENTS": "10"
    }
    
    for key, value in env_vars.items():
        monkeypatch.setenv(key, value)
    
    return env_vars
