"""
Tests for Human Proxy Service Improvements

Tests the new features:
1. PostgreSQL persistence
2. Event-driven approval requests
3. Multiple operator support
4. Timeout handling
"""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch
import uuid


# Mock the database pool for testing
@pytest.fixture
def mock_db_pool():
    """Mock asyncpg connection pool"""
    pool = AsyncMock()
    conn = AsyncMock()
    
    # Mock acquire context manager
    pool.acquire.return_value.__aenter__.return_value = conn
    pool.acquire.return_value.__aexit__.return_value = None
    
    # Mock fetch to return empty list
    conn.fetch.return_value = []
    conn.execute.return_value = None
    
    return pool


@pytest.fixture
def connection_manager(mock_db_pool):
    """Create ConnectionManager with mocked database"""
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
    
    from human_proxy.service import ConnectionManager
    
    manager = ConnectionManager()
    manager.db_pool = mock_db_pool
    return manager


@pytest.mark.asyncio
async def test_event_driven_approval_immediate_response(connection_manager):
    """
    Test that event-driven approval responds immediately when operator responds
    
    This validates Requirement 7.1 - event-driven approach
    """
    from human_proxy.service import ApprovalRequest, ApprovalResponse
    
    request = ApprovalRequest(
        request_id=str(uuid.uuid4()),
        agent_id="test-agent",
        agent_name="TestAgent",
        action="test_action",
        context={},
        timeout_seconds=10
    )
    
    # Simulate operator response after 0.1 seconds
    async def simulate_operator_response():
        await asyncio.sleep(0.1)
        
        # Simulate operator responding
        response = ApprovalResponse(
            request_id=request.request_id,
            approved=True,
            feedback="Approved by test",
            timestamp=datetime.utcnow()
        )
        
        connection_manager.approval_responses[request.request_id] = response
        
        if request.request_id in connection_manager.approval_events:
            connection_manager.approval_events[request.request_id].set()
    
    # Start both tasks
    response_task = asyncio.create_task(simulate_operator_response())
    
    start_time = asyncio.get_event_loop().time()
    result = await connection_manager.request_approval(request)
    end_time = asyncio.get_event_loop().time()
    
    await response_task
    
    # Verify response is correct
    assert result.request_id == request.request_id
    assert result.approved is True
    assert result.feedback == "Approved by test"
    
    # Verify it responded quickly (not polling delay)
    elapsed = end_time - start_time
    assert elapsed < 0.5, f"Response took {elapsed}s, should be immediate (<0.5s)"
    
    print(f"✓ Event-driven approval responded in {elapsed:.3f}s")


@pytest.mark.asyncio
async def test_approval_timeout_handling(connection_manager):
    """
    Test that approval requests timeout correctly
    
    This validates Requirement 7.4 - timeout handling
    """
    from human_proxy.service import ApprovalRequest
    
    request = ApprovalRequest(
        request_id=str(uuid.uuid4()),
        agent_id="test-agent",
        agent_name="TestAgent",
        action="test_action",
        context={},
        timeout_seconds=1  # Short timeout for testing
    )
    
    start_time = asyncio.get_event_loop().time()
    result = await connection_manager.request_approval(request)
    end_time = asyncio.get_event_loop().time()
    
    # Verify timeout response
    assert result.request_id == request.request_id
    assert result.approved is False
    assert "timed out" in result.feedback.lower()
    
    # Verify timeout duration is correct
    elapsed = end_time - start_time
    assert 0.9 < elapsed < 1.5, f"Timeout took {elapsed}s, expected ~1s"
    
    print(f"✓ Approval timeout handled correctly in {elapsed:.3f}s")


@pytest.mark.asyncio
async def test_multiple_operators_first_responder_wins(connection_manager):
    """
    Test that with multiple operators, first responder wins
    
    This validates Requirement 7.5 - multiple operator support
    """
    from human_proxy.service import ApprovalRequest, HumanMessage
    
    request_id = str(uuid.uuid4())
    
    # Simulate 3 operators responding at different times
    async def operator_response(operator_id: str, delay: float, approved: bool):
        await asyncio.sleep(delay)
        
        await connection_manager.process_human_response(
            message_id=str(uuid.uuid4()),
            content=f"Response from {operator_id}",
            metadata={
                "request_id": request_id,
                "approved": approved,
                "feedback": f"From {operator_id}"
            },
            client_id=operator_id
        )
    
    # Add request to pending
    from human_proxy.service import ApprovalRequest
    request = ApprovalRequest(
        request_id=request_id,
        agent_id="test-agent",
        agent_name="TestAgent",
        action="test_action",
        context={},
        timeout_seconds=5
    )
    connection_manager.pending_approvals[request_id] = request
    
    # Create event
    event = asyncio.Event()
    connection_manager.approval_events[request_id] = event
    
    # Start 3 operators responding
    tasks = [
        asyncio.create_task(operator_response("operator-1", 0.3, False)),  # Slowest
        asyncio.create_task(operator_response("operator-2", 0.1, True)),   # Fastest - should win
        asyncio.create_task(operator_response("operator-3", 0.2, False)),  # Middle
    ]
    
    # Wait for event
    await asyncio.wait_for(event.wait(), timeout=2.0)
    
    # Wait for all operators to finish
    await asyncio.gather(*tasks)
    
    # Verify operator-2 won (first responder)
    assert request_id in connection_manager.approval_responses
    response = connection_manager.approval_responses[request_id]
    assert response.approved is True
    assert "operator-2" in response.feedback
    
    # Verify request was removed from pending
    assert request_id not in connection_manager.pending_approvals
    
    print("✓ Multiple operators: first responder (operator-2) won")


@pytest.mark.asyncio
async def test_message_persistence_to_db(connection_manager):
    """
    Test that messages are saved to database
    
    This validates Requirement 7.2 - message persistence
    """
    from human_proxy.service import HumanMessage
    
    message = HumanMessage(
        message_id=str(uuid.uuid4()),
        direction="to_human",
        agent_id="test-agent",
        content="Test message",
        metadata={"test": True},
        timestamp=datetime.utcnow()
    )
    
    # Save message
    await connection_manager.save_message_to_db(message)
    
    # Verify database was called
    assert connection_manager.db_pool.acquire.called
    
    # Get the connection mock
    conn = await connection_manager.db_pool.acquire().__aenter__()
    
    # Verify execute was called with INSERT
    assert conn.execute.called
    call_args = conn.execute.call_args[0]
    assert "INSERT INTO conversations" in call_args[0]
    
    print("✓ Message persistence to database works")


@pytest.mark.asyncio
async def test_load_message_history_on_startup(connection_manager):
    """
    Test that message history is loaded from database on startup
    
    This validates Requirement 7.2 - persistence across restarts
    """
    # Mock database to return some messages
    mock_messages = [
        {
            'id': str(uuid.uuid4()),
            'messages': [
                {
                    'message_id': str(uuid.uuid4()),
                    'direction': 'to_human',
                    'agent_id': 'agent-1',
                    'content': 'Test message 1',
                    'metadata': {},
                    'timestamp': datetime.utcnow().isoformat()
                }
            ],
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow(),
            'metadata': {}
        }
    ]
    
    conn = await connection_manager.db_pool.acquire().__aenter__()
    conn.fetch.return_value = mock_messages
    
    # Load history
    await connection_manager.load_message_history()
    
    # Verify messages were loaded
    assert len(connection_manager.message_history) > 0
    assert connection_manager.message_history[0].content == 'Test message 1'
    
    print(f"✓ Loaded {len(connection_manager.message_history)} messages from database")


def test_no_polling_in_request_approval():
    """
    Verify that request_approval doesn't use polling (asyncio.sleep in loop)
    
    This is a code inspection test for Requirement 7.1
    """
    import inspect
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
    
    from human_proxy.service import ConnectionManager
    
    # Get source code of request_approval method
    source = inspect.getsource(ConnectionManager.request_approval)
    
    # Check that it doesn't have a while True loop with sleep (polling pattern)
    has_while_true = "while True:" in source
    has_sleep_in_loop = "await asyncio.sleep" in source and "while" in source
    
    # It should use asyncio.wait_for instead
    has_wait_for = "asyncio.wait_for" in source
    has_event_wait = "event.wait()" in source
    
    assert not (has_while_true and has_sleep_in_loop), "request_approval still uses polling!"
    assert has_wait_for, "request_approval should use asyncio.wait_for"
    assert has_event_wait, "request_approval should use event.wait()"
    
    print("✓ request_approval uses event-driven approach (no polling)")


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "-s"])
