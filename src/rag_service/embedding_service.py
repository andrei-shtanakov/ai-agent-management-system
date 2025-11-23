"""
Embedding Service for AI Agent Management System

This service provides text vectorization using the BAAI/bge-large-en-v1.5 model.
It exposes REST API endpoints for single and batch embedding generation.
"""

import os
import sys
import time
from typing import List, Optional
from contextlib import asynccontextmanager

import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

# Import structured logging configuration
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from common.logging_config import setup_logging, get_logger

# Setup structured logging for embedding service
log_level = os.getenv("LOG_LEVEL", "INFO")
json_format = os.getenv("LOG_FORMAT", "json").lower() == "json"
setup_logging("embedding-service", log_level=log_level, json_format=json_format)

logger = get_logger(__name__)

# Prometheus metrics
embedding_requests = Counter(
    'embedding_requests_total',
    'Total number of embedding requests',
    ['endpoint', 'status']
)
embedding_duration = Histogram(
    'embedding_duration_seconds',
    'Time spent generating embeddings',
    ['endpoint']
)

# Global model instance
model: Optional[SentenceTransformer] = None


class EmbedRequest(BaseModel):
    """Request model for single text embedding"""
    text: str = Field(..., description="Text to embed", min_length=1)


class EmbedBatchRequest(BaseModel):
    """Request model for batch text embedding"""
    texts: List[str] = Field(..., description="List of texts to embed", min_items=1)


class EmbedResponse(BaseModel):
    """Response model for single embedding"""
    embedding: List[float] = Field(..., description="Vector embedding")
    dimension: int = Field(..., description="Embedding dimension")
    model: str = Field(..., description="Model used for embedding")


class EmbedBatchResponse(BaseModel):
    """Response model for batch embeddings"""
    embeddings: List[List[float]] = Field(..., description="List of vector embeddings")
    dimension: int = Field(..., description="Embedding dimension")
    model: str = Field(..., description="Model used for embedding")
    count: int = Field(..., description="Number of embeddings generated")


class HealthResponse(BaseModel):
    """Response model for health check"""
    status: str = Field(..., description="Service status")
    model_loaded: bool = Field(..., description="Whether the model is loaded")
    model_name: str = Field(..., description="Name of the loaded model")
    device: str = Field(..., description="Device being used (cpu/cuda)")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle manager for FastAPI app - loads model on startup"""
    global model
    
    logger.info("Starting Embedding Service...")
    logger.info("Loading model BAAI/bge-large-en-v1.5...")
    
    try:
        # Load the model
        model = SentenceTransformer('BAAI/bge-large-en-v1.5')
        
        # Set to evaluation mode for inference
        model.eval()
        
        # Use GPU if available
        device = 'cuda' if torch.cuda.is_available() else 'cpu'
        model = model.to(device)
        
        logger.info(f"Model loaded successfully on device: {device}")
        logger.info(f"Model dimension: {model.get_sentence_embedding_dimension()}")
        
    except Exception as e:
        logger.error(f"Failed to load model: {e}")
        raise
    
    yield
    
    logger.info("Shutting down Embedding Service...")


# Create FastAPI app
app = FastAPI(
    title="Embedding Service",
    description="Text vectorization service using BAAI/bge-large-en-v1.5",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint
    
    Returns the service status and model information.
    """
    global model
    
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    device = 'cuda' if torch.cuda.is_available() and next(model.parameters()).is_cuda else 'cpu'
    
    return HealthResponse(
        status="healthy",
        model_loaded=True,
        model_name="BAAI/bge-large-en-v1.5",
        device=device
    )


@app.get("/metrics")
async def metrics():
    """
    Prometheus metrics endpoint
    
    Returns metrics in Prometheus format.
    """
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/embed", response_model=EmbedResponse)
async def embed_text(request: EmbedRequest):
    """
    Generate embedding for a single text
    
    Args:
        request: EmbedRequest containing the text to embed
        
    Returns:
        EmbedResponse with the embedding vector
    """
    global model
    
    if model is None:
        embedding_requests.labels(endpoint='embed', status='error').inc()
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    try:
        start_time = time.time()
        
        # Generate embedding with no gradient computation
        with torch.no_grad():
            embedding = model.encode(
                request.text,
                convert_to_numpy=True,
                normalize_embeddings=True
            )
        
        duration = time.time() - start_time
        
        # Record metrics
        embedding_requests.labels(endpoint='embed', status='success').inc()
        embedding_duration.labels(endpoint='embed').observe(duration)
        
        logger.info(f"Generated embedding in {duration:.3f}s")
        
        return EmbedResponse(
            embedding=embedding.tolist(),
            dimension=len(embedding),
            model="BAAI/bge-large-en-v1.5"
        )
        
    except Exception as e:
        embedding_requests.labels(endpoint='embed', status='error').inc()
        logger.error(f"Error generating embedding: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating embedding: {str(e)}")


@app.post("/embed/batch", response_model=EmbedBatchResponse)
async def embed_batch(request: EmbedBatchRequest):
    """
    Generate embeddings for multiple texts in batch
    
    Batch processing is more efficient than individual requests.
    
    Args:
        request: EmbedBatchRequest containing list of texts to embed
        
    Returns:
        EmbedBatchResponse with list of embedding vectors
    """
    global model
    
    if model is None:
        embedding_requests.labels(endpoint='embed_batch', status='error').inc()
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    try:
        start_time = time.time()
        
        # Generate embeddings with no gradient computation
        with torch.no_grad():
            embeddings = model.encode(
                request.texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
                batch_size=32  # Process in batches for efficiency
            )
        
        duration = time.time() - start_time
        
        # Record metrics
        embedding_requests.labels(endpoint='embed_batch', status='success').inc()
        embedding_duration.labels(endpoint='embed_batch').observe(duration)
        
        logger.info(f"Generated {len(request.texts)} embeddings in {duration:.3f}s")
        
        return EmbedBatchResponse(
            embeddings=[emb.tolist() for emb in embeddings],
            dimension=len(embeddings[0]),
            model="BAAI/bge-large-en-v1.5",
            count=len(embeddings)
        )
        
    except Exception as e:
        embedding_requests.labels(endpoint='embed_batch', status='error').inc()
        logger.error(f"Error generating batch embeddings: {e}")
        raise HTTPException(status_code=500, detail=f"Error generating embeddings: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
