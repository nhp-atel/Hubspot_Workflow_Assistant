"""Supervisor agent for orchestrating multi-agent workflows using LangGraph."""

import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage

from .base_agent import BaseAgent, AgentState
from .problem_parser import ProblemParserAgent
from .workflow_planner import WorkflowPlannerAgent  
from .template_selector import TemplateSelectorAgent
from .context_manager import ContextManagerAgent
from ..core import MCPContext, ProblemStatementRequest, ExecutionStatus


class SupervisorAgent(BaseAgent):
    """Supervisor agent that orchestrates the multi-agent workflow using LangGraph."""
    
    def __init__(self):
        super().__init__(
            name="Supervisor",
            description="""Orchestration agent that coordinates the multi-agent workflow.
            Manages agent communication, state transitions, error handling, and ensures
            proper execution flow through the agent pipeline."""
        )
        
        # Initialize specialized agents
        self.problem_parser = ProblemParserAgent()
        self.workflow_planner = WorkflowPlannerAgent()
        self.template_selector = TemplateSelectorAgent()
        self.context_manager = ContextManagerAgent()
        
        # Build the workflow graph
        self.workflow_graph = self._build_workflow_graph()
    
    async def process(self, state: AgentState) -> AgentState:
        """Process using the full multi-agent workflow."""
        return await self.execute_workflow(state)
    
    def _build_workflow_graph(self) -> StateGraph:
        """Build the LangGraph workflow for agent orchestration."""
        
        # Define the workflow graph
        workflow = StateGraph(AgentState)
        
        # Add agent nodes
        workflow.add_node("problem_parser", self._execute_problem_parser)
        workflow.add_node("workflow_planner", self._execute_workflow_planner)
        workflow.add_node("template_selector", self._execute_template_selector)
        workflow.add_node("context_manager", self._execute_context_manager)
        workflow.add_node("supervisor", self._execute_supervisor_review)
        
        # Define the workflow edges
        workflow.add_edge("problem_parser", "workflow_planner")
        workflow.add_edge("workflow_planner", "template_selector") 
        workflow.add_edge("template_selector", "context_manager")
        workflow.add_edge("context_manager", "supervisor")
        workflow.add_edge("supervisor", END)
        
        # Set entry point
        workflow.set_entry_point("problem_parser")
        
        return workflow.compile()
    
    async def _execute_problem_parser(self, state: AgentState) -> AgentState:
        """Execute problem parser agent."""
        self.logger.info("Executing problem parser agent")
        try:
            result = await self.problem_parser.process(state)
            self._log_agent_completion("ProblemParser", result, state["context"])
            return result
        except Exception as e:
            return self._handle_agent_error("ProblemParser", str(e), state)
    
    async def _execute_workflow_planner(self, state: AgentState) -> AgentState:
        """Execute workflow planner agent."""
        self.logger.info("Executing workflow planner agent")
        try:
            result = await self.workflow_planner.process(state)
            self._log_agent_completion("WorkflowPlanner", result, state["context"])
            return result
        except Exception as e:
            return self._handle_agent_error("WorkflowPlanner", str(e), state)
    
    async def _execute_template_selector(self, state: AgentState) -> AgentState:
        """Execute template selector agent."""
        self.logger.info("Executing template selector agent")
        try:
            result = await self.template_selector.process(state)
            self._log_agent_completion("TemplateSelector", result, state["context"])
            return result
        except Exception as e:
            return self._handle_agent_error("TemplateSelector", str(e), state)
    
    async def _execute_context_manager(self, state: AgentState) -> AgentState:
        """Execute context manager agent."""
        self.logger.info("Executing context manager agent")
        try:
            result = await self.context_manager.process(state)
            self._log_agent_completion("ContextManager", result, state["context"])
            return result
        except Exception as e:
            return self._handle_agent_error("ContextManager", str(e), state)
    
    async def _execute_supervisor_review(self, state: AgentState) -> AgentState:
        """Execute supervisor review and finalization."""
        self.logger.info("Executing supervisor review")
        try:
            context = state["context"]
            
            # Update execution state to completed
            context.update_execution_state(ExecutionStatus.COMPLETED)
            
            # Perform final validation
            validation_results = self._validate_final_results(state)
            
            # Update context with validation
            context.workspace.intermediate_data["validation_results"] = validation_results
            
            # Log completion
            self.update_context_log(context, "INFO", "Multi-agent workflow completed successfully",
                                  workflows_generated=len(context.workspace.generated_workflows),
                                  validation_passed=validation_results["overall_success"])
            
            # Finalize state
            state["result"] = {
                "workflow_completed": True,
                "validation_results": validation_results,
                "final_context": context.model_dump()
            }
            
            return state
            
        except Exception as e:
            return self._handle_agent_error("Supervisor", str(e), state)
    
    def _validate_final_results(self, state: AgentState) -> Dict[str, Any]:
        """Validate the final results of the workflow."""
        
        context = state["context"]
        result = state.get("result", {})
        
        validation = {
            "overall_success": True,
            "checks": {
                "context_complete": False,
                "workflows_generated": False,
                "specifications_valid": False,
                "integrations_covered": False
            },
            "warnings": [],
            "errors": []
        }
        
        # Check if context is complete
        if context.goals.primary and context.goals.structured_objectives:
            validation["checks"]["context_complete"] = True
        else:
            validation["errors"].append("Context incomplete - missing goals or objectives")
            validation["overall_success"] = False
        
        # Check if workflows were generated
        if len(context.workspace.generated_workflows) > 0:
            validation["checks"]["workflows_generated"] = True
        else:
            validation["errors"].append("No workflows generated")
            validation["overall_success"] = False
        
        # Check if specifications are valid
        specifications = context.workspace.intermediate_data.get("workflow_specifications", [])
        if specifications and all(spec.get("name") and spec.get("actions") for spec in specifications):
            validation["checks"]["specifications_valid"] = True
        else:
            validation["warnings"].append("Workflow specifications may be incomplete")
        
        # Check if required integrations are covered
        required_integrations = set(integration.value for integration in context.tools.required_integrations)
        covered_integrations = set()
        
        for spec in specifications:
            for action in spec.get("actions", []):
                node_type = action.get("node", "").lower()
                if "hubspot" in node_type:
                    covered_integrations.add("hubspot")
                elif "slack" in node_type:
                    covered_integrations.add("slack")
                elif "webhook" in node_type:
                    covered_integrations.add("webhook")
        
        if required_integrations.issubset(covered_integrations):
            validation["checks"]["integrations_covered"] = True
        else:
            missing = required_integrations - covered_integrations
            validation["warnings"].append(f"Some required integrations not covered: {missing}")
        
        return validation
    
    def _log_agent_completion(self, agent_name: str, result: AgentState, context: MCPContext) -> None:
        """Log agent completion details."""
        
        success = result.get("error") is None
        next_agent = result.get("next_agent")
        
        self.logger.info("Agent completed", 
                        agent=agent_name,
                        success=success, 
                        next_agent=next_agent,
                        context_id=context.context_id)
        
        context.add_log("INFO", f"Agent {agent_name} completed", 
                       success=success, 
                       next_agent=next_agent)
    
    def _handle_agent_error(self, agent_name: str, error: str, state: AgentState) -> AgentState:
        """Handle agent execution errors."""
        
        self.logger.error("Agent failed", agent=agent_name, error=error)
        
        # Update context if available
        if state.get("context"):
            context = state["context"]
            context.update_execution_state(ExecutionStatus.FAILED)
            context.add_log("ERROR", f"Agent {agent_name} failed", error=error)
        
        # Return error state
        state["error"] = f"{agent_name} failed: {error}"
        state["next_agent"] = None
        
        return state
    
    async def execute_workflow(self, initial_state: AgentState) -> AgentState:
        """Execute the complete multi-agent workflow."""
        
        context = initial_state["context"]
        
        self.logger.info("Starting multi-agent workflow execution", 
                        context_id=context.context_id)
        
        # Update execution state
        context.update_execution_state(ExecutionStatus.PLANNING)
        
        try:
            # Execute the workflow graph
            final_state = await self.workflow_graph.ainvoke(initial_state)
            
            self.logger.info("Multi-agent workflow completed successfully",
                            context_id=context.context_id,
                            workflows_generated=len(context.workspace.generated_workflows))
            
            return final_state
            
        except Exception as e:
            self.logger.error("Multi-agent workflow failed", 
                            context_id=context.context_id, 
                            error=str(e))
            
            # Update context with failure
            context.update_execution_state(ExecutionStatus.FAILED)
            context.add_log("ERROR", "Workflow execution failed", error=str(e))
            
            # Return error state
            initial_state["error"] = f"Workflow execution failed: {str(e)}"
            return initial_state
    
    async def create_and_execute_workflow(self, request: ProblemStatementRequest) -> Dict[str, Any]:
        """Create context and execute complete workflow from problem statement."""
        
        try:
            # Import here to avoid circular imports
            from ..core import MCPContextManager
            
            # Create MCP context
            context_manager = MCPContextManager()
            context = context_manager.create_context(request)
            
            # Create initial state
            initial_state: AgentState = {
                "messages": [HumanMessage(content=request.problem_statement)],
                "context": context,
                "current_step": None,
                "next_agent": "ProblemParser", 
                "error": None,
                "result": None
            }
            
            # Execute workflow
            final_state = await self.execute_workflow(initial_state)
            
            # Return results
            return {
                "success": final_state.get("error") is None,
                "context_id": context.context_id,
                "execution_state": context.workspace.execution_state.value,
                "workflows_generated": len(context.workspace.generated_workflows),
                "error": final_state.get("error"),
                "result": final_state.get("result"),
                "context_summary": context_manager.get_context_summary(context.context_id)
            }
            
        except Exception as e:
            self.logger.error("Failed to create and execute workflow", error=str(e))
            return {
                "success": False,
                "error": f"Workflow creation failed: {str(e)}",
                "context_id": None,
                "execution_state": "failed",
                "workflows_generated": 0
            }