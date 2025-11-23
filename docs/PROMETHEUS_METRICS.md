# Prometheus Metrics Implementation

This document describes the Prometheus metrics implementation across all services in the AI Agent Management System.

## Overview

All services now expose Prometheus metrics via a `/metrics` endpoint that can be scraped by Prometheus for monitoring and alerting.

## Metrics by Service

### 1. Orchestrator Service

**Endpoint:** `http://orchestrator:8000/metrics`

**Metrics:**

- `active_agents_count` (Gauge)
  - Description: Number of currently active agents
  - Updated when agents are created or stopped

- `tasks_total` (Counter)
  - Description: Total number of tasks processed
  - Labels: `status` (completed, failed, timeout)
  - Incremented when tasks complete, fail, or timeout

- `task_duration_seconds` (Histogram)
  - Description: Task execution duration in seconds
  - Buckets: [0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0]
  - Recorded for all task executions

- `task_cost_total` (Counter)
  - Description: Total cost of tasks in USD
  - Incremented when task results include cost information

### 2. API Gateway Service

**Endpoint:** `http://api-gateway:8000/metrics`

**Metrics:**

- `http_requests_total` (Counter)
  - Description: Total number of HTTP requests
  - Labels: `method`, `endpoint`, `status`
  - Incremented for every HTTP request

- `http_request_duration_seconds` (Histogram)
  - Description: HTTP request duration in seconds
  - Labels: `method`, `endpoint`
  - Buckets: [0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
  - Recorded for all HTTP requests

- `http_errors_total` (Counter)
  - Description: Total number of HTTP errors (4xx and 5xx)
  - Labels: `method`, `endpoint`, `status`
  - Incremented for error responses

**Implementation:**
- Uses middleware to automatically track all HTTP requests
- No manual instrumentation needed for new endpoints

### 3. Human Proxy Service

**Endpoint:** `http://human-proxy:8000/metrics`

**Metrics:**

- `websocket_connections` (Gauge)
  - Description: Number of active WebSocket connections
  - Updated when operators connect or disconnect

- `approval_requests_total` (Counter)
  - Description: Total number of approval requests
  - Labels: `status` (approved, rejected, timeout)
  - Incremented when approval requests are processed

- `approval_duration_seconds` (Histogram)
  - Description: Approval request duration in seconds
  - Buckets: [1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0]
  - Recorded for all approval requests

### 4. RAG Service

**Endpoint:** `http://rag-service:8002/metrics`

**Metrics:**

- `documents_indexed_total` (Counter)
  - Description: Total number of documents indexed
  - Incremented when documents are successfully indexed

- `search_requests_total` (Counter)
  - Description: Total number of search requests
  - Incremented for each search operation

- `search_duration_seconds` (Histogram)
  - Description: Search request duration in seconds
  - Buckets: [0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
  - Recorded for all search operations

- `embedding_requests_total` (Counter)
  - Description: Total number of embedding requests sent to embedding service
  - Incremented for query vectorization and document chunk embedding

## Prometheus Configuration

The Prometheus configuration file (`monitoring/prometheus.yml`) should include scrape configs for all services:

```yaml
scrape_configs:
  - job_name: 'orchestrator'
    static_configs:
      - targets: ['orchestrator:8000']
    scrape_interval: 15s

  - job_name: 'api-gateway'
    static_configs:
      - targets: ['api-gateway:8000']
    scrape_interval: 15s

  - job_name: 'human-proxy'
    static_configs:
      - targets: ['human-proxy:8000']
    scrape_interval: 15s

  - job_name: 'rag-service'
    static_configs:
      - targets: ['rag-service:8002']
    scrape_interval: 15s
```

## Grafana Dashboards

Key metrics to visualize in Grafana:

### System Overview
- Active agents count (gauge)
- Total tasks by status (counter rate)
- HTTP request rate (counter rate)
- WebSocket connections (gauge)

### Performance
- Task duration percentiles (p50, p95, p99)
- HTTP request duration percentiles
- Search duration percentiles
- Approval duration percentiles

### Errors
- HTTP error rate by endpoint
- Task failure rate
- Approval timeout rate

### Resource Usage
- Documents indexed over time
- Search requests per second
- Embedding requests per second
- Task cost over time

## Example Queries

### PromQL Examples

**Task completion rate:**
```promql
rate(tasks_total{status="completed"}[5m])
```

**Task failure rate:**
```promql
rate(tasks_total{status="failed"}[5m])
```

**Average task duration:**
```promql
rate(task_duration_seconds_sum[5m]) / rate(task_duration_seconds_count[5m])
```

**HTTP error rate:**
```promql
rate(http_errors_total[5m])
```

**Active agents:**
```promql
active_agents_count
```

**Search latency p95:**
```promql
histogram_quantile(0.95, rate(search_duration_seconds_bucket[5m]))
```

**Approval timeout rate:**
```promql
rate(approval_requests_total{status="timeout"}[5m])
```

## Testing

Tests are available in `tests/test_prometheus_metrics.py` to verify:
- All services expose `/metrics` endpoint
- Metrics are in Prometheus format
- Metrics are properly tracked (for API Gateway)

Run tests:
```bash
pytest tests/test_prometheus_metrics.py -v
```

## Dependencies

- `prometheus-client==0.19.0` (already in requirements.txt)

## Health Checks

All services also expose `/health` endpoints that can be used for health checks:
- `http://orchestrator:8000/health`
- `http://api-gateway:8000/health`
- `http://human-proxy:8000/health`
- `http://rag-service:8002/health`

## Next Steps

1. Configure Prometheus to scrape all service endpoints
2. Create Grafana dashboards for visualization
3. Set up alerting rules for critical metrics:
   - High error rates
   - High task failure rates
   - Long approval timeouts
   - Service unavailability
