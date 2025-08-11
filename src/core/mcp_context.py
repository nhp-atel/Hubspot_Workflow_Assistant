"""MCP Context management following Model Context Protocol patterns."""

import json
from typing import Dict, List, Optional, Any
from datetime import datetime
from .schemas import (
    MCPContext, 
    ProblemStatementRequest, 
    ExecutionStatus, 
    StepStatus,
    ExecutionStep,
    GoalStructure,
    AgentCapability,
    IntegrationType
)
from ..utils.logging import LoggerMixin


class MCPContextManager(LoggerMixin):
    """Manager for MCP context objects with persistence and updates."""
    
    def __init__(self):
        """Initialize the MCP context manager."""
        self._contexts: Dict[str, MCPContext] = {}
    
    def create_context(self, request: ProblemStatementRequest) -> MCPContext:
        """Create a new MCP context from a problem statement."""
        self.logger.info("Creating new MCP context", problem_statement=request.problem_statement[:100])
        
        # Parse the problem statement to extract goals
        goals = self._parse_problem_statement(request.problem_statement)
        
        # Create new context
        context = MCPContext(goals=goals)
        
        # Set user preferences if provided
        if request.preferences:
            context.memory.user_preferences = request.preferences
        
        # Store context
        self._contexts[context.context_id] = context
        
        context.add_log("INFO", "MCP context created", context_id=context.context_id)
        
        return context
    
    def get_context(self, context_id: str) -> Optional[MCPContext]:
        """Retrieve a context by ID."""
        return self._contexts.get(context_id)
    
    def update_context(self, context_id: str, updates: Dict[str, Any]) -> bool:
        """Update a context with new data."""
        if context_id not in self._contexts:
            self.logger.warning("Context not found for update", context_id=context_id)
            return False
        
        context = self._contexts[context_id]
        
        # Apply updates
        for key, value in updates.items():
            if hasattr(context, key):
                setattr(context, key, value)
        
        context.updated_at = datetime.utcnow()
        context.add_log("INFO", "Context updated", updates=list(updates.keys()))
        
        return True
    
    def _parse_problem_statement(self, statement: str) -> GoalStructure:
        """Parse a natural language problem statement into structured goals."""
        # Simple parsing logic - in production, this would use LLM
        statement_lower = statement.lower()
        
        # Extract objectives based on keywords
        objectives = []
        success_criteria = []
        
        if "sync" in statement_lower or "integrate" in statement_lower:
            objectives.append("Data synchronization between systems")
            success_criteria.append("Data flows correctly between source and destination")
        
        if "hubspot" in statement_lower:
            objectives.append("HubSpot CRM integration")
            success_criteria.append("Records are created/updated in HubSpot")
        
        if "alert" in statement_lower or "notify" in statement_lower:
            objectives.append("Notification system setup")
            success_criteria.append("Notifications are sent to appropriate channels")
        
        if "slack" in statement_lower:
            objectives.append("Slack integration for notifications")
            success_criteria.append("Slack messages are delivered successfully")
        
        if "lead" in statement_lower or "contact" in statement_lower:
            objectives.append("Lead/contact management")
            success_criteria.append("Lead data is properly structured and stored")
        
        # Determine priority based on urgency keywords
        priority = 1
        if any(word in statement_lower for word in ["urgent", "asap", "immediately"]):
            priority = 5
        elif any(word in statement_lower for word in ["important", "priority"]):
            priority = 3
        
        return GoalStructure(
            primary=statement,
            structured_objectives=objectives or ["Execute user's workflow requirements"],
            success_criteria=success_criteria or ["Workflow executes without errors"],
            priority=priority
        )
    
    def create_execution_plan(self, context: MCPContext) -> List[ExecutionStep]:
        """Create execution plan based on context goals and objectives."""
        self.logger.info("Creating execution plan", context_id=context.context_id)
        
        steps = []
        step_counter = 1
        
        # Analyze goals to create steps
        for objective in context.goals.structured_objectives:
            if "hubspot" in objective.lower():
                steps.append(ExecutionStep(
                    id=f"step_{step_counter}",
                    action="setup_hubspot_integration",
                    description="Configure HubSpot CRM integration",
                    metadata={"integration": "hubspot", "type": "crm"}
                ))
                step_counter += 1
            
            if "slack" in objective.lower():
                steps.append(ExecutionStep(
                    id=f"step_{step_counter}",
                    action="setup_slack_integration",
                    description="Configure Slack notification integration",
                    dependencies=[f"step_{step_counter-1}"] if step_counter > 1 else [],
                    metadata={"integration": "slack", "type": "notification"}
                ))
                step_counter += 1
            
            if "sync" in objective.lower() or "data" in objective.lower():
                steps.append(ExecutionStep(
                    id=f"step_{step_counter}",
                    action="create_data_sync_workflow",
                    description="Create workflow for data synchronization",
                    dependencies=[s.id for s in steps[-2:]] if len(steps) >= 2 else [],
                    metadata={"type": "workflow_creation"}
                ))
                step_counter += 1
        
        # Add deployment step
        if steps:
            steps.append(ExecutionStep(
                id=f"step_{step_counter}",
                action="deploy_workflows",
                description="Deploy generated workflows to n8n",
                dependencies=[steps[-1].id] if steps else [],
                metadata={"type": "deployment"}
            ))
        
        # Update context with execution plan
        context.plan.steps = steps
        context.plan.execution_order = [step.id for step in steps]
        context.plan.complexity_score = len(steps)
        
        context.add_log("INFO", f"Execution plan created with {len(steps)} steps")
        
        return steps
    
    def determine_required_tools(self, context: MCPContext) -> None:
        """Determine required tools and integrations based on goals."""
        required_integrations = []
        n8n_nodes = []
        
        # Analyze objectives for tool requirements
        for objective in context.goals.structured_objectives:
            obj_lower = objective.lower()
            
            if "hubspot" in obj_lower:
                required_integrations.append(IntegrationType.HUBSPOT)
                n8n_nodes.extend(["HubSpot", "HubSpot Trigger"])
            
            if "slack" in obj_lower:
                required_integrations.append(IntegrationType.SLACK)
                n8n_nodes.append("Slack")
            
            if "webhook" in obj_lower or "api" in obj_lower:
                required_integrations.append(IntegrationType.WEBHOOK)
                n8n_nodes.append("Webhook")
            
            if "email" in obj_lower:
                required_integrations.append(IntegrationType.EMAIL)
                n8n_nodes.append("Email Send")
        
        # Always add core workflow nodes
        n8n_nodes.extend(["Execute Workflow", "Set", "IF", "Wait"])
        
        # Update context
        context.tools.required_integrations = list(set(required_integrations))
        context.tools.n8n_nodes = list(set(n8n_nodes))
        
        context.add_log("INFO", "Required tools determined", 
                       integrations=context.tools.required_integrations,
                       nodes=context.tools.n8n_nodes)
    
    def serialize_context(self, context_id: str) -> Optional[str]:
        """Serialize context to JSON string."""
        context = self.get_context(context_id)
        if not context:
            return None
        
        return context.model_dump_json(indent=2)
    
    def deserialize_context(self, json_data: str) -> Optional[MCPContext]:
        """Deserialize context from JSON string."""
        try:
            data = json.loads(json_data)
            context = MCPContext.model_validate(data)
            self._contexts[context.context_id] = context
            return context
        except Exception as e:
            self.logger.error("Failed to deserialize context", error=str(e))
            return None
    
    def get_context_summary(self, context_id: str) -> Optional[Dict[str, Any]]:
        """Get a summary of the context status."""
        context = self.get_context(context_id)
        if not context:
            return None
        
        completed_steps = sum(1 for step in context.plan.steps if step.status == StepStatus.COMPLETED)
        total_steps = len(context.plan.steps)
        
        return {
            "context_id": context.context_id,
            "execution_state": context.workspace.execution_state,
            "progress": f"{completed_steps}/{total_steps}",
            "workflows_generated": len(context.workspace.generated_workflows),
            "primary_goal": context.goals.primary[:100],
            "created_at": context.created_at.isoformat(),
            "updated_at": context.updated_at.isoformat()
        }