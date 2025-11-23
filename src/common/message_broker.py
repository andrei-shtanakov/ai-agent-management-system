"""Message Broker integration for RabbitMQ using aio-pika."""

import asyncio
import json
import logging
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime

import aio_pika
from aio_pika import Connection, Channel, Queue, Exchange, Message, IncomingMessage
from aio_pika.abc import AbstractRobustConnection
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
    """Raised when connection to RabbitMQ fails."""
    pass


class TimeoutError(MessageBrokerError):
    """Raised when task execution times out."""
    pass


class MessageBroker:
    """
    RabbitMQ integration for asynchronous task communication.
    
    Handles:
    - Connection management with retry logic
    - Queue creation and management
    - Task sending with correlation ID tracking
    - Result waiting with timeout handling
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 5672,
        user: str = "guest",
        password: str = "guest",
        virtual_host: str = "/",
    ):
        """
        Initialize Message Broker.
        
        Args:
            host: RabbitMQ host
            port: RabbitMQ port
            user: RabbitMQ username
            password: RabbitMQ password
            virtual_host: RabbitMQ virtual host
        """
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.virtual_host = virtual_host
        
        self.connection: Optional[AbstractRobustConnection] = None
        self.channel: Optional[Channel] = None
        self.queues: Dict[str, Queue] = {}
        
        # Track pending tasks waiting for results
        self.pending_tasks: Dict[str, asyncio.Future] = {}
        
        # Result queue for receiving task results
        self.result_queue: Optional[Queue] = None
        self.result_consumer_task: Optional[asyncio.Task] = None

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        retry=retry_if_exception_type(aio_pika.exceptions.AMQPConnectionError),
        reraise=True,
    )
    async def connect(self) -> None:
        """
        Establish connection to RabbitMQ with retry logic.
        
        Uses exponential backoff: 1s, 2s, 4s, 8s, 16s (max 30s)
        Maximum 5 attempts before giving up.
        
        Raises:
            ConnectionError: If connection fails after all retries
        """
        try:
            url = f"amqp://{self.user}:{self.password}@{self.host}:{self.port}{self.virtual_host}"
            
            logger.info(f"Connecting to RabbitMQ at {self.host}:{self.port}")
            
            # Create robust connection that auto-reconnects
            self.connection = await aio_pika.connect_robust(
                url,
                timeout=10,
            )
            
            # Create channel
            self.channel = await self.connection.channel()
            
            # Set QoS - prefetch 1 message at a time
            await self.channel.set_qos(prefetch_count=1)
            
            logger.info("Successfully connected to RabbitMQ")
            
        except aio_pika.exceptions.AMQPConnectionError as e:
            logger.error(f"Failed to connect to RabbitMQ: {e}")
            raise ConnectionError(f"Failed to connect to RabbitMQ: {e}") from e
        except Exception as e:
            logger.error(f"Unexpected error connecting to RabbitMQ: {e}")
            raise ConnectionError(f"Unexpected error: {e}") from e

    async def create_queues(self, queue_names: List[str]) -> None:
        """
        Create necessary queues in RabbitMQ.
        
        Args:
            queue_names: List of queue names to create
            
        Raises:
            ConnectionError: If not connected to RabbitMQ
            MessageBrokerError: If queue creation fails
        """
        if not self.channel:
            raise ConnectionError("Not connected to RabbitMQ. Call connect() first.")
        
        try:
            for queue_name in queue_names:
                logger.info(f"Creating queue: {queue_name}")
                
                # Declare queue as durable (survives broker restart)
                queue = await self.channel.declare_queue(
                    queue_name,
                    durable=True,
                    auto_delete=False,
                )
                
                self.queues[queue_name] = queue
                logger.info(f"Queue '{queue_name}' created successfully")
                
        except Exception as e:
            logger.error(f"Failed to create queues: {e}")
            raise MessageBrokerError(f"Failed to create queues: {e}") from e

    async def _start_result_consumer(self) -> None:
        """
        Start consuming results from the agent_results queue.
        
        This runs as a background task and matches results to pending tasks
        using correlation_id.
        """
        if not self.channel:
            raise ConnectionError("Not connected to RabbitMQ")
        
        # Create or get result queue
        if "agent_results" not in self.queues:
            await self.create_queues(["agent_results"])
        
        self.result_queue = self.queues["agent_results"]
        
        # Start consuming
        async with self.result_queue.iterator() as queue_iter:
            async for message in queue_iter:
                async with message.process():
                    await self._handle_result_message(message)

    async def _handle_result_message(self, message: IncomingMessage) -> None:
        """
        Handle incoming result message.
        
        Args:
            message: Incoming message from agent_results queue
        """
        try:
            correlation_id = message.correlation_id
            
            if not correlation_id:
                logger.warning("Received result message without correlation_id")
                return
            
            # Check if we have a pending task waiting for this result
            if correlation_id not in self.pending_tasks:
                logger.warning(f"Received result for unknown task: {correlation_id}")
                return
            
            # Parse result
            result_data = json.loads(message.body.decode())
            
            # Resolve the future with the result
            future = self.pending_tasks[correlation_id]
            if not future.done():
                future.set_result(result_data)
            
            # Clean up
            del self.pending_tasks[correlation_id]
            
            logger.info(f"Result received for task {correlation_id}")
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to decode result message: {e}")
        except Exception as e:
            logger.error(f"Error handling result message: {e}")

    async def send_task(
        self,
        agent_id: str,
        task_id: str,
        input_data: Dict[str, Any],
        routing_key: str = "agent_tasks",
        timeout_seconds: int = 300,
    ) -> Dict[str, Any]:
        """
        Send task to agent and wait for result.
        
        Args:
            agent_id: ID of the agent to execute the task
            task_id: Unique task identifier
            input_data: Task input data
            routing_key: Queue to send task to (default: agent_tasks)
            timeout_seconds: Maximum time to wait for result (default: 300s)
            
        Returns:
            Task result data
            
        Raises:
            ConnectionError: If not connected to RabbitMQ
            TimeoutError: If task execution exceeds timeout
            MessageBrokerError: If sending fails
        """
        if not self.channel:
            raise ConnectionError("Not connected to RabbitMQ. Call connect() first.")
        
        # Ensure result consumer is running
        if not self.result_consumer_task or self.result_consumer_task.done():
            self.result_consumer_task = asyncio.create_task(
                self._start_result_consumer()
            )
        
        # Generate correlation ID for request-response matching
        correlation_id = str(uuid.uuid4())
        
        # Create task message
        task_message = {
            "task_id": task_id,
            "agent_id": agent_id,
            "input_data": input_data,
            "timestamp": datetime.utcnow().isoformat(),
        }
        
        # Create future to wait for result
        result_future: asyncio.Future = asyncio.Future()
        self.pending_tasks[correlation_id] = result_future
        
        try:
            # Ensure task queue exists
            if routing_key not in self.queues:
                await self.create_queues([routing_key])
            
            # Create message
            message = Message(
                body=json.dumps(task_message).encode(),
                correlation_id=correlation_id,
                reply_to="agent_results",
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                content_type="application/json",
            )
            
            # Send message to queue
            await self.channel.default_exchange.publish(
                message,
                routing_key=routing_key,
            )
            
            logger.info(
                f"Task {task_id} sent to {routing_key} "
                f"(correlation_id: {correlation_id})"
            )
            
            # Wait for result with timeout
            try:
                result = await asyncio.wait_for(
                    result_future,
                    timeout=timeout_seconds,
                )
                return result
                
            except asyncio.TimeoutError:
                # Clean up pending task
                if correlation_id in self.pending_tasks:
                    del self.pending_tasks[correlation_id]
                
                error_msg = (
                    f"Task {task_id} timed out after {timeout_seconds} seconds"
                )
                logger.error(error_msg)
                raise TimeoutError(error_msg)
                
        except TimeoutError:
            raise
        except Exception as e:
            # Clean up on error
            if correlation_id in self.pending_tasks:
                del self.pending_tasks[correlation_id]
            
            logger.error(f"Failed to send task: {e}")
            raise MessageBrokerError(f"Failed to send task: {e}") from e

    async def close(self) -> None:
        """Close connection to RabbitMQ."""
        try:
            # Cancel result consumer
            if self.result_consumer_task and not self.result_consumer_task.done():
                self.result_consumer_task.cancel()
                try:
                    await self.result_consumer_task
                except asyncio.CancelledError:
                    pass
            
            # Close channel
            if self.channel and not self.channel.is_closed:
                await self.channel.close()
            
            # Close connection
            if self.connection and not self.connection.is_closed:
                await self.connection.close()
            
            logger.info("Message Broker connection closed")
            
        except Exception as e:
            logger.error(f"Error closing Message Broker: {e}")

    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
