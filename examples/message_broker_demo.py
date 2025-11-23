"""
Demonstration of Message Broker usage.

This example shows how to:
1. Connect to RabbitMQ
2. Create queues
3. Send tasks and wait for results
"""

import asyncio
import os
from src.common.message_broker import MessageBroker


async def main():
    """Demonstrate Message Broker functionality."""
    
    # Initialize Message Broker with connection parameters
    broker = MessageBroker(
        host=os.getenv("RABBITMQ_HOST", "localhost"),
        port=int(os.getenv("RABBITMQ_PORT", "5672")),
        user=os.getenv("RABBITMQ_USER", "guest"),
        password=os.getenv("RABBITMQ_PASSWORD", "guest"),
    )
    
    try:
        # Connect to RabbitMQ
        print("Connecting to RabbitMQ...")
        await broker.connect()
        print("✓ Connected successfully")
        
        # Create necessary queues
        print("\nCreating queues...")
        await broker.create_queues([
            "agent_tasks",
            "agent_results",
            "human_proxy_requests",
            "human_proxy_responses",
        ])
        print("✓ Queues created")
        
        # Example: Send a task (would normally wait for an agent to process it)
        print("\nMessage Broker is ready to send tasks!")
        print("Example usage:")
        print("""
        result = await broker.send_task(
            agent_id="research-agent",
            task_id="task-123",
            input_data={"query": "What is AI?"},
            timeout_seconds=300,
        )
        """)
        
    except Exception as e:
        print(f"✗ Error: {e}")
    finally:
        # Clean up
        print("\nClosing connection...")
        await broker.close()
        print("✓ Connection closed")


if __name__ == "__main__":
    asyncio.run(main())
