"""
Basic tests for Document Indexer
Tests core functionality without requiring full infrastructure
"""

import pytest
import pytest_asyncio
from unittest.mock import Mock, AsyncMock, patch
from src.rag_service.indexer import DocumentIndexer, IndexedDocument
from datetime import datetime, timezone


@pytest.fixture
def mock_qdrant_client():
    """Create mock Qdrant client"""
    client = Mock()
    client.get_collections.return_value = Mock(collections=[])
    client.create_collection = Mock()
    client.upsert = Mock()
    client.delete = Mock()
    client.delete_collection = Mock()
    return client


@pytest.fixture
def mock_embedding_response():
    """Create mock embedding response"""
    return {
        "embeddings": [
            [0.1] * 1024,  # Mock embedding vector
            [0.2] * 1024,
            [0.3] * 1024
        ],
        "dimension": 1024,
        "model": "BAAI/bge-large-en-v1.5",
        "count": 3
    }


@pytest_asyncio.fixture
async def indexer(mock_qdrant_client):
    """Create indexer instance with mocked dependencies"""
    with patch('src.rag_service.indexer.QdrantClient', return_value=mock_qdrant_client):
        indexer = DocumentIndexer(
            qdrant_host="localhost",
            qdrant_port=6333,
            embedding_service_url="http://localhost:8000"
        )
        yield indexer


def test_indexer_initialization():
    """Test that indexer initializes correctly"""
    with patch('src.rag_service.indexer.QdrantClient'):
        indexer = DocumentIndexer(
            qdrant_host="test-host",
            qdrant_port=6333,
            embedding_service_url="http://test:8000"
        )
        
        assert indexer.embedding_service_url == "http://test:8000"
        assert indexer.postgres_config == {}
        assert indexer.db_pool is None


@pytest.mark.asyncio
async def test_create_collection(indexer, mock_qdrant_client):
    """Test collection creation"""
    result = await indexer.create_collection("test_collection")
    
    assert result is True
    mock_qdrant_client.create_collection.assert_called_once()


@pytest.mark.asyncio
async def test_create_existing_collection(indexer, mock_qdrant_client):
    """Test creating collection that already exists"""
    # Mock existing collection
    mock_collection = Mock()
    mock_collection.name = "test_collection"
    mock_qdrant_client.get_collections.return_value = Mock(collections=[mock_collection])
    
    result = await indexer.create_collection("test_collection")
    
    assert result is False
    mock_qdrant_client.create_collection.assert_not_called()


@pytest.mark.asyncio
async def test_delete_collection(indexer, mock_qdrant_client):
    """Test collection deletion"""
    result = await indexer.delete_collection("test_collection")
    
    assert result is True
    mock_qdrant_client.delete_collection.assert_called_once_with(
        collection_name="test_collection"
    )


@pytest.mark.asyncio
async def test_get_embeddings(indexer, mock_embedding_response):
    """Test getting embeddings from embedding service"""
    texts = ["text 1", "text 2", "text 3"]
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_response = Mock()
        mock_response.json.return_value = mock_embedding_response
        mock_response.raise_for_status = Mock()
        
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )
        
        embeddings = await indexer.get_embeddings(texts)
        
        assert len(embeddings) == 3
        assert len(embeddings[0]) == 1024


@pytest.mark.asyncio
async def test_index_document(indexer, mock_qdrant_client, mock_embedding_response):
    """Test document indexing"""
    chunks = ["chunk 1", "chunk 2", "chunk 3"]
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_response = Mock()
        mock_response.json.return_value = mock_embedding_response
        mock_response.raise_for_status = Mock()
        
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )
        
        result = await indexer.index_document(
            collection_name="test_collection",
            filename="test.txt",
            file_path="/path/to/test.txt",
            file_type="txt",
            chunks=chunks,
            metadata={"author": "test"}
        )
        
        assert isinstance(result, IndexedDocument)
        assert result.collection_name == "test_collection"
        assert result.filename == "test.txt"
        assert result.file_type == "txt"
        assert result.chunk_count == 3
        assert result.metadata == {"author": "test"}
        
        # Verify Qdrant upsert was called
        mock_qdrant_client.upsert.assert_called_once()
        call_args = mock_qdrant_client.upsert.call_args
        assert call_args[1]["collection_name"] == "test_collection"
        assert len(call_args[1]["points"]) == 3


@pytest.mark.asyncio
async def test_index_document_empty_chunks(indexer):
    """Test that indexing with empty chunks raises error"""
    with pytest.raises(ValueError, match="No chunks provided"):
        await indexer.index_document(
            collection_name="test_collection",
            filename="test.txt",
            file_path="/path/to/test.txt",
            file_type="txt",
            chunks=[]
        )


def test_list_collections(indexer, mock_qdrant_client):
    """Test listing collections"""
    mock_col1 = Mock()
    mock_col1.name = "collection1"
    mock_col2 = Mock()
    mock_col2.name = "collection2"
    
    mock_qdrant_client.get_collections.return_value = Mock(
        collections=[mock_col1, mock_col2]
    )
    
    collections = indexer.list_collections()
    
    assert len(collections) == 2
    assert "collection1" in collections
    assert "collection2" in collections


def test_get_collection_info(indexer, mock_qdrant_client):
    """Test getting collection information"""
    mock_collection = Mock()
    mock_collection.vectors_count = 100
    mock_collection.points_count = 100
    mock_collection.status = "green"
    mock_collection.config.params.vectors.size = 1024
    mock_collection.config.params.vectors.distance.name = "COSINE"
    
    mock_qdrant_client.get_collection.return_value = mock_collection
    
    info = indexer.get_collection_info("test_collection")
    
    assert info["name"] == "test_collection"
    assert info["vectors_count"] == 100
    assert info["points_count"] == 100
    assert info["status"] == "green"
    assert info["config"]["vector_size"] == 1024
    assert info["config"]["distance"] == "COSINE"
