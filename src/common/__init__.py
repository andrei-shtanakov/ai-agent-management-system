"""Common utilities and shared components for AI Agent Management System."""

import os

# Smart MessageBroker selection based on configuration
# If MESSAGE_BROKER_TYPE=redis or RabbitMQ is not available, use Redis
message_broker_type = os.getenv("MESSAGE_BROKER_TYPE", "auto")

if message_broker_type == "redis":
    from .redis_message_broker import RedisMessageBroker as MessageBroker
elif message_broker_type == "rabbitmq":
    from .message_broker import MessageBroker
else:
    # Auto-detect: prefer Redis if REDIS_HOST is set and RABBITMQ_HOST is not
    redis_host = os.getenv("REDIS_HOST")
    rabbitmq_host = os.getenv("RABBITMQ_HOST")

    if redis_host and not rabbitmq_host:
        # Use Redis if only Redis is configured
        from .redis_message_broker import RedisMessageBroker as MessageBroker
    else:
        # Default to RabbitMQ for backward compatibility
        from .message_broker import MessageBroker

__all__ = ["MessageBroker"]
