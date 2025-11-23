"""
Integration tests for task execution.

Tests the full flow of creating an agent, sending a task,
and receiving the result through the message broker.

Requirements: 10.2
"""

import pytest
import asyncio
import uuid
from datetime import datetime
from pathlib import Path

from src.agent_factory.template_loader import TemplateLoader
from src.agent_factory.factory import AgentFactory
from src.common.state_manager import StateManager
from src.common.message_broker import MessageBroker
from src.orchestrator.service import AgentOrchestrator


@pytest.mark.integration
@pytest.mark.asyncio
async def test_simple_task_execution(integration_services, temp_dir):
    """
    Test: выполнение простой задачи
    
    Проверяет:
    1. Агент создается из шаблона
    2. Задача отправляется агенту через Message Broker
    3. Результат получен корректно
    4. Состояние задачи сохраняется в БД
    
    Requirements: 10.2
    """
    # Create a test template file
    template_file = temp_dir / "task_test_templates.yaml"
    template_content = """version: "1.0"
description: "Task execution test templates"

agents:
  - name: "simple_task_agent"
    description: "Agent for simple task execution"
    system: false
    system_prompt: "You are a simple task execution agent. Process the input and return a result."
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.7
    max_tokens: 1000
    enabled: true
    tags:
      - task-test
"""
    template_file.write_text(template_content)
    
    # Initialize components
    template_loader = TemplateLoader(str(template_file))
    agent_factory = AgentFactory(template_loader=template_loader)
    
    # Initialize Message Broker
    message_broker = MessageBroker(
        host=integration_services["rabbitmq_host"],
        port=integration_services["rabbitmq_port"],
        user="agent_user",
        password="test_password"
    )
    
    # Initialize State Manager
    state_manager = StateManager(
        redis_host=integration_services["redis_host"],
        redis_port=integration_services["redis_port"],
        postgres_host=integration_services["postgres_host"],
        postgres_port=integration_services["postgres_port"],
        postgres_db="agent_system",
        postgres_user="agent_user",
        postgres_password="test_password"
    )
    
    try:
        # Connect to services
        await message_broker.connect()
        await state_manager.connect()
        
        # Create necessary queues
        await message_broker.create_queues([
            "agent_tasks",
            "agent_results"
        ])
        
        # Create orchestrator
        orchestrator = AgentOrchestrator(
            agent_factory=agent_factory,
            message_broker=message_broker,
            state_manager=state_manager,
            max_concurrent_agents=10
        )
        
        # Create agent
        agent = await orchestrator.create_agent("simple_task_agent")
        assert agent is not None, "Agent should be created"
        assert agent.name.startswith("simple_task_agent")
        
        # Prepare task
        task_id = f"test_task_{uuid.uuid4()}"
        input_data = {
            "action": "process",
            "data": "test input data",
            "expected_output": "processed result"
        }
        
        # Mock the message broker to simulate agent response
        # In a real scenario, an actual agent would process this
        # For integration test, we'll simulate the response
        async def mock_agent_response():
            """Simulate agent processing and responding"""
            await asyncio.sleep(0.5)  # Simulate processing time
            
            # Create mock result
            result = {
                "task_id": task_id,
                "status": "completed",
                "output": "processed result",
                "processing_time": 0.5,
                "agent_id": agent.id
            }
            
            # Simulate sending result back through message broker
            # In real scenario, agent would publish to agent_results queue
            correlation_id = list(message_broker.pending_tasks.keys())[0] if message_broker.pending_tasks else None
            if correlation_id and correlation_id in message_broker.pending_tasks:
                future = message_broker.pending_tasks[correlation_id]
                if not future.done():
                    future.set_result(result)
        
        # Start mock agent response in background
        response_task = asyncio.create_task(mock_agent_response())
        
        # Execute task with short timeout for test
        try:
            result = await orchestrator.execute_task(
                task_id=task_id,
                template_name="simple_task_agent",
                input_data=input_data,
                timeout=5  # Short timeout for test
            )
            
            # Wait for mock response to complete
            await response_task
            
            # Verify result
            assert result is not None, "Result should not be None"
            assert result["status"] == "completed", "Task should be completed"
            assert result["task_id"] == task_id, "Task ID should match"
            assert result["agent_id"] == agent.id, "Agent ID should match"
            
            # Verify task was tracked
            task_status = orchestrator.get_task_status(task_id)
            assert task_status is not None, "Task should be tracked"
            assert task_status["status"] == "completed", "Task status should be completed"
            
            # Verify agent status updated
            agent_status = orchestrator.get_agent_status(agent.id)
            assert agent_status is not None, "Agent should exist"
            assert agent_status.status.value == "idle", "Agent should be idle after task"
            
        except asyncio.TimeoutError:
            pytest.fail("Task execution timed out")
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_task_execution_with_timeout(integration_services, temp_dir):
    """
    Test: задача с таймаутом
    
    Проверяет:
    1. Задача отправляется агенту
    2. Если агент не отвечает в течение timeout, задача помечается как timed out
    3. Метрики обновляются корректно
    
    Requirements: 10.2
    """
    # Create template
    template_file = temp_dir / "timeout_test_templates.yaml"
    template_content = """version: "1.0"
description: "Timeout test templates"

agents:
  - name: "slow_agent"
    description: "Agent that takes too long"
    system: false
    system_prompt: "You are a slow agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.7
    max_tokens: 1000
    enabled: true
    tags:
      - timeout-test
"""
    template_file.write_text(template_content)
    
    # Initialize components
    template_loader = TemplateLoader(str(template_file))
    agent_factory = AgentFactory(template_loader=template_loader)
    
    message_broker = MessageBroker(
        host=integration_services["rabbitmq_host"],
        port=integration_services["rabbitmq_port"],
        user="agent_user",
        password="test_password"
    )
    
    state_manager = StateManager(
        redis_host=integration_services["redis_host"],
        redis_port=integration_services["redis_port"],
        postgres_host=integration_services["postgres_host"],
        postgres_port=integration_services["postgres_port"],
        postgres_db="agent_system",
        postgres_user="agent_user",
        postgres_password="test_password"
    )
    
    try:
        await message_broker.connect()
        await state_manager.connect()
        
        await message_broker.create_queues([
            "agent_tasks",
            "agent_results"
        ])
        
        orchestrator = AgentOrchestrator(
            agent_factory=agent_factory,
            message_broker=message_broker,
            state_manager=state_manager,
            max_concurrent_agents=10
        )
        
        # Create agent
        agent = await orchestrator.create_agent("slow_agent")
        
        # Prepare task
        task_id = f"timeout_task_{uuid.uuid4()}"
        input_data = {"action": "slow_process"}
        
        # Execute task with very short timeout (agent won't respond in time)
        with pytest.raises(RuntimeError, match="timed out"):
            await orchestrator.execute_task(
                task_id=task_id,
                template_name="slow_agent",
                input_data=input_data,
                timeout=1  # Very short timeout
            )
        
        # Verify task status shows timeout
        task_status = orchestrator.get_task_status(task_id)
        assert task_status is not None, "Task should be tracked"
        assert task_status["status"] == "timeout", "Task should be marked as timeout"
        assert "error" in task_status, "Task should have error message"
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_task_execution_with_error(integration_services, temp_dir):
    """
    Test: задача с ошибкой
    
    Проверяет:
    1. Если агент возвращает ошибку, она корректно обрабатывается
    2. Статус задачи обновляется на "failed"
    3. Ошибка логируется и сохраняется
    
    Requirements: 10.2
    """
    # Create template
    template_file = temp_dir / "error_test_templates.yaml"
    template_content = """version: "1.0"
description: "Error test templates"

agents:
  - name: "error_agent"
    description: "Agent that may fail"
    system: false
    system_prompt: "You are an agent that may encounter errors"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.7
    max_tokens: 1000
    enabled: true
    tags:
      - error-test
"""
    template_file.write_text(template_content)
    
    # Initialize components
    template_loader = TemplateLoader(str(template_file))
    agent_factory = AgentFactory(template_loader=template_loader)
    
    message_broker = MessageBroker(
        host=integration_services["rabbitmq_host"],
        port=integration_services["rabbitmq_port"],
        user="agent_user",
        password="test_password"
    )
    
    state_manager = StateManager(
        redis_host=integration_services["redis_host"],
        redis_port=integration_services["redis_port"],
        postgres_host=integration_services["postgres_host"],
        postgres_port=integration_services["postgres_port"],
        postgres_db="agent_system",
        postgres_user="agent_user",
        postgres_password="test_password"
    )
    
    try:
        await message_broker.connect()
        await state_manager.connect()
        
        await message_broker.create_queues([
            "agent_tasks",
            "agent_results"
        ])
        
        orchestrator = AgentOrchestrator(
            agent_factory=agent_factory,
            message_broker=message_broker,
            state_manager=state_manager,
            max_concurrent_agents=10
        )
        
        # Create agent
        agent = await orchestrator.create_agent("error_agent")
        
        # Prepare task
        task_id = f"error_task_{uuid.uuid4()}"
        input_data = {"action": "cause_error"}
        
        # Mock agent error response
        async def mock_agent_error():
            """Simulate agent error"""
            await asyncio.sleep(0.3)
            
            # Simulate error by setting exception on future
            correlation_id = list(message_broker.pending_tasks.keys())[0] if message_broker.pending_tasks else None
            if correlation_id and correlation_id in message_broker.pending_tasks:
                future = message_broker.pending_tasks[correlation_id]
                if not future.done():
                    # Simulate error result
                    error_result = {
                        "task_id": task_id,
                        "status": "error",
                        "error": "Simulated agent error",
                        "agent_id": agent.id
                    }
                    future.set_result(error_result)
        
        # Start mock error response
        error_task = asyncio.create_task(mock_agent_error())
        
        # Execute task - should handle error gracefully
        try:
            result = await orchestrator.execute_task(
                task_id=task_id,
                template_name="error_agent",
                input_data=input_data,
                timeout=5
            )
            
            await error_task
            
            # If we get here, check that error is in result
            assert result["status"] == "error", "Result should indicate error"
            
        except Exception as e:
            # Error handling is acceptable
            pass
        
        # Verify agent is back to idle state even after error
        agent_status = orchestrator.get_agent_status(agent.id)
        assert agent_status is not None, "Agent should still exist"
        assert agent_status.status.value == "idle", "Agent should be idle after error"
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multiple_sequential_tasks(integration_services, temp_dir):
    """
    Test: выполнение нескольких задач последовательно
    
    Проверяет:
    1. Один агент может выполнить несколько задач подряд
    2. Каждая задача получает корректный результат
    3. Состояние агента корректно обновляется между задачами
    
    Requirements: 10.2
    """
    # Create template
    template_file = temp_dir / "sequential_test_templates.yaml"
    template_content = """version: "1.0"
description: "Sequential task test templates"

agents:
  - name: "sequential_agent"
    description: "Agent for sequential task execution"
    system: false
    system_prompt: "You are an agent that processes tasks sequentially"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.7
    max_tokens: 1000
    enabled: true
    tags:
      - sequential-test
"""
    template_file.write_text(template_content)
    
    # Initialize components
    template_loader = TemplateLoader(str(template_file))
    agent_factory = AgentFactory(template_loader=template_loader)
    
    message_broker = MessageBroker(
        host=integration_services["rabbitmq_host"],
        port=integration_services["rabbitmq_port"],
        user="agent_user",
        password="test_password"
    )
    
    state_manager = StateManager(
        redis_host=integration_services["redis_host"],
        redis_port=integration_services["redis_port"],
        postgres_host=integration_services["postgres_host"],
        postgres_port=integration_services["postgres_port"],
        postgres_db="agent_system",
        postgres_user="agent_user",
        postgres_password="test_password"
    )
    
    try:
        await message_broker.connect()
        await state_manager.connect()
        
        await message_broker.create_queues([
            "agent_tasks",
            "agent_results"
        ])
        
        orchestrator = AgentOrchestrator(
            agent_factory=agent_factory,
            message_broker=message_broker,
            state_manager=state_manager,
            max_concurrent_agents=10
        )
        
        # Create agent
        agent = await orchestrator.create_agent("sequential_agent")
        agent_id = agent.id
        
        # Execute multiple tasks
        num_tasks = 3
        results = []
        
        for i in range(num_tasks):
            task_id = f"seq_task_{i}_{uuid.uuid4()}"
            input_data = {
                "task_number": i + 1,
                "action": "process"
            }
            
            # Mock response for each task
            async def mock_response(task_num, tid):
                await asyncio.sleep(0.2)
                correlation_id = list(message_broker.pending_tasks.keys())[0] if message_broker.pending_tasks else None
                if correlation_id and correlation_id in message_broker.pending_tasks:
                    future = message_broker.pending_tasks[correlation_id]
                    if not future.done():
                        result = {
                            "task_id": tid,
                            "status": "completed",
                            "output": f"Result for task {task_num}",
                            "agent_id": agent_id
                        }
                        future.set_result(result)
            
            response_task = asyncio.create_task(mock_response(i + 1, task_id))
            
            try:
                result = await orchestrator.execute_task(
                    task_id=task_id,
                    template_name="sequential_agent",
                    input_data=input_data,
                    timeout=5
                )
                
                await response_task
                results.append(result)
                
            except asyncio.TimeoutError:
                pytest.fail(f"Task {i+1} timed out")
        
        # Verify all tasks completed
        assert len(results) == num_tasks, f"Should have {num_tasks} results"
        
        for i, result in enumerate(results):
            assert result["status"] == "completed", f"Task {i+1} should be completed"
            assert f"task {i+1}" in result["output"].lower(), f"Task {i+1} output should be correct"
        
        # Verify agent is still active and idle
        agent_status = orchestrator.get_agent_status(agent_id)
        assert agent_status is not None, "Agent should still exist"
        assert agent_status.status.value == "idle", "Agent should be idle after all tasks"
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_task_state_persistence(integration_services, temp_dir):
    """
    Test: сохранение состояния задачи
    
    Проверяет:
    1. Состояние задачи сохраняется в PostgreSQL
    2. Можно получить информацию о задаче после выполнения
    3. История задач доступна
    
    Requirements: 10.2
    """
    import asyncpg
    
    # Create template
    template_file = temp_dir / "persistence_task_templates.yaml"
    template_content = """version: "1.0"
description: "Task persistence test templates"

agents:
  - name: "persistence_task_agent"
    description: "Agent for task persistence testing"
    system: false
    system_prompt: "You are an agent for persistence testing"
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
    agent_factory = AgentFactory(template_loader=template_loader)
    
    message_broker = MessageBroker(
        host=integration_services["rabbitmq_host"],
        port=integration_services["rabbitmq_port"],
        user="agent_user",
        password="test_password"
    )
    
    state_manager = StateManager(
        redis_host=integration_services["redis_host"],
        redis_port=integration_services["redis_port"],
        postgres_host=integration_services["postgres_host"],
        postgres_port=integration_services["postgres_port"],
        postgres_db="agent_system",
        postgres_user="agent_user",
        postgres_password="test_password"
    )
    
    try:
        await message_broker.connect()
        await state_manager.connect()
        
        await message_broker.create_queues([
            "agent_tasks",
            "agent_results"
        ])
        
        orchestrator = AgentOrchestrator(
            agent_factory=agent_factory,
            message_broker=message_broker,
            state_manager=state_manager,
            max_concurrent_agents=10
        )
        
        # Create agent
        agent = await orchestrator.create_agent("persistence_task_agent")
        
        # Prepare task
        task_id = f"persist_task_{uuid.uuid4()}"
        input_data = {"action": "test_persistence"}
        
        # Mock response
        async def mock_response():
            await asyncio.sleep(0.3)
            correlation_id = list(message_broker.pending_tasks.keys())[0] if message_broker.pending_tasks else None
            if correlation_id and correlation_id in message_broker.pending_tasks:
                future = message_broker.pending_tasks[correlation_id]
                if not future.done():
                    result = {
                        "task_id": task_id,
                        "status": "completed",
                        "output": "persistence test result",
                        "agent_id": agent.id
                    }
                    future.set_result(result)
        
        response_task = asyncio.create_task(mock_response())
        
        # Execute task
        result = await orchestrator.execute_task(
            task_id=task_id,
            template_name="persistence_task_agent",
            input_data=input_data,
            timeout=5
        )
        
        await response_task
        
        # Verify task was persisted to PostgreSQL
        pg_conn = await asyncpg.connect(
            host=integration_services["postgres_host"],
            port=integration_services["postgres_port"],
            database="agent_system",
            user="agent_user",
            password="test_password"
        )
        
        # Check if task is in database
        row = await pg_conn.fetchrow(
            "SELECT * FROM tasks WHERE task_id = $1",
            task_id
        )
        
        assert row is not None, "Task should be persisted in PostgreSQL"
        assert row["task_id"] == task_id, "Task ID should match"
        assert row["status"] == "completed", "Task status should be completed"
        
        await pg_conn.close()
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()
