# Agent Factory

The Agent Factory module provides functionality for creating and managing AI agent instances from YAML templates.

## Components

### 1. Template Loader (`template_loader.py`)

Loads and validates agent templates from YAML files with support for hot-reload.

**Key Features:**
- YAML parsing with Pydantic validation
- File watching for automatic template reloading
- Validation of required fields and data types
- Warning logging for unknown fields and non-existent tools
- Template caching for performance

**Usage:**
```python
from src.agent_factory import TemplateLoader

loader = TemplateLoader()
result = loader.load_templates("agents/templates.yaml")

# Access loaded templates
for template in result.templates:
    print(f"Loaded: {template.name}")

# Enable hot-reload
loader.watch_templates("agents/templates.yaml")
```

### 2. Agent Factory (`factory.py`)

Creates agent instances from templates with caching support.

**Key Features:**
- Create agents from templates or template names
- Agent instance caching for reuse
- Validation of enabled/disabled templates
- Support for system and on-demand agents
- Cache statistics and management

**Usage:**
```python
from src.agent_factory import AgentFactory, TemplateLoader

# Initialize
loader = TemplateLoader()
loader.load_templates("agents/templates.yaml")
factory = AgentFactory(template_loader=loader)

# Create agent from template name
agent = await factory.create_agent_from_name("research_agent")

# Create with caching
cached_agent = await factory.create_agent_from_name(
    "code_agent", 
    cache_key="my_code_agent"
)

# Retrieve cached agent
agent = factory.get_cached_agent("my_code_agent")

# List available templates
templates = factory.list_templates()
system_templates = factory.list_templates(system_only=True)
```

## Agent Template Structure

Templates are defined in YAML format with the following structure:

```yaml
agents:
  - name: "agent_name"
    description: "Agent description"
    system: false  # true for system agents (always active)
    system_prompt: |
      Detailed system prompt for the agent...
    model: "claude-sonnet-4-20250514"
    provider: "anthropic"  # anthropic, openai, local
    tools:
      - tool_name_1
      - tool_name_2
    max_iterations: 10
    temperature: 0.7
    max_tokens: 4000
    enabled: true
    tags:
      - tag1
      - tag2
```

### Required Fields

- `name`: Unique identifier for the agent
- `description`: Brief description of the agent's purpose
- `system_prompt`: Detailed instructions for the agent
- `model`: LLM model to use

### Optional Fields

- `system`: Whether this is a system agent (default: false)
- `provider`: LLM provider (default: "anthropic")
- `tools`: List of available tools (default: [])
- `max_iterations`: Maximum execution iterations (default: 10)
- `temperature`: LLM sampling temperature (default: 0.7)
- `max_tokens`: Maximum response tokens (default: 4000)
- `enabled`: Whether the agent is enabled (default: true)
- `tags`: Categorization tags (default: [])

## Agent Instance

When an agent is created, it becomes an `Agent` instance with the following attributes:

```python
class Agent:
    template: AgentTemplate      # Original template
    instance_id: str            # Unique instance identifier
    name: str                   # Agent name
    created_at: datetime        # Creation timestamp
    system_prompt: str          # System prompt
    model: str                  # LLM model
    provider: str               # LLM provider
    tools: List[str]            # Available tools
    max_iterations: int         # Max iterations
    temperature: float          # Temperature
    max_tokens: int             # Max tokens
    enabled: bool               # Enabled status
    tags: List[str]             # Tags
```

## Integration with Orchestrator

The Agent Factory is designed to integrate with the Orchestrator service:

```python
from src.agent_factory import AgentFactory, TemplateLoader

class AgentOrchestrator:
    def __init__(self, ...):
        # Initialize Template Loader
        template_loader = TemplateLoader()
        template_loader.load_templates("agents/templates.yaml")
        
        # Initialize Agent Factory
        self.agent_factory = AgentFactory(template_loader)
        
    async def create_agent(self, template_name: str):
        # Load template
        template = await self.agent_factory.load_template(template_name)
        
        # Create agent instance
        agent = await self.agent_factory.create_agent(template)
        
        return agent
```

## Error Handling

The Agent Factory provides clear error messages for common issues:

- **Template not found**: Raised when attempting to load a non-existent template
- **Disabled template**: Raised when attempting to create an agent from a disabled template
- **Missing required fields**: Logged as errors during template loading
- **Invalid YAML syntax**: Logged as errors, template skipped
- **Unknown fields**: Logged as warnings
- **Non-existent tools**: Logged as warnings

## Testing

The module includes comprehensive tests:

- **Unit tests**: Test individual components
- **Integration tests**: Test Template Loader + Agent Factory integration
- **Property-based tests**: Test with generated data using Hypothesis

Run tests:
```bash
pytest tests/test_agent_factory_integration.py -v
pytest tests/test_template_loader_validation.py -v
pytest tests/test_template_loader_hotreload.py -v
```

## Examples

See `examples/agent_factory_demo.py` for a complete demonstration of the Agent Factory functionality.

Run the demo:
```bash
python3 examples/agent_factory_demo.py
```

## Known Tools

The Template Loader recognizes the following tools (warnings are logged for unknown tools):

- `web_search`, `web_fetch`, `rag_search`, `document_reader`
- `code_execution`, `file_operations`, `git_operations`, `linter`, `code_search`
- `semantic_search`, `data_visualization`, `document_formatter`, `grammar_check`
- `dictionary_lookup`, `terminology_database`, `text_analyzer`
- `kubernetes_cli`, `terraform_cli`, `security_scanner`, `code_review`
- `vulnerability_database`, `send_to_human`, `request_approval`, `display_results`
- `validate_yaml`

Additional tools can be added by extending the `KNOWN_TOOLS` set in the TemplateLoader class.

## Requirements

- Python 3.11+
- pydantic >= 2.0
- PyYAML
- watchdog (for hot-reload functionality)

## Future Enhancements

- Support for remote template repositories
- Template versioning and migration
- Agent template inheritance
- Dynamic tool registration
- Template validation schemas
- Agent lifecycle hooks
