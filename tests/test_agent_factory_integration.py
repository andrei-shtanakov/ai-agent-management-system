"""Integration tests for Agent Factory with Template Loader."""

import pytest
import asyncio
from pathlib import Path

from src.agent_factory import AgentFactory, TemplateLoader, AgentTemplate


@pytest.fixture
def template_loader():
    """Create a TemplateLoader instance."""
    loader = TemplateLoader()
    return loader


@pytest.fixture
def agent_factory(template_loader):
    """Create an AgentFactory instance with TemplateLoader."""
    factory = AgentFactory(template_loader=template_loader)
    return factory


@pytest.fixture
def templates_file():
    """Path to the templates.yaml file."""
    return "agents/templates.yaml"


@pytest.mark.asyncio
async def test_agent_factory_loads_templates(agent_factory, template_loader, templates_file):
    """Test that Agent Factory can load templates via Template Loader."""
    # Load templates
    result = template_loader.load_templates(templates_file)
    
    # Verify templates were loaded
    assert len(result.templates) > 0, "Should load at least one template"
    assert len(result.errors) == 0, f"Should have no errors, got: {result.errors}"
    
    # Verify factory can list templates
    templates = agent_factory.list_templates()
    assert len(templates) > 0, "Factory should list loaded templates"


@pytest.mark.asyncio
async def test_agent_factory_creates_agent_from_template(agent_factory, template_loader, templates_file):
    """Test that Agent Factory can create agents from loaded templates."""
    # Load templates
    result = template_loader.load_templates(templates_file)
    assert len(result.templates) > 0
    
    # Get first template
    template = result.templates[0]
    
    # Create agent
    agent = await agent_factory.create_agent(template)
    
    # Verify agent was created
    assert agent is not None
    assert agent.name == template.name
    assert agent.model == template.model
    assert agent.provider == template.provider
    assert agent.instance_id is not None


@pytest.mark.asyncio
async def test_agent_factory_creates_agent_by_name(agent_factory, template_loader, templates_file):
    """Test that Agent Factory can create agents by template name."""
    # Load templates
    result = template_loader.load_templates(templates_file)
    assert len(result.templates) > 0
    
    # Get first template name
    template_name = result.templates[0].name
    
    # Create agent by name
    agent = await agent_factory.create_agent_from_name(template_name)
    
    # Verify agent was created
    assert agent is not None
    assert agent.name == template_name


@pytest.mark.asyncio
async def test_agent_factory_caches_agents(agent_factory, template_loader, templates_file):
    """Test that Agent Factory caches agents when requested."""
    # Load templates
    result = template_loader.load_templates(templates_file)
    assert len(result.templates) > 0
    
    template = result.templates[0]
    cache_key = "test_cache_key"
    
    # Create agent with caching
    agent1 = await agent_factory.create_agent(template, cache_key=cache_key)
    
    # Get cached agent
    agent2 = agent_factory.get_cached_agent(cache_key)
    
    # Verify same instance
    assert agent1 is agent2
    assert agent1.instance_id == agent2.instance_id


@pytest.mark.asyncio
async def test_agent_factory_rejects_disabled_template(agent_factory, template_loader):
    """Test that Agent Factory rejects disabled templates."""
    # Create a disabled template
    disabled_template = AgentTemplate(
        name="disabled_agent",
        description="A disabled agent",
        system=False,
        system_prompt="Test prompt",
        model="test-model",
        enabled=False
    )
    
    # Attempt to create agent should raise ValueError
    with pytest.raises(ValueError, match="disabled template"):
        await agent_factory.create_agent(disabled_template)


@pytest.mark.asyncio
async def test_agent_factory_raises_on_missing_template(agent_factory, template_loader, templates_file):
    """Test that Agent Factory raises error for missing template."""
    # Load templates
    template_loader.load_templates(templates_file)
    
    # Attempt to load non-existent template
    with pytest.raises(ValueError, match="Template not found"):
        await agent_factory.load_template("non_existent_template")


@pytest.mark.asyncio
async def test_agent_factory_lists_system_templates(agent_factory, template_loader, templates_file):
    """Test that Agent Factory can filter system templates."""
    # Load templates
    template_loader.load_templates(templates_file)
    
    # Get all templates
    all_templates = agent_factory.list_templates(system_only=False)
    
    # Get system templates only
    system_templates = agent_factory.list_templates(system_only=True)
    
    # Verify filtering
    assert len(system_templates) <= len(all_templates)
    assert all(t.system for t in system_templates), "All should be system templates"


@pytest.mark.asyncio
async def test_agent_factory_cache_stats(agent_factory, template_loader, templates_file):
    """Test that Agent Factory provides cache statistics."""
    # Load templates
    result = template_loader.load_templates(templates_file)
    template = result.templates[0]
    
    # Create some cached agents
    await agent_factory.create_agent(template, cache_key="key1")
    await agent_factory.create_agent(template, cache_key="key2")
    
    # Get stats
    stats = agent_factory.get_cache_stats()
    
    # Verify stats
    assert stats["cached_agents"] == 2
    assert "key1" in stats["cache_keys"]
    assert "key2" in stats["cache_keys"]
    assert stats["total_instances_created"] >= 2


@pytest.mark.asyncio
async def test_agent_factory_clear_cache(agent_factory, template_loader, templates_file):
    """Test that Agent Factory can clear cache."""
    # Load templates
    result = template_loader.load_templates(templates_file)
    template = result.templates[0]
    
    # Create cached agent
    await agent_factory.create_agent(template, cache_key="test_key")
    
    # Verify cached
    assert agent_factory.get_cached_agent("test_key") is not None
    
    # Clear specific key
    agent_factory.clear_cache("test_key")
    
    # Verify cleared
    assert agent_factory.get_cached_agent("test_key") is None
    
    # Create multiple cached agents
    await agent_factory.create_agent(template, cache_key="key1")
    await agent_factory.create_agent(template, cache_key="key2")
    
    # Clear all
    agent_factory.clear_cache()
    
    # Verify all cleared
    stats = agent_factory.get_cache_stats()
    assert stats["cached_agents"] == 0
