# Multi-stage Dockerfile for Human Proxy Service
# Provides interface for human-in-the-loop interactions

# Stage 1: Builder - Install dependencies
FROM python:3.11-slim as builder

# Set working directory
WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file
COPY requirements.txt .

# Install Python dependencies for Human Proxy
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
    fastapi==0.104.1 \
    uvicorn[standard]==0.24.0 \
    pydantic==2.5.0 \
    websockets==12.0 \
    asyncpg==0.29.0 \
    redis==5.0.1 \
    aio-pika==9.3.1 \
    tenacity==8.2.3 \
    prometheus-client==0.19.0 \
    python-dotenv==1.0.0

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
RUN mkdir -p /app/src/human_proxy /app/src/common

# Copy service code
COPY src/human_proxy/service.py /app/src/human_proxy/
COPY src/common/__init__.py /app/src/common/
COPY src/common/logging_config.py /app/src/common/
COPY src/common/message_broker.py /app/src/common/
COPY src/common/state_manager.py /app/src/common/

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV RABBITMQ_HOST=rabbitmq
ENV RABBITMQ_PORT=5672
ENV RABBITMQ_USER=agent_user
ENV REDIS_HOST=redis
ENV REDIS_PORT=6379
ENV POSTGRES_HOST=postgres
ENV POSTGRES_PORT=5432
ENV POSTGRES_DB=agent_system
ENV POSTGRES_USER=agent_user

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Set Python path
ENV PYTHONPATH=/app/src

# Run service
CMD ["python", "-m", "human_proxy.service"]
