"""Agent Factory for creating agent instances from templates."""

import logging
from typing import Dict, Optional, Any
from datetime import datetime

from .template_loader import AgentTemplate, TemplateLoader


# Configure logging
logger = logging.getLogger(__name__)


class Agent:
    """Represents an agent instance created from a template."""
    
    def __init__(self, template: AgentTemplate, instance_id: str):
        """
        Initialize an agent instance.
        
        Args:
            template: The agent template to use
            instance_id: Unique identifier for this instance
        """
        self.template = template
        self.instance_id = instance_id
        self.name = template.name
        self.created_at = datetime.utcnow()
        
        # Agent configuration from template
        self.system_prompt = template.system_prompt
        self.model = template.model
        self.provider = template.provider
        self.tools = template.tools.copy()
        self.max_iterations = template.max_iterations
        self.temperature = template.temperature
        self.max_tokens = template.max_tokens
        self.enabled = template.enabled
        self.tags = template.tags.copy()
        
        logger.debug(f"Agent instance created: {self.name} (ID: {instance_id})")
    
    def __repr__(self) -> str:
        return (f"Agent(name={self.name}, instance_id={self.instance_id}, "
                f"model={self.model}, provider={self.provider})")


class AgentFactory:
    """Factory for creating agent instances from templates."""
    
    def __init__(self, template_loader: TemplateLoader):
        """
        Initialize the Agent Factory.
        
        Args:
            template_loader: TemplateLoader instance for loading templates
        """
        self.template_loader = template_loader
        self.agent_cache: Dict[str, Agent] = {}
        self._instance_counter = 0
        
        logger.info("Agent Factory initialized")
    
    async def create_agent(self, template: AgentTemplate, cache_key: Optional[str] = None) -> Agent:
        """
        Create an agent instance from a template.
        
        Args:
            template: AgentTemplate to create agent from
            cache_key: Optional key for caching the agent. If provided and agent exists
                      in cache, returns cached instance.
        
        Returns:
            Agent instance
            
        Raises:
            ValueError: If template is invalid or agent is disabled
        """
        # Check if agent is enabled
        if not template.enabled:
            error_msg = f"Cannot create agent from disabled template: {template.name}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        # Check cache if cache_key provided
        if cache_key and cache_key in self.agent_cache:
            logger.debug(f"Returning cached agent for key: {cache_key}")
            return self.agent_cache[cache_key]
        
        # Generate unique instance ID
        self._instance_counter += 1
        instance_id = f"{template.name}-{self._instance_counter:06d}"
        
        # Create agent instance
        agent = Agent(template=template, instance_id=instance_id)
        
        # Cache if requested
        if cache_key:
            self.agent_cache[cache_key] = agent
            logger.debug(f"Cached agent with key: {cache_key}")
        
        logger.info(f"Created agent: {agent.name} (ID: {instance_id})")
        
        return agent
    
    async def load_template(self, template_name: str) -> AgentTemplate:
        """
        Load an agent template by name.
        
        Args:
            template_name: Name of the template to load
            
        Returns:
            AgentTemplate
            
        Raises:
            ValueError: If template not found
        """
        template = self.template_loader.get_template(template_name)
        
        if template is None:
            error_msg = f"Template not found: {template_name}"
            logger.error(error_msg)
            raise ValueError(error_msg)
        
        logger.debug(f"Loaded template: {template_name}")
        return template
    
    async def create_agent_from_name(
        self, 
        template_name: str, 
        cache_key: Optional[str] = None
    ) -> Agent:
        """
        Create an agent instance from a template name.
        
        This is a convenience method that combines load_template and create_agent.
        
        Args:
            template_name: Name of the template to use
            cache_key: Optional key for caching the agent
            
        Returns:
            Agent instance
            
        Raises:
            ValueError: If template not found or agent is disabled
        """
        template = await self.load_template(template_name)
        return await self.create_agent(template, cache_key=cache_key)
    
    def get_cached_agent(self, cache_key: str) -> Optional[Agent]:
        """
        Get a cached agent by key.
        
        Args:
            cache_key: Cache key to lookup
            
        Returns:
            Agent if found in cache, None otherwise
        """
        return self.agent_cache.get(cache_key)
    
    def clear_cache(self, cache_key: Optional[str] = None):
        """
        Clear agent cache.
        
        Args:
            cache_key: If provided, clears only this key. Otherwise clears all cache.
        """
        if cache_key:
            if cache_key in self.agent_cache:
                del self.agent_cache[cache_key]
                logger.debug(f"Cleared cache for key: {cache_key}")
        else:
            self.agent_cache.clear()
            logger.info("Cleared all agent cache")
    
    def list_templates(self, system_only: bool = False) -> list[AgentTemplate]:
        """
        List all available templates.
        
        Args:
            system_only: If True, returns only system agents (system=True)
            
        Returns:
            List of AgentTemplate objects
        """
        templates = self.template_loader.list_templates()
        
        if system_only:
            templates = [t for t in templates if t.system]
        
        return templates
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the agent cache.
        
        Returns:
            Dictionary with cache statistics
        """
        return {
            "cached_agents": len(self.agent_cache),
            "cache_keys": list(self.agent_cache.keys()),
            "total_instances_created": self._instance_counter
        }
