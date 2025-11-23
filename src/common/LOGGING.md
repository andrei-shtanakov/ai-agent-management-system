# Structured Logging Configuration

This module provides centralized logging configuration for all services in the AI Agent Management System.

## Features

- **Structured JSON Logging**: All logs are formatted as JSON for easy parsing and analysis
- **Sensitive Data Filtering**: Automatically redacts API keys, passwords, tokens, and other sensitive information
- **Context Management**: Add extra fields to logs (request_id, agent_id, etc.)
- **Consistent Format**: All services use the same logging format

## Usage

### Basic Setup

```python
from common.logging_config import setup_logging, get_logger

# Setup logging for your service
setup_logging("my-service", log_level="INFO", json_format=True)

# Get a logger instance
logger = get_logger(__name__)

# Use the logger
logger.info("Service started")
logger.error("An error occurred")
```

### Environment Variables

Configure logging behavior with environment variables:

- `LOG_LEVEL`: Set logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL). Default: INFO
- `LOG_FORMAT`: Set to "json" for JSON format, anything else for plain text. Default: json

Example:
```bash
export LOG_LEVEL=DEBUG
export LOG_FORMAT=json
```

### Adding Context to Logs

Use `LogContext` to add extra fields to all logs within a context:

```python
from common.logging_config import LogContext

with LogContext(logger, request_id="req-123", agent_id="agent-456"):
    logger.info("Processing request")  # Will include request_id and agent_id
    logger.info("Request completed")   # Will include request_id and agent_id
```

### Sensitive Data Filtering

The following patterns are automatically redacted from logs:

- **API Keys**: `api_key=...`, `anthropic_api_key=...`, `openai_api_key=...`
- **Passwords**: `password=...`, `passwd=...`, `pwd=...`
- **Tokens**: `token=...`, `bearer ...`, `authorization: bearer ...`
- **Connection Strings**: Passwords in URLs like `postgresql://user:password@host/db`
- **Secret Keys**: `secret_key=...`, `private_key=...`

Example:
```python
logger.info("Connecting with api_key=sk-1234567890")
# Output: "Connecting with api_key=***REDACTED***"

logger.info("Database password=mysecret")
# Output: "Database password=***REDACTED***"
```

## Log Format

### JSON Format (Production)

```json
{
  "timestamp": "2025-11-22T12:00:00.000000+00:00",
  "level": "INFO",
  "logger": "my-service",
  "message": "Processing request",
  "request_id": "req-123",
  "agent_id": "agent-456",
  "location": {
    "file": "/path/to/file.py",
    "line": 42,
    "function": "process_request"
  }
}
```

### Plain Text Format (Development)

```
2025-11-22 12:00:00,000 - my-service - INFO - Processing request
```

## Service Integration

All services are configured to use structured logging:

- **Orchestrator**: `orchestrator` service name
- **API Gateway**: `api-gateway` service name
- **Human Proxy**: `human-proxy` service name
- **RAG Service**: `rag-service` service name
- **Embedding Service**: `embedding-service` service name

## Testing

Run the logging tests:

```bash
pytest tests/test_logging_config.py -v
```

Run the demo:

```bash
python examples/logging_demo.py
```

## Security Considerations

- Sensitive data is filtered before being written to logs
- Patterns are designed to catch common sensitive data formats
- If you need to add custom patterns, modify `SENSITIVE_PATTERNS` in `logging_config.py`
- Always review logs to ensure no sensitive data is leaked

## Best Practices

1. **Use appropriate log levels**:
   - DEBUG: Detailed diagnostic information
   - INFO: General informational messages
   - WARNING: Warning messages for potentially harmful situations
   - ERROR: Error messages for serious problems
   - CRITICAL: Critical messages for very serious errors

2. **Add context when available**:
   ```python
   with LogContext(logger, request_id=request_id, user_id=user_id):
       # All logs here will include request_id and user_id
   ```

3. **Don't log sensitive data directly**:
   - The filter will catch common patterns, but be cautious
   - Avoid logging full request/response bodies that might contain sensitive data

4. **Use structured logging fields**:
   ```python
   logger.info("Task completed", extra={
       "task_id": task_id,
       "duration_ms": duration,
       "status": "success"
   })
   ```

## Troubleshooting

### Logs not appearing

Check that logging is initialized:
```python
setup_logging("my-service", log_level="DEBUG")
```

### Sensitive data not being filtered

Verify the pattern matches your data format. Add custom patterns if needed:
```python
from common.logging_config import SensitiveDataFilter

# Add custom pattern
SensitiveDataFilter.SENSITIVE_PATTERNS.append(
    (re.compile(r'(my_secret["\s:=]+)([^\s,}"\']+)', re.IGNORECASE), r'\1***REDACTED***')
)
```

### JSON parsing errors

Ensure `json_format=True` is set:
```python
setup_logging("my-service", json_format=True)
```

## Performance

- Filtering adds minimal overhead (< 1ms per log message)
- JSON formatting is efficient
- Use appropriate log levels to reduce log volume in production
