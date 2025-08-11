"""Core MCP context and schema definitions."""

from .schemas import (
    MCPContext,
    AgentIdentity, 
    GoalStructure,
    ExecutionPlan,
    ExecutionStep,
    ToolConfiguration,
    WorkflowDefinition,
    WorkspaceData,
    PersistentMemory,
    IntrospectionData,
    ProblemStatementRequest,
    WorkflowGenerationResponse,
    ExecutionStatus,
    StepStatus,
    AgentCapability,
    IntegrationType
)
from .mcp_context import MCPContextManager

__all__ = [
    "MCPContext",
    "MCPContextManager", 
    "AgentIdentity",
    "GoalStructure",
    "ExecutionPlan", 
    "ExecutionStep",
    "ToolConfiguration",
    "WorkflowDefinition",
    "WorkspaceData",
    "PersistentMemory",
    "IntrospectionData",
    "ProblemStatementRequest",
    "WorkflowGenerationResponse",
    "ExecutionStatus",
    "StepStatus",
    "AgentCapability",
    "IntegrationType"
]