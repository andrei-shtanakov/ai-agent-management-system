"""
Demo script for Document Indexer

This script demonstrates how to use the DocumentIndexer to:
1. Create collections in Qdrant
2. Index documents with embeddings
3. Query document metadata
4. Delete documents and collections

Prerequisites:
- Qdrant running on localhost:6333
- Embedding service running on localhost:8000
- PostgreSQL running with agent_system database
"""

import asyncio
import logging
from src.rag_service.indexer import DocumentIndexer
from src.rag_service.document_processor import DocumentProcessor
from src.rag_service.chunker import TextChunker, ChunkConfig

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """Main demo function"""
    
    # Initialize components
    logger.info("Initializing components...")
    
    # Document processor
    processor = DocumentProcessor()
    
    # Text chunker with sentence strategy
    chunker = TextChunker(
        ChunkConfig(
            strategy="sentence",
            chunk_size=512,
            overlap=50
        )
    )
    
    # Document indexer
    indexer = DocumentIndexer(
        qdrant_host="localhost",
        qdrant_port=6333,
        embedding_service_url="http://localhost:8000",
        postgres_config={
            'host': 'localhost',
            'port': 5432,
            'database': 'agent_system',
            'user': 'agent_user',
            'password': 'your_password'  # Update with actual password
        }
    )
    
    # Initialize database connection
    await indexer.initialize()
    
    try:
        # 1. Create a collection
        logger.info("\n=== Creating Collection ===")
        collection_name = "demo_documents"
        await indexer.create_collection(collection_name, vector_size=1024)
        
        # 2. Process and index a document
        logger.info("\n=== Processing Document ===")
        
        # For demo, create a sample text document
        sample_text = """
        Artificial Intelligence (AI) is transforming the world. 
        Machine learning algorithms can now process vast amounts of data.
        Natural language processing enables computers to understand human language.
        Computer vision allows machines to interpret visual information.
        The future of AI holds tremendous potential for innovation.
        """
        
        # Chunk the text
        chunks = chunker.chunk_text(sample_text)
        logger.info(f"Created {len(chunks)} chunks from sample text")
        
        # Index the document
        logger.info("\n=== Indexing Document ===")
        indexed_doc = await indexer.index_document(
            collection_name=collection_name,
            filename="sample_ai_doc.txt",
            file_path="/demo/sample_ai_doc.txt",
            file_type="txt",
            chunks=chunks,
            metadata={
                "author": "Demo User",
                "topic": "Artificial Intelligence",
                "created_date": "2024-01-01"
            }
        )
        
        logger.info(f"Document indexed successfully!")
        logger.info(f"  Document ID: {indexed_doc.id}")
        logger.info(f"  Filename: {indexed_doc.filename}")
        logger.info(f"  Chunks: {indexed_doc.chunk_count}")
        logger.info(f"  Indexed at: {indexed_doc.indexed_at}")
        
        # 3. Get document metadata
        logger.info("\n=== Retrieving Document Metadata ===")
        metadata_list = await indexer.get_document_metadata(collection_name)
        logger.info(f"Found {len(metadata_list)} documents in collection")
        
        for doc_meta in metadata_list:
            logger.info(f"  - {doc_meta['filename']} ({doc_meta['chunk_count']} chunks)")
        
        # 4. Get collection info
        logger.info("\n=== Collection Information ===")
        info = indexer.get_collection_info(collection_name)
        logger.info(f"Collection: {info['name']}")
        logger.info(f"  Points: {info['points_count']}")
        logger.info(f"  Vectors: {info['vectors_count']}")
        logger.info(f"  Vector size: {info['config']['vector_size']}")
        logger.info(f"  Distance metric: {info['config']['distance']}")
        
        # 5. List all collections
        logger.info("\n=== All Collections ===")
        collections = indexer.list_collections()
        logger.info(f"Total collections: {len(collections)}")
        for col in collections:
            logger.info(f"  - {col}")
        
        # 6. Delete document (optional - uncomment to test)
        # logger.info("\n=== Deleting Document ===")
        # await indexer.delete_document(collection_name, indexed_doc.id)
        # logger.info("Document deleted successfully")
        
        # 7. Delete collection (optional - uncomment to test)
        # logger.info("\n=== Deleting Collection ===")
        # await indexer.delete_collection(collection_name)
        # logger.info("Collection deleted successfully")
        
        logger.info("\n=== Demo Complete ===")
        
    except Exception as e:
        logger.error(f"Error during demo: {e}", exc_info=True)
    
    finally:
        # Clean up
        await indexer.close()
        logger.info("Indexer closed")


if __name__ == "__main__":
    asyncio.run(main())
