"""
Tests for structured logging configuration with sensitive data filtering
"""

import logging
import json
import io
from src.common.logging_config import (
    setup_logging,
    get_logger,
    SensitiveDataFilter,
    JSONFormatter,
    LogContext
)


def test_sensitive_data_filter_api_keys():
    """Test that API keys are filtered from logs"""
    filter_obj = SensitiveDataFilter()
    
    # Create a log record with API key
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="Using api_key=sk-1234567890abcdefghij",
        args=(),
        exc_info=None
    )
    
    # Apply filter
    filter_obj.filter(record)
    
    # Check that API key is redacted
    assert "sk-1234567890abcdefghij" not in record.msg
    assert "***REDACTED***" in record.msg


def test_sensitive_data_filter_passwords():
    """Test that passwords are filtered from logs"""
    filter_obj = SensitiveDataFilter()
    
    # Create a log record with password
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="Connecting with password=mysecretpass123",
        args=(),
        exc_info=None
    )
    
    # Apply filter
    filter_obj.filter(record)
    
    # Check that password is redacted
    assert "mysecretpass123" not in record.msg
    assert "***REDACTED***" in record.msg


def test_sensitive_data_filter_tokens():
    """Test that tokens are filtered from logs"""
    filter_obj = SensitiveDataFilter()
    
    # Create a log record with token
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
        args=(),
        exc_info=None
    )
    
    # Apply filter
    filter_obj.filter(record)
    
    # Check that token is redacted
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in record.msg
    assert "***REDACTED***" in record.msg


def test_sensitive_data_filter_connection_strings():
    """Test that connection string passwords are filtered"""
    filter_obj = SensitiveDataFilter()
    
    # Create a log record with connection string
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="Connecting to postgresql://user:secretpass@localhost:5432/db",
        args=(),
        exc_info=None
    )
    
    # Apply filter
    filter_obj.filter(record)
    
    # Check that password in connection string is redacted
    assert "secretpass" not in record.msg
    assert "***REDACTED***" in record.msg


def test_json_formatter():
    """Test that JSON formatter produces valid JSON"""
    formatter = JSONFormatter()
    
    # Create a log record
    record = logging.LogRecord(
        name="test.module",
        level=logging.INFO,
        pathname="/path/to/test.py",
        lineno=42,
        msg="Test message",
        args=(),
        exc_info=None,
        func="test_function"
    )
    
    # Format the record
    formatted = formatter.format(record)
    
    # Parse as JSON
    log_data = json.loads(formatted)
    
    # Verify structure
    assert "timestamp" in log_data
    assert log_data["level"] == "INFO"
    assert log_data["logger"] == "test.module"
    assert log_data["message"] == "Test message"
    assert "location" in log_data
    assert log_data["location"]["line"] == 42
    assert log_data["location"]["function"] == "test_function"


def test_setup_logging_creates_logger():
    """Test that setup_logging creates a properly configured logger"""
    logger = setup_logging("test-service", log_level="DEBUG", json_format=False)
    
    assert logger is not None
    assert logger.name == "test-service"
    assert logger.level == logging.DEBUG
    assert len(logger.handlers) > 0


def test_get_logger():
    """Test that get_logger returns a logger instance"""
    logger = get_logger("test.module")
    
    assert logger is not None
    assert isinstance(logger, logging.Logger)


def test_log_context():
    """Test that LogContext adds extra fields to logs"""
    # Setup a logger with string stream handler
    logger = logging.getLogger("test-context")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JSONFormatter())
    logger.addHandler(handler)
    
    # Log with context
    with LogContext(logger, request_id="req-123", agent_id="agent-456"):
        logger.info("Test message with context")
    
    # Get the log output
    log_output = stream.getvalue()
    
    # Parse as JSON
    log_data = json.loads(log_output.strip())
    
    # Verify extra fields are present
    assert log_data["request_id"] == "req-123"
    assert log_data["agent_id"] == "agent-456"


def test_multiple_sensitive_patterns():
    """Test filtering multiple sensitive patterns in one message"""
    filter_obj = SensitiveDataFilter()
    
    # Create a log record with multiple sensitive data (using realistic lengths)
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="Config: api_key=sk-abc12345, password=secret, token=xyz789token",
        args=(),
        exc_info=None
    )
    
    # Apply filter
    filter_obj.filter(record)
    
    # Check that all sensitive data is redacted
    assert "sk-abc12345" not in record.msg
    assert "secret" not in record.msg
    assert "xyz789token" not in record.msg
    assert record.msg.count("***REDACTED***") == 3


def test_non_sensitive_data_preserved():
    """Test that non-sensitive data is not filtered"""
    filter_obj = SensitiveDataFilter()
    
    # Create a log record with normal data
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="Processing task_id=12345 for user=john_doe",
        args=(),
        exc_info=None
    )
    
    original_msg = record.msg
    
    # Apply filter
    filter_obj.filter(record)
    
    # Check that message is unchanged
    assert record.msg == original_msg
    assert "12345" in record.msg
    assert "john_doe" in record.msg


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
