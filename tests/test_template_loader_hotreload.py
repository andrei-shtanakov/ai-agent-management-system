"""
Property-based tests for Template Loader hot-reload functionality.

Feature: fix-project-issues, Property 5: Template hot-reload within 30 seconds
Validates: Requirements 1.5, 12.5
"""

import pytest
import time
import yaml
from pathlib import Path
from hypothesis import given, strategies as st, settings, HealthCheck

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from agent_factory.template_loader import TemplateLoader, AgentTemplate


# Property 5: Template hot-reload within 30 seconds
@pytest.mark.property_test
@settings(
    max_examples=100,
    deadline=None,  # Disable deadline since we're testing timing
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow]
)
@given(
    agent_name=st.text(
        min_size=3, 
        max_size=30, 
        alphabet=st.characters(whitelist_categories=('Lu', 'Ll', 'Nd'), whitelist_characters='_')
    ).filter(lambda x: x and x[0].isalpha()),  # Must start with letter
    description=st.text(min_size=5, max_size=100),
    system_prompt=st.text(min_size=10, max_size=200),
    temperature=st.floats(min_value=0.0, max_value=2.0, allow_nan=False, allow_infinity=False),
    max_tokens=st.integers(min_value=100, max_value=8000),
)
def test_template_hot_reload_within_30_seconds(
    temp_dir, 
    agent_name, 
    description, 
    system_prompt, 
    temperature, 
    max_tokens
):
    """
    Property 5: Template hot-reload within 30 seconds
    
    For any modification to templates.yaml, the system should reload templates 
    and make changes available within 30 seconds.
    
    Validates: Requirements 1.5, 12.5
    """
    # Create initial template file
    template_file = temp_dir / "templates.yaml"
    
    initial_template = {
        "version": "1.0",
        "description": "Test templates",
        "agents": [
            {
                "name": "initial_agent",
                "description": "Initial agent",
                "system": False,
                "system_prompt": "Initial prompt",
                "model": "claude-sonnet-4-20250514",
                "provider": "anthropic",
                "tools": [],
                "max_iterations": 10,
                "temperature": 0.7,
                "max_tokens": 4000,
                "enabled": True,
                "tags": ["test"]
            }
        ]
    }
    
    with open(template_file, 'w') as f:
        yaml.dump(initial_template, f)
    
    # Ensure file is written to disk
    template_file.chmod(0o644)
    time.sleep(0.1)
    
    # Initialize loader and load initial templates
    loader = TemplateLoader()
    result = loader.load_templates(str(template_file))
    
    assert len(result.templates) == 1
    assert result.templates[0].name == "initial_agent"
    
    # Track reload events
    reload_count = [0]
    reload_time = [None]
    
    def on_reload():
        reload_count[0] += 1
        if reload_time[0] is None:
            reload_time[0] = time.time()
    
    # Start watching with minimal debounce for testing
    loader.watch_templates(str(template_file), callback=on_reload, debounce_seconds=1.0)
    
    try:
        # Give the watcher time to initialize properly
        time.sleep(1.0)
        
        # Record modification start time
        modification_start = time.time()
        
        # Modify the template file
        modified_template = {
            "version": "1.0",
            "description": "Modified templates",
            "agents": [
                {
                    "name": agent_name,
                    "description": description,
                    "system": False,
                    "system_prompt": system_prompt,
                    "model": "claude-sonnet-4-20250514",
                    "provider": "anthropic",
                    "tools": ["web_search"],
                    "max_iterations": 15,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "enabled": True,
                    "tags": ["modified", "test"]
                }
            ]
        }
        
        # Write and flush to ensure file system sees the change
        with open(template_file, 'w') as f:
            yaml.dump(modified_template, f)
            f.flush()
        
        # Force file system sync on macOS
        import os
        os.sync()
        
        # Wait for reload (with timeout)
        timeout = 30  # 30 seconds as per requirement
        poll_interval = 0.5
        elapsed = 0
        
        while reload_count[0] == 0 and elapsed < timeout:
            time.sleep(poll_interval)
            elapsed += poll_interval
        
        # Check that reload happened
        assert reload_count[0] > 0, f"Template reload did not occur within {timeout} seconds"
        
        # Calculate actual reload time
        actual_reload_time = reload_time[0] - modification_start
        
        # Verify reload happened within 30 seconds
        assert actual_reload_time <= 30, (
            f"Template reload took {actual_reload_time:.2f} seconds, "
            f"which exceeds the 30 second requirement"
        )
        
        # Give a moment for the reload to complete
        time.sleep(0.5)
        
        # Verify the new template is loaded
        templates = loader.list_templates()
        assert len(templates) == 1, f"Expected 1 template, got {len(templates)}"
        
        loaded_template = templates[0]
        assert loaded_template.name == agent_name, f"Expected name '{agent_name}', got '{loaded_template.name}'"
        assert loaded_template.temperature == temperature
        assert loaded_template.max_tokens == max_tokens
        
    finally:
        # Clean up watcher
        loader.stop_watching()


# Additional test: Verify hot-reload works with multiple modifications
@pytest.mark.property_test
def test_hot_reload_multiple_modifications(temp_dir):
    """
    Test that hot-reload continues to work across multiple file modifications.
    
    This ensures the watcher doesn't stop after the first reload.
    """
    template_file = temp_dir / "templates.yaml"
    
    initial_template = {
        "version": "1.0",
        "description": "Test templates",
        "agents": [
            {
                "name": "agent_v1",
                "description": "Version 1",
                "system": False,
                "system_prompt": "Prompt v1",
                "model": "claude-sonnet-4-20250514",
                "provider": "anthropic",
            }
        ]
    }
    
    with open(template_file, 'w') as f:
        yaml.dump(initial_template, f)
    
    template_file.chmod(0o644)
    time.sleep(0.1)
    
    loader = TemplateLoader()
    loader.load_templates(str(template_file))
    
    reload_count = [0]
    
    def on_reload():
        reload_count[0] += 1
    
    loader.watch_templates(str(template_file), callback=on_reload, debounce_seconds=1.0)
    
    try:
        # Give watcher time to initialize
        time.sleep(1.0)
        
        # Make modifications with proper spacing for debounce
        for version in range(2, 5):
            modified_template = {
                "version": "1.0",
                "description": "Test templates",
                "agents": [
                    {
                        "name": f"agent_v{version}",
                        "description": f"Version {version}",
                        "system": False,
                        "system_prompt": f"Prompt v{version}",
                        "model": "claude-sonnet-4-20250514",
                        "provider": "anthropic",
                    }
                ]
            }
            
            with open(template_file, 'w') as f:
                yaml.dump(modified_template, f)
                f.flush()
            
            import os
            os.sync()
            
            # Wait for reload with proper timeout
            start_count = reload_count[0]
            timeout = 30
            elapsed = 0
            
            while reload_count[0] == start_count and elapsed < timeout:
                time.sleep(0.5)
                elapsed += 0.5
            
            assert reload_count[0] > start_count, (
                f"Reload {version-1} did not occur within {timeout}s. "
                f"Count: {reload_count[0]}, Expected: >{start_count}"
            )
            
            # Give time for reload to complete
            time.sleep(0.5)
            
            # Verify correct template is loaded
            templates = loader.list_templates()
            assert len(templates) == 1
            assert templates[0].name == f"agent_v{version}"
            
            # Wait for debounce period before next modification
            time.sleep(2.0)
        
        # Should have reloaded 3 times (v2, v3, v4)
        assert reload_count[0] >= 3, f"Expected at least 3 reloads, got {reload_count[0]}"
        
    finally:
        loader.stop_watching()


# Test: Verify debouncing works correctly
@pytest.mark.property_test
def test_hot_reload_debouncing(temp_dir):
    """
    Test that debouncing prevents excessive reloads when file is modified rapidly.
    
    Multiple rapid modifications should result in fewer reloads due to debouncing.
    """
    template_file = temp_dir / "templates.yaml"
    
    initial_template = {
        "version": "1.0",
        "description": "Test templates",
        "agents": [
            {
                "name": "test_agent",
                "description": "Test",
                "system": False,
                "system_prompt": "Test prompt",
                "model": "claude-sonnet-4-20250514",
                "provider": "anthropic",
            }
        ]
    }
    
    with open(template_file, 'w') as f:
        yaml.dump(initial_template, f)
    
    loader = TemplateLoader()
    loader.load_templates(str(template_file))
    
    reload_count = [0]
    
    def on_reload():
        reload_count[0] += 1
    
    # Use 5 second debounce
    loader.watch_templates(str(template_file), callback=on_reload, debounce_seconds=5.0)
    
    try:
        time.sleep(0.5)
        
        # Make 5 rapid modifications (within debounce window)
        for i in range(5):
            modified_template = initial_template.copy()
            modified_template["agents"][0]["description"] = f"Modification {i}"
            
            with open(template_file, 'w') as f:
                yaml.dump(modified_template, f)
            
            time.sleep(0.2)  # Very short delay between modifications
        
        # Wait for debounce period plus some buffer
        time.sleep(7.0)
        
        # Should have only reloaded once or twice due to debouncing
        # (not 5 times, one for each modification)
        assert reload_count[0] <= 2, (
            f"Debouncing failed: expected <= 2 reloads for 5 rapid modifications, "
            f"got {reload_count[0]}"
        )
        
    finally:
        loader.stop_watching()
