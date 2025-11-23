"""
Structured logging configuration with sensitive data filtering.

This module provides a centralized logging configuration for all services
with JSON formatting and automatic filtering of sensitive information.
"""

import logging
import json
import re
from typing import Any, Dict
from datetime import datetime, timezone


class SensitiveDataFilter(logging.Filter):
    """Filter that removes sensitive data from log records."""
    
    # Patterns for sensitive data
    SENSITIVE_PATTERNS = [
        # API Keys (minimum 8 characters to catch test keys)
        (re.compile(r'(api[_-]?key["\s:=]+)([a-zA-Z0-9_\-]{8,})', re.IGNORECASE), r'\1***REDACTED***'),
        (re.compile(r'(anthropic[_-]?api[_-]?key["\s:=]+)([a-zA-Z0-9_\-]{8,})', re.IGNORECASE), r'\1***REDACTED***'),
        (re.compile(r'(openai[_-]?api[_-]?key["\s:=]+)([a-zA-Z0-9_\-]{8,})', re.IGNORECASE), r'\1***REDACTED***'),
        
        # Passwords
        (re.compile(r'(password["\s:=]+)([^\s,}"\']+)', re.IGNORECASE), r'\1***REDACTED***'),
        (re.compile(r'(passwd["\s:=]+)([^\s,}"\']+)', re.IGNORECASE), r'\1***REDACTED***'),
        (re.compile(r'(pwd["\s:=]+)([^\s,}"\']+)', re.IGNORECASE), r'\1***REDACTED***'),
        
        # Tokens (minimum 8 characters)
        (re.compile(r'(token["\s:=]+)([a-zA-Z0-9_\-\.]{8,})', re.IGNORECASE), r'\1***REDACTED***'),
        (re.compile(r'(bearer["\s:=]+)([a-zA-Z0-9_\-\.]{8,})', re.IGNORECASE), r'\1***REDACTED***'),
        (re.compile(r'(authorization["\s:=]+bearer\s+)([a-zA-Z0-9_\-\.]{8,})', re.IGNORECASE), r'\1***REDACTED***'),
        
        # Connection strings with passwords
        (re.compile(r'(://[^:]+:)([^@]+)(@)', re.IGNORECASE), r'\1***REDACTED***\3'),
        
        # Secret keys (minimum 8 characters)
        (re.compile(r'(secret[_-]?key["\s:=]+)([a-zA-Z0-9_\-]{8,})', re.IGNORECASE), r'\1***REDACTED***'),
        (re.compile(r'(private[_-]?key["\s:=]+)([a-zA-Z0-9_\-]{8,})', re.IGNORECASE), r'\1***REDACTED***'),
    ]
    
    def filter(self, record: logging.LogRecord) -> bool:
        """Filter sensitive data from log record."""
        # Filter message
        if hasattr(record, 'msg') and isinstance(record.msg, str):
            record.msg = self._redact_sensitive_data(record.msg)
        
        # Filter args
        if hasattr(record, 'args') and record.args:
            if isinstance(record.args, dict):
                record.args = {k: self._redact_value(v) for k, v in record.args.items()}
            elif isinstance(record.args, (list, tuple)):
                record.args = tuple(self._redact_value(arg) for arg in record.args)
        
        return True
    
    def _redact_sensitive_data(self, text: str) -> str:
        """Redact sensitive data from text using patterns."""
        for pattern, replacement in self.SENSITIVE_PATTERNS:
            text = pattern.sub(replacement, text)
        return text
    
    def _redact_value(self, value: Any) -> Any:
        """Redact sensitive data from a value."""
        if isinstance(value, str):
            return self._redact_sensitive_data(value)
        elif isinstance(value, dict):
            return {k: self._redact_value(v) for k, v in value.items()}
        elif isinstance(value, (list, tuple)):
            return type(value)(self._redact_value(item) for item in value)
        return value


class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data: Dict[str, Any] = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
        }
        
        # Add exception info if present
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, 'service'):
            log_data['service'] = record.service
        if hasattr(record, 'request_id'):
            log_data['request_id'] = record.request_id
        if hasattr(record, 'agent_id'):
            log_data['agent_id'] = record.agent_id
        if hasattr(record, 'task_id'):
            log_data['task_id'] = record.task_id
        
        # Add file location
        log_data['location'] = {
            'file': record.pathname,
            'line': record.lineno,
            'function': record.funcName,
        }
        
        return json.dumps(log_data)


def setup_logging(
    service_name: str,
    log_level: str = "INFO",
    json_format: bool = True
) -> logging.Logger:
    """
    Setup logging configuration for a service.
    
    Args:
        service_name: Name of the service (e.g., "orchestrator", "api-gateway")
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        json_format: Whether to use JSON formatting (default: True)
    
    Returns:
        Configured logger instance
    """
    # Get or create logger
    logger = logging.getLogger(service_name)
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # Create console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, log_level.upper()))
    
    # Set formatter
    if json_format:
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    console_handler.setFormatter(formatter)
    
    # Add sensitive data filter
    sensitive_filter = SensitiveDataFilter()
    console_handler.addFilter(sensitive_filter)
    
    # Add handler to logger
    logger.addHandler(console_handler)
    
    # Prevent propagation to root logger
    logger.propagate = False
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the configured settings.
    
    Args:
        name: Logger name (typically __name__)
    
    Returns:
        Logger instance
    """
    return logging.getLogger(name)


# Context manager for adding extra fields to logs
class LogContext:
    """Context manager for adding extra fields to log records."""
    
    def __init__(self, logger: logging.Logger, **kwargs):
        self.logger = logger
        self.extra = kwargs
        self.old_factory = None
    
    def __enter__(self):
        self.old_factory = logging.getLogRecordFactory()
        
        def record_factory(*args, **kwargs):
            record = self.old_factory(*args, **kwargs)
            for key, value in self.extra.items():
                setattr(record, key, value)
            return record
        
        logging.setLogRecordFactory(record_factory)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        logging.setLogRecordFactory(self.old_factory)
