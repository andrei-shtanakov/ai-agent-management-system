# Multi-stage build for Agent Runtime
# Stage 1: Builder
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
    fastapi==0.104.1 \
    uvicorn[standard]==0.24.0 \
    pydantic==2.5.0 \
    httpx==0.25.2 \
    pyyaml==6.0.1 \
    watchdog==3.0.0 \
    anthropic==0.7.7 \
    openai==1.3.7 \
    python-dotenv==1.0.0 \
    prometheus-client==0.19.0 \
    aio-pika==9.3.1 \
    asyncpg==0.29.0 \
    redis==5.0.1 \
    tenacity==8.2.3

# Stage 2: Runtime
FROM python:3.11-slim

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Create necessary directories
RUN mkdir -p /app/agent_runtime /app/src/agent_factory /app/src/common /app/agents

# Copy agent runtime
COPY agent_runtime/main.py /app/agent_runtime/

# Copy agent factory
COPY src/agent_factory/__init__.py /app/src/agent_factory/
COPY src/agent_factory/template_loader.py /app/src/agent_factory/
COPY src/agent_factory/factory.py /app/src/agent_factory/

# Copy common modules (all files needed)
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
ENV AGENT_RUNTIME_HOST=0.0.0.0
ENV AGENT_RUNTIME_PORT=8000
ENV TEMPLATES_PATH=/app/agents/templates.yaml

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8000/health', timeout=5).raise_for_status()" || exit 1

# Run the application
CMD ["python", "-m", "uvicorn", "agent_runtime.main:app", "--host", "0.0.0.0", "--port", "8000"]
