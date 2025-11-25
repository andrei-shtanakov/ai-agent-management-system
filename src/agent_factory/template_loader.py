"""Template Loader for loading and validating agent templates from YAML files."""

import asyncio
import logging
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set
from dataclasses import dataclass, field

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileModifiedEvent


# Configure logging
logger = logging.getLogger(__name__)


class AgentTemplate(BaseModel):
    """Pydantic model for agent template validation."""
    
    name: str = Field(..., description="Unique name of the agent")
    description: str = Field(..., description="Description of the agent's purpose")
    system: bool = Field(..., description="Whether this is a system agent (always active)")
    system_prompt: str = Field(..., description="System prompt for the agent")
    model: str = Field(..., description="LLM model to use (e.g., claude-sonnet-4-20250514)")
    provider: str = Field(default="anthropic", description="LLM provider (anthropic, openai, local)")
    tools: List[str] = Field(default_factory=list, description="List of tools available to the agent")
    max_iterations: int = Field(default=10, ge=1, description="Maximum iterations for agent execution")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Temperature for LLM sampling")
    max_tokens: int = Field(default=4000, ge=1, description="Maximum tokens for LLM response")
    enabled: bool = Field(default=True, description="Whether the agent is enabled")
    tags: List[str] = Field(default_factory=list, description="Tags for categorizing the agent")
    
    @field_validator('name')
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate that name is not empty and contains valid characters."""
        if not v or not v.strip():
            raise ValueError("Agent name cannot be empty")
        return v.strip()
    
    @field_validator('system_prompt')
    @classmethod
    def validate_system_prompt(cls, v: str) -> str:
        """Validate that system_prompt is not empty."""
        if not v or not v.strip():
            raise ValueError("System prompt cannot be empty")
        return v
    
    class Config:
        extra = "allow"  # Allow extra fields but log warnings


@dataclass
class TemplateLoadResult:
    """Result of template loading operation."""
    templates: List[AgentTemplate] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class TemplateFileEventHandler(FileSystemEventHandler):
    """Handler for file system events on template files."""
    
    def __init__(self, file_path: str, callback: Callable, debounce_seconds: float = 5.0):
        """
        Initialize the event handler.
        
        Args:
            file_path: Path to the file to watch
            callback: Function to call when file changes
            debounce_seconds: Minimum time between reload calls
        """
        super().__init__()
        self.file_path = Path(file_path).resolve()
        self.callback = callback
        self.debounce_seconds = debounce_seconds
        self._last_reload_time = 0.0
    
    def on_modified(self, event):
        """Handle file modification events."""
        if event.is_directory:
            return
        
        # Check if the modified file is our template file
        modified_path = Path(event.src_path).resolve()
        if modified_path != self.file_path:
            return
        
        # Debounce: only reload if enough time has passed
        current_time = time.time()
        if current_time - self._last_reload_time < self.debounce_seconds:
            logger.debug(f"Debouncing reload for {self.file_path.name}")
            return
        
        self._last_reload_time = current_time
        logger.info(f"Template file modified: {self.file_path.name}, triggering reload")
        
        try:
            self.callback()
        except Exception as e:
            logger.error(f"Error in reload callback: {e}", exc_info=True)


class TemplateLoader:
    """Loads and validates agent templates from YAML files."""
    
    # Known tools that agents can use
    KNOWN_TOOLS: Set[str] = {
        "web_search", "web_fetch", "rag_search", "document_reader",
        "code_execution", "file_operations", "git_operations", "linter", "code_search",
        "semantic_search", "data_visualization", "document_formatter", "grammar_check",
        "dictionary_lookup", "terminology_database", "text_analyzer",
        "kubernetes_cli", "terraform_cli", "security_scanner", "code_review",
        "vulnerability_database", "send_to_human", "request_approval", "display_results",
        "validate_yaml"
    }
    
    def __init__(
        self,
        known_tools: Optional[Set[str]] = None,
        template_path: Optional[str] = None
    ):
        """
        Initialize the Template Loader.

        Args:
            known_tools: Optional set of known tool names. If not provided, uses default set.
            template_path: Optional default path to template file for backward compatibility.
        """
        self.known_tools = known_tools or self.KNOWN_TOOLS.copy()
        self._templates_cache: Dict[str, AgentTemplate] = {}
        self._observer: Optional[Observer] = None
        self._watched_file: Optional[str] = None
        self._reload_callback: Optional[Callable] = None
        self._default_template_path: Optional[str] = template_path  # Store default path
    
    def load_templates(self, file_path: Optional[str] = None) -> TemplateLoadResult:
        """
        Load agent templates from a YAML file.

        Args:
            file_path: Path to the YAML file containing agent templates.
                      If not provided, uses the default path set during initialization.

        Returns:
            TemplateLoadResult containing loaded templates, errors, and warnings

        Raises:
            ValueError: If no file_path is provided and no default path is set
        """
        # Use default path if no path provided (backward compatibility)
        if file_path is None:
            if self._default_template_path is None:
                raise ValueError(
                    "No file_path provided and no default template_path set during initialization"
                )
            file_path = self._default_template_path

        result = TemplateLoadResult()
        
        try:
            path = Path(file_path)
            if not path.exists():
                error_msg = f"Template file not found: {file_path}"
                logger.error(error_msg)
                result.errors.append(error_msg)
                return result
            
            # Load YAML file
            with open(path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
            
            if not data:
                error_msg = f"Empty or invalid YAML file: {file_path}"
                logger.error(error_msg)
                result.errors.append(error_msg)
                return result
            
            # Extract agents list
            agents_data = data.get('agents', [])
            if not isinstance(agents_data, list):
                error_msg = "YAML file must contain 'agents' key with a list of agent definitions"
                logger.error(error_msg)
                result.errors.append(error_msg)
                return result
            
            logger.info(f"Loading {len(agents_data)} agent templates from {file_path}")
            
            # Process each agent template
            for idx, agent_data in enumerate(agents_data):
                if not isinstance(agent_data, dict):
                    error_msg = f"Agent at index {idx} is not a dictionary"
                    logger.error(error_msg)
                    result.errors.append(error_msg)
                    continue
                
                # Validate and load template
                template_result, warnings = self.validate_template(agent_data)
                
                if template_result:
                    result.templates.append(template_result)
                    result.warnings.extend(warnings)
                    self._templates_cache[template_result.name] = template_result
                    logger.info(f"Successfully loaded template: {template_result.name}")
                else:
                    agent_name = agent_data.get('name', f'<unnamed at index {idx}>')
                    error_msg = f"Failed to validate template: {agent_name}"
                    result.errors.append(error_msg)
            
            logger.info(f"Loaded {len(result.templates)} templates successfully, "
                       f"{len(result.errors)} errors, {len(result.warnings)} warnings")
            
        except yaml.YAMLError as e:
            error_msg = f"Invalid YAML syntax in {file_path}: {str(e)}"
            logger.error(error_msg)
            result.errors.append(error_msg)
        except Exception as e:
            error_msg = f"Unexpected error loading templates from {file_path}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            result.errors.append(error_msg)
        
        return result
    
    def validate_template(self, template_data: dict) -> tuple[Optional[AgentTemplate], List[str]]:
        """
        Validate a single agent template.
        
        Args:
            template_data: Dictionary containing agent template data
            
        Returns:
            Tuple of (AgentTemplate if valid or None, list of warning messages)
        """
        agent_name = template_data.get('name', '<unnamed>')
        warnings = []
        
        try:
            # Check for required fields before Pydantic validation
            required_fields = {'name', 'description', 'system_prompt', 'model'}
            missing_fields = required_fields - set(template_data.keys())
            
            if missing_fields:
                error_msg = f"Template '{agent_name}' missing required fields: {missing_fields}"
                logger.error(error_msg)
                return None, warnings
            
            # Validate with Pydantic
            template = AgentTemplate(**template_data)
            
            # Check for unknown fields and log warnings
            known_fields = set(AgentTemplate.model_fields.keys())
            unknown_fields = set(template_data.keys()) - known_fields
            
            if unknown_fields:
                warning_msg = f"Template '{agent_name}' contains unknown fields: {unknown_fields}"
                logger.warning(warning_msg)
                warnings.append(warning_msg)
            
            # Check for non-existent tools
            if template.tools:
                unknown_tools = set(template.tools) - self.known_tools
                if unknown_tools:
                    warning_msg = f"Template '{agent_name}' references non-existent tools: {unknown_tools}"
                    logger.warning(warning_msg)
                    warnings.append(warning_msg)
            
            return template, warnings
            
        except ValidationError as e:
            error_msg = f"Validation error for template '{agent_name}': {e}"
            logger.error(error_msg)
            return None, warnings
        except Exception as e:
            error_msg = f"Unexpected error validating template '{agent_name}': {str(e)}"
            logger.error(error_msg, exc_info=True)
            return None, warnings
    
    def get_template(self, name: str) -> Optional[AgentTemplate]:
        """
        Get a cached template by name.
        
        Args:
            name: Name of the template
            
        Returns:
            AgentTemplate if found, None otherwise
        """
        return self._templates_cache.get(name)
    
    def list_templates(self) -> List[AgentTemplate]:
        """
        Get all cached templates.
        
        Returns:
            List of all loaded templates
        """
        return list(self._templates_cache.values())
    
    def clear_cache(self):
        """Clear the template cache."""
        self._templates_cache.clear()
        logger.info("Template cache cleared")
    
    def watch_templates(self, file_path: str, callback: Optional[Callable] = None, 
                       debounce_seconds: float = 5.0):
        """
        Start watching a template file for changes and reload automatically.
        
        Args:
            file_path: Path to the YAML file to watch
            callback: Optional callback function to call after reload. 
                     If not provided, will just reload templates.
            debounce_seconds: Minimum time between reloads (default: 5 seconds)
        """
        if self._observer is not None:
            logger.warning("Already watching a file. Stop watching first.")
            return
        
        path = Path(file_path).resolve()
        if not path.exists():
            logger.error(f"Cannot watch non-existent file: {file_path}")
            return
        
        self._watched_file = str(path)
        
        # Define reload function
        def reload_templates():
            logger.info(f"Reloading templates from {path.name}")
            # Clear cache before reloading to avoid accumulation
            self.clear_cache()
            result = self.load_templates(str(path))

            if result.errors:
                logger.error(f"Errors during reload: {result.errors}")
            if result.warnings:
                logger.warning(f"Warnings during reload: {result.warnings}")

            logger.info(f"Reload complete: {len(result.templates)} templates loaded")

            # ALWAYS call user callback after reload (if provided)
            # This ensures callbacks fire after every change
            if callback:
                try:
                    logger.debug(f"Calling user callback after reload")
                    callback()
                    logger.debug(f"User callback completed successfully")
                except Exception as e:
                    logger.error(f"Error in user callback: {e}", exc_info=True)
        
        self._reload_callback = reload_templates
        
        # Set up file watcher
        event_handler = TemplateFileEventHandler(
            file_path=str(path),
            callback=reload_templates,
            debounce_seconds=debounce_seconds
        )
        
        self._observer = Observer()
        # Watch the directory containing the file
        watch_dir = path.parent
        self._observer.schedule(event_handler, str(watch_dir), recursive=False)
        self._observer.start()
        
        logger.info(f"Started watching template file: {path.name} "
                   f"(debounce: {debounce_seconds}s)")
    
    def stop_watching(self):
        """Stop watching the template file."""
        if self._observer is None:
            logger.warning("Not currently watching any file")
            return
        
        self._observer.stop()
        self._observer.join(timeout=5.0)
        self._observer = None
        
        logger.info(f"Stopped watching template file: {Path(self._watched_file).name if self._watched_file else 'unknown'}")
        self._watched_file = None
        self._reload_callback = None
    
    def is_watching(self) -> bool:
        """
        Check if currently watching a file.
        
        Returns:
            True if watching a file, False otherwise
        """
        return self._observer is not None and self._observer.is_alive()
    
    def __del__(self):
        """Cleanup: stop watching when object is destroyed."""
        if self._observer is not None:
            try:
                self.stop_watching()
            except Exception:
                pass  # Ignore errors during cleanup
