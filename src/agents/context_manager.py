"""Context manager agent for MCP context updates and coordination."""

import json
from typing import Dict, Any, List
from datetime import datetime
from .base_agent import BaseAgent, AgentState
from ..core import ExecutionStatus, WorkflowDefinition


class ContextManagerAgent(BaseAgent):
    """Agent responsible for managing and updating MCP context throughout the workflow."""
    
    def __init__(self):
        super().__init__(
            name="ContextManager",
            description="""Specialized in managing MCP context state and coordination between agents.
            Handles:
            - Context state transitions
            - Data consolidation from multiple agents
            - Memory updates and persistence
            - Performance metrics tracking
            - Error state management
            - Final result preparation"""
        )
    
    async def process(self, state: AgentState) -> AgentState:
        """Consolidate all agent results and prepare for workflow generation."""
        try:
            context = state["context"]
            template_results = state.get("result", {})
            
            self.update_context_log(context, "INFO", "Consolidating agent results")
            
            # Update execution state
            context.update_execution_state(ExecutionStatus.GENERATING)
            
            # Consolidate all agent results
            consolidated_data = self._consolidate_agent_results(context, template_results)
            
            # Create workflow specifications
            workflow_specs = await self._create_workflow_specifications(context, consolidated_data)
            
            # Update context with final specifications
            self._update_context_with_specifications(context, workflow_specs)
            
            # Update performance metrics
            self._update_performance_metrics(context)
            
            # Prepare final state
            state["result"] = {
                "consolidated_data": consolidated_data,
                "workflow_specifications": workflow_specs,
                "context_summary": self._create_context_summary(context)
            }
            state["next_agent"] = "FINISH"  # Signal completion
            
            self.update_context_log(context, "INFO", "Context consolidation completed")
            
            return state
            
        except Exception as e:
            return self.format_error_response(state, f"Context management failed: {str(e)}")
    
    def _consolidate_agent_results(self, context, template_results: Dict[str, Any]) -> Dict[str, Any]:
        """Consolidate results from all agents into unified structure."""
        
        consolidated = {
            "problem_analysis": {
                "original_statement": context.goals.primary,
                "parsed_objectives": context.goals.structured_objectives,
                "success_criteria": context.goals.success_criteria,
                "priority": context.goals.priority,
                "workflow_type": context.workspace.intermediate_data.get("workflow_type"),
                "keywords": context.workspace.intermediate_data.get("keywords", [])
            },
            "execution_plan": {
                "total_steps": len(context.plan.steps),
                "complexity_score": context.plan.complexity_score,
                "estimated_duration": context.plan.estimated_duration,
                "execution_order": context.plan.execution_order,
                "critical_path": self._identify_critical_path(context.plan.steps)
            },
            "integration_requirements": {
                "required_systems": [integration.value for integration in context.tools.required_integrations],
                "n8n_nodes": context.tools.n8n_nodes,
                "data_flow": context.workspace.intermediate_data.get("data_flow", {}),
                "triggers": context.workspace.intermediate_data.get("automation_triggers", [])
            },
            "template_selection": {
                "selected_templates": template_results.get("selected_templates", []),
                "composition_strategy": template_results.get("selection_reasoning", {}).get("composition_strategy", {}),
                "customization_plan": template_results.get("selection_reasoning", {}).get("customization_plan", {})
            }
        }
        
        return consolidated
    
    async def _create_workflow_specifications(self, context, consolidated_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Create detailed workflow specifications for n8n generation."""
        
        specifications = []
        
        # Create specification prompt
        spec_prompt = self._create_specification_prompt(consolidated_data)
        
        # Get LLM response
        response = await self.invoke_llm(spec_prompt)
        
        # Extract specifications
        spec_data = self.extract_json_from_response(response)
        
        if spec_data and "workflows" in spec_data:
            for workflow_spec in spec_data["workflows"]:
                specifications.append({
                    "name": workflow_spec.get("name"),
                    "description": workflow_spec.get("description"),
                    "type": workflow_spec.get("type", "sub_workflow"),
                    "template_base": workflow_spec.get("template_base"),
                    "customizations": workflow_spec.get("customizations", []),
                    "input_schema": workflow_spec.get("input_schema", {}),
                    "output_schema": workflow_spec.get("output_schema", {}),
                    "triggers": workflow_spec.get("triggers", []),
                    "actions": workflow_spec.get("actions", []),
                    "error_handling": workflow_spec.get("error_handling", {}),
                    "monitoring": workflow_spec.get("monitoring", {})
                })
        
        return specifications
    
    def _create_specification_prompt(self, consolidated_data: Dict[str, Any]) -> str:
        """Create prompt for workflow specification generation."""
        
        return f"""
Based on the consolidated analysis, create detailed workflow specifications for n8n implementation:

CONSOLIDATED DATA:
{json.dumps(consolidated_data, indent=2)}

Create a JSON specification for all required workflows:

```json
{{
    "workflows": [
        {{
            "name": "primary_workflow_name",
            "description": "What this workflow accomplishes",
            "type": "main|sub_workflow|utility",
            "template_base": "base_template_to_use",
            "priority": "high|medium|low",
            "customizations": [
                {{
                    "node_type": "HubSpot|Slack|Set|IF",
                    "modification": "what to change",
                    "parameters": {{}}
                }}
            ],
            "input_schema": {{
                "required_fields": ["field1", "field2"],
                "optional_fields": ["field3"],
                "validation_rules": ["rules"]
            }},
            "output_schema": {{
                "success_response": {{}},
                "error_response": {{}}
            }},
            "triggers": [
                {{
                    "type": "webhook|schedule|manual",
                    "configuration": {{}}
                }}
            ],
            "actions": [
                {{
                    "step": 1,
                    "node": "node_type",
                    "operation": "what_it_does",
                    "parameters": {{}},
                    "error_handling": "continue|stop|retry"
                }}
            ],
            "error_handling": {{
                "retry_policy": {{}},
                "fallback_actions": [],
                "notification_on_failure": true
            }},
            "monitoring": {{
                "success_metrics": ["metrics_to_track"],
                "alert_conditions": ["when_to_alert"],
                "logging_level": "debug|info|warn|error"
            }}
        }}
    ],
    "deployment_order": ["workflow1", "workflow2"],
    "integration_dependencies": {{
        "api_credentials": ["hubspot", "slack"],
        "permissions": ["read", "write"],
        "rate_limits": {{}},
        "testing_endpoints": []
    }},
    "validation_strategy": {{
        "pre_deployment": ["checks_before_deploy"],
        "post_deployment": ["checks_after_deploy"],
        "monitoring_setup": ["monitoring_configuration"]
    }}
}}
```

Focus on:
1. Clear workflow separation and responsibilities
2. Proper input/output schemas for data flow
3. Comprehensive error handling
4. Integration-specific configurations
5. Testing and validation requirements
6. Performance monitoring setup

Return only the JSON object.
"""
    
    def _update_context_with_specifications(self, context, specifications: List[Dict[str, Any]]) -> None:
        """Update context with workflow specifications."""
        
        # Convert specifications to WorkflowDefinition objects
        for spec in specifications:
            workflow_def = WorkflowDefinition(
                workflow_id=f"wf_{spec['name'].lower().replace(' ', '_')}_{int(datetime.utcnow().timestamp())}",
                name=spec["name"],
                json_definition={
                    "specification": spec,
                    "generated_at": datetime.utcnow().isoformat()
                },
                template_used=spec.get("template_base")
            )
            context.add_workflow(workflow_def)
        
        # Store specifications in workspace
        context.workspace.intermediate_data["workflow_specifications"] = specifications
    
    def _update_performance_metrics(self, context) -> None:
        """Update performance metrics in the context."""
        
        now = datetime.utcnow()
        created_at = context.created_at
        
        # Calculate total duration
        total_duration = (now - created_at).total_seconds()
        
        # Update metrics
        metrics = context.introspection.performance_metrics
        metrics.total_duration = total_duration
        metrics.workflows_generated = len(context.workspace.generated_workflows)
        
        # Estimate phase durations (simplified)
        metrics.planning_time = total_duration * 0.3  # 30% for planning
        metrics.generation_time = total_duration * 0.7  # 70% for generation
    
    def _create_context_summary(self, context) -> Dict[str, Any]:
        """Create a comprehensive context summary."""
        
        return {
            "context_id": context.context_id,
            "execution_state": context.workspace.execution_state.value,
            "progress": {
                "total_steps": len(context.plan.steps),
                "completed_steps": sum(1 for step in context.plan.steps if step.status.value == "completed"),
                "failed_steps": sum(1 for step in context.plan.steps if step.status.value == "failed"),
                "workflows_generated": len(context.workspace.generated_workflows)
            },
            "objectives": {
                "primary_goal": context.goals.primary,
                "objectives_count": len(context.goals.structured_objectives),
                "success_criteria_count": len(context.goals.success_criteria),
                "priority": context.goals.priority
            },
            "integrations": {
                "required_count": len(context.tools.required_integrations),
                "systems": [integration.value for integration in context.tools.required_integrations]
            },
            "performance": {
                "total_duration": context.introspection.performance_metrics.total_duration,
                "complexity_score": context.plan.complexity_score,
                "estimated_duration": context.plan.estimated_duration
            },
            "timestamps": {
                "created_at": context.created_at.isoformat(),
                "updated_at": context.updated_at.isoformat()
            }
        }
    
    def _identify_critical_path(self, steps) -> List[str]:
        """Identify critical path through execution steps."""
        
        # Simple critical path identification
        critical_steps = []
        
        # Find steps with no dependencies (starting points)
        no_deps = [step.id for step in steps if not step.dependencies]
        
        # Build dependency chain
        current_steps = no_deps
        visited = set()
        
        while current_steps:
            next_steps = []
            for step_id in current_steps:
                if step_id not in visited:
                    critical_steps.append(step_id)
                    visited.add(step_id)
                    
                    # Find steps that depend on this one
                    dependents = [step.id for step in steps if step_id in step.dependencies]
                    next_steps.extend(dependents)
            
            current_steps = next_steps
        
        return critical_steps