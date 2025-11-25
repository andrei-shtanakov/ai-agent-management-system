"""
RAG Service FastAPI Application
Provides REST API for document indexing and semantic search
"""

import os
import sys
import tempfile
from typing import Optional, List, Dict, Any
from pathlib import Path
import time

from fastapi import FastAPI, File, UploadFile, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import uvicorn

from .document_processor import DocumentProcessor, ProcessedDocument
from .chunker import TextChunker, ChunkConfig, ChunkingStrategy
from .indexer import DocumentIndexer
from .retriever import DocumentRetriever

# Import structured logging configuration
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from common.logging_config import setup_logging, get_logger

# Import Prometheus metrics
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

# Setup structured logging for RAG service
log_level = os.getenv("LOG_LEVEL", "INFO")
json_format = os.getenv("LOG_FORMAT", "json").lower() == "json"
setup_logging("rag-service", log_level=log_level, json_format=json_format)

logger = get_logger(__name__)

# Prometheus metrics
documents_indexed_total = Counter(
    'documents_indexed_total',
    'Total number of documents indexed'
)

search_requests_total = Counter(
    'search_requests_total',
    'Total number of search requests'
)

search_duration_seconds = Histogram(
    'search_duration_seconds',
    'Search request duration in seconds',
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

embedding_requests_total = Counter(
    'embedding_requests_total',
    'Total number of embedding requests sent to embedding service'
)

# Initialize FastAPI app
app = FastAPI(
    title="RAG Service",
    description="Document indexing and semantic search service",
    version="1.0.0"
)

# Global service instances
document_processor: Optional[DocumentProcessor] = None
text_chunker: Optional[TextChunker] = None
indexer: Optional[DocumentIndexer] = None
retriever: Optional[DocumentRetriever] = None


# Pydantic models for request/response
class IndexDocumentRequest(BaseModel):
    """Request model for document indexing"""
    collection_name: str = Field(..., description="Name of the collection to index into")
    chunking_strategy: ChunkingStrategy = Field(
        default="fixed_size",
        description="Chunking strategy: fixed_size, sentence, or paragraph"
    )
    chunk_size: int = Field(default=512, ge=100, le=2000, description="Size of chunks")
    overlap: int = Field(default=50, ge=0, le=500, description="Overlap between chunks")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")


class IndexDocumentResponse(BaseModel):
    """Response model for document indexing"""
    document_id: str
    collection_name: str
    filename: str
    file_type: str
    chunk_count: int
    indexed_at: str
    message: str


class SearchRequest(BaseModel):
    """Request model for semantic search"""
    collection_name: str = Field(..., description="Name of the collection to search")
    query: str = Field(..., min_length=1, description="Search query text")
    top_k: int = Field(default=5, ge=1, le=100, description="Number of results to return")
    score_threshold: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Minimum similarity score"
    )
    filters: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Metadata filters to apply"
    )


class SearchResultItem(BaseModel):
    """Single search result item"""
    id: str
    score: float
    text: str
    metadata: Dict[str, Any]
    document_id: str
    filename: str
    chunk_index: int


class SearchResponse(BaseModel):
    """Response model for semantic search"""
    query: str
    results: List[SearchResultItem]
    count: int
    search_time_ms: float


class CollectionInfo(BaseModel):
    """Information about a collection"""
    name: str
    vectors_count: int
    points_count: int
    status: str


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    services: Dict[str, str]


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    global document_processor, text_chunker, indexer, retriever
    
    logger.info("Starting RAG Service...")
    
    # Get configuration from environment
    qdrant_host = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port = int(os.getenv("QDRANT_PORT", "6333"))
    embedding_service_url = os.getenv("EMBEDDING_SERVICE_URL", "http://localhost:8001")
    
    postgres_config = {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "database": os.getenv("POSTGRES_DB", "agent_system"),
        "user": os.getenv("POSTGRES_USER", "agent_user"),
        "password": os.getenv("POSTGRES_PASSWORD", ""),
    }
    
    # Initialize components
    document_processor = DocumentProcessor()
    text_chunker = TextChunker()  # Will be reconfigured per request
    indexer = DocumentIndexer(
        qdrant_host=qdrant_host,
        qdrant_port=qdrant_port,
        embedding_service_url=embedding_service_url,
        postgres_config=postgres_config
    )
    retriever = DocumentRetriever(
        qdrant_host=qdrant_host,
        qdrant_port=qdrant_port,
        embedding_service_url=embedding_service_url
    )
    
    # Initialize database connection
    try:
        await indexer.initialize()
        logger.info("RAG Service initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize indexer: {e}")
        # Continue without PostgreSQL if it fails


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down RAG Service...")
    
    if indexer:
        await indexer.close()
    
    logger.info("RAG Service shutdown complete")


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint
    
    Returns service status and component health
    """
    services = {
        "document_processor": "ok" if document_processor else "not_initialized",
        "indexer": "ok" if indexer else "not_initialized",
        "retriever": "ok" if retriever else "not_initialized",
    }
    
    # Check if all services are ok
    all_ok = all(status == "ok" for status in services.values())
    
    return HealthResponse(
        status="healthy" if all_ok else "degraded",
        services=services
    )


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/documents/index", response_model=IndexDocumentResponse)
async def index_document(
    file: UploadFile = File(..., description="Document file to index"),
    collection_name: str = Query(..., description="Collection name"),
    chunking_strategy: ChunkingStrategy = Query(
        default="fixed_size",
        description="Chunking strategy"
    ),
    chunk_size: int = Query(default=512, ge=100, le=2000),
    overlap: int = Query(default=50, ge=0, le=500),
):
    """
    Index a document into a collection
    
    Processes the document, chunks it, generates embeddings, and stores in Qdrant
    """
    if not document_processor or not indexer:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    logger.info(f"Indexing document: {file.filename} into collection: {collection_name}")
    
    # Create temporary file to save upload
    temp_file = None
    try:
        # Save uploaded file to temporary location
        suffix = Path(file.filename).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_file_path = temp_file.name
        
        # Check if file type is supported
        if not document_processor.is_supported(temp_file_path):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {suffix}"
            )
        
        # Process document
        try:
            processed_doc = document_processor.process_document(temp_file_path)
        except Exception as e:
            logger.error(f"Document processing failed: {e}")
            raise HTTPException(
                status_code=400,
                detail=f"Failed to process document: {str(e)}"
            )
        
        # Configure chunker
        chunk_config = ChunkConfig(
            strategy=chunking_strategy,
            chunk_size=chunk_size,
            overlap=overlap
        )
        chunker = TextChunker(config=chunk_config)
        
        # Chunk the document
        chunks = chunker.chunk_text(processed_doc.text)
        
        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="No chunks generated from document"
            )
        
        logger.info(f"Generated {len(chunks)} chunks from document")
        
        # Index document
        try:
            indexed_doc = await indexer.index_document(
                collection_name=collection_name,
                filename=file.filename,
                file_path=temp_file_path,
                file_type=processed_doc.file_type,
                chunks=chunks,
                metadata=processed_doc.metadata
            )
            
            # Update metrics
            documents_indexed_total.inc()
            # Track embedding requests (one per chunk)
            embedding_requests_total.inc(len(chunks))
            
        except Exception as e:
            logger.error(f"Indexing failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Failed to index document: {str(e)}"
            )
        
        return IndexDocumentResponse(
            document_id=indexed_doc.id,
            collection_name=indexed_doc.collection_name,
            filename=indexed_doc.filename,
            file_type=indexed_doc.file_type,
            chunk_count=indexed_doc.chunk_count,
            indexed_at=indexed_doc.indexed_at.isoformat(),
            message=f"Successfully indexed {file.filename}"
        )
        
    finally:
        # Clean up temporary file
        if temp_file and os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except Exception as e:
                logger.warning(f"Failed to delete temporary file: {e}")


@app.post("/search", response_model=SearchResponse)
async def search_documents(request: SearchRequest):
    """
    Perform semantic search in a collection
    
    Vectorizes the query and searches for similar document chunks
    """
    if not retriever:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    logger.info(
        f"Search request: collection={request.collection_name}, "
        f"query='{request.query[:50]}...', top_k={request.top_k}"
    )
    
    # Start timing for metrics
    start_time = time.time()
    
    try:
        # Perform search
        search_response = await retriever.search(
            collection_name=request.collection_name,
            query=request.query,
            top_k=request.top_k,
            score_threshold=request.score_threshold,
            filters=request.filters
        )
        
        # Calculate duration
        duration = time.time() - start_time
        
        # Update metrics
        search_requests_total.inc()
        search_duration_seconds.observe(duration)
        # Track embedding request for query vectorization
        embedding_requests_total.inc()
        
        # Convert to response model
        results = [
            SearchResultItem(
                id=result.id,
                score=result.score,
                text=result.text,
                metadata=result.metadata,
                document_id=result.document_id,
                filename=result.filename,
                chunk_index=result.chunk_index
            )
            for result in search_response.results
        ]
        
        logger.info(f"Search completed in {duration:.3f}s, found {len(results)} results")
        
        return SearchResponse(
            query=search_response.query,
            results=results,
            count=search_response.count,
            search_time_ms=search_response.search_time_ms
        )
        
    except Exception as e:
        logger.error(f"Search failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Search failed: {str(e)}"
        )


@app.get("/collections", response_model=List[str])
async def list_collections():
    """
    List all available collections
    
    Returns list of collection names
    """
    if not indexer:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    try:
        collections = indexer.list_collections()
        logger.info(f"Listed {len(collections)} collections")
        return collections
    except Exception as e:
        logger.error(f"Failed to list collections: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to list collections: {str(e)}"
        )


@app.get("/collections/{collection_name}", response_model=CollectionInfo)
async def get_collection_info(collection_name: str):
    """
    Get information about a specific collection
    
    Returns collection metadata and statistics
    """
    if not indexer:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    try:
        info = indexer.get_collection_info(collection_name)
        return CollectionInfo(
            name=info["name"],
            vectors_count=info["vectors_count"],
            points_count=info["points_count"],
            status=info["status"]
        )
    except Exception as e:
        logger.error(f"Failed to get collection info: {e}")
        raise HTTPException(
            status_code=404,
            detail=f"Collection not found or error: {str(e)}"
        )


@app.delete("/collections/{collection_name}")
async def delete_collection(collection_name: str):
    """
    Delete a collection
    
    Removes the collection and all its documents from Qdrant
    """
    if not indexer:
        raise HTTPException(status_code=503, detail="Service not initialized")
    
    logger.info(f"Deleting collection: {collection_name}")
    
    try:
        await indexer.delete_collection(collection_name)
        return JSONResponse(
            status_code=200,
            content={
                "message": f"Collection '{collection_name}' deleted successfully"
            }
        )
    except Exception as e:
        logger.error(f"Failed to delete collection: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to delete collection: {str(e)}"
        )


def main():
    """Run the service"""
    # Use PORT instead of RAG_SERVICE_PORT to avoid collision with Kubernetes auto-generated env vars
    # (Kubernetes creates RAG_SERVICE_PORT=tcp://... for the rag-service Service)
    port = int(os.getenv("PORT", os.getenv("RAG_SERVICE_PORT", "8002")))
    host = os.getenv("HOST", os.getenv("RAG_SERVICE_HOST", "0.0.0.0"))
    
    logger.info(f"Starting RAG Service on {host}:{port}")
    
    uvicorn.run(
        app,  # Pass app object directly instead of string to avoid double import
        host=host,
        port=port,
        reload=False,
        log_level="info"
    )


if __name__ == "__main__":
    main()
