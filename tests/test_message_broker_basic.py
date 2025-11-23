"""Basic tests for Message Broker functionality."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from src.common.message_broker import MessageBroker, ConnectionError, TimeoutError


@pytest.mark.asyncio
async def test_message_broker_initialization():
    """Test that MessageBroker initializes with correct parameters."""
    broker = MessageBroker(
        host="test-host",
        port=5673,
        user="test-user",
        password="test-pass",
        virtual_host="/test",
    )
    
    assert broker.host == "test-host"
    assert broker.port == 5673
    assert broker.user == "test-user"
    assert broker.password == "test-pass"
    assert broker.virtual_host == "/test"
    assert broker.connection is None
    assert broker.channel is None
    assert broker.queues == {}
    assert broker.pending_tasks == {}


@pytest.mark.asyncio
async def test_connect_raises_error_when_not_connected():
    """Test that operations raise ConnectionError when not connected."""
    broker = MessageBroker()
    
    with pytest.raises(ConnectionError, match="Not connected to RabbitMQ"):
        await broker.create_queues(["test_queue"])
    
    with pytest.raises(ConnectionError, match="Not connected to RabbitMQ"):
        await broker.send_task(
            agent_id="test-agent",
            task_id="test-task",
            input_data={"test": "data"},
        )


@pytest.mark.asyncio
async def test_message_broker_structure():
    """Test that MessageBroker has all required methods."""
    broker = MessageBroker()
    
    # Check all required methods exist
    assert hasattr(broker, "connect")
    assert hasattr(broker, "create_queues")
    assert hasattr(broker, "send_task")
    assert hasattr(broker, "close")
    
    # Check methods are callable
    assert callable(broker.connect)
    assert callable(broker.create_queues)
    assert callable(broker.send_task)
    assert callable(broker.close)


@pytest.mark.asyncio
async def test_context_manager_support():
    """Test that MessageBroker supports async context manager."""
    broker = MessageBroker()
    
    # Check context manager methods exist
    assert hasattr(broker, "__aenter__")
    assert hasattr(broker, "__aexit__")
    assert callable(broker.__aenter__)
    assert callable(broker.__aexit__)
