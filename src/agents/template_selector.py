"""Template selector agent for choosing appropriate workflow templates."""

import json
from typing import Dict, Any, List, Optional
from .base_agent import BaseAgent, AgentState
from ..core import IntegrationType


class TemplateSelectorAgent(BaseAgent):
    """Agent responsible for selecting appropriate n8n workflow templates."""
    
    def __init__(self):
        super().__init__(
            name="TemplateSelector", 
            description="""Specialized in analyzing requirements and selecting the most appropriate
            n8n workflow templates. Evaluates:
            - Integration requirements
            - Workflow complexity
            - Template compatibility
            - Performance considerations
            - Customization needs
            - Template composition strategies"""
        )
        
        # Initialize template registry
        self.template_registry = self._initialize_template_registry()
    
    async def process(self, state: AgentState) -> AgentState:
        """Select appropriate templates based on execution plan."""
        try:
            context = state["context"]
            execution_plan = state.get("result", {})
            
            self.update_context_log(context, "INFO", "Selecting workflow templates")
            
            # Analyze requirements
            requirements = self._analyze_requirements(context, execution_plan)
            
            # Create template selection prompt
            selection_prompt = self._create_selection_prompt(requirements)
            
            # Get LLM response
            response = await self.invoke_llm(selection_prompt)
            
            # Extract selection data
            selection_data = self.extract_json_from_response(response)
            
            if not selection_data:
                return self.format_error_response(state, "Failed to select workflow templates")
            
            # Get template recommendations
            template_recommendations = self._get_template_recommendations(requirements, selection_data)
            
            # Update context
            context.workspace.intermediate_data["template_selection"] = selection_data
            context.workspace.intermediate_data["template_recommendations"] = template_recommendations
            
            # Update state
            state["result"] = {
                "selected_templates": template_recommendations,
                "selection_reasoning": selection_data,
                "requirements_analysis": requirements
            }
            state["next_agent"] = "ContextManager"
            
            self.update_context_log(context, "INFO", f"Selected {len(template_recommendations)} templates")
            
            return state
            
        except Exception as e:
            return self.format_error_response(state, f"Template selection failed: {str(e)}")
    
    def _analyze_requirements(self, context, execution_plan: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze workflow requirements for template selection."""
        
        requirements = {
            "integrations": [integration.value for integration in context.tools.required_integrations],
            "complexity_score": context.plan.complexity_score,
            "workflow_type": context.workspace.intermediate_data.get("workflow_type"),
            "data_flow": context.workspace.intermediate_data.get("data_flow", {}),
            "automation_triggers": context.workspace.intermediate_data.get("automation_triggers", []),
            "execution_steps": len(context.plan.steps),
            "objectives": context.goals.structured_objectives,
            "performance_requirements": self._assess_performance_requirements(context),
            "customization_needs": self._assess_customization_needs(context, execution_plan)
        }
        
        return requirements
    
    def _assess_performance_requirements(self, context) -> Dict[str, Any]:
        """Assess performance requirements based on context."""
        
        # Simple heuristics for performance assessment
        perf_reqs = {
            "throughput": "low",  # low, medium, high
            "latency": "medium",   # low, medium, high
            "reliability": "high", # low, medium, high
            "scalability": "medium" # low, medium, high
        }
        
        # Adjust based on objectives
        objectives_text = " ".join(context.goals.structured_objectives).lower()
        
        if any(word in objectives_text for word in ["bulk", "batch", "mass", "large"]):
            perf_reqs["throughput"] = "high"
            perf_reqs["scalability"] = "high"
        
        if any(word in objectives_text for word in ["real-time", "instant", "immediate"]):
            perf_reqs["latency"] = "low"
        
        if any(word in objectives_text for word in ["critical", "important", "production"]):
            perf_reqs["reliability"] = "high"
        
        return perf_reqs
    
    def _assess_customization_needs(self, context, execution_plan: Dict[str, Any]) -> Dict[str, Any]:
        """Assess customization needs."""
        
        customization = {
            "data_transformation": False,
            "custom_logic": False,
            "error_handling": True,
            "monitoring": True,
            "conditional_flows": False
        }
        
        # Check execution steps for customization indicators
        for step in context.plan.steps:
            action = step.action.lower()
            
            if "transform" in action or "map" in action:
                customization["data_transformation"] = True
            
            if "condition" in action or "if" in action or "decision" in action:
                customization["conditional_flows"] = True
            
            if "custom" in action or "script" in action:
                customization["custom_logic"] = True
        
        return customization
    
    def _create_selection_prompt(self, requirements: Dict[str, Any]) -> str:
        """Create template selection prompt."""
        
        available_templates = list(self.template_registry.keys())
        
        return f"""
Analyze the following workflow requirements and recommend the best n8n template combination:

REQUIREMENTS:
{json.dumps(requirements, indent=2)}

AVAILABLE TEMPLATES:
{json.dumps(available_templates, indent=2)}

TEMPLATE REGISTRY:
{json.dumps(self.template_registry, indent=2)}

Provide a JSON response with template recommendations:

```json
{{
    "primary_template": {{
        "name": "main_workflow_template",
        "reason": "why this template is the best fit",
        "confidence": 0.8
    }},
    "sub_templates": [
        {{
            "name": "template_name",
            "purpose": "what this template handles",
            "integration_point": "how it connects to main workflow",
            "priority": "high|medium|low"
        }}
    ],
    "composition_strategy": {{
        "approach": "sequential|parallel|hierarchical",
        "orchestration": "supervisor|event-driven|api-calls",
        "data_sharing": "context|variables|database"
    }},
    "customization_plan": {{
        "required_modifications": ["list of changes needed"],
        "custom_nodes": ["any custom nodes to create"], 
        "configuration_points": ["parameters to configure"]
    }},
    "deployment_considerations": {{
        "resource_requirements": "cpu/memory needs",
        "scaling_strategy": "how to handle load",
        "monitoring_points": ["what to monitor"]
    }},
    "risk_assessment": {{
        "template_compatibility": "high|medium|low",
        "maintenance_complexity": "low|medium|high",
        "failure_points": ["potential issues"]
    }}
}}
```

Selection Criteria:
1. Integration compatibility
2. Complexity matching
3. Performance characteristics
4. Maintainability
5. Customization effort
6. Community support
7. Documentation quality

Consider template composition patterns:
- Main controller workflow + specialized sub-workflows
- Event-driven architecture with multiple triggers
- Sequential processing with handoff points
- Parallel processing for independent tasks

Return only the JSON object.
"""
    
    def _get_template_recommendations(self, requirements: Dict[str, Any], selection_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Process selection data into template recommendations."""
        
        recommendations = []
        
        # Add primary template
        primary = selection_data.get("primary_template", {})
        if primary.get("name"):
            template_info = self.template_registry.get(primary["name"], {})
            recommendations.append({
                "name": primary["name"],
                "type": "primary",
                "template_data": template_info,
                "reason": primary.get("reason"),
                "confidence": primary.get("confidence", 0.5),
                "customizations": selection_data.get("customization_plan", {}).get("required_modifications", [])
            })
        
        # Add sub-templates
        for sub_template in selection_data.get("sub_templates", []):
            if sub_template.get("name"):
                template_info = self.template_registry.get(sub_template["name"], {})
                recommendations.append({
                    "name": sub_template["name"],
                    "type": "sub_workflow", 
                    "template_data": template_info,
                    "purpose": sub_template.get("purpose"),
                    "integration_point": sub_template.get("integration_point"),
                    "priority": sub_template.get("priority", "medium")
                })
        
        return recommendations
    
    def _initialize_template_registry(self) -> Dict[str, Any]:
        """Initialize the template registry with available templates."""
        
        return {
            "hubspot_contact_sync": {
                "description": "Sync contacts between systems and HubSpot",
                "integrations": ["hubspot", "webhook"],
                "complexity": 3,
                "use_cases": ["lead_management", "data_sync"],
                "file_path": "templates/hubspot_contact_sync.json",
                "nodes": ["Webhook", "HubSpot", "Set", "IF"]
            },
            "hubspot_deal_pipeline": {
                "description": "Manage deal progression through pipeline stages",
                "integrations": ["hubspot"],
                "complexity": 4,
                "use_cases": ["deal_management", "sales_automation"],
                "file_path": "templates/hubspot_deal_pipeline.json",
                "nodes": ["HubSpot Trigger", "HubSpot", "Set", "Switch"]
            },
            "slack_notification_system": {
                "description": "Send structured notifications to Slack channels",
                "integrations": ["slack"],
                "complexity": 2,
                "use_cases": ["notification", "alerts"],
                "file_path": "templates/slack_notification_system.json", 
                "nodes": ["Slack", "Set", "Merge"]
            },
            "webhook_to_hubspot_leads": {
                "description": "Convert webhook data to HubSpot contacts/leads",
                "integrations": ["webhook", "hubspot"],
                "complexity": 3,
                "use_cases": ["lead_capture", "form_processing"],
                "file_path": "templates/webhook_to_hubspot_leads.json",
                "nodes": ["Webhook", "Set", "HubSpot", "IF"]
            },
            "multi_system_sync": {
                "description": "Synchronize data across multiple systems",
                "integrations": ["hubspot", "notion", "slack"],
                "complexity": 6,
                "use_cases": ["data_sync", "workflow_automation"],
                "file_path": "templates/multi_system_sync.json",
                "nodes": ["Execute Workflow", "Set", "Merge", "Wait"]
            },
            "controller_workflow": {
                "description": "Main orchestration workflow for complex processes",
                "integrations": ["webhook"],
                "complexity": 2,
                "use_cases": ["orchestration", "workflow_control"],
                "file_path": "templates/controller_workflow.json",
                "nodes": ["Webhook", "Execute Workflow", "Set", "Switch"]
            }
        }