"""State Manager for managing agent state in Redis and PostgreSQL."""

import asyncio
import json
import logging
from typing import Any, Dict, Optional
from datetime import datetime, timedelta

import redis.asyncio as redis
import asyncpg
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

logger = logging.getLogger(__name__)


class StateManagerError(Exception):
    """Base exception for State Manager errors."""
    pass


class ConnectionError(StateManagerError):
    """Raised when connection to Redis or PostgreSQL fails."""
    pass


class SerializationError(StateManagerError):
    """Raised when serialization/deserialization fails."""
    pass


class StateManager:
    """
    State Manager for managing agent state and caching.
    
    Handles:
    - Redis for caching and temporary state (with TTL)
    - PostgreSQL for persistent storage
    - Automatic fallback from Redis to PostgreSQL
    - Retry logic for database operations
    """

    def __init__(
        self,
        redis_host: str = "localhost",
        redis_port: int = 6379,
        redis_db: int = 0,
        redis_password: Optional[str] = None,
        postgres_host: str = "localhost",
        postgres_port: int = 5432,
        postgres_db: str = "agents",
        postgres_user: str = "postgres",
        postgres_password: str = "postgres",
    ):
        """
        Initialize State Manager.
        
        Args:
            redis_host: Redis host
            redis_port: Redis port
            redis_db: Redis database number
            redis_password: Redis password (optional)
            postgres_host: PostgreSQL host
            postgres_port: PostgreSQL port
            postgres_db: PostgreSQL database name
            postgres_user: PostgreSQL username
            postgres_password: PostgreSQL password
        """
        # Redis configuration
        self.redis_host = redis_host
        self.redis_port = redis_port
        self.redis_db = redis_db
        self.redis_password = redis_password
        
        # PostgreSQL configuration
        self.postgres_host = postgres_host
        self.postgres_port = postgres_port
        self.postgres_db = postgres_db
        self.postgres_user = postgres_user
        self.postgres_password = postgres_password
        
        # Connections
        self.redis_client: Optional[redis.Redis] = None
        self.postgres_pool: Optional[asyncpg.Pool] = None
        
        # Redis availability flag
        self.redis_available = True

    async def connect(self) -> None:
        """
        Establish connections to Redis and PostgreSQL.
        
        Redis connection failure is non-fatal (logs warning and continues).
        PostgreSQL connection failure raises ConnectionError.
        """
        # Connect to Redis
        try:
            logger.info(f"Connecting to Redis at {self.redis_host}:{self.redis_port}")
            
            self.redis_client = redis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                db=self.redis_db,
                password=self.redis_password,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            
            # Test connection
            await self.redis_client.ping()
            self.redis_available = True
            
            logger.info("Successfully connected to Redis")
            
        except Exception as e:
            logger.warning(
                f"Failed to connect to Redis: {e}. "
                "Continuing with PostgreSQL only."
            )
            self.redis_available = False
            self.redis_client = None
        
        # Connect to PostgreSQL
        await self._connect_postgres()

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        retry=retry_if_exception_type((
            asyncpg.exceptions.PostgresConnectionError,
            asyncpg.exceptions.CannotConnectNowError,
        )),
        reraise=True,
    )
    async def _connect_postgres(self) -> None:
        """
        Connect to PostgreSQL with retry logic.
        
        Uses exponential backoff: 1s, 2s, 4s, 8s, 16s (max 30s)
        Maximum 5 attempts before giving up.
        
        Raises:
            ConnectionError: If connection fails after all retries
        """
        try:
            logger.info(
                f"Connecting to PostgreSQL at {self.postgres_host}:{self.postgres_port}"
            )
            
            self.postgres_pool = await asyncpg.create_pool(
                host=self.postgres_host,
                port=self.postgres_port,
                database=self.postgres_db,
                user=self.postgres_user,
                password=self.postgres_password,
                min_size=2,
                max_size=10,
                command_timeout=60,
            )
            
            logger.info("Successfully connected to PostgreSQL")
            
        except (
            asyncpg.exceptions.PostgresConnectionError,
            asyncpg.exceptions.CannotConnectNowError,
        ) as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise ConnectionError(f"Failed to connect to PostgreSQL: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected error connecting to PostgreSQL: {e}")
            raise ConnectionError(f"Unexpected error: {e}") from e


    async def persist_task(self, task_data: Dict[str, Any]) -> None:
        """
        Persist task state to PostgreSQL.
        
        Args:
            task_data: Task data including task_id, agent_id, status, etc.
            
        Raises:
            ConnectionError: If PostgreSQL is not connected
            StateManagerError: If save operation fails
        """
        if not self.postgres_pool:
            raise ConnectionError("Not connected to PostgreSQL. Call connect() first.")
        
        try:
            task_id = task_data.get("task_id")
            if not task_id:
                raise ValueError("task_id is required in task_data")
            
            # Serialize task data
            try:
                serialized_data = json.dumps(task_data)
            except (TypeError, ValueError) as e:
                logger.error(f"Failed to serialize task data: {e}")
                raise SerializationError(f"Failed to serialize task data: {e}") from e
            
            # Save to PostgreSQL with retry
            await self._persist_task_postgres(task_id, task_data, serialized_data)
            
            logger.debug(f"Task {task_id} persisted successfully")
            
        except (ConnectionError, SerializationError, ValueError):
            raise
        except Exception as e:
            logger.error(f"Failed to persist task: {e}")
            raise StateManagerError(f"Failed to persist task: {e}") from e

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((
            asyncpg.exceptions.PostgresError,
            asyncpg.exceptions.InterfaceError,
        )),
        reraise=True,
    )
    async def _persist_task_postgres(
        self,
        task_id: str,
        task_data: Dict[str, Any],
        serialized_data: str,
    ) -> None:
        """
        Persist task to PostgreSQL with retry logic.
        
        Args:
            task_id: Task identifier
            task_data: Task data dictionary
            serialized_data: Pre-serialized JSON string
        """
        async with self.postgres_pool.acquire() as conn:
            # Upsert task state
            await conn.execute(
                """
                INSERT INTO task_states (
                    task_id,
                    agent_id,
                    status,
                    task_data,
                    created_at,
                    updated_at
                )
                VALUES ($1, $2, $3, $4, $5, $5)
                ON CONFLICT (task_id)
                DO UPDATE SET
                    status = EXCLUDED.status,
                    task_data = EXCLUDED.task_data,
                    updated_at = EXCLUDED.updated_at
                """,
                task_id,
                task_data.get("agent_id"),
                task_data.get("status", "unknown"),
                serialized_data,
                datetime.utcnow(),
            )

    async def save_agent(
        self,
        agent_id: str,
        agent_data: Dict[str, Any],
        ttl_seconds: int = 3600,
    ) -> None:
        """
        Save agent state to both Redis (cache) and PostgreSQL (persistent).
        
        Args:
            agent_id: Unique agent identifier
            agent_data: Agent state data to save
            ttl_seconds: Time-to-live for Redis cache (default: 1 hour)
            
        Raises:
            ConnectionError: If PostgreSQL is not connected
            SerializationError: If data cannot be serialized
            StateManagerError: If save operation fails
        """
        if not self.postgres_pool:
            raise ConnectionError("Not connected to PostgreSQL. Call connect() first.")
        
        try:
            # Serialize agent data
            try:
                serialized_data = json.dumps(agent_data)
            except (TypeError, ValueError) as e:
                logger.error(f"Failed to serialize agent data: {e}")
                raise SerializationError(f"Failed to serialize agent data: {e}") from e
            
            # Save to Redis (cache) if available
            if self.redis_available and self.redis_client:
                try:
                    cache_key = f"agent:{agent_id}"
                    await self.redis_client.setex(
                        cache_key,
                        ttl_seconds,
                        serialized_data,
                    )
                    logger.debug(f"Agent {agent_id} cached in Redis with TTL {ttl_seconds}s")
                except Exception as e:
                    logger.warning(f"Failed to cache agent in Redis: {e}")
                    # Non-fatal, continue to PostgreSQL
            
            # Save to PostgreSQL (persistent) with retry
            await self._save_agent_postgres(agent_id, agent_data, serialized_data)
            
            logger.info(f"Agent {agent_id} saved successfully")
            
        except (ConnectionError, SerializationError):
            raise
        except Exception as e:
            logger.error(f"Failed to save agent {agent_id}: {e}")
            raise StateManagerError(f"Failed to save agent: {e}") from e

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((
            asyncpg.exceptions.PostgresError,
            asyncpg.exceptions.InterfaceError,
        )),
        reraise=True,
    )
    async def _save_agent_postgres(
        self,
        agent_id: str,
        agent_data: Dict[str, Any],
        serialized_data: str,
    ) -> None:
        """
        Save agent to PostgreSQL with retry logic.
        
        Args:
            agent_id: Agent identifier
            agent_data: Agent data dictionary
            serialized_data: Pre-serialized JSON string
        """
        async with self.postgres_pool.acquire() as conn:
            # Upsert agent state
            await conn.execute(
                """
                INSERT INTO agent_states (
                    agent_id,
                    state_data,
                    created_at,
                    updated_at
                )
                VALUES ($1, $2, $3, $3)
                ON CONFLICT (agent_id)
                DO UPDATE SET
                    state_data = EXCLUDED.state_data,
                    updated_at = EXCLUDED.updated_at
                """,
                agent_id,
                serialized_data,
                datetime.utcnow(),
            )

    async def get_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """
        Get agent state from Redis (cache) with fallback to PostgreSQL.
        
        Args:
            agent_id: Unique agent identifier
            
        Returns:
            Agent state data or None if not found
            
        Raises:
            ConnectionError: If PostgreSQL is not connected
            SerializationError: If data cannot be deserialized
            StateManagerError: If get operation fails
        """
        if not self.postgres_pool:
            raise ConnectionError("Not connected to PostgreSQL. Call connect() first.")
        
        try:
            # Try Redis first if available
            if self.redis_available and self.redis_client:
                try:
                    cache_key = f"agent:{agent_id}"
                    cached_data = await self.redis_client.get(cache_key)
                    
                    if cached_data:
                        logger.debug(f"Agent {agent_id} found in Redis cache")
                        try:
                            return json.loads(cached_data)
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to deserialize cached data: {e}")
                            # Continue to PostgreSQL fallback
                            
                except Exception as e:
                    logger.warning(f"Failed to get agent from Redis: {e}")
                    # Continue to PostgreSQL fallback
            
            # Fallback to PostgreSQL
            agent_data = await self._get_agent_postgres(agent_id)
            
            if agent_data:
                logger.debug(f"Agent {agent_id} found in PostgreSQL")
                
                # Repopulate Redis cache if available
                if self.redis_available and self.redis_client:
                    try:
                        cache_key = f"agent:{agent_id}"
                        serialized_data = json.dumps(agent_data)
                        await self.redis_client.setex(
                            cache_key,
                            3600,  # 1 hour TTL
                            serialized_data,
                        )
                        logger.debug(f"Agent {agent_id} re-cached in Redis")
                    except Exception as e:
                        logger.warning(f"Failed to re-cache agent: {e}")
                
                return agent_data
            
            logger.debug(f"Agent {agent_id} not found")
            return None
            
        except (ConnectionError, SerializationError):
            raise
        except Exception as e:
            logger.error(f"Failed to get agent {agent_id}: {e}")
            raise StateManagerError(f"Failed to get agent: {e}") from e

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((
            asyncpg.exceptions.PostgresError,
            asyncpg.exceptions.InterfaceError,
        )),
        reraise=True,
    )
    async def _get_agent_postgres(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """
        Get agent from PostgreSQL with retry logic.
        
        Args:
            agent_id: Agent identifier
            
        Returns:
            Agent data or None if not found
        """
        async with self.postgres_pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT state_data
                FROM agent_states
                WHERE agent_id = $1
                """,
                agent_id,
            )
            
            if row:
                try:
                    return json.loads(row["state_data"])
                except json.JSONDecodeError as e:
                    logger.error(f"Failed to deserialize agent data: {e}")
                    raise SerializationError(
                        f"Failed to deserialize agent data: {e}"
                    ) from e
            
            return None

    async def delete_agent(self, agent_id: str) -> bool:
        """
        Delete agent state from both Redis and PostgreSQL.
        
        Args:
            agent_id: Unique agent identifier
            
        Returns:
            True if agent was deleted, False if not found
            
        Raises:
            ConnectionError: If PostgreSQL is not connected
            StateManagerError: If delete operation fails
        """
        if not self.postgres_pool:
            raise ConnectionError("Not connected to PostgreSQL. Call connect() first.")
        
        try:
            deleted = False
            
            # Delete from Redis if available
            if self.redis_available and self.redis_client:
                try:
                    cache_key = f"agent:{agent_id}"
                    redis_deleted = await self.redis_client.delete(cache_key)
                    if redis_deleted:
                        logger.debug(f"Agent {agent_id} deleted from Redis")
                        deleted = True
                except Exception as e:
                    logger.warning(f"Failed to delete agent from Redis: {e}")
            
            # Delete from PostgreSQL with retry
            postgres_deleted = await self._delete_agent_postgres(agent_id)
            if postgres_deleted:
                deleted = True
            
            if deleted:
                logger.info(f"Agent {agent_id} deleted successfully")
            else:
                logger.debug(f"Agent {agent_id} not found for deletion")
            
            return deleted
            
        except ConnectionError:
            raise
        except Exception as e:
            logger.error(f"Failed to delete agent {agent_id}: {e}")
            raise StateManagerError(f"Failed to delete agent: {e}") from e

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((
            asyncpg.exceptions.PostgresError,
            asyncpg.exceptions.InterfaceError,
        )),
        reraise=True,
    )
    async def _delete_agent_postgres(self, agent_id: str) -> bool:
        """
        Delete agent from PostgreSQL with retry logic.
        
        Args:
            agent_id: Agent identifier
            
        Returns:
            True if deleted, False if not found
        """
        async with self.postgres_pool.acquire() as conn:
            result = await conn.execute(
                """
                DELETE FROM agent_states
                WHERE agent_id = $1
                """,
                agent_id,
            )
            
            # Result format: "DELETE N" where N is number of rows deleted
            rows_deleted = int(result.split()[-1])
            return rows_deleted > 0


    async def cache_result(
        self,
        key: str,
        value: Any,
        ttl_seconds: int = 300,
    ) -> None:
        """
        Cache a result in Redis with TTL.
        
        Args:
            key: Cache key
            value: Value to cache (will be JSON serialized)
            ttl_seconds: Time-to-live in seconds (default: 5 minutes)
            
        Raises:
            SerializationError: If value cannot be serialized
            StateManagerError: If caching fails
        """
        if not self.redis_available or not self.redis_client:
            logger.debug("Redis not available, skipping cache")
            return
        
        try:
            # Serialize value
            try:
                serialized_value = json.dumps(value)
            except (TypeError, ValueError) as e:
                logger.error(f"Failed to serialize cache value: {e}")
                raise SerializationError(f"Failed to serialize value: {e}") from e
            
            # Set in Redis with TTL
            await self.redis_client.setex(
                key,
                ttl_seconds,
                serialized_value,
            )
            
            logger.debug(f"Cached key '{key}' with TTL {ttl_seconds}s")
            
        except SerializationError:
            raise
        except Exception as e:
            logger.error(f"Failed to cache key '{key}': {e}")
            raise StateManagerError(f"Failed to cache: {e}") from e

    async def get_cached(self, key: str) -> Optional[Any]:
        """
        Get a cached result from Redis.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or Redis unavailable
            
        Raises:
            SerializationError: If cached data cannot be deserialized
            StateManagerError: If get operation fails
        """
        if not self.redis_available or not self.redis_client:
            logger.debug("Redis not available, cache miss")
            return None
        
        try:
            cached_data = await self.redis_client.get(key)
            
            if cached_data is None:
                logger.debug(f"Cache miss for key '{key}'")
                return None
            
            # Deserialize value
            try:
                value = json.loads(cached_data)
                logger.debug(f"Cache hit for key '{key}'")
                return value
            except json.JSONDecodeError as e:
                logger.error(f"Failed to deserialize cached data: {e}")
                raise SerializationError(
                    f"Failed to deserialize cached data: {e}"
                ) from e
                
        except SerializationError:
            raise
        except Exception as e:
            logger.error(f"Failed to get cached key '{key}': {e}")
            raise StateManagerError(f"Failed to get cached: {e}") from e

    async def invalidate_cache(self, key: str) -> bool:
        """
        Invalidate (delete) a cached result from Redis.
        
        Args:
            key: Cache key to invalidate
            
        Returns:
            True if key was deleted, False if not found or Redis unavailable
            
        Raises:
            StateManagerError: If invalidation fails
        """
        if not self.redis_available or not self.redis_client:
            logger.debug("Redis not available, cannot invalidate cache")
            return False
        
        try:
            deleted = await self.redis_client.delete(key)
            
            if deleted:
                logger.debug(f"Cache invalidated for key '{key}'")
                return True
            else:
                logger.debug(f"Cache key '{key}' not found for invalidation")
                return False
                
        except Exception as e:
            logger.error(f"Failed to invalidate cache key '{key}': {e}")
            raise StateManagerError(f"Failed to invalidate cache: {e}") from e


    async def close(self) -> None:
        """Close connections to Redis and PostgreSQL."""
        try:
            # Close Redis connection
            if self.redis_client:
                await self.redis_client.close()
                logger.info("Redis connection closed")

            # Close PostgreSQL pool
            if self.postgres_pool:
                await self.postgres_pool.close()
                logger.info("PostgreSQL connection pool closed")

        except Exception as e:
            logger.error(f"Error closing State Manager connections: {e}")

    async def disconnect(self) -> None:
        """
        Disconnect from Redis and PostgreSQL.

        Alias for close() for backward compatibility with tests.
        """
        await self.close()

    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
