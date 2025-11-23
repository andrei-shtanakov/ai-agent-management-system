"""
Integration tests for concurrent agent execution.

Tests the full flow of running multiple agents in parallel,
collecting results, and using an evaluator to select the best result.

Requirements: 10.3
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
async def test_concurrent_execution_with_three_agents(integration_services, temp_dir):
    """
    Test: concurrent execution с несколькими агентами
    
    Проверяет:
    1. Запускаются 3 агента параллельно
    2. Все результаты получены
    3. Evaluator выбирает лучший результат
    
    Requirements: 10.3
    """
    # Create test templates with 3 different agents + evaluator
    template_file = temp_dir / "concurrent_test_templates.yaml"
    template_content = """version: "1.0"
description: "Concurrent execution test templates"

agents:
  - name: "agent_alpha"
    description: "First concurrent agent"
    system: false
    system_prompt: "You are agent alpha. Provide concise answers."
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.7
    max_tokens: 1000
    enabled: true
    tags:
      - concurrent-test
      
  - name: "agent_beta"
    description: "Second concurrent agent"
    system: false
    system_prompt: "You are agent beta. Provide detailed answers."
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - concurrent-test
      
  - name: "agent_gamma"
    description: "Third concurrent agent"
    system: false
    system_prompt: "You are agent gamma. Provide balanced answers."
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.8
    max_tokens: 1000
    enabled: true
    tags:
      - concurrent-test
      
  - name: "evaluator_agent"
    description: "Agent that evaluates and selects best result"
    system: false
    system_prompt: "You are an evaluator. Analyze multiple results and select the best one based on quality, accuracy, and completeness."
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.3
    max_tokens: 2000
    enabled: true
    tags:
      - evaluator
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
        
        # Prepare task
        task_id = f"concurrent_task_{uuid.uuid4()}"
        input_data = {
            "question": "What is the capital of France?",
            "context": "Geography question"
        }
        
        # Template names for concurrent execution
        template_names = ["agent_alpha", "agent_beta", "agent_gamma"]
        
        # Mock responses for all 3 agents
        async def mock_concurrent_responses():
            """Simulate all 3 agents responding"""
            await asyncio.sleep(0.3)
            
            # Simulate responses from each agent
            mock_results = [
                {
                    "task_id": f"{task_id}_0",
                    "status": "completed",
                    "output": "Paris",
                    "agent": "agent_alpha",
                    "confidence": 0.95
                },
                {
                    "task_id": f"{task_id}_1",
                    "status": "completed",
                    "output": "Paris is the capital and largest city of France",
                    "agent": "agent_beta",
                    "confidence": 0.98
                },
                {
                    "task_id": f"{task_id}_2",
                    "status": "completed",
                    "output": "The capital of France is Paris",
                    "agent": "agent_gamma",
                    "confidence": 0.97
                }
            ]
            
            # Simulate sending results back through message broker
            # In real scenario, each agent would publish to agent_results queue
            pending_tasks = list(message_broker.pending_tasks.items())
            
            for i, (correlation_id, future) in enumerate(pending_tasks[:3]):
                if not future.done() and i < len(mock_results):
                    future.set_result(mock_results[i])
            
            # Mock evaluator response
            await asyncio.sleep(0.2)
            if len(pending_tasks) > 3:
                evaluator_correlation_id, evaluator_future = pending_tasks[3]
                if not evaluator_future.done():
                    evaluator_result = {
                        "task_id": f"eval-{task_id}",
                        "status": "completed",
                        "best_result": mock_results[1],  # Beta has highest confidence
                        "reasoning": "Agent beta provided the most detailed and accurate answer with highest confidence"
                    }
                    evaluator_future.set_result(evaluator_result)
        
        # Start mock responses in background
        response_task = asyncio.create_task(mock_concurrent_responses())
        
        # Execute concurrent task with "best_of" evaluation strategy
        try:
            result = await orchestrator.execute_concurrent(
                task_id=task_id,
                template_names=template_names,
                input_data=input_data,
                evaluation_strategy="best_of",
                timeout=10
            )
            
            # Wait for mock responses to complete
            await response_task
            
            # Verify result structure
            assert result is not None, "Result should not be None"
            assert "strategy" in result, "Result should contain strategy"
            assert result["strategy"] == "best_of", "Strategy should be best_of"
            
            # Verify all results were collected
            assert "all_results" in result, "Result should contain all_results"
            assert len(result["all_results"]) == 3, "Should have 3 results from 3 agents"
            
            # Verify evaluator selected best result
            assert "best_result" in result, "Result should contain best_result"
            assert result["best_result"] is not None, "Best result should not be None"
            
            # Verify reasoning is provided
            assert "reasoning" in result, "Result should contain reasoning"
            assert len(result["reasoning"]) > 0, "Reasoning should not be empty"
            
            # Verify all 3 agents were created and executed
            active_agents = orchestrator.list_active_agents()
            # At least 3 agents should have been created (may be more if evaluator is still active)
            assert len(active_agents) >= 3, f"Should have at least 3 active agents, got {len(active_agents)}"
            
            # Verify agent names
            agent_names = [agent.template_name for agent in active_agents]
            assert "agent_alpha" in agent_names, "agent_alpha should be created"
            assert "agent_beta" in agent_names, "agent_beta should be created"
            assert "agent_gamma" in agent_names, "agent_gamma should be created"
            
        except asyncio.TimeoutError:
            pytest.fail("Concurrent execution timed out")
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()



@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_execution_with_consensus_strategy(integration_services, temp_dir):
    """
    Test: concurrent execution с consensus стратегией
    
    Проверяет:
    1. Несколько агентов выполняют задачу параллельно
    2. Consensus алгоритм находит общие факты
    3. Идентифицируются расхождения
    
    Requirements: 10.3
    """
    # Create test templates
    template_file = temp_dir / "consensus_test_templates.yaml"
    template_content = """version: "1.0"
description: "Consensus test templates"

agents:
  - name: "consensus_agent_1"
    description: "First consensus agent"
    system: false
    system_prompt: "You are a factual agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - consensus-test
      
  - name: "consensus_agent_2"
    description: "Second consensus agent"
    system: false
    system_prompt: "You are a factual agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - consensus-test
      
  - name: "consensus_agent_3"
    description: "Third consensus agent"
    system: false
    system_prompt: "You are a factual agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - consensus-test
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
        
        task_id = f"consensus_task_{uuid.uuid4()}"
        input_data = {
            "question": "List facts about Python programming language"
        }
        
        template_names = ["consensus_agent_1", "consensus_agent_2", "consensus_agent_3"]
        
        # Mock responses with some common and some divergent facts
        async def mock_consensus_responses():
            await asyncio.sleep(0.3)
            
            mock_results = [
                {
                    "task_id": f"{task_id}_0",
                    "status": "completed",
                    "language": "Python",
                    "type": "interpreted",
                    "creator": "Guido van Rossum",
                    "year": 1991
                },
                {
                    "task_id": f"{task_id}_1",
                    "status": "completed",
                    "language": "Python",
                    "type": "interpreted",
                    "creator": "Guido van Rossum",
                    "paradigm": "multi-paradigm"
                },
                {
                    "task_id": f"{task_id}_2",
                    "status": "completed",
                    "language": "Python",
                    "type": "interpreted",
                    "year": 1991,
                    "typing": "dynamic"
                }
            ]
            
            pending_tasks = list(message_broker.pending_tasks.items())
            for i, (correlation_id, future) in enumerate(pending_tasks[:3]):
                if not future.done() and i < len(mock_results):
                    future.set_result(mock_results[i])
        
        response_task = asyncio.create_task(mock_consensus_responses())
        
        try:
            result = await orchestrator.execute_concurrent(
                task_id=task_id,
                template_names=template_names,
                input_data=input_data,
                evaluation_strategy="consensus",
                timeout=10
            )
            
            await response_task
            
            # Verify result structure
            assert result is not None, "Result should not be None"
            assert result["strategy"] == "consensus", "Strategy should be consensus"
            
            # Verify consensus data
            assert "consensus" in result, "Result should contain consensus"
            consensus = result["consensus"]
            
            assert "common_facts" in consensus, "Consensus should contain common_facts"
            assert "divergent_points" in consensus, "Consensus should contain divergent_points"
            assert "confidence" in consensus, "Consensus should contain confidence"
            
            # Common facts should include things that appear in majority (>50%)
            # language, type, and creator appear in all 3 results
            common_facts = consensus["common_facts"]
            assert len(common_facts) > 0, "Should have at least some common facts"
            
            # Verify confidence score is between 0 and 1
            assert 0.0 <= consensus["confidence"] <= 1.0, "Confidence should be between 0 and 1"
            
            # Verify all results are included
            assert "all_results" in result, "Result should contain all_results"
            assert len(result["all_results"]) == 3, "Should have 3 results"
            
        except asyncio.TimeoutError:
            pytest.fail("Consensus execution timed out")
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()



@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_execution_with_voting_strategy(integration_services, temp_dir):
    """
    Test: concurrent execution с voting стратегией
    
    Проверяет:
    1. Несколько агентов выполняют задачу параллельно
    2. Majority voting выбирает наиболее частый результат
    3. Обрабатывается случай равенства голосов
    
    Requirements: 10.3
    """
    # Create test templates
    template_file = temp_dir / "voting_test_templates.yaml"
    template_content = """version: "1.0"
description: "Voting test templates"

agents:
  - name: "voting_agent_1"
    description: "First voting agent"
    system: false
    system_prompt: "You are a voting agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - voting-test
      
  - name: "voting_agent_2"
    description: "Second voting agent"
    system: false
    system_prompt: "You are a voting agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - voting-test
      
  - name: "voting_agent_3"
    description: "Third voting agent"
    system: false
    system_prompt: "You are a voting agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - voting-test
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
        
        task_id = f"voting_task_{uuid.uuid4()}"
        input_data = {
            "question": "What is 2 + 2?"
        }
        
        template_names = ["voting_agent_1", "voting_agent_2", "voting_agent_3"]
        
        # Mock responses where 2 agents agree and 1 disagrees
        async def mock_voting_responses():
            await asyncio.sleep(0.3)
            
            mock_results = [
                {
                    "task_id": f"{task_id}_0",
                    "status": "completed",
                    "answer": 4
                },
                {
                    "task_id": f"{task_id}_1",
                    "status": "completed",
                    "answer": 4
                },
                {
                    "task_id": f"{task_id}_2",
                    "status": "completed",
                    "answer": 5  # Wrong answer
                }
            ]
            
            pending_tasks = list(message_broker.pending_tasks.items())
            for i, (correlation_id, future) in enumerate(pending_tasks[:3]):
                if not future.done() and i < len(mock_results):
                    future.set_result(mock_results[i])
        
        response_task = asyncio.create_task(mock_voting_responses())
        
        try:
            result = await orchestrator.execute_concurrent(
                task_id=task_id,
                template_names=template_names,
                input_data=input_data,
                evaluation_strategy="voting",
                timeout=10
            )
            
            await response_task
            
            # Verify result structure
            assert result is not None, "Result should not be None"
            assert result["strategy"] == "voting", "Strategy should be voting"
            
            # Verify voting data
            assert "voted_result" in result, "Result should contain voted_result"
            voting_data = result["voted_result"]
            
            assert "voted_result" in voting_data, "Voting data should contain voted_result"
            assert "vote_count" in voting_data, "Voting data should contain vote_count"
            assert "total_votes" in voting_data, "Voting data should contain total_votes"
            assert "vote_percentage" in voting_data, "Voting data should contain vote_percentage"
            
            # The majority result (answer: 4) should win with 2 votes
            assert voting_data["vote_count"] == 2, "Winner should have 2 votes"
            assert voting_data["total_votes"] == 3, "Total votes should be 3"
            assert voting_data["vote_percentage"] > 50, "Winner should have >50% votes"
            
            # Verify all results are included
            assert "all_results" in result, "Result should contain all_results"
            assert len(result["all_results"]) == 3, "Should have 3 results"
            
        except asyncio.TimeoutError:
            pytest.fail("Voting execution timed out")
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_execution_respects_agent_limit(integration_services, temp_dir):
    """
    Test: concurrent execution уважает лимит агентов
    
    Проверяет:
    1. Попытка создать больше агентов чем лимит отклоняется
    2. Ошибка корректно обрабатывается
    
    Requirements: 10.3
    """
    # Create test templates
    template_file = temp_dir / "limit_test_templates.yaml"
    template_content = """version: "1.0"
description: "Limit test templates"

agents:
  - name: "limit_agent_1"
    description: "First limit agent"
    system: false
    system_prompt: "You are a limit test agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - limit-test
      
  - name: "limit_agent_2"
    description: "Second limit agent"
    system: false
    system_prompt: "You are a limit test agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - limit-test
      
  - name: "limit_agent_3"
    description: "Third limit agent"
    system: false
    system_prompt: "You are a limit test agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - limit-test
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
        
        # Create orchestrator with very low limit
        orchestrator = AgentOrchestrator(
            agent_factory=agent_factory,
            message_broker=message_broker,
            state_manager=state_manager,
            max_concurrent_agents=2  # Only allow 2 agents
        )
        
        task_id = f"limit_task_{uuid.uuid4()}"
        input_data = {"question": "test"}
        
        # Try to execute with 3 agents (should fail)
        template_names = ["limit_agent_1", "limit_agent_2", "limit_agent_3"]
        
        with pytest.raises(RuntimeError, match="would exceed limit"):
            await orchestrator.execute_concurrent(
                task_id=task_id,
                template_names=template_names,
                input_data=input_data,
                evaluation_strategy="consensus",
                timeout=10
            )
        
        # Verify no agents were created (or cleanup happened)
        active_agents = orchestrator.list_active_agents()
        assert len(active_agents) <= 2, "Should not exceed agent limit"
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()



@pytest.mark.integration
@pytest.mark.asyncio
async def test_concurrent_execution_handles_partial_failures(integration_services, temp_dir):
    """
    Test: concurrent execution обрабатывает частичные сбои
    
    Проверяет:
    1. Если один из агентов падает, остальные продолжают работу
    2. Результаты успешных агентов используются
    3. Ошибки логируются
    
    Requirements: 10.3
    """
    # Create test templates
    template_file = temp_dir / "failure_test_templates.yaml"
    template_content = """version: "1.0"
description: "Failure test templates"

agents:
  - name: "reliable_agent_1"
    description: "Reliable agent"
    system: false
    system_prompt: "You are a reliable agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - failure-test
      
  - name: "reliable_agent_2"
    description: "Another reliable agent"
    system: false
    system_prompt: "You are a reliable agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - failure-test
      
  - name: "unreliable_agent"
    description: "Unreliable agent that may fail"
    system: false
    system_prompt: "You are an unreliable agent"
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"
    tools: []
    max_iterations: 5
    temperature: 0.5
    max_tokens: 1000
    enabled: true
    tags:
      - failure-test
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
        
        task_id = f"failure_task_{uuid.uuid4()}"
        input_data = {"question": "test question"}
        
        template_names = ["reliable_agent_1", "reliable_agent_2", "unreliable_agent"]
        
        # Mock responses where one agent fails
        async def mock_partial_failure_responses():
            await asyncio.sleep(0.3)
            
            pending_tasks = list(message_broker.pending_tasks.items())
            
            # First two agents succeed
            if len(pending_tasks) > 0:
                correlation_id, future = pending_tasks[0]
                if not future.done():
                    future.set_result({
                        "task_id": f"{task_id}_0",
                        "status": "completed",
                        "output": "Result from reliable agent 1"
                    })
            
            if len(pending_tasks) > 1:
                correlation_id, future = pending_tasks[1]
                if not future.done():
                    future.set_result({
                        "task_id": f"{task_id}_1",
                        "status": "completed",
                        "output": "Result from reliable agent 2"
                    })
            
            # Third agent fails
            if len(pending_tasks) > 2:
                correlation_id, future = pending_tasks[2]
                if not future.done():
                    future.set_exception(RuntimeError("Simulated agent failure"))
        
        response_task = asyncio.create_task(mock_partial_failure_responses())
        
        try:
            result = await orchestrator.execute_concurrent(
                task_id=task_id,
                template_names=template_names,
                input_data=input_data,
                evaluation_strategy="consensus",
                timeout=10
            )
            
            await response_task
            
            # Verify we got results despite one failure
            assert result is not None, "Result should not be None"
            assert "all_results" in result, "Result should contain all_results"
            
            # Should have 2 successful results (not 3)
            successful_results = result["all_results"]
            assert len(successful_results) == 2, f"Should have 2 successful results, got {len(successful_results)}"
            
            # Verify consensus still works with partial results
            assert "consensus" in result, "Result should contain consensus"
            
        except asyncio.TimeoutError:
            pytest.fail("Partial failure execution timed out")
        
    finally:
        await message_broker.close()
        await state_manager.disconnect()
