# Multi-stage Dockerfile for RAG Service
# Handles document indexing and semantic search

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

# Install Python dependencies for RAG service
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
    fastapi==0.104.1 \
    uvicorn[standard]==0.24.0 \
    pydantic==2.5.0 \
    asyncpg==0.29.0 \
    httpx==0.25.2 \
    qdrant-client==1.7.0 \
    pypdf==3.17.1 \
    python-docx==1.1.0 \
    python-multipart==0.0.6 \
    prometheus-client==0.19.0 \
    python-dotenv==1.0.0 \
    aio-pika==9.3.1 \
    tenacity==8.2.3 \
    redis==5.0.1

# Stage 2: Runtime - Minimal image for production
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install runtime dependencies for document processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Create directory structure
RUN mkdir -p /app/src/rag_service /app/src/common

# Copy RAG service modules
COPY src/rag_service/__init__.py /app/src/rag_service/
COPY src/rag_service/service.py /app/src/rag_service/
COPY src/rag_service/document_processor.py /app/src/rag_service/
COPY src/rag_service/chunker.py /app/src/rag_service/
COPY src/rag_service/indexer.py /app/src/rag_service/
COPY src/rag_service/retriever.py /app/src/rag_service/

# Copy common modules
COPY src/common/__init__.py /app/src/common/
COPY src/common/logging_config.py /app/src/common/
COPY src/common/message_broker.py /app/src/common/
COPY src/common/state_manager.py /app/src/common/

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/src

# Environment variables for service configuration
ENV RAG_SERVICE_HOST=0.0.0.0
ENV RAG_SERVICE_PORT=8000
ENV QDRANT_HOST=qdrant
ENV QDRANT_PORT=6333
ENV EMBEDDING_SERVICE_URL=http://embedding-service:8000
ENV POSTGRES_HOST=postgres
ENV POSTGRES_PORT=5432
ENV POSTGRES_DB=agent_system
ENV POSTGRES_USER=agent_user

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://localhost:8000/health', timeout=5).raise_for_status()" || exit 1

# Run the service
CMD ["python", "-m", "rag_service.service"]
