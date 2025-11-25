# API Documentation

## Overview

The AI Agent Management System provides a comprehensive REST API for managing agents, executing tasks, and performing semantic search. All services use FastAPI with automatic OpenAPI/Swagger documentation.

## API Endpoints

### Access Documentation

Each service provides interactive API documentation:

- **API Gateway**: http://localhost:8000/docs
- **Orchestrator**: http://localhost:8003/docs  
- **Human Proxy**: http://localhost:8004/docs
- **RAG Service**: http://localhost:8002/docs
- **Embedding Service**: http://localhost:8005/docs

### Alternative Documentation Format

- **ReDoc format**: Replace `/docs` with `/redoc` for any service
- **OpenAPI JSON**: Replace `/docs` with `/openapi.json` for raw schema

## API Gateway Endpoints

The API Gateway is the main entry point for all client requests.

### Health & Monitoring

#### GET /health
Health check endpoint

**Response:**
```json
{
  "status": "healthy",
  "service": "api-gateway"
}
```

#### GET /metrics
Prometheus metrics endpoint

**Response:** Prometheus text format

### Agent Management

#### GET /api/agents
List all active agents

**Response:**
```json
{
  "agents": [
    {
      "id": "agent-uuid",
      "name": "research_agent-abc123",
      "template_name": "research_agent",
      "status": "idle",
      "created_at": "2025-01-01T12:00:00Z"
    }
  ]
}
```

#### GET /api/agents/{agent_id}
Get specific agent details

**Parameters:**
- `agent_id` (path): Agent identifier

**Response:**
```json
{
  "id": "agent-uuid",
  "name": "research_agent-abc123",
  "template_name": "research_agent",
  "status": "idle",
  "config": {
    "model": "claude-sonnet-4-20250514",
    "temperature": 0.7
  }
}
```

#### POST /api/agents/{agent_id}/stop
Stop an agent

**Parameters:**
- `agent_id` (path): Agent identifier

**Response:**
```json
{
  "message": "Agent stopped successfully"
}
```

#### POST /api/agents/{agent_id}/pause
Pause an agent

#### POST /api/agents/{agent_id}/resume
Resume a paused agent

### Task Execution

#### POST /api/tasks
Create and execute a task

**Request Body:**
```json
{
  "task_id": "task-001",
  "agent_template": "research_agent",
  "input": {
    "query": "Find information about AI agents"
  },
  "priority": 5
}
```

**Validation:**
- `task_id`: 1-255 characters, alphanumeric with underscores/hyphens
- `agent_template`: 1-100 characters, alphanumeric with underscores/hyphens
- `input`: Max 10,000 characters when serialized
- `priority`: 0-10

**Response:**
```json
{
  "task_id": "task-001",
  "status": "completed",
  "result": {
    "findings": "...",
    "sources": ["..."]
  }
}
```

#### POST /api/tasks/concurrent
Execute task with multiple agents concurrently

**Request Body:**
```json
{
  "task_id": "concurrent-001",
  "agent_templates": ["research_agent", "research_agent", "research_agent"],
  "input": {
    "query": "Compare top AI frameworks"
  },
  "evaluation_strategy": "best_of",
  "timeout": 300
}
```

**Validation:**
- `agent_templates`: 1-10 templates
- `evaluation_strategy`: "best_of", "consensus", or "majority_vote"
- `timeout`: 10-3600 seconds

**Response:**
```json
{
  "strategy": "best_of",
  "best_result": {...},
  "reasoning": "...",
  "all_results": [...]
}
```

#### GET /api/tasks/{task_id}
Get task status

**Parameters:**
- `task_id` (path): Task identifier

**Response:**
```json
{
  "task_id": "task-001",
  "status": "running",
  "agent_id": "agent-uuid",
  "started_at": "2025-01-01T12:00:00Z"
}
```

### Agent Generation

#### POST /api/agents/generate
Generate new agent template dynamically

**Request Body:**
```json
{
  "requirements": "Create an agent for analyzing financial reports...",
  "name": "finance_analyst",
  "tools": ["code_execution", "data_visualization"]
}
```

**Validation:**
- `requirements`: 10-10,000 characters
- `name`: 1-100 characters, alphanumeric with underscores/hyphens
- `tools`: Max 20 tools

**Response:**
```json
{
  "template": {...},
  "message": "Agent template created successfully"
}
```

### Template Management

#### GET /api/templates
List all available agent templates

**Response:**
```json
{
  "templates": [
    {
      "name": "research_agent",
      "description": "Deep research specialist",
      "system": false,
      "enabled": true
    }
  ]
}
```

### RAG Operations

#### POST /api/rag/search
Search in RAG knowledge base

**Request Body:**
```json
{
  "query": "How to configure monitoring?",
  "collection": "documentation",
  "top_k": 5
}
```

**Validation:**
- `query`: 1-10,000 characters
- `collection`: 1-100 characters, alphanumeric with underscores/hyphens
- `top_k`: 1-100

**Response:**
```json
{
  "query": "How to configure monitoring?",
  "results": [
    {
      "id": "chunk-uuid",
      "score": 0.95,
      "text": "...",
      "metadata": {...},
      "filename": "monitoring.md"
    }
  ],
  "count": 5,
  "search_time_ms": 45.2
}
```

#### POST /api/rag/index
Index documents into RAG

**Request Body:**
```json
{
  "collection": "documentation",
  "documents_path": "/documents"
}
```

**Validation:**
- `collection`: 1-100 characters, alphanumeric with underscores/hyphens
- `documents_path`: Relative path, no directory traversal

**Response:**
```json
{
  "indexed_count": 10,
  "collection": "documentation",
  "message": "Documents indexed successfully"
}
```

#### POST /api/rag/upload
Upload and index a single document

**Form Data:**
- `file`: Document file (PDF, TXT, MD, DOCX, etc.)
- `collection`: Collection name (default: "default")

**Validation:**
- File size: Max 100MB
- File types: pdf, txt, md, markdown, docx, doc, json, yaml, yml, csv, html, htm

**Response:**
```json
{
  "document_id": "doc-uuid",
  "collection_name": "documentation",
  "filename": "guide.pdf",
  "chunk_count": 25,
  "message": "Successfully indexed guide.pdf"
}
```

### System Metrics

#### GET /api/metrics
Get system metrics

**Response:**
```json
{
  "active_agents": 5,
  "tasks_completed": 150,
  "tasks_failed": 2,
  "average_task_duration": 12.5
}
```

## RAG Service Endpoints

Direct access to RAG service (typically through API Gateway).

### Document Management

#### POST /documents/index
Index a document

**Form Data:**
- `file`: Document file
- `collection_name`: Collection name
- `chunking_strategy`: "fixed_size", "sentence", or "paragraph" (default: "fixed_size")
- `chunk_size`: 100-2000 (default: 512)
- `overlap`: 0-500 (default: 50)

**Response:**
```json
{
  "document_id": "doc-uuid",
  "collection_name": "docs",
  "filename": "document.pdf",
  "file_type": "pdf",
  "chunk_count": 42,
  "indexed_at": "2025-01-01T12:00:00Z",
  "message": "Successfully indexed document.pdf"
}
```

#### POST /search
Semantic search

**Request Body:**
```json
{
  "collection_name": "docs",
  "query": "search query",
  "top_k": 5,
  "score_threshold": 0.7,
  "filters": {"author": "John"}
}
```

**Response:**
```json
{
  "query": "search query",
  "results": [...],
  "count": 5,
  "search_time_ms": 45.2
}
```

#### GET /collections
List all collections

**Response:**
```json
["documentation", "knowledge_base", "reports"]
```

#### GET /collections/{collection_name}
Get collection information

**Response:**
```json
{
  "name": "documentation",
  "vectors_count": 1500,
  "points_count": 1500,
  "status": "green"
}
```

#### DELETE /collections/{collection_name}
Delete a collection

**Response:**
```json
{
  "message": "Collection 'documentation' deleted successfully"
}
```

## Human Proxy Endpoints

### WebSocket Connection

#### WS /ws/{client_id}
WebSocket endpoint for real-time communication

**Connection:**
```javascript
const ws = new WebSocket('ws://localhost:8004/ws/operator-123');
```

**Message Types:**

**Approval Request (from system):**
```json
{
  "type": "approval_request",
  "data": {
    "request_id": "req-uuid",
    "agent_id": "agent-uuid",
    "agent_name": "research_agent",
    "action": "Execute expensive API call",
    "context": {...},
    "estimated_cost": 0.75,
    "timeout_seconds": 300
  }
}
```

**Approval Response (from operator):**
```json
{
  "type": "approval_response",
  "request_id": "req-uuid",
  "approved": true,
  "feedback": "Approved for research purposes"
}
```

**Agent Message (from system):**
```json
{
  "type": "agent_message",
  "data": {
    "message_id": "msg-uuid",
    "agent_id": "agent-uuid",
    "agent_name": "research_agent",
    "content": "Found 10 relevant sources",
    "timestamp": "2025-01-01T12:00:00Z"
  }
}
```

**Ping/Pong (keepalive):**
```json
{
  "type": "ping"
}
```

### REST Endpoints

#### POST /api/approval/request
Request approval (called by agents)

**Request Body:**
```json
{
  "request_id": "req-uuid",
  "agent_id": "agent-uuid",
  "agent_name": "research_agent",
  "action": "Execute expensive operation",
  "context": {...},
  "estimated_cost": 0.50,
  "timeout_seconds": 300
}
```

**Response:**
```json
{
  "request_id": "req-uuid",
  "approved": true,
  "feedback": "Approved",
  "timestamp": "2025-01-01T12:00:00Z"
}
```

#### POST /api/message/send
Send message to human

**Request Body:**
```json
{
  "agent_id": "agent-uuid",
  "agent_name": "research_agent",
  "content": "Task completed successfully",
  "metadata": {...}
}
```

**Response:**
```json
{
  "message_id": "msg-uuid",
  "status": "sent"
}
```

#### GET /api/messages
Get message history

**Query Parameters:**
- `limit`: Number of messages (default: 50)

**Response:**
```json
{
  "messages": [...],
  "total": 50
}
```

#### GET /api/approvals/pending
Get pending approval requests

**Response:**
```json
{
  "pending": [...],
  "count": 2
}
```

#### GET /api/connections
Get active WebSocket connections

**Response:**
```json
{
  "active_connections": ["operator-1", "operator-2"],
  "count": 2
}
```

## Error Responses

All endpoints return consistent error responses:

```json
{
  "error": "Error message",
  "details": ["field1: validation error", "field2: validation error"],
  "status_code": 400
}
```

### Common Status Codes

- `200 OK`: Success
- `400 Bad Request`: Validation error or invalid input
- `404 Not Found`: Resource not found
- `413 Payload Too Large`: File too large (>100MB)
- `500 Internal Server Error`: Server error
- `503 Service Unavailable`: Service not initialized or unavailable

## Authentication

Currently, the system does not implement authentication. For production use:

1. Add API key authentication
2. Implement OAuth2/JWT tokens
3. Use API Gateway authentication middleware
4. Configure CORS properly for your domain

## Rate Limiting

No rate limiting is currently implemented. For production:

1. Add rate limiting middleware
2. Configure per-endpoint limits
3. Implement token bucket or sliding window
4. Return `429 Too Many Requests` when exceeded

## Best Practices

### Task Execution

1. **Use unique task IDs**: Prevents conflicts and enables tracking
2. **Set appropriate timeouts**: Default is 300s, adjust based on task complexity
3. **Handle errors gracefully**: Check task status and handle failures
4. **Use concurrent execution wisely**: Don't exceed max_concurrent_agents

### RAG Operations

1. **Choose appropriate chunk size**: 512 tokens works well for most documents
2. **Use overlap**: 50-100 tokens overlap improves context
3. **Filter by metadata**: Use filters to narrow search scope
4. **Set score threshold**: Filter low-quality results (0.7+ recommended)

### WebSocket Communication

1. **Implement reconnection logic**: Handle disconnects gracefully
2. **Send periodic pings**: Keep connection alive
3. **Handle multiple operators**: First responder wins for approvals
4. **Set reasonable timeouts**: 300s default, adjust as needed

## Examples

See the `/examples` directory for complete working examples:

- `examples/agent_factory_demo.py` - Agent creation
- `examples/rag_service_demo.py` - Document indexing and search
- `examples/human_proxy_demo.py` - Human-in-the-loop workflow
- `examples/human_proxy_client.html` - WebSocket client

## OpenAPI Schema

Download the complete OpenAPI schema:

```bash
# API Gateway
curl http://localhost:8000/openapi.json > api-gateway-schema.json

# RAG Service
curl http://localhost:8002/openapi.json > rag-service-schema.json

# Human Proxy
curl http://localhost:8004/openapi.json > human-proxy-schema.json
```

## Testing

Test endpoints using the interactive documentation:

1. Open http://localhost:8000/docs
2. Click "Try it out" on any endpoint
3. Fill in parameters
4. Click "Execute"
5. View response

Or use curl:

```bash
# Health check
curl http://localhost:8000/health

# List agents
curl http://localhost:8000/api/agents

# Create task
curl -X POST http://localhost:8000/api/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "task_id": "test-001",
    "agent_template": "research_agent",
    "input": {"query": "test query"},
    "priority": 5
  }'
```

## Support

For API questions or issues:

1. Check the interactive documentation at `/docs`
2. Review examples in `/examples` directory
3. Check logs: `kubectl (Kubernetes) logs <service-name>`
4. Create an issue with API request/response details
