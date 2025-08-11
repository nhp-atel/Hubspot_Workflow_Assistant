"""Workflow planner agent for creating execution plans."""

import json
from typing import Dict, Any, List
from .base_agent import BaseAgent, AgentState
from ..core import ExecutionStep, StepStatus


class WorkflowPlannerAgent(BaseAgent):
    """Agent responsible for creating detailed execution plans."""
    
    def __init__(self):
        super().__init__(
            name="WorkflowPlanner",
            description="""Specialized in creating detailed execution plans for workflow automation.
            Analyzes parsed goals and creates step-by-step execution plans including:
            - Sequential task breakdown
            - Dependency mapping
            - Resource allocation
            - Timeline estimation
            - Risk assessment
            - Integration sequencing"""
        )
    
    async def process(self, state: AgentState) -> AgentState:
        """Create detailed execution plan based on parsed goals."""
        try:
            context = state["context"]
            parsed_data = state.get("result", {})
            
            self.update_context_log(context, "INFO", "Creating execution plan")
            
            # Create planning prompt
            planning_prompt = self._create_planning_prompt(context, parsed_data)
            
            # Get LLM response
            response = await self.invoke_llm(planning_prompt)
            
            # Extract plan data
            plan_data = self.extract_json_from_response(response)
            
            if not plan_data:
                return self.format_error_response(state, "Failed to generate execution plan")
            
            # Create execution steps
            execution_steps = self._create_execution_steps(plan_data)
            
            # Update context with execution plan
            context.plan.steps = execution_steps
            context.plan.execution_order = [step.id for step in execution_steps]
            context.plan.complexity_score = len(execution_steps)
            
            # Store planning metadata
            context.workspace.intermediate_data["execution_plan"] = plan_data
            
            # Update state
            state["result"] = {
                "execution_steps": [step.model_dump() for step in execution_steps],
                "plan_metadata": plan_data
            }
            state["next_agent"] = "TemplateSelector"
            
            self.update_context_log(context, "INFO", f"Execution plan created with {len(execution_steps)} steps")
            
            return state
            
        except Exception as e:
            return self.format_error_response(state, f"Workflow planning failed: {str(e)}")
    
    def _create_planning_prompt(self, context, parsed_data: Dict[str, Any]) -> str:
        """Create planning prompt for the LLM."""
        
        objectives = context.goals.structured_objectives
        integrations = [integration.value for integration in context.tools.required_integrations]
        workflow_type = parsed_data.get("workflow_type", "automation")
        data_flow = parsed_data.get("data_flow", {})
        
        return f"""
Create a detailed execution plan for this workflow automation project:

PRIMARY GOAL: {context.goals.primary}

OBJECTIVES:
{chr(10).join(f"- {obj}" for obj in objectives)}

REQUIRED INTEGRATIONS: {', '.join(integrations)}

WORKFLOW TYPE: {workflow_type}

DATA FLOW: {json.dumps(data_flow, indent=2)}

Create a comprehensive execution plan with the following JSON structure:

```json
{{
    "phases": [
        {{
            "phase_name": "Planning & Setup",
            "description": "Initial setup and configuration",
            "steps": [
                {{
                    "step_id": "step_1",
                    "action": "setup_hubspot_connection",
                    "description": "Configure HubSpot API connection and credentials",
                    "estimated_duration": "10 minutes",
                    "dependencies": [],
                    "risk_level": "low|medium|high",
                    "required_resources": ["hubspot_api_key"],
                    "validation_criteria": ["Connection test passes"]
                }}
            ]
        }}
    ],
    "critical_path": ["step_1", "step_2", "step_n"],
    "risk_assessment": {{
        "high_risk_steps": ["step_ids_with_high_risk"],
        "mitigation_strategies": ["strategy1", "strategy2"]
    }},
    "resource_requirements": {{
        "api_keys": ["hubspot", "slack"],
        "permissions": ["read_contacts", "write_deals"],
        "storage": "database_requirements"
    }},
    "testing_strategy": {{
        "unit_tests": ["test_cases"],
        "integration_tests": ["integration_scenarios"],
        "validation_points": ["checkpoints"]
    }}
}}
```

Planning Guidelines:
1. Break down complex tasks into atomic steps
2. Identify dependencies between steps
3. Consider integration setup order (authentication first)
4. Include validation and testing steps
5. Plan for error handling and rollback
6. Estimate realistic timeframes
7. Identify potential failure points

For HubSpot workflows, typical steps include:
- API connection setup
- Object mapping configuration
- Data validation rules
- Workflow trigger configuration
- Action step definitions
- Testing and validation

For multi-system integrations:
- Setup each integration sequentially
- Test connections individually
- Configure data mapping
- Implement data transformation
- Setup monitoring and alerts

Return only the JSON object.
"""
    
    def _create_execution_steps(self, plan_data: Dict[str, Any]) -> List[ExecutionStep]:
        """Create ExecutionStep objects from plan data."""
        execution_steps = []
        
        phases = plan_data.get("phases", [])
        
        for phase in phases:
            for step_data in phase.get("steps", []):
                step = ExecutionStep(
                    id=step_data["step_id"],
                    action=step_data["action"],
                    description=step_data["description"],
                    dependencies=step_data.get("dependencies", []),
                    status=StepStatus.PENDING,
                    metadata={
                        "phase": phase["phase_name"],
                        "estimated_duration": step_data.get("estimated_duration"),
                        "risk_level": step_data.get("risk_level", "medium"),
                        "required_resources": step_data.get("required_resources", []),
                        "validation_criteria": step_data.get("validation_criteria", [])
                    }
                )
                execution_steps.append(step)
        
        return execution_steps
    
    def _validate_execution_plan(self, steps: List[ExecutionStep]) -> Dict[str, Any]:
        """Validate the execution plan for consistency."""
        validation_results = {
            "is_valid": True,
            "warnings": [],
            "errors": []
        }
        
        step_ids = {step.id for step in steps}
        
        # Check for dependency cycles and missing dependencies
        for step in steps:
            for dep_id in step.dependencies:
                if dep_id not in step_ids:
                    validation_results["errors"].append(f"Step {step.id} depends on non-existent step {dep_id}")
                    validation_results["is_valid"] = False
        
        # Check for orphaned steps
        dependent_steps = set()
        for step in steps:
            dependent_steps.update(step.dependencies)
        
        for step in steps:
            if step.id not in dependent_steps and step != steps[0]:
                validation_results["warnings"].append(f"Step {step.id} has no dependents")
        
        return validation_results