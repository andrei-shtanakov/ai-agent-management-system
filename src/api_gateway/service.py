"""
API Gateway
Main entry point for all API requests
"""

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator, constr, conint
from typing import List, Optional, Dict, Any
import httpx
import os
import re
from pathlib import Path
import sys
import time

# Import structured logging configuration
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from common.logging_config import setup_logging, get_logger

# Import Prometheus metrics
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

# Setup structured logging for API gateway service
log_level = os.getenv("LOG_LEVEL", "INFO")
json_format = os.getenv("LOG_FORMAT", "json").lower() == "json"
setup_logging("api-gateway", log_level=log_level, json_format=json_format)

logger = get_logger(__name__)

# Prometheus metrics
http_requests_total = Counter(
    'http_requests_total',
    'Total number of HTTP requests',
    ['method', 'endpoint', 'status']
)

http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint'],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

http_errors_total = Counter(
    'http_errors_total',
    'Total number of HTTP errors',
    ['method', 'endpoint', 'status']
)

app = FastAPI(
    title="AI Agent Management System API",
    version="1.0.0",
    description="API Gateway for AI Agent Management System"
)

# CORS configuration - validate and parse allowed origins from environment
# IMPORTANT: In production, set CORS_ORIGINS to a comma-separated list of allowed domains
# Example: CORS_ORIGINS="https://app.example.com,https://admin.example.com"
# Never use "*" (allow all origins) in production as it poses a security risk
cors_origins_env = os.getenv("CORS_ORIGINS", "http://localhost:3000")
allowed_origins = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

# Validate that we have at least one origin configured
if not allowed_origins:
    logger.warning("No CORS origins configured, defaulting to localhost:3000")
    allowed_origins = ["http://localhost:3000"]

logger.info(f"CORS configured with allowed origins: {allowed_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Middleware to track metrics
@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    """Track request metrics"""
    start_time = time.time()
    
    # Get endpoint path (remove query params)
    endpoint = request.url.path
    method = request.method
    
    # Process request
    response = await call_next(request)
    
    # Calculate duration
    duration = time.time() - start_time
    
    # Get status code
    status = response.status_code
    
    # Update metrics
    http_requests_total.labels(method=method, endpoint=endpoint, status=status).inc()
    http_request_duration_seconds.labels(method=method, endpoint=endpoint).observe(duration)
    
    # Track errors (4xx and 5xx)
    if status >= 400:
        http_errors_total.labels(method=method, endpoint=endpoint, status=status).inc()
    
    return response


# Service URLs
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8000")
RAG_SERVICE_URL = os.getenv("RAG_SERVICE_URL", "http://rag-service:8000")

# Validation constants
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB in bytes
ALLOWED_FILE_TYPES = {
    'pdf', 'txt', 'md', 'markdown', 'docx', 'doc',
    'json', 'yaml', 'yml', 'csv', 'html', 'htm'
}
MAX_STRING_LENGTH = 10000
MAX_TASK_ID_LENGTH = 255
MAX_COLLECTION_NAME_LENGTH = 100
MAX_AGENT_NAME_LENGTH = 100


def validate_file_path(path: str) -> str:
    """
    Validate file path to prevent directory traversal attacks.
    
    Args:
        path: File path to validate
        
    Returns:
        Validated path
        
    Raises:
        ValueError: If path contains directory traversal patterns
    """
    if not path:
        raise ValueError("File path cannot be empty")
    
    # Check for directory traversal patterns
    dangerous_patterns = ['..', '~', '//', '\\\\', '\x00']
    for pattern in dangerous_patterns:
        if pattern in path:
            raise ValueError(f"Invalid file path: contains forbidden pattern '{pattern}'")
    
    # Check for absolute paths (should be relative)
    if os.path.isabs(path):
        raise ValueError("File path must be relative, not absolute")
    
    # Normalize the path and check it doesn't escape
    try:
        normalized = os.path.normpath(path)
        if normalized.startswith('..') or normalized.startswith('/'):
            raise ValueError("File path attempts to escape allowed directory")
    except Exception as e:
        raise ValueError(f"Invalid file path: {str(e)}")
    
    return path


def validate_file_type(filename: str) -> str:
    """
    Validate file type based on extension.
    
    Args:
        filename: Name of the file
        
    Returns:
        Validated filename
        
    Raises:
        ValueError: If file type is not allowed
    """
    if not filename:
        raise ValueError("Filename cannot be empty")
    
    # Extract extension
    extension = filename.lower().split('.')[-1] if '.' in filename else ''
    
    if extension not in ALLOWED_FILE_TYPES:
        raise ValueError(
            f"File type '.{extension}' not allowed. "
            f"Allowed types: {', '.join(sorted(ALLOWED_FILE_TYPES))}"
        )
    
    return filename


def validate_collection_name(name: str) -> str:
    """
    Validate collection name to ensure it's safe.
    
    Args:
        name: Collection name to validate
        
    Returns:
        Validated name
        
    Raises:
        ValueError: If name is invalid
    """
    if not name:
        raise ValueError("Collection name cannot be empty")
    
    # Only allow alphanumeric, underscore, and hyphen
    if not re.match(r'^[a-zA-Z0-9_-]+$', name):
        raise ValueError(
            "Collection name can only contain letters, numbers, underscores, and hyphens"
        )
    
    if len(name) > MAX_COLLECTION_NAME_LENGTH:
        raise ValueError(f"Collection name too long (max {MAX_COLLECTION_NAME_LENGTH} characters)")
    
    return name


class TaskRequest(BaseModel):
    """Task creation request with validation"""
    task_id: str = Field(
        ..., min_length=1, max_length=MAX_TASK_ID_LENGTH, description="Unique task identifier"
    )
    agent_template: str = Field(
        ..., min_length=1, max_length=MAX_AGENT_NAME_LENGTH, description="Name of the agent template to use"
    )
    input: Dict[str, Any] = Field(..., description="Input data for the task")
    priority: int = Field(0, ge=0, le=10, description="Task priority (0-10)")
    
    @field_validator('agent_template')
    @classmethod
    def validate_agent_template(cls, v: str) -> str:
        """Validate agent template name"""
        v = v.strip()
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError(
                "Agent template name can only contain letters, numbers, underscores, and hyphens"
            )
        return v
    
    @field_validator('input')
    @classmethod
    def validate_input_size(cls, v: Dict[str, Any]) -> Dict[str, Any]:
        """Validate input data is not too large"""
        import json
        input_str = json.dumps(v)
        if len(input_str) > MAX_STRING_LENGTH:
            raise ValueError(f"Input data too large (max {MAX_STRING_LENGTH} characters)")
        return v


class ConcurrentTaskRequest(BaseModel):
    """Concurrent task request with validation"""
    task_id: str = Field(
        ..., min_length=1, max_length=MAX_TASK_ID_LENGTH, description="Unique task identifier"
    )
    agent_templates: List[str] = Field(
        ..., min_length=1, max_length=10, description="List of agent templates (1-10)"
    )
    input: Dict[str, Any] = Field(..., description="Input data for the task")
    evaluation_strategy: str = Field(
        "best_of", pattern=r'^(best_of|consensus|majority_vote)$', description="Strategy for evaluating results"
    )
    timeout: int = Field(300, ge=10, le=3600, description="Timeout in seconds (10-3600)")
    
    @field_validator('agent_templates')
    @classmethod
    def validate_agent_templates(cls, v: List[str]) -> List[str]:
        """Validate agent template names"""
        for template in v:
            template = template.strip()
            if not re.match(r'^[a-zA-Z0-9_-]+$', template):
                raise ValueError(
                    f"Agent template name '{template}' can only contain letters, numbers, underscores, and hyphens"
                )
        return v
    
    @field_validator('input')
    @classmethod
    def validate_input_size(cls, v: Dict[str, Any]) -> Dict[str, Any]:
        """Validate input data is not too large"""
        import json
        input_str = json.dumps(v)
        if len(input_str) > MAX_STRING_LENGTH:
            raise ValueError(f"Input data too large (max {MAX_STRING_LENGTH} characters)")
        return v


class AgentGenerationRequest(BaseModel):
    """Agent template generation request with validation"""
    requirements: str = Field(
        ..., min_length=10, max_length=MAX_STRING_LENGTH, description="Requirements for the agent (10-10000 characters)"
    )
    name: str = Field(
        ..., min_length=1, max_length=MAX_AGENT_NAME_LENGTH, description="Name for the agent"
    )
    tools: Optional[List[str]] = Field(
        None, max_length=20, description="List of tools (max 20)"
    )
    
    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate agent name"""
        v = v.strip()
        if not re.match(r'^[a-zA-Z0-9_-]+$', v):
            raise ValueError(
                "Agent name can only contain letters, numbers, underscores, and hyphens"
            )
        return v


class RAGSearchRequest(BaseModel):
    """RAG search request with validation"""
    query: str = Field(
        ..., min_length=1, max_length=MAX_STRING_LENGTH, description="Search query"
    )
    collection: str = Field(
        "default", min_length=1, max_length=MAX_COLLECTION_NAME_LENGTH, description="Collection name"
    )
    top_k: int = Field(5, ge=1, le=100, description="Number of results to return (1-100)")
    
    @field_validator('collection')
    @classmethod
    def validate_collection(cls, v: str) -> str:
        """Validate collection name"""
        v = v.strip()
        return validate_collection_name(v)


class RAGIndexRequest(BaseModel):
    """RAG index request with validation"""
    collection: str = Field(
        ..., min_length=1, max_length=MAX_COLLECTION_NAME_LENGTH, description="Collection name"
    )
    documents_path: str = Field(
        ..., min_length=1, max_length=500, description="Path to documents directory"
    )
    
    @field_validator('collection')
    @classmethod
    def validate_collection(cls, v: str) -> str:
        """Validate collection name"""
        v = v.strip()
        return validate_collection_name(v)
    
    @field_validator('documents_path')
    @classmethod
    def validate_path(cls, v: str) -> str:
        """Validate documents path"""
        v = v.strip()
        return validate_file_path(v)


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "api-gateway"}


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/agents")
async def list_agents():
    """List all active agents"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ORCHESTRATOR_URL}/agents")
            return response.json()
    except Exception as e:
        logger.error(f"Error listing agents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/agents/{agent_id}")
async def get_agent(agent_id: str):
    """Get specific agent details"""
    # Validate agent_id format
    if not re.match(r'^[a-zA-Z0-9_-]+$', agent_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid agent_id format. Only letters, numbers, underscores, and hyphens allowed"
        )
    if len(agent_id) > MAX_AGENT_NAME_LENGTH:
        raise HTTPException(status_code=400, detail=f"agent_id too long (max {MAX_AGENT_NAME_LENGTH} characters)")
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ORCHESTRATOR_URL}/agents/{agent_id}")
            return response.json()
    except Exception as e:
        logger.error(f"Error getting agent {agent_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/tasks")
async def create_task(request: TaskRequest):
    """Create and execute a task"""
    try:
        # Transform API Gateway format to Orchestrator format
        orchestrator_request = {
            "task_id": request.task_id,
            "template_name": request.agent_template,  # agent_template -> template_name
            "input_data": request.input,  # input -> input_data
            "priority": request.priority
        }
        
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/tasks",
                json=orchestrator_request
            )
            return response.json()
    except Exception as e:
        logger.error(f"Error creating task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/tasks/concurrent")
async def create_concurrent_task(request: ConcurrentTaskRequest):
    """Create and execute a concurrent task with multiple agents"""
    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/tasks/concurrent",
                json=request.model_dump()
            )
            return response.json()
    except Exception as e:
        logger.error(f"Error creating concurrent task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/tasks/{task_id}")
async def get_task_status(task_id: str):
    """Get task status"""
    # Validate task_id format
    if not task_id or len(task_id) > MAX_TASK_ID_LENGTH:
        raise HTTPException(status_code=400, detail=f"Invalid task_id (max {MAX_TASK_ID_LENGTH} characters)")
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ORCHESTRATOR_URL}/tasks/{task_id}")
            return response.json()
    except Exception as e:
        logger.error(f"Error getting task status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/agents/generate")
async def generate_agent(request: AgentGenerationRequest):
    """Generate new agent template"""
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/agents/generate",
                json=request.model_dump()
            )
            return response.json()
    except Exception as e:
        logger.error(f"Error generating agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/agents/{agent_id}/stop")
async def stop_agent(agent_id: str):
    """Stop an agent"""
    # Validate agent_id format
    if not re.match(r'^[a-zA-Z0-9_-]+$', agent_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid agent_id format. Only letters, numbers, underscores, and hyphens allowed"
        )
    if len(agent_id) > MAX_AGENT_NAME_LENGTH:
        raise HTTPException(status_code=400, detail=f"agent_id too long (max {MAX_AGENT_NAME_LENGTH} characters)")
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/agents/{agent_id}/stop"
            )
            return response.json()
    except Exception as e:
        logger.error(f"Error stopping agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/agents/{agent_id}/pause")
async def pause_agent(agent_id: str):
    """Pause an agent"""
    # Validate agent_id format
    if not re.match(r'^[a-zA-Z0-9_-]+$', agent_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid agent_id format. Only letters, numbers, underscores, and hyphens allowed"
        )
    if len(agent_id) > MAX_AGENT_NAME_LENGTH:
        raise HTTPException(status_code=400, detail=f"agent_id too long (max {MAX_AGENT_NAME_LENGTH} characters)")
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/agents/{agent_id}/pause"
            )
            return response.json()
    except Exception as e:
        logger.error(f"Error pausing agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/agents/{agent_id}/resume")
async def resume_agent(agent_id: str):
    """Resume a paused agent"""
    # Validate agent_id format
    if not re.match(r'^[a-zA-Z0-9_-]+$', agent_id):
        raise HTTPException(
            status_code=400,
            detail="Invalid agent_id format. Only letters, numbers, underscores, and hyphens allowed"
        )
    if len(agent_id) > MAX_AGENT_NAME_LENGTH:
        raise HTTPException(status_code=400, detail=f"agent_id too long (max {MAX_AGENT_NAME_LENGTH} characters)")
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ORCHESTRATOR_URL}/agents/{agent_id}/resume"
            )
            return response.json()
    except Exception as e:
        logger.error(f"Error resuming agent: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# RAG endpoints
@app.post("/api/rag/search")
async def rag_search(request: RAGSearchRequest):
    """Search in RAG knowledge base with validated input"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{RAG_SERVICE_URL}/search",
                json=request.model_dump()
            )
            return response.json()
    except Exception as e:
        logger.error(f"Error in RAG search: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/index")
async def index_documents(request: RAGIndexRequest):
    """Index documents into RAG with validated input"""
    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            response = await client.post(
                f"{RAG_SERVICE_URL}/documents/index",
                json=request.model_dump()
            )
            return response.json()
    except Exception as e:
        logger.error(f"Error indexing documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/rag/upload")
async def upload_document(
    file: UploadFile = File(...),
    collection: str = Form("default")
):
    """
    Upload and index a document with file size and type validation.
    
    Args:
        file: Document file to upload
        collection: Collection name to index into
        
    Returns:
        Upload result
        
    Raises:
        HTTPException: If validation fails or upload errors
    """
    try:
        # Validate collection name
        try:
            collection = validate_collection_name(collection)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        
        # Validate file type
        try:
            validate_file_type(file.filename)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        
        # Read file and validate size
        content = await file.read()
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum size is {MAX_FILE_SIZE / (1024*1024):.0f}MB"
            )
        
        if len(content) == 0:
            raise HTTPException(status_code=400, detail="File is empty")
        
        # Forward to RAG service
        files = {"file": (file.filename, content, file.content_type)}
        data = {"collection": collection}
        
        async with httpx.AsyncClient(timeout=600.0) as client:
            response = await client.post(
                f"{RAG_SERVICE_URL}/documents/upload",
                files=files,
                data=data
            )
            return response.json()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/templates")
async def list_templates():
    """List all available agent templates"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ORCHESTRATOR_URL}/templates")
            return response.json()
    except Exception as e:
        logger.error(f"Error listing templates: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/metrics")
async def get_metrics():
    """Get system metrics"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ORCHESTRATOR_URL}/metrics")
            return response.json()
    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """Custom HTTP exception handler"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status_code": exc.status_code
        }
    )


from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Custom validation exception handler for better error messages"""
    errors = []
    for error in exc.errors():
        field = " -> ".join(str(loc) for loc in error["loc"])
        message = error["msg"]
        errors.append(f"{field}: {message}")
    
    return JSONResponse(
        status_code=400,
        content={
            "error": "Validation error",
            "details": errors,
            "status_code": 400
        }
    )


@app.exception_handler(ValidationError)
async def pydantic_validation_exception_handler(request: Request, exc: ValidationError):
    """Custom Pydantic validation exception handler"""
    errors = []
    for error in exc.errors():
        field = " -> ".join(str(loc) for loc in error["loc"])
        message = error["msg"]
        errors.append(f"{field}: {message}")
    
    return JSONResponse(
        status_code=400,
        content={
            "error": "Validation error",
            "details": errors,
            "status_code": 400
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
