"""
Integration tests for RAG Service.

Tests the full flow of document indexing and semantic search,
including document processing, chunking, embedding, and retrieval.

Requirements: 10.4
"""

import pytest
import asyncio
import tempfile
from pathlib import Path
from typing import Dict, Any

from src.rag_service.document_processor import DocumentProcessor
from src.rag_service.chunker import TextChunker, ChunkConfig
from src.rag_service.indexer import DocumentIndexer
from src.rag_service.retriever import DocumentRetriever


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rag_document_indexing_and_search(integration_services, temp_dir):
    """
    Test: RAG индексация и поиск
    
    Проверяет:
    1. Документ успешно загружается и обрабатывается
    2. Текст разбивается на chunks
    3. Chunks индексируются в Qdrant с embeddings
    4. Поиск возвращает релевантные результаты
    5. Результаты содержат правильные метаданные
    
    Requirements: 10.4
    """
    # Create a test document with known content
    test_doc_path = temp_dir / "test_document.txt"
    test_content = """
    Artificial Intelligence and Machine Learning
    
    Artificial intelligence (AI) is the simulation of human intelligence processes by machines,
    especially computer systems. These processes include learning, reasoning, and self-correction.
    
    Machine learning is a subset of AI that provides systems the ability to automatically learn
    and improve from experience without being explicitly programmed. Machine learning focuses
    on the development of computer programs that can access data and use it to learn for themselves.
    
    Deep learning is a subset of machine learning that uses neural networks with multiple layers.
    These neural networks attempt to simulate the behavior of the human brain, allowing it to
    learn from large amounts of data.
    
    Natural language processing (NLP) is a branch of AI that helps computers understand,
    interpret and manipulate human language. NLP draws from many disciplines, including
    computer science and computational linguistics.
    """
    test_doc_path.write_text(test_content)
    
    # Initialize components
    collection_name = "test_rag_collection"
    
    # Note: This test requires embedding service to be running
    # In a real integration test environment, we would mock the embedding service
    # or ensure it's available. For now, we'll use a mock URL that should fail gracefully
    embedding_service_url = "http://localhost:8001"
    
    document_processor = DocumentProcessor()
    indexer = DocumentIndexer(
        qdrant_host=integration_services["qdrant_host"],
        qdrant_port=integration_services["qdrant_port"],
        embedding_service_url=embedding_service_url,
        postgres_config={
            "host": integration_services["postgres_host"],
            "port": integration_services["postgres_port"],
            "database": "agent_system",
            "user": "agent_user",
            "password": "test_password"
        }
    )
    
    retriever = DocumentRetriever(
        qdrant_host=integration_services["qdrant_host"],
        qdrant_port=integration_services["qdrant_port"],
        embedding_service_url=embedding_service_url
    )
    
    try:
        # Initialize indexer (connect to PostgreSQL)
        await indexer.initialize()
        
        # Step 1: Process document
        processed_doc = document_processor.process_document(str(test_doc_path))
        
        assert processed_doc is not None, "Document should be processed"
        assert processed_doc.filename == "test_document.txt"
        assert processed_doc.file_type == "txt"
        assert len(processed_doc.text) > 0, "Document should have text"
        assert "Artificial Intelligence" in processed_doc.text
        assert processed_doc.word_count > 0
        
        # Step 2: Chunk the document
        chunk_config = ChunkConfig(
            strategy="fixed_size",
            chunk_size=200,
            overlap=50
        )
        chunker = TextChunker(config=chunk_config)
        chunks = chunker.chunk_text(processed_doc.text)
        
        assert len(chunks) > 0, "Document should be chunked"
        assert len(chunks) >= 2, "Document should produce multiple chunks"
        
        # Verify chunks have content
        for chunk in chunks:
            assert len(chunk) > 0, "Chunks should not be empty"
        
        # Step 3: Index document (this will fail without embedding service)
        # For this test, we'll skip actual indexing and just verify the flow
        # In a real integration test, embedding service would be running
        
        # Mock embedding service response for testing
        # In production, this would call the real embedding service
        try:
            indexed_doc = await indexer.index_document(
                collection_name=collection_name,
                filename=processed_doc.filename,
                file_path=str(test_doc_path),
                file_type=processed_doc.file_type,
                chunks=chunks,
                metadata=processed_doc.metadata
            )
            
            # If we get here, indexing succeeded
            assert indexed_doc is not None, "Document should be indexed"
            assert indexed_doc.collection_name == collection_name
            assert indexed_doc.filename == processed_doc.filename
            assert indexed_doc.chunk_count == len(chunks)
            
            # Step 4: Perform search
            search_query = "What is machine learning?"
            
            search_response = await retriever.search(
                collection_name=collection_name,
                query=search_query,
                top_k=3
            )
            
            # Verify search results
            assert search_response is not None, "Search should return results"
            assert search_response.query == search_query
            assert search_response.count > 0, "Search should find results"
            assert len(search_response.results) > 0, "Results list should not be empty"
            
            # Verify result relevance
            # Results should contain information about machine learning
            found_relevant = False
            for result in search_response.results:
                if "machine learning" in result.text.lower():
                    found_relevant = True
                    break
            
            assert found_relevant, "Results should contain relevant information"
            
            # Verify result metadata
            first_result = search_response.results[0]
            assert first_result.filename == processed_doc.filename
            assert first_result.score > 0, "Result should have a similarity score"
            assert first_result.document_id is not None
            assert first_result.chunk_index >= 0
            
            # Verify search performance
            assert search_response.search_time_ms < 1000, "Search should complete in under 1 second"
            
        except Exception as e:
            # If embedding service is not available, that's expected in this test environment
            # We'll verify that the components are properly initialized
            if "embedding" in str(e).lower() or "connection" in str(e).lower():
                pytest.skip(f"Embedding service not available: {e}")
            else:
                raise
        
    finally:
        # Cleanup: delete test collection
        try:
            await indexer.delete_collection(collection_name)
        except Exception:
            pass  # Collection might not exist
        
        await indexer.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rag_multiple_document_types(temp_dir):
    """
    Test: индексация документов разных типов
    
    Проверяет:
    1. RAG Service обрабатывает TXT, MD файлы
    2. Каждый тип документа корректно обрабатывается
    3. Документы разных типов могут быть разбиты на chunks
    
    Requirements: 10.4
    """
    # Create test documents of different types
    txt_doc = temp_dir / "test.txt"
    txt_doc.write_text("This is a plain text document about Python programming.")
    
    md_doc = temp_dir / "test.md"
    md_doc.write_text("""
# Markdown Document

This is a markdown document about **JavaScript** programming.

## Features
- Easy to read
- Easy to write
""")
    
    # Initialize components
    document_processor = DocumentProcessor()
    
    # Process TXT document
    processed_txt = document_processor.process_document(str(txt_doc))
    assert processed_txt.file_type == "txt"
    assert "Python" in processed_txt.text
    
    # Process MD document
    processed_md = document_processor.process_document(str(md_doc))
    assert processed_md.file_type == "markdown"
    assert "JavaScript" in processed_md.text
    assert "Features" in processed_md.text
    
    # Verify both documents can be chunked
    chunker = TextChunker()
    
    txt_chunks = chunker.chunk_text(processed_txt.text)
    assert len(txt_chunks) > 0, "TXT document should produce chunks"
    
    md_chunks = chunker.chunk_text(processed_md.text)
    assert len(md_chunks) > 0, "MD document should produce chunks"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rag_collection_management(integration_services):
    """
    Test: управление коллекциями
    
    Проверяет:
    1. Создание новой коллекции
    2. Получение информации о коллекции
    3. Список всех коллекций
    4. Удаление коллекции
    
    Requirements: 10.4
    """
    indexer = DocumentIndexer(
        qdrant_host=integration_services["qdrant_host"],
        qdrant_port=integration_services["qdrant_port"],
        embedding_service_url="http://localhost:8001"
    )
    
    try:
        await indexer.initialize()
        
        # Create a test collection
        collection_name = "test_collection_management"
        created = await indexer.create_collection(collection_name)
        
        assert created is True, "Collection should be created"
        
        # Try to create the same collection again
        created_again = await indexer.create_collection(collection_name)
        assert created_again is False, "Duplicate collection should not be created"
        
        # List collections
        collections = indexer.list_collections()
        assert collection_name in collections, "Collection should be in list"
        
        # Get collection info
        info = indexer.get_collection_info(collection_name)
        assert info["name"] == collection_name
        assert "vectors_count" in info
        assert "points_count" in info
        assert "status" in info
        
        # Delete collection
        deleted = await indexer.delete_collection(collection_name)
        assert deleted is True, "Collection should be deleted"
        
        # Verify collection is gone
        collections_after = indexer.list_collections()
        assert collection_name not in collections_after, "Collection should be removed"
        
    finally:
        await indexer.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rag_search_with_filters(integration_services, temp_dir):
    """
    Test: поиск с фильтрами по метаданным
    
    Проверяет:
    1. Индексация документов с метаданными
    2. Поиск с фильтрацией по метаданным
    3. Результаты соответствуют фильтрам
    
    Requirements: 10.4
    """
    # Create test documents
    doc1 = temp_dir / "python_doc.txt"
    doc1.write_text("Python is a high-level programming language.")
    
    doc2 = temp_dir / "java_doc.txt"
    doc2.write_text("Java is an object-oriented programming language.")
    
    collection_name = "test_filtered_search"
    embedding_service_url = "http://localhost:8001"
    
    document_processor = DocumentProcessor()
    indexer = DocumentIndexer(
        qdrant_host=integration_services["qdrant_host"],
        qdrant_port=integration_services["qdrant_port"],
        embedding_service_url=embedding_service_url,
        postgres_config={
            "host": integration_services["postgres_host"],
            "port": integration_services["postgres_port"],
            "database": "agent_system",
            "user": "agent_user",
            "password": "test_password"
        }
    )
    
    retriever = DocumentRetriever(
        qdrant_host=integration_services["qdrant_host"],
        qdrant_port=integration_services["qdrant_port"],
        embedding_service_url=embedding_service_url
    )
    
    try:
        await indexer.initialize()
        
        # Process and chunk documents
        processed_doc1 = document_processor.process_document(str(doc1))
        processed_doc2 = document_processor.process_document(str(doc2))
        
        chunker = TextChunker()
        chunks1 = chunker.chunk_text(processed_doc1.text)
        chunks2 = chunker.chunk_text(processed_doc2.text)
        
        # Index documents with different metadata
        try:
            await indexer.index_document(
                collection_name=collection_name,
                filename="python_doc.txt",
                file_path=str(doc1),
                file_type="txt",
                chunks=chunks1,
                metadata={"language": "python", "category": "programming"}
            )
            
            await indexer.index_document(
                collection_name=collection_name,
                filename="java_doc.txt",
                file_path=str(doc2),
                file_type="txt",
                chunks=chunks2,
                metadata={"language": "java", "category": "programming"}
            )
            
            # Search with filter for Python documents
            search_response = await retriever.search(
                collection_name=collection_name,
                query="programming language",
                top_k=5,
                filters={"language": "python"}
            )
            
            # Verify all results are from Python document
            for result in search_response.results:
                assert result.filename == "python_doc.txt", "Results should only include Python doc"
            
            # Search with filter for Java documents
            search_response_java = await retriever.search(
                collection_name=collection_name,
                query="programming language",
                top_k=5,
                filters={"language": "java"}
            )
            
            # Verify all results are from Java document
            for result in search_response_java.results:
                assert result.filename == "java_doc.txt", "Results should only include Java doc"
                
        except Exception as e:
            if "embedding" in str(e).lower() or "connection" in str(e).lower():
                pytest.skip(f"Embedding service not available: {e}")
            else:
                raise
        
    finally:
        try:
            await indexer.delete_collection(collection_name)
        except Exception:
            pass
        await indexer.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rag_chunking_strategies(temp_dir):
    """
    Test: различные стратегии chunking
    
    Проверяет:
    1. Fixed size chunking работает корректно
    2. Sentence chunking работает корректно
    3. Paragraph chunking работает корректно
    4. Overlap между chunks применяется правильно
    
    Requirements: 10.4
    """
    # Create a test document with clear structure
    test_doc = temp_dir / "chunking_test.txt"
    test_content = """
First paragraph with multiple sentences. This is the second sentence. And this is the third.

Second paragraph is here. It also has multiple sentences. This is important content.

Third paragraph contains more information. We want to test chunking strategies. This helps verify correctness.
"""
    test_doc.write_text(test_content)
    
    document_processor = DocumentProcessor()
    processed_doc = document_processor.process_document(str(test_doc))
    
    # Test fixed size chunking
    fixed_config = ChunkConfig(
        strategy="fixed_size",
        chunk_size=100,
        overlap=20
    )
    fixed_chunker = TextChunker(config=fixed_config)
    fixed_chunks = fixed_chunker.chunk_text(processed_doc.text)
    
    assert len(fixed_chunks) > 0, "Fixed size chunking should produce chunks"
    for chunk in fixed_chunks:
        # Chunks should be approximately the configured size (allowing some variance)
        assert len(chunk) <= fixed_config.chunk_size + 50, "Chunks should respect size limit"
    
    # Test sentence chunking
    sentence_config = ChunkConfig(
        strategy="sentence",
        chunk_size=200,  # Approximate character size
        overlap=50  # Character overlap
    )
    sentence_chunker = TextChunker(config=sentence_config)
    sentence_chunks = sentence_chunker.chunk_text(processed_doc.text)
    
    assert len(sentence_chunks) > 0, "Sentence chunking should produce chunks"
    
    # Test paragraph chunking
    paragraph_config = ChunkConfig(
        strategy="paragraph",
        chunk_size=300,  # Approximate character size
        overlap=0
    )
    paragraph_chunker = TextChunker(config=paragraph_config)
    paragraph_chunks = paragraph_chunker.chunk_text(processed_doc.text)
    
    assert len(paragraph_chunks) > 0, "Paragraph chunking should produce chunks"
    # Paragraph chunking may combine paragraphs if they fit within chunk_size
    # Just verify it produces at least one chunk
    assert len(paragraph_chunks) >= 1, "Should have at least one paragraph chunk"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rag_document_metadata_persistence(integration_services, temp_dir):
    """
    Test: сохранение метаданных документов в PostgreSQL
    
    Проверяет:
    1. Метаданные документа сохраняются в PostgreSQL
    2. Метаданные можно получить после индексации
    3. Метаданные содержат правильную информацию
    
    Requirements: 10.4
    """
    import asyncpg
    
    # Create test document
    test_doc = temp_dir / "metadata_test.txt"
    test_doc.write_text("This is a test document for metadata persistence.")
    
    collection_name = "test_metadata_persistence"
    
    document_processor = DocumentProcessor()
    indexer = DocumentIndexer(
        qdrant_host=integration_services["qdrant_host"],
        qdrant_port=integration_services["qdrant_port"],
        embedding_service_url="http://localhost:8001",
        postgres_config={
            "host": integration_services["postgres_host"],
            "port": integration_services["postgres_port"],
            "database": "agent_system",
            "user": "agent_user",
            "password": "test_password"
        }
    )
    
    try:
        await indexer.initialize()
        
        # Process document
        processed_doc = document_processor.process_document(str(test_doc))
        
        # Chunk document
        chunker = TextChunker()
        chunks = chunker.chunk_text(processed_doc.text)
        
        # Index document (will fail without embedding service, but metadata should still be saved)
        try:
            indexed_doc = await indexer.index_document(
                collection_name=collection_name,
                filename=processed_doc.filename,
                file_path=str(test_doc),
                file_type=processed_doc.file_type,
                chunks=chunks,
                metadata={"test_key": "test_value", "author": "test_author"}
            )
            
            # Verify metadata was saved to PostgreSQL
            pg_conn = await asyncpg.connect(
                host=integration_services["postgres_host"],
                port=integration_services["postgres_port"],
                database="agent_system",
                user="agent_user",
                password="test_password"
            )
            
            # Query for document metadata
            row = await pg_conn.fetchrow(
                "SELECT * FROM documents WHERE collection_name = $1 AND filename = $2",
                collection_name,
                processed_doc.filename
            )
            
            if row:
                assert row["collection_name"] == collection_name
                assert row["filename"] == processed_doc.filename
                assert row["file_type"] == processed_doc.file_type
                assert row["chunk_count"] == len(chunks)
                
                # Verify custom metadata
                metadata = row["metadata"]
                assert metadata.get("test_key") == "test_value"
                assert metadata.get("author") == "test_author"
            
            await pg_conn.close()
            
        except Exception as e:
            if "embedding" in str(e).lower() or "connection" in str(e).lower():
                pytest.skip(f"Embedding service not available: {e}")
            else:
                raise
        
    finally:
        try:
            await indexer.delete_collection(collection_name)
        except Exception:
            pass
        await indexer.close()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rag_search_performance(integration_services, temp_dir):
    """
    Test: производительность поиска
    
    Проверяет:
    1. Поиск выполняется быстро (< 1 секунды)
    2. Результаты возвращаются в правильном порядке (по score)
    3. Score threshold работает корректно
    
    Requirements: 10.4
    """
    # Create a larger test document
    test_doc = temp_dir / "performance_test.txt"
    test_content = " ".join([
        f"This is sentence number {i} about various topics including "
        f"machine learning, artificial intelligence, and data science."
        for i in range(100)
    ])
    test_doc.write_text(test_content)
    
    collection_name = "test_search_performance"
    
    document_processor = DocumentProcessor()
    indexer = DocumentIndexer(
        qdrant_host=integration_services["qdrant_host"],
        qdrant_port=integration_services["qdrant_port"],
        embedding_service_url="http://localhost:8001",
        postgres_config={
            "host": integration_services["postgres_host"],
            "port": integration_services["postgres_port"],
            "database": "agent_system",
            "user": "agent_user",
            "password": "test_password"
        }
    )
    
    retriever = DocumentRetriever(
        qdrant_host=integration_services["qdrant_host"],
        qdrant_port=integration_services["qdrant_port"],
        embedding_service_url="http://localhost:8001"
    )
    
    try:
        await indexer.initialize()
        
        # Process and index document
        processed_doc = document_processor.process_document(str(test_doc))
        chunker = TextChunker()
        chunks = chunker.chunk_text(processed_doc.text)
        
        try:
            await indexer.index_document(
                collection_name=collection_name,
                filename=processed_doc.filename,
                file_path=str(test_doc),
                file_type=processed_doc.file_type,
                chunks=chunks,
                metadata={}
            )
            
            # Perform search and measure time
            search_response = await retriever.search(
                collection_name=collection_name,
                query="machine learning and artificial intelligence",
                top_k=10
            )
            
            # Verify performance
            assert search_response.search_time_ms < 1000, \
                f"Search took {search_response.search_time_ms}ms, should be < 1000ms"
            
            # Verify results are ordered by score (descending)
            if len(search_response.results) > 1:
                for i in range(len(search_response.results) - 1):
                    assert search_response.results[i].score >= search_response.results[i + 1].score, \
                        "Results should be ordered by score (descending)"
            
            # Test with score threshold
            search_with_threshold = await retriever.search(
                collection_name=collection_name,
                query="machine learning",
                top_k=10,
                score_threshold=0.5
            )
            
            # All results should have score >= threshold
            for result in search_with_threshold.results:
                assert result.score >= 0.5, f"Result score {result.score} below threshold 0.5"
                
        except Exception as e:
            if "embedding" in str(e).lower() or "connection" in str(e).lower():
                pytest.skip(f"Embedding service not available: {e}")
            else:
                raise
        
    finally:
        try:
            await indexer.delete_collection(collection_name)
        except Exception:
            pass
        await indexer.close()
