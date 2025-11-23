"""
Human Proxy Service Demo

Demonstrates:
1. PostgreSQL persistence for messages
2. Event-driven approval requests with timeout
3. Multiple operator support
4. WebSocket reconnection (see human_proxy_client.html)
"""

import asyncio
import httpx
import uuid
from datetime import datetime


async def demo_approval_request():
    """Demo: Request approval from human operator"""
    print("\n=== Demo: Approval Request ===")
    
    async with httpx.AsyncClient() as client:
        # Create approval request
        request_data = {
            "request_id": str(uuid.uuid4()),
            "agent_id": "agent-123",
            "agent_name": "TestAgent",
            "action": "execute_expensive_operation",
            "context": {
                "operation": "data_analysis",
                "estimated_time": "5 minutes"
            },
            "estimated_cost": 2.50,
            "timeout_seconds": 30
        }
        
        print(f"Sending approval request: {request_data['request_id']}")
        print("Open examples/human_proxy_client.html in browser to respond")
        print("Waiting for approval (30 second timeout)...")
        
        try:
            response = await client.post(
                "http://localhost:8000/api/approval/request",
                json=request_data,
                timeout=35.0
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"\n✓ Approval response received:")
                print(f"  - Approved: {result['approved']}")
                print(f"  - Feedback: {result.get('feedback', 'None')}")
                print(f"  - Timestamp: {result['timestamp']}")
            else:
                print(f"✗ Error: {response.status_code} - {response.text}")
                
        except httpx.TimeoutException:
            print("✗ Request timed out")
        except Exception as e:
            print(f"✗ Error: {e}")


async def demo_send_message():
    """Demo: Send message from agent to human"""
    print("\n=== Demo: Send Message ===")
    
    async with httpx.AsyncClient() as client:
        message_data = {
            "agent_id": "agent-456",
            "agent_name": "AnalysisAgent",
            "content": "Analysis complete. Found 42 anomalies in the dataset.",
            "metadata": {
                "task_id": "task-789",
                "severity": "medium"
            }
        }
        
        print(f"Sending message from {message_data['agent_name']}...")
        
        try:
            response = await client.post(
                "http://localhost:8000/api/message/send",
                params=message_data,
                timeout=10.0
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"✓ Message sent: {result['message_id']}")
            else:
                print(f"✗ Error: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"✗ Error: {e}")


async def demo_get_messages():
    """Demo: Retrieve message history"""
    print("\n=== Demo: Get Message History ===")
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                "http://localhost:8000/api/messages",
                params={"limit": 10},
                timeout=10.0
            )
            
            if response.status_code == 200:
                result = response.json()
                messages = result['messages']
                print(f"✓ Retrieved {len(messages)} messages:")
                
                for msg in messages[-5:]:  # Show last 5
                    print(f"\n  [{msg['timestamp']}]")
                    print(f"  Direction: {msg['direction']}")
                    print(f"  Content: {msg['content'][:100]}...")
            else:
                print(f"✗ Error: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"✗ Error: {e}")


async def demo_health_check():
    """Demo: Check service health"""
    print("\n=== Demo: Health Check ===")
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                "http://localhost:8000/health",
                timeout=5.0
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"✓ Service is healthy:")
                print(f"  - Status: {result['status']}")
                print(f"  - Active connections: {result['active_connections']}")
                print(f"  - Pending approvals: {result['pending_approvals']}")
            else:
                print(f"✗ Error: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"✗ Error: {e}")
            print("Make sure Human Proxy service is running:")
            print("  cd src/human_proxy && python service.py")


async def demo_multiple_operators():
    """Demo: Multiple operators handling approval"""
    print("\n=== Demo: Multiple Operators ===")
    print("This demo requires multiple browser windows with human_proxy_client.html")
    print("1. Open examples/human_proxy_client.html in 2+ browser windows")
    print("2. Use different client IDs (operator-1, operator-2, etc.)")
    print("3. Send an approval request")
    print("4. First operator to respond wins, others get notified")
    
    async with httpx.AsyncClient() as client:
        request_data = {
            "request_id": str(uuid.uuid4()),
            "agent_id": "agent-multi",
            "agent_name": "MultiOperatorTest",
            "action": "critical_operation",
            "context": {
                "description": "This requires immediate attention from any available operator"
            },
            "estimated_cost": 5.00,
            "timeout_seconds": 60
        }
        
        print(f"\nSending approval request: {request_data['request_id']}")
        print("Waiting for first operator to respond...")
        
        try:
            response = await client.post(
                "http://localhost:8000/api/approval/request",
                json=request_data,
                timeout=65.0
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"\n✓ First operator responded:")
                print(f"  - Approved: {result['approved']}")
                print(f"  - Other operators were notified")
            else:
                print(f"✗ Error: {response.status_code}")
                
        except Exception as e:
            print(f"✗ Error: {e}")


async def main():
    """Run all demos"""
    print("=" * 60)
    print("Human Proxy Service Demo")
    print("=" * 60)
    print("\nPrerequisites:")
    print("1. Start Human Proxy service: cd src/human_proxy && python service.py")
    print("2. Open examples/human_proxy_client.html in browser")
    print("3. Ensure PostgreSQL is running (for persistence)")
    
    input("\nPress Enter to continue...")
    
    # Health check first
    await demo_health_check()
    
    # Send a message
    await demo_send_message()
    
    # Get message history
    await demo_get_messages()
    
    # Request approval (requires browser client)
    print("\n" + "=" * 60)
    choice = input("\nTest approval request? (requires browser client) [y/N]: ")
    if choice.lower() == 'y':
        await demo_approval_request()
    
    # Multiple operators demo
    print("\n" + "=" * 60)
    choice = input("\nTest multiple operators? (requires 2+ browser clients) [y/N]: ")
    if choice.lower() == 'y':
        await demo_multiple_operators()
    
    print("\n" + "=" * 60)
    print("Demo complete!")
    print("\nKey features demonstrated:")
    print("✓ PostgreSQL persistence - messages saved to database")
    print("✓ Event-driven approvals - no polling, uses asyncio.Event")
    print("✓ Timeout handling - automatic rejection after timeout")
    print("✓ Multiple operators - first responder wins, others notified")
    print("✓ WebSocket reconnection - see human_proxy_client.html")


if __name__ == "__main__":
    asyncio.run(main())
