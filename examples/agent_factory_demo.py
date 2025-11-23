"""
Demonstration of Agent Factory usage.

This script shows how to:
1. Load agent templates from YAML
2. Create agent instances using the factory
3. Cache agents for reuse
4. List available templates
"""

import asyncio
import logging
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent_factory import AgentFactory, TemplateLoader


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def main():
    """Main demonstration function."""
    
    # Initialize Template Loader
    logger.info("Initializing Template Loader...")
    template_loader = TemplateLoader()
    
    # Load templates from YAML file
    templates_file = "agents/templates.yaml"
    logger.info(f"Loading templates from {templates_file}...")
    result = template_loader.load_templates(templates_file)
    
    logger.info(f"Loaded {len(result.templates)} templates")
    if result.errors:
        logger.error(f"Errors: {result.errors}")
    if result.warnings:
        logger.warning(f"Warnings: {result.warnings}")
    
    # Initialize Agent Factory
    logger.info("Initializing Agent Factory...")
    agent_factory = AgentFactory(template_loader=template_loader)
    
    # List all available templates
    logger.info("\n=== Available Templates ===")
    all_templates = agent_factory.list_templates()
    for template in all_templates:
        logger.info(f"  - {template.name}: {template.description}")
    
    # List system templates only
    logger.info("\n=== System Templates ===")
    system_templates = agent_factory.list_templates(system_only=True)
    for template in system_templates:
        logger.info(f"  - {template.name} (system={template.system})")
    
    # Create an agent from a template
    logger.info("\n=== Creating Agents ===")
    
    # Create research agent
    research_agent = await agent_factory.create_agent_from_name("research_agent")
    logger.info(f"Created: {research_agent}")
    logger.info(f"  Model: {research_agent.model}")
    logger.info(f"  Provider: {research_agent.provider}")
    logger.info(f"  Tools: {research_agent.tools}")
    
    # Create code agent with caching
    code_agent = await agent_factory.create_agent_from_name(
        "code_agent", 
        cache_key="my_code_agent"
    )
    logger.info(f"Created and cached: {code_agent}")
    
    # Retrieve cached agent
    cached_agent = agent_factory.get_cached_agent("my_code_agent")
    logger.info(f"Retrieved from cache: {cached_agent}")
    logger.info(f"Same instance: {cached_agent is code_agent}")
    
    # Get cache statistics
    logger.info("\n=== Cache Statistics ===")
    stats = agent_factory.get_cache_stats()
    logger.info(f"Cached agents: {stats['cached_agents']}")
    logger.info(f"Cache keys: {stats['cache_keys']}")
    logger.info(f"Total instances created: {stats['total_instances_created']}")
    
    # Create multiple instances of the same template
    logger.info("\n=== Creating Multiple Instances ===")
    agent1 = await agent_factory.create_agent_from_name("evaluator_agent")
    agent2 = await agent_factory.create_agent_from_name("evaluator_agent")
    logger.info(f"Agent 1: {agent1.instance_id}")
    logger.info(f"Agent 2: {agent2.instance_id}")
    logger.info(f"Different instances: {agent1.instance_id != agent2.instance_id}")
    
    # Try to create agent from disabled template
    logger.info("\n=== Error Handling ===")
    try:
        # First, let's check if there's a disabled template
        disabled_templates = [t for t in all_templates if not t.enabled]
        if disabled_templates:
            disabled_template = disabled_templates[0]
            logger.info(f"Attempting to create agent from disabled template: {disabled_template.name}")
            await agent_factory.create_agent(disabled_template)
        else:
            logger.info("No disabled templates found to demonstrate error handling")
    except ValueError as e:
        logger.info(f"Expected error caught: {e}")
    
    # Try to load non-existent template
    try:
        logger.info("Attempting to load non-existent template...")
        await agent_factory.load_template("non_existent_agent")
    except ValueError as e:
        logger.info(f"Expected error caught: {e}")
    
    logger.info("\n=== Demo Complete ===")


if __name__ == "__main__":
    asyncio.run(main())
