"""
Kubernetes API Client for Orchestrator

This module provides integration with Kubernetes API for managing agent pods.
"""

import os
import asyncio
import random
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

try:
    from kubernetes import client, config
    from kubernetes.client.rest import ApiException
    KUBERNETES_AVAILABLE = True
except ImportError:
    KUBERNETES_AVAILABLE = False

from common.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class AgentPod:
    """Represents an agent pod in Kubernetes"""
    name: str
    namespace: str
    template_name: str
    ip: str
    port: int
    status: str  # Running, Pending, Failed, etc.
    ready: bool


class KubernetesClient:
    """Client for interacting with Kubernetes API"""
    
    def __init__(
        self,
        namespace: str = "default",
        agent_label_selector: str = "app=agent-runtime",
        enabled: bool = True
    ):
        """
        Initialize Kubernetes client
        
        Args:
            namespace: Kubernetes namespace to use
            agent_label_selector: Label selector for finding agent pods
            enabled: Whether Kubernetes integration is enabled
        """
        self.namespace = namespace
        self.agent_label_selector = agent_label_selector
        self.enabled = enabled and KUBERNETES_AVAILABLE
        self.core_v1_api: Optional[client.CoreV1Api] = None
        self.apps_v1_api: Optional[client.AppsV1Api] = None
        
        if not KUBERNETES_AVAILABLE:
            logger.warning("Kubernetes client library not available. K8s integration disabled.")
            self.enabled = False
        
        logger.info(f"Kubernetes client initialized (enabled={self.enabled})")
    
    async def initialize(self):
        """Initialize Kubernetes API clients"""
        if not self.enabled:
            logger.info("Kubernetes integration disabled, skipping initialization")
            return
        
        try:
            # Try to load in-cluster config first (when running in K8s)
            try:
                config.load_incluster_config()
                logger.info("Loaded in-cluster Kubernetes config")
            except config.ConfigException:
                # Fall back to kubeconfig (for local development)
                config.load_kube_config()
                logger.info("Loaded kubeconfig")
            
            # Create API clients
            self.core_v1_api = client.CoreV1Api()
            self.apps_v1_api = client.AppsV1Api()
            
            logger.info("Kubernetes API clients initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize Kubernetes client: {e}")
            self.enabled = False
            raise
    
    async def list_agent_pods(
        self,
        template_name: Optional[str] = None
    ) -> List[AgentPod]:
        """
        List all agent pods in the namespace
        
        Args:
            template_name: Optional filter by template name
            
        Returns:
            List of AgentPod objects
        """
        if not self.enabled or not self.core_v1_api:
            return []
        
        try:
            # Build label selector
            label_selector = self.agent_label_selector
            if template_name:
                label_selector += f",template={template_name}"
            
            # List pods
            pods = self.core_v1_api.list_namespaced_pod(
                namespace=self.namespace,
                label_selector=label_selector
            )
            
            agent_pods = []
            for pod in pods.items:
                # Extract template name from labels
                template = pod.metadata.labels.get("template", "unknown")
                
                # Get pod status
                phase = pod.status.phase
                ready = False
                if pod.status.conditions:
                    for condition in pod.status.conditions:
                        if condition.type == "Ready":
                            ready = condition.status == "True"
                            break
                
                # Get pod IP
                pod_ip = pod.status.pod_ip or ""
                
                agent_pod = AgentPod(
                    name=pod.metadata.name,
                    namespace=pod.metadata.namespace,
                    template_name=template,
                    ip=pod_ip,
                    port=8000,  # Default agent runtime port
                    status=phase,
                    ready=ready
                )
                
                agent_pods.append(agent_pod)
            
            logger.debug(f"Found {len(agent_pods)} agent pods")
            return agent_pods
            
        except ApiException as e:
            logger.error(f"Failed to list agent pods: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error listing agent pods: {e}")
            return []
    
    async def find_available_pod(
        self,
        template_name: str
    ) -> Optional[AgentPod]:
        """
        Find an available pod for the specified template
        
        Args:
            template_name: Name of the agent template
            
        Returns:
            AgentPod if found, None otherwise
        """
        pods = await self.list_agent_pods(template_name=template_name)
        
        # Filter for ready pods
        ready_pods = [p for p in pods if p.ready and p.status == "Running"]
        
        if not ready_pods:
            logger.warning(f"No ready pods found for template: {template_name}")
            return None
        
        # Simple load balancing: random selection
        selected_pod = random.choice(ready_pods)
        logger.debug(f"Selected pod {selected_pod.name} for template {template_name}")
        
        return selected_pod
    
    async def get_pod_url(self, pod: AgentPod) -> str:
        """
        Get the URL for accessing a pod
        
        Args:
            pod: AgentPod object
            
        Returns:
            URL string
        """
        # In Kubernetes, we can use the pod IP directly
        # Or use service DNS if available
        return f"http://{pod.ip}:{pod.port}"
    
    async def scale_deployment(
        self,
        deployment_name: str,
        replicas: int
    ) -> bool:
        """
        Scale a deployment to the specified number of replicas
        
        Args:
            deployment_name: Name of the deployment
            replicas: Desired number of replicas
            
        Returns:
            True if successful, False otherwise
        """
        if not self.enabled or not self.apps_v1_api:
            logger.warning("Kubernetes integration disabled, cannot scale deployment")
            return False
        
        try:
            # Get current deployment
            deployment = self.apps_v1_api.read_namespaced_deployment(
                name=deployment_name,
                namespace=self.namespace
            )
            
            # Update replicas
            deployment.spec.replicas = replicas
            
            # Patch deployment
            self.apps_v1_api.patch_namespaced_deployment(
                name=deployment_name,
                namespace=self.namespace,
                body=deployment
            )
            
            logger.info(f"Scaled deployment {deployment_name} to {replicas} replicas")
            return True
            
        except ApiException as e:
            logger.error(f"Failed to scale deployment {deployment_name}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error scaling deployment: {e}")
            return False
    
    async def get_deployment_info(
        self,
        deployment_name: str
    ) -> Optional[Dict[str, Any]]:
        """
        Get information about a deployment
        
        Args:
            deployment_name: Name of the deployment
            
        Returns:
            Dictionary with deployment info, or None if not found
        """
        if not self.enabled or not self.apps_v1_api:
            return None
        
        try:
            deployment = self.apps_v1_api.read_namespaced_deployment(
                name=deployment_name,
                namespace=self.namespace
            )
            
            return {
                "name": deployment.metadata.name,
                "namespace": deployment.metadata.namespace,
                "replicas": deployment.spec.replicas,
                "available_replicas": deployment.status.available_replicas or 0,
                "ready_replicas": deployment.status.ready_replicas or 0,
                "updated_replicas": deployment.status.updated_replicas or 0
            }
            
        except ApiException as e:
            logger.error(f"Failed to get deployment info for {deployment_name}: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error getting deployment info: {e}")
            return None
    
    async def discover_services(
        self,
        label_selector: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Discover services in the namespace using service discovery
        
        Args:
            label_selector: Optional label selector for filtering services
            
        Returns:
            List of service information dictionaries
        """
        if not self.enabled or not self.core_v1_api:
            return []
        
        try:
            # List services
            services = self.core_v1_api.list_namespaced_service(
                namespace=self.namespace,
                label_selector=label_selector or self.agent_label_selector
            )
            
            service_list = []
            for svc in services.items:
                service_info = {
                    "name": svc.metadata.name,
                    "namespace": svc.metadata.namespace,
                    "cluster_ip": svc.spec.cluster_ip,
                    "type": svc.spec.type,
                    "ports": [
                        {
                            "name": port.name,
                            "port": port.port,
                            "target_port": port.target_port,
                            "protocol": port.protocol
                        }
                        for port in svc.spec.ports
                    ],
                    "labels": svc.metadata.labels or {},
                    "dns_name": f"{svc.metadata.name}.{svc.metadata.namespace}.svc.cluster.local"
                }
                service_list.append(service_info)
            
            logger.debug(f"Discovered {len(service_list)} services")
            return service_list
            
        except ApiException as e:
            logger.error(f"Failed to discover services: {e}")
            return []
        except Exception as e:
            logger.error(f"Unexpected error discovering services: {e}")
            return []
    
    async def get_service_url(
        self,
        service_name: str,
        port: int = 8000
    ) -> Optional[str]:
        """
        Get the URL for accessing a service using Kubernetes DNS
        
        Args:
            service_name: Name of the service
            port: Service port
            
        Returns:
            Service URL string, or None if not found
        """
        if not self.enabled:
            return None
        
        try:
            # Check if service exists
            service = self.core_v1_api.read_namespaced_service(
                name=service_name,
                namespace=self.namespace
            )
            
            # Use Kubernetes DNS for service discovery
            dns_name = f"{service_name}.{self.namespace}.svc.cluster.local"
            url = f"http://{dns_name}:{port}"
            
            logger.debug(f"Service URL for {service_name}: {url}")
            return url
            
        except ApiException as e:
            logger.warning(f"Service {service_name} not found: {e}")
            return None
        except Exception as e:
            logger.error(f"Unexpected error getting service URL: {e}")
            return None
    
    async def watch_pod_events(
        self,
        callback: callable,
        label_selector: Optional[str] = None
    ):
        """
        Watch for pod events (scaling, failures, etc.)
        
        Args:
            callback: Async function to call on pod events
            label_selector: Optional label selector for filtering pods
        """
        if not self.enabled or not self.core_v1_api:
            logger.warning("Kubernetes integration disabled, cannot watch pod events")
            return
        
        try:
            from kubernetes import watch
            
            w = watch.Watch()
            selector = label_selector or self.agent_label_selector
            
            logger.info(f"Starting pod event watcher with selector: {selector}")
            
            for event in w.stream(
                self.core_v1_api.list_namespaced_pod,
                namespace=self.namespace,
                label_selector=selector
            ):
                event_type = event['type']  # ADDED, MODIFIED, DELETED
                pod = event['object']
                
                pod_info = {
                    "type": event_type,
                    "name": pod.metadata.name,
                    "namespace": pod.metadata.namespace,
                    "phase": pod.status.phase,
                    "template": pod.metadata.labels.get("template", "unknown")
                }
                
                logger.info(f"Pod event: {event_type} - {pod_info['name']}")
                
                # Call callback
                await callback(pod_info)
                
        except Exception as e:
            logger.error(f"Error watching pod events: {e}")
            raise
