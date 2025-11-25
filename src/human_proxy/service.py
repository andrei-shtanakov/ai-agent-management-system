"""
Human Proxy Service
Provides interface for human-in-the-loop interactions with AI agents
"""

import asyncio
import os
import sys
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel
import json
import uuid
import asyncpg
import time

# Import structured logging configuration
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from common.logging_config import setup_logging, get_logger

# Import Prometheus metrics
from prometheus_client import (
    Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST, REGISTRY
)

# Setup structured logging for human proxy service
log_level = os.getenv("LOG_LEVEL", "INFO")
json_format = os.getenv("LOG_FORMAT", "json").lower() == "json"
setup_logging("human-proxy", log_level=log_level, json_format=json_format)

logger = get_logger(__name__)

# Prometheus metrics - register only once to avoid duplicate registration errors
def _get_or_create_metric(metric_type, name, *args, **kwargs):
    """Get existing metric or create new one to avoid duplicate registration."""
    try:
        # Try to get existing metric from registry
        return REGISTRY._names_to_collectors.get(name)
    except (AttributeError, KeyError):
        pass

    # Create new metric if it doesn't exist
    try:
        return metric_type(name, *args, **kwargs)
    except ValueError as e:
        # If metric already registered, get it from registry
        if "Duplicated timeseries" in str(e) or "already registered" in str(e):
            return REGISTRY._names_to_collectors.get(name)
        raise

websocket_connections = _get_or_create_metric(
    Gauge,
    'websocket_connections',
    'Number of active WebSocket connections'
)

approval_requests_total = _get_or_create_metric(
    Counter,
    'approval_requests_total',
    'Total number of approval requests',
    ['status']  # Labels: approved, rejected, timeout
)

approval_duration_seconds = _get_or_create_metric(
    Histogram,
    'approval_duration_seconds',
    'Approval request duration in seconds',
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0]
)

app = FastAPI(title="Human Proxy Service", version="1.0.0")

# CORS configuration - validate and parse allowed origins from environment
# IMPORTANT: In production, set CORS_ORIGINS to a comma-separated list of allowed domains
# Example: CORS_ORIGINS="https://app.example.com,https://admin.example.com"
cors_origins_env = os.getenv("CORS_ORIGINS", "http://localhost:3000")
allowed_origins = [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]

# Validate that we have at least one origin configured
if not allowed_origins:
    logger.warning("No CORS origins configured, defaulting to localhost:3000")
    allowed_origins = ["http://localhost:3000"]

logger.info(f"CORS configured with allowed origins: {allowed_origins}")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ApprovalRequest(BaseModel):
    """Request for human approval"""
    request_id: str
    agent_id: str
    agent_name: str
    action: str
    context: dict
    estimated_cost: Optional[float] = None
    timeout_seconds: int = 300


class ApprovalResponse(BaseModel):
    """Human approval response"""
    request_id: str
    approved: bool
    feedback: Optional[str] = None
    timestamp: datetime


class HumanMessage(BaseModel):
    """Message to/from human"""
    message_id: str
    direction: str  # "to_human" or "from_human"
    agent_id: Optional[str] = None
    content: str
    metadata: Optional[dict] = None
    timestamp: datetime


class ConnectionManager:
    """Manages WebSocket connections for human operators"""
    
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.pending_approvals: Dict[str, ApprovalRequest] = {}
        self.approval_events: Dict[str, asyncio.Event] = {}  # Event-driven approval handling
        self.approval_responses: Dict[str, ApprovalResponse] = {}  # Store responses
        self.message_history: List[HumanMessage] = []
        self.db_pool: Optional[asyncpg.Pool] = None
    
    async def initialize_db(self):
        """Initialize PostgreSQL connection pool"""
        try:
            db_host = os.getenv("POSTGRES_HOST", "postgres")
            db_port = int(os.getenv("POSTGRES_PORT", "5432"))
            db_name = os.getenv("POSTGRES_DB", "agent_management")
            db_user = os.getenv("POSTGRES_USER", "agent_user")
            db_password = os.getenv("POSTGRES_PASSWORD", "")
            
            self.db_pool = await asyncpg.create_pool(
                host=db_host,
                port=db_port,
                database=db_name,
                user=db_user,
                password=db_password,
                min_size=2,
                max_size=10
            )
            logger.info("PostgreSQL connection pool initialized")
            
            # Load message history from database
            await self.load_message_history()
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            # Continue without persistence if DB unavailable
    
    async def load_message_history(self):
        """Load recent message history from database on startup"""
        if not self.db_pool:
            return

        try:
            # Support both real pools and mocked pools for testing
            if hasattr(self.db_pool, 'acquire'):
                # Try context manager approach (real pool)
                try:
                    async with self.db_pool.acquire() as conn:
                        rows = await self._fetch_message_history(conn)
                except TypeError:
                    # If context manager doesn't work, try direct call (mock)
                    conn = await self.db_pool.acquire()
                    try:
                        rows = await self._fetch_message_history(conn)
                    finally:
                        if hasattr(conn, 'close'):
                            await conn.close()
            else:
                # db_pool itself might be the connection (mock scenario)
                rows = await self._fetch_message_history(self.db_pool)

            # Parse messages from JSONB
            for row in reversed(rows):  # Reverse to get chronological order
                messages = row['messages']
                if isinstance(messages, list):
                    for msg_data in messages:
                        try:
                            message = HumanMessage(
                                message_id=msg_data.get('message_id', str(uuid.uuid4())),
                                direction=msg_data.get('direction', 'to_human'),
                                agent_id=msg_data.get('agent_id'),
                                content=msg_data.get('content', ''),
                                metadata=msg_data.get('metadata'),
                                timestamp=datetime.fromisoformat(msg_data['timestamp'])
                                    if 'timestamp' in msg_data else datetime.utcnow()
                            )
                            self.message_history.append(message)
                        except Exception as e:
                            logger.warning(f"Failed to parse message: {e}")

            logger.info(f"Loaded {len(self.message_history)} messages from database")

        except Exception as e:
            logger.error(f"Failed to load message history: {e}")

    async def _fetch_message_history(self, conn):
        """Execute the fetch message history query"""
        return await conn.fetch("""
            SELECT id, messages, created_at, updated_at, metadata
            FROM conversations
            ORDER BY updated_at DESC
            LIMIT 100
        """)
    
    async def save_message_to_db(self, message: HumanMessage):
        """Save message to PostgreSQL"""
        if not self.db_pool:
            return

        try:
            # Support both real pools and mocked pools for testing
            # Real pools support context manager, mocks might not
            if hasattr(self.db_pool, 'acquire'):
                # Try context manager approach (real pool)
                try:
                    async with self.db_pool.acquire() as conn:
                        await self._execute_save_message(conn, message)
                except TypeError:
                    # If context manager doesn't work, try direct call (mock)
                    conn = await self.db_pool.acquire()
                    try:
                        await self._execute_save_message(conn, message)
                    finally:
                        if hasattr(conn, 'close'):
                            await conn.close()
            else:
                # db_pool itself might be the connection (mock scenario)
                await self._execute_save_message(self.db_pool, message)

        except Exception as e:
            logger.error(f"Failed to save message to database: {e}")

    async def _execute_save_message(self, conn, message: HumanMessage):
        """Execute the save message query"""
        await conn.execute("""
            INSERT INTO conversations (messages, metadata)
            VALUES ($1::jsonb, $2::jsonb)
        """,
        json.dumps([{
            'message_id': message.message_id,
            'direction': message.direction,
            'agent_id': message.agent_id,
            'content': message.content,
            'metadata': message.metadata,
            'timestamp': message.timestamp.isoformat()
        }]),
        json.dumps({'source': 'human_proxy'}))
    
    async def close_db(self):
        """Close database connection pool"""
        if self.db_pool:
            await self.db_pool.close()
            logger.info("PostgreSQL connection pool closed")
    
    async def connect(self, websocket: WebSocket, client_id: str):
        """Accept new WebSocket connection"""
        await websocket.accept()
        self.active_connections[client_id] = websocket
        
        # Update metrics
        websocket_connections.set(len(self.active_connections))
        
        logger.info(f"Human operator connected: {client_id}")
        
        # Send pending approvals to newly connected operator
        for approval in self.pending_approvals.values():
            await self.send_to_client(client_id, {
                "type": "approval_request",
                "data": approval.dict()
            })
    
    def disconnect(self, client_id: str):
        """Remove disconnected client"""
        if client_id in self.active_connections:
            del self.active_connections[client_id]
            
            # Update metrics
            websocket_connections.set(len(self.active_connections))
            
            logger.info(f"Human operator disconnected: {client_id}")
    
    async def send_to_client(self, client_id: str, message: dict):
        """Send message to specific client"""
        if client_id in self.active_connections:
            try:
                await self.active_connections[client_id].send_json(message)
            except Exception as e:
                logger.error(f"Error sending to client {client_id}: {e}")
                self.disconnect(client_id)
    
    async def broadcast(self, message: dict):
        """Broadcast message to all connected clients"""
        disconnected = []
        for client_id, websocket in self.active_connections.items():
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.error(f"Error broadcasting to {client_id}: {e}")
                disconnected.append(client_id)
        
        # Clean up disconnected clients
        for client_id in disconnected:
            self.disconnect(client_id)
    
    async def request_approval(
        self,
        request: ApprovalRequest
    ) -> ApprovalResponse:
        """
        Request approval from human operator (event-driven approach)
        
        Args:
            request: Approval request details
            
        Returns:
            ApprovalResponse with decision
        """
        # Store pending approval
        self.pending_approvals[request.request_id] = request
        
        # Create event for this approval request
        event = asyncio.Event()
        self.approval_events[request.request_id] = event
        
        # Start timing for metrics
        start_time = time.time()
        
        # Broadcast to all connected operators
        await self.broadcast({
            "type": "approval_request",
            "data": request.dict()
        })
        
        logger.info(f"Approval request {request.request_id} broadcast to {len(self.active_connections)} operators")
        
        try:
            # Wait for response with timeout using asyncio.wait_for
            await asyncio.wait_for(event.wait(), timeout=request.timeout_seconds)
            
            # Calculate duration
            duration = time.time() - start_time
            
            # Event was set - get the response
            if request.request_id in self.approval_responses:
                response = self.approval_responses[request.request_id]
                
                # Update metrics
                status = 'approved' if response.approved else 'rejected'
                approval_requests_total.labels(status=status).inc()
                approval_duration_seconds.observe(duration)
                
                logger.info(f"Approval request {request.request_id} responded: {response.approved} in {duration:.2f}s")
                return response
            else:
                # Shouldn't happen, but handle gracefully
                logger.warning(f"Event set but no response found for {request.request_id}")
                
                # Update metrics
                approval_requests_total.labels(status='rejected').inc()
                approval_duration_seconds.observe(duration)
                
                return ApprovalResponse(
                    request_id=request.request_id,
                    approved=False,
                    feedback="Response not found",
                    timestamp=datetime.utcnow()
                )
                
        except asyncio.TimeoutError:
            # Calculate duration
            duration = time.time() - start_time
            
            # Timeout - auto-reject and notify all operators
            logger.warning(f"Approval request {request.request_id} timed out after {request.timeout_seconds}s")
            
            # Update metrics
            approval_requests_total.labels(status='timeout').inc()
            approval_duration_seconds.observe(duration)
            
            # Notify all operators about timeout
            await self.broadcast({
                "type": "approval_timeout",
                "data": {
                    "request_id": request.request_id,
                    "message": "Approval request timed out"
                }
            })
            
            return ApprovalResponse(
                request_id=request.request_id,
                approved=False,
                feedback="Request timed out",
                timestamp=datetime.utcnow()
            )
        
        finally:
            # Cleanup
            if request.request_id in self.pending_approvals:
                del self.pending_approvals[request.request_id]
            if request.request_id in self.approval_events:
                del self.approval_events[request.request_id]
            if request.request_id in self.approval_responses:
                del self.approval_responses[request.request_id]
    
    async def send_message_to_human(
        self,
        agent_id: str,
        agent_name: str,
        content: str,
        metadata: Optional[dict] = None
    ) -> str:
        """Send message from agent to human"""
        message = HumanMessage(
            message_id=str(uuid.uuid4()),
            direction="to_human",
            agent_id=agent_id,
            content=content,
            metadata=metadata,
            timestamp=datetime.utcnow()
        )
        
        self.message_history.append(message)
        
        # Save to database
        await self.save_message_to_db(message)
        
        # Broadcast to connected humans
        await self.broadcast({
            "type": "agent_message",
            "data": {
                "message_id": message.message_id,
                "agent_id": agent_id,
                "agent_name": agent_name,
                "content": content,
                "metadata": metadata,
                "timestamp": message.timestamp.isoformat()
            }
        })
        
        return message.message_id
    
    async def process_human_response(
        self,
        message_id: str,
        content: str,
        metadata: Optional[dict] = None,
        client_id: Optional[str] = None
    ):
        """Process response from human (supports multiple operators)"""
        message = HumanMessage(
            message_id=message_id,
            direction="from_human",
            content=content,
            metadata=metadata,
            timestamp=datetime.utcnow()
        )
        
        self.message_history.append(message)
        
        # Save to database
        await self.save_message_to_db(message)
        
        # If this is an approval response, handle it
        if metadata and "request_id" in metadata:
            request_id = metadata["request_id"]

            # Check if this approval is still pending (first responder wins)
            if request_id in self.pending_approvals:
                # IMMEDIATELY remove from pending to prevent other operators from responding
                del self.pending_approvals[request_id]

                # Create approval response
                response = ApprovalResponse(
                    request_id=request_id,
                    approved=metadata.get("approved", False),
                    feedback=metadata.get("feedback"),
                    timestamp=message.timestamp
                )

                # Store response
                self.approval_responses[request_id] = response

                # Set event to notify waiting request_approval
                if request_id in self.approval_events:
                    self.approval_events[request_id].set()

                logger.info(f"Approval {request_id} processed by operator {client_id}: {response.approved}")

                # Notify all OTHER operators that this approval was handled
                for other_client_id in self.active_connections.keys():
                    if other_client_id != client_id:
                        await self.send_to_client(other_client_id, {
                            "type": "approval_handled",
                            "data": {
                                "request_id": request_id,
                                "handled_by": client_id,
                                "approved": response.approved,
                                "message": "Another operator has responded to this approval request"
                            }
                        })
            else:
                # Approval already handled by another operator
                if client_id:
                    await self.send_to_client(client_id, {
                        "type": "approval_already_handled",
                        "data": {
                            "request_id": request_id,
                            "message": "This approval was already handled by another operator"
                        }
                    })


# Global connection manager
manager = ConnectionManager()


@app.on_event("startup")
async def startup_event():
    """Initialize database connection on startup"""
    await manager.initialize_db()
    logger.info("Human Proxy service started")


@app.on_event("shutdown")
async def shutdown_event():
    """Close database connection on shutdown"""
    await manager.close_db()
    logger.info("Human Proxy service stopped")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "active_connections": len(manager.active_connections),
        "pending_approvals": len(manager.pending_approvals)
    }


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    """WebSocket endpoint for human operators"""
    await manager.connect(websocket, client_id)
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_json()
            
            message_type = data.get("type")
            
            if message_type == "approval_response":
                # Process approval
                request_id = data.get("request_id")
                approved = data.get("approved", False)
                feedback = data.get("feedback")
                
                await manager.process_human_response(
                    message_id=str(uuid.uuid4()),
                    content=f"Approval: {approved}",
                    metadata={
                        "request_id": request_id,
                        "approved": approved,
                        "feedback": feedback
                    },
                    client_id=client_id
                )
                
                # Acknowledge
                await manager.send_to_client(client_id, {
                    "type": "acknowledgment",
                    "request_id": request_id,
                    "status": "processed"
                })
            
            elif message_type == "message":
                # General message from human
                await manager.process_human_response(
                    message_id=str(uuid.uuid4()),
                    content=data.get("content", ""),
                    metadata=data.get("metadata"),
                    client_id=client_id
                )
            
            elif message_type == "ping":
                # Keepalive
                await manager.send_to_client(client_id, {
                    "type": "pong"
                })
            
    except WebSocketDisconnect:
        manager.disconnect(client_id)
    except Exception as e:
        logger.error(f"WebSocket error for client {client_id}: {e}")
        manager.disconnect(client_id)


@app.post("/api/approval/request")
async def request_approval(request: ApprovalRequest) -> ApprovalResponse:
    """
    Request approval from human operator
    
    This endpoint is called by agents when they need human approval
    """
    try:
        response = await manager.request_approval(request)
        return response
    except Exception as e:
        logger.error(f"Error requesting approval: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/message/send")
async def send_message(
    agent_id: str,
    agent_name: str,
    content: str,
    metadata: Optional[dict] = None
):
    """Send message from agent to human"""
    try:
        message_id = await manager.send_message_to_human(
            agent_id=agent_id,
            agent_name=agent_name,
            content=content,
            metadata=metadata
        )
        return {"message_id": message_id, "status": "sent"}
    except Exception as e:
        logger.error(f"Error sending message: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/messages")
async def get_messages(limit: int = 50):
    """Get message history"""
    messages = manager.message_history[-limit:]
    return {
        "messages": [msg.dict() for msg in messages],
        "total": len(messages)
    }


@app.get("/api/approvals/pending")
async def get_pending_approvals():
    """Get all pending approval requests"""
    return {
        "pending": [req.dict() for req in manager.pending_approvals.values()],
        "count": len(manager.pending_approvals)
    }


@app.get("/api/connections")
async def get_connections():
    """Get active connections"""
    return {
        "active_connections": list(manager.active_connections.keys()),
        "count": len(manager.active_connections)
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
