"""
Agent Runtime for Kubernetes

This module provides a FastAPI application that runs agents in Kubernetes pods.
Each pod can execute tasks for a specific agent template.
"""

import os
import sys
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import httpx

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.agent_factory.template_loader import TemplateLoader, AgentTemplate
from src.common.logging_config import setup_logging

# Setup logging
logger = setup_logging("agent_runtime")


class TaskRequest(BaseModel):
    """Request model for task execution"""
    task_id: str = Field(..., description="Unique task identifier")
    input_data: Dict[str, Any] = Field(..., description="Task input data")
    timeout_seconds: int = Field(default=300, description="Task timeout in seconds")


class TaskResponse(BaseModel):
    """Response model for task execution"""
    task_id: str
    status: str  # completed, failed, timeout
    output_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    started_at: str
    completed_at: str
    duration_seconds: float


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    agent_template: str
    uptime_seconds: float
    tasks_executed: int


class AgentRuntime:
    """Agent Runtime for executing tasks in Kubernetes"""
    
    def __init__(self, template_name: str):
        """
        Initialize Agent Runtime
        
        Args:
            template_name: Name of the agent template to load
        """
        self.template_name = template_name
        self.template: Optional[AgentTemplate] = None
        self.template_loader: Optional[TemplateLoader] = None
        self.start_time = datetime.utcnow()
        self.tasks_executed = 0
        
        logger.info(f"Initializing Agent Runtime for template: {template_name}")
    
    async def initialize(self):
        """Initialize the runtime by loading the agent template"""
        try:
            # Load templates from YAML
            templates_path = os.getenv("TEMPLATES_PATH", "/app/agents/templates.yaml")
            logger.info(f"Loading templates from: {templates_path}")
            
            self.template_loader = TemplateLoader(templates_path)
            templates = self.template_loader.load_templates()
            
            # Find the specified template
            self.template = next(
                (t for t in templates if t.name == self.template_name),
                None
            )
            
            if not self.template:
                raise ValueError(f"Template '{self.template_name}' not found")
            
            if not self.template.enabled:
                raise ValueError(f"Template '{self.template_name}' is disabled")
            
            logger.info(f"Successfully loaded template: {self.template_name}")
            logger.info(f"Template details: provider={self.template.provider}, model={self.template.model}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Agent Runtime: {e}")
            raise
    
    async def execute_task(self, task_request: TaskRequest) -> TaskResponse:
        """
        Execute a task using the loaded agent template
        
        Args:
            task_request: Task request with input data
            
        Returns:
            TaskResponse with execution results
        """
        started_at = datetime.utcnow()
        logger.info(f"Executing task {task_request.task_id}")
        
        try:
            # Simulate task execution
            # In a real implementation, this would:
            # 1. Create an agent instance from the template
            # 2. Execute the task with the agent
            # 3. Return the results
            
            # For now, we'll return a mock response
            # TODO: Implement actual agent execution
            
            output_data = {
                "result": f"Task executed by {self.template_name}",
                "template": self.template.name,
                "model": self.template.model,
                "provider": self.template.provider,
                "input_received": task_request.input_data
            }
            
            completed_at = datetime.utcnow()
            duration = (completed_at - started_at).total_seconds()
            
            self.tasks_executed += 1
            
            logger.info(f"Task {task_request.task_id} completed in {duration:.2f}s")
            
            return TaskResponse(
                task_id=task_request.task_id,
                status="completed",
                output_data=output_data,
                started_at=started_at.isoformat(),
                completed_at=completed_at.isoformat(),
                duration_seconds=duration
            )
            
        except Exception as e:
            completed_at = datetime.utcnow()
            duration = (completed_at - started_at).total_seconds()
            
            logger.error(f"Task {task_request.task_id} failed: {e}")
            
            return TaskResponse(
                task_id=task_request.task_id,
                status="failed",
                error_message=str(e),
                started_at=started_at.isoformat(),
                completed_at=completed_at.isoformat(),
                duration_seconds=duration
            )
    
    def get_health(self) -> HealthResponse:
        """Get health status of the runtime"""
        uptime = (datetime.utcnow() - self.start_time).total_seconds()
        
        return HealthResponse(
            status="healthy" if self.template else "unhealthy",
            agent_template=self.template_name,
            uptime_seconds=uptime,
            tasks_executed=self.tasks_executed
        )


# Global runtime instance
runtime: Optional[AgentRuntime] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown"""
    global runtime
    
    # Startup
    template_name = os.getenv("AGENT_TEMPLATE")
    if not template_name:
        logger.error("AGENT_TEMPLATE environment variable not set")
        raise ValueError("AGENT_TEMPLATE environment variable is required")
    
    runtime = AgentRuntime(template_name)
    await runtime.initialize()
    
    logger.info(f"Agent Runtime started for template: {template_name}")
    
    yield
    
    # Shutdown
    logger.info("Agent Runtime shutting down")


# Create FastAPI app
app = FastAPI(
    title="Agent Runtime",
    description="Kubernetes-based agent runtime for executing tasks",
    version="1.0.0",
    lifespan=lifespan
)


@app.post("/execute", response_model=TaskResponse)
async def execute_task(task_request: TaskRequest):
    """
    Execute a task using the loaded agent template
    
    Args:
        task_request: Task request with input data
        
    Returns:
        Task execution results
    """
    if not runtime or not runtime.template:
        raise HTTPException(status_code=503, detail="Runtime not initialized")
    
    return await runtime.execute_task(task_request)


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint
    
    Returns:
        Health status of the runtime
    """
    if not runtime:
        raise HTTPException(status_code=503, detail="Runtime not initialized")
    
    return runtime.get_health()


@app.get("/template")
async def get_template():
    """
    Get information about the loaded template
    
    Returns:
        Template information
    """
    if not runtime or not runtime.template:
        raise HTTPException(status_code=503, detail="Runtime not initialized")
    
    return {
        "name": runtime.template.name,
        "description": runtime.template.description,
        "provider": runtime.template.provider,
        "model": runtime.template.model,
        "system": runtime.template.system,
        "enabled": runtime.template.enabled,
        "tags": runtime.template.tags
    }


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("AGENT_RUNTIME_PORT", "8000"))
    host = os.getenv("AGENT_RUNTIME_HOST", "0.0.0.0")
    
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info"
    )
