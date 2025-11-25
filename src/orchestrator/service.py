"""
Agent Orchestrator Service
Main service for managing agent lifecycle and coordinating tasks
"""

import asyncio
import os
from typing import Dict, List, Optional
from datetime import datetime
from enum import Enum
from dataclasses import dataclass
import uuid

# Import structured logging configuration
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from common.logging_config import setup_logging, get_logger

# Import Prometheus metrics
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST, REGISTRY

# Setup structured logging for orchestrator service
log_level = os.getenv("LOG_LEVEL", "INFO")
json_format = os.getenv("LOG_FORMAT", "json").lower() == "json"
setup_logging("orchestrator", log_level=log_level, json_format=json_format)

logger = get_logger(__name__)

# Prometheus metrics - use try-except to handle duplicate registration
try:
    active_agents_count = Gauge(
        'active_agents_count',
        'Number of currently active agents'
    )
except ValueError:
    # Metric already registered, get it from registry
    active_agents_count = REGISTRY._names_to_collectors['active_agents_count']

try:
    tasks_total = Counter(
        'tasks_total',
        'Total number of tasks processed',
        ['status']  # Labels: completed, failed, timeout
    )
except ValueError:
    # Metric already registered, get it from registry
    tasks_total = REGISTRY._names_to_collectors['tasks_total']

try:
    task_duration_seconds = Histogram(
        'task_duration_seconds',
        'Task execution duration in seconds',
        buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0]
    )
except ValueError:
    # Metric already registered, get it from registry
    task_duration_seconds = REGISTRY._names_to_collectors['task_duration_seconds']

try:
    task_cost_total = Counter(
        'task_cost_total',
        'Total cost of tasks in USD'
    )
except ValueError:
    # Metric already registered, get it from registry
    task_cost_total = REGISTRY._names_to_collectors['task_cost_total']


class AgentStatus(Enum):
    """Agent status states"""
    IDLE = "idle"
    BUSY = "busy"
    PAUSED = "paused"
    STOPPED = "stopped"
    ERROR = "error"


@dataclass
class AgentInstance:
    """Represents an active agent instance"""
    id: str
    name: str
    template_name: str
    status: AgentStatus
    created_at: datetime
    last_active_at: Optional[datetime]
    current_task_id: Optional[str]
    config: dict


class AgentOrchestrator:
    """Main orchestrator for managing AI agents"""
    
    def __init__(
        self,
        agent_factory,
        message_broker,
        state_manager,
        max_concurrent_agents: int = 20
    ):
        self.agent_factory = agent_factory
        self.message_broker = message_broker
        self.state_manager = state_manager
        self.max_concurrent_agents = max_concurrent_agents
        
        # Registry of active agents
        self.agent_registry: Dict[str, AgentInstance] = {}
        
        # Task tracking
        self.active_tasks: Dict[str, dict] = {}
        
        logger.info("Agent Orchestrator initialized")
    
    async def initialize(self):
        """Initialize orchestrator and system agents"""
        logger.info("Initializing orchestrator...")
        
        # Initialize message broker connection
        try:
            await self.message_broker.connect()
            logger.info("Message broker connected")
        except Exception as e:
            logger.error(f"Failed to connect to message broker: {e}")
            raise
        
        # Initialize state manager
        try:
            await self.state_manager.connect()
            logger.info("State manager initialized")
        except Exception as e:
            logger.error(f"Failed to initialize state manager: {e}")
            raise
        
        logger.info("Initializing system agents...")
        
        # Load and create system agents
        all_templates = self.agent_factory.template_loader.list_templates()
        system_templates = [t for t in all_templates if t.system]
        
        for template in system_templates:
            try:
                agent = await self.create_agent(template.name, force_create=True)
                logger.info(f"Created system agent: {agent.name}")
            except Exception as e:
                logger.error(f"Failed to create system agent {template.name}: {e}")
    
    async def get_or_create_agent(
        self,
        template_name: str,
        force_create: bool = False
    ) -> AgentInstance:
        """
        Get existing agent or create new one from template
        
        Args:
            template_name: Name of the agent template
            force_create: Force creation of new instance
            
        Returns:
            AgentInstance
        """
        # Check for existing active instance
        if not force_create:
            existing = self._find_active_agent(template_name)
            if existing:
                logger.debug(f"Reusing existing agent: {existing.name}")
                return existing
        
        # Check concurrent limit
        if len(self.agent_registry) >= self.max_concurrent_agents:
            raise RuntimeError(
                f"Maximum concurrent agents ({self.max_concurrent_agents}) reached"
            )
        
        # Create new agent
        return await self.create_agent(template_name)
    
    async def create_agent(
        self,
        template_name: str,
        force_create: bool = False
    ) -> AgentInstance:
        """Create new agent instance"""
        logger.info(f"Creating agent from template: {template_name}")
        
        # Load template via AgentFactory
        template = await self.agent_factory.load_template(template_name)
        
        # Create agent ID
        agent_id = str(uuid.uuid4())
        agent_name = f"{template.name}-{agent_id[:8]}"
        
        # Initialize agent through factory
        agent_obj = await self.agent_factory.create_agent(template)
        
        # Create instance record
        instance = AgentInstance(
            id=agent_id,
            name=agent_name,
            template_name=template_name,
            status=AgentStatus.IDLE,
            created_at=datetime.utcnow(),
            last_active_at=None,
            current_task_id=None,
            config={
                "model": template.model,
                "provider": template.provider,
                "temperature": template.temperature,
                "max_tokens": template.max_tokens,
                "tools": template.tools,
                "system_prompt": template.system_prompt
            }
        )
        
        # Register in memory
        self.agent_registry[agent_id] = instance
        
        # Update metrics
        active_agents_count.set(len(self.agent_registry))
        
        # Save to state manager (persists to both Redis and PostgreSQL)
        agent_data = {
            "id": instance.id,
            "name": instance.name,
            "template_name": instance.template_name,
            "status": instance.status.value,
            "created_at": instance.created_at.isoformat(),
            "last_active_at": instance.last_active_at.isoformat() if instance.last_active_at else None,
            "current_task_id": instance.current_task_id,
            "config": instance.config
        }
        await self.state_manager.save_agent(agent_id, agent_data)
        
        logger.info(f"Agent created: {agent_name} (ID: {agent_id})")
        
        return instance
    
    async def execute_task(
        self,
        task_id: str,
        template_name: str,
        input_data: dict,
        priority: int = 0,
        timeout: int = 300
    ) -> dict:
        """
        Execute task with specified agent
        
        Args:
            task_id: Unique task identifier
            template_name: Agent template to use
            input_data: Task input data
            priority: Task priority (higher = more important)
            timeout: Task timeout in seconds (default: 300)
            
        Returns:
            Task result
        """
        logger.info(f"Executing task {task_id} with agent {template_name}")
        
        # Get or create agent
        agent = await self.get_or_create_agent(template_name)
        
        # Update agent status
        agent.status = AgentStatus.BUSY
        agent.current_task_id = task_id
        agent.last_active_at = datetime.utcnow()
        
        # Track task
        task_info = {
            "agent_id": agent.id,
            "template_name": template_name,
            "started_at": datetime.utcnow(),
            "status": "running",
            "priority": priority,
            "timeout": timeout
        }
        self.active_tasks[task_id] = task_info
        
        # Save initial task state
        await self.state_manager.persist_task({
            "task_id": task_id,
            "agent_id": agent.id,
            "status": "running",
            "input_data": input_data,
            "started_at": task_info["started_at"].isoformat()
        })
        
        # Start timing for metrics
        start_time = datetime.utcnow()
        
        try:
            # Execute via message broker with timeout
            result = await asyncio.wait_for(
                self.message_broker.send_task(
                    agent_id=agent.id,
                    task_id=task_id,
                    input_data=input_data,
                    routing_key=f"{template_name}.tasks"
                ),
                timeout=timeout
            )
            
            # Calculate duration
            duration = (datetime.utcnow() - start_time).total_seconds()
            
            # Update task status
            self.active_tasks[task_id]["status"] = "completed"
            self.active_tasks[task_id]["completed_at"] = datetime.utcnow()
            self.active_tasks[task_id]["result"] = result
            
            # Update metrics
            tasks_total.labels(status='completed').inc()
            task_duration_seconds.observe(duration)
            
            # Track cost if available in result
            if isinstance(result, dict) and 'cost' in result:
                task_cost_total.inc(result['cost'])
            
            # Persist completed task state
            await self.state_manager.persist_task({
                "task_id": task_id,
                "agent_id": agent.id,
                "status": "completed",
                "result": result,
                "completed_at": self.active_tasks[task_id]["completed_at"].isoformat()
            })
            
            logger.info(f"Task {task_id} completed successfully in {duration:.2f}s")
            
            return result
            
        except asyncio.TimeoutError:
            # Calculate duration
            duration = (datetime.utcnow() - start_time).total_seconds()
            
            logger.error(f"Task {task_id} timed out after {timeout}s")
            self.active_tasks[task_id]["status"] = "timeout"
            self.active_tasks[task_id]["error"] = f"Task timed out after {timeout} seconds"
            
            # Update metrics
            tasks_total.labels(status='timeout').inc()
            task_duration_seconds.observe(duration)
            
            # Persist timeout state
            await self.state_manager.persist_task({
                "task_id": task_id,
                "agent_id": agent.id,
                "status": "timeout",
                "error": f"Task timed out after {timeout} seconds"
            })
            
            raise RuntimeError(f"Task {task_id} timed out after {timeout} seconds")
            
        except Exception as e:
            # Calculate duration
            duration = (datetime.utcnow() - start_time).total_seconds()
            
            logger.error(f"Task {task_id} failed: {e}")
            self.active_tasks[task_id]["status"] = "failed"
            self.active_tasks[task_id]["error"] = str(e)
            
            # Update metrics
            tasks_total.labels(status='failed').inc()
            task_duration_seconds.observe(duration)
            
            # Persist failed task state
            await self.state_manager.persist_task({
                "task_id": task_id,
                "agent_id": agent.id,
                "status": "failed",
                "error": str(e)
            })
            
            raise
            
        finally:
            # Update agent status
            agent.status = AgentStatus.IDLE
            agent.current_task_id = None
            agent.last_active_at = datetime.utcnow()
            
            # Save updated agent state
            agent_data = {
                "id": agent.id,
                "name": agent.name,
                "template_name": agent.template_name,
                "status": agent.status.value,
                "created_at": agent.created_at.isoformat(),
                "last_active_at": agent.last_active_at.isoformat() if agent.last_active_at else None,
                "current_task_id": agent.current_task_id,
                "config": agent.config
            }
            await self.state_manager.save_agent(agent.id, agent_data)
    
    async def execute_concurrent(
        self,
        task_id: str,
        template_names: List[str],
        input_data: dict,
        evaluation_strategy: str = "best_of",
        timeout: int = 300
    ) -> dict:
        """
        Execute task with multiple agents concurrently
        
        Args:
            task_id: Base task identifier
            template_names: List of agent templates to use
            input_data: Task input data
            evaluation_strategy: How to combine results (best_of, consensus, voting)
            timeout: Maximum execution time in seconds
            
        Returns:
            Combined result
        """
        logger.info(
            f"Executing concurrent task {task_id} with {len(template_names)} agents"
        )
        
        # Check if we can create all required agents
        current_count = len(self.agent_registry)
        required_count = len(template_names)
        
        if current_count + required_count > self.max_concurrent_agents:
            raise RuntimeError(
                f"Cannot create {required_count} agents: would exceed limit "
                f"({current_count + required_count} > {self.max_concurrent_agents})"
            )
        
        # Create subtasks
        subtask_ids = [f"{task_id}_{i}" for i in range(len(template_names))]
        
        # Create semaphore to control concurrency
        semaphore = asyncio.Semaphore(self.max_concurrent_agents)
        
        async def execute_with_semaphore(subtask_id: str, template_name: str):
            """Execute task with semaphore control"""
            async with semaphore:
                # Check limit before creating each agent
                if len(self.agent_registry) >= self.max_concurrent_agents:
                    raise RuntimeError(
                        f"Maximum concurrent agents ({self.max_concurrent_agents}) reached"
                    )
                
                # Create agent (force new instance for concurrent execution)
                agent = await self.get_or_create_agent(template_name, force_create=True)
                
                # Execute task
                return await self.execute_task(
                    subtask_id, 
                    agent.template_name, 
                    input_data,
                    timeout=timeout
                )
        
        # Execute all tasks in parallel with semaphore control
        tasks = [
            execute_with_semaphore(subtask_id, template_name)
            for subtask_id, template_name in zip(subtask_ids, template_names)
        ]
        
        try:
            # Wait for all with timeout
            results = await asyncio.wait_for(
                asyncio.gather(*tasks, return_exceptions=True),
                timeout=timeout
            )
            
            # Filter successful results
            successful_results = [
                r for r in results 
                if not isinstance(r, Exception)
            ]
            
            # Log any failures
            failed_count = len(results) - len(successful_results)
            if failed_count > 0:
                logger.warning(f"{failed_count} concurrent tasks failed")
                for i, r in enumerate(results):
                    if isinstance(r, Exception):
                        logger.error(f"Task {subtask_ids[i]} failed: {r}")
            
            if not successful_results:
                raise RuntimeError("All concurrent tasks failed")
            
            # Evaluate and combine results
            final_result = await self._evaluate_results(
                successful_results,
                evaluation_strategy
            )
            
            logger.info(
                f"Concurrent task {task_id} completed: "
                f"{len(successful_results)}/{len(results)} succeeded"
            )
            
            return final_result
            
        except asyncio.TimeoutError:
            logger.error(f"Concurrent task {task_id} timed out after {timeout}s")
            raise
    
    async def _evaluate_results(
        self,
        results: List[dict],
        strategy: str
    ) -> dict:
        """Evaluate and combine concurrent results"""
        
        if strategy == "best_of":
            # Use evaluator agent to select best
            evaluator = await self.get_or_create_agent("evaluator_agent")
            
            evaluation_input = {
                "results": results,
                "task": "Select the best result and explain why"
            }
            
            evaluation = await self.execute_task(
                f"eval-{uuid.uuid4()}",
                "evaluator_agent",
                evaluation_input
            )
            
            return {
                "strategy": "best_of",
                "best_result": evaluation.get("best_result"),
                "reasoning": evaluation.get("reasoning"),
                "all_results": results
            }
            
        elif strategy == "consensus":
            # Find consensus among results
            return {
                "strategy": "consensus",
                "consensus": self._find_consensus(results),
                "all_results": results
            }
            
        elif strategy == "voting":
            # Majority voting
            return {
                "strategy": "voting",
                "voted_result": self._majority_vote(results),
                "all_results": results
            }
            
        else:
            # Return all results
            return {
                "strategy": "all",
                "results": results
            }
    
    def _find_active_agent(self, template_name: str) -> Optional[AgentInstance]:
        """Find active agent instance for template"""
        for agent in self.agent_registry.values():
            if (agent.template_name == template_name and
                agent.status in [AgentStatus.IDLE, AgentStatus.BUSY]):
                return agent
        return None
    
    def _find_consensus(self, results: List[dict]) -> dict:
        """
        Find consensus among multiple results
        
        Extracts common facts that appear in multiple results and identifies
        divergent points where results disagree.
        
        Args:
            results: List of result dictionaries from different agents
            
        Returns:
            Dictionary with common_facts, divergent_points, and confidence score
        """
        if not results:
            return {
                "common_facts": [],
                "divergent_points": [],
                "confidence": 0.0
            }
        
        if len(results) == 1:
            return {
                "common_facts": list(results[0].values()) if isinstance(results[0], dict) else [results[0]],
                "divergent_points": [],
                "confidence": 1.0
            }
        
        # Extract all key-value pairs from results
        all_facts = []
        for result in results:
            if isinstance(result, dict):
                for key, value in result.items():
                    all_facts.append((key, value))
            else:
                all_facts.append(("result", result))
        
        # Count frequency of each fact
        fact_counts = {}
        for fact in all_facts:
            fact_str = f"{fact[0]}: {fact[1]}"
            fact_counts[fact_str] = fact_counts.get(fact_str, 0) + 1
        
        # Common facts appear in majority of results (> 50%)
        threshold = len(results) / 2
        common_facts = [
            fact for fact, count in fact_counts.items()
            if count > threshold
        ]
        
        # Divergent points: facts that appear but not in majority
        divergent_points = [
            fact for fact, count in fact_counts.items()
            if count <= threshold and count > 0
        ]
        
        # Calculate confidence based on agreement level
        # Higher confidence when more facts are common
        if all_facts:
            common_count = sum(
                fact_counts[fact] for fact in common_facts
            )
            total_count = sum(fact_counts.values())
            confidence = common_count / total_count if total_count > 0 else 0.0
        else:
            confidence = 0.0
        
        return {
            "common_facts": common_facts,
            "divergent_points": divergent_points,
            "confidence": round(confidence, 2),
            "total_results": len(results)
        }
    
    def _majority_vote(self, results: List[dict]) -> dict:
        """
        Majority voting among results
        
        Counts frequency of each result and selects the most common one.
        In case of a tie, returns the first result among the tied options.
        
        Args:
            results: List of result dictionaries from different agents
            
        Returns:
            The result that appears most frequently
        """
        if not results:
            return {}
        
        if len(results) == 1:
            return results[0]
        
        # Convert results to hashable strings for counting
        result_strings = []
        result_map = {}  # Map string back to original result
        
        for i, result in enumerate(results):
            # Create a canonical string representation
            if isinstance(result, dict):
                # Sort keys for consistent comparison
                result_str = str(sorted(result.items()))
            else:
                result_str = str(result)
            
            result_strings.append(result_str)
            # Store first occurrence of each unique result
            if result_str not in result_map:
                result_map[result_str] = result
        
        # Count frequency of each result
        vote_counts = {}
        for result_str in result_strings:
            vote_counts[result_str] = vote_counts.get(result_str, 0) + 1
        
        # Find result(s) with maximum votes
        max_votes = max(vote_counts.values())
        winners = [
            result_str for result_str, count in vote_counts.items()
            if count == max_votes
        ]
        
        # In case of tie, return first winner
        winning_result_str = winners[0]
        winning_result = result_map[winning_result_str]
        
        # Add voting metadata
        return {
            "voted_result": winning_result,
            "vote_count": max_votes,
            "total_votes": len(results),
            "vote_percentage": round(max_votes / len(results) * 100, 1),
            "had_tie": len(winners) > 1,
            "unique_results": len(vote_counts)
        }
    
    async def stop_agent(self, agent_id: str):
        """Stop an agent instance"""
        if agent_id in self.agent_registry:
            agent = self.agent_registry[agent_id]
            agent.status = AgentStatus.STOPPED
            
            # Update in database
            agent_data = {
                "id": agent.id,
                "name": agent.name,
                "template_name": agent.template_name,
                "status": agent.status.value,
                "created_at": agent.created_at.isoformat(),
                "last_active_at": agent.last_active_at.isoformat() if agent.last_active_at else None,
                "current_task_id": agent.current_task_id,
                "config": agent.config
            }
            await self.state_manager.save_agent(agent_id, agent_data)
            
            # Remove from registry
            del self.agent_registry[agent_id]
            
            # Update metrics
            active_agents_count.set(len(self.agent_registry))
            
            logger.info(f"Agent stopped: {agent.name}")
    
    async def pause_agent(self, agent_id: str):
        """Pause an agent instance"""
        if agent_id in self.agent_registry:
            agent = self.agent_registry[agent_id]
            agent.status = AgentStatus.PAUSED
            
            agent_data = {
                "id": agent.id,
                "name": agent.name,
                "template_name": agent.template_name,
                "status": agent.status.value,
                "created_at": agent.created_at.isoformat(),
                "last_active_at": agent.last_active_at.isoformat() if agent.last_active_at else None,
                "current_task_id": agent.current_task_id,
                "config": agent.config
            }
            await self.state_manager.save_agent(agent_id, agent_data)
            
            logger.info(f"Agent paused: {agent.name}")
    
    async def resume_agent(self, agent_id: str):
        """Resume a paused agent"""
        if agent_id in self.agent_registry:
            agent = self.agent_registry[agent_id]
            if agent.status == AgentStatus.PAUSED:
                agent.status = AgentStatus.IDLE
                
                agent_data = {
                    "id": agent.id,
                    "name": agent.name,
                    "template_name": agent.template_name,
                    "status": agent.status.value,
                    "created_at": agent.created_at.isoformat(),
                    "last_active_at": agent.last_active_at.isoformat() if agent.last_active_at else None,
                    "current_task_id": agent.current_task_id,
                    "config": agent.config
                }
                await self.state_manager.save_agent(agent_id, agent_data)
                
                logger.info(f"Agent resumed: {agent.name}")
    
    def get_agent_status(self, agent_id: str) -> Optional[AgentInstance]:
        """Get agent status"""
        return self.agent_registry.get(agent_id)
    
    def list_active_agents(self) -> List[AgentInstance]:
        """List all active agents"""
        return list(self.agent_registry.values())
    
    def get_task_status(self, task_id: str) -> Optional[dict]:
        """Get task status"""
        return self.active_tasks.get(task_id)
    
    async def cleanup_idle_agents(self, idle_timeout_seconds: int = 300):
        """Clean up agents that have been idle too long"""
        now = datetime.utcnow()
        
        to_remove = []
        for agent_id, agent in self.agent_registry.items():
            if agent.status == AgentStatus.IDLE and agent.last_active_at:
                idle_time = (now - agent.last_active_at).total_seconds()
                if idle_time > idle_timeout_seconds:
                    to_remove.append(agent_id)
        
        for agent_id in to_remove:
            await self.stop_agent(agent_id)
            logger.info(f"Cleaned up idle agent: {agent_id}")


# FastAPI app for HTTP endpoints
from fastapi import FastAPI, Response, HTTPException
from pydantic import BaseModel

# Request/Response models
class TaskRequest(BaseModel):
    task_id: str
    template_name: str
    input_data: dict
    priority: int = 0

class ConcurrentTaskRequest(BaseModel):
    task_id: str
    template_names: List[str]
    input_data: dict
    evaluation_strategy: str = "best_of"
    timeout: int = 300

class AgentCreateRequest(BaseModel):
    template_name: str
    force_create: bool = False

app = FastAPI(title="Agent Orchestrator", version="1.0.0")

# Global orchestrator instance (will be initialized on startup)
orchestrator: Optional[AgentOrchestrator] = None
# Global workflow instance
parallel_research_workflow = None


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "orchestrator",
        "active_agents": len(orchestrator.agent_registry) if orchestrator else 0
    }


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ============================================
# Agent Management Endpoints
# ============================================

@app.get("/agents")
async def list_agents():
    """
    List all active agents.
    
    Returns:
        List of active agent instances with their status
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized", "agents": []}
    
    agents = orchestrator.list_active_agents()
    return {
        "agents": [
            {
                "id": agent.id,
                "name": agent.name,
                "template_name": agent.template_name,
                "status": agent.status.value,
                "created_at": agent.created_at.isoformat(),
                "last_active_at": agent.last_active_at.isoformat() if agent.last_active_at else None,
                "current_task_id": agent.current_task_id
            }
            for agent in agents
        ],
        "total": len(agents)
    }


@app.get("/agents/{agent_id}")
async def get_agent(agent_id: str):
    """
    Get agent details by ID.
    
    Args:
        agent_id: Agent ID
        
    Returns:
        Agent details
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    agent = orchestrator.get_agent_status(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    
    return {
        "id": agent.id,
        "name": agent.name,
        "template_name": agent.template_name,
        "status": agent.status.value,
        "created_at": agent.created_at.isoformat(),
        "last_active_at": agent.last_active_at.isoformat() if agent.last_active_at else None,
        "current_task_id": agent.current_task_id,
        "config": agent.config
    }


@app.post("/agents")
async def create_agent(request: AgentCreateRequest):
    """
    Create a new agent from template.
    
    Args:
        request: Agent creation request
        
    Returns:
        Created agent details
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    try:
        agent = await orchestrator.get_or_create_agent(request.template_name, force_create=request.force_create)
        return {
            "id": agent.id,
            "name": agent.name,
            "template_name": agent.template_name,
            "status": agent.status.value,
            "created_at": agent.created_at.isoformat(),
            "message": "Agent created successfully" if request.force_create else "Agent retrieved or created"
        }
    except Exception as e:
        logger.error(f"Error creating agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/agents/{agent_id}/stop")
async def stop_agent(agent_id: str):
    """
    Stop an agent.
    
    Args:
        agent_id: Agent ID
        
    Returns:
        Success message
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    try:
        await orchestrator.stop_agent(agent_id)
        return {"message": f"Agent {agent_id} stopped successfully"}
    except Exception as e:
        logger.error(f"Error stopping agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/agents/{agent_id}/pause")
async def pause_agent(agent_id: str):
    """
    Pause an agent.
    
    Args:
        agent_id: Agent ID
        
    Returns:
        Success message
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    try:
        await orchestrator.pause_agent(agent_id)
        return {"message": f"Agent {agent_id} paused successfully"}
    except Exception as e:
        logger.error(f"Error pausing agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/agents/{agent_id}/resume")
async def resume_agent(agent_id: str):
    """
    Resume a paused agent.
    
    Args:
        agent_id: Agent ID
        
    Returns:
        Success message
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    try:
        await orchestrator.resume_agent(agent_id)
        return {"message": f"Agent {agent_id} resumed successfully"}
    except Exception as e:
        logger.error(f"Error resuming agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================
# Task Management Endpoints
# ============================================

@app.post("/tasks")
async def create_task(request: TaskRequest):
    """
    Create and execute a task.
    
    Args:
        request: Task creation request
        
    Returns:
        Task result
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    try:
        result = await orchestrator.execute_task(
            task_id=request.task_id,
            template_name=request.template_name,
            input_data=request.input_data,
            priority=request.priority
        )
        return {
            "task_id": request.task_id,
            "status": "completed",
            "result": result
        }
    except Exception as e:
        logger.error(f"Error executing task: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "task_id": request.task_id,
                "status": "failed",
                "error": str(e)
            }
        )


@app.post("/tasks/concurrent")
async def create_concurrent_task(request: ConcurrentTaskRequest):
    """
    Execute task with multiple agents concurrently.
    
    Args:
        request: Concurrent task creation request
        
    Returns:
        Combined result
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    try:
        result = await orchestrator.execute_concurrent(
            task_id=request.task_id,
            template_names=request.template_names,
            input_data=request.input_data,
            evaluation_strategy=request.evaluation_strategy,
            timeout=request.timeout
        )
        return {
            "task_id": request.task_id,
            "status": "completed",
            "result": result
        }
    except Exception as e:
        logger.error(f"Error executing concurrent task: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "task_id": request.task_id,
                "status": "failed",
                "error": str(e)
            }
        )


@app.get("/tasks/{task_id}")
async def get_task_status(task_id: str):
    """
    Get task status.
    
    Args:
        task_id: Task ID
        
    Returns:
        Task status and details
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    task = orchestrator.get_task_status(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return {
        "task_id": task_id,
        "status": task.get("status"),
        "agent_id": task.get("agent_id"),
        "started_at": task.get("started_at").isoformat() if task.get("started_at") else None,
        "completed_at": task.get("completed_at").isoformat() if task.get("completed_at") else None,
        "error": task.get("error")
    }


# ============================================
# Template Management Endpoints
# ============================================

@app.get("/templates")
async def list_templates():
    """
    List all available agent templates.
    
    Returns:
        List of agent templates
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized", "templates": []}
    
    templates = orchestrator.agent_factory.template_loader.list_templates()
    return {
        "templates": [
            {
                "name": t.name,
                "description": t.description,
                "system": t.system,
                "model": t.model,
                "provider": t.provider,
                "tools": t.tools,
                "enabled": t.enabled,
                "tags": t.tags
            }
            for t in templates
        ],
        "total": len(templates)
    }


@app.get("/templates/{template_name}")
async def get_template(template_name: str):
    """
    Get template details by name.
    
    Args:
        template_name: Template name
        
    Returns:
        Template details
    """
    if orchestrator is None:
        return {"error": "Orchestrator not initialized"}
    
    template = orchestrator.agent_factory.template_loader.get_template(template_name)
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found")
    
    return {
        "name": template.name,
        "description": template.description,
        "system": template.system,
        "system_prompt": template.system_prompt,
        "model": template.model,
        "provider": template.provider,
        "tools": template.tools,
        "max_iterations": template.max_iterations,
        "temperature": template.temperature,
        "max_tokens": template.max_tokens,
        "enabled": template.enabled,
        "tags": template.tags
    }


# ============================================
# Workflow Endpoints
# ============================================

@app.post("/workflows/parallel-research")
async def execute_parallel_research(
    query: str,
    num_research_agents: int = 3,
    num_evaluator_agents: int = 3
):
    """
    Execute parallel research workflow

    This workflow demonstrates multi-agent collaboration:
    1. Multiple research agents search for information in parallel
    2. Results are saved to RAG
    3. Multiple evaluator agents analyze in parallel
    4. Best conclusion is selected

    Args:
        query: Research query/question
        num_research_agents: Number of research agents (1-5, default: 3)
        num_evaluator_agents: Number of evaluator agents (1-5, default: 3)

    Returns:
        Workflow execution results with metrics
    """
    if parallel_research_workflow is None:
        raise HTTPException(status_code=503, detail="Workflow not initialized")

    # Validate parameters
    if not query or len(query.strip()) == 0:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    if not (1 <= num_research_agents <= 5):
        raise HTTPException(status_code=400, detail="num_research_agents must be between 1 and 5")

    if not (1 <= num_evaluator_agents <= 5):
        raise HTTPException(status_code=400, detail="num_evaluator_agents must be between 1 and 5")

    try:
        logger.info(f"Executing parallel research workflow: query='{query}', "
                   f"research_agents={num_research_agents}, evaluator_agents={num_evaluator_agents}")

        result = await parallel_research_workflow.execute(
            research_query=query,
            num_research_agents=num_research_agents,
            num_evaluator_agents=num_evaluator_agents
        )

        logger.info(f"Workflow completed successfully in {result['metrics']['total_duration_seconds']:.2f}s")
        return result

    except Exception as e:
        logger.error(f"Workflow execution failed: {e}")
        raise HTTPException(status_code=500, detail=f"Workflow execution failed: {str(e)}")


@app.on_event("startup")
async def startup_event():
    """Initialize orchestrator on startup"""
    global orchestrator, parallel_research_workflow

    # Import dependencies
    from agent_factory.factory import AgentFactory
    from agent_factory.template_loader import TemplateLoader
    from common import MessageBroker  # Uses smart selection (Redis or RabbitMQ)
    from common.state_manager import StateManager
    from src.orchestrator.workflows.parallel_research_workflow import ParallelResearchWorkflow
    
    # Initialize components
    template_loader = TemplateLoader()
    templates_result = template_loader.load_templates("agents/templates.yaml")
    logger.info(f"Loaded {len(templates_result.templates)} templates with {len(templates_result.errors)} errors")
    agent_factory = AgentFactory(template_loader=template_loader)
    
    # Initialize message broker (Redis or RabbitMQ based on MESSAGE_BROKER_TYPE)
    broker_type = os.getenv("MESSAGE_BROKER_TYPE", "auto")
    if broker_type == "redis" or (broker_type == "auto" and not os.getenv("RABBITMQ_HOST")):
        # Use Redis Streams
        message_broker = MessageBroker(
            host=os.getenv("REDIS_HOST", "redis"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            password=os.getenv("REDIS_PASSWORD", ""),
            db=0
        )
        logger.info("Using Redis Streams for message broker")
    else:
        # Use RabbitMQ
        message_broker = MessageBroker(
            host=os.getenv("RABBITMQ_HOST", "rabbitmq"),
            port=int(os.getenv("RABBITMQ_PORT", "5672")),
            user=os.getenv("RABBITMQ_USER", "guest"),
            password=os.getenv("RABBITMQ_PASSWORD", "guest")
        )
        logger.info("Using RabbitMQ for message broker")
    
    state_manager = StateManager(
        redis_host=os.getenv("REDIS_HOST", "redis"),
        redis_port=int(os.getenv("REDIS_PORT", "6379")),
        postgres_host=os.getenv("POSTGRES_HOST", "postgres"),
        postgres_port=int(os.getenv("POSTGRES_PORT", "5432")),
        postgres_db=os.getenv("POSTGRES_DB", "agent_system"),
        postgres_user=os.getenv("POSTGRES_USER", "agent_user"),
        postgres_password=os.getenv("POSTGRES_PASSWORD", "")
    )
    
    # Create orchestrator
    orchestrator = AgentOrchestrator(
        agent_factory=agent_factory,
        message_broker=message_broker,
        state_manager=state_manager,
        max_concurrent_agents=int(os.getenv("MAX_CONCURRENT_AGENTS", "20"))
    )
    
    # Initialize orchestrator
    await orchestrator.initialize()

    # Initialize parallel research workflow
    namespace = os.getenv("NAMESPACE", "ai-agents")
    parallel_research_workflow = ParallelResearchWorkflow(namespace=namespace)
    logger.info(f"Parallel research workflow initialized for namespace: {namespace}")

    logger.info("Orchestrator service started")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
