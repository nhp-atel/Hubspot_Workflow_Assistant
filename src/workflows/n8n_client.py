"""n8n API client for workflow deployment and management."""

import httpx
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from ..utils.config import get_settings
from ..utils.logging import LoggerMixin


class N8nClient(LoggerMixin):
    """Client for interacting with n8n API."""
    
    def __init__(self, base_url: Optional[str] = None, api_key: Optional[str] = None):
        """Initialize n8n client.
        
        Args:
            base_url: n8n instance URL (defaults to config)
            api_key: API key for authentication (defaults to config)
        """
        settings = get_settings()
        self.base_url = (base_url or settings.n8n_base_url).rstrip('/')
        self.api_key = api_key or settings.n8n_api_key
        
        # Configure HTTP client
        headers = {}
        if self.api_key:
            headers["X-N8N-API-KEY"] = self.api_key
        
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=30.0
        )
        
        self.logger.info("N8n client initialized", base_url=self.base_url)
    
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.client.aclose()
    
    async def test_connection(self) -> bool:
        """Test connection to n8n instance."""
        try:
            response = await self.client.get("/api/v1/workflows")
            return response.status_code == 200
        except Exception as e:
            self.logger.error("Connection test failed", error=str(e))
            return False
    
    async def get_workflows(self) -> List[Dict[str, Any]]:
        """Get all workflows from n8n instance."""
        try:
            response = await self.client.get("/api/v1/workflows")
            response.raise_for_status()
            
            data = response.json()
            workflows = data.get("data", [])
            
            self.logger.info("Retrieved workflows", count=len(workflows))
            return workflows
            
        except Exception as e:
            self.logger.error("Failed to get workflows", error=str(e))
            raise
    
    async def get_workflow(self, workflow_id: str) -> Optional[Dict[str, Any]]:
        """Get specific workflow by ID."""
        try:
            response = await self.client.get(f"/api/v1/workflows/{workflow_id}")
            response.raise_for_status()
            
            return response.json().get("data")
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise
        except Exception as e:
            self.logger.error("Failed to get workflow", workflow_id=workflow_id, error=str(e))
            raise
    
    async def create_workflow(self, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create new workflow in n8n."""
        try:
            # Ensure required fields
            if "name" not in workflow_data:
                raise ValueError("Workflow name is required")
            
            if "nodes" not in workflow_data:
                workflow_data["nodes"] = []
            
            if "connections" not in workflow_data:
                workflow_data["connections"] = {}
            
            # Add metadata
            workflow_data.update({
                "active": False,  # Start inactive for safety
                "createdAt": datetime.utcnow().isoformat(),
                "updatedAt": datetime.utcnow().isoformat()
            })
            
            response = await self.client.post("/api/v1/workflows", json=workflow_data)
            response.raise_for_status()
            
            created_workflow = response.json().get("data")
            
            self.logger.info("Workflow created successfully", 
                           workflow_id=created_workflow.get("id"),
                           name=workflow_data["name"])
            
            return created_workflow
            
        except Exception as e:
            self.logger.error("Failed to create workflow", 
                            name=workflow_data.get("name"), 
                            error=str(e))
            raise
    
    async def update_workflow(self, workflow_id: str, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update existing workflow."""
        try:
            # Add update timestamp
            workflow_data["updatedAt"] = datetime.utcnow().isoformat()
            
            response = await self.client.put(f"/api/v1/workflows/{workflow_id}", json=workflow_data)
            response.raise_for_status()
            
            updated_workflow = response.json().get("data")
            
            self.logger.info("Workflow updated successfully", workflow_id=workflow_id)
            return updated_workflow
            
        except Exception as e:
            self.logger.error("Failed to update workflow", workflow_id=workflow_id, error=str(e))
            raise
    
    async def delete_workflow(self, workflow_id: str) -> bool:
        """Delete workflow from n8n."""
        try:
            response = await self.client.delete(f"/api/v1/workflows/{workflow_id}")
            response.raise_for_status()
            
            self.logger.info("Workflow deleted successfully", workflow_id=workflow_id)
            return True
            
        except Exception as e:
            self.logger.error("Failed to delete workflow", workflow_id=workflow_id, error=str(e))
            return False
    
    async def activate_workflow(self, workflow_id: str) -> bool:
        """Activate a workflow."""
        try:
            response = await self.client.post(f"/api/v1/workflows/{workflow_id}/activate")
            response.raise_for_status()
            
            self.logger.info("Workflow activated", workflow_id=workflow_id)
            return True
            
        except Exception as e:
            self.logger.error("Failed to activate workflow", workflow_id=workflow_id, error=str(e))
            return False
    
    async def deactivate_workflow(self, workflow_id: str) -> bool:
        """Deactivate a workflow."""
        try:
            response = await self.client.post(f"/api/v1/workflows/{workflow_id}/deactivate")
            response.raise_for_status()
            
            self.logger.info("Workflow deactivated", workflow_id=workflow_id)
            return True
            
        except Exception as e:
            self.logger.error("Failed to deactivate workflow", workflow_id=workflow_id, error=str(e))
            return False
    
    async def execute_workflow(self, workflow_id: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute a workflow manually."""
        try:
            payload = {"data": data} if data else {}
            
            response = await self.client.post(f"/api/v1/workflows/{workflow_id}/execute", json=payload)
            response.raise_for_status()
            
            execution_result = response.json().get("data")
            
            self.logger.info("Workflow executed", workflow_id=workflow_id)
            return execution_result
            
        except Exception as e:
            self.logger.error("Failed to execute workflow", workflow_id=workflow_id, error=str(e))
            raise
    
    async def get_executions(self, workflow_id: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """Get workflow executions."""
        try:
            params = {"limit": limit}
            if workflow_id:
                params["workflowId"] = workflow_id
            
            response = await self.client.get("/api/v1/executions", params=params)
            response.raise_for_status()
            
            executions = response.json().get("data", [])
            return executions
            
        except Exception as e:
            self.logger.error("Failed to get executions", error=str(e))
            raise
    
    async def get_execution_data(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed execution data."""
        try:
            response = await self.client.get(f"/api/v1/executions/{execution_id}")
            response.raise_for_status()
            
            return response.json().get("data")
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise
        except Exception as e:
            self.logger.error("Failed to get execution data", execution_id=execution_id, error=str(e))
            raise
    
    async def get_credentials(self) -> List[Dict[str, Any]]:
        """Get available credentials."""
        try:
            response = await self.client.get("/api/v1/credentials")
            response.raise_for_status()
            
            return response.json().get("data", [])
            
        except Exception as e:
            self.logger.error("Failed to get credentials", error=str(e))
            raise
    
    async def create_credential(self, credential_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create new credential."""
        try:
            response = await self.client.post("/api/v1/credentials", json=credential_data)
            response.raise_for_status()
            
            created_credential = response.json().get("data")
            
            self.logger.info("Credential created", 
                           credential_id=created_credential.get("id"),
                           type=credential_data.get("type"))
            
            return created_credential
            
        except Exception as e:
            self.logger.error("Failed to create credential", error=str(e))
            raise
    
    async def validate_workflow(self, workflow_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate workflow structure before deployment."""
        
        validation_result = {
            "is_valid": True,
            "errors": [],
            "warnings": []
        }
        
        # Check required fields
        if not workflow_data.get("name"):
            validation_result["errors"].append("Workflow name is required")
            validation_result["is_valid"] = False
        
        if not workflow_data.get("nodes"):
            validation_result["errors"].append("Workflow must have at least one node")
            validation_result["is_valid"] = False
        
        # Validate nodes
        nodes = workflow_data.get("nodes", [])
        node_names = set()
        
        for node in nodes:
            # Check for duplicate node names
            name = node.get("name")
            if name in node_names:
                validation_result["errors"].append(f"Duplicate node name: {name}")
                validation_result["is_valid"] = False
            node_names.add(name)
            
            # Check required node fields
            if not node.get("type"):
                validation_result["errors"].append(f"Node {name} missing type")
                validation_result["is_valid"] = False
        
        # Validate connections
        connections = workflow_data.get("connections", {})
        for source_node, connections_data in connections.items():
            if source_node not in node_names:
                validation_result["errors"].append(f"Connection references unknown node: {source_node}")
                validation_result["is_valid"] = False
        
        return validation_result