"""Pydantic schemas for MCP context and workflow data structures."""

from typing import Dict, List, Optional, Any, Literal, Union
from datetime import datetime
from pydantic import BaseModel, Field
from enum import Enum


class ExecutionStatus(str, Enum):
    """Execution status enumeration."""
    PENDING = "pending"
    PLANNING = "planning"
    GENERATING = "generating"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    PAUSED = "paused"


class StepStatus(str, Enum):
    """Step execution status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class AgentCapability(str, Enum):
    """Agent capabilities enumeration."""
    HUBSPOT_CRM = "hubspot_crm"
    WORKFLOW_GENERATION = "workflow_generation"
    LEAD_MANAGEMENT = "lead_management"
    CONTACT_CREATION = "contact_creation"
    DEAL_MANAGEMENT = "deal_management"
    SLACK_INTEGRATION = "slack_integration"
    NOTION_INTEGRATION = "notion_integration"
    EMAIL_AUTOMATION = "email_automation"
    WEBHOOK_HANDLING = "webhook_handling"


class IntegrationType(str, Enum):
    """Integration types enumeration."""
    HUBSPOT = "hubspot"
    SLACK = "slack"
    NOTION = "notion"
    WEBHOOK = "webhook"
    EMAIL = "email"
    CALENDAR = "calendar"
    DATABASE = "database"


# MCP Context Components
class AgentIdentity(BaseModel):
    """Agent identity and capabilities."""
    agent_profile: str = Field(default="hubspot_workflow_orchestrator")
    capabilities: List[AgentCapability] = Field(default_factory=list)
    version: str = Field(default="1.0.0")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class GoalStructure(BaseModel):
    """Structured goals and objectives."""
    primary: str = Field(..., description="Primary goal from user input")
    structured_objectives: List[str] = Field(default_factory=list)
    success_criteria: List[str] = Field(default_factory=list)
    priority: int = Field(default=1, ge=1, le=5)
    deadline: Optional[datetime] = None


class ExecutionStep(BaseModel):
    """Individual execution step."""
    id: str = Field(..., description="Unique step identifier")
    action: str = Field(..., description="Action to be performed")
    description: Optional[str] = None
    dependencies: List[str] = Field(default_factory=list)
    status: StepStatus = Field(default=StepStatus.PENDING)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ExecutionPlan(BaseModel):
    """Execution plan with ordered steps."""
    steps: List[ExecutionStep] = Field(default_factory=list)
    execution_order: List[str] = Field(default_factory=list)
    estimated_duration: str = Field(default="30 minutes")
    complexity_score: int = Field(default=1, ge=1, le=10)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ToolConfiguration(BaseModel):
    """Tool and integration configuration."""
    required_integrations: List[IntegrationType] = Field(default_factory=list)
    n8n_nodes: List[str] = Field(default_factory=list)
    api_credentials: Dict[str, str] = Field(default_factory=dict)
    custom_functions: List[str] = Field(default_factory=list)


class WorkflowDefinition(BaseModel):
    """n8n workflow definition."""
    workflow_id: str = Field(..., description="Unique workflow identifier")
    name: str = Field(..., description="Human-readable workflow name")
    json_definition: Dict[str, Any] = Field(..., description="n8n workflow JSON")
    template_used: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    deployed: bool = Field(default=False)
    deployment_url: Optional[str] = None


class WorkspaceData(BaseModel):
    """Workspace for intermediate data and workflows."""
    generated_workflows: List[WorkflowDefinition] = Field(default_factory=list)
    intermediate_data: Dict[str, Any] = Field(default_factory=dict)
    execution_state: ExecutionStatus = Field(default=ExecutionStatus.PENDING)
    current_step_id: Optional[str] = None
    workspace_id: str = Field(default_factory=lambda: f"ws_{int(datetime.utcnow().timestamp())}")


class ExecutionRecord(BaseModel):
    """Previous execution record."""
    execution_id: str
    problem_statement: str
    success: bool
    duration: float
    workflows_created: int
    executed_at: datetime
    error_message: Optional[str] = None


class UserPreferences(BaseModel):
    """User preferences and settings."""
    default_integrations: List[IntegrationType] = Field(default_factory=list)
    notification_preferences: Dict[str, bool] = Field(default_factory=dict)
    workflow_templates: List[str] = Field(default_factory=list)
    auto_deploy: bool = Field(default=False)


class PersistentMemory(BaseModel):
    """Persistent memory across executions."""
    previous_executions: List[ExecutionRecord] = Field(default_factory=list)
    user_preferences: UserPreferences = Field(default_factory=UserPreferences)
    learned_patterns: Dict[str, Any] = Field(default_factory=dict)
    template_usage_stats: Dict[str, int] = Field(default_factory=dict)


class PerformanceMetrics(BaseModel):
    """Performance tracking metrics."""
    planning_time: Optional[float] = None
    generation_time: Optional[float] = None
    execution_time: Optional[float] = None
    total_duration: Optional[float] = None
    steps_completed: int = Field(default=0)
    steps_failed: int = Field(default=0)
    workflows_generated: int = Field(default=0)
    workflows_deployed: int = Field(default=0)


class IntrospectionData(BaseModel):
    """Logging and self-evaluation data."""
    logs: List[Dict[str, Any]] = Field(default_factory=list)
    performance_metrics: PerformanceMetrics = Field(default_factory=PerformanceMetrics)
    feedback_scores: Dict[str, float] = Field(default_factory=dict)
    debug_info: Dict[str, Any] = Field(default_factory=dict)


# Main MCP Context
class MCPContext(BaseModel):
    """Main MCP context object following Model Context Protocol patterns."""
    
    # Core MCP Components
    context_id: str = Field(default_factory=lambda: f"ctx_{int(datetime.utcnow().timestamp())}")
    version: str = Field(default="1.0.0")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    # MCP-Inspired Structure
    identity: AgentIdentity = Field(default_factory=AgentIdentity)
    goals: GoalStructure = Field(..., description="Goals derived from problem statement")
    plan: ExecutionPlan = Field(default_factory=ExecutionPlan)
    tools: ToolConfiguration = Field(default_factory=ToolConfiguration)
    workspace: WorkspaceData = Field(default_factory=WorkspaceData)
    memory: PersistentMemory = Field(default_factory=PersistentMemory)
    introspection: IntrospectionData = Field(default_factory=IntrospectionData)
    
    def add_log(self, level: str, message: str, **kwargs) -> None:
        """Add a log entry to introspection data."""
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": level,
            "message": message,
            **kwargs
        }
        self.introspection.logs.append(log_entry)
        self.updated_at = datetime.utcnow()
    
    def update_execution_state(self, state: ExecutionStatus) -> None:
        """Update the execution state."""
        self.workspace.execution_state = state
        self.updated_at = datetime.utcnow()
        self.add_log("INFO", f"Execution state changed to {state.value}")
    
    def add_workflow(self, workflow: WorkflowDefinition) -> None:
        """Add a generated workflow to the workspace."""
        self.workspace.generated_workflows.append(workflow)
        self.introspection.performance_metrics.workflows_generated += 1
        self.updated_at = datetime.utcnow()
    
    def complete_step(self, step_id: str) -> None:
        """Mark a step as completed."""
        for step in self.plan.steps:
            if step.id == step_id:
                step.status = StepStatus.COMPLETED
                step.completed_at = datetime.utcnow()
                self.introspection.performance_metrics.steps_completed += 1
                break
        self.updated_at = datetime.utcnow()
    
    def fail_step(self, step_id: str, error_message: str) -> None:
        """Mark a step as failed."""
        for step in self.plan.steps:
            if step.id == step_id:
                step.status = StepStatus.FAILED
                step.error_message = error_message
                self.introspection.performance_metrics.steps_failed += 1
                break
        self.updated_at = datetime.utcnow()
        self.add_log("ERROR", f"Step {step_id} failed: {error_message}")


# API Request/Response Models
class ProblemStatementRequest(BaseModel):
    """Request model for problem statement input."""
    problem_statement: str = Field(..., description="Natural language problem description")
    user_id: Optional[str] = None
    preferences: Optional[UserPreferences] = None
    context_id: Optional[str] = None


class WorkflowGenerationResponse(BaseModel):
    """Response model for workflow generation."""
    context_id: str
    success: bool
    message: str
    workflows_generated: int = 0
    execution_state: ExecutionStatus
    estimated_completion: Optional[str] = None
    workflow_urls: List[str] = Field(default_factory=list)


class ContextUpdateRequest(BaseModel):
    """Request model for context updates."""
    context_id: str
    updates: Dict[str, Any]
    operation: Literal["merge", "replace"] = "merge"