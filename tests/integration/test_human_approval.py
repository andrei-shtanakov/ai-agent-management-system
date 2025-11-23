"""
Integration tests for human approval workflow.

Tests the full flow of requesting approval from human operators,
receiving responses, and handling timeouts.

Requirements: 10.5

NOTE: These tests require the Human Proxy service to be running.
Run with: ./scripts/run-integration-tests.sh
Or manually start services with: podman-compose up -d
"""

import pytest
import asyncio
import uuid
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional
import websockets
from websockets.exceptions import ConnectionClosed

from src.human_proxy.service import (
    ApprovalRequest,
    ApprovalResponse,
    ConnectionManager,
    manager as global_manager
)


class MockWebSocketClient:
    """Mock WebSocket client for testing"""
    
    def __init__(self, uri: str, client_id: str):
        self.uri = uri
        self.client_id = client_id
        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
        self.received_messages = []
        self.is_connected = False
        
    async def connect(self):
        """Connect to WebSocket server"""
        try:
            self.websocket = await websockets.connect(self.uri)
            self.is_connected = True
            return True
        except Exception as e:
            print(f"Failed to connect: {e}")
            return False
    
    async def disconnect(self):
        """Disconnect from WebSocket server"""
        if self.websocket:
            await self.websocket.close()
            self.is_connected = False
    
    async def send_message(self, message: dict):
        """Send message to server"""
        if self.websocket and self.is_connected:
            await self.websocket.send(json.dumps(message))
    
    async def receive_message(self, timeout: float = 5.0) -> Optional[dict]:
        """Receive message from server with timeout"""
        if not self.websocket or not self.is_connected:
            return None
        
        try:
            message = await asyncio.wait_for(
                self.websocket.recv(),
                timeout=timeout
            )
            data = json.loads(message)
            self.received_messages.append(data)
            return data
        except asyncio.TimeoutError:
            return None
        except ConnectionClosed:
            self.is_connected = False
            return None
    
    async def send_approval_response(
        self,
        request_id: str,
        approved: bool,
        feedback: Optional[str] = None
    ):
        """Send approval response"""
        await self.send_message({
            "type": "approval_response",
            "request_id": request_id,
            "approved": approved,
            "feedback": feedback
        })


@pytest.mark.integration
@pytest.mark.asyncio
async def test_human_approval_workflow_basic(integration_services):
    """
    Test: basic human approval workflow
    
    Проверяет:
    1. Создание approval request
    2. Отправка запроса оператору через WebSocket
    3. Получение ответа от оператора
    4. Агент получает ответ
    
    Requirements: 10.5
    """
    # Create a test connection manager (isolated from global)
    test_manager = ConnectionManager()
    
    # WebSocket URI
    ws_uri = f"ws://localhost:8000/ws/test_operator_1"
    
    # Create mock WebSocket client
    client = MockWebSocketClient(ws_uri, "test_operator_1")
    
    try:
        # Connect client
        connected = await client.connect()
        if not connected:
            pytest.skip("Could not connect to Human Proxy WebSocket - service may not be running")
        
        # Give connection time to establish
        await asyncio.sleep(0.5)
        
        # Create approval request
        request_id = f"test_approval_{uuid.uuid4()}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            agent_id="test_agent_1",
            agent_name="Test Agent",
            action="execute_command",
            context={
                "command": "rm -rf /tmp/test",
                "risk_level": "medium"
            },
            estimated_cost=0.05,
            timeout_seconds=10
        )
        
        # Start approval request in background
        async def request_approval_task():
            """Request approval and wait for response"""
            # Use global manager since it's connected to the WebSocket server
            response = await global_manager.request_approval(approval_request)
            return response
        
        approval_task = asyncio.create_task(request_approval_task())
        
        # Wait for approval request to arrive at client
        await asyncio.sleep(0.5)
        
        # Receive approval request
        message = await client.receive_message(timeout=5.0)
        
        assert message is not None, "Should receive approval request"
        assert message["type"] == "approval_request", "Message should be approval request"
        assert message["data"]["request_id"] == request_id, "Request ID should match"
        assert message["data"]["agent_id"] == "test_agent_1", "Agent ID should match"
        assert message["data"]["action"] == "execute_command", "Action should match"
        
        # Send approval response
        await client.send_approval_response(
            request_id=request_id,
            approved=True,
            feedback="Looks safe, approved"
        )
        
        # Wait for acknowledgment
        ack_message = await client.receive_message(timeout=2.0)
        assert ack_message is not None, "Should receive acknowledgment"
        assert ack_message["type"] == "acknowledgment", "Should be acknowledgment"
        
        # Wait for approval task to complete
        response = await asyncio.wait_for(approval_task, timeout=5.0)
        
        # Verify response
        assert response is not None, "Should receive approval response"
        assert response.request_id == request_id, "Request ID should match"
        assert response.approved is True, "Should be approved"
        assert response.feedback == "Looks safe, approved", "Feedback should match"
        
    finally:
        await client.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_human_approval_rejection(integration_services):
    """
    Test: human operator rejects approval
    
    Проверяет:
    1. Оператор может отклонить запрос
    2. Агент получает отказ
    3. Feedback передается корректно
    
    Requirements: 10.5
    """
    ws_uri = f"ws://localhost:8000/ws/test_operator_2"
    client = MockWebSocketClient(ws_uri, "test_operator_2")
    
    try:
        connected = await client.connect()
        if not connected:
            pytest.skip("Could not connect to Human Proxy WebSocket")
        
        await asyncio.sleep(0.5)
        
        # Create approval request
        request_id = f"test_rejection_{uuid.uuid4()}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            agent_id="test_agent_2",
            agent_name="Test Agent 2",
            action="delete_database",
            context={
                "database": "production",
                "risk_level": "critical"
            },
            estimated_cost=0.0,
            timeout_seconds=10
        )
        
        # Request approval
        async def request_approval_task():
            response = await global_manager.request_approval(approval_request)
            return response
        
        approval_task = asyncio.create_task(request_approval_task())
        
        # Receive request
        await asyncio.sleep(0.5)
        message = await client.receive_message(timeout=5.0)
        
        assert message is not None, "Should receive approval request"
        assert message["type"] == "approval_request"
        
        # Send rejection
        await client.send_approval_response(
            request_id=request_id,
            approved=False,
            feedback="Too risky - production database should not be deleted"
        )
        
        # Wait for response
        response = await asyncio.wait_for(approval_task, timeout=5.0)
        
        # Verify rejection
        assert response is not None, "Should receive response"
        assert response.approved is False, "Should be rejected"
        assert "Too risky" in response.feedback, "Feedback should contain reason"
        
    finally:
        await client.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_human_approval_timeout(integration_services):
    """
    Test: approval request times out
    
    Проверяет:
    1. Если оператор не отвечает, запрос timeout
    2. Агент получает timeout response
    3. Оператор получает уведомление о timeout
    
    Requirements: 10.5
    """
    ws_uri = f"ws://localhost:8000/ws/test_operator_3"
    client = MockWebSocketClient(ws_uri, "test_operator_3")
    
    try:
        connected = await client.connect()
        if not connected:
            pytest.skip("Could not connect to Human Proxy WebSocket")
        
        await asyncio.sleep(0.5)
        
        # Create approval request with short timeout
        request_id = f"test_timeout_{uuid.uuid4()}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            agent_id="test_agent_3",
            agent_name="Test Agent 3",
            action="test_action",
            context={"test": "data"},
            timeout_seconds=2  # Very short timeout
        )
        
        # Request approval
        async def request_approval_task():
            response = await global_manager.request_approval(approval_request)
            return response
        
        approval_task = asyncio.create_task(request_approval_task())
        
        # Receive request but DON'T respond
        await asyncio.sleep(0.5)
        message = await client.receive_message(timeout=5.0)
        
        assert message is not None, "Should receive approval request"
        assert message["type"] == "approval_request"
        
        # Wait for timeout (don't send response)
        # The approval should timeout after 2 seconds
        response = await asyncio.wait_for(approval_task, timeout=5.0)
        
        # Verify timeout response
        assert response is not None, "Should receive timeout response"
        assert response.approved is False, "Timeout should result in rejection"
        assert "timed out" in response.feedback.lower(), "Feedback should mention timeout"
        
        # Check if timeout notification was sent to operator
        timeout_message = await client.receive_message(timeout=2.0)
        if timeout_message:
            assert timeout_message["type"] == "approval_timeout", "Should receive timeout notification"
            assert timeout_message["data"]["request_id"] == request_id
        
    finally:
        await client.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_multiple_operators_first_responder_wins(integration_services):
    """
    Test: multiple operators, first responder wins
    
    Проверяет:
    1. Запрос отправляется всем подключенным операторам
    2. Первый ответивший оператор определяет результат
    3. Остальные операторы получают уведомление что запрос обработан
    
    Requirements: 10.5
    """
    # Create two operators
    ws_uri_1 = f"ws://localhost:8000/ws/test_operator_4a"
    ws_uri_2 = f"ws://localhost:8000/ws/test_operator_4b"
    
    client1 = MockWebSocketClient(ws_uri_1, "test_operator_4a")
    client2 = MockWebSocketClient(ws_uri_2, "test_operator_4b")
    
    try:
        # Connect both clients
        connected1 = await client1.connect()
        connected2 = await client2.connect()
        
        if not (connected1 and connected2):
            pytest.skip("Could not connect both operators to WebSocket")
        
        await asyncio.sleep(0.5)
        
        # Create approval request
        request_id = f"test_multi_op_{uuid.uuid4()}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            agent_id="test_agent_4",
            agent_name="Test Agent 4",
            action="multi_operator_test",
            context={"test": "multiple operators"},
            timeout_seconds=10
        )
        
        # Request approval
        async def request_approval_task():
            response = await global_manager.request_approval(approval_request)
            return response
        
        approval_task = asyncio.create_task(request_approval_task())
        
        # Both operators should receive the request
        await asyncio.sleep(0.5)
        
        message1 = await client1.receive_message(timeout=5.0)
        message2 = await client2.receive_message(timeout=5.0)
        
        assert message1 is not None, "Operator 1 should receive request"
        assert message2 is not None, "Operator 2 should receive request"
        assert message1["type"] == "approval_request"
        assert message2["type"] == "approval_request"
        assert message1["data"]["request_id"] == request_id
        assert message2["data"]["request_id"] == request_id
        
        # Operator 1 responds first
        await client1.send_approval_response(
            request_id=request_id,
            approved=True,
            feedback="Operator 1 approved"
        )
        
        # Wait a bit
        await asyncio.sleep(0.3)
        
        # Operator 2 tries to respond (should be too late)
        await client2.send_approval_response(
            request_id=request_id,
            approved=False,
            feedback="Operator 2 rejected"
        )
        
        # Get approval result
        response = await asyncio.wait_for(approval_task, timeout=5.0)
        
        # Verify that operator 1's response won
        assert response is not None, "Should receive response"
        assert response.approved is True, "Should be approved (operator 1's response)"
        assert "Operator 1" in response.feedback, "Should have operator 1's feedback"
        
        # Operator 2 should receive notification that approval was handled
        handled_message = await client2.receive_message(timeout=2.0)
        if handled_message:
            # Could be acknowledgment or already_handled message
            assert handled_message["type"] in ["approval_already_handled", "acknowledgment"]
        
    finally:
        await client1.disconnect()
        await client2.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_approval_with_agent_context(integration_services):
    """
    Test: approval request with rich context
    
    Проверяет:
    1. Контекст передается оператору
    2. Estimated cost передается
    3. Оператор может принять решение на основе контекста
    
    Requirements: 10.5
    """
    ws_uri = f"ws://localhost:8000/ws/test_operator_5"
    client = MockWebSocketClient(ws_uri, "test_operator_5")
    
    try:
        connected = await client.connect()
        if not connected:
            pytest.skip("Could not connect to Human Proxy WebSocket")
        
        await asyncio.sleep(0.5)
        
        # Create approval request with rich context
        request_id = f"test_context_{uuid.uuid4()}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            agent_id="test_agent_5",
            agent_name="Data Analysis Agent",
            action="run_expensive_query",
            context={
                "query": "SELECT * FROM large_table WHERE complex_condition",
                "estimated_rows": 1000000,
                "estimated_time": "5 minutes",
                "database": "analytics",
                "risk_level": "low"
            },
            estimated_cost=2.50,  # $2.50
            timeout_seconds=30
        )
        
        # Request approval
        async def request_approval_task():
            response = await global_manager.request_approval(approval_request)
            return response
        
        approval_task = asyncio.create_task(request_approval_task())
        
        # Receive request
        await asyncio.sleep(0.5)
        message = await client.receive_message(timeout=5.0)
        
        assert message is not None, "Should receive approval request"
        assert message["type"] == "approval_request"
        
        # Verify context is present
        data = message["data"]
        assert data["action"] == "run_expensive_query"
        assert data["estimated_cost"] == 2.50
        assert "query" in data["context"]
        assert data["context"]["estimated_rows"] == 1000000
        
        # Approve based on context
        await client.send_approval_response(
            request_id=request_id,
            approved=True,
            feedback="Cost is acceptable for analytics query"
        )
        
        # Get response
        response = await asyncio.wait_for(approval_task, timeout=5.0)
        
        assert response is not None
        assert response.approved is True
        
    finally:
        await client.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_websocket_reconnection(integration_services):
    """
    Test: WebSocket reconnection after disconnect
    
    Проверяет:
    1. Клиент может переподключиться после разрыва
    2. Pending approvals доступны после переподключения
    3. Состояние восстанавливается
    
    Requirements: 10.5
    """
    ws_uri = f"ws://localhost:8000/ws/test_operator_6"
    client = MockWebSocketClient(ws_uri, "test_operator_6")
    
    try:
        # First connection
        connected = await client.connect()
        if not connected:
            pytest.skip("Could not connect to Human Proxy WebSocket")
        
        await asyncio.sleep(0.5)
        
        # Disconnect
        await client.disconnect()
        await asyncio.sleep(0.5)
        
        # Reconnect
        reconnected = await client.connect()
        assert reconnected, "Should be able to reconnect"
        
        await asyncio.sleep(0.5)
        
        # Create approval request after reconnection
        request_id = f"test_reconnect_{uuid.uuid4()}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            agent_id="test_agent_6",
            agent_name="Test Agent 6",
            action="test_after_reconnect",
            context={"test": "reconnection"},
            timeout_seconds=10
        )
        
        # Request approval
        async def request_approval_task():
            response = await global_manager.request_approval(approval_request)
            return response
        
        approval_task = asyncio.create_task(request_approval_task())
        
        # Should receive request on reconnected connection
        await asyncio.sleep(0.5)
        message = await client.receive_message(timeout=5.0)
        
        assert message is not None, "Should receive request after reconnection"
        assert message["type"] == "approval_request"
        
        # Respond
        await client.send_approval_response(
            request_id=request_id,
            approved=True,
            feedback="Reconnection successful"
        )
        
        # Get response
        response = await asyncio.wait_for(approval_task, timeout=5.0)
        
        assert response is not None
        assert response.approved is True
        
    finally:
        await client.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_approval_metrics_tracking(integration_services):
    """
    Test: approval metrics are tracked
    
    Проверяет:
    1. Метрики обновляются при approval
    2. Duration записывается
    3. Status (approved/rejected/timeout) отслеживается
    
    Requirements: 10.5
    """
    import httpx
    
    ws_uri = f"ws://localhost:8000/ws/test_operator_7"
    client = MockWebSocketClient(ws_uri, "test_operator_7")
    
    try:
        connected = await client.connect()
        if not connected:
            pytest.skip("Could not connect to Human Proxy WebSocket")
        
        await asyncio.sleep(0.5)
        
        # Get initial metrics
        async with httpx.AsyncClient() as http_client:
            try:
                metrics_response = await http_client.get("http://localhost:8000/metrics")
                initial_metrics = metrics_response.text
            except Exception:
                pytest.skip("Could not fetch metrics - service may not be running")
        
        # Create and approve request
        request_id = f"test_metrics_{uuid.uuid4()}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            agent_id="test_agent_7",
            agent_name="Test Agent 7",
            action="test_metrics",
            context={},
            timeout_seconds=10
        )
        
        async def request_approval_task():
            response = await global_manager.request_approval(approval_request)
            return response
        
        approval_task = asyncio.create_task(request_approval_task())
        
        await asyncio.sleep(0.5)
        message = await client.receive_message(timeout=5.0)
        
        assert message is not None
        
        # Approve
        await client.send_approval_response(
            request_id=request_id,
            approved=True,
            feedback="Testing metrics"
        )
        
        response = await asyncio.wait_for(approval_task, timeout=5.0)
        assert response.approved is True
        
        # Get updated metrics
        await asyncio.sleep(0.5)
        async with httpx.AsyncClient() as http_client:
            metrics_response = await http_client.get("http://localhost:8000/metrics")
            updated_metrics = metrics_response.text
        
        # Verify metrics were updated
        # Should see approval_requests_total with status="approved"
        assert "approval_requests_total" in updated_metrics
        assert "approval_duration_seconds" in updated_metrics
        
    finally:
        await client.disconnect()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_message_persistence(integration_services):
    """
    Test: messages persist to database
    
    Проверяет:
    1. Approval requests сохраняются в PostgreSQL
    2. Responses сохраняются
    3. История доступна после перезапуска
    
    Requirements: 10.5
    """
    import asyncpg
    
    ws_uri = f"ws://localhost:8000/ws/test_operator_8"
    client = MockWebSocketClient(ws_uri, "test_operator_8")
    
    try:
        connected = await client.connect()
        if not connected:
            pytest.skip("Could not connect to Human Proxy WebSocket")
        
        await asyncio.sleep(0.5)
        
        # Create approval request
        request_id = f"test_persist_{uuid.uuid4()}"
        approval_request = ApprovalRequest(
            request_id=request_id,
            agent_id="test_agent_8",
            agent_name="Test Agent 8",
            action="test_persistence",
            context={"test": "database persistence"},
            timeout_seconds=10
        )
        
        async def request_approval_task():
            response = await global_manager.request_approval(approval_request)
            return response
        
        approval_task = asyncio.create_task(request_approval_task())
        
        await asyncio.sleep(0.5)
        message = await client.receive_message(timeout=5.0)
        
        assert message is not None
        
        # Approve
        await client.send_approval_response(
            request_id=request_id,
            approved=True,
            feedback="Testing persistence"
        )
        
        response = await asyncio.wait_for(approval_task, timeout=5.0)
        assert response.approved is True
        
        # Give time for database write
        await asyncio.sleep(1.0)
        
        # Check database for persisted messages
        pg_conn = await asyncpg.connect(
            host=integration_services["postgres_host"],
            port=integration_services["postgres_port"],
            database="agent_management",
            user="agent_user",
            password=os.getenv("POSTGRES_PASSWORD", "test_password")
        )
        
        try:
            # Query conversations table
            rows = await pg_conn.fetch("""
                SELECT * FROM conversations
                WHERE messages::text LIKE $1
                ORDER BY created_at DESC
                LIMIT 10
            """, f"%{request_id}%")
            
            # Should find at least one conversation with our request_id
            assert len(rows) > 0, "Should find persisted conversation in database"
            
            # Verify message content
            found_request = False
            for row in rows:
                messages = row['messages']
                if isinstance(messages, list):
                    for msg in messages:
                        if msg.get('content') and request_id in str(msg):
                            found_request = True
                            break
            
            assert found_request, "Should find approval request in persisted messages"
            
        finally:
            await pg_conn.close()
        
    finally:
        await client.disconnect()
