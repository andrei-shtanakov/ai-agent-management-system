# Multi-stage Dockerfile for Orchestrator Service
# Central service for agent management and task orchestration

# Stage 1: Builder - Install dependencies
FROM python:3.11-slim as builder

# Set working directory
WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies for Orchestrator
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
    fastapi==0.104.1 \
    uvicorn[standard]==0.24.0 \
    pydantic==2.5.0 \
    pydantic-settings==2.1.0 \
    asyncpg==0.29.0 \
    redis==5.0.1 \
    aio-pika==9.3.1 \
    httpx==0.25.2 \
    pyyaml==6.0.1 \
    watchdog==3.0.0 \
    anthropic==0.7.8 \
    openai==1.3.7 \
    litellm==1.11.1 \
    prometheus-client==0.19.0 \
    python-dotenv==1.0.0 \
    tenacity==8.2.3

# Stage 2: Runtime - Minimal image for production
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Create directory structure
RUN mkdir -p /app/src/orchestrator \
    /app/src/orchestrator/workflows \
    /app/src/agent_factory \
    /app/src/common \
    /app/agents \
    /app/logs

# Copy orchestrator service
COPY src/orchestrator/service.py /app/src/orchestrator/

# Copy workflows
COPY src/orchestrator/workflows/__init__.py /app/src/orchestrator/workflows/
COPY src/orchestrator/workflows/parallel_research_workflow.py /app/src/orchestrator/workflows/

# Copy agent factory modules
COPY src/agent_factory/__init__.py /app/src/agent_factory/
COPY src/agent_factory/factory.py /app/src/agent_factory/
COPY src/agent_factory/template_loader.py /app/src/agent_factory/

# Copy common modules
COPY src/common/__init__.py /app/src/common/
COPY src/common/logging_config.py /app/src/common/
COPY src/common/message_broker.py /app/src/common/
COPY src/common/redis_message_broker.py /app/src/common/
COPY src/common/state_manager.py /app/src/common/

# Copy agent templates
COPY agents/templates.yaml /app/agents/

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# Environment variables for service configuration
ENV ORCHESTRATOR_HOST=0.0.0.0
ENV ORCHESTRATOR_PORT=8000
ENV POSTGRES_HOST=postgres
ENV POSTGRES_PORT=5432
ENV POSTGRES_DB=agent_system
ENV POSTGRES_USER=agent_user
ENV REDIS_HOST=redis
ENV REDIS_PORT=6379
ENV RABBITMQ_HOST=rabbitmq
ENV RABBITMQ_PORT=5672
ENV RABBITMQ_USER=agent_user
ENV MAX_CONCURRENT_AGENTS=20
ENV AGENT_TIMEOUT=300
ENV LOG_LEVEL=INFO

# Create volume mount points
VOLUME ["/app/agents", "/app/logs"]

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run the service
CMD ["python", "-m", "src.orchestrator.service"]
