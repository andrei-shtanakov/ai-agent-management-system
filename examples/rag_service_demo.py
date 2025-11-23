"""
RAG Service Demo
Demonstrates how to use the RAG Service API
"""

import asyncio
import httpx
import os
from pathlib import Path


async def demo_rag_service():
    """Demonstrate RAG Service functionality"""
    
    # Configuration
    rag_service_url = "http://localhost:8002"
    collection_name = "demo_collection"
    
    print("=" * 60)
    print("RAG Service Demo")
    print("=" * 60)
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        
        # 1. Health Check
        print("\n1. Checking service health...")
        try:
            response = await client.get(f"{rag_service_url}/health")
            health = response.json()
            print(f"   Status: {health['status']}")
            print(f"   Services: {health['services']}")
        except Exception as e:
            print(f"   Error: {e}")
            print("   Make sure RAG Service is running on port 8002")
            return
        
        # 2. List Collections
        print("\n2. Listing collections...")
        try:
            response = await client.get(f"{rag_service_url}/collections")
            collections = response.json()
            print(f"   Found {len(collections)} collections: {collections}")
        except Exception as e:
            print(f"   Error: {e}")
        
        # 3. Index a Document
        print(f"\n3. Indexing a document into collection '{collection_name}'...")
        
        # Create a sample document
        sample_doc = """
        # AI Agent Management System
        
        This is a sample document for testing the RAG service.
        
        ## Features
        
        The system includes:
        - Agent Factory for creating agents from templates
        - Message Broker for async communication
        - State Manager for persistence
        - RAG Service for document search
        
        ## Architecture
        
        The system uses a microservices architecture with:
        - FastAPI for REST APIs
        - RabbitMQ for message queuing
        - PostgreSQL for data storage
        - Qdrant for vector search
        - Redis for caching
        """
        
        # Save to temporary file
        temp_file = Path("/tmp/sample_doc.md")
        temp_file.write_text(sample_doc)
        
        try:
            with open(temp_file, "rb") as f:
                files = {"file": ("sample_doc.md", f, "text/markdown")}
                params = {
                    "collection_name": collection_name,
                    "chunking_strategy": "paragraph",
                    "chunk_size": 300,
                    "overlap": 50
                }
                
                response = await client.post(
                    f"{rag_service_url}/documents/index",
                    files=files,
                    params=params
                )
                
                if response.status_code == 200:
                    result = response.json()
                    print(f"   ✓ Document indexed successfully!")
                    print(f"   Document ID: {result['document_id']}")
                    print(f"   Chunks: {result['chunk_count']}")
                else:
                    print(f"   Error: {response.status_code} - {response.text}")
        except Exception as e:
            print(f"   Error: {e}")
        finally:
            # Clean up
            if temp_file.exists():
                temp_file.unlink()
        
        # 4. Search Documents
        print(f"\n4. Searching in collection '{collection_name}'...")
        
        queries = [
            "What is the Agent Factory?",
            "Tell me about the architecture",
            "What databases are used?"
        ]
        
        for query in queries:
            print(f"\n   Query: '{query}'")
            try:
                search_request = {
                    "collection_name": collection_name,
                    "query": query,
                    "top_k": 3,
                    "score_threshold": 0.3
                }
                
                response = await client.post(
                    f"{rag_service_url}/search",
                    json=search_request
                )
                
                if response.status_code == 200:
                    result = response.json()
                    print(f"   Found {result['count']} results in {result['search_time_ms']:.2f}ms")
                    
                    for i, item in enumerate(result['results'], 1):
                        print(f"\n   Result {i} (score: {item['score']:.3f}):")
                        print(f"   {item['text'][:150]}...")
                else:
                    print(f"   Error: {response.status_code} - {response.text}")
            except Exception as e:
                print(f"   Error: {e}")
        
        # 5. Get Collection Info
        print(f"\n5. Getting collection info for '{collection_name}'...")
        try:
            response = await client.get(
                f"{rag_service_url}/collections/{collection_name}"
            )
            
            if response.status_code == 200:
                info = response.json()
                print(f"   Name: {info['name']}")
                print(f"   Vectors: {info['vectors_count']}")
                print(f"   Points: {info['points_count']}")
                print(f"   Status: {info['status']}")
            else:
                print(f"   Error: {response.status_code} - {response.text}")
        except Exception as e:
            print(f"   Error: {e}")
        
        # 6. Delete Collection (optional - commented out)
        # print(f"\n6. Deleting collection '{collection_name}'...")
        # try:
        #     response = await client.delete(
        #         f"{rag_service_url}/collections/{collection_name}"
        #     )
        #     
        #     if response.status_code == 200:
        #         result = response.json()
        #         print(f"   ✓ {result['message']}")
        #     else:
        #         print(f"   Error: {response.status_code} - {response.text}")
        # except Exception as e:
        #     print(f"   Error: {e}")
    
    print("\n" + "=" * 60)
    print("Demo completed!")
    print("=" * 60)


if __name__ == "__main__":
    print("\nRAG Service Demo")
    print("Prerequisites:")
    print("  1. Start Qdrant: docker run -p 6333:6333 qdrant/qdrant")
    print("  2. Start Embedding Service on port 8001")
    print("  3. Start RAG Service: python -m src.rag_service.service")
    print()
    
    asyncio.run(demo_rag_service())
