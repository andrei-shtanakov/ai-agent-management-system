"""Basic tests for State Manager functionality."""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from src.common.state_manager import StateManager, ConnectionError, SerializationError


@pytest.mark.asyncio
async def test_state_manager_initialization():
    """Test that StateManager initializes with correct parameters."""
    manager = StateManager(
        redis_host="test-redis",
        redis_port=6380,
        redis_db=1,
        redis_password="redis-pass",
        postgres_host="test-postgres",
        postgres_port=5433,
        postgres_db="test-db",
        postgres_user="test-user",
        postgres_password="test-pass",
    )
    
    assert manager.redis_host == "test-redis"
    assert manager.redis_port == 6380
    assert manager.redis_db == 1
    assert manager.redis_password == "redis-pass"
    assert manager.postgres_host == "test-postgres"
    assert manager.postgres_port == 5433
    assert manager.postgres_db == "test-db"
    assert manager.postgres_user == "test-user"
    assert manager.postgres_password == "test-pass"
    assert manager.redis_client is None
    assert manager.postgres_pool is None
    assert manager.redis_available is True


@pytest.mark.asyncio
async def test_operations_raise_error_when_not_connected():
    """Test that operations raise ConnectionError when not connected."""
    manager = StateManager()
    
    with pytest.raises(ConnectionError, match="Not connected to PostgreSQL"):
        await manager.save_agent("test-agent", {"state": "data"})
    
    with pytest.raises(ConnectionError, match="Not connected to PostgreSQL"):
        await manager.get_agent("test-agent")
    
    with pytest.raises(ConnectionError, match="Not connected to PostgreSQL"):
        await manager.delete_agent("test-agent")


@pytest.mark.asyncio
async def test_state_manager_structure():
    """Test that StateManager has all required methods."""
    manager = StateManager()
    
    # Check all required methods exist
    assert hasattr(manager, "connect")
    assert hasattr(manager, "save_agent")
    assert hasattr(manager, "get_agent")
    assert hasattr(manager, "delete_agent")
    assert hasattr(manager, "cache_result")
    assert hasattr(manager, "get_cached")
    assert hasattr(manager, "invalidate_cache")
    assert hasattr(manager, "close")
    
    # Check methods are callable
    assert callable(manager.connect)
    assert callable(manager.save_agent)
    assert callable(manager.get_agent)
    assert callable(manager.delete_agent)
    assert callable(manager.cache_result)
    assert callable(manager.get_cached)
    assert callable(manager.invalidate_cache)
    assert callable(manager.close)


@pytest.mark.asyncio
async def test_context_manager_support():
    """Test that StateManager supports async context manager."""
    manager = StateManager()
    
    # Check context manager methods exist
    assert hasattr(manager, "__aenter__")
    assert hasattr(manager, "__aexit__")
    assert callable(manager.__aenter__)
    assert callable(manager.__aexit__)


@pytest.mark.asyncio
async def test_cache_operations_when_redis_unavailable():
    """Test that cache operations handle Redis being unavailable gracefully."""
    manager = StateManager()
    manager.redis_available = False
    manager.redis_client = None
    
    # cache_result should not raise error when Redis unavailable
    await manager.cache_result("test-key", {"data": "value"})
    
    # get_cached should return None when Redis unavailable
    result = await manager.get_cached("test-key")
    assert result is None
    
    # invalidate_cache should return False when Redis unavailable
    deleted = await manager.invalidate_cache("test-key")
    assert deleted is False
