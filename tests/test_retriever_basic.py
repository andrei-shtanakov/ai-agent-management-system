"""
Basic tests for DocumentRetriever

These tests verify the core functionality of the retriever module.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from src.rag_service.retriever import DocumentRetriever, SearchResult, SearchResponse


@pytest.fixture
def mock_qdrant_client():
    """Mock Qdrant client"""
    with patch('src.rag_service.retriever.QdrantClient') as mock:
        client = Mock()
        mock.return_value = client
        yield client


@pytest.fixture
def retriever(mock_qdrant_client):
    """Create retriever instance with mocked dependencies"""
    return DocumentRetriever(
        qdrant_host="localhost",
        qdrant_port=6333,
        embedding_service_url="http://localhost:8003"
    )


@pytest.mark.asyncio
async def test_get_query_embedding(retriever):
    """Test getting query embedding from embedding service"""
    mock_response = Mock()
    mock_response.json.return_value = {
        "embedding": [0.1, 0.2, 0.3],
        "dimension": 3
    }
    mock_response.raise_for_status = Mock()
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_response
        )
        
        embedding = await retriever.get_query_embedding("test query")
        
        assert embedding == [0.1, 0.2, 0.3]


@pytest.mark.asyncio
async def test_search_basic(retriever, mock_qdrant_client):
    """Test basic semantic search"""
    # Mock embedding service response
    mock_embed_response = Mock()
    mock_embed_response.json.return_value = {
        "embedding": [0.1] * 1024,
        "dimension": 1024
    }
    mock_embed_response.raise_for_status = Mock()
    
    # Mock Qdrant search results
    mock_hit = Mock()
    mock_hit.id = "test-id-1"
    mock_hit.score = 0.95
    mock_hit.payload = {
        "text": "This is a test document",
        "document_id": "doc-1",
        "filename": "test.txt",
        "chunk_index": 0,
        "file_type": "txt"
    }
    
    mock_qdrant_client.search.return_value = [mock_hit]
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_embed_response
        )
        
        response = await retriever.search(
            collection_name="test_collection",
            query="test query",
            top_k=5
        )
        
        assert isinstance(response, SearchResponse)
        assert response.query == "test query"
        assert response.count == 1
        assert len(response.results) == 1
        
        result = response.results[0]
        assert result.id == "test-id-1"
        assert result.score == 0.95
        assert result.text == "This is a test document"
        assert result.document_id == "doc-1"
        assert result.filename == "test.txt"


@pytest.mark.asyncio
async def test_search_with_score_threshold(retriever, mock_qdrant_client):
    """Test search with score threshold"""
    mock_embed_response = Mock()
    mock_embed_response.json.return_value = {
        "embedding": [0.1] * 1024,
        "dimension": 1024
    }
    mock_embed_response.raise_for_status = Mock()
    
    # Mock high-score result
    mock_hit = Mock()
    mock_hit.id = "test-id-1"
    mock_hit.score = 0.85
    mock_hit.payload = {
        "text": "High relevance text",
        "document_id": "doc-1",
        "filename": "test.txt",
        "chunk_index": 0
    }
    
    mock_qdrant_client.search.return_value = [mock_hit]
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_embed_response
        )
        
        response = await retriever.search(
            collection_name="test_collection",
            query="test query",
            top_k=5,
            score_threshold=0.7
        )
        
        # Verify score_threshold was passed to Qdrant
        mock_qdrant_client.search.assert_called_once()
        call_kwargs = mock_qdrant_client.search.call_args[1]
        assert call_kwargs['score_threshold'] == 0.7
        
        assert response.count == 1


@pytest.mark.asyncio
async def test_search_with_filters(retriever, mock_qdrant_client):
    """Test search with metadata filters"""
    mock_embed_response = Mock()
    mock_embed_response.json.return_value = {
        "embedding": [0.1] * 1024,
        "dimension": 1024
    }
    mock_embed_response.raise_for_status = Mock()
    
    mock_qdrant_client.search.return_value = []
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_embed_response
        )
        
        filters = {"file_type": "pdf", "document_id": "doc-123"}
        
        response = await retriever.search(
            collection_name="test_collection",
            query="test query",
            top_k=5,
            filters=filters
        )
        
        # Verify filter was built and passed
        mock_qdrant_client.search.assert_called_once()
        call_kwargs = mock_qdrant_client.search.call_args[1]
        assert call_kwargs['query_filter'] is not None


@pytest.mark.asyncio
async def test_search_by_document(retriever, mock_qdrant_client):
    """Test searching within a specific document"""
    mock_embed_response = Mock()
    mock_embed_response.json.return_value = {
        "embedding": [0.1] * 1024,
        "dimension": 1024
    }
    mock_embed_response.raise_for_status = Mock()
    
    mock_qdrant_client.search.return_value = []
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_embed_response
        )
        
        response = await retriever.search_by_document(
            collection_name="test_collection",
            document_id="doc-123",
            query="test query",
            top_k=3
        )
        
        # Verify document_id filter was applied
        mock_qdrant_client.search.assert_called_once()
        call_kwargs = mock_qdrant_client.search.call_args[1]
        assert call_kwargs['query_filter'] is not None


@pytest.mark.asyncio
async def test_search_by_file_type(retriever, mock_qdrant_client):
    """Test searching by file type"""
    mock_embed_response = Mock()
    mock_embed_response.json.return_value = {
        "embedding": [0.1] * 1024,
        "dimension": 1024
    }
    mock_embed_response.raise_for_status = Mock()
    
    mock_qdrant_client.search.return_value = []
    
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.__aenter__.return_value.post = AsyncMock(
            return_value=mock_embed_response
        )
        
        response = await retriever.search_by_file_type(
            collection_name="test_collection",
            file_type="pdf",
            query="test query",
            top_k=3
        )
        
        # Verify file_type filter was applied
        mock_qdrant_client.search.assert_called_once()
        call_kwargs = mock_qdrant_client.search.call_args[1]
        assert call_kwargs['query_filter'] is not None


def test_get_similar_chunks(retriever, mock_qdrant_client):
    """Test finding similar chunks"""
    # Mock retrieve response
    mock_point = Mock()
    mock_point.vector = [0.1] * 1024
    mock_qdrant_client.retrieve.return_value = [mock_point]
    
    # Mock search results
    mock_hit1 = Mock()
    mock_hit1.id = "original-id"
    mock_hit1.score = 1.0
    mock_hit1.payload = {
        "text": "Original text",
        "document_id": "doc-1",
        "filename": "test.txt",
        "chunk_index": 0
    }
    
    mock_hit2 = Mock()
    mock_hit2.id = "similar-id-1"
    mock_hit2.score = 0.92
    mock_hit2.payload = {
        "text": "Similar text 1",
        "document_id": "doc-1",
        "filename": "test.txt",
        "chunk_index": 1
    }
    
    mock_hit3 = Mock()
    mock_hit3.id = "similar-id-2"
    mock_hit3.score = 0.88
    mock_hit3.payload = {
        "text": "Similar text 2",
        "document_id": "doc-1",
        "filename": "test.txt",
        "chunk_index": 2
    }
    
    mock_qdrant_client.search.return_value = [mock_hit1, mock_hit2, mock_hit3]
    
    results = retriever.get_similar_chunks(
        collection_name="test_collection",
        point_id="original-id",
        top_k=2
    )
    
    # Should exclude the original point
    assert len(results) == 2
    assert results[0].id == "similar-id-1"
    assert results[1].id == "similar-id-2"


def test_list_collections(retriever, mock_qdrant_client):
    """Test listing collections"""
    mock_collection1 = Mock()
    mock_collection1.name = "collection1"
    
    mock_collection2 = Mock()
    mock_collection2.name = "collection2"
    
    mock_collections = Mock()
    mock_collections.collections = [mock_collection1, mock_collection2]
    
    mock_qdrant_client.get_collections.return_value = mock_collections
    
    collections = retriever.list_collections()
    
    assert collections == ["collection1", "collection2"]


def test_build_filter_exact_match(retriever):
    """Test building filter with exact match"""
    filters = {"file_type": "pdf", "document_id": "doc-123"}
    
    qdrant_filter = retriever._build_filter(filters)
    
    assert qdrant_filter is not None
    assert len(qdrant_filter.must) == 2


def test_build_filter_range(retriever):
    """Test building filter with range"""
    filters = {
        "chunk_index": {"gte": 0, "lte": 10}
    }
    
    qdrant_filter = retriever._build_filter(filters)
    
    assert qdrant_filter is not None
    assert len(qdrant_filter.must) == 1


def test_build_filter_empty(retriever):
    """Test building filter with empty dict"""
    filters = {}
    
    qdrant_filter = retriever._build_filter(filters)
    
    assert qdrant_filter is None
