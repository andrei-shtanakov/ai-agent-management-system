"""Lightweight Message Broker using Redis Streams.

This is a drop-in replacement for RabbitMQ-based MessageBroker
that uses Redis Streams for task queuing and pub/sub.

Much lighter on resources - perfect for local development.
"""

import asyncio
import json
import logging
import uuid
from typing import Any, Dict, Optional
from datetime import datetime

import redis.asyncio as aioredis
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

logger = logging.getLogger(__name__)


class MessageBrokerError(Exception):
    """Base exception for Message Broker errors."""
    pass


class ConnectionError(MessageBrokerError):
    """Raised when connection to Redis fails."""
    pass


class TimeoutError(MessageBrokerError):
    """Raised when task execution times out."""
    pass


class RedisMessageBroker:
    """
    Lightweight message broker using Redis Streams.

    Drop-in replacement for RabbitMQ MessageBroker with same API.
    Uses Redis Streams for task queuing - much lighter on resources.

    Compatible with existing code that uses MessageBroker.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        password: Optional[str] = None,
        db: int = 0,
    ):
        """
        Initialize Redis Message Broker.

        Args:
            host: Redis host
            port: Redis port
            password: Redis password (optional)
            db: Redis database number
        """
        self.host = host
        self.port = port
        self.password = password
        self.db = db

        self.redis: Optional[aioredis.Redis] = None

        # Track pending tasks waiting for results
        self.pending_tasks: Dict[str, asyncio.Future] = {}

        # Consumer task for result stream
        self.result_consumer_task: Optional[asyncio.Task] = None

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        retry=retry_if_exception_type(aioredis.ConnectionError),
        reraise=True,
    )
    async def connect(self) -> None:
        """
        Establish connection to Redis with retry logic.

        Uses exponential backoff: 1s, 2s, 4s, 8s, 16s (max 30s)
        Maximum 5 attempts before giving up.

        Raises:
            ConnectionError: If connection fails after all retries
        """
        try:
            logger.info(f"Connecting to Redis at {self.host}:{self.port}")

            self.redis = await aioredis.from_url(
                f"redis://{self.host}:{self.port}/{self.db}",
                password=self.password,
                encoding="utf-8",
                decode_responses=True,
            )

            # Test connection
            await self.redis.ping()

            # Start result consumer
            self.result_consumer_task = asyncio.create_task(
                self._consume_results()
            )

            logger.info("Successfully connected to Redis")

        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise ConnectionError(f"Redis connection failed: {e}") from e

    async def disconnect(self) -> None:
        """Disconnect from Redis and cleanup."""
        logger.info("Disconnecting from Redis")

        # Cancel result consumer
        if self.result_consumer_task:
            self.result_consumer_task.cancel()
            try:
                await self.result_consumer_task
            except asyncio.CancelledError:
                pass

        # Close Redis connection
        if self.redis:
            await self.redis.close()

        logger.info("Disconnected from Redis")

    async def create_queue(self, queue_name: str) -> None:
        """
        Create a queue (stream) if it doesn't exist.

        Args:
            queue_name: Name of the queue
        """
        # Redis Streams are created automatically on first write
        logger.info(f"Queue '{queue_name}' ready (streams auto-create)")

    async def send_task(
        self,
        queue_name: str,
        task_data: Dict[str, Any],
        correlation_id: Optional[str] = None,
    ) -> str:
        """
        Send a task to a queue.

        Args:
            queue_name: Name of the queue
            task_data: Task data to send
            correlation_id: Optional correlation ID for tracking

        Returns:
            Correlation ID of the sent task
        """
        if not self.redis:
            raise ConnectionError("Not connected to Redis")

        correlation_id = correlation_id or str(uuid.uuid4())

        # Prepare message
        message = {
            "correlation_id": correlation_id,
            "task_data": json.dumps(task_data),
            "timestamp": datetime.utcnow().isoformat(),
        }

        # Add to stream
        stream_key = f"queue:{queue_name}"
        await self.redis.xadd(stream_key, message)

        logger.debug(
            f"Sent task to queue '{queue_name}' "
            f"with correlation_id={correlation_id}"
        )

        return correlation_id

    async def wait_for_result(
        self,
        correlation_id: str,
        timeout: float = 60.0,
    ) -> Dict[str, Any]:
        """
        Wait for a task result.

        Args:
            correlation_id: Correlation ID of the task
            timeout: Timeout in seconds

        Returns:
            Task result data

        Raises:
            TimeoutError: If result not received within timeout
        """
        # Create future for this task
        future = asyncio.Future()
        self.pending_tasks[correlation_id] = future

        try:
            # Wait for result with timeout
            result = await asyncio.wait_for(future, timeout=timeout)
            return result

        except asyncio.TimeoutError:
            logger.error(
                f"Timeout waiting for result "
                f"(correlation_id={correlation_id})"
            )
            raise TimeoutError(
                f"No result received within {timeout}s"
            ) from None

        finally:
            # Cleanup
            self.pending_tasks.pop(correlation_id, None)

    async def consume_tasks(
        self,
        queue_name: str,
        callback,
        consumer_tag: str = "worker",
    ) -> None:
        """
        Consume tasks from a queue.

        Args:
            queue_name: Name of the queue to consume from
            callback: Async callback function to process tasks
            consumer_tag: Identifier for this consumer
        """
        if not self.redis:
            raise ConnectionError("Not connected to Redis")

        stream_key = f"queue:{queue_name}"
        consumer_group = f"group:{queue_name}"

        # Create consumer group if it doesn't exist
        try:
            await self.redis.xgroup_create(
                stream_key,
                consumer_group,
                id="0",
                mkstream=True
            )
        except aioredis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

        logger.info(f"Started consuming from queue '{queue_name}'")

        # Consumer loop
        while True:
            try:
                # Read from stream
                messages = await self.redis.xreadgroup(
                    consumer_group,
                    consumer_tag,
                    {stream_key: ">"},
                    count=1,
                    block=1000,  # 1 second block
                )

                if not messages:
                    continue

                # Process messages
                for stream, items in messages:
                    for message_id, data in items:
                        try:
                            # Parse task data
                            task_data = json.loads(data["task_data"])
                            correlation_id = data["correlation_id"]

                            # Call callback
                            result = await callback(task_data)

                            # Send result back
                            await self._send_result(correlation_id, result)

                            # Acknowledge message
                            await self.redis.xack(
                                stream_key,
                                consumer_group,
                                message_id
                            )

                        except Exception as e:
                            logger.error(
                                f"Error processing task: {e}",
                                exc_info=True
                            )

            except asyncio.CancelledError:
                logger.info("Consumer cancelled")
                break

            except Exception as e:
                logger.error(f"Consumer error: {e}", exc_info=True)
                await asyncio.sleep(1)

    async def _send_result(
        self,
        correlation_id: str,
        result_data: Dict[str, Any],
    ) -> None:
        """Send a result to the result stream."""
        if not self.redis:
            return

        message = {
            "correlation_id": correlation_id,
            "result_data": json.dumps(result_data),
            "timestamp": datetime.utcnow().isoformat(),
        }

        await self.redis.xadd("stream:results", message)

    async def _consume_results(self) -> None:
        """Background task to consume results from result stream."""
        if not self.redis:
            return

        logger.info("Started result consumer")

        last_id = "0"

        while True:
            try:
                # Read from result stream
                messages = await self.redis.xread(
                    {"stream:results": last_id},
                    count=10,
                    block=1000,
                )

                if not messages:
                    continue

                # Process results
                for stream, items in messages:
                    for message_id, data in items:
                        last_id = message_id

                        correlation_id = data["correlation_id"]

                        # Find pending future
                        future = self.pending_tasks.get(correlation_id)
                        if future and not future.done():
                            result_data = json.loads(data["result_data"])
                            future.set_result(result_data)

            except asyncio.CancelledError:
                logger.info("Result consumer cancelled")
                break

            except Exception as e:
                logger.error(f"Result consumer error: {e}", exc_info=True)
                await asyncio.sleep(1)


# Alias for backward compatibility
MessageBroker = RedisMessageBroker
