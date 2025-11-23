"""
HTTP Client for Agent Pods

This module provides HTTP client functionality for communicating with agent pods.
"""

import asyncio
from typing import Dict, Any, Optional
from datetime import datetime
import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type
)

from common.logging_config import get_logger

logger = get_logger(__name__)


class AgentHTTPClient:
    """HTTP client for communicating with agent pods"""
    
    def __init__(
        self,
        timeout_seconds: int = 300,
        max_retries: int = 3,
        retry_delay: float = 1.0
    ):
        """
        Initialize HTTP client
        
        Args:
            timeout_seconds: Default timeout for requests
            max_retries: Maximum number of retry attempts
            retry_delay: Initial delay between retries (exponential backoff)
        """
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        
        # Create HTTP client with connection pooling
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            limits=httpx.Limits(
                max_keepalive_connections=20,
                max_connections=100
            )
        )
        
        logger.info("Agent HTTP client initialized")
    
    async def close(self):
        """Close the HTTP client"""
        await self.client.aclose()
        logger.info("Agent HTTP client closed")
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((httpx.ConnectError, httpx.TimeoutException)),
        reraise=True
    )
    async def execute_task(
        self,
        pod_url: str,
        task_id: str,
        input_data: Dict[str, Any],
        timeout_seconds: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Execute a task on an agent pod
        
        Args:
            pod_url: Base URL of the agent pod
            task_id: Unique task identifier
            input_data: Task input data
            timeout_seconds: Optional timeout override
            
        Returns:
            Task execution result
            
        Raises:
            httpx.HTTPError: If request fails
            asyncio.TimeoutError: If request times out
        """
        timeout = timeout_seconds or self.timeout_seconds
        
        logger.info(f"Executing task {task_id} on pod {pod_url}")
        
        try:
            # Prepare request
            request_data = {
                "task_id": task_id,
                "input_data": input_data,
                "timeout_seconds": timeout
            }
            
            # Send request with timeout
            response = await asyncio.wait_for(
                self.client.post(
                    f"{pod_url}/execute",
                    json=request_data
                ),
                timeout=timeout + 5  # Add buffer to HTTP timeout
            )
            
            response.raise_for_status()
            result = response.json()
            
            logger.info(f"Task {task_id} completed with status: {result.get('status')}")
            return result
            
        except asyncio.TimeoutError:
            logger.error(f"Task {task_id} timed out after {timeout}s")
            raise
        except httpx.HTTPStatusError as e:
            logger.error(f"Task {task_id} failed with HTTP {e.response.status_code}: {e.response.text}")
            raise
        except httpx.ConnectError as e:
            logger.error(f"Failed to connect to pod {pod_url}: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error executing task {task_id}: {e}")
            raise
    
    async def health_check(self, pod_url: str) -> bool:
        """
        Check health of an agent pod
        
        Args:
            pod_url: Base URL of the agent pod
            
        Returns:
            True if healthy, False otherwise
        """
        try:
            response = await self.client.get(
                f"{pod_url}/health",
                timeout=5.0
            )
            response.raise_for_status()
            
            health_data = response.json()
            is_healthy = health_data.get("status") == "healthy"
            
            logger.debug(f"Pod {pod_url} health check: {is_healthy}")
            return is_healthy
            
        except Exception as e:
            logger.warning(f"Health check failed for pod {pod_url}: {e}")
            return False
    
    async def get_template_info(self, pod_url: str) -> Optional[Dict[str, Any]]:
        """
        Get template information from an agent pod
        
        Args:
            pod_url: Base URL of the agent pod
            
        Returns:
            Template information dict, or None if failed
        """
        try:
            response = await self.client.get(
                f"{pod_url}/template",
                timeout=5.0
            )
            response.raise_for_status()
            
            template_info = response.json()
            logger.debug(f"Got template info from pod {pod_url}: {template_info.get('name')}")
            
            return template_info
            
        except Exception as e:
            logger.warning(f"Failed to get template info from pod {pod_url}: {e}")
            return None
    
    async def execute_task_with_retry(
        self,
        pod_url: str,
        task_id: str,
        input_data: Dict[str, Any],
        timeout_seconds: Optional[int] = None,
        max_retries: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Execute a task with automatic retry on failure
        
        Args:
            pod_url: Base URL of the agent pod
            task_id: Unique task identifier
            input_data: Task input data
            timeout_seconds: Optional timeout override
            max_retries: Optional max retries override
            
        Returns:
            Task execution result
            
        Raises:
            Exception: If all retries fail
        """
        retries = max_retries or self.max_retries
        last_error = None
        
        for attempt in range(retries):
            try:
                result = await self.execute_task(
                    pod_url=pod_url,
                    task_id=task_id,
                    input_data=input_data,
                    timeout_seconds=timeout_seconds
                )
                return result
                
            except (httpx.ConnectError, httpx.TimeoutException) as e:
                last_error = e
                if attempt < retries - 1:
                    delay = self.retry_delay * (2 ** attempt)
                    logger.warning(
                        f"Task {task_id} attempt {attempt + 1} failed, "
                        f"retrying in {delay}s: {e}"
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"Task {task_id} failed after {retries} attempts")
                    raise
            except Exception as e:
                # Don't retry on other errors
                logger.error(f"Task {task_id} failed with non-retryable error: {e}")
                raise
        
        # Should not reach here, but just in case
        raise last_error or Exception("Task execution failed")
    
    async def execute_concurrent_tasks(
        self,
        tasks: list[tuple[str, str, Dict[str, Any]]],
        timeout_seconds: Optional[int] = None
    ) -> list[Dict[str, Any]]:
        """
        Execute multiple tasks concurrently
        
        Args:
            tasks: List of (pod_url, task_id, input_data) tuples
            timeout_seconds: Optional timeout override
            
        Returns:
            List of task results
        """
        logger.info(f"Executing {len(tasks)} tasks concurrently")
        
        # Create tasks
        coroutines = [
            self.execute_task(pod_url, task_id, input_data, timeout_seconds)
            for pod_url, task_id, input_data in tasks
        ]
        
        # Execute concurrently
        results = await asyncio.gather(*coroutines, return_exceptions=True)
        
        # Process results
        successful = sum(1 for r in results if not isinstance(r, Exception))
        failed = len(results) - successful
        
        logger.info(f"Concurrent execution complete: {successful} succeeded, {failed} failed")
        
        return results
