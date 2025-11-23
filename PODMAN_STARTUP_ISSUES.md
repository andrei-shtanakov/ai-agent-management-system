# Podman Startup Issues - Task 20.2

## Issues Found

### 1. RAG Service Failing to Start
**Error:** `ValueError: Duplicated timeseries in CollectorRegistry`

**Root Cause:** When running `python -m rag_service.service`, the module was being imported twice:
1. Once when Python loads the module as `__main__`
2. Again when uvicorn loads it via the string path `"src.rag_service.service:app"`

This caused Prometheus metrics to be registered twice, resulting in the duplicate timeseries error.

**Fix Applied:** Changed `uvicorn.run()` to pass the `app` object directly instead of a string path:
```python
# Before:
uvicorn.run("src.rag_service.service:app", ...)

# After:
uvicorn.run(app, ...)  # Pass app object directly
```

### 2. Orchestrator, API Gateway, Web UI Not Starting
**Root Cause:** Service dependency chain failure

**Dependency Chain:**
```
postgres, redis, rabbitmq, qdrant (base services)
    ↓
embedding-service (depends on redis)
    ↓
rag-service (depends on postgres, qdrant, embedding-service)
    ↓
orchestrator (depends on postgres, redis, rabbitmq, rag-service - ALL HEALTHY)
    ↓
api-gateway (depends on orchestrator, rag-service - BOTH HEALTHY)
    ↓
web-ui (depends on api-gateway, human-proxy)
```

Since RAG service was failing, orchestrator couldn't start (waits for `rag-service: condition: service_healthy`).
Since orchestrator wasn't starting, api-gateway couldn't start.
Since api-gateway wasn't starting, web-ui couldn't start.

**Fix:** Once RAG service is fixed and healthy, the entire chain should start successfully.

## Services Status Before Fix

```
✓ postgres - Up and healthy
✓ redis - Up and healthy  
✓ rabbitmq - Up and healthy
⚠ qdrant - Up but unhealthy (actually running fine, health check issue)
⚠ embedding-service - Up but unhealthy (actually running fine)
✗ rag-service - Exited with error (1) - BLOCKING ISSUE
✗ orchestrator - Created but not started (waiting for rag-service)
✗ api-gateway - Created but not started (waiting for orchestrator)
✗ web-ui - Created but not started (waiting for api-gateway)
✓ human-proxy - Up and healthy
✓ prometheus - Up
```

## Next Steps

1. Rebuild the RAG service with the fix:
   ```bash
   podman-compose build rag-service
   ```

2. Start all services:
   ```bash
   podman-compose up -d
   ```

3. Monitor startup (services will start in dependency order):
   ```bash
   podman-compose ps
   watch -n 2 'podman-compose ps'
   ```

4. Check logs if any service fails:
   ```bash
   podman logs agent-rag
   podman logs agent-orchestrator
   podman logs agent-api-gateway
   podman logs agent-web-ui
   ```

5. Verify health checks:
   ```bash
   # Check RAG service
   curl http://localhost:8000/health  # via api-gateway
   
   # Check orchestrator (internal)
   podman exec agent-orchestrator curl http://localhost:8000/health
   
   # Check all services
   podman inspect agent-rag | grep -A 5 Health
   podman inspect agent-orchestrator | grep -A 5 Health
   podman inspect agent-api-gateway | grep -A 5 Health
   ```

## Alternative: Use the Helper Script

I've created a helper script that does all of this:
```bash
./restart-services.sh
```

This script will:
- Rebuild the RAG service
- Start all services
- Wait for startup
- Show status of all services
- Show health status where available

## Expected Result

After the fix, all services should start in this order:
1. Base services (postgres, redis, rabbitmq, qdrant) - ~10 seconds
2. Embedding service - ~30 seconds (model loading)
3. RAG service - ~10 seconds
4. Orchestrator - ~15 seconds
5. API Gateway - ~5 seconds
6. Web UI - ~5 seconds
7. Human Proxy - ~5 seconds (already running)

Total startup time: ~80-90 seconds

All services should show "Up" status and health checks should pass.
