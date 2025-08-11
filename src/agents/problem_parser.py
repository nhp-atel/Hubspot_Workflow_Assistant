"""Problem parser agent for natural language processing."""

import json
from typing import Dict, Any, List
from langchain_core.messages import HumanMessage, AIMessage
from .base_agent import BaseAgent, AgentState
from ..core import GoalStructure, AgentCapability, IntegrationType


class ProblemParserAgent(BaseAgent):
    """Agent responsible for parsing natural language problem statements."""
    
    def __init__(self):
        super().__init__(
            name="ProblemParser",
            description="""Specialized in parsing natural language problem statements into structured goals,
            objectives, and requirements. Extracts key information about:
            - Primary goals and objectives
            - Required integrations (HubSpot, Slack, etc.)
            - Success criteria
            - Priority levels
            - Timeline constraints"""
        )
    
    async def process(self, state: AgentState) -> AgentState:
        """Parse the problem statement into structured format."""
        try:
            context = state["context"]
            problem_statement = context.goals.primary
            
            self.update_context_log(context, "INFO", f"Parsing problem statement: {problem_statement[:100]}...")
            
            # Create parsing prompt
            parsing_prompt = self._create_parsing_prompt(problem_statement)
            
            # Get LLM response
            response = await self.invoke_llm(parsing_prompt)
            
            # Extract structured data
            parsed_data = self.extract_json_from_response(response)
            
            if not parsed_data:
                return self.format_error_response(state, "Failed to parse problem statement into structured format")
            
            # Update context with parsed information
            self._update_context_with_parsed_data(context, parsed_data)
            
            # Update state
            state["result"] = parsed_data
            state["next_agent"] = "WorkflowPlanner"
            
            self.update_context_log(context, "INFO", "Problem statement parsed successfully", 
                                  objectives_count=len(context.goals.structured_objectives))
            
            return state
            
        except Exception as e:
            return self.format_error_response(state, f"Problem parsing failed: {str(e)}")
    
    def _create_parsing_prompt(self, problem_statement: str) -> str:
        """Create a detailed parsing prompt for the LLM."""
        return f"""
Parse the following problem statement into structured goals and requirements:

"{problem_statement}"

Extract and return a JSON object with the following structure:

```json
{{
    "primary_goal": "Main objective from the statement",
    "structured_objectives": [
        "List of specific objectives to achieve",
        "Each objective should be actionable"
    ],
    "success_criteria": [
        "Measurable criteria for success",
        "How to determine if the goal is achieved"
    ],
    "required_integrations": [
        "hubspot", "slack", "notion", "webhook", "email"
    ],
    "priority": 1-5,
    "complexity": 1-10,
    "estimated_duration": "time estimate like '30 minutes'",
    "keywords": ["key", "terms", "extracted"],
    "workflow_type": "data_sync|lead_management|notification|automation",
    "automation_triggers": [
        "What should trigger the workflow"
    ],
    "data_flow": {{
        "source": "where data comes from",
        "destination": "where data goes to", 
        "transformations": ["any data transformations needed"]
    }}
}}
```

Consider these integration types:
- hubspot: CRM operations, contacts, deals, companies
- slack: Notifications, alerts, messaging
- notion: Documentation, project management
- webhook: API integrations, external triggers
- email: Email campaigns, notifications

Analyze the statement for:
1. Action words (sync, create, update, notify, alert, etc.)
2. System mentions (HubSpot, Slack, etc.)
3. Data types (leads, contacts, deals, etc.)
4. Timing requirements (urgent, asap, etc.)
5. Automation patterns

Return only the JSON object.
"""
    
    def _update_context_with_parsed_data(self, context, parsed_data: Dict[str, Any]) -> None:
        """Update MCP context with parsed data."""
        
        # Update goals structure
        context.goals = GoalStructure(
            primary=parsed_data.get("primary_goal", context.goals.primary),
            structured_objectives=parsed_data.get("structured_objectives", []),
            success_criteria=parsed_data.get("success_criteria", []),
            priority=parsed_data.get("priority", 1)
        )
        
        # Update required integrations
        integration_mapping = {
            "hubspot": IntegrationType.HUBSPOT,
            "slack": IntegrationType.SLACK,
            "notion": IntegrationType.NOTION,
            "webhook": IntegrationType.WEBHOOK,
            "email": IntegrationType.EMAIL,
            "calendar": IntegrationType.CALENDAR,
            "database": IntegrationType.DATABASE
        }
        
        required_integrations = []
        for integration in parsed_data.get("required_integrations", []):
            if integration.lower() in integration_mapping:
                required_integrations.append(integration_mapping[integration.lower()])
        
        context.tools.required_integrations = required_integrations
        
        # Update plan complexity
        context.plan.complexity_score = parsed_data.get("complexity", 1)
        context.plan.estimated_duration = parsed_data.get("estimated_duration", "30 minutes")
        
        # Store additional metadata
        context.workspace.intermediate_data.update({
            "parsed_statement": parsed_data,
            "workflow_type": parsed_data.get("workflow_type"),
            "automation_triggers": parsed_data.get("automation_triggers", []),
            "data_flow": parsed_data.get("data_flow", {}),
            "keywords": parsed_data.get("keywords", [])
        })