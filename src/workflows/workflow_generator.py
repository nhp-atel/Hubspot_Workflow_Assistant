"""Workflow generator for creating n8n workflows from specifications."""

import json
import copy
from typing import Dict, Any, List, Optional
from datetime import datetime
from .template_manager import TemplateManager
from .n8n_client import N8nClient
from ..core import MCPContext, WorkflowDefinition
from ..utils.logging import LoggerMixin


class WorkflowGenerator(LoggerMixin):
    """Generator for creating n8n workflows from MCP context and specifications."""
    
    def __init__(self, template_manager: Optional[TemplateManager] = None, n8n_client: Optional[N8nClient] = None):
        """Initialize workflow generator.
        
        Args:
            template_manager: Template manager instance
            n8n_client: n8n API client instance
        """
        self.template_manager = template_manager or TemplateManager()
        self.n8n_client = n8n_client
        
        self.logger.info("Workflow generator initialized")
    
    async def generate_workflows(self, context: MCPContext) -> List[WorkflowDefinition]:
        """Generate n8n workflows from MCP context."""
        
        self.logger.info("Starting workflow generation", context_id=context.context_id)
        
        generated_workflows = []
        
        try:
            # Get workflow specifications from context
            specifications = context.workspace.intermediate_data.get("workflow_specifications", [])
            template_recommendations = context.workspace.intermediate_data.get("template_recommendations", [])
            
            if not specifications and not template_recommendations:
                raise ValueError("No workflow specifications or template recommendations found")
            
            # Generate workflows from specifications
            if specifications:
                spec_workflows = await self._generate_from_specifications(context, specifications)
                generated_workflows.extend(spec_workflows)
            
            # Generate workflows from template recommendations
            if template_recommendations:
                template_workflows = await self._generate_from_templates(context, template_recommendations)
                generated_workflows.extend(template_workflows)
            
            # Update context with generated workflows
            for workflow in generated_workflows:
                context.add_workflow(workflow)
            
            self.logger.info("Workflow generation completed", 
                           context_id=context.context_id,
                           workflows_count=len(generated_workflows))
            
            return generated_workflows
            
        except Exception as e:
            self.logger.error("Workflow generation failed", 
                            context_id=context.context_id, 
                            error=str(e))
            raise
    
    async def _generate_from_specifications(self, context: MCPContext, specifications: List[Dict[str, Any]]) -> List[WorkflowDefinition]:
        """Generate workflows from detailed specifications."""
        
        workflows = []
        
        for spec in specifications:
            try:
                # Create workflow from specification
                workflow_data = await self._create_workflow_from_spec(context, spec)
                
                # Create workflow definition
                workflow_def = WorkflowDefinition(
                    workflow_id=f"{context.context_id}_{spec['name'].lower().replace(' ', '_')}",
                    name=f"{spec['name']} - {context.context_id[:8]}",
                    json_definition=workflow_data,
                    template_used=spec.get("template_base"),
                    created_at=datetime.utcnow()
                )
                
                workflows.append(workflow_def)
                
                self.logger.info("Workflow generated from specification", 
                               name=workflow_def.name,
                               spec_type=spec.get("type"))
                
            except Exception as e:
                self.logger.error("Failed to generate workflow from specification", 
                                spec_name=spec.get("name"), 
                                error=str(e))
                continue
        
        return workflows
    
    async def _generate_from_templates(self, context: MCPContext, recommendations: List[Dict[str, Any]]) -> List[WorkflowDefinition]:
        """Generate workflows from template recommendations."""
        
        workflows = []
        
        for recommendation in recommendations:
            try:
                template_name = recommendation["name"]
                
                # Get base template
                template_data = self.template_manager.get_template(template_name)
                if not template_data:
                    self.logger.warning("Template not found", template=template_name)
                    continue
                
                # Customize template based on context
                customized_workflow = await self._customize_template(context, template_data, recommendation)
                
                # Create workflow definition
                workflow_def = WorkflowDefinition(
                    workflow_id=f"{context.context_id}_{template_name}",
                    name=f"{customized_workflow['name']} - {context.context_id[:8]}",
                    json_definition=customized_workflow,
                    template_used=template_name,
                    created_at=datetime.utcnow()
                )
                
                workflows.append(workflow_def)
                
                self.logger.info("Workflow generated from template", 
                               name=workflow_def.name,
                               template=template_name)
                
            except Exception as e:
                self.logger.error("Failed to generate workflow from template", 
                                template=recommendation.get("name"), 
                                error=str(e))
                continue
        
        return workflows
    
    async def _create_workflow_from_spec(self, context: MCPContext, spec: Dict[str, Any]) -> Dict[str, Any]:
        """Create n8n workflow JSON from specification."""
        
        # Start with base template if specified
        base_template = spec.get("template_base")
        if base_template:
            workflow_data = self.template_manager.get_template(base_template)
            if not workflow_data:
                workflow_data = self._create_empty_workflow()
        else:
            workflow_data = self._create_empty_workflow()
        
        # Apply customizations
        workflow_data = copy.deepcopy(workflow_data)
        workflow_data["name"] = spec["name"]
        
        # Process actions to create nodes
        nodes = []
        connections = {}
        node_counter = 1
        
        for action in spec.get("actions", []):
            node = await self._create_node_from_action(action, node_counter)
            nodes.append(node)
            node_counter += 1
        
        # Add triggers
        for trigger in spec.get("triggers", []):
            trigger_node = await self._create_trigger_node(trigger, node_counter)
            nodes.append(trigger_node)
            node_counter += 1
        
        # Update workflow with generated nodes
        workflow_data["nodes"] = nodes
        workflow_data["connections"] = self._generate_connections(nodes)
        
        # Add error handling if specified
        if spec.get("error_handling"):
            workflow_data = await self._add_error_handling(workflow_data, spec["error_handling"])
        
        return workflow_data
    
    async def _customize_template(self, context: MCPContext, template_data: Dict[str, Any], recommendation: Dict[str, Any]) -> Dict[str, Any]:
        """Customize a template based on context and recommendations."""
        
        customized = copy.deepcopy(template_data)
        
        # Apply context-specific customizations
        customizations = recommendation.get("customizations", [])
        
        for customization in customizations:
            if customization.startswith("webhook_path:"):
                path = customization.split(":", 1)[1]
                self._update_webhook_paths(customized, path)
            elif customization.startswith("slack_channel:"):
                channel = customization.split(":", 1)[1]
                self._update_slack_channels(customized, channel)
            elif customization.startswith("hubspot_properties:"):
                properties = customization.split(":", 1)[1].split(",")
                self._update_hubspot_properties(customized, properties)
        
        # Add context variables
        self._inject_context_variables(customized, context)
        
        return customized
    
    def _create_empty_workflow(self) -> Dict[str, Any]:
        """Create empty n8n workflow structure."""
        return {
            "name": "Generated Workflow",
            "nodes": [],
            "connections": {},
            "active": False,
            "settings": {},
            "versionId": "1"
        }
    
    async def _create_node_from_action(self, action: Dict[str, Any], node_number: int) -> Dict[str, Any]:
        """Create n8n node from action specification."""
        
        node_type = action.get("node", "n8n-nodes-base.set")
        operation = action.get("operation", "set")
        parameters = action.get("parameters", {})
        
        # Map common node types
        node_type_mapping = {
            "hubspot": "n8n-nodes-base.hubspot",
            "slack": "n8n-nodes-base.slack", 
            "webhook": "n8n-nodes-base.webhook",
            "set": "n8n-nodes-base.set",
            "if": "n8n-nodes-base.if",
            "switch": "n8n-nodes-base.switch",
            "execute_workflow": "n8n-nodes-base.executeWorkflow"
        }
        
        # Get proper node type
        if node_type.lower() in node_type_mapping:
            node_type = node_type_mapping[node_type.lower()]
        
        node = {
            "parameters": parameters,
            "id": f"node-{node_number}",
            "name": action.get("name", f"Step {action.get('step', node_number)}"),
            "type": node_type,
            "typeVersion": 1,
            "position": [240 + (node_number * 220), 300]
        }
        
        return node
    
    async def _create_trigger_node(self, trigger: Dict[str, Any], node_number: int) -> Dict[str, Any]:
        """Create trigger node from specification."""
        
        trigger_type = trigger.get("type", "webhook")
        config = trigger.get("configuration", {})
        
        if trigger_type == "webhook":
            node = {
                "parameters": {
                    "path": config.get("path", "trigger"),
                    "options": {}
                },
                "id": f"trigger-{node_number}",
                "name": "Trigger",
                "type": "n8n-nodes-base.webhook",
                "typeVersion": 1,
                "position": [240, 300]
            }
        elif trigger_type == "schedule":
            node = {
                "parameters": {
                    "rule": config.get("rule", "0 9 * * 1-5")  # Default: weekdays at 9am
                },
                "id": f"trigger-{node_number}",
                "name": "Schedule Trigger",
                "type": "n8n-nodes-base.cron",
                "typeVersion": 1,
                "position": [240, 300]
            }
        else:
            # Default webhook trigger
            node = {
                "parameters": {
                    "path": "manual-trigger",
                    "options": {}
                },
                "id": f"trigger-{node_number}",
                "name": "Manual Trigger",
                "type": "n8n-nodes-base.webhook",
                "typeVersion": 1,
                "position": [240, 300]
            }
        
        return node
    
    def _generate_connections(self, nodes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate connections between nodes."""
        
        connections = {}
        
        # Simple sequential connection for now
        for i in range(len(nodes) - 1):
            current_node = nodes[i]
            next_node = nodes[i + 1]
            
            connections[current_node["name"]] = {
                "main": [
                    [
                        {
                            "node": next_node["name"],
                            "type": "main",
                            "index": 0
                        }
                    ]
                ]
            }
        
        return connections
    
    async def _add_error_handling(self, workflow_data: Dict[str, Any], error_config: Dict[str, Any]) -> Dict[str, Any]:
        """Add error handling nodes to workflow."""
        
        # Add error handling nodes if configured
        if error_config.get("notification_on_failure"):
            error_node = {
                "parameters": {
                    "values": {
                        "string": [
                            {
                                "name": "error_message",
                                "value": "={{$json.error}}"
                            },
                            {
                                "name": "timestamp",
                                "value": "={{new Date().toISOString()}}"
                            }
                        ]
                    }
                },
                "id": "error-handler",
                "name": "Error Handler",
                "type": "n8n-nodes-base.set",
                "typeVersion": 1,
                "position": [240, 500]
            }
            
            workflow_data["nodes"].append(error_node)
        
        return workflow_data
    
    def _update_webhook_paths(self, workflow_data: Dict[str, Any], path: str) -> None:
        """Update webhook paths in workflow."""
        for node in workflow_data.get("nodes", []):
            if node.get("type") == "n8n-nodes-base.webhook":
                node["parameters"]["path"] = path
    
    def _update_slack_channels(self, workflow_data: Dict[str, Any], channel: str) -> None:
        """Update Slack channels in workflow."""
        for node in workflow_data.get("nodes", []):
            if node.get("type") == "n8n-nodes-base.slack":
                node["parameters"]["channel"] = channel
    
    def _update_hubspot_properties(self, workflow_data: Dict[str, Any], properties: List[str]) -> None:
        """Update HubSpot properties in workflow."""
        for node in workflow_data.get("nodes", []):
            if node.get("type") == "n8n-nodes-base.hubspot":
                # Add properties to additional fields if creating/updating contacts
                if "additionalFields" in node["parameters"]:
                    for prop in properties:
                        if prop not in node["parameters"]["additionalFields"]:
                            node["parameters"]["additionalFields"][prop] = f"={{$json.{prop}}}"
    
    def _inject_context_variables(self, workflow_data: Dict[str, Any], context: MCPContext) -> None:
        """Inject context-specific variables into workflow."""
        
        # Add context metadata to Set nodes
        for node in workflow_data.get("nodes", []):
            if node.get("type") == "n8n-nodes-base.set":
                if "values" not in node["parameters"]:
                    node["parameters"]["values"] = {"string": []}
                
                # Add context ID
                node["parameters"]["values"]["string"].append({
                    "name": "context_id",
                    "value": context.context_id
                })
                
                # Add execution timestamp
                node["parameters"]["values"]["string"].append({
                    "name": "execution_timestamp", 
                    "value": datetime.utcnow().isoformat()
                })
    
    async def deploy_workflows(self, workflows: List[WorkflowDefinition], activate: bool = False) -> List[Dict[str, Any]]:
        """Deploy workflows to n8n instance."""
        
        if not self.n8n_client:
            raise ValueError("N8n client not configured for deployment")
        
        deployed_workflows = []
        
        async with self.n8n_client:
            # Test connection first
            if not await self.n8n_client.test_connection():
                raise ConnectionError("Cannot connect to n8n instance")
            
            for workflow_def in workflows:
                try:
                    # Validate workflow before deployment
                    validation_result = await self.n8n_client.validate_workflow(workflow_def.json_definition)
                    
                    if not validation_result["is_valid"]:
                        self.logger.error("Workflow validation failed", 
                                        workflow_id=workflow_def.workflow_id,
                                        errors=validation_result["errors"])
                        continue
                    
                    # Deploy workflow
                    deployed_workflow = await self.n8n_client.create_workflow(workflow_def.json_definition)
                    
                    # Activate if requested
                    if activate:
                        success = await self.n8n_client.activate_workflow(deployed_workflow["id"])
                        if success:
                            workflow_def.deployed = True
                            workflow_def.deployment_url = f"{self.n8n_client.base_url}/workflow/{deployed_workflow['id']}"
                    
                    deployed_workflows.append(deployed_workflow)
                    
                    self.logger.info("Workflow deployed successfully",
                                   workflow_id=workflow_def.workflow_id,
                                   n8n_id=deployed_workflow["id"],
                                   activated=activate)
                    
                except Exception as e:
                    self.logger.error("Failed to deploy workflow",
                                    workflow_id=workflow_def.workflow_id,
                                    error=str(e))
                    continue
        
        return deployed_workflows