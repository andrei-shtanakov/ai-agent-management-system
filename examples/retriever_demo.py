"""
Demo script for DocumentRetriever

This script demonstrates how to use the DocumentRetriever to perform
semantic search in Qdrant collections.

Prerequisites:
- Qdrant running on localhost:6333
- Embedding service running on localhost:8003
- Documents already indexed in a collection
"""

import asyncio
import logging
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.rag_service.retriever import DocumentRetriever

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """Main demo function"""
    
    # Initialize retriever
    retriever = DocumentRetriever(
        qdrant_host="localhost",
        qdrant_port=6333,
        embedding_service_url="http://localhost:8003"
    )
    
    logger.info("=" * 60)
    logger.info("DocumentRetriever Demo")
    logger.info("=" * 60)
    
    # List available collections
    logger.info("\n1. Listing available collections...")
    try:
        collections = retriever.list_collections()
        logger.info(f"Found {len(collections)} collections: {collections}")
        
        if not collections:
            logger.warning("No collections found. Please index some documents first.")
            logger.info("You can use examples/indexer_demo.py to index documents.")
            return
        
        # Use the first collection for demo
        collection_name = collections[0]
        logger.info(f"Using collection: {collection_name}")
        
    except Exception as e:
        logger.error(f"Failed to list collections: {e}")
        return
    
    # Perform semantic search
    logger.info("\n2. Performing semantic search...")
    try:
        query = "What is an agent?"
        logger.info(f"Query: '{query}'")
        
        response = await retriever.search(
            collection_name=collection_name,
            query=query,
            top_k=3
        )
        
        logger.info(f"\nSearch completed in {response.search_time_ms:.2f}ms")
        logger.info(f"Found {response.count} results:\n")
        
        for i, result in enumerate(response.results, 1):
            logger.info(f"Result {i}:")
            logger.info(f"  Score: {result.score:.4f}")
            logger.info(f"  Document: {result.filename}")
            logger.info(f"  Chunk: {result.chunk_index}")
            logger.info(f"  Text: {result.text[:200]}...")
            logger.info("")
        
    except Exception as e:
        logger.error(f"Search failed: {e}")
        return
    
    # Search with score threshold
    logger.info("\n3. Searching with score threshold...")
    try:
        response = await retriever.search(
            collection_name=collection_name,
            query=query,
            top_k=5,
            score_threshold=0.7
        )
        
        logger.info(f"Found {response.count} results with score >= 0.7")
        
    except Exception as e:
        logger.error(f"Search with threshold failed: {e}")
    
    # Search with metadata filters
    logger.info("\n4. Searching with metadata filters...")
    try:
        # Search only in PDF files
        response = await retriever.search_by_file_type(
            collection_name=collection_name,
            file_type="pdf",
            query=query,
            top_k=3
        )
        
        logger.info(f"Found {response.count} results in PDF files")
        
    except Exception as e:
        logger.error(f"Filtered search failed: {e}")
    
    # Find similar chunks
    logger.info("\n5. Finding similar chunks...")
    try:
        if response.results:
            first_result_id = response.results[0].id
            logger.info(f"Finding chunks similar to: {first_result_id}")
            
            similar = retriever.get_similar_chunks(
                collection_name=collection_name,
                point_id=first_result_id,
                top_k=3
            )
            
            logger.info(f"Found {len(similar)} similar chunks")
            for i, result in enumerate(similar, 1):
                logger.info(f"  {i}. Score: {result.score:.4f}, File: {result.filename}")
        
    except Exception as e:
        logger.error(f"Similar chunks search failed: {e}")
    
    logger.info("\n" + "=" * 60)
    logger.info("Demo completed!")
    logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
