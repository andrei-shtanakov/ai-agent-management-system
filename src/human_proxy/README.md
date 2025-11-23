# Human Proxy Service

The Human Proxy Service provides a human-in-the-loop interface for AI agents, allowing human operators to approve critical actions, provide feedback, and monitor agent activities in real-time.

## Features

### 1. PostgreSQL Persistence (Requirement 7.2)
- All messages are persisted to PostgreSQL `conversations` table
- Message history is loaded on service startup
- Survives service restarts

### 2. Event-Driven Approval Requests (Requirements 7.1, 7.4)
- Uses `asyncio.Event` instead of polling
- Efficient waiting with `asyncio.wait_for` for timeout handling
- Automatic timeout notifications to all operators
- No busy-waiting or resource waste

### 3. Multiple Operator Support (Requirement 7.5)
- Approval requests broadcast to all connected operators
- First responder wins (race condition handled)
- Other operators notified when approval is handled
- Prevents duplicate responses

### 4. WebSocket Auto-Reconnection (Requirement 7.3)
- Client-side reconnection with exponential backoff
- Configurable max retry attempts
- State restoration after reconnect
- Keepalive ping/pong mechanism

## Architecture

```
┌─────────────────┐
│  Human Operator │
│   (Browser)     │
└────────┬────────┘
         │ WebSocket
         │ (auto-reconnect)
         ↓
┌─────────────────────────────────┐
│   Human Proxy Service           │
│                                 │
│  ┌──────────────────────────┐  │
│  │  ConnectionManager       │  │
│  │  - WebSocket connections │  │
│  │  - Event-driven approvals│  │
│  │  - Multiple operators    │  │
│  └──────────────────────────┘  │
│              ↓                  │
│  ┌──────────────────────────┐  │
│  │  PostgreSQL Persistence  │  │
│  │  - Message history       │  │
│  │  - Conversations table   │  │
│  └──────────────────────────┘  │
└─────────────────────────────────┘
```

## API Endpoints

### WebSocket
- `ws://localhost:8000/ws/{client_id}` - WebSocket connection for operators

### REST API
- `GET /health` - Health check
- `POST /api/approval/request` - Request approval from operator
- `POST /api/message/send` - Send message from agent to human
- `GET /api/messages?limit=50` - Get message history
- `GET /api/approvals/pending` - Get pending approvals
- `GET /api/connections` - Get active connections

## WebSocket Message Types

### From Client to Server
```json
{
  "type": "approval_response",
  "request_id": "uuid",
  "approved": true,
  "feedback": "optional feedback"
}

{
  "type": "message",
  "content": "message text",
  "metadata": {}
}

{
  "type": "ping"
}
```

### From Server to Client
```json
{
  "type": "approval_request",
  "data": {
    "request_id": "uuid",
    "agent_id": "agent-123",
    "agent_name": "AgentName",
    "action": "action_description",
    "context": {},
    "estimated_cost": 2.50,
    "timeout_seconds": 300
  }
}

{
  "type": "agent_message",
  "data": {
    "message_id": "uuid",
    "agent_id": "agent-123",
    "agent_name": "AgentName",
    "content": "message text",
    "timestamp": "2025-01-01T00:00:00"
  }
}

{
  "type": "approval_handled",
  "data": {
    "request_id": "uuid",
    "handled_by": "operator-1",
    "approved": true,
    "message": "Another operator has responded"
  }
}

{
  "type": "approval_timeout",
  "data": {
    "request_id": "uuid",
    "message": "Approval request timed out"
  }
}

{
  "type": "pong"
}
```

## Usage

### Starting the Service

```bash
cd src/human_proxy
python service.py
```

### Environment Variables

```bash
# Database
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_DB=agent_management
POSTGRES_USER=agent_user
POSTGRES_PASSWORD=your_password

# CORS
CORS_ORIGINS=http://localhost:3000,http://localhost:8080

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json
```

### Using the Web Client

1. Open `examples/human_proxy_client.html` in a browser
2. Enter a client ID (e.g., "operator-1")
3. Click "Connect"
4. Respond to approval requests as they arrive

### Multiple Operators

1. Open `examples/human_proxy_client.html` in multiple browser windows
2. Use different client IDs (operator-1, operator-2, etc.)
3. All operators receive approval requests
4. First to respond wins
5. Others are notified that the request was handled

### Running the Demo

```bash
# Start the service first
cd src/human_proxy
python service.py

# In another terminal, run the demo
python examples/human_proxy_demo.py
```

## WebSocket Reconnection

The client implements automatic reconnection with:
- **Exponential backoff**: 1s, 2s, 4s, 8s, 16s, 30s (max)
- **Max attempts**: 10 retries
- **Keepalive**: Ping every 30 seconds
- **State restoration**: Pending approvals resent on reconnect

Example reconnection flow:
```
1. Connection lost
2. Wait 1 second → Attempt 1
3. Failed → Wait 2 seconds → Attempt 2
4. Failed → Wait 4 seconds → Attempt 3
5. Success → Reset backoff
```

## Database Schema

The service uses the `conversations` table:

```sql
CREATE TABLE conversations (
    id UUID PRIMARY KEY,
    task_id UUID REFERENCES tasks(id),
    agent_id UUID REFERENCES agents(id),
    messages JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMP WITH TIME ZONE,
    updated_at TIMESTAMP WITH TIME ZONE,
    metadata JSONB
);
```

Each message in the `messages` JSONB array:
```json
{
  "message_id": "uuid",
  "direction": "to_human" | "from_human",
  "agent_id": "agent-123",
  "content": "message text",
  "metadata": {},
  "timestamp": "2025-01-01T00:00:00"
}
```

## Testing

### Manual Testing
1. Start service: `python src/human_proxy/service.py`
2. Open client: `examples/human_proxy_client.html`
3. Run demo: `python examples/human_proxy_demo.py`

### Testing Reconnection
1. Connect client
2. Stop service (Ctrl+C)
3. Observe reconnection attempts
4. Restart service
5. Client should reconnect automatically

### Testing Multiple Operators
1. Open 3 browser windows with the client
2. Use IDs: operator-1, operator-2, operator-3
3. Send approval request via demo
4. Have operator-2 respond first
5. Verify operator-1 and operator-3 get "handled" notification

## Implementation Details

### Event-Driven Approvals

**Before (Polling)**:
```python
while True:
    if request_id not in pending:
        return response
    if timeout:
        return timeout_response
    await asyncio.sleep(0.5)  # Busy waiting!
```

**After (Event-Driven)**:
```python
event = asyncio.Event()
try:
    await asyncio.wait_for(event.wait(), timeout=timeout_seconds)
    return response
except asyncio.TimeoutError:
    return timeout_response
```

### Multiple Operator Handling

```python
async def process_human_response(self, ..., client_id):
    if request_id in self.pending_approvals:
        # First responder wins
        self.approval_responses[request_id] = response
        self.approval_events[request_id].set()
        
        # Notify other operators
        for other_id in self.active_connections:
            if other_id != client_id:
                await self.send_to_client(other_id, {
                    "type": "approval_handled",
                    "handled_by": client_id
                })
```

## Troubleshooting

### Database Connection Issues
- Check PostgreSQL is running: `docker ps | grep postgres`
- Verify credentials in `.env`
- Check logs: Service continues without persistence if DB unavailable

### WebSocket Connection Issues
- Check CORS settings in `.env`
- Verify service is running on port 8000
- Check browser console for errors

### Reconnection Not Working
- Verify `intentionalDisconnect` flag is false
- Check max retry attempts not exceeded
- Look for JavaScript errors in browser console

## Performance Considerations

- **Connection pooling**: 2-10 PostgreSQL connections
- **Message batching**: Consider batching DB writes for high volume
- **Memory**: Message history kept in memory (consider LRU cache for production)
- **Broadcast**: O(n) where n = number of connected operators

## Security Considerations

- **CORS**: Configure allowed origins in production
- **Authentication**: Add authentication for WebSocket connections
- **Rate limiting**: Consider rate limiting approval requests
- **Input validation**: All inputs validated with Pydantic models

## Future Enhancements

- [ ] Session-based conversation grouping
- [ ] Operator authentication and authorization
- [ ] Approval request prioritization
- [ ] Rich media support (images, files)
- [ ] Operator presence indicators
- [ ] Typing indicators
- [ ] Message search and filtering
- [ ] Export conversation history
