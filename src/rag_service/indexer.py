"""
RAG Service Indexer
Handles indexing of document chunks into Qdrant vector database
and storing metadata in PostgreSQL
"""

import logging
import uuid
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
from datetime import datetime, timezone

import asyncpg
import httpx
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue
)

logger = logging.getLogger(__name__)


@dataclass
class IndexedDocument:
    """Represents an indexed document with metadata"""
    id: str
    collection_name: str
    filename: str
    file_path: str
    file_type: str
    chunk_count: int
    indexed_at: datetime
    metadata: Dict[str, Any]


class DocumentIndexer:
    """
    Indexes document chunks into Qdrant and stores metadata in PostgreSQL
    """
    
    def __init__(
        self,
        qdrant_host: str = "localhost",
        qdrant_port: int = 6333,
        embedding_service_url: str = "http://localhost:8000",
        postgres_config: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize document indexer
        
        Args:
            qdrant_host: Qdrant server host
            qdrant_port: Qdrant server port
            embedding_service_url: URL of the embedding service
            postgres_config: PostgreSQL connection configuration
        """
        self.qdrant_client = QdrantClient(host=qdrant_host, port=qdrant_port)
        self.embedding_service_url = embedding_service_url.rstrip('/')
        self.postgres_config = postgres_config or {}
        self.db_pool: Optional[asyncpg.Pool] = None
        
        logger.info(
            f"Document indexer initialized - "
            f"Qdrant: {qdrant_host}:{qdrant_port}, "
            f"Embedding: {embedding_service_url}"
        )
    
    async def initialize(self):
        """Initialize database connection pool"""
        if not self.postgres_config:
            logger.warning("No PostgreSQL config provided, metadata storage disabled")
            return
        
        try:
            self.db_pool = await asyncpg.create_pool(
                host=self.postgres_config.get('host', 'localhost'),
                port=self.postgres_config.get('port', 5432),
                database=self.postgres_config.get('database', 'agent_system'),
                user=self.postgres_config.get('user', 'agent_user'),
                password=self.postgres_config.get('password', ''),
                min_size=2,
                max_size=10
            )
            logger.info("PostgreSQL connection pool created")
        except Exception as e:
            logger.error(f"Failed to create PostgreSQL pool: {e}")
            raise
    
    async def close(self):
        """Close database connection pool"""
        if self.db_pool:
            await self.db_pool.close()
            logger.info("PostgreSQL connection pool closed")
    
    async def create_collection(
        self,
        collection_name: str,
        vector_size: int = 1024,
        distance: Distance = Distance.COSINE
    ) -> bool:
        """
        Create a new collection in Qdrant
        
        Args:
            collection_name: Name of the collection
            vector_size: Dimension of the vectors (default: 1024 for bge-large)
            distance: Distance metric to use
            
        Returns:
            True if collection was created, False if it already exists
        """
        try:
            # Check if collection exists
            collections = self.qdrant_client.get_collections().collections
            collection_names = [c.name for c in collections]
            
            if collection_name in collection_names:
                logger.info(f"Collection '{collection_name}' already exists")
                return False
            
            # Create collection
            self.qdrant_client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=distance
                )
            )
            
            logger.info(
                f"Created collection '{collection_name}' "
                f"with vector size {vector_size}"
            )
            return True
            
        except Exception as e:
            logger.error(f"Failed to create collection '{collection_name}': {e}")
            raise
    
    async def delete_collection(self, collection_name: str) -> bool:
        """
        Delete a collection from Qdrant
        
        Args:
            collection_name: Name of the collection to delete
            
        Returns:
            True if collection was deleted
        """
        try:
            self.qdrant_client.delete_collection(collection_name=collection_name)
            logger.info(f"Deleted collection '{collection_name}'")
            return True
        except Exception as e:
            logger.error(f"Failed to delete collection '{collection_name}': {e}")
            raise
    
    async def get_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Get embeddings from the embedding service
        
        Args:
            texts: List of texts to embed
            
        Returns:
            List of embedding vectors
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f"{self.embedding_service_url}/embed/batch",
                    json={"texts": texts}
                )
                response.raise_for_status()
                
                data = response.json()
                embeddings = data["embeddings"]
                
                logger.debug(
                    f"Generated {len(embeddings)} embeddings "
                    f"(dimension: {data['dimension']})"
                )
                
                return embeddings
                
        except httpx.HTTPError as e:
            logger.error(f"HTTP error getting embeddings: {e}")
            raise
        except Exception as e:
            logger.error(f"Error getting embeddings: {e}")
            raise

    async def index_document(
        self,
        collection_name: str,
        filename: str,
        file_path: str,
        file_type: str,
        chunks: List[str],
        metadata: Optional[Dict[str, Any]] = None
    ) -> IndexedDocument:
        """
        Index a document by storing chunks with embeddings in Qdrant
        and metadata in PostgreSQL
        
        Args:
            collection_name: Name of the collection to index into
            filename: Name of the document file
            file_path: Path to the document file
            file_type: Type of the document (pdf, txt, md, docx)
            chunks: List of text chunks from the document
            metadata: Additional metadata to store
            
        Returns:
            IndexedDocument with indexing details
        """
        if not chunks:
            raise ValueError("No chunks provided for indexing")
        
        logger.info(
            f"Indexing document '{filename}' into collection '{collection_name}' "
            f"({len(chunks)} chunks)"
        )
        
        try:
            # Ensure collection exists
            await self.create_collection(collection_name)
            
            # Get embeddings for all chunks
            embeddings = await self.get_embeddings(chunks)
            
            if len(embeddings) != len(chunks):
                raise ValueError(
                    f"Embedding count mismatch: {len(embeddings)} != {len(chunks)}"
                )
            
            # Generate document ID
            doc_id = str(uuid.uuid4())
            
            # Prepare points for Qdrant
            points = []
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                point_id = str(uuid.uuid4())
                
                # Prepare payload with chunk metadata
                payload = {
                    "document_id": doc_id,
                    "collection_name": collection_name,
                    "filename": filename,
                    "file_path": file_path,
                    "file_type": file_type,
                    "chunk_index": i,
                    "chunk_count": len(chunks),
                    "text": chunk,
                    "indexed_at": datetime.now(timezone.utc).isoformat(),
                    **(metadata or {})
                }
                
                point = PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload
                )
                points.append(point)
            
            # Upload points to Qdrant
            self.qdrant_client.upsert(
                collection_name=collection_name,
                points=points
            )
            
            logger.info(
                f"Uploaded {len(points)} points to Qdrant collection '{collection_name}'"
            )
            
            # Store metadata in PostgreSQL
            indexed_doc = IndexedDocument(
                id=doc_id,
                collection_name=collection_name,
                filename=filename,
                file_path=file_path,
                file_type=file_type,
                chunk_count=len(chunks),
                indexed_at=datetime.now(timezone.utc),
                metadata=metadata or {}
            )
            
            if self.db_pool:
                await self._save_document_metadata(indexed_doc)
            else:
                logger.warning("PostgreSQL pool not available, skipping metadata storage")
            
            logger.info(f"Successfully indexed document '{filename}' (ID: {doc_id})")
            
            return indexed_doc
            
        except Exception as e:
            logger.error(f"Failed to index document '{filename}': {e}")
            raise
    
    async def _save_document_metadata(self, doc: IndexedDocument):
        """
        Save document metadata to PostgreSQL
        
        Args:
            doc: IndexedDocument to save
        """
        try:
            async with self.db_pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO documents (
                        id, collection_name, filename, file_path,
                        file_type, chunk_count, indexed_at, metadata
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    ON CONFLICT (collection_name, filename)
                    DO UPDATE SET
                        file_path = EXCLUDED.file_path,
                        file_type = EXCLUDED.file_type,
                        chunk_count = EXCLUDED.chunk_count,
                        indexed_at = EXCLUDED.indexed_at,
                        metadata = EXCLUDED.metadata
                    """,
                    uuid.UUID(doc.id),
                    doc.collection_name,
                    doc.filename,
                    doc.file_path,
                    doc.file_type,
                    doc.chunk_count,
                    doc.indexed_at,
                    doc.metadata
                )
            
            logger.debug(f"Saved metadata for document '{doc.filename}' to PostgreSQL")
            
        except Exception as e:
            logger.error(f"Failed to save document metadata: {e}")
            # Don't raise - metadata storage is not critical
    
    async def get_document_metadata(
        self,
        collection_name: str,
        filename: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get document metadata from PostgreSQL
        
        Args:
            collection_name: Name of the collection
            filename: Optional filename to filter by
            
        Returns:
            List of document metadata dictionaries
        """
        if not self.db_pool:
            logger.warning("PostgreSQL pool not available")
            return []
        
        try:
            async with self.db_pool.acquire() as conn:
                if filename:
                    rows = await conn.fetch(
                        """
                        SELECT id, collection_name, filename, file_path,
                               file_type, chunk_count, indexed_at, metadata
                        FROM documents
                        WHERE collection_name = $1 AND filename = $2
                        """,
                        collection_name,
                        filename
                    )
                else:
                    rows = await conn.fetch(
                        """
                        SELECT id, collection_name, filename, file_path,
                               file_type, chunk_count, indexed_at, metadata
                        FROM documents
                        WHERE collection_name = $1
                        ORDER BY indexed_at DESC
                        """,
                        collection_name
                    )
                
                return [dict(row) for row in rows]
                
        except Exception as e:
            logger.error(f"Failed to get document metadata: {e}")
            return []
    
    async def delete_document(
        self,
        collection_name: str,
        document_id: str
    ) -> bool:
        """
        Delete a document from Qdrant and PostgreSQL
        
        Args:
            collection_name: Name of the collection
            document_id: ID of the document to delete
            
        Returns:
            True if document was deleted
        """
        try:
            # Delete from Qdrant using filter
            self.qdrant_client.delete(
                collection_name=collection_name,
                points_selector=Filter(
                    must=[
                        FieldCondition(
                            key="document_id",
                            match=MatchValue(value=document_id)
                        )
                    ]
                )
            )
            
            logger.info(
                f"Deleted document '{document_id}' from Qdrant collection '{collection_name}'"
            )
            
            # Delete from PostgreSQL
            if self.db_pool:
                async with self.db_pool.acquire() as conn:
                    await conn.execute(
                        "DELETE FROM documents WHERE id = $1",
                        uuid.UUID(document_id)
                    )
                logger.debug(f"Deleted document metadata from PostgreSQL")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete document '{document_id}': {e}")
            raise
    
    def list_collections(self) -> List[str]:
        """
        List all collections in Qdrant
        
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
    
    def get_collection_info(self, collection_name: str) -> Dict[str, Any]:
        """
        Get information about a collection
        
        Args:
            collection_name: Name of the collection
            
        Returns:
            Dictionary with collection information
        """
        try:
            collection = self.qdrant_client.get_collection(collection_name)
            
            info = {
                "name": collection_name,
                "vectors_count": collection.vectors_count,
                "points_count": collection.points_count,
                "status": collection.status,
                "config": {
                    "vector_size": collection.config.params.vectors.size,
                    "distance": collection.config.params.vectors.distance.name
                }
            }
            
            return info
            
        except Exception as e:
            logger.error(f"Failed to get collection info for '{collection_name}': {e}")
            raise
