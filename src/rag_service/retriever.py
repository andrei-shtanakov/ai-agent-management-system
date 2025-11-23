"""
RAG Service Retriever
Handles semantic search in Qdrant vector database
"""

import logging
from typing import List, Dict, Optional, Any
from dataclasses import dataclass

import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Filter,
    FieldCondition,
    MatchValue,
    Range,
    SearchRequest
)

logger = logging.getLogger(__name__)


@dataclass
class SearchResult:
    """Represents a single search result"""
    id: str
    score: float
    text: str
    metadata: Dict[str, Any]
    document_id: str
    filename: str
    chunk_index: int


@dataclass
class SearchResponse:
    """Response from semantic search"""
    query: str
    results: List[SearchResult]
    count: int
    search_time_ms: float


class DocumentRetriever:
    """
    Retrieves documents from Qdrant using semantic search
    """
    
    def __init__(
        self,
        qdrant_host: str = "localhost",
        qdrant_port: int = 6333,
        embedding_service_url: str = "http://localhost:8000"
    ):
        """
        Initialize document retriever
        
        Args:
            qdrant_host: Qdrant server host
            qdrant_port: Qdrant server port
            embedding_service_url: URL of the embedding service
        """
        self.qdrant_client = QdrantClient(host=qdrant_host, port=qdrant_port)
        self.embedding_service_url = embedding_service_url.rstrip('/')
        
        logger.info(
            f"Document retriever initialized - "
            f"Qdrant: {qdrant_host}:{qdrant_port}, "
            f"Embedding: {embedding_service_url}"
        )
    
    async def get_query_embedding(self, query: str) -> List[float]:
        """
        Get embedding for a query from the embedding service
        
        Args:
            query: Query text to embed
            
        Returns:
            Embedding vector
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.embedding_service_url}/embed",
                    json={"text": query}
                )
                response.raise_for_status()
                
                data = response.json()
                embedding = data["embedding"]
                
                logger.debug(
                    f"Generated query embedding (dimension: {data['dimension']})"
                )
                
                return embedding
                
        except httpx.HTTPError as e:
            logger.error(f"HTTP error getting query embedding: {e}")
            raise
        except Exception as e:
            logger.error(f"Error getting query embedding: {e}")
            raise
    
    async def search(
        self,
        collection_name: str,
        query: str,
        top_k: int = 5,
        score_threshold: Optional[float] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> SearchResponse:
        """
        Perform semantic search in a collection
        
        Args:
            collection_name: Name of the collection to search
            query: Search query text
            top_k: Number of results to return (default: 5)
            score_threshold: Minimum similarity score (optional)
            filters: Metadata filters to apply (optional)
            
        Returns:
            SearchResponse with results
        """
        import time
        start_time = time.time()
        
        logger.info(
            f"Searching collection '{collection_name}' for query: '{query[:50]}...' "
            f"(top_k={top_k})"
        )
        
        try:
            # Get query embedding
            query_embedding = await self.get_query_embedding(query)
            
            # Build filter if provided
            qdrant_filter = None
            if filters:
                qdrant_filter = self._build_filter(filters)
            
            # Perform search
            search_results = self.qdrant_client.search(
                collection_name=collection_name,
                query_vector=query_embedding,
                limit=top_k,
                score_threshold=score_threshold,
                query_filter=qdrant_filter
            )
            
            # Convert to SearchResult objects
            results = []
            for hit in search_results:
                result = SearchResult(
                    id=str(hit.id),
                    score=hit.score,
                    text=hit.payload.get("text", ""),
                    metadata={
                        k: v for k, v in hit.payload.items()
                        if k not in ["text", "document_id", "filename", "chunk_index"]
                    },
                    document_id=hit.payload.get("document_id", ""),
                    filename=hit.payload.get("filename", ""),
                    chunk_index=hit.payload.get("chunk_index", 0)
                )
                results.append(result)
            
            search_time_ms = (time.time() - start_time) * 1000
            
            logger.info(
                f"Found {len(results)} results in {search_time_ms:.2f}ms "
                f"(scores: {[f'{r.score:.3f}' for r in results[:3]]})"
            )
            
            return SearchResponse(
                query=query,
                results=results,
                count=len(results),
                search_time_ms=search_time_ms
            )
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise
    
    def _build_filter(self, filters: Dict[str, Any]) -> Filter:
        """
        Build Qdrant filter from metadata filters
        
        Args:
            filters: Dictionary of field: value pairs
            
        Returns:
            Qdrant Filter object
        """
        conditions = []
        
        for field, value in filters.items():
            if isinstance(value, dict):
                # Handle range filters
                if "gte" in value or "lte" in value or "gt" in value or "lt" in value:
                    range_filter = {}
                    if "gte" in value:
                        range_filter["gte"] = value["gte"]
                    if "lte" in value:
                        range_filter["lte"] = value["lte"]
                    if "gt" in value:
                        range_filter["gt"] = value["gt"]
                    if "lt" in value:
                        range_filter["lt"] = value["lt"]
                    
                    conditions.append(
                        FieldCondition(
                            key=field,
                            range=Range(**range_filter)
                        )
                    )
            else:
                # Handle exact match filters
                conditions.append(
                    FieldCondition(
                        key=field,
                        match=MatchValue(value=value)
                    )
                )
        
        return Filter(must=conditions) if conditions else None
    
    async def search_by_document(
        self,
        collection_name: str,
        document_id: str,
        query: str,
        top_k: int = 5
    ) -> SearchResponse:
        """
        Search within a specific document
        
        Args:
            collection_name: Name of the collection
            document_id: ID of the document to search within
            query: Search query text
            top_k: Number of results to return
            
        Returns:
            SearchResponse with results from the specified document
        """
        filters = {"document_id": document_id}
        return await self.search(
            collection_name=collection_name,
            query=query,
            top_k=top_k,
            filters=filters
        )
    
    async def search_by_file_type(
        self,
        collection_name: str,
        file_type: str,
        query: str,
        top_k: int = 5
    ) -> SearchResponse:
        """
        Search within documents of a specific file type
        
        Args:
            collection_name: Name of the collection
            file_type: File type to filter by (pdf, txt, md, docx)
            query: Search query text
            top_k: Number of results to return
            
        Returns:
            SearchResponse with results from the specified file type
        """
        filters = {"file_type": file_type}
        return await self.search(
            collection_name=collection_name,
            query=query,
            top_k=top_k,
            filters=filters
        )
    
    def get_similar_chunks(
        self,
        collection_name: str,
        point_id: str,
        top_k: int = 5
    ) -> List[SearchResult]:
        """
        Find similar chunks to a given point
        
        Args:
            collection_name: Name of the collection
            point_id: ID of the point to find similar chunks for
            top_k: Number of similar chunks to return
            
        Returns:
            List of similar SearchResult objects
        """
        try:
            # Get the point to use its vector
            points = self.qdrant_client.retrieve(
                collection_name=collection_name,
                ids=[point_id],
                with_vectors=True
            )
            
            if not points:
                logger.warning(f"Point {point_id} not found in collection")
                return []
            
            point = points[0]
            
            # Search using the point's vector
            search_results = self.qdrant_client.search(
                collection_name=collection_name,
                query_vector=point.vector,
                limit=top_k + 1  # +1 because the point itself will be in results
            )
            
            # Convert to SearchResult objects, excluding the original point
            results = []
            for hit in search_results:
                if str(hit.id) == point_id:
                    continue  # Skip the original point
                
                result = SearchResult(
                    id=str(hit.id),
                    score=hit.score,
                    text=hit.payload.get("text", ""),
                    metadata={
                        k: v for k, v in hit.payload.items()
                        if k not in ["text", "document_id", "filename", "chunk_index"]
                    },
                    document_id=hit.payload.get("document_id", ""),
                    filename=hit.payload.get("filename", ""),
                    chunk_index=hit.payload.get("chunk_index", 0)
                )
                results.append(result)
            
            logger.info(f"Found {len(results)} similar chunks to point {point_id}")
            
            return results[:top_k]  # Ensure we return exactly top_k results
            
        except Exception as e:
            logger.error(f"Failed to find similar chunks: {e}")
            raise
    
    def list_collections(self) -> List[str]:
        """
        List all available collections
        
        Returns:
            List of collection names
        """
        try:
            collections = self.qdrant_client.get_collections().collections
            collection_names = [c.name for c in collections]
            logger.debug(f"Found {len(collection_names)} collections")
            return collection_names
        except Exception as e:
            logger.error(f"Failed to list collections: {e}")
            raise
