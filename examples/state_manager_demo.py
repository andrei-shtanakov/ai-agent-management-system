"""
State Manager Demo

This script demonstrates how to use the State Manager for managing agent state
with Redis caching and PostgreSQL persistence.

Prerequisites:
- Redis running on localhost:6379
- PostgreSQL running on localhost:5432 with 'agents' database
- Run init-db.sql to create the agent_states table

Usage:
    python examples/state_manager_demo.py
"""

import asyncio
import logging
from datetime import datetime
from src.common.state_manager import StateManager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def demo_basic_operations():
    """Demonstrate basic State Manager operations."""
    logger.info("=== Basic State Manager Operations ===\n")
    
    # Initialize State Manager
    manager = StateManager(
        redis_host="localhost",
        redis_port=6379,
        postgres_host="localhost",
        postgres_port=5432,
        postgres_db="agents",
        postgres_user="postgres",
        postgres_password="postgres",
    )
    
    try:
        # Connect to both Redis and PostgreSQL
        logger.info("Connecting to Redis and PostgreSQL...")
        await manager.connect()
        logger.info("✓ Connected successfully\n")
        
        # Save agent state
        agent_id = "demo-agent-001"
        agent_data = {
            "name": "Research Agent",
            "status": "active",
            "model": "claude-sonnet-4",
            "created_at": datetime.utcnow().isoformat(),
            "config": {
                "temperature": 0.7,
                "max_tokens": 4000,
            },
            "metrics": {
                "tasks_completed": 42,
                "total_cost": 1.23,
            }
        }
        
        logger.info(f"Saving agent state for {agent_id}...")
        await manager.save_agent(agent_id, agent_data, ttl_seconds=3600)
        logger.info("✓ Agent state saved to both Redis and PostgreSQL\n")
        
        # Get agent state (should come from Redis cache)
        logger.info(f"Retrieving agent state for {agent_id}...")
        retrieved_data = await manager.get_agent(agent_id)
        logger.info(f"✓ Retrieved from cache: {retrieved_data['name']}")
        logger.info(f"  Status: {retrieved_data['status']}")
        logger.info(f"  Tasks completed: {retrieved_data['metrics']['tasks_completed']}\n")
        
        # Update agent state
        agent_data["status"] = "busy"
        agent_data["metrics"]["tasks_completed"] = 43
        
        logger.info("Updating agent state...")
        await manager.save_agent(agent_id, agent_data)
        logger.info("✓ Agent state updated\n")
        
        # Get updated state
        updated_data = await manager.get_agent(agent_id)
        logger.info(f"✓ Updated status: {updated_data['status']}")
        logger.info(f"  Tasks completed: {updated_data['metrics']['tasks_completed']}\n")
        
        # Delete agent state
        logger.info(f"Deleting agent state for {agent_id}...")
        deleted = await manager.delete_agent(agent_id)
        logger.info(f"✓ Agent deleted: {deleted}\n")
        
        # Verify deletion
        deleted_data = await manager.get_agent(agent_id)
        logger.info(f"✓ Verification - Agent exists: {deleted_data is not None}\n")
        
    except Exception as e:
        logger.error(f"Error during demo: {e}")
        raise
    finally:
        await manager.close()
        logger.info("✓ Connections closed")


async def demo_caching():
    """Demonstrate caching operations."""
    logger.info("\n=== Caching Operations ===\n")
    
    async with StateManager() as manager:
        # Cache a search result
        cache_key = "search:ai_agents"
        search_results = {
            "query": "AI agents",
            "results": [
                {"title": "Agent 1", "score": 0.95},
                {"title": "Agent 2", "score": 0.87},
                {"title": "Agent 3", "score": 0.76},
            ],
            "timestamp": datetime.utcnow().isoformat(),
        }
        
        logger.info(f"Caching search results with key: {cache_key}")
        await manager.cache_result(cache_key, search_results, ttl_seconds=300)
        logger.info("✓ Results cached with 5-minute TTL\n")
        
        # Retrieve from cache
        logger.info("Retrieving from cache...")
        cached_results = await manager.get_cached(cache_key)
        if cached_results:
            logger.info(f"✓ Cache hit! Found {len(cached_results['results'])} results")
            logger.info(f"  Query: {cached_results['query']}\n")
        else:
            logger.info("✗ Cache miss\n")
        
        # Invalidate cache
        logger.info("Invalidating cache...")
        invalidated = await manager.invalidate_cache(cache_key)
        logger.info(f"✓ Cache invalidated: {invalidated}\n")
        
        # Try to retrieve again
        logger.info("Trying to retrieve after invalidation...")
        cached_results = await manager.get_cached(cache_key)
        logger.info(f"✓ Cache miss (as expected): {cached_results is None}\n")


async def demo_redis_fallback():
    """Demonstrate fallback to PostgreSQL when Redis is unavailable."""
    logger.info("\n=== Redis Fallback Demo ===\n")
    
    # Connect to PostgreSQL only (simulate Redis unavailable)
    manager = StateManager(
        redis_host="invalid-host",  # This will fail
        postgres_host="localhost",
        postgres_port=5432,
        postgres_db="agents",
        postgres_user="postgres",
        postgres_password="postgres",
    )
    
    try:
        logger.info("Attempting to connect (Redis will fail)...")
        await manager.connect()
        logger.info("✓ Connected to PostgreSQL (Redis unavailable)\n")
        
        # Operations should still work with PostgreSQL only
        agent_id = "fallback-agent-001"
        agent_data = {
            "name": "Fallback Agent",
            "status": "active",
            "note": "This agent was saved without Redis",
        }
        
        logger.info("Saving agent state (PostgreSQL only)...")
        await manager.save_agent(agent_id, agent_data)
        logger.info("✓ Agent saved to PostgreSQL\n")
        
        logger.info("Retrieving agent state (PostgreSQL only)...")
        retrieved = await manager.get_agent(agent_id)
        logger.info(f"✓ Retrieved: {retrieved['name']}")
        logger.info(f"  Note: {retrieved['note']}\n")
        
        # Clean up
        await manager.delete_agent(agent_id)
        logger.info("✓ Cleanup complete\n")
        
    except Exception as e:
        logger.error(f"Error during fallback demo: {e}")
    finally:
        await manager.close()


async def main():
    """Run all demos."""
    try:
        await demo_basic_operations()
        await demo_caching()
        await demo_redis_fallback()
        
        logger.info("\n=== All demos completed successfully! ===")
        
    except Exception as e:
        logger.error(f"Demo failed: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
