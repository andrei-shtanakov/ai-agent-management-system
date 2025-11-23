# RAG Service

The RAG (Retrieval-Augmented Generation) Service provides document indexing and semantic search capabilities for the AI Agent Management System.

## Features

- **Document Processing**: Support for PDF, TXT, MD, and DOCX files
- **Flexible Chunking**: Multiple chunking strategies (fixed_size, sentence, paragraph)
- **Vector Search**: Semantic search using Qdrant vector database
- **Embeddings**: Integration with dedicated Embedding Service
- **Metadata Storage**: PostgreSQL for document metadata
- **REST API**: FastAPI-based REST endpoints

## Architecture

```
Document Upload → Document Processor → Text Chunker → Embedding Service → Qdrant
                                                                            ↓
Query → Embedding Service → Qdrant Search → Results
```

## Components

### 1. Document Processor (`document_processor.py`)
Extracts text and metadata from various document formats:
- PDF (using pypdf)
- TXT (plain text)
- MD (Markdown)
- DOCX (Microsoft Word)

### 2. Text Chunker (`chunker.py`)
Splits documents into chunks using different strategies:
- **fixed_size**: Fixed character length with overlap
- **sentence**: Sentence-based chunking
- **paragraph**: Paragraph-based chunking

### 3. Document Indexer (`indexer.py`)
Indexes document chunks into Qdrant:
- Creates collections
- Generates embeddings via Embedding Service
- Stores vectors in Qdrant
- Stores metadata in PostgreSQL

### 4. Document Retriever (`retriever.py`)
Performs semantic search:
- Vectorizes queries
- Searches Qdrant
- Filters by metadata
- Returns ranked results

### 5. Embedding Service (`embedding_service.py`)
Standalone service for text vectorization:
- Model: BAAI/bge-large-en-v1.5
- Dimension: 1024
- Endpoints: `/embed` and `/embed/batch`

### 6. RAG Service API (`service.py`)
FastAPI application providing REST endpoints

## API Endpoints

### Health Check
```http
GET /health
```

Returns service status and component health.

### Index Document
```http
POST /documents/index
Content-Type: multipart/form-data

Parameters:
- file: Document file (PDF, TXT, MD, DOCX)
- collection_name: Name of collection to index into
- chunking_strategy: "fixed_size" | "sentence" | "paragraph" (default: "fixed_size")
- chunk_size: Size of chunks in characters (default: 512)
- overlap: Overlap between chunks (default: 50)
```

**Example:**
```bash
curl -X POST "http://localhost:8002/documents/index?collection_name=my_docs&chunking_strategy=paragraph" \
  -F "file=@document.pdf"
```

### Search Documents
```http
POST /search
Content-Type: application/json

{
  "collection_name": "my_docs",
  "query": "What is the Agent Factory?",
  "top_k": 5,
  "score_threshold": 0.3,
  "filters": {
    "file_type": "pdf"
  }
}
```

**Example:**
```bash
curl -X POST "http://localhost:8002/search" \
  -H "Content-Type: application/json" \
  -d '{
    "collection_name": "my_docs",
    "query": "What is the Agent Factory?",
    "top_k": 5
  }'
```

### List Collections
```http
GET /collections
```

Returns list of all collection names.

### Get Collection Info
```http
GET /collections/{collection_name}
```

Returns collection metadata and statistics.

### Delete Collection
```http
DELETE /collections/{collection_name}
```

Deletes a collection and all its documents.

## Configuration

Environment variables:

```bash
# Qdrant Configuration
QDRANT_HOST=localhost
QDRANT_PORT=6333

# Embedding Service
EMBEDDING_SERVICE_URL=http://localhost:8001

# PostgreSQL Configuration
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=agent_system
POSTGRES_USER=agent_user
POSTGRES_PASSWORD=your_password

# Service Configuration
RAG_SERVICE_HOST=0.0.0.0
RAG_SERVICE_PORT=8002
```

## Running the Service

### Prerequisites

1. **Start Qdrant:**
```bash
docker run -p 6333:6333 qdrant/qdrant
```

2. **Start Embedding Service:**
```bash
python -m src.rag_service.embedding_service
```

3. **Start PostgreSQL** (optional, for metadata storage)

### Start RAG Service

```bash
python -m src.rag_service.service
```

Or with custom configuration:
```bash
export QDRANT_HOST=localhost
export QDRANT_PORT=6333
export EMBEDDING_SERVICE_URL=http://localhost:8001
python -m src.rag_service.service
```

## Usage Examples

### Python Client

```python
import httpx
import asyncio

async def index_and_search():
    async with httpx.AsyncClient() as client:
        # Index a document
        with open("document.pdf", "rb") as f:
            files = {"file": ("document.pdf", f, "application/pdf")}
            params = {
                "collection_name": "my_docs",
                "chunking_strategy": "paragraph",
                "chunk_size": 512
            }
            response = await client.post(
                "http://localhost:8002/documents/index",
                files=files,
                params=params
            )
            print(response.json())
        
        # Search
        search_request = {
            "collection_name": "my_docs",
            "query": "What is the main topic?",
            "top_k": 5
        }
        response = await client.post(
            "http://localhost:8002/search",
            json=search_request
        )
        results = response.json()
        
        for result in results["results"]:
            print(f"Score: {result['score']:.3f}")
            print(f"Text: {result['text'][:100]}...")
            print()

asyncio.run(index_and_search())
```

### Demo Script

Run the included demo:
```bash
python examples/rag_service_demo.py
```

## Chunking Strategies

### Fixed Size
Splits text into fixed-size chunks with overlap:
```python
{
  "chunking_strategy": "fixed_size",
  "chunk_size": 512,
  "overlap": 50
}
```

### Sentence
Groups sentences to approximate chunk size:
```python
{
  "chunking_strategy": "sentence",
  "chunk_size": 512,
  "overlap": 50
}
```

### Paragraph
Groups paragraphs to approximate chunk size:
```python
{
  "chunking_strategy": "paragraph",
  "chunk_size": 512,
  "overlap": 50
}
```

## Search Filters

Filter results by metadata:

```json
{
  "filters": {
    "file_type": "pdf",
    "document_id": "abc-123"
  }
}
```

Range filters:
```json
{
  "filters": {
    "chunk_index": {
      "gte": 0,
      "lte": 10
    }
  }
}
```

## Performance

- **Search latency**: < 1 second for most queries
- **Indexing speed**: Depends on document size and chunking strategy
- **Embedding generation**: ~100ms per chunk (batch processing available)

## Error Handling

The service returns appropriate HTTP status codes:

- `200 OK`: Success
- `400 Bad Request`: Invalid input (unsupported file type, invalid parameters)
- `404 Not Found`: Collection not found
- `500 Internal Server Error`: Server error
- `503 Service Unavailable`: Service not initialized

## Monitoring

The service exposes metrics for monitoring:
- Document indexing count
- Search request count
- Search latency
- Error rates

## Testing

Run tests:
```bash
pytest tests/test_document_processor.py
pytest tests/test_indexer_basic.py
pytest tests/test_retriever_basic.py
```

## Troubleshooting

### Service won't start
- Check that Qdrant is running on port 6333
- Check that Embedding Service is running on port 8001
- Verify environment variables are set correctly

### Indexing fails
- Verify file format is supported (PDF, TXT, MD, DOCX)
- Check file size (large files may timeout)
- Ensure Embedding Service is accessible

### Search returns no results
- Verify collection exists
- Check score_threshold (lower it if needed)
- Ensure documents are indexed in the collection

### Slow search performance
- Check Qdrant resource usage
- Consider reducing top_k
- Optimize chunk size for your use case

## Development

### Adding New Document Types

1. Add processor method in `document_processor.py`
2. Update `SUPPORTED_FORMATS`
3. Add tests

### Custom Chunking Strategies

1. Add strategy in `chunker.py`
2. Implement chunking logic
3. Update `ChunkingStrategy` type
4. Add tests

## License

Part of the AI Agent Management System project.
