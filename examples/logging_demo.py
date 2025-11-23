"""
Demo script showing structured logging with sensitive data filtering
"""

import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from common.logging_config import setup_logging, get_logger, LogContext

# Setup logging for demo
logger = setup_logging("demo-service", log_level="INFO", json_format=True)

def main():
    """Demonstrate logging features"""
    
    print("=" * 60)
    print("Structured Logging Demo")
    print("=" * 60)
    print()
    
    # Basic logging
    print("1. Basic logging:")
    logger.info("Service started successfully")
    logger.warning("This is a warning message")
    print()
    
    # Logging with sensitive data (will be filtered)
    print("2. Sensitive data filtering:")
    logger.info("Connecting with api_key=sk-1234567890abcdefghij")
    logger.info("Database password=mysecretpassword123")
    logger.info("Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9")
    logger.info("Connection string: postgresql://user:secretpass@localhost:5432/db")
    print()
    
    # Logging with context
    print("3. Logging with context (adds extra fields):")
    with LogContext(logger, request_id="req-12345", agent_id="agent-abc"):
        logger.info("Processing task")
        logger.info("Task completed")
    print()
    
    # Normal data (not filtered)
    print("4. Normal data (not filtered):")
    logger.info("Processing task_id=12345 for user=john_doe")
    logger.info("Agent status: active, tasks_completed=42")
    print()
    
    # Error logging
    print("5. Error logging:")
    try:
        raise ValueError("Something went wrong")
    except Exception as e:
        logger.error(f"Error occurred: {e}", exc_info=True)
    print()
    
    print("=" * 60)
    print("Demo complete!")
    print("=" * 60)
    print()
    print("Note: In production, set LOG_FORMAT=json for structured JSON logs")
    print("      Set LOG_LEVEL=DEBUG for more verbose logging")


if __name__ == "__main__":
    main()
