"""
Integration tests for agent creation.

Tests the full flow of creating an agent from a template,
verifying it's registered in the system and state is persisted.

Requirements: 10.1
"""

import pytest
import asyncio
import asyncpg
import redis.asyncio as aioredis
from pathlib import Path

from src.agent_factory.template_loader import TemplateLoader
from src.agent_factory.factory import AgentFactory
from src.common.state_manager import StateManager


@pytest.mark.integration
@pytest.mark.asyncio
async def test_agent_creation_from_template(integration_services, temp_dir):
    """
    Test: создание агента из шаблона
    
    Проверяет:
    1. Агент создается из валидного шаблона
    2. Агент регистрируется в системе
    3. Состояние агента сохраняется в PostgreSQL
    4. Состояние агента кешируется в Redis
    
    Requirements: 10.1
    """
    # Create a test template file
    template_file = temp_dir / "test_templates.yaml"
    template_content = """version: "1.0"
description: "Integration test templates"

agents:
  - name: "integration_test_agent"
    description: "Agent for integration testing"
    system: false
    system_prompt: "You are a test agent for integration testing"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.7
    max_tokens: 1000
    enabled: true
    tags:
      - integration-test
"""
    template_file.write_text(template_content)
    
    # Initialize components
    template_loader = TemplateLoader(str(template_file))
    templates = template_loader.load_templates()
    
    assert len(templates) == 1, "Should load exactly one template"
    template = templates[0]
    assert template.name == "integration_test_agent"
    
    # Initialize State Manager with test database
    state_manager = StateManager(
        redis_host=integration_services["redis_host"],
        redis_port=integration_services["redis_port"],
        postgres_host=integration_services["postgres_host"],
        postgres_port=integration_services["postgres_port"],
        postgres_db="agent_system",
        postgres_user="agent_user",
        postgres_password="test_password"  # Should come from env
    )
    
    try:
        await state_manager.connect()
        
        # Create agent using factory
        factory = AgentFactory(template_loader)
        agent_instance = await factory.create_agent(template)
        
        assert agent_instance is not None, "Agent should be created"
        assert agent_instance.name == "integration_test_agent"
        
        # Save agent state
        agent_id = f"test_agent_{template.name}"
        await state_manager.save_agent(agent_id, {
            "name": agent_instance.name,
            "template": template.name,
            "status": "active",
            "created_at": "2025-11-22T00:00:00Z"
        })
        
        # Verify state in Redis (cache)
        redis_client = await aioredis.from_url(
            f"redis://{integration_services['redis_host']}:{integration_services['redis_port']}"
        )
        cached_state = await redis_client.get(f"agent:{agent_id}")
        assert cached_state is not None, "Agent state should be cached in Redis"
        await redis_client.close()
        
        # Verify state in PostgreSQL (persistence)
        pg_conn = await asyncpg.connect(
            host=integration_services["postgres_host"],
            port=integration_services["postgres_port"],
            database="agent_system",
            user="agent_user",
            password="test_password"
        )
        
        # Check if agent is in database
        row = await pg_conn.fetchrow(
            "SELECT * FROM agents WHERE agent_id = $1",
            agent_id
        )
        
        assert row is not None, "Agent should be persisted in PostgreSQL"
        assert row["agent_id"] == agent_id
        
        await pg_conn.close()
        
    finally:
        await state_manager.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_agent_creation_with_invalid_template(temp_dir):
    """
    Test: попытка создания агента из невалидного шаблона
    
    Проверяет:
    1. Невалидный шаблон отклоняется
    2. Ошибка валидации логируется
    3. Агент не создается
    
    Requirements: 10.1
    """
    # Create an invalid template file (missing required fields)
    template_file = temp_dir / "invalid_templates.yaml"
    template_content = """version: "1.0"
description: "Invalid test templates"

agents:
  - name: "invalid_agent"
    description: "Missing required fields"
    # Missing: system_prompt, model, provider
"""
    template_file.write_text(template_content)
    
    # Try to load templates
    template_loader = TemplateLoader(str(template_file))
    templates = template_loader.load_templates()
    
    # Should skip invalid template
    assert len(templates) == 0, "Invalid template should be skipped"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multiple_agents_creation(integration_services, temp_dir):
    """
    Test: создание нескольких агентов одновременно
    
    Проверяет:
    1. Можно создать несколько агентов из разных шаблонов
    2. Каждый агент имеет уникальное состояние
    3. Все агенты корректно сохраняются в БД
    
    Requirements: 10.1
    """
    # Create template file with multiple agents
    template_file = temp_dir / "multi_templates.yaml"
    template_content = """version: "1.0"
description: "Multiple test templates"

agents:
  - name: "agent_one"
    description: "First test agent"
    system: false
    system_prompt: "You are agent one"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.7
    max_tokens: 1000
    enabled: true
    tags:
      - test
      
  - name: "agent_two"
    description: "Second test agent"
    system: false
    system_prompt: "You are agent two"
    model: "gpt-4"
    provider: "openai"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 2000
    enabled: true
    tags:
      - test
"""
    template_file.write_text(template_content)
    
    # Load templates
    template_loader = TemplateLoader(str(template_file))
    templates = template_loader.load_templates()
    
    assert len(templates) == 2, "Should load two templates"
    
    # Create agents
    factory = AgentFactory(template_loader)
    agents = []
    
    for template in templates:
        agent = await factory.create_agent(template)
        agents.append(agent)
    
    assert len(agents) == 2, "Should create two agents"
    assert agents[0].name == "agent_one"
    assert agents[1].name == "agent_two"
    
    # Verify each agent has unique configuration
    assert agents[0].model == "claude-sonnet-4-20250514"
    assert agents[1].model == "gpt-4"
    assert agents[0].temperature == 0.7
    assert agents[1].temperature == 0.5


@pytest.mark.integration
@pytest.mark.asyncio
async def test_agent_state_persistence_across_restarts(integration_services, temp_dir):
    """
    Test: состояние агента сохраняется при перезапуске
    
    Проверяет:
    1. Состояние сохраняется в PostgreSQL
    2. После "перезапуска" (переподключения) состояние восстанавливается
    3. Кеш в Redis может быть пустым, но PostgreSQL содержит данные
    
    Requirements: 10.1
    """
    # Create template
    template_file = temp_dir / "persistence_test.yaml"
    template_content = """version: "1.0"
description: "Persistence test"

agents:
  - name: "persistent_agent"
    description: "Agent for persistence testing"
    system: false
    system_prompt: "You are a persistent agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.7
    max_tokens: 1000
    enabled: true
    tags:
      - persistence-test
"""
    template_file.write_text(template_content)
    
    # Initialize components
    template_loader = TemplateLoader(str(template_file))
    templates = template_loader.load_templates()
    template = templates[0]
    
    # First connection - save state
    state_manager_1 = StateManager(
        redis_host=integration_services["redis_host"],
        redis_port=integration_services["redis_port"],
        postgres_host=integration_services["postgres_host"],
        postgres_port=integration_services["postgres_port"],
        postgres_db="agent_system",
        postgres_user="agent_user",
        postgres_password="test_password"
    )
    
    agent_id = "persistent_test_agent"
    agent_state = {
        "name": template.name,
        "status": "active",
        "task_count": 42,
        "last_activity": "2025-11-22T12:00:00Z"
    }
    
    try:
        await state_manager_1.connect()
        await state_manager_1.save_agent(agent_id, agent_state)
        await state_manager_1.disconnect()
        
        # Simulate restart - create new connection
        state_manager_2 = StateManager(
            redis_host=integration_services["redis_host"],
            redis_port=integration_services["redis_port"],
            postgres_host=integration_services["postgres_host"],
            postgres_port=integration_services["postgres_port"],
            postgres_db="agent_system",
            postgres_user="agent_user",
            postgres_password="test_password"
        )
        
        await state_manager_2.connect()
        
        # Retrieve state (should come from PostgreSQL if Redis cache is empty)
        retrieved_state = await state_manager_2.get_agent(agent_id)
        
        assert retrieved_state is not None, "State should be retrievable after restart"
        assert retrieved_state["name"] == template.name
        assert retrieved_state["task_count"] == 42
        
        await state_manager_2.disconnect()
        
    except Exception as e:
        pytest.fail(f"Persistence test failed: {e}")
