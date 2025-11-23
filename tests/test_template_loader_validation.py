"""
Property-based tests for Template Loader validation functionality.

Feature: fix-project-issues, Property 1: Template loading validates required fields
Validates: Requirements 1.2, 12.1
"""

import pytest
from pathlib import Path
from hypothesis import given, strategies as st, settings, HealthCheck

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from agent_factory.template_loader import TemplateLoader, AgentTemplate


# Strategy for generating template dictionaries with missing required fields
@st.composite
def template_with_missing_fields(draw):
    """
    Generate template dictionaries with one or more required fields missing.
    
    Required fields: name, description, system_prompt, model
    """
    # All possible required fields
    required_fields = ['name', 'description', 'system_prompt', 'model']
    
    # Generate values for all fields
    all_values = {
        'name': draw(st.text(min_size=1, max_size=50)),
        'description': draw(st.text(min_size=1, max_size=200)),
        'system_prompt': draw(st.text(min_size=1, max_size=500)),
        'model': draw(st.sampled_from([
            'claude-sonnet-4-20250514',
            'gpt-4',
            'gpt-3.5-turbo',
            'claude-3-opus'
        ])),
        'system': draw(st.booleans()),
        'provider': draw(st.sampled_from(['anthropic', 'openai', 'local'])),
        'tools': draw(st.lists(st.text(min_size=1, max_size=20), max_size=5)),
        'max_iterations': draw(st.integers(min_value=1, max_value=50)),
        'temperature': draw(st.floats(min_value=0.0, max_value=2.0)),
        'max_tokens': draw(st.integers(min_value=100, max_value=8000)),
        'enabled': draw(st.booleans()),
        'tags': draw(st.lists(st.text(min_size=1, max_size=20), max_size=5))
    }
    
    # Choose which required fields to omit (at least one)
    num_fields_to_omit = draw(st.integers(min_value=1, max_value=len(required_fields)))
    fields_to_omit = draw(st.sets(
        st.sampled_from(required_fields),
        min_size=num_fields_to_omit,
        max_size=num_fields_to_omit
    ))
    
    # Build template with missing fields
    template = {}
    for key, value in all_values.items():
        if key not in fields_to_omit:
            template[key] = value
    
    return template, fields_to_omit


# Property 1: Template loading validates required fields
@pytest.mark.property_test
@settings(max_examples=100)
@given(template_data=template_with_missing_fields())
def test_template_validation_rejects_missing_fields(template_data):
    """
    Property 1: Template loading validates required fields
    
    For any YAML template with missing required fields (name, description, 
    system_prompt, model), validation should fail and return None.
    
    Validates: Requirements 1.2, 12.1
    """
    template_dict, missing_fields = template_data
    
    loader = TemplateLoader()
    
    # Validate the template
    result, warnings = loader.validate_template(template_dict)
    
    # Template should be rejected (return None)
    assert result is None, (
        f"Template with missing required fields {missing_fields} should be rejected, "
        f"but validation returned: {result}"
    )


# Additional property test: Valid templates should pass validation
@pytest.mark.property_test
@settings(max_examples=100)
@given(
    name=st.text(min_size=1, max_size=50, alphabet=st.characters(
        whitelist_categories=('Lu', 'Ll', 'Nd'), 
        whitelist_characters='_-'
    )),
    description=st.text(min_size=1, max_size=200),
    system_prompt=st.text(min_size=1, max_size=500),
    model=st.sampled_from([
        'claude-sonnet-4-20250514',
        'gpt-4',
        'gpt-3.5-turbo',
        'claude-3-opus'
    ]),
    system=st.booleans(),
    provider=st.sampled_from(['anthropic', 'openai', 'local']),
    max_iterations=st.integers(min_value=1, max_value=50),
    temperature=st.floats(min_value=0.0, max_value=2.0),
    max_tokens=st.integers(min_value=100, max_value=8000),
    enabled=st.booleans()
)
def test_valid_templates_pass_validation(
    name, description, system_prompt, model, system, provider,
    max_iterations, temperature, max_tokens, enabled
):
    """
    Test that templates with all required fields pass validation.
    
    This is the complement to the missing fields test - ensuring that
    valid templates are accepted.
    """
    # Ensure non-empty values after stripping whitespace
    # If stripped value is empty, use default
    clean_name = name.strip() if name.strip() else 'default_name'
    clean_description = description.strip() if description.strip() else 'default description'
    clean_system_prompt = system_prompt.strip() if system_prompt.strip() else 'default prompt'
    
    template_dict = {
        'name': clean_name,
        'description': clean_description,
        'system_prompt': clean_system_prompt,
        'model': model,
        'system': system,
        'provider': provider,
        'max_iterations': max_iterations,
        'temperature': temperature,
        'max_tokens': max_tokens,
        'enabled': enabled,
        'tools': [],
        'tags': []
    }
    
    loader = TemplateLoader()
    
    # Validate the template
    result, warnings = loader.validate_template(template_dict)
    
    # Template should be accepted
    assert result is not None, (
        f"Valid template should pass validation, but got None. "
        f"Template: {template_dict}"
    )
    
    # Verify the returned template has correct values
    assert isinstance(result, AgentTemplate)
    assert result.name == clean_name
    assert result.model == model
    assert result.system == system
    assert result.provider == provider


# Test: Empty or whitespace-only required fields should be rejected
@pytest.mark.property_test
@settings(max_examples=100)
@given(
    field_to_empty=st.sampled_from(['name', 'system_prompt']),
    whitespace=st.sampled_from(['', ' ', '  ', '\t', '\n', '\r', ' \t\n', '   \t  \n  '])
)
def test_empty_required_fields_rejected(field_to_empty, whitespace):
    """
    Test that required fields with empty or whitespace-only values are rejected.
    
    Fields like 'name' and 'system_prompt' should not accept empty or whitespace-only values.
    """
    template_dict = {
        'name': 'test_agent',
        'description': 'Test description',
        'system_prompt': 'Test prompt',
        'model': 'claude-sonnet-4-20250514',
        'system': False,
        'provider': 'anthropic'
    }
    
    # Set the chosen field to empty/whitespace
    template_dict[field_to_empty] = whitespace
    
    loader = TemplateLoader()
    
    # Validate the template
    result, warnings = loader.validate_template(template_dict)
    
    # Template should be rejected
    assert result is None, (
        f"Template with empty/whitespace '{field_to_empty}' should be rejected, "
        f"but validation returned: {result}"
    )


# Test: Templates with unknown fields should log warnings but still load
@pytest.mark.property_test
@settings(max_examples=50)
@given(
    unknown_field_name=st.text(min_size=1, max_size=30, alphabet=st.characters(
        whitelist_categories=('Lu', 'Ll', 'Nd'),
        whitelist_characters='_'
    )).filter(lambda x: x not in {
        'name', 'description', 'system', 'system_prompt', 'model', 'provider',
        'tools', 'max_iterations', 'temperature', 'max_tokens', 'enabled', 'tags'
    }),
    unknown_field_value=st.text(min_size=0, max_size=100)
)
def test_unknown_fields_generate_warnings(unknown_field_name, unknown_field_value):
    """
    Test that templates with unknown fields generate warnings but still load.
    
    Validates: Requirements 12.2
    """
    template_dict = {
        'name': 'test_agent',
        'description': 'Test description',
        'system_prompt': 'Test prompt',
        'model': 'claude-sonnet-4-20250514',
        'system': False,
        'provider': 'anthropic',
        unknown_field_name: unknown_field_value
    }
    
    loader = TemplateLoader()
    
    # Validate the template
    result, warnings = loader.validate_template(template_dict)
    
    # Template should still be accepted
    assert result is not None, (
        f"Template with unknown field '{unknown_field_name}' should still load"
    )
    
    # Should have generated a warning
    assert len(warnings) > 0, (
        f"Template with unknown field '{unknown_field_name}' should generate a warning"
    )
    
    # Warning should mention the unknown field
    warning_text = ' '.join(warnings).lower()
    assert 'unknown' in warning_text or 'field' in warning_text, (
        f"Warning should mention unknown fields, got: {warnings}"
    )


# Test: Templates with non-existent tools should log warnings
@pytest.mark.property_test
@settings(max_examples=50)
@given(
    fake_tool=st.text(min_size=1, max_size=30, alphabet=st.characters(
        whitelist_categories=('Lu', 'Ll', 'Nd'),
        whitelist_characters='_'
    )).filter(lambda x: x not in TemplateLoader.KNOWN_TOOLS)
)
def test_nonexistent_tools_generate_warnings(fake_tool):
    """
    Test that templates referencing non-existent tools generate warnings.
    
    Validates: Requirements 12.4
    """
    template_dict = {
        'name': 'test_agent',
        'description': 'Test description',
        'system_prompt': 'Test prompt',
        'model': 'claude-sonnet-4-20250514',
        'system': False,
        'provider': 'anthropic',
        'tools': [fake_tool]
    }
    
    loader = TemplateLoader()
    
    # Validate the template
    result, warnings = loader.validate_template(template_dict)
    
    # Template should still be accepted
    assert result is not None, (
        f"Template with non-existent tool '{fake_tool}' should still load"
    )
    
    # Should have generated a warning about the tool
    assert len(warnings) > 0, (
        f"Template with non-existent tool '{fake_tool}' should generate a warning"
    )
    
    # Warning should mention tools
    warning_text = ' '.join(warnings).lower()
    assert 'tool' in warning_text, (
        f"Warning should mention tools, got: {warnings}"
    )


# Property 27: Invalid YAML syntax skipped with error
@pytest.mark.property_test
@settings(
    max_examples=100,
    suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(
    invalid_yaml_type=st.sampled_from([
        'unclosed_bracket',
        'invalid_indentation',
        'invalid_key_value',
        'tab_mixing',
        'unclosed_quote',
        'invalid_list',
        'duplicate_key'
    ])
)
def test_invalid_yaml_syntax_skipped_with_error(temp_dir, invalid_yaml_type):
    """
    Property 27: Invalid YAML syntax skipped with error
    
    For any template file with invalid YAML syntax, Template Loader should
    skip it and log an error.
    
    Validates: Requirements 12.3
    """
    template_file = temp_dir / "invalid_templates.yaml"
    
    # Generate different types of invalid YAML
    invalid_yaml_samples = {
        'unclosed_bracket': """
version: "1.0"
agents:
  - name: "test_agent"
    description: "Test [unclosed bracket
    system_prompt: "Test"
    model: "claude-sonnet-4-20250514"
""",
        'invalid_indentation': """
version: "1.0"
agents:
  - name: "test_agent"
  description: "Wrong indentation"
    system_prompt: "Test"
    model: "claude-sonnet-4-20250514"
""",
        'invalid_key_value': """
version: "1.0"
agents:
  - name "test_agent"
    description: "Missing colon"
    system_prompt: "Test"
    model: "claude-sonnet-4-20250514"
""",
        'tab_mixing': """
version: "1.0"
agents:
\t- name: "test_agent"
    description: "Tab mixed with spaces"
    system_prompt: "Test"
    model: "claude-sonnet-4-20250514"
""",
        'unclosed_quote': """
version: "1.0"
agents:
  - name: "test_agent
    description: "Unclosed quote"
    system_prompt: "Test"
    model: "claude-sonnet-4-20250514"
""",
        'invalid_list': """
version: "1.0"
agents:
  - name: "test_agent"
    description: "Test"
    tools: [web_search, 
    system_prompt: "Test"
    model: "claude-sonnet-4-20250514"
""",
        'duplicate_key': """
version: "1.0"
agents:
  - name: "test_agent"
    description: "First description"
    description: "Duplicate key"
    system_prompt: "Test"
    model: "claude-sonnet-4-20250514"
"""
    }
    
    invalid_yaml = invalid_yaml_samples[invalid_yaml_type]
    
    # Write invalid YAML to file
    with open(template_file, 'w') as f:
        f.write(invalid_yaml)
    
    loader = TemplateLoader()
    
    # Attempt to load templates
    result = loader.load_templates(str(template_file))
    
    # For most invalid YAML types, we should have errors
    # Note: 'duplicate_key' is actually valid YAML (uses last value), so it may pass YAML parsing
    # but fail validation for other reasons
    if invalid_yaml_type != 'duplicate_key':
        # Should have errors
        assert len(result.errors) > 0, (
            f"Invalid YAML ({invalid_yaml_type}) should generate errors, "
            f"but got: {result.errors}"
        )
        
        # Should not have loaded any templates
        assert len(result.templates) == 0, (
            f"Invalid YAML ({invalid_yaml_type}) should not load templates, "
            f"but loaded: {len(result.templates)}"
        )
        
        # Error message should mention YAML or syntax
        error_text = ' '.join(result.errors).lower()
        assert 'yaml' in error_text or 'syntax' in error_text or 'invalid' in error_text, (
            f"Error message should mention YAML/syntax issues, got: {result.errors}"
        )
    else:
        # For duplicate_key, YAML parsing succeeds but validation may fail
        # Just ensure we either have errors or warnings
        assert len(result.errors) > 0 or len(result.warnings) > 0, (
            f"Duplicate key case should generate errors or warnings, "
            f"got errors: {result.errors}, warnings: {result.warnings}"
        )
