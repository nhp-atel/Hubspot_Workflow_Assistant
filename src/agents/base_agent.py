"""Base agent class for all agents in the system."""

from abc import ABC, abstractmethod
from typing import Dict, Any, TypedDict, List, Optional
from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI
from ..core import MCPContext
from ..utils.logging import LoggerMixin
from ..utils.config import get_settings


class AgentState(TypedDict):
    """Shared state between agents."""
    messages: List[BaseMessage]
    context: MCPContext
    current_step: Optional[str]
    next_agent: Optional[str]
    error: Optional[str]
    result: Optional[Dict[str, Any]]


class BaseAgent(ABC, LoggerMixin):
    """Base class for all agents in the multi-agent system."""
    
    def __init__(self, name: str, description: str, model_name: str = "gpt-4"):
        """Initialize the base agent.
        
        Args:
            name: Agent name
            description: Agent description and capabilities
            model_name: LLM model to use
        """
        self.name = name
        self.description = description
        self.model_name = model_name
        
        # Initialize LLM
        settings = get_settings()
        self.llm = ChatOpenAI(
            model=model_name,
            temperature=0.1,
            openai_api_key=settings.openai_api_key
        )
        
        self.logger.info("Agent initialized", agent=name, model=model_name)
    
    @abstractmethod
    async def process(self, state: AgentState) -> AgentState:
        """Process the current state and return updated state.
        
        Args:
            state: Current agent state
            
        Returns:
            Updated agent state
        """
        pass
    
    def get_system_prompt(self) -> str:
        """Get the system prompt for this agent."""
        return f"""You are {self.name}, a specialized AI agent with the following capabilities:
{self.description}

Your role is to process the current task efficiently and accurately while maintaining
the MCP context structure. Always provide structured responses that can be used by
other agents in the system.

Key guidelines:
1. Maintain context consistency
2. Provide clear reasoning for decisions
3. Handle errors gracefully
4. Update the MCP context appropriately
5. Communicate clearly with other agents
"""
    
    def update_context_log(self, context: MCPContext, level: str, message: str, **kwargs) -> None:
        """Update context with log entry."""
        context.add_log(level, f"[{self.name}] {message}", agent=self.name, **kwargs)
    
    def should_continue(self, state: AgentState) -> bool:
        """Determine if processing should continue."""
        return state.get("error") is None and state.get("next_agent") is not None
    
    def format_error_response(self, state: AgentState, error: str) -> AgentState:
        """Format error response state."""
        state["error"] = error
        state["next_agent"] = None
        if state.get("context"):
            self.update_context_log(state["context"], "ERROR", error)
        return state
    
    async def invoke_llm(self, prompt: str, system_prompt: Optional[str] = None) -> str:
        """Invoke the LLM with a prompt."""
        messages = []
        
        if system_prompt:
            messages.append(("system", system_prompt))
        else:
            messages.append(("system", self.get_system_prompt()))
        
        messages.append(("human", prompt))
        
        try:
            response = await self.llm.ainvoke(messages)
            return response.content
        except Exception as e:
            self.logger.error("LLM invocation failed", agent=self.name, error=str(e))
            raise
    
    def extract_json_from_response(self, response: str) -> Optional[Dict[str, Any]]:
        """Extract JSON object from LLM response."""
        import json
        import re
        
        # Look for JSON blocks
        json_pattern = r'```json\n(.*?)\n```'
        match = re.search(json_pattern, response, re.DOTALL)
        
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try to find JSON-like content
        json_pattern = r'\{.*\}'
        match = re.search(json_pattern, response, re.DOTALL)
        
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        
        return None